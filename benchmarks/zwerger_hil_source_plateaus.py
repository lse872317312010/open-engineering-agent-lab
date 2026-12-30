"""Zwerger original HIL display plateaus and printed operation-count audit."""
import argparse
import hashlib
import itertools
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from oeal.models import MotorParameters, PMSMState, pmsm
from oeal.models.pmsm import electromagnetic_torque

DOI = "10.1016/j.isatra.2024.12.037"
PDF_SHA = "43f2043edd49095e97a75ddccaa68fbdbb6175c2348c3544040a87ce2ed8ebb6"
PDF_BYTES = 2136718
SIZE = (1654, 2205)
PMSM_SHA = "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"
PAGES = {9: "261639a9c52012867c526700e615d35d5f666fdae8f548116e74c50256f0c0e4",
         10: "15ef1ffd24f7fad69c31c9ad95b5bf5c8b479d62b7d681f82fa80ca4e6968be2"}
WINDOWS = ((6.2, 7.), (9., 10.5), (12.5, 14.), (16., 16.7))
TORQUES = (20., 50., 100., 150.)
# Page, x at 5s, px/s, y-axis anchor/value pair, explicitly chosen trace band per
# plateau to avoid plot legends (not an assertion that hidden trace data are complete).
CAL = {
    "torque": (9, 995.5, 41.65, (1700., 0.), (1343., 150.),
               ((1635, 1668), (1555, 1608), (1415, 1505), (1315, 1385))),
    "iq": (10, 250., 41.6, (579., 0.), (206., 250.),
           ((490, 530), (415, 460), (325, 368), (246, 292))),
    "id": (10, 259., 40.75, (866., 0.), (1225., -150.),
           ((875, 925), (946, 1020), (1060, 1140), (1160, 1230))),
    # Inductance figures use axis multiplier 1e-4 H.
    "Lq": (10, 244., 42., (1575., 750e-6), (1873., 550e-6),
           ((1535, 1630), (1615, 1675), (1700, 1760), (1785, 1855))),
    "Ld": (10, 990., 42.1, (193.5, 250e-6), (567., 200e-6),
           ((194, 245), (200, 309), (286, 430), (424, 540))),
}
PRINTED = {
    "decoupled_single": {"dimensions": (2, 1, 1), "multiplications": [6, 16, 5, 9, 12],
                         "additions": [4, 12, 5, 12, 8], "total": [48, 41]},
    "full": {"dimensions": (4, 2, 2), "multiplications": [20, 128, 20, 72, 96],
             "additions": [20, 112, 20, 56, 80], "total": [144, 288]},
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


def source_images(pdf):
    pdf = Path(pdf)
    if pdf.is_symlink() or not pdf.is_file() or pdf.stat().st_size != PDF_BYTES:
        raise ValueError("Zwerger exact source identity/size mismatch")
    raw = pdf.read_bytes()
    if sha(raw) != PDF_SHA:
        raise ValueError("Zwerger exact source SHA mismatch")
    if not shutil.which("pdftoppm"):
        raise ValueError("Poppler pdftoppm required")
    from PIL import Image

    images = {}
    with tempfile.TemporaryDirectory() as d:
        path = Path(d)/"source.pdf"
        path.write_bytes(raw)
        prefix = Path(d)/"page"
        subprocess.run(["pdftoppm", "-f", "9", "-l", "10", "-r", "200", "-png",
                        str(path), str(prefix)], check=True, timeout=60, capture_output=True)
        for p, digest in PAGES.items():
            with Image.open(Path(d)/f"page-{p:02}.png") as im:
                rgb = im.convert("RGB")
                if rgb.size != SIZE or sha(rgb.tobytes()) != digest:
                    raise ValueError("Zwerger plot pixel identity mismatch")
                images[p] = np.asarray(rgb).astype(np.int16)
    return images


def axis_bounds(y, a, b, guard=2):
    points = [a[1]+(b[1]-a[1])*(x-u)/(v-u)
              for x, u, v in itertools.product(
                  (y-guard, y+guard), (a[0]-guard, a[0]+guard), (b[0]-guard, b[0]+guard))]
    return [min(points), max(points)]


def plateau(image, config, window, color, threshold, shift):
    _, x0, px, a, b, bands = config
    xs = round(x0+(WINDOWS[window][0]-5)*px)+shift
    xe = round(x0+(WINDOWS[window][1]-5)*px)+shift
    yl, yh = bands[window]
    r, g, bcol = image[yl:yh, xs:xe].transpose(2, 0, 1)
    mask = (r-g > threshold) & (r-bcol > threshold) if color == "red" else (
        (bcol-r > threshold) & (bcol-g > threshold))
    yy, xx = np.where(mask)
    if len(yy) < 6 or len(np.unique(xx)) < 4:
        return {"threshold": threshold, "x_shift_px": shift, "status": "no_resolved_ink"}
    yvalues = yy+yl
    med = float(np.median(yvalues))
    spans = [axis_bounds(int(yvalues.min()), a, b), axis_bounds(int(yvalues.max()), a, b)]
    low, high = sorted(spans, key=lambda v: sum(v))
    wider = [axis_bounds(int(yvalues.min()), a, b, 4),
             axis_bounds(int(yvalues.max()), a, b, 4)]
    return {"threshold": threshold, "x_shift_px": shift, "visible_pixels": len(yy),
            "visible_column_fraction": len(np.unique(xx))/(xe-xs),
            "aperture_boundary_touched": bool(yy.min() <= 1 or yy.max() >= yh-yl-2),
            "visible_center": a[1]+(b[1]-a[1])*(med-a[0])/(b[0]-a[0]),
            "min_bounds": low, "max_bounds": high,
            "wider_envelope_guard": [min(v[0] for v in wider), max(v[1] for v in wider)],
            "span_bounds": [max(0., high[0]-low[1]), high[1]-low[0]]}


def measure(images):
    out = []
    for k, torque in enumerate(TORQUES):
        pt = {"source_desired_plateau_nm": torque, "time_aperture_s": WINDOWS[k]}
        for name, cfg in CAL.items():
            trace = {}
            for color in (("red",) if name == "torque" else ("red", "blue")):
                variants = [plateau(images[cfg[0]], cfg, k, color, t, dx)
                            for t, dx in itertools.product((50, 80, 110), (-2, 0, 2))]
                valid = [v for v in variants if "status" not in v]
                if not valid:
                    raise ValueError("all Zwerger plateau variants unresolved")
                trace[color] = {
                    "variant_rows": variants, "missing_variants": len(variants)-len(valid),
                    "visible_column_fraction_min": min(v["visible_column_fraction"] for v in valid),
                    "any_boundary_touched": any(v["aperture_boundary_touched"] for v in valid),
                    "visible_center_median": float(np.median([v["visible_center"] for v in valid])),
                    "visible_envelope_guard": [min(v["min_bounds"][0] for v in valid),
                                               max(v["max_bounds"][1] for v in valid)],
                    "wider_envelope_guard": [min(v["wider_envelope_guard"][0] for v in valid),
                                             max(v["wider_envelope_guard"][1] for v in valid)],
                    "visible_span_guard": [min(v["span_bounds"][0] for v in valid),
                                           max(v["span_bounds"][1] for v in valid)]}
            pt[name] = trace
        for axis in ("Ld", "Lq"):
            actual, estimate = (pt[axis][c] for c in ("blue", "red"))
            a, b = actual["visible_envelope_guard"], estimate["visible_envelope_guard"]
            pt[axis]["visible_gap_guard_h"] = max(a[0]-b[1], b[0]-a[1], 0.)
            a, b = actual["wider_envelope_guard"], estimate["wider_envelope_guard"]
            pt[axis]["wider_visible_gap_guard_h"] = max(a[0]-b[1], b[0]-a[1], 0.)
            pt[axis]["visible_center_estimate_minus_actual_h"] = (
                estimate["visible_center_median"]-actual["visible_center_median"])
        pt["torque"]["visible_peak_to_peak_over_command_percent_guard"] = [
            100*x/torque for x in pt["torque"]["red"]["visible_span_guard"]]
        out.append(pt)
    return out


def printed_counts():
    result = {}
    for name, row in PRINTED.items():
        n, m, p = row["dimensions"]
        mul = [n*n+n*m, 2*n**3, 2*n*m+p*m, n*n*m+2*n*p*p+p**3, n**3+n*n*p]
        add = [n*n-n+n*m, 2*n**3-n*n, 2*n*m+p*m,
               n*n*m+2*n*p*p+p**3-2*n*p, n**3+n*n*p-n*n]
        result[name] = row | {
            "sum_printed_cells": [sum(row["multiplications"]), sum(row["additions"])],
            "formula_multiplications": mul, "formula_additions": add,
            "sum_formula": [sum(mul), sum(add)],
        }
    return result


def torque_check(plateaus):
    path = Path(__file__).resolve().parents[1]/"src/oeal/models/pmsm.py"
    if Path(pmsm.__file__).resolve() != path or sha(path.read_bytes()) != PMSM_SHA:
        raise ValueError("native torque model identity mismatch")
    # Conditional prior engineering p=4, psi=.08, not values reported in the source.
    # Compare visible interval corners, not a synchronized ADC trace.
    out = []
    for pt in plateaus:
        data = [pt[key]["blue"] for key in ("id", "iq", "Ld", "Lq")]
        centers = [p["visible_center_median"] for p in data]
        bounds = [p["visible_envelope_guard"] for p in data]
        def evaluate(id_, iq, ld, lq):
            v = electromagnetic_torque(PMSMState(id_, iq),
                                       MotorParameters(.03, ld, lq, .08, 4, .002))
            independent = 6*iq*(.08+(ld-lq)*id_)
            if abs(v-independent) > 1e-10:
                raise ValueError("native torque formula mismatch")
            return v
        values = [evaluate(*row) for row in itertools.product(*bounds)]
        target = pt["torque"]["red"]["visible_envelope_guard"]
        # Conditional flux interval for p=4 from visible ranges, not identification.
        psi = [t/(6*iq)-(ld-lq)*id_ for t, id_, iq, ld, lq in
               itertools.product(target, *bounds)]
        lo, hi = min(values), max(values)
        out.append({"source_torque_plateau_nm": pt["source_desired_plateau_nm"],
                    "prior_proxy_center_torque_nm": evaluate(*centers),
                    "proxy_visible_corner_torque_nm": [lo, hi],
                    "source_visible_torque_nm": target,
                    "conditional_p4_flux_interval_wb": [min(psi), max(psi)],
                    "proxy_visible_envelopes_overlap": max(lo, target[0]) <= min(hi, target[1])})
    return out


def run(pdf, out):
    out = Path(out)
    if out.exists() or out.is_symlink():
        raise ValueError("fresh output required")
    plateaus = measure(source_images(pdf))
    result = {"doi": DOI, "source_pdf_sha256": PDF_SHA, "source_pdf_bytes": PDF_BYTES,
              "source_rgb_pages_sha256": PAGES, "source_license": "CC BY 4.0",
              "source_visible_plateaus": plateaus, "printed_operation_arithmetic": printed_counts(),
              "conditional_native_eq7_proxy": torque_check(plateaus),
              "prior_engineering_p": 4, "prior_engineering_flux_wb": .08,
              "native_pmsm_entry_sha256": PMSM_SHA,
              "source_torque_ripple_report_percent": 12,
              "original_numerical_reproduction": False, "independent_hardware_validation": False,
              "limitations": [
                  "HIL published display, not raw HIL traces or independent hardware.",
                  "Blue inductances are prior testbench characteristics used by HIL.",
                  "Visible colored ink may be partly occluded; display bands not full acquisition.",
                  "Same plotted time windows do not establish synchronized source signals.",
              "Torque ripple denominator/window unknown; displayed span/command is conditional.",
                  "Pole count and flux proxy not identified; Eq7 test is only conditional.",
              "Operation-count arithmetic not execution-time or implementation proof.",
                  "No author error accusation or full-paper acceptance."],
              "entry_sha256": sha(Path(__file__).read_bytes())}
    data = encode(result)
    with tempfile.TemporaryDirectory(dir=out.parent) as d:
        stage = Path(d)/"stage"
        stage.mkdir()
        (stage/"result.json").write_bytes(data)
        (stage/"receipt.json").write_bytes(encode({"source_pdf_sha256": PDF_SHA,
                                                   "result_sha256": sha(data)}))
        if out.exists() or out.is_symlink():
            raise ValueError("fresh output required")
        stage.rename(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    run(args.source_pdf, args.out)
