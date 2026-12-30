"""Wang joint ADRC original displayed measurement reconciliation, not raw replay."""
import argparse
import hashlib
import itertools
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

DOI = "10.3390/app15105476"
PDF_URL = ("https://mdpi-res.com/d_attachment/applsci/applsci-15-05476/"
           "article_deploy/applsci-15-05476.pdf")
PDF_SHA = "de2f04daa960b3a85a9953b94a7393f2303a94ce10e7915e4e51335b6d27bc57"
PDF_BYTES = 2514866
# exact extracted luminance bytes. Source axis coordinates independently inspected.
PANELS = {
    "14a": (6, (1052, 525), "3ff7153861ed51588c7e5480f0988730f14770ceabe54023b9c53fd376358c2e"),
    "14b": (7, (1086, 542), "7557d29095b6f3f4f386c3873e9a30c7d1dafcc2a62a8fa51d8ddd257fbb6ac0"),
    "15a": (8, (970, 484), "f72d9955cd079d517f252abe92013032750c4a7cbeb02d7838f073e2d478b43e"),
    "15c": (10, (1069, 533), "afbf38339588bf93e9799b331eb92c785b95540fa872fb9009593bfd4ae466a3"),
    "17a": (14, (1043, 521), "4831fbbc768819ec316426b541b7c6d0252d16844a96a238ae2ff4038f9ea98e"),
    "17b": (15, (1063, 530), "d0103fe03b8ceb79f495b84f1e53d819fa24e263c09c01cbf49b0e08cacd222e"),
}
# x crop, y crop, calibration y1/value1, y2/value2. Angle plot full visible interior.
ANGLES = {
    "14a": ((137, 941), (25, 442), (47., 30.), (421., -20.)),
    "14b": ((140, 971), (25, 456), (60., 8.), (440., -12.)),
    "17a": ((135, 933), (25, 438), (21., 30.), (409., -30.)),
    "17b": ((138, 952), (25, 445), (49., 12.), (450., -16.)),
}
# Common visible plateau roughly 0.6–1.65s, not the deceleration fluctuation window.
# Last two arguments: y and x grid anchor/pitch for rejecting dashed grid pixels.
PLATEAUS = {
    "15a": ((285, 702), (23, 405), (69.5, 300.), (399.5, 200.),
            (69.5, 16.5), (122.5, 40.)),
    "15c": ((261, 600), (25, 449), (112.5, 300.), (39.5, 320.),
            (112.5, 18.5), (134.5, 63.75)),
}
METRICS = ("trajectory_speed_fluctuation", "joint_speed_fluctuation",
           "joint_angle_fluctuation", "vibration_amplitude", "vibration_velocity",
           "vibration_acceleration")
# Tables 2–3 numeric cells only. Table3 condition mismatch preserved below.
TABLES = {
    "50": ((20, 11, 25, .599, 9.65, .47), (5, 5, 9, .231, 4.77, .33)),
    "300_or_400": ((11, 12, 28, .322, 8.32, 1.19), (4, 5, 13, .311, 6.86, .52)),
}
SUMMARY = (20., 53.3, 35.3, 30.9, 23.4, 24.6)
HALF_LAST_DIGIT = (.5, .5, .5, .0005, .005, .005)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


def source_images(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size != PDF_BYTES:
        raise ValueError("source PDF identity/size mismatch")
    raw = path.read_bytes()
    if sha(raw) != PDF_SHA:
        raise ValueError("source PDF SHA mismatch")
    if shutil.which("pdfimages") is None:
        raise ValueError("local Poppler pdfimages required")
    from PIL import Image

    images = {}
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)/"source.pdf"
        p.write_bytes(raw)
        prefix = Path(d)/"image"
        subprocess.run(["pdfimages", "-f", "15", "-l", "19", "-png", str(p), str(prefix)],
                       check=True, timeout=60, capture_output=True)
        for name, (i, size, digest) in PANELS.items():
            with Image.open(Path(d)/f"image-{i:03}.png") as im:
                image = im.convert("L")
                if image.size != size or sha(image.tobytes()) != digest:
                    raise ValueError("source chart pixel identity mismatch")
                images[name] = np.asarray(image).copy()
    return images


def interval(y, a, b, guard):
    # Both axis anchors and visible ink can independently vary by guard pixels.
    values = [v0+(v1-v0)*(q-y0)/(y1-y0)
              for q, y0, y1 in itertools.product(
                  (y-guard, y+guard), (a[0]-guard, a[0]+guard), (b[0]-guard, b[0]+guard))
              for v0, v1 in [(a[1], b[1])]]
    return [min(values), max(values)]


def visible_extrema(image, config, angle):
    x, y, a, b = config[:4]
    crop = image[y[0]:y[1], x[0]:x[1]]
    variants = []
    for threshold, radius, guard in itertools.product((32, 64, 96), (1, 2, 3) if angle
                                                       else (2, 3, 4), (2, 4)):
        mask = crop < threshold
        if angle:
            # Remove long horizontal gray/black grid lines. No fill of missing ink.
            rows = mask.mean(axis=1) > .25
            for k in np.flatnonzero(rows):
                mask[max(0, k-radius):k+radius+1, :] = False
        else:
            # Explicit dotted grid pitch, with increasingly wide rejection.
            gy, gx = config[4:]
            yy, xx = np.arange(*y), np.arange(*x)
            rows = abs((yy-gy[0]+gy[1]/2) % gy[1]-gy[1]/2) <= radius
            cols = abs((xx-gx[0]+gx[1]/2) % gx[1]-gx[1]/2) <= radius
            mask[rows, :] = False
            mask[:, cols] = False
        ys, xs = np.where(mask)
        if len(ys) < 100 or len(np.unique(xs)) < 100:
            raise ValueError("insufficient visible ink")
        first, last = int(ys.min())+y[0], int(ys.max())+y[0]
        upper, lower = interval(first, a, b, guard), interval(last, a, b, guard)
        variants.append({"threshold": threshold, "grid_radius_px": radius,
                         "axis_and_ink_guard_px": guard, "ink_pixels": len(ys),
                         "covered_columns": len(np.unique(xs)),
                         "peak_bounds": upper, "trough_bounds": lower,
                         "half_span_bounds": [(upper[0]-lower[1])/2, (upper[1]-lower[0])/2]})

    def union(key):
        return [min(v[key][0] for v in variants), max(v[key][1] for v in variants)]

    return {"variants": variants, "peak_bounds": union("peak_bounds"),
            "trough_bounds": union("trough_bounds"), "half_span_bounds": union("half_span_bounds")}


def ratio_guard(before, after, half_digit):
    if before <= half_digit or after <= half_digit:
        raise ValueError("invalid rounded ratio domain")
    return [100*(after-half_digit)/(before+half_digit),
            100*(after+half_digit)/(before-half_digit)]


def table_audit():
    result = {}
    for key, rows in TABLES.items():
        ratios = []
        for metric, before, after, eps, claimed in zip(METRICS, *rows, HALF_LAST_DIGIT,
                                                        SUMMARY, strict=True):
            r = ratio_guard(before, after, eps)
            ratios.append({"metric": metric, "printed_before": before, "printed_after": after,
                           "residual_percent": 100*after/before,
                           "residual_rounding_guard_percent": r,
                           "reported_summary_percent": claimed,
                           "summary_within_residual_guard": r[0] <= claimed <= r[1],
                           "summary_within_reduction_guard": 100-r[1] <= claimed <= 100-r[0]})
        result[key] = ratios
    return result


def analyze(images):
    angles = {k: visible_extrema(images[k], cfg, True) for k, cfg in ANGLES.items()}
    plat = {k: visible_extrema(images[k], cfg, False) for k, cfg in PLATEAUS.items()}
    compare = {}
    for fig, table in (("14", "50"), ("17", "300_or_400")):
        a, b = (angles[fig+k]["half_span_bounds"] for k in "ab")
        compare[fig] = {"half_span_residual_percent_guard": [100*b[0]/a[1], 100*b[1]/a[0]],
                        "printed_half_span_before_after": [t[2] for t in TABLES[table]]}
    return {"doi": DOI, "source_pdf_sha256": PDF_SHA, "source_pdf_bytes": PDF_BYTES,
            "source_license": "CC BY 4.0", "image_identities": PANELS,
            "angle_visible_extrema_arcseconds": angles, "plateau_visible_extrema_mm_s": plat,
            "source_table_comparison": table_audit(), "angle_half_span_comparison": compare,
            "table3_speed_condition": {"caption_and_text_mm_s": 300,
                                       "table_foc_mm_s": 300, "table_adrc_mm_s": 400,
                                       "adrc_display_plateau_has_400_mm_s":
                                           plat["15c"]["peak_bounds"][1] >= 400,
                                       "matched_source_condition_verified": False},
            "raw_data_available_in_paper": False, "author_controller_gains_available": False,
            "limitations": [
                "Published measurement display only; no raw sample timing or hidden extrema.",
                            "Angle asymmetry means half-span is not peak absolute magnitude.",
                "Figure 15 plateau window is not the specified deceleration fluctuation.",
                            "Table3 condition mismatch retained, no causal comparison claim.",
                "Exact evaluation windows, sensor processing, joint gains and loads absent.",
                            "No author error, native reproduction or hardware acceptance claim."],
            "original_numerical_reproduction": False, "independent_hardware_validation": False}


def run(path, out, verify=False):
    path, out = Path(path), Path(out)
    if out.is_symlink() or (out.exists() and not verify):
        raise ValueError("fresh output required")
    result = encoded(analyze(source_images(path)))
    receipt = encoded({"source_pdf_sha256": PDF_SHA, "result_sha256": sha(result),
                       "entry_sha256": sha(Path(__file__).read_bytes())})
    if verify:
        if not out.is_dir() or {x.name for x in out.iterdir()} != {"result.json", "receipt.json"}:
            raise ValueError("receipt inventory differs")
        if any((out/n).is_symlink() or (out/n).read_bytes() != data
               for n, data in (("result.json", result), ("receipt.json", receipt))):
            raise ValueError("source measurement replay mismatch")
        return
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        stage = Path(temp)/"stage"
        stage.mkdir()
        (stage/"result.json").write_bytes(result)
        (stage/"receipt.json").write_bytes(receipt)
        if out.exists() or out.is_symlink():
            raise ValueError("fresh output required")
        stage.rename(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--verify-only", action="store_true")
    args = p.parse_args()
    run(args.source_pdf, args.out, args.verify_only)
