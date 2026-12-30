"""Zhu/Howe source Fig9(c) pole-arc sign/held-out ideal harmonic diagnostic."""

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
N = 9
ALPHAS = (0.86, 0.89, 0.913, 0.93, 0.95, 0.97, 1.0)
BANDS = (1331, 1377, 1451, 1505, 1553, 1583, 1598)


def source_display(pdf):
    from PIL import Image

    with tempfile.TemporaryDirectory() as d:
        prefix = Path(d) / "source"
        subprocess.run(
            ["pdftoppm", "-f", "5", "-l", "5", "-r", "180", "-png", str(pdf), str(prefix)],
            check=True,
            capture_output=True,
        )
        im = np.asarray(Image.open(f"{prefix}-5.png").convert("L"))
    if im.shape != (1980, 1530):
        raise ValueError("source raster geometry differs")
    out = []
    for alpha, center in zip(ALPHAS, BANDS, strict=True):
        med = []
        for x in range(980, 1006):
            y = np.flatnonzero(im[center - 5 : center + 6, x] < 130) + center - 5
            if len(y):
                med.append(np.median(y))
        if len(med) < 16:
            raise ValueError("source trace coverage differs")
        mid = float(np.median(med))
        # Fig9(c) vertical span 1.2Nm/345px, zero 1451px.
        torque = (1451 - mid) / 287.5
        out.append(
            dict(
                alpha=alpha,
                pixel_y_median=mid,
                ink_columns=len(med),
                torque_Nm=torque,
                display_interval_Nm=[torque - 0.025, torque + 0.025],
            )
        )
    return out


def coeff(alpha, shift):
    return -math.sin(math.pi * N * (alpha - shift))


def alternative(alpha, shift):
    # Integrate normalized rectangular arc cosine coefficient independently.
    from scipy.integrate import quad

    a = (alpha - shift) / 2
    return -math.pi * N * quad(lambda x: math.cos(math.tau * N * x), -a, a, epsabs=1e-12)[0]


def run(pdf):
    pdf = Path(pdf)
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong PDF")
    source = source_display(pdf)
    crossing = 0.913
    shift = crossing - 8 / 9
    m = load("zhu_cogging")
    rows = []
    for label, delta in (("source_fringe_crossing", shift), ("zero_fringe", 0.0)):
        gain = source[0]["torque_Nm"] / coeff(ALPHAS[0], delta)
        records = []
        check = 0.0
        integral_error = 0.0
        for a in source:
            alpha = a["alpha"]
            amp = gain * coeff(alpha, delta)
            integral_error = max(integral_error, abs(amp - gain * alternative(alpha, delta)))
            wave = []
            for theta in np.linspace(0, math.tau / 72, 201):
                s = math.sin(72 * theta)
                predicted = m.step(dict(k1=amp / 0.02, k2=0.0, k3=0.0, s1=s, s2=0.0, s3=0.0), {})[
                    "outputs"
                ]["torque_norm"]
                wave.append(predicted)
                check = max(check, abs(predicted - amp * s))
            pred = wave[50]
            lo, hi = a["display_interval_Nm"]
            purpose = (
                "calibration"
                if alpha == ALPHAS[0]
                else "crossing_anchor"
                if alpha == crossing and delta
                else "held"
            )
            records.append(
                dict(
                    alpha=alpha,
                    purpose=purpose,
                    predicted_quarter_Nm=pred,
                    source_torque_Nm=a["torque_Nm"],
                    source_interval_Nm=[lo, hi],
                    interval_overlap=bool(lo <= pred <= hi),
                    sign_compatible=bool(
                        (lo <= pred <= hi)
                        if lo <= 0 <= hi
                        else (abs(pred) > 1e-12 and pred * float(a["torque_Nm"]) > 0)
                    ),
                    peak_Nm=float(max(abs(x) for x in wave)),
                    generated_samples=len(wave),
                )
            )
        rows.append(
            dict(
                label=label,
                shift=delta,
                gain=gain,
                records=records,
                max_compiler_difference_Nm=check,
                independent_integral_max_Nm=integral_error,
            )
        )
    table = []
    for qs, poles in ((9, 8), (6, 4), (12, 4)):
        nc = math.lcm(qs, poles)
        n = nc // poles
        table.append(
            dict(
                slots=qs,
                poles=poles,
                N=n,
                Nc=nc,
                CT=qs * poles // nc,
                eq4_internal_optima=[(n - k) / n for k in range(1, n)],
            )
        )
    return dict(
        source_sha256=SHA,
        doi="10.1109/60.900501",
        source="Eq4/5 TableIII Fig9(c) 9/8, first quarter",
        source_display=source,
        printed_table=table,
        source_crossing_alpha=crossing,
        source_implied_k2=shift,
        source_typical_k2=[0.01, 0.03],
        rows=rows,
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
