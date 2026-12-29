"""Huo single-sample dual-update lifted response witness (DOI 10.15938/j.emc.2024.09.014).

Uses the seven pinned local files and reviewed Huo transcription, not a fetched PDF.
The 50 us synthetic locked-shaft hold schedule and PI gains are hypotheses; actual
source motor parameters, normalization, controller timing, and PWM latch behavior
remain unverified. Closed-loop -3 dB bandwidth is normalized to each DC gain;
closed-loop phase is not a gain or phase margin. No author raw data are used.
No source download or output creation on import. SciPy provides brentq.
"""

import argparse
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path

import numpy as np
from scipy.optimize import brentq

from benchmarks.ab_hd import hold
from benchmarks.huo_paper_binding import CITATION, SOURCE, normalized_tan, spec
from oeal.algorithm_model import compile_model
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.models import MotorParameters
from oeal.paper_source import ingest_source

REPO = Path(__file__).resolve().parents[1]
PINNED_SOURCES = {
    "benchmarks/huo_paper_binding.py": (
        "cf2bdcf06f9b66becf6d1709ff58b207a322279444e1a71afcce0087e8d77625"
    ),
    "benchmarks/ab_hd.py": ("5055d61ae0ecceb89d2eb3e43d5c2512cb54399804935520e44467181f743045"),
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "examples/paper/huo_paper_binding.md": (
        "d7961d4397baabbedb6e6b0505226e378a3d4b0242c1fc64cb3afd94fb42360b"
    ),
    "src/oeal/current_control.py": (
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/models/pmsm.py": ("494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"),
}
T = 50e-6
H = T / 2
L = 0.0005
BUS = 48.0
LIM = BUS / math.sqrt(3)


def load_bound_model():
    """Validate the exact reviewed source binding and native helper dependencies."""
    for relative, expected in PINNED_SOURCES.items():
        actual = hashlib.sha256((REPO / relative).read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError(f"Pinned Huo benchmark source mismatch: {relative}: {actual}")
    src = ingest_source(SOURCE, citation=CITATION, source_kind="transcription")
    return compile_model(spec(src), src)


def exact(i, u, t, R):
    a = math.exp(-R / L * t)
    return a * i - u * math.expm1(-R / L * t) / R


def step(s, r, Td, R, w, y, mode):
    i, z, p = s
    kp = L * w
    ki = R * w
    d = Td
    z1 = z + ki * (T if mode == "single" else H) * (r - i)
    u = kp * (r - i) + z1
    if mode == "single":
        v = u
        z2 = z1
    elif mode == "axis":
        recon = i + y * (r - i)
        z2 = z1 + ki * H * (r - recon)
        v = kp * (r - recon) + z2
    elif mode == "literal":
        recon = i + y * r  # id=0, literal printed q error reference minus id
        z2 = z1 + ki * H * (r - recon)
        v = kp * (r - recon) + z2
    else:
        raise ValueError(mode)
    return np.array([exact(exact(exact(i, p, d, R), u, H, R), v, H - d, R), z2, v])


def matrices(d, R, w, y, mode):
    A = np.column_stack([step(e, 0, d, R, w, y, mode) for e in np.eye(3)])
    B = step(np.zeros(3), 1, d, R, w, y, mode)
    return A, B


def calc(d, R, w, y, mode, freq):
    A, B = matrices(d, R, w, y, mode)
    z = np.exp(2j * np.pi * np.asarray(freq) * T)
    eye = np.eye(3)
    return np.linalg.solve(z[..., None, None] * eye - A, B[..., None])[..., 0, 0]


def summary(d, R, w, y, mode):
    A, B = matrices(d, R, w, y, mode)
    rho = float(max(abs(np.linalg.eigvals(A))))
    dc = calc(d, R, w, y, mode, [0.0])[0]
    if rho >= 1 or abs(dc) < 1e-10:
        return dict(rho=rho, dc=float(dc.real), bw=None, peak=None)
    f = np.geomspace(1, 9999, 600)
    mag = abs(calc(d, R, w, y, mode, f)) / abs(dc)
    ids = np.flatnonzero(mag <= 2**-0.5)
    bw = None
    if len(ids) and ids[0] > 0:
        j = ids[0]
        bw = brentq(
            lambda a: abs(calc(d, R, w, y, mode, [a])[0]) / abs(dc) - 2**-0.5, f[j - 1], f[j]
        )
    g = calc(d, R, w, y, mode, [653, 821, 1250, 1370])
    return dict(
        rho=rho,
        dc=float(dc.real),
        bw=bw,
        peak=float(max(mag)),
        gains=[float(abs(v)) for v in g],
        phase_deg=[float(np.angle(v, deg=True)) for v in g],
    )


def native(d, R, w, y, mode, f, *, model, N=3000):
    kp = L * w
    ki = R * w
    par = CurrentPIParameters(kp, ki, kp, ki, LIM, 15.0, 4000.0)
    motor = MotorParameters(R, L, L, 0.003, 4, 0.01)
    s = CurrentPIState()
    i = 0.0
    prev = 0.0
    sx = np.zeros(3)
    amp = 0.001
    rows = []
    for k in range(N):
        t = k * T
        r = amp * math.sin(2 * math.pi * f * t)
        q = current_control_step(
            par,
            s,
            reference_d_a=0,
            reference_q_a=r,
            measured_d_a=0,
            measured_q_a=i,
            period_s=T if mode == "single" else H,
        )
        u = q.vq_v
        s = q.next_state
        if mode == "single":
            v = u
        else:
            recon = model.step(
                dict(
                    id=0.0,
                    iq=i,
                    rd=0.0,
                    rq=r,
                    x=float(y),
                    y=float(y),
                    td=0.0,
                    tql=normalized_tan(r),
                    tqa=normalized_tan(r - i),
                )
            )["outputs"]["iq2_" + mode]
            q = current_control_step(
                par,
                s,
                reference_d_a=0,
                reference_q_a=r,
                measured_d_a=0,
                measured_q_a=recon,
                period_s=H,
            )
            v = q.vq_v
            s = q.next_state
        # Source small-signal boundary; hard fail if clip instead of hiding nonlinearity.
        if abs(u) >= LIM or abs(v) >= LIM:
            raise RuntimeError("unexpected clip")
        j = hold(1j * i, 1j * prev, d, motor).imag
        j = hold(1j * j, 1j * u, H, motor).imag
        j = hold(1j * j, 1j * v, H - d, motor).imag
        sx = step(sx, r, d, R, w, y, mode)
        rows.append([k, t, r, i, j, u, v, prev, sx[0], abs(j - sx[0])])
        i, prev = j, v
    data = np.array(rows)
    # LSTSQ amplitude and phase on sample epochs, no time shift between sample and output.
    tail = data[N // 2 :]
    ang = 2 * np.pi * f * tail[:, 1]
    basis = np.column_stack([np.sin(ang), np.cos(ang), np.ones(len(tail))])
    p = np.linalg.lstsq(basis, tail[:, 3], rcond=None)[0]
    g = (p[0] + 1j * p[1]) / amp
    expected = calc(d, R, w, y, mode, [f])[0]
    return dict(
        d_us=d * 1e6,
        R=R,
        w=w,
        y=y,
        mode=mode,
        f=f,
        gain=float(abs(g)),
        phase=float(np.angle(g, deg=True)),
        oracle_gain=float(abs(expected)),
        oracle_phase=float(np.angle(expected, deg=True)),
        complex_error=float(abs(g - expected)),
        max_current_diff=float(max(data[:, 9])),
    ), rows


def run_benchmark(output_dir: Path) -> None:
    """Replay all conditional cases into a new directory after validating the pins."""
    model = load_bound_model()
    output_dir.mkdir(parents=True, exist_ok=False)
    allcases = []
    for R, d, w, y, mode in itertools.product(
        [0.1, 0.2, 1.0],
        [0.0, 5e-6, 15e-6, 25e-6],
        [2 * math.pi * f for f in [400, 800, 1250, 1800, 2600]],
        [0.1, 0.5, 0.9],
        ["single", "axis", "literal"],
    ):
        if mode == "single" and y != 0.1:
            continue
        allcases.append(dict(R=R, d_us=d * 1e6, w=w, y=y, mode=mode, **summary(d, R, w, y, mode)))
    (output_dir / "grid.json").write_text(json.dumps(allcases, indent=2), encoding="utf-8")
    # Fit exact target bandwidth for multiple plausible unknowns; preserve non-unique gain fits.
    fits = []
    for R, d, y, mode, target in itertools.product(
        [0.1, 1.0], [0.0, 15e-6, 25e-6], [0.1, 0.5, 0.9], ["axis", "literal"], [1250.0, 1370.0]
    ):
        # first crossing at fixed target and check whether global first -3dB crossing really matches
        def func(w, d=d, R=R, y=y, mode=mode, target=target):
            g = calc(d, R, w, y, mode, [0.0, target])
            return abs(g[1] / g[0]) - 2**-0.5

        ws = np.geomspace(100, 30000, 80)
        for a, b in zip(ws[:-1], ws[1:], strict=True):
            if func(a) * func(b) > 0:
                continue
            w = brentq(func, a, b)
            result = summary(d, R, w, y, mode)
            if result["bw"] is not None and abs(result["bw"] - target) < 1:
                fits.append(dict(R=R, d_us=d * 1e6, w=w, y=y, mode=mode, target=target, **result))
    (output_dir / "fits.json").write_text(json.dumps(fits, indent=2), encoding="utf-8")
    selected = []
    # Compare feedback modes/delays at matched bandwidth plus same-controller fixed gain.
    for d in [0, 25e-6]:
        for mode in ["single", "axis", "literal"]:
            for y in [0.1] if mode == "single" else [0.1, 0.9]:
                for f in [1250, 1370]:
                    selected.append((d, 0.2, 2 * math.pi * 1250, y, mode, f))
    for target in [1250.0, 1370.0]:
        x = [a for a in fits if a["target"] == target and a["mode"] == "axis" and a["y"] == 0.5]
        for a in [x[0], x[-1]]:
            selected.append((a["d_us"] * 1e-6, a["R"], a["w"], a["y"], a["mode"], target))
    metrics = []
    for n, c in enumerate(selected):
        p, rows = native(*c, model=model, N=2000)
        metrics.append(p)
        with (output_dir / f"trace-{n:02}.csv").open("w", encoding="utf-8", newline="") as f:
            wr = csv.writer(f)
            wr.writerow(
                (
                    "k time_s ref_a sampled_i_a terminal_i_a first_v second_v prior_v "
                    "exact_linear_next_a absolute_error_a"
                ).split()
            )
            wr.writerows(rows)
    (output_dir / "native.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(
        len(allcases),
        len(fits),
        len(metrics),
        max(a["complex_error"] for a in metrics),
        max(a["max_current_diff"] for a in metrics),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        run_benchmark(args.output_dir)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
