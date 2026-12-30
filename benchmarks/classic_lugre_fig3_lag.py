"""LuGre source Fig3 prescribed-velocity friction lag, not a hardware replay."""

import argparse
import hashlib
import json
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from benchmarks.classic_paper_components import load, lugre_features

ROOT = Path(__file__).resolve().parents[1]
PDF_SHA = "f9916aa030348ae2eb2a42b29b05b179f9a89a8eda47881f7ef26136fe5cfc7a"
DOI = "10.1109/9.376053"
PDF_SIZE = 2783197
DT = 0.0001
FREQUENCIES = (1, 10, 25)
# Visually inferred velocity support, not source-specified excitation values.
CENTER, AMPLITUDE = 0.0015, 0.0011
CORE = {
    "benchmarks/classic_paper_components.py": (
        "a5cd8b637eccf37aba84153a74f0935a707f84413219dcc3807fe430ae2199aa"
    ),
    "examples/paper/classic_lugre.json": (
        "e9f67fca8892822210a3e61b568b9172e1a9864d252d8100c293c8fe6009eb42"
    ),
    "examples/paper/classic_lugre.md": (
        "ac431e36e6560673d5c52dd609e8730f0182ee7ac6d75a85e6e20cb39c38e320"
    ),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_regions(path):
    from PIL import Image

    p = Path(path).absolute()
    if not p.is_file() or p.resolve() != p or p.stat().st_size != PDF_SIZE:
        raise ValueError("exact unlinked LuGre PDF required")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA or not raw.startswith(b"%PDF-"):
        raise ValueError("LuGre PDF identity differs")
    with tempfile.TemporaryDirectory() as tmp:
        prefix = Path(tmp) / "p"
        subprocess.run(
            ["pdftoppm", "-f", "6", "-l", "6", "-r", "150", "-png", str(p), str(prefix)],
            capture_output=True,
            check=True,
        )
        pic = Image.open(f"{prefix}-6.png").convert("L")
        if pic.size != (1240, 1754):
            raise ValueError("source geometry differs")
        a = np.asarray(pic)
    # Source axes are slightly sloped. p6 origin (0 m/s,.9 N), tick 3 mm/s,
    # and force 1.4 N. Avoid the annotation arrows atop right-center loops.
    origin = np.array([112.0, 394.0])
    axes = np.column_stack(
        ((np.array([474.0, 388.0]) - origin) / 0.003, (np.array([109.0, 180.0]) - origin) / 0.5)
    )

    def vf(x, y):
        v, df = np.linalg.solve(axes, np.array([x, y]) - origin)
        return float(v), float(0.9 + df)

    vmin, vmax = vf(157, 190)[0], vf(424, 346)[0]
    rows = []
    for x, lo, hi in (
        (180, 170, 280),
        (190, 170, 280),
        (200, 185, 290),
        (280, 275, 340),
        (300, 285, 345),
        (320, 300, 350),
        (360, 325, 355),
    ):
        ys, xs = np.where(a[lo:hi, x - 2 : x + 3] < 100)
        if len(ys) < 5:
            raise ValueError("source loop aperture unreadable")
        y0, y1 = float(ys.min() + lo), float(ys.max() + lo)
        # Retain independent extrema intervals, not an entire reconstructed curve.
        points = [vf(xx, yy) for xx in (x - 5, x + 5) for yy in (y0 - 3, y0 + 3, y1 - 3, y1 + 3)]
        vband = [min(p[0] for p in points), max(p[0] for p in points)]

        def band(y, x=x):
            values = [vf(xx, yy)[1] for xx in (x - 5, x + 5) for yy in (y - 3, y + 3)]
            return [min(values), max(values)]

        low, high = band(y1), band(y0)
        rows.append(
            dict(
                velocity_interval_m_s=vband,
                source_lower_force_N=low,
                source_upper_force_N=high,
                source_width_N=[max(0.0, high[0] - low[1]), high[1] - low[0]],
            )
        )
    return dict(approximate_visible_velocity_support_m_s=[vmin, vmax], regions=rows)


def v_at(t, w):
    return CENTER - AMPLITUDE * math.cos(w * t)


def steady(v):
    return 1.0 + 0.5 * math.exp(-((v / 0.001) ** 2))


def slope(t, z, w):
    # independent physical bristle state expressed in N (sigma0*z).
    v = v_at(t, w)
    return 1e5 * v * (1 - z / steady(v))


def force(v, z):
    return z + math.sqrt(1e5) * v * (1 - z / steady(v)) + 0.4 * v


def rk_scalar(t, z, h, w):
    k1 = slope(t, z, w)
    k2 = slope(t + h / 2, z + h * k1 / 2, w)
    k3 = slope(t + h / 2, z + h * k2 / 2, w)
    k4 = slope(t + h, z + h * k3, w)
    return z + h * (k1 + 2 * k2 + 2 * k3 + k4) / 6


def periodic_start(w, h):
    t = 0.0
    z = steady(v_at(0, w))
    stop = math.tau / w
    while t < stop:
        dt = min(h, stop - t)
        z = rk_scalar(t, z, dt, w)
        t += dt
    return z


def trace(w, model):
    if w not in FREQUENCIES:
        raise ValueError("outside exact source frequency labels")
    stop = math.tau / w
    start = periodic_start(w, DT / 4)
    coarse_start = periodic_start(w, DT / 2)
    zref, zcoarse, zcomp = start, coarse_start, start
    rows = []
    error = 0.0
    ref_convergence = 0.0
    epoch_error = 0.0
    wrong_new_state_error = 0.0
    for k in range(math.floor(stop / DT)):
        t = k * DT
        v = v_at(t, w)
        result = model.step(lugre_features(v), {"zn": zcomp / 1.5})
        f = 1.5 * result["outputs"]["force_norm"]
        next_z = 1.5 * result["state"]["zn"]
        error = max(error, abs(f - force(v, zcomp)))
        physical_next = steady(v) + (zcomp - steady(v)) * math.exp(-1e5 * v / steady(v) * DT)
        epoch_error = max(epoch_error, abs(next_z - physical_next))
        wrong_new_state_error = max(wrong_new_state_error, abs(f - force(v, next_z)))
        ref_convergence = max(ref_convergence, abs(force(v, zref) - force(v, zcoarse)))
        rows.append((t, v, f, force(v, zref), steady(v) + 0.4 * v))
        for j in range(4):
            zref = rk_scalar(t + j * DT / 4, zref, DT / 4, w)
        for j in range(2):
            zcoarse = rk_scalar(t + j * DT / 2, zcoarse, DT / 2, w)
        zcomp = next_z
    return np.asarray(rows), dict(
        samples=len(rows),
        period_s=DT,
        initial_bristle_force_N=start,
        compiled_held_force_error_N=error,
        compiled_held_update_error_N=epoch_error,
        independent_reference_convergence_N=ref_convergence,
        wrong_new_state_force_max_error_N=wrong_new_state_error,
        continuous_vs_compiled_max_force_error_N=max(abs(r[2] - r[3]) for r in rows),
    )


def _range(a):
    a = list(a)
    return [float(min(a)), float(max(a))]


def implied_width(rows, velocity):
    # Independently interpolate the same v on rising/falling stroke.
    n = int(np.argmax(rows[:, 1])) + 1
    up, down = rows[:n], rows[n - 1 :][::-1]
    if not max(up[0, 1], down[0, 1]) <= velocity <= min(up[-1, 1], down[-1, 1]):
        raise ValueError("velocity outside resolved two-stroke support")
    ans = []
    for col in (2, 3):
        rising = float(np.interp(velocity, up[:, 1], up[:, col]))
        falling = float(np.interp(velocity, down[:, 1], down[:, col]))
        ans.append([rising, falling])
    memoryless = steady(velocity) + 0.4 * velocity
    ans.append([memoryless, memoryless])
    return ans


def overlap(a, b):
    return max(a[0], b[0]) <= min(a[1], b[1])


def build(path):
    source = source_regions(path)
    for name, digest in CORE.items():
        if sha((ROOT / name).read_bytes()) != digest:
            raise ValueError("reviewed component differs")
    model = load("lugre")
    traces = {}
    summaries = {}
    for w in FREQUENCIES:
        a, s = trace(w, model)
        traces[w] = a
        summaries[str(w)] = s
    for row in source["regions"]:
        vb = row["velocity_interval_m_s"]
        # Center and aperture edges, not a certified interval enclosure.
        outcomes = {
            w: [implied_width(traces[w], v) for v in (vb[0], sum(vb) / 2, vb[1])]
            for w in FREQUENCIES
        }
        # Outer extrema at each common velocity (not across different v).
        low = _range(min(min(outcomes[w][i][1]) for w in FREQUENCIES) for i in range(3))
        high = _range(max(max(outcomes[w][i][1]) for w in FREQUENCIES) for i in range(3))
        widths = _range(
            max(max(outcomes[w][i][1]) for w in FREQUENCIES)
            - min(min(outcomes[w][i][1]) for w in FREQUENCIES)
            for i in range(3)
        )
        row.update(
            continuous_outer_lower_N=low,
            continuous_outer_upper_N=high,
            continuous_outer_width_N=widths,
            lower_overlap=overlap(low, row["source_lower_force_N"]),
            upper_overlap=overlap(high, row["source_upper_force_N"]),
            width_overlap=overlap(widths, row["source_width_N"]),
            quasistatic_width_overlap=overlap([0.0, 0.0], row["source_width_N"]),
            center_widths_N={
                str(w): {
                    "compiled": abs(outcomes[w][1][0][0] - outcomes[w][1][0][1]),
                    "continuous": abs(outcomes[w][1][1][0] - outcomes[w][1][1][1]),
                    "memoryless": abs(outcomes[w][1][2][0] - outcomes[w][1][2][1]),
                    "continuous_increasing_minus_decreasing": outcomes[w][1][1][0]
                    - outcomes[w][1][1][1],
                }
                for w in FREQUENCIES
            },
        )
    return dict(
        schema="oeal.classic-lugre-fig3-lag/1",
        doi=DOI,
        source_pdf_sha256=PDF_SHA,
        benchmark_sha256=sha(Path(__file__).read_bytes()),
        component_hashes=CORE,
        source=source,
        assumed_velocity_center_m_s=CENTER,
        assumed_velocity_amplitude_m_s=AMPLITUDE,
        frequencies_rad_s=list(FREQUENCIES),
        native=summaries,
        counts={
            key: sum(r[key] for r in source["regions"])
            for key in (
                "lower_overlap",
                "upper_overlap",
                "width_overlap",
                "quasistatic_width_overlap",
            )
        },
        scope=(
            "author numerical simulation of Hess-Soom, inferred excitation support only; "
            "no measured hardware"
        ),
        scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    text = json.dumps(build(args.source_pdf), sort_keys=True, indent=2, allow_nan=False) + "\n"
    with args.out.open("x", encoding="utf8") as f:
        f.write(text)


if __name__ == "__main__":
    main()
