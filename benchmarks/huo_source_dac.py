"""Huo original DAC Fig11/12 phase vs magnitude criterion, not raw FRF."""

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

from benchmarks.huo_paper_binding import PDF_SHA

DOI = "10.15938/j.emc.2024.09.014"
URL = "https://emc.hrbust.edu.cn/#/digest?ArticleID=6188"
PDF_URL = "https://emc.hrbust.edu.cn/api/api/Web/OpenArticleFilebyGuidNew?Id=5f9f20f1-e437-46af-b7eb-0d01543db022"
PDF_BYTES = 11010582
PINS = (
    ((1890, 4746), "2f93e708c721662c844637abf52385b08d7ab0db8c557d0f341c0659203a8c1d"),
    ((1890, 2383), "dce25d0cb543cf445f5a5c0509a5c5f9d45a092688464b902b13148b0484454c"),
)
# Embedded raster page 7 (printed p168): y-top/bottom, frequency, time/div,
# source prose phase lag. Scope plots have 12 x 8 divisions.
PANELS = {
    "11a": (0, 33, 981, 250.0, 0.001, 8.91, "single"),
    "11b": (0, 1215, 2166, 300.0, 0.001, 11.7, "single"),
    "11c": (0, 2403, 3354, 250.0, 0.001, 6.3, "dual"),
    "11d": (0, 3579, 4524, 300.0, 0.001, 9.17, "dual"),
    "12a": (1, 39, 990, 712.0, 0.0005, 45.13, "single"),
    "12b": (1, 1227, 2178, 1250.0, 0.0002, 45.20, "dual"),
}
X0, X1 = 244, 1674
YDIV_A = 0.93
SOURCE_REFERENCE_A = 1.1625
THRESHOLDS = (20, 35, 50)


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

    result = []
    with tempfile.TemporaryDirectory() as temp:
        p = Path(temp) / "source.pdf"
        p.write_bytes(raw)
        prefix = Path(temp) / "fig"
        subprocess.run(
            ["pdfimages", "-f", "7", "-l", "7", "-png", str(p), str(prefix)],
            check=True,
            capture_output=True,
            timeout=60,
        )
        for i, (size, digest) in enumerate(PINS):
            with Image.open(Path(temp) / f"fig-{i:03}.png") as im:
                rgb = im.convert("RGB")
                if rgb.size != size or sha(rgb.tobytes()) != digest:
                    raise ValueError("source raster identity mismatch")
                result.append(np.asarray(rgb).astype(np.int16))
    return result


def trace_mask(image, color, threshold):
    r, g, b = image.transpose(2, 0, 1)
    if color == "reference":
        return (r > 150) & (g > 130) & (r - b > 50 + threshold) & (g - b > 40 + threshold)
    if color == "feedback":
        return (g - r > threshold) & (b - r > threshold) & (abs(g - b) < 60) & (g > 70)
    raise ValueError("unknown trace color")


def representative(mask, center, scale, method):
    vals = np.full(mask.shape[1], np.nan)
    spans = []
    for x in range(mask.shape[1]):
        y = np.flatnonzero(mask[:, x])
        if len(y):
            p = float(np.median(y)) if method == "median" else float((y.min() + y.max()) / 2)
            vals[x] = (center - p) * scale
            spans.append((y.max() - y.min()) * scale)
    coverage = float(np.mean(np.isfinite(vals)))
    if coverage < 0.95:
        raise ValueError("insufficient visible trace coverage")
    return vals, coverage, float(np.median(spans))


def harmonic(t, values, f):
    valid = np.isfinite(values)
    if np.mean(valid) < 0.95:
        raise ValueError("insufficient harmonic fitting coverage")
    tt = t[valid]
    y = values[valid]
    phase = 2 * np.pi * f * tt
    design = np.column_stack([np.ones(len(tt)), np.sin(phase), np.cos(phase)])
    coeff = np.linalg.lstsq(design, y, rcond=None)[0]
    pred = design @ coeff
    residual = float(np.sqrt(np.mean((y - pred) ** 2)))
    # Independent normal-equation evaluation, not another source waveform.
    normal = np.linalg.solve(design.T @ design, design.T @ y)
    err = float(max(abs(normal - coeff)))
    if err > 1e-10:
        raise ValueError("harmonic solver parity failed")
    return complex(coeff[1], coeff[2]), residual, err


def fit_panel(image, name):
    _, y0, y1, nom_f, div, printed_phase, mode = PANELS[name]
    dy = (y1 - y0) / 8
    scale = YDIV_A / dy
    center = (y0 + y1) / 2
    # Crop the reviewed signal band; excludes labels, outer scope icons and grid borders.
    yl, yh = round(center - 2.4 * dy), round(center + 2.4 * dy)
    variants = []
    for trim, threshold, method in itertools.product((30, 60, 90), THRESHOLDS, ("median", "mid")):
        rgb = image[yl:yh, X0 + trim : X1 - trim]
        t = (np.arange(rgb.shape[1]) + trim) * div * 12 / (X1 - X0)
        ref, rc, rs = representative(
            trace_mask(rgb, "reference", threshold), center - yl, scale, method
        )
        fb, fc, fs = representative(
            trace_mask(rgb, "feedback", threshold), center - yl, scale, method
        )
        # Independently estimate visible reference frequency near the printed value,
        # and preserve both printed-frequency and ref-fit branches.
        grid = nom_f * np.linspace(0.98, 1.02, 41)
        fit_f = float(min(grid, key=lambda freq: harmonic(t, ref, freq)[1]))
        for f in (nom_f, fit_f):
            rr, re, e1 = harmonic(t, ref, f)
            ff, fe, e2 = harmonic(t, fb, f)
            if min(abs(rr), abs(ff)) <= 0:
                raise ValueError("zero harmonic amplitude")
            h = ff / rr
            variants.append(
                {
                    "trim_px": trim,
                    "threshold": threshold,
                    "representative": method,
                    "fit_frequency_hz": f,
                    "reference_peak_a": abs(rr),
                    "feedback_peak_a": abs(ff),
                    "gain": abs(h),
                    "lag_deg": -math.degrees(math.atan2(h.imag, h.real)),
                    "reference_fit_rms_a": re,
                    "feedback_fit_rms_a": fe,
                    "normal_equation_parity": max(e1, e2),
                    "reference_column_coverage": rc,
                    "feedback_column_coverage": fc,
                    "reference_median_visible_ink_span_a": rs,
                    "feedback_median_visible_ink_span_a": fs,
                }
            )
    gain = [min(v["gain"] for v in variants), max(v["gain"] for v in variants)]
    lag = [min(v["lag_deg"] for v in variants), max(v["lag_deg"] for v in variants)]
    # Conditional guard: +/- 4 pixels relative horizontal localization and
    # +/- 4 pixels amplitude (approx stroke/axis-read allowance), not a
    # confidence bound on unseen samples or the unknown DAC filtering.
    phase_uncert = 360 * nom_f * div * 12 * 4 / (X1 - X0)
    amp_uncert = 4 * scale
    gain_guard = [
        min(
            (v["feedback_peak_a"] - amp_uncert) / (v["reference_peak_a"] + amp_uncert)
            for v in variants
        ),
        max(
            (v["feedback_peak_a"] + amp_uncert) / (v["reference_peak_a"] - amp_uncert)
            for v in variants
        ),
    ]
    lag_guard = [lag[0] - phase_uncert, lag[1] + phase_uncert]
    return {
        "mode": mode,
        "nominal_frequency_hz": nom_f,
        "printed_phase_lag_deg": printed_phase,
        "printed_phase_in_guard": lag_guard[0] <= printed_phase <= lag_guard[1],
        "display_fit_gain_range": gain,
        "display_fit_lag_deg_range": lag,
        "display_gain_guard": gain_guard,
        "display_lag_deg_guard": lag_guard,
        "reference_peak_a_range": [
            min(v["reference_peak_a"] for v in variants),
            max(v["reference_peak_a"] for v in variants),
        ],
        "variant_count": len(variants),
        "variants": variants,
        "display_only_not_raw_frf": True,
    }


def conditional_model(panels):
    """Reuse existing lifted/native fixture; not source motor/PI identification."""
    from benchmarks import ab8_huo_lift as old

    model = old.load_bound_model()
    rows = []
    for panel, mode, f in (
        ("12a", "single", 712.0),
        ("12b", "axis", 1250.0),
        ("12b", "literal", 1250.0),
    ):
        # One predeclared historical grid hypothesis, no gain fitting.
        metric, _ = old.native(15e-6, 0.2, 2 * math.pi * 1250, 0.5, mode, f, model=model, N=2000)
        g = metric["gain"]
        lag = -metric["phase"]
        gb, lb = panels[panel]["display_gain_guard"], panels[panel]["display_lag_deg_guard"]
        metric.update(
            panel=panel,
            inside_visible_gain=gb[0] <= g <= gb[1],
            inside_visible_lag=lb[0] <= lag <= lb[1],
        )
        rows.append(metric)
    return {
        "scope": "historical locked-shaft small-signal fixture; not author's parameters",
        "no_fit_to_source": True,
        "native_records": 6000,
        "cases": rows,
    }


def analyze(images, with_native=False):
    panels = {name: fit_panel(images[p[0]], name) for name, p in PANELS.items()}
    ratio = {}
    for mode, high, low in (("single", "12a", ("11a", "11b")), ("dual", "12b", ("11c", "11d"))):
        hg = panels[high]["display_gain_guard"]
        low_min = min(panels[p]["display_gain_guard"][0] for p in low)
        low_max = max(panels[p]["display_gain_guard"][1] for p in low)
        ratio[mode] = {
            "high_frequency_to_visible_low_frequency_gain": [hg[0] / low_max, hg[1] / low_min],
            "minus_3db_ratio": math.sqrt(0.5),
            "not_dc_gain_or_actual_3db_crossing": True,
        }
    return {
        "schema": "oeal.huo-source-dac/1",
        "doi": DOI,
        "source_url": URL,
        "source_pdf_url": PDF_URL,
        "source_pdf_sha256": PDF_SHA,
        "source_pdf_bytes": PDF_BYTES,
        "source_access": "publisher IsOA/DownLoad true; redistribution rights not asserted",
        "page": 7,
        "embedded_raster_rgb_sha256": [v[1] for v in PINS],
        "source_conditions": {
            "hardware": "STM32G431",
            "control_period_s": 50e-6,
            "switching_hz": 20000,
            "reference_peak_a": SOURCE_REFERENCE_A,
            "experiment_signal": "controller DAC output",
            "source_bandwidth_phase_witness_deg": [45.13, 45.20],
            "reported_bandwidth_hz": [712, 1250],
        },
        "panels": panels,
        "conditional_gain_ratio": ratio,
        "prior_native_condition_check": conditional_model(panels) if with_native else None,
        "original_numerical_reproduction": False,
        "independent_hardware_validation": False,
        "limits": [
            "Raster color representatives do not reproduce measured sample epochs, "
            "DAC scaling/filter, scope processing or authors' phase algorithm.",
            "Guard is display-sensitivity allowance, not metrological confidence.",
            "The source experimental bandwidth claim uses near-45 degree lag; "
            "the magnitude -3dB definition requires a separate FRF.",
            "No original R/L/flux/PI/selected increment or switching epoch is inferred.",
        ],
    }


def run(path, out, verify=False, with_native=False):
    result = encoded(analyze(read_images(path), with_native=with_native))
    receipt = encoded(
        {
            "schema": "oeal.huo-source-dac-receipt/1",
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
    p.add_argument("--with-native", action="store_true")
    a = p.parse_args()
    run(a.source_pdf, a.out, a.verify_only, a.with_native)


if __name__ == "__main__":
    main()
