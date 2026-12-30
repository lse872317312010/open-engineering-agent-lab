"""LuGre Eq10/11 Fig8 source position-control limit-cycle witness."""

import argparse
import hashlib
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

SHA = "f9916aa030348ae2eb2a42b29b05b179f9a89a8eda47881f7ef26136fe5cfc7a"
DOI = "10.1109/9.376053"
ROOT = Path(__file__).resolve().parents[1]
PINS = (
    (
        "src/oeal/multiphysics.py",
        "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    ),
    (
        "benchmarks/classic_lugre_velocity.py",
        "8af9c3afde080e6c2602cddcdf4514d95a08b1175b2f0bc34f759addefb47242",
    ),
)
# Directly reviewed Fig8 anchors, page7 300dpi crop. Avoid arrows, axis
# and reference line; no calibration to native curve.
MARKS = (
    (72, 52),
    (110, 290),
    (150, 176),
    (230, 238),
    (310, 192),
    (380, 234),
    (490, 192),
    (560, 233),
    (640, 192),
    (710, 232),
)


def guard(pdf):
    p = Path(pdf)
    if p.resolve() != p.absolute() or not p.is_file() or p.stat().st_size != 2783197:
        raise ValueError("wrong LuGre PDF")
    if hashlib.sha256(p.read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong LuGre PDF")


def core_guard():
    for name, sha in PINS:
        p = ROOT / name
        if p.resolve() != p or hashlib.sha256(p.read_bytes()).hexdigest() != sha:
            raise ValueError("reviewed LuGre core differs")


def source(pdf):
    guard(pdf)
    from PIL import Image

    with tempfile.TemporaryDirectory() as td:
        out = str(Path(td) / "fig")
        subprocess.run(
            ["pdftoppm", "-f", "7", "-l", "7", "-r", "300", "-png", str(pdf), out],
            check=True,
            capture_output=True,
        )
        im = np.asarray(Image.open(out + "-7.png").convert("L"))[620:1200, 300:1080]
        rows = []
        for x, y in MARKS:
            if np.count_nonzero(im[y - 3 : y + 4, x - 3 : x + 4] < 130) < 3:
                raise ValueError("source anchor absent")

            def t(q):
                return 100 * (q - 42) / 682

            def v(q):
                return 1.5 * (538 - q) / 486

            rows.append(
                dict(
                    time_s=t(x),
                    time_box_s=[t(x - 3), t(x + 3)],
                    position_m=v(y),
                    position_box_m=[v(y + 3), v(y - 3)],
                )
            )
        return rows


def native(times, dt_max, stiff_limit, ki=4):
    """Source zero-initial-state conditional continuous PID; native explicit RK4."""
    from benchmarks.classic_lugre_velocity import friction, rate
    from oeal.multiphysics import rk4

    x = np.zeros(4)
    t = 0.0
    count = 0
    out = []

    def rhs(t, s):
        pos, v, z, integral = s
        dz, F = friction(v, z)
        u = -6 * v - 3 * (pos - 1) - ki * integral
        return np.array([v, u - F, dz, pos - 1])

    for target in times:
        while t < target - 1e-12:
            dt = min(dt_max, stiff_limit / max(rate(x[1]), 1.0), target - t)
            x = rk4(rhs, t, x, dt)
            t += dt
            count += 1
            if count > 3000000:
                raise ValueError("native step budget exceeded")
        out.append(x.copy())
    return np.array(out), count


def independent(times, ki=4):
    """Independent force-scaled internal state, stiff Radau reference."""
    import scipy
    from scipy.integrate import solve_ivp

    try:
        from threadpoolctl import threadpool_info, threadpool_limits
    except ImportError as exc:
        raise ValueError("actual Radau replay requires optional threadpoolctl") from exc

    def rhs(t, s):
        pos, v, b, integral = s
        d = 1 + 0.5 * math.exp(-((v / 0.001) ** 2))
        db = 1e5 * (v - abs(v) * b / d)
        F = b + math.sqrt(1e5) * db / 1e5 + 0.4 * v
        return (v, -6 * v - 3 * (pos - 1) - ki * integral - F, db, pos - 1)

    def jac(t, s):
        _, v, b, _ = s
        ef = math.exp(-((v / 0.001) ** 2))
        d = 1 + 0.5 * ef
        dd = -v / (0.001**2) * ef
        av = abs(v)
        sign = math.copysign(1.0, v) if v else 0.0
        dbv = 1e5 * (1 - b * (sign / d - av * dd / d**2))
        dbb = -1e5 * av / d
        k = math.sqrt(1e5) / 1e5
        return np.array(
            [
                [0, 1, 0, 0],
                [-3, -6 - 0.4 - k * dbv, -1 - k * dbb, -ki],
                [0, dbv, dbb, 0],
                [1, 0, 0, 0],
            ]
        )

    # Scope the BLAS reduction order: importing SciPy before entering the
    # context also controls its separately loaded OpenBLAS library.
    with threadpool_limits(limits=1, user_api="blas"):
        pools = threadpool_info()
        blas = [p for p in pools if p["user_api"] == "blas"]
        if not blas or any(p["num_threads"] != 1 for p in blas):
            raise ValueError("single-thread BLAS reference unavailable")
        runtime = dict(
            numpy_version=np.__version__,
            scipy_version=scipy.__version__,
            blas_threads=1,
            blas_libraries=sorted(
                {
                    (p["internal_api"], p["version"], p.get("architecture") or "unknown")
                    for p in blas
                }
            ),
        )
        r = solve_ivp(
            rhs,
            (0, float(times[-1])),
            np.zeros(4),
            method="Radau",
            jac=jac,
            t_eval=times,
            rtol=1e-8,
            atol=1e-10,
            max_step=0.05,
        )
    if not r.success:
        raise ValueError("independent integration failed")
    x = r.y.T
    x[:, 2] /= 1e5
    return x, r.nfev, runtime


def report(pdf):
    core_guard()
    rows = source(pdf)
    # Uniform output checkpoints only; these are not original sampling conditions.
    times = np.array(sorted(set([a["time_s"] for a in rows] + list(np.arange(0.25, 100.01, 0.25)))))
    ref, nfev, runtime = independent(times)
    results = []
    for label, dt, lim, ki in (
        ("nominal_coarse", 0.002, 0.7, 4),
        ("nominal_fine", 0.001, 0.35, 4),
        ("integral_disabled", 0.002, 0.7, 0),
    ):
        x, count = native(times, dt, lim, ki)
        if ki == 4:
            compare = ref
        else:
            compare, _, negative_runtime = independent(times, ki)
            if negative_runtime != runtime:
                raise ValueError("reference runtime differs")
        for a in rows:
            ix = int(np.searchsorted(times, a["time_s"]))
            a.setdefault("predictions", {})[label] = dict(
                position_m=float(x[ix, 0]),
                center_in_source_box=bool(
                    a["position_box_m"][0] <= x[ix, 0] <= a["position_box_m"][1]
                ),
            )
        late = x[times >= 40, 0]
        results.append(
            dict(
                branch=label,
                native_steps=count,
                dt_cap_s=dt,
                max_position_error_m=float(max(abs(x[:, 0] - compare[:, 0]))),
                late_position_span_m=[float(min(late)), float(max(late))],
                anchor_matches=sum(a["predictions"][label]["center_in_source_box"] for a in rows),
            )
        )
    return dict(
        doi=DOI,
        source_sha256=SHA,
        source_fig8=rows,
        source_pid=dict(mass_kg=1, kv=6, kp=3, ki=4, reference_m=1),
        conditional_zero_initial_state=True,
        source_sampling_clock_s=None,
        reference_nfev=nfev,
        reference_runtime=runtime,
        branches=results,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def publish(pdf, out):
    out = Path(out).absolute()
    if out.resolve() != out or out.exists() or out.is_symlink():
        raise FileExistsError("fresh unlinked output required")
    data = json.dumps(report(pdf), sort_keys=True, indent=2, allow_nan=False) + "\n"
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=out.parent, prefix=".lugre-pid-", delete=False
        ) as f:
            tmp = Path(f.name)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.link(tmp, out)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    publish(a.pdf, a.output)


if __name__ == "__main__":
    main()
