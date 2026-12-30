"""He Sensors 2026 source-figure activation diagnostics, not hardware timing."""

import argparse
import hashlib
import io
import itertools
import json
import tempfile
from pathlib import Path

import numpy as np

DOI = "10.3390/s26031072"
SOURCE = "https://www.mdpi.com/1424-8220/26/3/1072"
BASE = "1449e2df25804d77d6527df9d7bdcc83b8481c55"
# Exact publisher HTML-linked 550-pixel JPEGs (article license CC BY 4.0).
# Manual chart calibration from borders and printed horizontal ticks:
# x: (left/right 0s,10s); y: (zero-value ordinate, known tick ordinate, tick value).
# L and flux use grid ticks rather than assuming axis borders equal full-scale.
PINS = {
    11: (
        "acca345e01a9f2be596be35baf840054e366ac28c66e31504dd6ba3f4c3ffb7a",
        55368,
        429,
        "1770795663",
        ((45, 277), (309, 541)),
        ((115, 10, 1), (230, 157.5, 6), (354, 275, 0.15)),
    ),
    12: (
        "63166cdceeff5cc3adf8fbe877f795217ddf732940239a3ca46938c1d489e19d",
        45088,
        381,
        "1770795666",
        ((39, 269), (309, 539)),
        ((101, 9, 1), (207, 147.5, 10), (305, 218, 0.2)),
    ),
    13: (
        "28f668db7b4137a5110e864cb9a91ce9136d633bcf5df7f07a51e28e159384c6",
        52411,
        384,
        "1770795668",
        ((49, 281), (309, 541)),
        ((98, 9, 1), (205.5, 136.5, 6), (309, 215, 0.2)),
    ),
    14: (
        "14701d2e711d8d0fd9c34eb55b440e7319e631b3335eb155bf259c1875231f26",
        51025,
        400,
        "1770795670",
        ((47, 264), (319, 536)),
        ((105, 8, 1), (214.5, 150.5, 10), (326, 229, 0.2)),
    ),
}
NOMINAL = (0.64, 5.5, 0.142)
LABELS = ("R_ohm", "L_mH", "psi_Wb")
# Text §4.1, not digitized values. One number per panel/parameter.
TEXT = {
    (11, 0): (0.675, 5.278, 0.1385),
    (11, 1): (0.732, 5.213, 0.1378),
    (12, 0): (0.675, 5.278, 0.1385),
    (12, 1): (0.912, 6.498, 0.1261),
    (13, 0): (0.673, 5.561, 0.1387),
    (13, 1): (0.713, 5.363, 0.1381),
    (14, 0): (0.673, 5.561, 0.1387),
    (14, 1): (0.528, 4.375, 0.1541),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def image_url(fig):
    return (
        "https://mdpi-res.com/sensors/sensors-26-01072/article_deploy/html/images/"
        f"sensors-26-01072-g{fig:03d}-550.jpg?{PINS[fig][3]}="
    )


def read_image(root, fig):
    from PIL import Image

    pin, size, height, *_ = PINS[fig]
    path = root / f"fig{fig:03d}.jpg"
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing or linked source image: {path.name}")
    raw = path.read_bytes()
    if len(raw) != size or sha(raw) != pin:
        raise ValueError(f"Source hash mismatch: {path.name}")
    with Image.open(io.BytesIO(raw)) as im:
        if im.format != "JPEG" or im.size != (550, height):
            raise ValueError("Source dimensions/format mismatch")
        return np.array(im.convert("RGB"), dtype=np.int16)


def axis_time(x, x0, x1):
    return (x - x0) * 10 / (x1 - x0)


def extent(x, x0, x1):
    # Pixel center/ink ±1 and each manually calibrated x anchor ±1 px.
    return [axis_time(x + a, x0 + b, x1 + c) for a, b, c in itertools.product((-1, 1), repeat=3)]


def color_difference(im, channel):
    if im.ndim != 3 or im.shape[2] != 3 or channel not in (0, 1, 2):
        raise ValueError("Invalid image panel/channel")
    a = np.asarray(im, dtype=np.int16)
    return a[:, :, channel] - np.maximum(a[:, :, (channel + 1) % 3], a[:, :, (channel + 2) % 3])


def panel(im, channel, x, y, nominal, reported):
    x0, x1 = x
    y0, y1, yv = y
    if not (0 <= x0 < x1 < im.shape[1] and 0 <= y1 < y0 < im.shape[0] and yv > 0 and nominal > 0):
        raise ValueError("Panel calibration outside image")
    d = color_difference(im, channel)
    t = axis_time(np.arange(d.shape[1]), x0, x1)
    activation = []
    missing = 0
    # Low-amplitude band crossings isolate rise from nominal dashed line.
    # Vary intensity, threshold and y anchors ±1 pixel. These are plotted
    # threshold crossing times, not algorithm start instants or ADC timing.
    for dy0, dy1 in itertools.product((-1, 0, 1), repeat=2):
        v = (y0 + dy0 - np.arange(len(d))) * yv / (y0 + dy0 - y1 - dy1)
        for threshold, fraction in itertools.product((40, 65, 90), (0.10, 0.20, 0.30)):
            rows = (v >= fraction * nominal) & (v <= (fraction + 0.10) * nominal)
            hits = np.flatnonzero(np.any(d[rows] > threshold, axis=0) & (t >= 0.1) & (t <= 9.9))
            if len(hits):
                activation.append(int(hits[0]))
            else:
                missing += 1
    if not activation or missing > 40:
        raise ValueError("No adequately recoverable plotted rise")
    lo, hi = min(activation), max(activation)
    pre = (t >= 0.2) & (t < axis_time(lo, x0, x1) - 0.2)
    if pre.sum() < 6:
        raise ValueError("Insufficient pre-rise baseline")
    b0, b1 = max(0, int(y0) - 3), min(len(d), int(y0) + 5)
    baseline = float(np.mean(np.any(d[b0:b1, :] > 40, axis=0)[pre]))
    if baseline < 0.8:
        raise ValueError("No continuous plotted zero baseline before rise")
    interval = min(extent(lo, x0, x1)), max(extent(hi, x0, x1))
    # Tail crosscheck, not original mean estimator. Exclude pixels around
    # offline nominal dash; overlapping curves are unresolved, not passes.
    v = (y0 - np.arange(len(d))) * yv / (y0 - y1)
    pitch = yv / (y0 - y1)
    rows = np.flatnonzero(
        (v > nominal * 0.3)
        & (v < nominal * 2.5)
        & (abs(v - nominal) > 2.0 * pitch)
        & (np.arange(len(d)) >= y1 - 6)
    )
    tail = np.flatnonzero((t >= 8) & (t <= 9.8))
    points = []
    for col in tail:
        hits = rows[d[rows, col] > 60]
        if len(hits):
            points.extend(v[hits].tolist())
    covered = int(sum(bool(np.any(d[rows, col] > 60)) for col in tail))
    tail_report = dict(
        covered_columns=covered,
        total_columns=len(tail),
        agreement="unresolved_nominal_overlap_or_missing_trace",
    )
    if covered >= 0.8 * len(tail):
        # Full visible non-dash pixel range plus ±3 pixels for readback,
        # conservative, not a confidence interval or source measurement error.
        uncertainty = 3 * pitch
        bounds = min(points) - uncertainty, max(points) + uncertainty
        tail_report.update(
            visible_range=list(bounds),
            pixel_readback_allowance=uncertainty,
            agreement=(
                "consistent_with_visible_range"
                if bounds[0] <= reported <= bounds[1]
                else "outside_visible_range_not_original_window"
            ),
        )
    return dict(
        activation_s=list(interval),
        raw_crossing_pixel_range=[lo, hi],
        successful_sensitivities=len(activation),
        missing_sensitivities=missing,
        zero_baseline_coverage=baseline,
        text_reported_estimate=reported,
        tail_8_to_9p8_s=tail_report,
    )


def gap(a, b):
    """Bounds of difference b-a between independently extracted display times."""
    return [b[0] - a[1], b[1] - a[0]]


def render(root):
    panels = []
    for fig, pin in PINS.items():
        im = read_image(root, fig)
        for side, x in enumerate(pin[4]):
            for axis, y in enumerate(pin[5]):
                panels.append(
                    dict(
                        fig=fig,
                        side=side,
                        parameter=LABELS[axis],
                        rpm=2000 if fig <= 12 else 500,
                        load_Nm=4,
                        method=(
                            "ZOH_dual_compensation"
                            if side == 0
                            else "ZOH_uncompensated"
                            if fig % 2
                            else "Euler_dual_compensation"
                        ),
                        **panel(im, axis, x, y, NOMINAL[axis], TEXT[fig, side][axis]),
                    )
                )
    a = {(p["fig"], p["side"], p["parameter"]): p["activation_s"] for p in panels}
    diagnostic = {
        "fig11_proposed_psi_minus_R_s": gap(a[11, 0, "R_ohm"], a[11, 0, "psi_Wb"]),
        "fig11_proposed_psi_minus_L_s": gap(a[11, 0, "L_mH"], a[11, 0, "psi_Wb"]),
        "fig11_minus_fig12_proposed_psi_s": gap(a[12, 0, "psi_Wb"], a[11, 0, "psi_Wb"]),
    }
    if any(lo <= 0 for lo, hi in diagnostic.values()):
        raise ValueError("Source activation distinction not supported after uncertainty")
    result = {
        "schema": "oeal.he.source-activation/1",
        "doi": DOI,
        "source": SOURCE,
        "base_tree": BASE,
        "source_license": "CC BY 4.0 article",
        "source_figures": [
            {
                "figure": f,
                "url": image_url(f),
                "sha256": p[0],
                "bytes": p[1],
                "dimensions_xy": [550, p[2]],
            }
            for f, p in PINS.items()
        ],
        "scope": "Rendered experimental output curves, not raw samples or firmware clocks",
        "source_data_available_on_request_only": True,
        "raw_source_waveform_verified": False,
        "adc_pwm_delay_verified": False,
        "ffrls_activation_or_initialization_verified": False,
        "original_simulation_or_hardware_reproduction": False,
        "scientific_acceptance": False,
        "panels": panels,
        "diagnostic": diagnostic,
        "caveat": (
            "Clock alignment/plot blanking, start condition, parameter serialization "
            "and experiment repeatability are unknown. Zero baselines are graphical, "
            "not physical resistance/inductance/flux. No cross-panel ADC timing inference."
        ),
    }
    raw = json_bytes(result)
    receipt = json_bytes(
        {
            "schema": "oeal.he.source-activation-receipt/1",
            "artifacts": {"result.json": {"sha256": sha(raw), "bytes": len(raw)}},
            "benchmark_sha256": sha(Path(__file__).read_bytes()),
        }
    )
    return {"result.json": raw, "receipt.json": receipt}


def run(root, out, verify=False):
    root, out = Path(root), Path(out)
    if out.is_symlink() or (out.exists() and not verify):
        raise ValueError("Output must be fresh or verify-only")
    if verify and not out.is_dir():
        raise ValueError("Missing output directory")
    files = render(root)
    if verify:
        if {p.name for p in out.iterdir()} != set(files):
            raise ValueError("Receipt inventory mismatch")
        for name, raw in files.items():
            p = out / name
            if p.is_symlink() or not p.is_file() or p.read_bytes() != raw:
                raise ValueError(f"Receipt replay mismatch: {name}")
    else:
        with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
            stage = Path(tmp) / "result"
            stage.mkdir()
            for name, raw in files.items():
                p = stage / name
                p.write_bytes(raw)
                if p.read_bytes() != raw:
                    raise ValueError("Staged bytes mismatch")
            if out.exists() or out.is_symlink():
                raise ValueError("Output must remain fresh")
            stage.rename(out)
    return json.loads(files["result.json"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        run(args.source_root, args.out, args.verify_only)
    except (OSError, ValueError, RuntimeError, ImportError) as error:
        parser.exit(1, f"{error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
