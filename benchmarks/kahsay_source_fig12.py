"""Kahsay Fig12 original experimental display: speed versus torque stress."""

import argparse
import hashlib
import itertools
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from benchmarks.track_e import kahsay

DOI = "10.3390/en18081914"
URL = "https://www.mdpi.com/1996-1073/18/8/1914"
PDF_URL = "https://mdpi-res.com/d_attachment/energies/energies-18-01914/article_deploy/energies-18-01914.pdf"
PDF_SHA = "26914bffd78daa5ec7837e430ae8458cb72184c2aea5be4de000261f25fc17a2"
PDF_BYTES = 5005851
PINS = (
    "be8ffcf410416fe2d9da73067be0adfdb7ce6f72c90fbfd6efca4d3ccc33b720",
    "0813f91fdf54b132334c6a95d11251218e3ee09923a6ef8819a319d0a258a1b0",
    "472e502053f24c4d7f00b082544de1d89bbf33ae9593551c08a7a549306370ce",
    "cf9cc7ae8da68b9f0b95e8281753e60e253177359b5952732de6cefe20caa63e",
)
# x0, x at 1s, y at zero, y at positive labeled tick, tick value, bottom boundary.
CAL = {
    "motor_speed": (150.0, 297.7, 308.5, 74.0, 0.5, 566.0),
    "load_speed": (165.0, 309.3, 302.5, 73.0, 0.5, 554.0),
    "motor_torque": (130.0, 282.2, 252.2, 151.6, 2.0, 554.0),
    "shaft_torque": (130.0, 282.2, 231.6, 71.8, 2.0, 554.0),
}
COLORS = ("blue", "black", "red", "green")
THRESHOLDS = (55, 70, 85)
TOL = 2.0


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def read_images(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != PDF_BYTES:
        raise ValueError("source PDF identity/size mismatch")
    raw = path.read_bytes()
    if sha(raw) != PDF_SHA:
        raise ValueError("source PDF hash mismatch")
    if shutil.which("pdfimages") is None:
        raise ValueError("local Poppler pdfimages required")
    from PIL import Image

    with tempfile.TemporaryDirectory() as temp:
        p = Path(temp) / "source.pdf"
        p.write_bytes(raw)
        prefix = Path(temp) / "fig12"
        subprocess.run(
            ["pdfimages", "-f", "20", "-l", "20", "-png", str(p), str(prefix)],
            check=True,
            timeout=60,
            capture_output=True,
        )
        result = {}
        for i, name in enumerate(CAL):
            with Image.open(Path(temp) / f"fig12-{i:03}.png") as im:
                rgb = im.convert("RGB")
                if rgb.size != (900, 676) or sha(rgb.tobytes()) != PINS[i]:
                    raise ValueError("source raster identity mismatch")
                result[name] = np.asarray(rgb).astype(np.int16)
    return result


def mask_color(image, color, threshold):
    r, g, b = image.transpose(2, 0, 1)
    if color == "black":
        return np.maximum.reduce([r, g, b]) < threshold
    channel, other = {
        "red": (r, np.maximum(g, b)),
        "green": (g, np.maximum(r, b)),
        "blue": (b, np.maximum(r, g)),
    }[color]
    return (channel > 140) & (channel - other > threshold)


def xwindow(cal, window):
    x0, x1, *_ = cal
    return round(x0 + (x1 - x0) * window[0]), round(x0 + (x1 - x0) * window[1])


def value_bounds(cal, y):
    _, _, y0, y1, tick, _ = cal
    values = [
        (zero - v) * tick / (zero - lab)
        for zero, lab, v in itertools.product(
            (y0 - TOL, y0 + TOL), (y1 - TOL, y1 + TOL), (y - TOL, y + TOL)
        )
    ]
    return [min(values), max(values)]


def time_bounds(cal, xlo, xhi):
    x0, x1, *_ = cal
    values = [
        (x - zero) / (one - zero)
        for zero, one, x in itertools.product(
            (x0 - TOL, x0 + TOL), (x1 - TOL, x1 + TOL), (xlo - TOL, xhi + TOL)
        )
    ]
    return [min(values), max(values)]


def torque_peak(image, name, color, event):
    cal = CAL[name]
    _, _, y0, y1, tick, bottom = cal
    dy = (y0 - y1) / tick
    start = event == "startup"
    window = (0.045, 0.36) if start else (2.35, 2.9)
    xlo, xhi = xwindow(cal, window)
    if start and color == "black":
        xlo = max(140, xlo)  # avoid adjacent black y-axis/tick ink.
    ylo = 52 if start else round(y0 - 0.3 * dy)
    yhi = round(y0 + 0.3 * dy) if start else (548 if color == "black" else 555)
    bounds = []
    touches = False
    pixels = []
    for threshold in THRESHOLDS:
        m = mask_color(image, color, threshold)
        y, x = np.where(m[ylo : yhi + 1, xlo : xhi + 1])
        if not len(y):
            raise ValueError("no readable torque ink")
        y = y + ylo
        peak = int(y.min() if start else y.max())
        bounds.append(value_bounds(cal, peak))
        pixels.append(peak)
        if not start and peak >= bottom - 3:
            touches = True
    lo, hi = min(b[0] for b in bounds), max(b[1] for b in bounds)
    return {
        "source_window_s": window,
        "signed_visible_peak_pu": [lo, hi],
        "visible_abs_peak_pu": [lo, hi] if start else [-hi, -lo],
        "edge_rows": pixels,
        "axis_bottom_touch_censored": touches,
        "hidden_or_occluded_peaks_not_excluded": True,
    }


def crossing(image, name, color, threshold_pu, window):
    cal = CAL[name]
    _, _, y0, y1, tick, _ = cal
    target = round(y0 - threshold_pu * (y0 - y1) / tick)
    xlo, xhi = xwindow(cal, window)
    bounds = []
    raw_x = []
    for threshold in THRESHOLDS:
        m = mask_color(image, color, threshold)
        y, x = np.where(m[target - 4 : target + 5, xlo : xhi + 1])
        if not len(x):
            return {"readable": False, "reason": "threshold ink absent in at least one variant"}
        raw_x.append((int(x.min() + xlo), int(x.max() + xlo)))
        bounds.append(time_bounds(cal, *raw_x[-1]))
    return {
        "readable": True,
        "visible_crossing_s": [min(b[0] for b in bounds), max(b[1] for b in bounds)],
        "source_window_s": window,
        "threshold_pu": threshold_pu,
        "visible_pixel_x_bounds": [min(x[0] for x in raw_x), max(x[1] for x in raw_x)],
    }


def ratio(numer, denom):
    if min(*numer, *denom) <= 0:
        raise ValueError("nonpositive torque peak magnitude")
    return [numer[0] / denom[1], numer[1] / denom[0]]


def same_panel_delta(first, second, cal):
    """Common-axis uncertainty: origin cancels for the visible crossing contrast."""
    if not first["readable"] or not second["readable"]:
        return {"readable": False}
    a, b = first["visible_pixel_x_bounds"], second["visible_pixel_x_bounds"]
    dx = cal[1] - cal[0]
    delta = [b[0] - a[1] - 2 * TOL, b[1] - a[0] + 2 * TOL]
    values = [v / d for v, d in itertools.product(delta, (dx - 2 * TOL, dx + 2 * TOL))]
    bounds = [min(values), max(values)]
    return {
        "readable": True,
        "second_minus_first_s": bounds,
        "ordering": "earlier" if bounds[1] < 0 else ("later" if bounds[0] > 0 else "unresolved"),
    }


def analyze(images):
    # Existing OEAL source-scaled two-inertia benchmark identity; no new simulation.
    if (kahsay.T1, kahsay.TC, kahsay.DT, kahsay.T2_CASES) != (
        0.203,
        0.0026,
        0.0005,
        (0.285, 0.570, 0.855),
    ):
        raise ValueError("OEAL source Table6 constants changed")
    cases = []
    for i, color in enumerate(COLORS, 1):
        vals = {}
        for name in ("motor_torque", "shaft_torque"):
            first = torque_peak(images[name], name, color, "startup")
            reverse = torque_peak(images[name], name, color, "reversal")
            vals[name] = {
                "startup": first,
                "reversal": reverse,
                "visible_reversal_to_startup_abs_ratio": ratio(
                    reverse["visible_abs_peak_pu"], first["visible_abs_peak_pu"]
                ),
                "ratio_is_only_visible_not_physical_max": True,
            }
        timings = {}
        for name in ("motor_speed", "load_speed"):
            timings[name] = {
                "startup_0p1": crossing(images[name], name, color, 0.1, (0.02, 0.65)),
                "startup_0p45": crossing(images[name], name, color, 0.45, (0.02, 0.65)),
                "reversal_minus_0p4": crossing(images[name], name, color, -0.4, (2.32, 3.3)),
            }
        cases.append(
            {
                "legend_t2_multiple": i,
                "display_color": color,
                "torques": vals,
                "display_speed_crossings": timings,
            }
        )
    return {
        "schema": "oeal.kahsay-source-fig12/1",
        "doi": DOI,
        "source_url": URL,
        "source_pdf_url": PDF_URL,
        "source_pdf_sha256": PDF_SHA,
        "source_pdf_bytes": PDF_BYTES,
        "source_license": "CC BY 4.0",
        "page": 20,
        "raster_rgb_sha256": dict(zip(CAL, PINS, strict=True)),
        "source_table6": {
            "motor_time_constant_s": kahsay.T1,
            "shaft_time_constant_s": kahsay.TC,
            "nominal_load_time_constant_s": kahsay.T2_CASES[0],
            "sample_period_s": kahsay.DT,
        },
        "source_conditions": {
            "plant": "DC motor/elastic shaft/load generator",
            "legend_load_time_constant_multiples": [1, 2, 3, 4],
            "prose_reference_reversal_time_s": 2.4,
            "display_negative_speed_after_reversal": True,
            "prose_startup_motor_torque_approx_pu": {"1": 1.2, "3": 2.1, "4": 2.5},
            "prose_startup_shaft_torque_approx_pu": {"1": 1.1, "3": 1.7},
        },
        "cases": cases,
        "legend_4x_minus_1x_same_panel_crossings": {
            name: {
                event: same_panel_delta(
                    cases[0]["display_speed_crossings"][name][event],
                    cases[3]["display_speed_crossings"][name][event],
                    CAL[name],
                )
                for event in cases[0]["display_speed_crossings"][name]
            }
            for name in ("motor_speed", "load_speed")
        },
        "original_numerical_reproduction": False,
        "independent_hardware_validation": False,
        "limitations": [
            "Displayed ink, not original measured synchronized samples or statistical maxima.",
            "Threshold crossing bands are visible, not exact command/response timestamps.",
            "Shaft torque channel may be estimated; source instrumentation does not "
            "establish independent direct torque sensor.",
            "A bottom-touching curve is censored; no physical peak upper bound.",
            "No original observer implementation, gains, or new hardware admission.",
        ],
    }


def run(path, out, verify=False):
    result = encoded(analyze(read_images(path)))
    receipt = encoded(
        {
            "schema": "oeal.kahsay-source-fig12-receipt/1",
            "source_pdf_sha256": PDF_SHA,
            "result_sha256": sha(result),
        }
    )
    if verify:
        if (out / "result.json").read_bytes() != result or (
            out / "receipt.json"
        ).read_bytes() != receipt:
            raise ValueError("replay mismatch")
        return
    if out.exists():
        raise ValueError("fresh output required")
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        stage = Path(temp) / "stage"
        stage.mkdir()
        (stage / "result.json").write_bytes(result)
        (stage / "receipt.json").write_bytes(receipt)
        stage.rename(out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    run(a.source_pdf, a.out, a.verify_only)


if __name__ == "__main__":
    main()
