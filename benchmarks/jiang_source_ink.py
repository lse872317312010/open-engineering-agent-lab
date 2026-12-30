"""Jiang Fig13 and Fig15 source-ink diagnostic, not raw experiment replay."""

import argparse
import hashlib
import itertools
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from oeal.models.pmsm import MotorParameters, PMSMState, electromagnetic_torque

DOI = "10.3390/machines13110995"
URL = "https://www.mdpi.com/2075-1702/13/11/995"
PDF_URL = "https://mdpi-res.com/d_attachment/machines/machines-13-00995/article_deploy/machines-13-00995.pdf"
PDF_SHA = "f3f8499d421e60ae8ebb7c73209b4795d7ba86ea5432ded1ae4a85111aff789a"
PDF_BYTES = 3610949
# PDF image ordinal on each page, dimensions, RGB uncompressed SHA256.
PINS = {
    "d": (13, 4, (710, 1011), "0a4f620905c6747b3b156b0b9dfa18c34627521b47055f94fad97371d6f558ca"),
    "q": (13, 5, (711, 506), "8359d234716bbc6c1870136b8cc1e64c52e2ca85c3d6f4f6c13da836d9900b5a"),
    "eq": (13, 6, (711, 494), "676053cff5b6c8f8a7f789c63ba2ad7ca19f85d881d5ac2fb8a66abc261a2c37"),
    "load": (15, 3, (710, 443), "5967326b5fafb80bc82e294e26b67015cdbf7726e4efcbf9c57b05ce13e319f9"),
}
# x0,x1,t1,y0,y1,A0,A1 in exact source pixel coordinates.
CAL = {
    "d": (130, 699, 8, 26, 400, 30, -10),
    "ed": (148, 698, 8, 532, 894, 20, -20),
    "eq": (143, 681, 8, 19, 374, 20, -20),
    "load": (136, 672, 0.4, 45, 279, 40, 0),
}
STAGES = ((0.4, 1.8), (2.6, 4.2), (5.2, 7.6))
MOTOR = MotorParameters(0.54, 0.0058, 0.0069, 0.18, 22, 0.1)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(obj):
    return (json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def read_images(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size != PDF_BYTES:
        raise ValueError("source PDF identity/size mismatch")
    raw = path.read_bytes()
    if len(raw) != PDF_BYTES or sha(raw) != PDF_SHA:
        raise ValueError("source PDF hash mismatch")
    try:
        from PIL import Image
    except ImportError as exc:
        raise ValueError("optional Pillow required for source raster diagnostic") from exc
    if shutil.which("pdfimages") is None:
        raise ValueError("local Poppler pdfimages required")
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / "source.pdf"
        local.write_bytes(raw)
        for page in (13, 15):
            subprocess.run(
                [
                    "pdfimages",
                    "-f",
                    str(page),
                    "-l",
                    str(page),
                    "-png",
                    str(local),
                    str(Path(tmp) / f"page{page}"),
                ],
                check=True,
                capture_output=True,
                timeout=30,
            )
        images = {}
        for name, (p, i, size, digest) in PINS.items():
            with Image.open(Path(tmp) / f"page{p}-{i:03}.png") as img:
                rgb = img.convert("RGB")
                if rgb.size != size or sha(rgb.tobytes()) != digest:
                    raise ValueError(f"source raster identity mismatch: {name}")
                images[name] = np.asarray(rgb).astype(np.int16)
    return images


def color_mask(image, color, threshold):
    r, g, b = image.transpose(2, 0, 1)
    if color == "red":
        return (r > 150) & (r - g > threshold) & (r - b > threshold)
    if color == "blue":
        return (b - r > threshold) & (g - r > threshold)
    if color == "yellow":
        return (r > 180) & (g > 115) & (g - b > threshold) & (r - g < 120)
    if color == "purple":
        return (b - g > threshold) & (r - g > threshold) & (b - r > 10)
    raise ValueError("unsupported color")


def crop(mask, name):
    # Legends, insets, reference lines and axes must not be mistaken for a trace.
    y, x = np.indices(mask.shape)
    if name == "d":
        return mask & (y >= 126) & (y <= 400) & ((x < 360) | (y >= 270))
    if name == "ed":
        return mask & (y >= 628) & (y <= 894) & ((x < 375) | (y < 750))
    if name == "eq":
        return mask & (y >= 115) & (y <= 374) & ((x < 366) | (y < 235))
    if name == "id":
        return mask & (y >= 103) & (y <= 337)
    if name in ("iq", "iqref"):
        return mask & (y >= 103) & (y < 260)
    raise ValueError("unsupported crop")


def columns(cal, window):
    x0, x1, t1, *_ = cal
    return round(x0 + (x1 - x0) * window[0] / t1), round(x0 + (x1 - x0) * window[1] / t1)


def amps(cal, y):
    _, _, _, y0, y1, a0, a1 = cal
    return a0 + (y - y0) * (a1 - a0) / (y1 - y0)


def visible_bounds(image, name, color, cal, window):
    left, right = columns(cal, window)
    variants = []
    for threshold in (40, 55, 70):
        m = crop(color_mask(image, color, threshold), name)
        yy, xx = np.where(m[:, left : right + 1])
        if not len(yy):
            raise ValueError(f"no source ink: {name}")
        # ±3 pixels conservatively cover manual axis/ink thickness.
        variants.append(
            (
                amps(cal, int(yy.max()) + 3),
                amps(cal, int(yy.min()) - 3),
                len(np.unique(xx)) / (right - left + 1),
            )
        )
    lower = min(v[0] for v in variants)
    upper = max(v[1] for v in variants)
    return dict(
        visible_ink_envelope_a=[lower, upper],
        minimum_fraction_columns_with_visible_ink=min(v[2] for v in variants),
        threshold_variants=len(variants),
        uncertainty_pixels=3,
        # Peak lower bound scales only actual visible connected pixels.
        visible_upper_peak_lower_a=min(v[1] - abs(amps(cal, 6) - amps(cal, 0)) for v in variants),
    )


def torque_bounds(d, q):
    # Independent corner evaluation of a bilinear map, not paired samples.
    corners = list(itertools.product(d, q))
    independent = [33 * (0.18 - 0.0011 * i) * j for i, j in corners]
    native = [electromagnetic_torque(PMSMState(id_a=i, iq_a=j), MOTOR) for i, j in corners]
    error = max(abs(a - b) for a, b in zip(independent, native, strict=True))
    if error > 1e-10:
        raise ValueError("native torque parity failed")
    return dict(
        conditional_corner_torque_nm=[min(native), max(native)],
        native_independent_max_abs_nm=error,
        simultaneity_not_known=True,
    )


def analyze(images):
    stages = {}
    for name, src in (("d", "d"), ("ed", "d"), ("eq", "eq")):
        stages[name] = [visible_bounds(images[src], name, "red", CAL[name], w) for w in STAGES]
    # q tracking is deliberately excluded: blue reference overlays red trace.
    load = []
    rated_peak = 17.0
    rated_if_rms = 17 * math.sqrt(2)
    for w, torque in (((0.03, 0.09), 47.0), ((0.2, 0.37), 119.0)):
        vals = {
            k: visible_bounds(images["load"], k, c, CAL["load"], w)
            for k, c in (("id", "blue"), ("iq", "yellow"), ("iqref", "purple"))
        }
        d, q = (vals[k]["visible_ink_envelope_a"] for k in ("id", "iq"))
        vals.update(
            window_s=w,
            source_load_nm=torque,
            ideal_id_zero_iq_a=torque / (1.5 * 22 * 0.18),
            rated_current_convention_unknown=True,
            visible_measured_q_peak_exceeds_17_a=vals["iq"]["visible_upper_peak_lower_a"]
            > rated_peak,
            visible_measured_q_peak_exceeds_17sqrt2_a=vals["iq"]["visible_upper_peak_lower_a"]
            > rated_if_rms,
            conditional_corner_model=torque_bounds(d, q),
        )
        load.append(vals)
    return dict(
        schema="oeal.jiang-source-ink/1",
        doi=DOI,
        source_url=URL,
        source_pdf_url=PDF_URL,
        source_pdf_sha256=PDF_SHA,
        source_pdf_bytes=PDF_BYTES,
        source_rasters=PINS,
        source_license="CC BY 4.0",
        source_table1={
            "rated_current_a": 17,
            "rated_voltage_v": 400,
            "pole_pairs": 22,
            "r_ohm": 0.54,
            "ld_h": 0.0058,
            "lq_h": 0.0069,
            "flux_wb": 0.18,
            "inertia_kg_m2": 0.1,
            "rpm": 370,
            "deadtime_us": 3,
        },
        fig13={
            "source_activation_s": [2.1, 4.6],
            "settled_view_windows_s": STAGES,
            "visible_ink_only": stages,
            "q_tracking": "occluded by blue reference; not quantified",
            "not_exact_activation_or_adc_clock": True,
        },
        fig15={
            "source_speed_rpm": 370,
            "source_control_hz": 2000,
            "load_windows": load,
            "rated_if_peak_a": rated_peak,
            "rated_if_rms_equivalent_peak_a": rated_if_rms,
        },
        limits=[
            "Display ink, not raw time series or statistical extrema.",
            "Occluded traces may contain unseen values; no RMS/mean reconstructed.",
            "Eq13 signed mean versus RMS/peak cannot be resolved from raster.",
            "Torque corners conditional on Table1 amplitude-invariant dq scaling; "
            "not measured torque.",
            "No actual bus/ADC/PWM clocks, current rating convention, switching "
            "or physical validation.",
        ],
        original_numerical_reproduction=False,
        independent_hardware_validation=False,
    )


def run(path, out, verify=False):
    path, out = Path(path), Path(out)
    if out.is_symlink() or (out.exists() and not verify):
        raise ValueError("fresh output required")
    if verify and (
        not out.is_dir() or {p.name for p in out.iterdir()} != {"result.json", "receipt.json"}
    ):
        raise ValueError("receipt inventory differs")
    result = encoded(analyze(read_images(path)))
    receipt = encoded(
        {
            "schema": "oeal.jiang-source-ink-receipt/1",
            "source_pdf_sha256": PDF_SHA,
            "result_sha256": sha(result),
        }
    )
    if verify:
        if (
            any(
                (out / name).is_symlink() or not (out / name).is_file()
                for name in ("result.json", "receipt.json")
            )
            or (out / "result.json").read_bytes() != result
            or (out / "receipt.json").read_bytes() != receipt
        ):
            raise ValueError("replay mismatch")
        return
    if out.exists():
        raise ValueError("fresh output required")
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        staged = Path(tmp) / "result"
        staged.mkdir()
        (staged / "result.json").write_bytes(result)
        (staged / "receipt.json").write_bytes(receipt)
        if out.is_symlink() or out.exists():
            raise ValueError("fresh output required")
        staged.rename(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    run(args.source_pdf, args.out, args.verify_only)


if __name__ == "__main__":
    main()
