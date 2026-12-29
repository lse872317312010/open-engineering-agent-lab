"""Lan conditional measurement-filter / transport-delay decomposition (10.3390/en18164306).

Recovered from original OEAL-Lan-filter-delay-0011.zip.
The analog first-order sensor and fractional latch are synthetic hypotheses, not
source hardware. Eq. 11 PDF denominator product correction preserved. Source
Eq. 16 inversion uses reviewed transcription; complete positive quadrant
required for retuning. No author waveform, Simulink or scientific acceptance.
No network, source compilation, or output creation on import.
"""

import argparse
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path

import numpy as np
from scipy.linalg import expm
from scipy.optimize import brentq

from benchmarks import lan_sweep as l
from oeal.algorithm_model import compile_model
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.models import PMSMInput, PMSMState, state_derivative

REPO = Path(l.__file__).resolve().parents[1]
PINNED_BASE = "6e5247f0914b468192044b80c56b49ba6027d1d5"
ORIGINAL_ARCHIVE_SHA256 = "ef7b6567110012ec61591ccd5ea5c1e62a6cb5703e4515c1c86d3575f871f571"
T = 1e-4
LOW = np.array([1, 5, 10, 20, 50, 75, 100, 150, 200, 300, 400, 500])
HIGH = np.arange(1100, 4501, 100)
FREQ = np.r_[LOW, HIGH]
TARGET = {1: 100.32e-6, 2: 100.46e-6}
PINNED_SOURCES = {
    "benchmarks/lan_sweep.py": "9a35d1f84fa4c01254273916f1415078b04a2b3eb39099e4ab4b0ad45302412c",
    "examples/paper/lan_sweep.md": (
        "dfc7e806fe26000c19d103fa396d7939d77a7429cb5c770b6f388b7b15b7c0b0"
    ),
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/current_control.py": (
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
}
PINNED_OUTPUTS = {
    "motor1-tau0.0.csv": "b8dfd6196ded3ba740606cd1a9d428b306ccec8977ec6b8d2360d107e59ab078",
    "motor1-tau100.0.csv": "a597752ea5815cae2ef932819bdbcf9462ca885233f9fd29484cc68dc882f1f8",
    "motor1-tau50.0.csv": "abefaa26c37f4fbdc2a14c016034723c371f9769935bdedff225d505135c1b25",
    "motor2-tau0.0.csv": "e5680b90f3903ffe2fa93c811379d3bfac298dae6722e9f7f26d5ea879a603c5",
    "motor2-tau100.0.csv": "3ae9e15e1ba590a4e5f19fc7c4f4c08397651c499dd628e5df1fb61cb140d946",
    "motor2-tau50.0.csv": "b5d45d3244dad03c4f68ba2046de9027f18e6334c92fff80e36e65179227509e",
    "native.json": "af8b7e30e2876cd0c6aa4688f09bfd8da3cc52e7af95c8cb6cb6b494c130e064",
    "sweep.json": "6f8b229d5bc89dbb66c7d1306cb088c65467ad79b234dee4c03ed625c493baa5",
    "tuning.json": "50dfe90c68dab5da139e02e4024a151a8ab2276e70b286937b48344fb7a4c1fb",
    "run.log": "44db6b1b91bdd0f00faef30ec7f1e271c9be1cf5db839608270dcbffa3a31228",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_sources():
    for name, expected in PINNED_SOURCES.items():
        path = REPO / name
        if not path.is_file() or digest(path) != expected:
            raise ValueError(f"pinned source mismatch: {name}")


def load_model():
    check_sources()
    source = l.source()
    return compile_model(l.specification(source), source)


def matrix(R, L, tau):
    return (
        (np.array([[-R / L, 0], [1 / tau, -1 / tau]]), np.array([1 / L, 0]))
        if tau
        else (np.array([[-R / L]]), np.array([1 / L]))
    )


def transition(A, B, h):
    n = len(B)
    G = np.zeros((n + 1, n + 1))
    G[:n, :n] = A
    G[:n, n] = B
    F = expm(G * h)
    return F[:n, :n], F[:n, n]


def response(R, L, tau, D, rs, ls, fr=FREQ):
    A, B = matrix(R, L, tau)
    F, _ = transition(A, B, T)
    f, b = transition(A, B, T - D)
    _, g = transition(A, B, D)
    z = np.exp(2j * np.pi * np.asarray(fr) * T)
    shapes = z[:, None, None] * np.eye(len(B)) - F
    plant = np.linalg.solve(shapes, (b + z[:, None] ** -1 * (f @ g))[:, :, None])[:, -1, 0]
    pi = ls / 1e-4 + rs * T / (1e-4 * (1 - z**-1))
    return plant * pi, plant, pi


def fit(f, g, band):
    z = np.unwrap(np.angle(g))
    mask = (f >= band[0]) & (f <= band[1])
    x = 2 * np.pi * f[mask]
    a, b = np.polyfit(x, z[mask], 1)
    return -a, b, float(np.sqrt(np.mean((z[mask] - a * x - b) ** 2)))


def infer(R, L, tau, D, rs, ls, fitted, model):
    g, _, _ = response(R, L, tau, D, rs, ls)
    phase = np.unwrap(np.angle(g))
    w = math.tau * FREQ
    rr = []
    bad = 0
    for k, _hz in enumerate(LOW):
        ang = math.atan2(w[k] * ls, rs) - phase[k] - math.pi / 2 - w[k] * fitted
        if not 0 < ang < math.pi / 2:
            bad += 1
            rr.append([None, None])
            continue
        s = dict(
            omega=float(w[k]),
            tangent=math.tan(ang),
            rs=rs,
            ls=ls,
            delay=fitted,
            gain=float(abs(g[k])),
        )
        m = model.step({k: float(v) for k, v in s.items()})["outputs"]
        # source Eq16 normalization assumes PI delay equals fitted; our injected PI gains use 100us.
        rr.append([m["resistance"], m["inductance"]])
    return rr, bad


def sweep(model):
    result = []
    for i, tau, (kl, kr), band in itertools.product(
        [1, 2],
        [0.0, 10e-6, 25e-6, 50e-6, 100e-6],
        [(1.0, 1.0), (0.94, 1.08), (1.04, 0.98)],
        [(1100, 1800), (1100, 4500)],
    ):
        m = l.MOTORS[i]
        R = m.stator_resistance_ohm
        L = m.d_inductance_h
        rs = R * kr
        ls = L * kl

        def dt(D, R=R, L=L, tau=tau, rs=rs, ls=ls, band=band, i=i):
            return fit(FREQ, response(R, L, tau, D, rs, ls)[0], band)[0] - TARGET[i]

        bounds = [dt(0), dt(T)]
        if bounds[0] * bounds[1] > 0:
            result.append(
                dict(
                    i=i,
                    tau_us=tau * 1e6,
                    kl=kl,
                    kr=kr,
                    band=band,
                    status="no_feasible_delay",
                    fit_bounds_us=[x * 1e6 + TARGET[i] * 1e6 for x in bounds],
                )
            )
            continue
        D = brentq(dt, 0, T, xtol=1e-15)
        g, plant, pi = response(R, L, tau, D, rs, ls)
        fitv, interc, resid = fit(FREQ, g, band)
        rr, bad = infer(R, L, tau, D, rs, ls, fitv, model)
        vals = [a for a in rr if a[0] is not None]
        result.append(
            dict(
                i=i,
                tau_us=tau * 1e6,
                kl=kl,
                kr=kr,
                band=band,
                status="fit",
                D_us=D * 1e6,
                fit_us=fitv * 1e6,
                phase_residual_deg=resid * 180 / math.pi,
                phase_intercept_deg=interc * 180 / math.pi,
                gain_1800=float(abs(g[np.where(FREQ == 1800)[0][0]])),
                gain_3000=float(abs(g[np.where(FREQ == 3000)[0][0]])),
                gain_4500=float(abs(g[-1])),
                phase_4500_deg=float(np.unwrap(np.angle(g))[-1] * 180 / math.pi),
                low_bad=bad,
                eq16_R_mean=float(np.mean(vals, axis=0)[0]) if vals else None,
                eq16_L_mean=float(np.mean(vals, axis=0)[1]) if vals else None,
                eq16_points=rr,
            )
        )
    return result


def native(i, tau, D, fr):
    m = l.MOTORS[i]
    R = m.stator_resistance_ohm
    L = m.d_inductance_h
    A, B = matrix(R, L, tau)
    F, _ = transition(A, B, T)
    f, b = transition(A, B, T - D)
    _, g = transition(A, B, D)
    x = np.zeros(len(B))
    z = x.copy()
    prior = 0.0
    N = 6000
    par = CurrentPIParameters(
        L / 1e-4, R / 1e-4, L / 1e-4, R / 1e-4, 48 / math.sqrt(3), 10.0, 4000.0
    )
    state = CurrentPIState()
    # Known coherent multi-sine reference, source loop disconnected (feedback=0).
    amp = 0.0005
    phases = np.pi * np.arange(len(fr)) ** 2 / len(fr)
    rows = []

    def native_hold(x, u, h):
        if h == 0:
            return x
        n = max(8, math.ceil(h / (tau / 6))) if tau else 8
        s = h / n

        def rhs(x):
            d = state_derivative(PMSMState(float(x[0]), 0.0, 0.0, 0.0), PMSMInput(u, 0.0), m).id_a
            return np.array([d, (x[0] - x[1]) / tau]) if tau else np.array([d])

        for _ in range(n):
            a = rhs(x)
            b = rhs(x + s * a / 2)
            c = rhs(x + s * b / 2)
            d = rhs(x + s * c)
            x = x + s * (a + 2 * b + 2 * c + d) / 6
        return x

    for k in range(N):
        t = k * T
        r = float(amp * np.sum(np.sin(2 * np.pi * fr * t + phases)))
        out = current_control_step(
            par,
            state,
            reference_d_a=r,
            reference_q_a=0.0,
            measured_d_a=0.0,
            measured_q_a=0.0,
            period_s=T,
        )
        u = out.vd_v
        state = out.next_state
        if out.voltage_limited:
            raise ValueError("unexpected saturation")
        # current sample at k before command, native two held slots and analog filter
        nxt = native_hold(native_hold(x, prior, D), u, T - D)
        zn = F @ z + b * u + (f @ g) * prior
        rows.append(
            [k, t, r, u, prior, x[0], x[-1], nxt[0], nxt[-1], zn[0], zn[-1], max(abs(nxt - zn))]
        )
        x, z, prior = nxt, zn, u
    a = np.array(rows[-4000:])
    # all tones integer multiple of 10Hz, tail 0.4s coherent; use complex spectral ratio.
    measure = []
    gg, _, _ = response(R, L, tau, D, R, L, fr)
    for n, hz in enumerate(fr):
        v = np.exp(-2j * np.pi * hz * a[:, 1])
        actual = (a[:, 6] @ v) / (a[:, 2] @ v)
        measure.append(
            dict(
                hz=float(hz),
                native_real=actual.real,
                native_imag=actual.imag,
                oracle_real=gg[n].real,
                oracle_imag=gg[n].imag,
                relative_error=float(abs(actual / gg[n] - 1)),
            )
        )
    return rows, measure


def run_sweep(output_dir, model):
    r = sweep(model)
    (output_dir / "sweep.json").write_text(json.dumps(r, indent=2), encoding="utf-8")
    results = []
    fr = np.array([50, 100, 200, 500, 1100, 1500, 1800, 2500, 3000, 4500])
    for x in r:
        if (
            x["status"] != "fit"
            or x["kl"] != 1
            or x["kr"] != 1
            or x["band"] != (1100, 4500)
            or x["tau_us"] not in [0, 50, 100]
        ):
            continue
        rows, measure = native(x["i"], x["tau_us"] * 1e-6, x["D_us"] * 1e-6, fr)
        name = f"motor{x['i']}-tau{x['tau_us']}"
        with (output_dir / (name + ".csv")).open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(
                (
                    "k time_s ref_a cmd_v prior_v raw_i_a filtered_i_a next_raw_a "
                    "next_filtered_a exact_raw_a exact_filtered_a gap_a"
                ).split()
            )
            w.writerows(rows)
        results.append(
            dict(
                name=name,
                fit=x,
                max_gap_a=max(a[-1] for a in rows),
                measure=measure,
                max_relative_error=max(a["relative_error"] for a in measure),
            )
        )
    (output_dir / "native.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    line = " ".join(
        map(
            str,
            (
                len(r),
                len(results),
                max(x["max_gap_a"] for x in results),
                max(x["max_relative_error"] for x in results),
            ),
        )
    )
    (output_dir / "run.log").write_text(line + "\n", encoding="utf-8")
    print(line)


def run_tuning(output_dir):
    rows = []
    for x in json.loads((output_dir / "sweep.json").read_text()):
        if x["status"] != "fit" or x["low_bad"] != 0:
            continue
        m = l.MOTORS[x["i"]]
        A, B = matrix(m.stator_resistance_ohm, m.d_inductance_h, x["tau_us"] * 1e-6)
        F, _ = transition(A, B, T)
        f, b = transition(A, B, T - x["D_us"] * 1e-6)
        _, g = transition(A, B, x["D_us"] * 1e-6)
        bg = f @ g
        n = len(B)
        for gamma in [0.5, 1.0]:
            kp = gamma * x["eq16_L_mean"] / (x["fit_us"] * 1e-6)
            ki = gamma * x["eq16_R_mean"] / (x["fit_us"] * 1e-6)
            # state [physical current/filter, prior held voltage, PI integral];
            # integral before output.
            C = np.zeros(n)
            C[-1] = 1
            U = -(kp + ki * T) * C
            M = np.zeros((n + 2, n + 2))
            M[:n, :n] = F + np.outer(b, U)
            M[:n, n] = bg
            M[:n, n + 1] = b
            M[n, :n] = U
            M[n, n + 1] = 1
            M[n + 1, :n] = -ki * T * C
            M[n + 1, n + 1] = 1
            rho = float(max(abs(np.linalg.eigvals(M))))
            Bcl = np.r_[b * (kp + ki * T), kp + ki * T, ki * T]

            def H(freq, n=n, M=M, Bcl=Bcl):
                z = np.exp(2j * np.pi * np.asarray(freq) * T)
                return np.linalg.solve(z[..., None, None] * np.eye(n + 2) - M, Bcl[:, None])[
                    ..., n - 1, 0
                ]

            fr = np.geomspace(1, 4999, 500)
            mag = abs(H(fr))
            ids = np.flatnonzero(mag <= 0.7071067811865476)
            bw = (
                brentq(lambda f: abs(H([f])[0]) - 0.7071067811865476, fr[ids[0] - 1], fr[ids[0]])
                if len(ids) and ids[0] > 0 and rho < 1
                else None
            )
            rows.append(
                dict(
                    i=x["i"],
                    tau_us=x["tau_us"],
                    D_us=x["D_us"],
                    kl=x["kl"],
                    kr=x["kr"],
                    band=x["band"],
                    gamma=gamma,
                    kp=kp,
                    ki=ki,
                    rho=rho,
                    closed_bw_hz=bw,
                    peak=float(max(mag)),
                )
            )
    (output_dir / "tuning.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(len(rows), "retuned exact sampled linear closed-loop cases")


def verify_only(output_dir):
    """Read-only archive byte identity, source pins, shape and all native gaps."""
    check_sources()
    for name, expected in PINNED_OUTPUTS.items():
        path = output_dir / name
        if not path.is_file() or digest(path) != expected:
            raise ValueError(f"archived output identity mismatch: {name}")
    rows = json.loads((output_dir / "sweep.json").read_text(encoding="utf-8"))
    native_results = json.loads((output_dir / "native.json").read_text(encoding="utf-8"))
    tuned = json.loads((output_dir / "tuning.json").read_text(encoding="utf-8"))
    if (
        len(rows) != 60
        or len(native_results) != 6
        or len(tuned) != len([v for v in rows if v["status"] == "fit" and v["low_bad"] == 0]) * 2
    ):
        raise ValueError("unexpected result cardinality")
    count = 0
    for r in native_results:
        path = output_dir / (r["name"] + ".csv")
        with path.open(encoding="utf-8", newline="") as stream:
            trace = list(csv.DictReader(stream))
        if len(trace) != 6000:
            raise ValueError("unexpected native trace length")
        count += len(trace)
        for tick, row in enumerate(trace):
            if int(row["k"]) != tick or float(row["time_s"]) != tick * T:
                raise ValueError("unexpected sample epoch")
            gap = max(
                abs(float(row["next_raw_a"]) - float(row["exact_raw_a"])),
                abs(float(row["next_filtered_a"]) - float(row["exact_filtered_a"])),
            )
            if abs(gap - float(row["gap_a"])) > 1e-15:
                raise ValueError("inconsistent native row gap")
        if max(float(v["gap_a"]) for v in trace) != r["max_gap_a"]:
            raise ValueError("inconsistent native summary gap")
    print(
        f"PASS: {len(rows)} delay-fit cases, {len(native_results)} native cases / "
        f"{count} samples, {len(tuned)} retune cases; pinned bytes match"
    )


def run_benchmark(output_dir):
    """Generate only into a fresh directory, using unchanged archived algorithms."""
    model = load_model()
    output_dir.mkdir(parents=True, exist_ok=False)
    run_sweep(output_dir, model)
    run_tuning(output_dir)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument(
        "--verify-only",
        nargs="?",
        const=True,
        type=Path,
        help="verify a completed output directory without solving or writing",
    )
    args = parser.parse_args(argv)
    try:
        if args.verify_only is not None:
            path = args.output_dir if args.verify_only is True else args.verify_only
            if path is None or (args.verify_only is not True and args.output_dir is not None):
                parser.error("use --verify-only PATH or --output-dir PATH --verify-only")
            verify_only(path)
        else:
            if args.output_dir is None:
                parser.error("--output-dir is required")
            run_benchmark(args.output_dir)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
