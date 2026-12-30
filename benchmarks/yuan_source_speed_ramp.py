"""Source Fig12 measured ramp aperture and conditional native PIN comparison."""
import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from numpy.polynomial.legendre import leggauss

from benchmarks import ab8_yuan_speed_epoch as native

DOI = "10.1109/TIE.2025.3567673"
PDF_SHA = native.SOURCE_SHA
PDF_BYTES = 7503018
IMAGE_SHA = "b954d0eee451a965b8b4f54fe764a4adb1f3473a6f882914e588a44f5f8924fa"
IMG_SIZE = (1700, 2200)
SPEED_CROPS = {"1": (237, 292), "2": (466, 517), "3": (692, 744), "4": (920, 975)}
CURRENT_CROPS = {"1": (165, 236), "2": (392, 463), "3": (618, 690), "4": (848, 917)}
# Fig12 horizontal plot width 635px/10div; speed/current vertical grid minor pitch ~5.3px.
# Width and grid calibration are separate from source display pixel identity.
X_DIV = 63.5
Y_DIV = 5.3
TABLE_II_US = ((1.1, 1.2, 1., 1.), (2.1, 2.1, 2., 1.9),
               (2.2, 2.7, 2.2, 2.), (2.3, 2., 1.8, 1.6))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


def source_image(pdf):
    pdf = Path(pdf)
    if pdf.is_symlink() or not pdf.is_file() or pdf.stat().st_size != PDF_BYTES:
        raise ValueError("Yuan accepted PDF identity/size mismatch")
    data = pdf.read_bytes()
    if sha(data) != PDF_SHA:
        raise ValueError("Yuan accepted PDF SHA mismatch")
    if not shutil.which("pdftoppm"):
        raise ValueError("Poppler pdftoppm required")
    from PIL import Image

    with tempfile.TemporaryDirectory() as d:
        path = Path(d)/"source.pdf"
        path.write_bytes(data)
        prefix = Path(d)/"page"
        subprocess.run(["pdftoppm", "-f", "9", "-l", "9", "-r", "200", "-png",
                        "-singlefile", str(path), str(prefix)], check=True,
                       timeout=60, capture_output=True)
        with Image.open(prefix.with_suffix(".png")) as image:
            rgb = image.convert("RGB")
            if rgb.size != IMG_SIZE or sha(rgb.tobytes()) != IMAGE_SHA:
                raise ValueError("Yuan source raster identity differs")
            return np.asarray(rgb).astype(np.int16)


def speed_aperture(image, crop, threshold):
    lo, hi = crop
    r, g, b = image[lo:hi, 220:650].transpose(2, 0, 1)
    mask = (r-g > threshold) & (r-b > threshold)
    columns = []
    for k in range(mask.shape[1]):
        y = np.flatnonzero(mask[:, k])
        # Reject ambiguous columns, e.g. vertical aperture marker contamination.
        if len(y) and np.ptp(y) <= 4:
            columns.append((k+220, float(np.median(y)+lo)))
    if len(columns) < 400:
        raise ValueError("insufficient red speed trace columns")
    x, y = np.asarray(columns).T
    y0 = float(np.median(y[(x >= 230) & (x < 350)]))
    peak = float(np.min(y[(x >= 420) & (x < 540)]))
    tail = float(np.median(y[(x >= 580) & (x < 640)]))
    if y0-peak < 20 or not peak < tail < y0:
        raise ValueError("unresolved speed aperture")
    crosses = []
    for fraction in (.1, .9):
        level = y0-(y0-peak)*fraction
        candidates = x[(x > 350) & (y < level)]
        if not len(candidates):
            raise ValueError("unresolved speed threshold crossing")
        crosses.append(float(candidates[0]))
    return {"threshold": threshold, "readable_columns": len(x), "baseline_y": y0,
            "peak_y": peak, "tail_window_median_y": tail, "crossing_x": crosses}


def crossing_guard(image, crop, variant, guard=1):
    """Vary both relative threshold levels and crossing positions; no interpolation."""
    lo, hi = crop
    r, g, b = image[lo:hi, 220:650].transpose(2, 0, 1)
    mask = (r-g > variant["threshold"]) & (r-b > variant["threshold"])
    points = [(i+220, float(np.median(y)+lo)) for i in range(mask.shape[1])
              if len(y := np.flatnonzero(mask[:, i])) and np.ptp(y) <= 4]
    x, y = np.asarray(points).T
    times = []
    for frac in (.1, .9):
        level = variant["baseline_y"]*(1-frac)+variant["peak_y"]*frac
        # Guard combines baseline/peak level and trace-position tolerance.
        hits = []
        for delta in (-guard*2, guard*2):
            c = x[(x > 350) & (y < level+delta)]
            if not len(c):
                return None
            hits.append(float(c[0]))
        times.append((min(hits)-guard, max(hits)+guard))
    dx = [max(0., times[1][0]-times[0][1]), times[1][1]-times[0][0]]
    return [dx[0]*.1/(X_DIV+1), dx[1]*.1/(X_DIV-1)]


def current_excursion(image, crop, threshold):
    lo, hi = crop
    r, g, b = image[lo:hi, 220:650].transpose(2, 0, 1)
    masks = {"q": (b-r > threshold) & (b-g > threshold),
             "d": (r-b > threshold) & (r-g > threshold/2) & (g-b > 25)}
    out = {}
    for name, mask in masks.items():
        reference, _ = np.where(mask[:, 10:130])
        ys, _ = np.where(mask[:, 215:300])  # Fig12 highlighted x435:520.
        if len(reference) < 60 or len(ys) < 60:
            raise ValueError("unresolved current plot ink")
        ref = float(np.median(reference)+lo)
        a, b = float(ys.min()+lo), float(ys.max()+lo)
        peak = max(abs(a-ref), abs(b-ref))
        # 1 A/div under the indicated horizontal-grid pitch interpretation.
        out[name] = {"baseline_y": ref, "extrema_y": [a, b],
                     "ink_count": len(ys),
                     "absolute_excursion_guard_a": [max(0., peak-4)/(Y_DIV+.5),
                                                    (peak+4)/(Y_DIV-.5)]}
    return out


def analyze(image):
    cases = {}
    for key, crop in SPEED_CROPS.items():
        variants = [speed_aperture(image, crop, t) for t in (80, 120, 160, 190)]
        widths = [crossing_guard(image, crop, v) for v in variants]
        if any(x is None for x in widths):
            raise ValueError("primary guarded rise aperture unresolved")
        wider = [crossing_guard(image, crop, v, guard=2) for v in variants]
        duration = [(v["crossing_x"][1]-v["crossing_x"][0])*.1/X_DIV for v in variants]
        c = [current_excursion(image, CURRENT_CROPS[key], t) for t in (60, 90, 120)]
        cases[key] = dict(variants=variants, nominal_visible_peak_10_90_s=duration,
                          guarded_visible_peak_10_90_s=[min(x[0] for x in widths),
                                                       max(x[1] for x in widths)],
                          wider_2px_guards=wider,
                          current_aperture_variants=c,
                          absolute_current_excursion_guard_a={
                              name: [min(v[name]["absolute_excursion_guard_a"][0] for v in c),
                                     max(v[name]["absolute_excursion_guard_a"][1] for v in c)]
                              for name in ("d", "q")})
    return cases


def native_comparison(pdf, cases):
    src = native.load_bound_source(pdf)
    # Linear 400→900 engineering ramp matching *nominal 10–90% width* of Method4;
    # intentionally not the observed rise-and-drop speed profile.
    ramp = round(float(np.median(cases["4"]["nominal_visible_peak_10_90_s"]))/.8/native.T)*native.T
    tracks = []
    for beta, bus, mode in ((.37, 240., "constant"), (.64, 240., "constant"),
                            (.64, 240., "stale")):
        meta, rows = native.run(ramp, beta, True, mode, bus, src, leggauss(16))
        a = np.asarray(rows)
        if len(a) != round((ramp+.04)/native.T) or not np.isfinite(a).all():
            raise ValueError("incomplete conditional PIN ramp")
        index = {k: i for i, k in enumerate(native.HEADER)}
        def col(name, a=a, index=index):
            return a[:, index[name]]
        after = col("time_s") >= .01
        tracking = {"d": float(np.max(abs(col("next_d")[after]))),
                    "q": float(np.max(abs(col("next_q")[after]-3)))}
        local = float(np.max(col("local_a")))
        global_gap = float(np.max(col("global_a")))
        if local > 1e-7 or global_gap > 2e-6:
            raise ValueError("independent native trajectory mismatch")
        indices = np.unique(np.r_[np.arange(0, len(a), 10), len(a)-1])
        tracks.append({"condition": meta, "peak_tracking_a": tracking,
                       "source_display_guard_intersection": {
                           n: cases["4"]["absolute_current_excursion_guard_a"][n][0] <= tracking[n]
                           <= cases["4"]["absolute_current_excursion_guard_a"][n][1]
                           for n in ("d", "q")},
                       "local_independent_a": local, "global_independent_a": global_gap,
                       "all_rows_sha256": sha(a.astype("<f8").tobytes()),
                       "retained_columns": ["time_s", "omega", "next_d", "next_q", "clipped"],
                       "retained_native_samples": a[indices][:, [index[n] for n in
                           ("time_s", "omega", "next_d", "next_q", "clipped")]].tolist()})
    return ramp, tracks


def run(pdf, out):
    cases = analyze(source_image(pdf))
    ramp, branches = native_comparison(pdf, cases)
    result = {"doi": DOI, "source_pdf_sha256": PDF_SHA, "source_pdf_bytes": PDF_BYTES,
              "source_page9_rgb_sha256": IMAGE_SHA, "source_fig12_aperture": cases,
              "source_controller_ts_s": native.T, "native_linear_ramp_s": ramp,
              "source_reported_load_command_rpm": [400, 900],
              "native_engineering_branches": branches,
              "source_table_ii_printed_us": TABLE_II_US,
              "table_ii_entries_below_one_control_sample": sum(
                  value*1e-6 < native.T for row in TABLE_II_US for value in row),
              "source_fig10_caption_first_four_Lc_over_L": 1.5,
              "source_fig10_caption_second_four_Lc_over_L": .67,
              "source_fig10_prose_first_group_reduced_inductance": True,
              "limitations": [
                  "Accepted manuscript, not publisher final-edition correction.",
              "Visible measured peak-relative rise, not 400→900 command edge or actual samples.",
              "Figure12 measured speed rises and drops; linear ramp is only width-matched.",
              "Voltage bus and Fig12 gains unknown; beta values are separate hypotheses.",
              "Current excursion aperture is conditional grid scale; not exact RMS.",
              "Table II microseconds cannot prove sample-level settling; no silent ms edit.",
              "Figure10 caption/controller vs prose/physical mismatch convention remains open.",
                  "Average inverter, no measured switching deadtime, load dynamics or hardware."],
              "full_original_acceptance": False, "hardware_acceptance": False,
              "native_source_condition_verified": False,
              "entry_sha256": sha(Path(__file__).read_bytes()),
              "native_entry_sha256": sha(Path(native.__file__).read_bytes())}
    out = Path(out)
    if out.exists() or out.is_symlink():
        raise ValueError("fresh output required")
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
