"""Hebala Fig13 display-derived necessary bound for an electrically periodic map."""
import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

DOI = "10.3390/data11120327"
PDF_SHA = "9e5ae2384ac041db4b74a98c36d0138e7749b21d9ee9134a1b1768feb2c38940"
PDF_BYTES = 15977580
IMAGE_SHA = "44bcd404d4af3d35a9b15285cd4569302667cb66f9629d37275566b4f2649a7f"
IMAGE_SIZE = (4006, 5295)
# Embedded image coordinate registration, retained independently of raw FEM data.
CAL = {"voltage": ((1620, 2435), (472, 1283, 2126, 2977, 3866), 2028, 6/346),
       "torque": ((4155, 4980), (475, 1283, 2130, 2977, 3866), 4759, 2.5/588)}
TABLE18 = [[.2, .283, .295, 1.237, .311, .036], [.4, .922, .960, 3.798, 1.078, .139],
           [.6, 1.616, 1.684, 6.816, 2.364, .315], [.8, 2.327, 2.428, 10.022, 4.404, .567]]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(obj):
    return (json.dumps(obj, sort_keys=True, allow_nan=False, indent=2)+"\n").encode()


def source_image(pdf):
    pdf = Path(pdf)
    if pdf.is_symlink() or not pdf.is_file() or pdf.stat().st_size != PDF_BYTES:
        raise ValueError("Hebala original PDF size/identity mismatch")
    raw = pdf.read_bytes()
    if sha(raw) != PDF_SHA:
        raise ValueError("Hebala original PDF SHA mismatch")
    if not shutil.which("pdfimages"):
        raise ValueError("Poppler pdfimages required")
    from PIL import Image

    with tempfile.TemporaryDirectory() as d:
        p = Path(d)
        (p/"source.pdf").write_bytes(raw)
        subprocess.run(["pdfimages", "-f", "26", "-l", "26", "-png", str(p/"source.pdf"),
                        str(p/"fig")], check=True, timeout=60, capture_output=True)
        with Image.open(p/"fig-000.png") as im:
            rgb = im.convert("RGB")
            if rgb.size != IMAGE_SIZE or sha(rgb.tobytes()) != IMAGE_SHA:
                raise ValueError("Hebala Fig13 RGB identity mismatch")
            return np.asarray(rgb).astype(np.int16)


def periodic_minimax_necessary(first_abs_upper, later_lower):
    """Triangle inequality for equal phase, fixed operating point, interval values."""
    if not (np.isfinite(first_abs_upper) and np.isfinite(later_lower)
            and first_abs_upper >= 0):
        raise ValueError("invalid display bounds")
    return max(0., (later_lower-first_abs_upper)/2)


def source_guard(image, signal, threshold, guard):
    ys, ticks, zero, scale = CAL[signal]
    r, g, b = image[ys[0]:ys[1]].transpose(2, 0, 1)
    mask = (r-g > threshold) & (g-b > 25) & (r > 150)
    # First cycle flat display, use 10..70 degrees away from seams. Compare only an
    # interior peak in third period with its first-period phase counterpart.
    lo = round(ticks[0]+(ticks[1]-ticks[0])*10/90)
    hi = round(ticks[0]+(ticks[1]-ticks[0])*70/90)
    # Use union of piecewise tick and global axis calibrations, ±20px x guard.
    lo = min(lo, round(ticks[0]+(ticks[-1]-ticks[0])*10/360))-20
    hi = max(hi, round(ticks[0]+(ticks[-1]-ticks[0])*70/360))+20
    y, x = np.where(mask[:, lo:hi+1])
    if not len(y) or len(np.unique(x)) != hi-lo+1:
        raise ValueError("unresolved first-period orange ink coverage")
    y += ys[0]
    first = (max(abs(zero-int(min(y))), abs(zero-int(max(y))))+guard)*scale
    xlo = max(round(ticks[2]+(ticks[3]-ticks[2])*10/90),
              round(ticks[0]+(ticks[-1]-ticks[0])*190/360))+20
    xhi = min(round(ticks[2]+(ticks[3]-ticks[2])*65/90),
              round(ticks[0]+(ticks[-1]-ticks[0])*245/360))-20
    yy, xx = np.where(mask[:, xlo:xhi+1])
    if not len(yy):
        raise ValueError("unresolved later orange ink")
    yy += ys[0]
    xx += xlo
    px = [int(min(xx[yy == min(yy)])), int(max(xx[yy == min(yy)]))]
    phase = [(p-ticks[2])*90/(ticks[3]-ticks[2]) for p in px]
    global_phase = [(p-ticks[0])*360/(ticks[-1]-ticks[0])-180 for p in px]
    shift = 20*90/min(np.diff(ticks))
    phase_guard = [float(min(phase+global_phase)-shift), float(max(phase+global_phase)+shift)]
    if not 10 <= phase_guard[0] <= phase_guard[1] <= 70:
        raise ValueError("later peak corresponding phase not safely in first-cycle aperture")
    later = (zero-int(min(yy))-guard)*scale
    bound = periodic_minimax_necessary(first, later)
    # Independent interval feasibility: if 2E < separation there cannot be any
    # common correction c within E of both intervals. At equality intervals touch.
    midpoint = (first+later)/2
    if bound > 0 and not np.isclose(midpoint-first, later-midpoint):
        raise ArithmeticError("independent minimax midpoint mismatch")
    return {"threshold": threshold, "y_guard_px": guard, "first_x_aperture": [lo, hi],
            "peak_x_aperture": px, "same_phase_guard_mech_deg": phase_guard,
            "first_residual_abs_upper": first, "later_residual_lower": later,
            "necessary_any_periodic_map_max_error_lower": bound}


def run(pdf):
    image = source_image(pdf)
    out = {}
    for signal in CAL:
        rows = [source_guard(image, signal, threshold, guard)
                for threshold in (30, 45, 60) for guard in (15, 30)]
        out[signal] = {"variants": rows, "conservative_necessary_bound": min(
            v["necessary_any_periodic_map_max_error_lower"] for v in rows)}
    return {"doi": DOI, "source_pdf_sha256": PDF_SHA, "source_fig13_rgb_sha256": IMAGE_SHA,
            "source_license": "CC BY 4.0", "source_data_concept_doi": "10.5281/zenodo.23839442",
            "source_dataset_version_required": 3, "source_data_bytes_available": False,
            "source_condition": "M15 2500rpm 200A peak mixed 0.3+0.3mm, four pole pairs",
            "source_table17_m15_reported_max": [6.816, 2.364],
            "source_table18_group_rows": TABLE18, "source_display_necessary_bounds": out,
            "entry_sha256": sha(Path(__file__).read_bytes()),
            "original_numerical_reproduction": False, "native_dynamic_model_confirmation": False,
            "hardware_acceptance": False,
            "scope": "Conditional source display; any fixed 90deg mechanical-period correction "
                     "to the same repeated reference, not a mechanical-angle map. "
                     "No raw FEM samples, full solver or author model/hardware acceptance."}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    result = encode(run(args.source_pdf))
    if args.out.exists() or args.out.is_symlink():
        raise ValueError("Hebala output must be new")
    with tempfile.TemporaryDirectory(dir=args.out.parent) as d:
        stage = Path(d)/"run"
        stage.mkdir()
        (stage/"result.json").write_bytes(result)
        (stage/"receipt.json").write_bytes(encode({"result_sha256": sha(result),
                                                  "source_pdf_sha256": PDF_SHA}))
        if args.out.exists() or args.out.is_symlink():
            raise ValueError("Hebala output must be new")
        stage.rename(args.out)


if __name__ == "__main__":
    main()
