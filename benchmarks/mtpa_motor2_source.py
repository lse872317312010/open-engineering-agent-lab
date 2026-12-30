"""Motor 2 source-fixed saturation MTPA trajectory and displayed torque audit."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from oeal.models.pmsm import MotorParameters, PMSMState, electromagnetic_torque

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.3390/electronics13040699"
PDF_SHA = "bf2a3da6c81d6299ed23a45bb5883139721e6dc25e6961dbaeb45fedca948d8b"
PDF_SIZE = 2373937
FIGURES = (
    (0, (525, 650, 3), "184b1c95c8200b34147542e1408f6f42a528f1e11599bbd78a0b5f2e25802fbe"),
    (2, (709, 918, 3), "4c59542ce87075fb36285d86238edd70ff0656bf7632169e8bf4bbb614ce7605"),
)
A, B, C, D, E = -0.0002429, -0.002636, 0.06685, -0.007501, 0.2291
LDS = {"estimated_32_9mH": 0.0329, "nominal_38_1mH": 0.0381}
SCHEMES = {"fixed_intercepts": "black", "Lq_only": "blue", "Lq_and_PM": "red"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def fits(q, scheme):
    if not math.isfinite(q) or not 0 <= q <= 4 or scheme not in SCHEMES:
        raise ValueError("outside source positive-q fit domain")
    if scheme == "fixed_intercepts":
        return 0.0, 0.0, C, 0.0, E
    return A, B, C, D if scheme == "Lq_and_PM" else 0.0, E


def parameters(q, scheme, ld):
    a, b, c, d, e = fits(q, scheme)
    return MotorParameters(6.0, ld, a * q * q + b * q + c, d * q + e, 3, 1.0)


def derivative_id_q(id_a, q, scheme, ld):
    """Eq20 residual, negative q times derivative of Eq17 / positive 3p/2."""
    a, b, c, d, e = fits(q, scheme)
    return (
        (ld - 3 * a * q * q - 2 * b * q - c) * id_a**2
        + (2 * d * q + e) * id_a
        + (-ld * q * q + a * q**4 + b * q**3 + c * q * q)
    )


def trajectory(q, scheme, ld):
    a, b, c, d, e = fits(q, scheme)
    aa, bb, cc = (
        ld - 3 * a * q * q - 2 * b * q - c,
        2 * d * q + e,
        -ld * q * q + a * q**4 + b * q**3 + c * q * q,
    )
    disc = bb * bb - 4 * aa * cc
    if disc <= 0:
        raise ValueError("nonpositive trajectory discriminant")
    # Eq21 cancellation-resistant negative root, also finite at A=0.
    return -2 * cc / (bb + math.sqrt(disc))


def operating_point(radius, scheme, ld):
    if not math.isfinite(radius) or not 0 < radius <= 4:
        raise ValueError("outside 4 A source rating")

    def residual(angle):
        x, q = -radius * math.sin(angle), radius * math.cos(angle)
        return derivative_id_q(x, q, scheme, ld)

    lo, hi = 0.0, math.pi / 2
    if not residual(lo) > 0 or not residual(hi) < 0:
        raise ValueError("stationarity not bracketed")
    for _ in range(55):
        mid = (lo + hi) / 2
        if residual(mid) > 0:
            lo = mid
        else:
            hi = mid
    angle = (hi + lo) / 2
    x, q = -radius * math.sin(angle), radius * math.cos(angle)
    # Independent native torque grid uses the existing OEAL torque function.
    p = parameters(q, scheme, ld)
    val = electromagnetic_torque(PMSMState(x, q), p)
    grid = max(
        electromagnetic_torque(
            PMSMState(-radius * math.sin(t), radius * math.cos(t)),
            parameters(radius * math.cos(t), scheme, ld),
        )
        for t in np.linspace(0, math.pi / 2, 4097)
    )
    if val + 1e-9 < grid or abs(trajectory(q, scheme, ld) - x) > 1e-10:
        raise ValueError("independent torque optimum differs")
    return x, q, val, val - grid


def load_figures(path):
    import fitz

    p = Path(path).absolute()
    if not p.is_file() or p.resolve() != p or p.stat().st_size != PDF_SIZE:
        raise ValueError("exact unlinked original PDF required")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA or not raw.startswith(b"%PDF-"):
        raise ValueError("source PDF identity differs")
    with fitz.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 17:
            raise ValueError("source edition differs")
        imgs = doc[12].get_images(full=True)
        out = []
        for n, shape, digest in FIGURES:
            pix = fitz.Pixmap(doc, imgs[n][0])
            a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
            if a.shape != shape or sha(a.tobytes()) != digest:
                raise ValueError("source figure identity differs")
            out.append(a.copy())
    return out


def masks(a):
    r, g, b = a.transpose(2, 0, 1).astype(int)
    return {
        "red": (r - g > 60) & (r - b > 60),
        "blue": (b - r > 60) & (b - g > 60),
        "black": (r < 80) & (g < 80) & (b < 80),
    }


def inside(a, b):
    return bool(max(a[0], b[0]) <= min(a[1], b[1]))


def build(path):
    im14, im15 = load_figures(path)
    results = []
    m = masks(im14)
    for y in (210, 225, 240, 250, 275):
        # Dashed traces selected away from labels/arrows. ±3 px scale/ink.
        qband = ((451 - y - 7) / 86, (451 - y + 7) / 86)
        for scheme, color in SCHEMES.items():
            ys, xs = np.where(m[color][y - 4 : y + 5, 495:620])
            if len(xs) < 5:
                raise ValueError("reviewed trace aperture unreadable")
            xband = ((xs.min() + 495 - 626 - 3) / 141.5, (xs.max() + 495 - 626 + 3) / 141.5)
            by = {}
            for key, ld in LDS.items():
                ps = [trajectory(float(q), scheme, ld) for q in np.linspace(*qband, 101)]
                band = [min(ps), max(ps)]
                by[key] = {"prediction_id_interval": band, "overlap": inside(band, xband)}
            results.append(
                dict(
                    scheme=scheme, display_id_interval=xband, display_iq_interval=qband, branches=by
                )
            )
    torque = []
    m = masks(im15)
    for x in (256, 417, 579, 740):
        # ±8 px aperture and ±3 px calibration; no inferred point timestamps.
        radius = 3 + (x - 95) / 806
        radius_band = [radius - 11 / 806, radius + 11 / 806]
        for scheme, color in SCHEMES.items():
            ys, xs = np.where(m[color][55:420, x - 8 : x + 9])
            if len(ys) < 5:
                raise ValueError("reviewed torque aperture unreadable")
            band = [
                2 + (618 - (ys.max() + 55) - 3) * 2 / 597,
                2 + (618 - (ys.min() + 55) + 3) * 2 / 597,
            ]
            by = {}
            # Evaluate every proposed reference on the SAME identified map.
            for key, ld in LDS.items():
                i, q, model_torque, gap = operating_point(radius, scheme, ld)
                observed = electromagnetic_torque(
                    PMSMState(i, q), parameters(q, "Lq_and_PM", 0.0329)
                )
                values = []
                for rad in radius_band:
                    ii, qq, _, _ = operating_point(rad, scheme, ld)
                    values.append(
                        electromagnetic_torque(
                            PMSMState(ii, qq), parameters(qq, "Lq_and_PM", 0.0329)
                        )
                    )
                prediction_band = [min(values + [observed]), max(values + [observed])]
                by[key] = dict(
                    reference_id_a=i,
                    reference_iq_a=q,
                    own_model_optimum_nm=model_torque,
                    independent_grid_gap_nm=gap,
                    common_identified_map_nm=observed,
                    common_map_aperture_envelope_nm=prediction_band,
                    overlaps=inside(band, prediction_band),
                )
            torque.append(
                dict(
                    scheme=scheme,
                    radius_a=radius,
                    radius_interval_a=radius_band,
                    display_torque_interval_nm=band,
                    branches=by,
                )
            )
    return dict(
        schema="oeal.mtpa-motor2-source/1",
        doi=DOI,
        source_pdf_sha256=PDF_SHA,
        benchmark_sha256=sha(Path(__file__).read_bytes()),
        native_code_sha256=sha((ROOT / "src/oeal/models/pmsm.py").read_bytes()),
        fit_coefficients=[A, B, C, D, E],
        fig14=results,
        fig15b=torque,
        fig14_overlap_counts={k: sum(v["branches"][k]["overlap"] for v in results) for k in LDS},
        fig15b_overlap_counts={k: sum(v["branches"][k]["overlaps"] for v in torque) for k in LDS},
        scope=(
            "source static display; constant intercepts are one explicit scheme1 assumption; "
            "same identified frozen map; no original torque transducer or dynamic saturation"
        ),
        scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    data = build(args.source_pdf)
    with args.out.open("x", encoding="utf8") as f:
        f.write(json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
