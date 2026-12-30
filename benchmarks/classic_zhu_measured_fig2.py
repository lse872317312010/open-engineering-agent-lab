"""Zhu/Howe Fig2 actual measured display versus separately calibrated finite harmonic."""

import argparse
import hashlib
import json
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from benchmarks.classic_paper_components import load

SHA = "0b0d96cee6828b13c12757af3fca65808f3d6fafd069be89e3a1683adfde95db"
# Coordinates in crop of exact 300dpi p408. Analytical solid line associations
# fixed by direct local visual inspection; overlapping markers excluded.
TRAIN = ((186, 403.5), (268, 489.0), (349, 582.5), (390, 540.0))
HELD_ANALYTICAL = ((227, 439.5), (512, 121.5), (553, 79.0), (634, 175.0), (675, 225.5))
# Distinct black measured disks and hollow FEM squares at labeled marker positions.
PAIRS = (
    (126, 376, 360),
    (166, 409, 382),
    (208, 446, 409),
    (248, 488, 444),
    (290, 535, 499),
    (330, 565, 537),
    (572, 100, 126),
    (613, 128, 167),
    (653, 176, 222),
    (694, 220, 255),
    (735, 257, 282),
)


def image(pdf):
    from PIL import Image

    with tempfile.TemporaryDirectory() as d:
        prefix = Path(d) / "fig"
        subprocess.run(
            ["pdftoppm", "-f", "3", "-l", "3", "-r", "300", "-png", str(pdf), str(prefix)],
            capture_output=True,
            check=True,
        )
        im = np.asarray(Image.open(f"{prefix}-3.png").convert("L"))
    if im.shape != (3300, 2550):
        raise ValueError("raster calibration geometry differs")
    return im[255:915, 300:1190]


def read_point(im, x, y, kind, uncertainty):
    # Guard source visible ink inside reviewed local patch, not arbitrary image data.
    width = 3 if kind == "analytical" else 10
    yy = int(round(y))
    patch = im[yy - width : yy + width + 1, x - width : x + width + 1]
    ink = int(np.count_nonzero(patch < 130))
    if ink < 3:
        raise ValueError("source point visibility differs")
    # Calibrated x axis 43–855px =0–10°; y axis 41–622px = +6 to −6Nm.
    deg = (x - 43) / 81.2
    torque = (331.5 - y) / (581 / 12)
    return dict(
        kind=kind,
        pixel_xy=[x, y],
        angle_deg=deg,
        torque_nm=torque,
        source_interval_nm=[torque - uncertainty, torque + uncertainty],
        ink=ink,
    )


def features(deg):
    # Source displayed period 10deg. Specific motor slot/pole combination not given.
    return np.sin(np.arange(1, 4) * math.tau * deg / 10)


def run(pdf):
    pdf = Path(pdf)
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong source PDF")
    im = image(pdf)
    training = [read_point(im, x, y, "analytical", 0.12) for x, y in TRAIN]
    held = [read_point(im, x, y, "analytical", 0.12) for x, y in HELD_ANALYTICAL]
    measured = [read_point(im, x, y, "measured", 0.25) for x, y, _ in PAIRS]
    fe = [read_point(im, x, y, "FE", 0.25) for x, _, y in PAIRS]
    A = np.array([features(a["angle_deg"]) for a in training])
    Y = np.array([a["torque_nm"] for a in training])
    w = np.linalg.pinv(A)
    amp = w @ Y
    m = load("zhu_cogging")
    max_compiler = 0.0
    for a in training + held + measured + fe:
        f = features(a["angle_deg"])
        pred = m.step(
            dict(
                k1=float(amp[0] / 0.02),
                k2=float(amp[1] / 0.01),
                k3=float(amp[2] / 0.005),
                s1=float(f[0]),
                s2=float(f[1]),
                s3=float(f[2]),
            ),
            {},
        )["outputs"]["torque_norm"]
        max_compiler = max(max_compiler, abs(pred - f @ amp))
        # For exact fixed anchor x coordinates, linear coefficient fit gives exact
        # training y-box propagation. Add conservative angle derivative bound.
        width = 0.12 * float(np.sum(abs(f @ w)))
        maxcoeff = abs(amp) + 0.12 * np.sum(abs(w), axis=1)
        width += 0.03 * math.tau / 10 * float(np.dot(np.arange(1, 4), maxcoeff))
        lo, hi = a["source_interval_nm"]
        a.update(
            predicted_nm=pred,
            prediction_box_nm=[pred - width, pred + width],
            center_in_source_box=bool(lo <= pred <= hi),
            propagated_box_overlap=bool(lo <= pred + width and hi >= pred - width),
        )
    paired = []
    for a, b in zip(measured, fe, strict=True):
        lo, hi = a["source_interval_nm"]
        x, y = b["source_interval_nm"]
        paired.append(
            dict(
                angle_deg=a["angle_deg"],
                measured_minus_FE_nm=a["torque_nm"] - b["torque_nm"],
                source_box_overlap=bool(lo <= y and x <= hi),
            )
        )
    return dict(
        source_sha256=SHA,
        doi="10.1109/60.900501",
        source="Fig2 p408 original measured/FE/analytical visible display",
        assumed_period_deg=10,
        conditional_Nc=36,
        harmonic_amplitudes_nm=amp.tolist(),
        independent_fit_coefficient_max_nm=float(
            np.max(abs(amp - np.linalg.lstsq(A, Y, rcond=None)[0]))
        ),
        train_rank=int(np.linalg.matrix_rank(A)),
        condition_number=float(np.linalg.cond(A)),
        training=training,
        held_analytical=held,
        held_measured=measured,
        held_FE=fe,
        measured_FE_pairs=paired,
        max_compiler_difference_nm=max_compiler,
        generated_samples=len(training + held + measured + fe),
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source-pdf", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    Path(a.out).write_text(
        json.dumps(run(a.source_pdf), indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()
