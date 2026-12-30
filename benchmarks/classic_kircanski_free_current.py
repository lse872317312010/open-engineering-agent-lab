"""Kircanski Fig15/16 measured display slopes and conditional amplifier boundary."""

import argparse
import hashlib
import itertools
import json
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from oeal.multiphysics import rk4

SHA = "8c6b837c727dfae9ad005ba7f00b4d56cf3e84de5b38713d5d15921b99de76c6"
B, JMW, JC, N = 0.00064, 8e-6, 0.013, 50.0
J = JMW + JC / (N + 1) ** 2
DT = 0.0001


def read_curves(pdf):
    from PIL import Image

    with tempfile.TemporaryDirectory() as d:
        prefix = Path(d) / "source"
        subprocess.run(
            ["pdftoppm", "-f", "18", "-l", "19", "-r", "145", "-png", str(pdf), str(prefix)],
            check=True,
            capture_output=True,
        )
        images = [np.asarray(Image.open(f"{prefix}-{n}.png").convert("L")) for n in (18, 19)]
    if any(im.shape != (1559, 1160) for im in images):
        raise ValueError("source raster calibration geometry differs")
    pos, cur = images
    ypair = []
    for x in (433, 730):
        y = np.flatnonzero(pos[185:680, x] < 110) + 185
        groups = np.split(y, np.flatnonzero(np.diff(y) > 1) + 1)
        if len(groups) != 5 or any(len(a) > 4 or not len(a) for a in groups):
            raise ValueError("source position trace association differs")
        ypair.append(np.array([float(np.median(a)) for a in groups[::-1]]))
    # 180 deg over 513px, 0.297s from 297px at 1000px/s.
    speed = (ypair[0] - ypair[1]) / (513 / 180) / 0.297
    med = []
    for center in (543, 479, 411, 340, 320):
        values = []
        for x in range(460, 770):
            y = np.flatnonzero(cur[center - 7 : center + 8, x] < 100) + center - 7
            if len(y):
                values.append(np.median(y))
        if len(values) < 290:
            raise ValueError("source current trace coverage differs")
        med.append(float(np.median(values)))
    current = 3.5 - (np.array(med) - 199) / (538 / 4)
    # Conservative graphical boxes; not synchronous raw samples.
    return (
        speed,
        current,
        dict(position_pixel_centers=[a.tolist() for a in ypair], current_pixel_medians=med),
    )


def native(current, kt, coulomb):
    net = max(0.0, kt * current - coulomb)
    steady = net / B
    x = np.zeros(1)
    error = 0.0
    for i in range(6000):
        x = rk4(lambda _, x: (net - B * x) / J, i * DT, x, DT)
        ref = steady * (-math.expm1(-B * (i + 1) * DT / J))
        error = max(error, float(abs(x[0] - ref)))
    return float(x[0]) * 180 / math.pi / N, error


def run(pdf):
    pdf = Path(pdf)
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong PDF")
    speed, current, pixels = read_curves(pdf)
    w = speed * N * math.pi / 180
    # Train only the lowest three measured display plateaus. Effective lumped friction
    # need not equal the reported wave-generator Coulomb term alone.
    kt, negative_coulomb = np.linalg.lstsq(
        np.column_stack((current[:3], np.ones(3))), B * w[:3], rcond=None
    )[0]
    coulomb = -negative_coulomb
    rows = []
    for i, (v, c) in enumerate(zip(speed, current, strict=True)):
        predicted, error = native(c, kt, coulomb)
        with_source_coulomb, e2 = native(c, kt, 0.008)
        # Current source plateau error box ±.06A; slope display box ±3 deg/s.
        predicted_lo = native(c - 0.06, kt, coulomb)[0]
        predicted_hi = native(c + 0.06, kt, coulomb)[0]
        rows.append(
            dict(
                command_A=1 + 0.5 * i,
                source_speed_deg_s=float(v),
                source_speed_interval_deg_s=[float(v - 3), float(v + 3)],
                source_current_A=float(c),
                source_current_interval_A=[float(c - 0.06), float(c + 0.06)],
                calibration=i < 3,
                native_speed_deg_s=predicted,
                native_speed_interval_deg_s=[predicted_lo, predicted_hi],
                interval_overlap=bool(predicted_lo <= v + 3 and predicted_hi >= v - 3),
                source_motor_coulomb_only_speed_deg_s=with_source_coulomb,
                native_exact_max_rad_s=max(error, e2),
                native_steps=24000,
            )
        )
    # Sample every six-dimensional +/- endpoint combination for the training boxes.
    # This is not a rigorous continuous interval optimization.
    fits = []
    for ends in itertools.product((0, 1), repeat=6):
        x = np.array([rows[i]["source_current_interval_A"][ends[i]] for i in range(3)])
        yy = np.array([rows[i]["source_speed_interval_deg_s"][ends[i + 3]] for i in range(3)])
        yy *= N * math.pi / 180
        fits.append(np.linalg.lstsq(np.column_stack((x, np.ones(3))), B * yy, rcond=None)[0])
    for row in rows[3:]:
        estimates = [
            (a * c + f) / B * 180 / math.pi / N
            for a, f in fits
            for c in row["source_current_interval_A"]
        ]
        low, high = min(estimates), max(estimates)
        row["training_corner_sample_count"] = len(estimates)
        row["training_corner_sampled_speed_range_deg_s"] = [float(low), float(high)]
        row["training_corner_sampled_range_overlaps"] = bool(
            low <= row["source_speed_interval_deg_s"][1]
            and high >= row["source_speed_interval_deg_s"][0]
        )
    # Demonstrate infinitely many positive cap ratios A=Us/rm,b=Kb/rm
    # reproduce the same saturated display point, and Eq1 symmetric bound cannot
    # describe high-speed signed regenerative feasibility.
    wis = float(w[-1])
    measured = float(current[-1])
    limits = []
    for b in (0.005, 0.01, 0.02):
        a = measured + b * wis
        onset = (a - 3) / b
        overspeed = (a + 0.5) / b
        limits.append(
            dict(
                Us_over_R_A=a,
                Kb_over_R_A_per_rad_s=b,
                source_point_cap_A=min(3.0, a - b * wis),
                saturation_start_output_deg_s=onset * 180 / math.pi / N,
                no_load_output_deg_s=(a / b) * 180 / math.pi / N,
                overspeed_rad_s=overspeed,
                literal_abs_cap_A=min(3.0, a - b * overspeed),
                signed_feasible_A=[max(-3.0, -a - b * overspeed), min(3.0, a - b * overspeed)],
            )
        )
    return dict(
        source_sha256=SHA,
        source="Kircanski 1997 Fig15/16 Eq1/2 p225,p231-232,p235",
        pixel_scope=pixels,
        conditional=dict(
            J=J,
            B=B,
            N=N,
            calibrated_Kt_Nm_A=float(kt),
            effective_positive_coulomb_Nm=float(coulomb),
            source_wave_generator_positive_coulomb_Nm=0.008,
        ),
        rows=rows,
        voltage_ratio_nonidentifiability=limits,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source-pdf", required=True)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    Path(args.out).write_text(
        json.dumps(run(args.source_pdf), indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()
