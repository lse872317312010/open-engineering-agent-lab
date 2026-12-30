"""Hu Fig13 source stair-step measurement holdout; source-bound conditional native model."""
import argparse
import hashlib
import itertools
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import ab3_hu as model
from benchmarks import ab4_hu as calibration

DOI = "10.1109/TTE.2025.3619989"
PDF_SHA = "785cbaadc2ccc0520bf99ac14cf90da2f4a531fa864be0dd7e69eea1be5c02f6"
PDF_BYTES = 4287763
PAGE_SHA = "f20e2a900815866ed84d9a5c4fa94b1cf780119bc53b014ee2e6a6d20fd832d0"
SIZE = (2210, 2860)
ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/ab3_hu.py": "125768623a71e5e0343c6496029aab7a855de7f4b69e805bde755d5de167842e",
    "benchmarks/ab4_hu.py": "fe9770a7ca67726ab4b166289b2cccab6c4c1be6205199d10a808b52fa122895",
    "benchmarks/reproduce_hu_fscd.py":
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093",
    "benchmarks/ab4_hu_facts.json":
        "012928eba004d30278b1d91f7275b23b212339a17d20607030987d6beb3be16e",
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/current_control.py":
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2",
}
# Reference edge at t=25ms; one 1ms step 16.88px; zero/eight current axis ticks.
CAL = {1: (356.7, 414.5, 246.7), 2: (741.3, 414.5, 246.7),
       3: (356.7, 653.4, 485.6), 4: (741.3, 653.4, 485.6)}
DX = 16.88
THRESHOLDS = (35, 50, 65)
OFFSETS = (-2, 0, 2)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


def source_image(pdf):
    pdf = Path(pdf)
    if pdf.is_symlink() or not pdf.is_file() or pdf.stat().st_size != PDF_BYTES:
        raise ValueError("Hu accepted PDF identity/size mismatch")
    data = pdf.read_bytes()
    if sha(data) != PDF_SHA:
        raise ValueError("Hu accepted PDF SHA mismatch")
    if not shutil.which("pdftoppm"):
        raise ValueError("Poppler pdftoppm required")
    from PIL import Image

    with tempfile.TemporaryDirectory() as d:
        path = Path(d)/"source.pdf"
        path.write_bytes(data)
        prefix = Path(d)/"page"
        subprocess.run(["pdftoppm", "-f", "9", "-l", "9", "-r", "260", "-png",
                        "-singlefile", str(path), str(prefix)], check=True,
                       timeout=60, capture_output=True)
        with Image.open(prefix.with_suffix(".png")) as image:
            rgb = image.convert("RGB")
            if rgb.size != SIZE or sha(rgb.tobytes()) != PAGE_SHA:
                raise ValueError("Hu page raster identity mismatch")
            return np.asarray(rgb).astype(np.int16)


def axis_interval(y_pixels, y0, y8, guard):
    """Independent trace and two-axis-anchor corner uncertainty."""
    values = [8*(z0-y)/(z0-z8) for y, z0, z8 in itertools.product(
              (min(y_pixels)-guard, max(y_pixels)+guard), (y0-guard, y0+guard),
              (y8-guard, y8+guard))]
    return [float(min(values)), float(max(values))]


def extract_aperture(image, m, k, axis, threshold, offset):
    x0, y0, y8 = CAL[m]
    center = round(x0+(k+.5)*DX)+offset
    # Selected band excludes labels below the plot; d near the zero axis.
    low, high = ((int(y8)-3, int(y0)-8) if axis == "q" else (int(y0)-18, int(y0)+18))
    r, g, b = image[low:high, center-3:center+4].transpose(2, 0, 1)
    mask = ((r-g > threshold) & (r-b > threshold)) if axis == "q" else (
        (b-r > threshold) & (g-r > threshold/2))
    support = mask.sum(axis=1)
    ys = np.flatnonzero(support)
    groups = [c for c in np.split(ys, np.where(np.diff(ys) > 1)[0]+1) if len(c)]
    strength = [int(np.sum(support[g])) for g in groups]
    if not strength or max(strength) < 7:
        return {"threshold": threshold, "offset_px": offset, "status": "unresolved_ink"}
    # Retain any plausible competing ink group (e.g. red annotation arrow).
    top = max(strength)
    plausible = [g for g, n in zip(groups, strength, strict=True) if n >= .75*top]
    # Select no false precision when annotation competes; include its entire interval.
    pixels = np.concatenate(plausible)+low
    return {"threshold": threshold, "offset_px": offset, "plausible_groups": len(plausible),
            "strongest_ink": top, "y_pixels": [int(pixels.min()), int(pixels.max())],
            "nominal_center_a": float(8*(y0-np.median(pixels))/(y0-y8)),
            "primary_bounds_a": axis_interval(pixels, y0, y8, 1.),
            "wide_bounds_a": axis_interval(pixels, y0, y8, 2.)}


def read_samples(image):
    result = {}
    for m in CAL:
        samples = []
        for k in range(13):  # display plateau centered at 25+k+0.5ms holds sample k
            row = {"k_after_command": k}
            for axis in ("d", "q"):
                variants = [extract_aperture(image, m, k, axis, t, x)
                            for t, x in itertools.product(THRESHOLDS, OFFSETS)]
                resolved = [v for v in variants if "status" not in v]
                if not resolved:
                    raise ValueError("all Hu source sample variants unresolved")
                row[axis] = {
                    "variants": variants, "unresolved_variants": len(variants)-len(resolved),
                    "any_ambiguous_group": any(v["plausible_groups"] > 1 for v in resolved),
                    "primary_bounds_a": [min(v["primary_bounds_a"][0] for v in resolved),
                                         max(v["primary_bounds_a"][1] for v in resolved)],
                    "wide_bounds_a": [min(v["wide_bounds_a"][0] for v in resolved),
                                      max(v["wide_bounds_a"][1] for v in resolved)],
                    "display_center_a": float(np.median([v["nominal_center_a"] for v in resolved])),
                }
            samples.append(row)
        first = samples[1]["q"]["wide_bounds_a"]
        baseline = samples[0]["q"]["wide_bounds_a"]
        delta = [first[0]-baseline[1], first[1]-baseline[0]]
        y0, y8 = CAL[m][1:]
        base_y, first_y = ([p for v in samples[k]["q"]["variants"] if "status" not in v
                            for p in v["y_pixels"]] for k in (0, 1))
        # Shared vertical anchors cancel the common zero offset between two samples.
        common = [8*(a-b)/scale for a, b, scale in itertools.product(
            (min(base_y)-2, max(base_y)+2), (min(first_y)-2, max(first_y)+2),
            (y0-y8-4, y0-y8+4))]
        result[str(m)] = {"samples": samples, "visible_first_increment_guard_a": delta,
                          "first_increment_common_axis_guard_a": [min(common), max(common)],
                          "printed_first_increment_a": model.FIRST_Q.get(m),
                          "m_equals_n_zero_increment_within_guard": delta[0] <= 0 <= delta[1]
                          if m == 4 else None}
    return result


def native_trials(source):
    for f, digest in PINS.items():
        if sha((ROOT/f).read_bytes()) != digest:
            raise ValueError("Hu canonical model/core identity mismatch")
    # Frozen previous Fig12(a) calibration; never fit on these Fig13 holdouts.
    flux = calibration.flux(calibration.FACTS["f12"][0][0][0])
    branches = []
    for m, variant in itertools.product(range(1, 5), ("nominal", "printed_beta")):
        report, samples, slots = model.simulate(model.Setup(13, m, flux=flux, variant=variant))
        if len(samples) != 43 or len(slots) != 172:
            raise ValueError("Hu native clock mismatch")
        if report["clips"] or report["max_native_exact_a"] > 1e-7:
            raise ValueError("Hu native conditional/reference gate failed")
        bounds = source[str(m)]["samples"]
        compare = []
        for k, obs in enumerate(bounds):
            row = samples[25+k]
            native_values = {axis: float(row["i"+axis]) for axis in ("d", "q")}
            rec = {"k_after_command": k, "native_a": native_values,
                   "axis": {}}
            for axis in ("d", "q"):
                val = native_values[axis]
                o = obs[axis]
                a, b = o["wide_bounds_a"]
                p, q = o["primary_bounds_a"]
                rec["axis"][axis] = {
                    "inside_primary": p <= val <= q, "inside_wide": a <= val <= b,
                    "ambiguous_source_group": o["any_ambiguous_group"],
                    "outside_wide_a": max(a-val, val-b, 0.),
                }
            compare.append(rec)
        count = {axis: {level: sum(r["axis"][axis]["inside_"+level] for r in compare)
                        for level in ("primary", "wide")} for axis in ("d", "q")}
        branches.append({"m": m, "variant": variant, "native_report": report,
                         "actual_native_samples": samples, "actual_native_slots_sha256": sha(
                             encode(slots)), "comparison": compare, "counts_in_guard": count})
    return flux, branches


def run(pdf, out):
    out = Path(out)
    if out.exists() or out.is_symlink():
        raise ValueError("fresh output required")
    source = read_samples(source_image(pdf))
    flux, branches = native_trials(source)
    result = {"doi": DOI, "source_pdf_sha256": PDF_SHA, "source_pdf_bytes": PDF_BYTES,
              "source_page_rgb_sha256": PAGE_SHA, "source_samples": source,
              "native_branches": branches, "core_pins": PINS,
              "source_clock_s": .001, "switching_hz": 2000, "n": 4,
              "source_license": "accepted manuscript, personal use, no redistribution",
              "controller_K": .5, "controller_alpha": .1, "source_reference_A": [1.6, 6.6],
              "effective_flux_proxy_from_prior_fig12": flux,
              "original_numerical_reproduction": False, "hardware_acceptance": False,
              "limitations": [
                  "Accepted manuscript display, not acquired sensor samples.",
                  "Slot/clock/calibration guarded; graph labels may contaminate visible ink.",
              "Native variant conditional on prior effective flux, normalization and AR.",
              "13 plotted epochs include k0; Vdc300 source rating, no real PWM.",
                  "No fit on Fig13; author exact gains, raw points and timing unavailable.",
                  "No author error or full hardware admission."],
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
