"""Liu Fig10 source estimator cooling fractions and baseline ambiguity."""

import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path

import numpy as np

from oeal.multiphysics import rk4

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.1109/TIE.2010.2054055"
PDF_SHA = "e339efb216a6a3a749e80cbe289913ddb115b83257989a96976008460ff0d6a5"
PDF_BYTES = 2178487
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
# Original Fig10 visible data-tip labels, chosen at different local estimator
# display times. These are not means or a continuous heater/cool-down trace.
LABELS = {
    "R_ohm": ([0.3659, 0.4638, 0.4017], 0.00005),
    "psi_mWb": ([78.57, 76.85, 78.16], 0.005),
    "Ld_mH": ([3.661, 3.747, 3.959], 0.0005),
}
TEXT = {"R_ohm": ([0.366, 0.464, 0.402], 0.0005), "psi_mWb": ([78.6, 76.9, 78.2], 0.05)}
# Exact 3 px/point raster p8; 3 selected original square markers per panel
# and printed axis ticks, manually reviewed. Value axis ylower,yupper.
MARKS = {
    "R_ohm": ([(365, 1433), (344, 1350), (589, 1403)], 1658.0, 1320.0, 0.1, 0.5),
    "psi_mWb": ([(359, 1792), (380, 1907), (740, 1819)], 2097.0, 1762.0, 74.0, 79.0),
    "Ld_mH": ([(1473, 374), (1180, 328), (1169, 215)], 513.0, 194.0, 3.4, 4.0),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _span(x):
    x = list(x)
    return [float(min(x)), float(max(x))]


def rounding(vals, half):
    return [[v - half, v + half] for v in vals]


def fractions(boxes):
    if len(boxes) != 3 or any(
        len(a) != 2 or not all(math.isfinite(x) for x in a) or a[0] > a[1] for a in boxes
    ):
        raise ValueError("invalid source parameter intervals")
    b, h, c = boxes
    # Avoid division if heating difference could cross zero anywhere.
    if h[0] <= b[1] and b[0] <= h[1]:
        return None
    return _span((cc - bb) / (hh - bb) for bb, hh, cc in itertools.product(*boxes))


def tau_box(q):
    if q is None or not 0 < q[0] <= q[1] < 1:
        return None
    return [-9 / math.log(q[0]), -9 / math.log(q[1])]


def summarize(boxes):
    q = fractions(boxes)
    return dict(intervals=boxes, normalized_cooling_fraction=q, apparent_tau_min=tau_box(q))


def overlap(a, b):
    if a is None or b is None:
        return None
    return max(a[0], b[0]) <= min(a[1], b[1])


def source_geometry(path):
    import fitz

    p = Path(path).absolute()
    if not p.is_file() or p.resolve() != p or p.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked Liu PDF required")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA or not raw.startswith(b"%PDF-"):
        raise ValueError("Liu original source PDF identity differs")
    with fitz.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 12:
            raise ValueError("source edition differs")
        pix = doc[7].get_pixmap(matrix=fitz.Matrix(3, 3), colorspace=fitz.csGRAY)
        a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    if a.shape != (2376, 1836):
        raise ValueError("source raster dimensions differ")
    out = {}
    for name, (marks, ylo, yhi, vlo, vhi) in MARKS.items():
        boxes = []
        for i, (x, y) in enumerate(marks):
            if np.count_nonzero(a[y - 4 : y + 5, x - 4 : x + 5] < 100) < 50:
                raise ValueError("source filled marker visibility differs")
            # Conservative ±3 px independent marker/tick calibration.
            box = _span(
                vlo + (z - yy) * (vhi - vlo) / (z - t)
                for z in (ylo - 3, ylo + 3)
                for t in (yhi - 3, yhi + 3)
                for yy in (y - 3, y + 3)
            )
            if not box[0] <= LABELS[name][0][i] <= box[1]:
                raise ValueError("printed figure value outside source marker aperture")
            boxes.append(box)
        out[name] = summarize(boxes)
    return out


def apparent_response(labels, common_tau=8.0):
    if common_tau <= 0 or not math.isfinite(common_tau):
        raise ValueError("invalid illustrative common time constant")
    # Exact central data-tip values; not thermometry or true physical states.
    b, hot, cold = map(
        np.asarray, zip(*(labels[k][0] for k in ("R_ohm", "psi_mWb", "Ld_mH")), strict=True)
    )
    q = (cold - b) / (hot - b)
    # Baseline-fixed common factor cannot match R and flux exactly.
    # Select LS coefficient over two dimensionless residuals (equal weights).
    fit_q = float(np.mean(q[:2]))
    tau_sep = -9 / np.log(q[:2])
    common_fixed = b + fit_q * (hot - b)
    # Counter-witness: same shared tau with unknown, channel-specific asymptote.
    k = math.exp(-9 / common_tau)
    free_base = (cold - k * hot) / (1 - k)
    pred = free_base + (hot - free_base) * k
    state = np.ones(3)
    # Existing OEAL RK4 on normalized display response, time in minutes.
    # First two separate baseline-fixed effects; third shared normalized.
    rates = np.array([1 / tau_sep[0], 1 / tau_sep[1], 1 / common_tau])
    dt = 0.01
    err = 0.0
    for n in range(900):
        state = rk4(lambda _, x: -rates * x, n * dt, state, dt)
        err = max(err, float(np.max(abs(state - np.exp(-rates * (n + 1) * dt)))))
    native_free = free_base + (hot - free_base) * state[2]
    return dict(
        central_fraction=dict(zip(("R_ohm", "psi_mWb", "Ld_mH"), map(float, q), strict=True)),
        separate_apparent_tau_min=list(map(float, tau_sep)),
        common_fixed_baseline_factor=fit_q,
        common_fixed_baseline_prediction=list(map(float, common_fixed[:2])),
        common_fixed_baseline_residual=list(map(float, common_fixed[:2] - cold[:2])),
        free_asymptote_common_tau_min=common_tau,
        free_asymptotes=list(map(float, free_base)),
        free_asymptote_predicted=list(map(float, pred)),
        free_asymptote_error_max=float(np.max(abs(pred - cold))),
        native_normalized_steps=900,
        native_step_min=dt,
        independent_analytic_error=err,
        native_free_asymptote_error_max=float(np.max(abs(native_free - cold))),
    )


def build(path):
    if sha((ROOT / "src/oeal/multiphysics.py").read_bytes()) != CORE_SHA:
        raise ValueError("reviewed OEAL RK4 identity differs")
    geo = source_geometry(path)
    label = {k: summarize(rounding(*v)) for k, v in LABELS.items()}
    text = {k: summarize(rounding(*v)) for k, v in TEXT.items()}
    comparisons = {
        k: overlap(
            v["R_ohm"]["normalized_cooling_fraction"], v["psi_mWb"]["normalized_cooling_fraction"]
        )
        for k, v in (
            ("marker_geometry", geo),
            ("data_tip_rounding", label),
            ("prose_rounding", text),
        )
    }
    return dict(
        schema="oeal.classic-liu-fig10-cooling/1",
        doi=DOI,
        source_pdf_sha256=PDF_SHA,
        benchmark_sha256=sha(Path(__file__).read_bytes()),
        native_code_sha256=CORE_SHA,
        source_data_tip_values={k: v[0] for k, v in LABELS.items()},
        source_prose_values={k: v[0] for k, v in TEXT.items()},
        source_condition_minutes=[0, 20, 29],
        data_tip_local_display_time_s={
            "R_ohm": [5.416, 4.583, 14.17],
            "psi_mWb": [4.583, 5.416, 19.58],
            "Ld_mH": [16.25, 5.833, 5.416],
        },
        marker_geometry=geo,
        data_tip_rounding=label,
        prose_rounding=text,
        common_factor_interval_overlap=comparisons,
        conditional_display_response=apparent_response(LABELS),
        scope=(
            "source Fig10 estimated parameters at discrete heating/cooling conditions, "
            "not actual temperatures or physical thermal node identification"
        ),
        scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    data = json.dumps(build(a.source_pdf), sort_keys=True, indent=2, allow_nan=False) + "\n"
    with a.out.open("x", encoding="utf8") as f:
        f.write(data)


if __name__ == "__main__":
    main()
