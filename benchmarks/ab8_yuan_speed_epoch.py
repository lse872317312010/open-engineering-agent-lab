"""Yuan PIN conditional variable-speed and angle-epoch witness (DOI 10.1109/TIE.2025.3567673).

Source accepted manuscript Fig12/13 commands 400->900 rpm with controller
mismatch; actual rotor ramp, Fig12 gains, bus, FFT extraction and limiter policy
are unknown. All ramp durations, buses and coefficient scheduling are conditional
synthetic cases. Exact future phase is a noncausal oracle, not an estimator.
Existing source-bound Eq16 residue projection and total-voltage rotation are
reused; no new solver, real deadtime, speed loop, hardware or scientific acceptance.
Source PDF identity and local code/transcription pins checked before execution.
Original raw 96 traces were valid; obsolete summary indexing was corrected.
Only named-field recomputed metrics are emitted, never the obsolete summary.
"""

import argparse
import cmath
import csv
import hashlib
import inspect
import itertools
import json
import math
from pathlib import Path

import numpy as np
from numpy.polynomial.legendre import leggauss

from benchmarks import yuan_rotating as y
from oeal.algorithm_model import compile_model
from oeal.foc import average_svpwm
from oeal.models import PMSMInput, PMSMState, state_derivative
from oeal.multiphysics import rk4

REPO = Path(__file__).resolve().parents[1]
SOURCE_SHA = "57f002de7fcaef7a4af2ee404d61f52983da3fe3e3e0b579d5a6f98e80c028e5"
RECEIPT_SHA = "59f40b891f2f8cc670e6e55053655fade7a9fc17794bc895f924dd43b706cce2"
OBSOLETE_SUMMARY_SHA = "625cc037dda4e230e4a91edb5fb06b3d82a36ee0e18fd20a4633e953e435a0b4"
PINNED_SOURCES = {
    "benchmarks/yuan_rotating.py": (
        "05b3c9608e3953eb12d6ba7a0e4ecae63d0a18f04cab92950bfcf03c28cb2abc"
    ),
    "examples/paper/yuan_rotating.md": (
        "4cd25a8ba573f1198ba4e1732ee251dc487d79f75a3d7ae0300cf3fd999a5ca1"
    ),
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
R, L, PSI, T = y.R, y.L, y.PSI, y.T
P = 4
W0 = 400 * math.tau * P / 60
W1 = 900 * math.tau * P / 60
M = y.MOTOR
SIG = 0.95
HEADER = tuple(
    (
        "k time_s omega theta theta_sample rotation rotation_exact id iq measured_d measured_q "
        "raw_d raw_q u1_d u1_q applied_alpha applied_beta staged_alpha staged_beta next_d next_q "
        "oracle_d oracle_q local_a global_a cmd_gap_v clipped"
    ).split()
)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_bound_source(source_pdf):
    if sha256(source_pdf) != SOURCE_SHA:
        raise ValueError("Yuan exact accepted manuscript PDF SHA-256 mismatch")
    for relative, expected in PINNED_SOURCES.items():
        actual = sha256(REPO / relative)
        if actual != expected:
            raise ValueError(f"Pinned Yuan benchmark source mismatch: {relative}: {actual}")
    imports = {
        y: "benchmarks/yuan_rotating.py",
        average_svpwm: "src/oeal/foc.py",
        compile_model: "src/oeal/algorithm_model.py",
        rk4: "src/oeal/multiphysics.py",
        state_derivative: "src/oeal/models/pmsm.py",
    }
    for imported, relative in imports.items():
        if Path(inspect.getfile(imported)).resolve() != (REPO / relative).resolve():
            raise ValueError(f"Yuan imported module is not pinned checkout source: {relative}")
    if (R, L, PSI, T, P, SIG) != (0.6, 0.0018, 0.15, 0.0001, 4, 0.95):
        raise ValueError("Yuan source configuration mismatch")
    return y.source()


def case_grid():
    return itertools.product(
        [0.0001, 0.002, 0.02, 0.1],
        [0.37, 0.64],
        [False, True],
        ["constant", "exact_phase", "stale"],
        [180.0, 240.0],
    )


def coeff(w, beta, rc, lc, pc):
    k = beta * lc / T
    gamma = 1 - rc * T / lc - 1j * w * T
    xi = k * T / lc
    ki = k * ((1 + SIG) * (1 - gamma) + xi) / (1 + beta)
    kn = k * ((SIG - beta) * (beta + gamma) - xi) / (1 + beta)
    return k, ki, kn, w * pc


def model(source, beta, rc, lc):
    s = y.specification(source, 500.0)
    for name in ["kir", "kii", "knr", "kni", "emf", "cs", "sn", "omega"]:
        v = s["parameters"].pop(name)
        s["inputs"][name] = v["unit"]
    s["parameters"]["kp"]["value"] = s["parameters"]["f"]["value"] = beta * lc / T
    s["parameters"]["beta"]["value"] = beta
    s["id"] = "yuan-pin-variable-speed-conditional"
    return compile_model(s, source)


def run(ramp, beta, mismatch, mode, bus, source, quadrature):
    X, WQ = quadrature
    rc, lc, pc = (2 * R, 1.5 * L, 1.5 * PSI) if mismatch else (R, L, PSI)
    lim = bus / math.sqrt(3)
    t0 = 0.01
    t1 = t0 + ramp
    rate = (W1 - W0) / ramp

    def omega(t):
        return W0 + rate * min(ramp, max(0, t - t0))

    def theta(t):
        u = max(0, t - t0)
        if u <= ramp:
            return W0 * t + rate * u * u / 2
        return W0 * t + rate * ramp * ramp / 2 + (W1 - W0) * (u - ramp)

    def exact(i, v, t):
        a = math.exp(-R * T / L)
        tt = t + (X + 1) * T / 2
        # independent stationary RL current plus rotating PM EMF convolution.
        integ = (
            sum(
                w * math.exp(-R / L * (t + T - q)) * 1j * omega(q) * cmath.exp(1j * theta(q))
                for w, q in zip(WQ, tt, strict=True)
            )
            * T
            / 2
        )
        return (a * i * cmath.exp(1j * theta(t)) + (1 - a) * v / R - PSI / L * integ) * cmath.exp(
            -1j * theta(t + T)
        )

    def native(i, v, t):
        def rhs(at, s):
            th = theta(at)
            w = omega(at)
            vv = v * cmath.exp(-1j * th)
            dd = state_derivative(
                PMSMState(float(s[0]), float(s[1]), w / P, th / P), PMSMInput(vv.real, vv.imag), M
            )
            return np.array([dd.id_a, dd.iq_a])

        x = np.array([i.real, i.imag])
        h = T / 8
        for n in range(8):
            x = rk4(rhs, t + n * h, x, h)
        return complex(*x)

    mod = model(source, beta, rc, lc)
    state = mod.initial_state
    ref = 3j
    i = z = ref
    # Physical exact equilibrium initially; controller preloaded to avoid arbitrary startup.
    a = cmath.exp(complex(-R / L, -W0) * T)
    b = -math.expm1(-R * T / L) / R * cmath.exp(-1j * W0 * T)
    d = -1j * W0 * PSI * (1 - a) / (R + 1j * W0 * L)
    hold = ((1 - a) * ref - d) / b
    k0, _, _, emf = coeff(W0, beta, rc, lc, pc)
    rot0 = cmath.exp(2j * W0 * T)
    # prior issued stationary phase theta[-1], hence output raw at -1 is held*exp(j*wT).
    prev = hold * cmath.exp(1j * W0 * T) / rot0 - 1j * emf
    inte = (1 + SIG) * prev + k0 * ref
    state["old_u1d"] = prev.real
    state["old_u1q"] = prev.imag
    state["old_intd"] = inte.real
    state["old_intq"] = inte.imag
    # independent reference integral/inertial position laws in source internal frame.
    zi = inte
    zn = 0j
    zprev = prev
    ei = en = 0j
    zh = hold
    # native initial held (t=0 frame) receives prior word; both paths own separately.
    held = hold
    rows = []
    clips = 0
    for n in range(round((t1 + 0.03) / T)):
        t = n * T
        th = theta(t)
        w = omega(t)
        # stale mode encoder angle is held 1 tick old, used both Park and inverse Park;
        # speed estimate still true instant so this is a pure angle epoch hypothesis.
        thm = theta(t - T) if mode == "stale" else th
        wm = w
        rotation = (theta(t + 2 * T) - th) if mode == "exact_phase" else 2 * w * T
        rot = cmath.exp(1j * rotation)
        k, ki, kn, emf = coeff(wm, beta, rc, lc, pc)
        meas = i * cmath.exp(1j * (th - thm))
        args = dict(
            refd=ref.real,
            refq=ref.imag,
            id=meas.real,
            iq=meas.imag,
            dud=0.0,
            duq=0.0,
            kir=ki.real,
            kii=ki.imag,
            knr=kn.real,
            kni=kn.imag,
            emf=emf,
            cs=rot.real,
            sn=rot.imag,
            omega=wm,
        )
        out = mod.step(
            {k: float(v) for k, v in args.items()}, {k: float(v) for k, v in state.items()}
        )
        state = out["state"]
        raw = complex(out["outputs"]["u_d"], out["outputs"]["u_q"])
        u1 = complex(out["outputs"]["u1_d"], out["outputs"]["u1_q"])
        stationary = raw * cmath.exp(1j * thm)
        stage = complex(*average_svpwm(stationary.real, stationary.imag, bus)[:2])
        clip = int(abs(raw) > lim)
        clips += clip
        # direct independent realization of varying residues using previous contributions.
        zm = z * cmath.exp(1j * (th - thm))
        er = ref - zm
        zi += ei
        zn = en - beta * zn
        zv = k * er + zi + zn - k * zm - SIG * zprev
        zraw = rot * (zv + 1j * emf)
        zstage = zraw * cmath.exp(1j * thm)
        zstage /= max(1.0, abs(zstage) / lim)
        ei = ki * er
        en = kn * er
        zprev = zv
        nxt = native(i, held, t)
        z = complex(exact(z, zh, t))
        local = abs(nxt - exact(i, held, t))
        gap = abs(nxt - z)
        vgap = abs(raw - zraw)
        if local > 1e-7:
            raise ValueError("native step mismatch")
        rows.append(
            [
                n,
                t,
                w,
                th,
                thm,
                rotation,
                theta(t + 2 * T) - th,
                i.real,
                i.imag,
                meas.real,
                meas.imag,
                raw.real,
                raw.imag,
                u1.real,
                u1.imag,
                held.real,
                held.imag,
                stage.real,
                stage.imag,
                nxt.real,
                nxt.imag,
                z.real,
                z.imag,
                local,
                gap,
                vgap,
                clip,
            ]
        )
        i = nxt
        held = stage
        zh = zstage
        if abs(i) > 30 or not math.isfinite(abs(i)):
            break
    return dict(
        ramp_s=ramp, beta=beta, mismatch=mismatch, mode=mode, bus=bus, ticks=len(rows), clips=clips
    ), rows


def named_metrics(path, ramp):
    """Independent named-field summary replaces the superseded positional indexing."""
    a = np.genfromtxt(path, delimiter=",", names=True)
    if a.dtype.names != HEADER or a.ndim != 1 or not len(a):
        raise ValueError(f"Invalid Yuan trace schema: {path.name}")
    if not all(np.all(np.isfinite(a[key])) for key in HEADER):
        raise ValueError(f"Nonfinite Yuan trace: {path.name}")
    if not np.array_equal(a["k"], np.arange(len(a))) or not np.allclose(
        a["time_s"], np.arange(len(a)) * T, rtol=0, atol=1e-15
    ):
        raise ValueError(f"Invalid Yuan sample clock: {path.name}")
    if not np.all(np.isin(a["clipped"], [0, 1])):
        raise ValueError(f"Invalid saturation flag: {path.name}")
    s = a[a["time_s"] >= 0.01]
    tail = a[-100:]
    err = np.hypot(s["next_d"], s["next_q"] - 3)
    hits = np.flatnonzero(err > 0.06)
    # Preserve corrected archived arithmetic, including the order of subtractions.
    return dict(
        max_angle_approx_error_deg=float(
            max(abs(a["rotation"] - a["rotation_exact"])) * 180 / math.pi
        ),
        max_sensor_epoch_error_deg=float(max(abs(a["theta"] - a["theta_sample"])) * 180 / math.pi),
        peak_tracking_a=float(max(err)),
        peak_d_a=float(max(abs(s["next_d"]))),
        peak_q_above_ref_a=float(max(s["next_q"] - 3)),
        tail_rms_a=float(np.sqrt(np.mean(tail["next_d"] ** 2 + (tail["next_q"] - 3) ** 2))),
        settle_after_ramp_s=float(s["time_s"][hits[-1] + 1] - 0.01 - ramp)
        if len(hits) and hits[-1] + 1 < len(s)
        else None,
        max_native_local_a=float(max(a["local_a"])),
        max_native_global_a=float(max(a["global_a"])),
        max_command_gap_v=float(max(a["cmd_gap_v"])),
    ), a


def expected_files():
    return ("result.json", *(f"trace-{idx:02}.csv" for idx in range(96)))


def receipt(output_dir):
    return dict(
        schema="oeal.yuan-speed-epoch-receipt/1",
        source_sha256=SOURCE_SHA,
        pinned_sources=PINNED_SOURCES,
        prior_private_receipt_sha256=RECEIPT_SHA,
        obsolete_summary_sha256_not_used=OBSOLETE_SUMMARY_SHA,
        scope=(
            "Conditional prescribed rotor speed and sample epoch; "
            "source numerical/hardware reproduction open."
        ),
        scientific_acceptance="not_evaluated",
        hardware_acceptance="not_evaluated",
        output_sha256={name: sha256(output_dir / name) for name in expected_files()},
    )


def verify_output(output_dir):
    manifest = json.loads((output_dir / "provenance.json").read_text(encoding="utf-8"))
    if manifest != receipt(output_dir):
        raise ValueError("Yuan evidence provenance or output digest mismatch")
    results = json.loads((output_dir / "result.json").read_text(encoding="utf-8"))
    if not isinstance(results, list) or len(results) != 96:
        raise ValueError("Missing Yuan case")
    for idx, (r, case) in enumerate(zip(results, case_grid(), strict=True)):
        ramp, beta, mismatch, mode, bus = case
        if tuple(r[k] for k in ("ramp_s", "beta", "mismatch", "mode", "bus")) != case:
            raise ValueError(f"Yuan case order or configuration mismatch: {idx}")
        metrics, a = named_metrics(output_dir / f"trace-{idx:02}.csv", ramp)
        if (
            len(a) != r["ticks"]
            or len(a) != round((0.01 + ramp + 0.03) / T)
            or int(sum(a["clipped"])) != r["clips"]
        ):
            raise ValueError(f"Yuan sample/saturation count mismatch: {idx}")
        if any(r[k] != v for k, v in metrics.items()):
            raise ValueError(f"Yuan corrected summary mismatch: {idx}")
        if metrics["max_native_local_a"] > 1e-7:
            raise ValueError(f"Yuan native held-step mismatch: {idx}")

        # Independent phase oracle: trapezoids split at linear-ramp breaks.
        def speed(t, ramp=ramp):
            return W0 + (W1 - W0) * min(1.0, max(0.0, (t - 0.01) / ramp))

        def phase(a, b, ramp=ramp, speed=speed):
            cuts = [a] + [t for t in (0.01, 0.01 + ramp) if a < t < b] + [b]
            return sum(
                (v - u) * (speed(u) + speed(v)) / 2
                for u, v in zip(cuts[:-1], cuts[1:], strict=True)
            )

        for row in a:
            t = row["time_s"]
            exact = phase(t, t + 2 * T)
            epoch = phase(t - T, t) if mode == "stale" else 0.0
            if (
                max(
                    abs(row["omega"] - speed(t)),
                    abs(row["theta"] - phase(0, t)),
                    abs(row["theta"] - row["theta_sample"] - epoch),
                    abs(row["rotation_exact"] - exact),
                    abs(row["rotation"] - (exact if mode == "exact_phase" else 2 * speed(t) * T)),
                )
                > 1e-10
            ):
                raise ValueError(f"Yuan speed/phase epoch mismatch: {idx}")
        # In every current-angle epoch, Park uses the declared angle sample.
        i = a["id"] + 1j * a["iq"]
        measured = a["measured_d"] + 1j * a["measured_q"]
        if np.max(abs(measured - i * np.exp(1j * (a["theta"] - a["theta_sample"])))) > 1e-10:
            raise ValueError(f"Yuan measured frame mismatch: {idx}")
        stationary = (a["raw_d"] + 1j * a["raw_q"]) * np.exp(1j * a["theta_sample"])
        expected_stage = stationary / np.maximum(1.0, abs(stationary) / (bus / math.sqrt(3)))
        staged = a["staged_alpha"] + 1j * a["staged_beta"]
        if np.max(abs(staged - expected_stage)) > 1e-10:
            raise ValueError(f"Yuan radial voltage stage mismatch: {idx}")
        if (
            np.max(abs((a["next_d"] + 1j * a["next_q"]) - (a["oracle_d"] + 1j * a["oracle_q"])))
            > 2e-7
        ):
            raise ValueError(f"Yuan global native trace mismatch: {idx}")
        expected = 6 * np.abs(np.sin((a["theta"] - a["theta_sample"]) / 2))
        if np.max(np.abs(np.abs(i - 3j) - expected) - np.abs(measured - 3j)) > 1e-10:
            raise ValueError(f"Yuan stale angle geometry mismatch: {idx}")
    if sum(r["ticks"] for r in results) != 67704:
        raise ValueError("Yuan corrected total sample count mismatch")
    return results


def run_benchmark(source_pdf, output_dir):
    source = load_bound_source(source_pdf)
    output_dir.mkdir(parents=True, exist_ok=False)
    quadrature = leggauss(12)
    results = []
    for idx, case in enumerate(case_grid()):
        r, rows = run(*case, source, quadrature)
        path = output_dir / f"trace-{idx:02}.csv"
        with path.open("x", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(HEADER)
            w.writerows(rows)
        metrics, _ = named_metrics(path, case[0])
        r.update(metrics)
        results.append(r)
    (output_dir / "result.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    (output_dir / "provenance.json").write_text(
        json.dumps(receipt(output_dir), indent=2) + "\n", encoding="utf-8"
    )
    return verify_output(output_dir)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--verify-only", action="store_true", help="read and verify existing evidence only"
    )
    args = parser.parse_args(argv)
    try:
        if args.verify_only:
            load_bound_source(args.source_pdf)
            rs = verify_output(args.output_dir)
        else:
            rs = run_benchmark(args.source_pdf, args.output_dir)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(
        "PASS",
        len(rs),
        sum(r["ticks"] for r in rs),
        max(r["max_native_local_a"] for r in rs),
        max(r["max_native_global_a"] for r in rs),
        max(r["max_command_gap_v"] for r in rs),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
