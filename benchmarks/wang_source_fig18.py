"""Wang Fig18 source switch-display count and conditional time-scale audit."""

import argparse
import hashlib
import itertools
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from benchmarks.wang_pwm_split import edges

DOI = "10.3390/wevj14030064"
URL = "https://www.mdpi.com/2032-6653/14/3/64"
PDF_URL = "https://mdpi-res.com/d_attachment/wevj/wevj-14-00064/article_deploy/wevj-14-00064.pdf"
PDF_SHA = "3b61ef19b226a8c0eee42d05bcf25294a0c92ad8172b8d94fff0e783a90883f5"
PDF_BYTES = 17731277
# Coordinates of the lower-left Fig18 panel in the exact 150dpi page16 rendering.
LEFT, RIGHT = 179.0, 609.0
X_SCAN = (181, 606)
CROPS = {"black": (1304, 1349, 1326), "teal": (1357, 1401, 1378), "red": (1405, 1449, 1427)}
THRESHOLDS = {"black": (25, 40, 55), "teal": (15, 20, 25), "red": (25, 40, 55)}
UNCERTAINTY_PX = 2.0
DIMS = {150: (1241, 1754), 300: (2481, 3508)}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def read_images(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size != PDF_BYTES:
        raise ValueError("source PDF identity/size mismatch")
    raw = path.read_bytes()
    if len(raw) != PDF_BYTES or sha(raw) != PDF_SHA:
        raise ValueError("source PDF hash mismatch")
    if shutil.which("pdftoppm") is None:
        raise ValueError("local Poppler pdftoppm required")
    try:
        from PIL import Image
    except ImportError as exc:
        raise ValueError("optional Pillow required for exact source raster diagnostic") from exc

    result = {}
    with tempfile.TemporaryDirectory() as temp:
        p = Path(temp) / "source.pdf"
        p.write_bytes(raw)
        for dpi, size in DIMS.items():
            prefix = Path(temp) / f"page16-{dpi}"
            subprocess.run(
                [
                    "pdftoppm",
                    "-f",
                    "16",
                    "-l",
                    "16",
                    "-r",
                    str(dpi),
                    "-png",
                    "-singlefile",
                    str(p),
                    str(prefix),
                ],
                check=True,
                capture_output=True,
                timeout=60,
            )
            with Image.open(prefix.with_suffix(".png")) as im:
                rgb = im.convert("RGB")
                if rgb.size != size:
                    raise ValueError("source raster dimensions changed")
                result[dpi] = np.asarray(rgb).astype(np.int16)
    return result


def mask_color(image, color, threshold):
    r, g, b = image.transpose(2, 0, 1)
    if color == "black":
        return np.maximum.reduce([r, g, b]) < 180 - threshold
    if color == "teal":
        return (g - r > threshold - 10) & (b - r > threshold - 15) & (abs(g - b) < 70)
    if color == "red":
        return (r - g > threshold) & (r - b > threshold)
    raise ValueError("unsupported trace color")


def transitions(states):
    """Keep uncertainty gaps between stable displayed levels; do not fill them."""
    last = lastx = first = None
    events = []
    unknown = longest = count_unknown = 0
    previous_x = -1.0
    for x, state in states:
        if x <= previous_x:
            raise ValueError("out-of-order display column")
        previous_x = x
        if state is None:
            count_unknown += 1
            unknown += 1
            longest = max(longest, unknown)
            continue
        if state not in (0, 1):
            raise ValueError("not a binary display level")
        unknown = 0
        if first is None:
            first = state
        if last is not None and state != last:
            events.append((lastx, x, last, state))
        last = state
        lastx = x
    if first is None:
        raise ValueError("no stable display level")
    return first, last, events, count_unknown, longest


def scan(image, dpi, color, threshold):
    scale = dpi // 150
    lo, hi, mid = CROPS[color]
    mask = mask_color(image, color, threshold)
    states = []
    for x in range(X_SCAN[0] * scale, X_SCAN[1] * scale):
        yy = np.flatnonzero(mask[lo * scale : hi * scale + 1, x]) / scale + lo
        if not len(yy):
            state = None
        elif yy.max() < mid - 4:
            state = 1
        elif yy.min() > mid + 4:
            state = 0
        else:
            state = None
        states.append((x / scale, state))
    first, last, events, count_unknown, longest = transitions(states)
    if first != 0 or last != 0:
        raise ValueError("incomplete displayed pulse boundary")
    if color == "teal" and count_unknown:
        raise ValueError("clamped trace not continuously readable in crop")
    return {
        "events": events,
        "unknown_columns": count_unknown,
        "columns": len(states),
        "max_unknown_gap_base_px": longest / scale,
    }


def fraction_bounds(xlo, xhi):
    # Independent bounds on both axis endpoints and the visible transition.
    e = UNCERTAINTY_PX
    corners = [
        (x - left) / (right - left)
        for x, left, right in itertools.product(
            (xlo - e, xhi + e), (LEFT - e, LEFT + e), (RIGHT - e, RIGHT + e)
        )
    ]
    bounds = [min(corners), max(corners)]
    if not 0 <= bounds[0] <= bounds[1] <= 1:
        raise ValueError("event outside calibrated plot")
    return bounds


def width_bounds(rise, fall):
    lo, hi = fall[0] - rise[1], fall[1] - rise[0]
    if lo <= 0:
        raise ValueError("unresolved pulse overlap")
    return [lo, hi]


def analyze(images):
    all_events = []
    traces = {}
    expected = {"black": 4, "teal": 0, "red": 2}
    for color in CROPS:
        variants = [scan(images[dpi], dpi, color, t) for dpi in DIMS for t in THRESHOLDS[color]]
        if any(len(v["events"]) != expected[color] for v in variants):
            raise ValueError("display edge-count disagreement between resolutions/thresholds")
        bounds = []
        for i in range(expected[color]):
            rows = [v["events"][i] for v in variants]
            level = set((r[2], r[3]) for r in rows)
            if len(level) != 1:
                raise ValueError("display edge direction disagreement")
            f = fraction_bounds(min(r[0] for r in rows), max(r[1] for r in rows))
            before, after = next(iter(level))
            bounds.append(f)
            all_events.append((f, color, before, after))
        pulses = [width_bounds(r, f) for r, f in zip(bounds[::2], bounds[1::2], strict=True)]
        traces[color] = {
            "display_edge_count": expected[color],
            "edge_fraction_bounds": bounds,
            "pulse_width_fraction_bounds": pulses,
            "pulse_width_us_if_zoom_200us": [[200 * k for k in p] for p in pulses],
            "all_variants": variants,
        }
    all_events.sort(key=lambda x: x[0][0])
    if any(a[0][1] >= b[0][0] for a, b in zip(all_events[:-1], all_events[1:], strict=True)):
        raise ValueError("source display event order ambiguous")
    bits = [0, 0, 0]
    segments = []
    previous = 0.0
    order = tuple(CROPS)
    for interval, color, before, after in all_events:
        t = sum(interval) / 2
        segments.append((t - previous, tuple(bits)))
        index = order.index(color)
        if bits[index] != before:
            raise ValueError("source displayed order inconsistent")
        bits[index] = after
        previous = t
    segments.append((1 - previous, tuple(bits)))
    if bits != [0, 0, 0] or any(dt <= 0 for dt, _ in segments):
        raise ValueError("source display boundary invalid")
    native_count = edges(segments)
    if native_count != sum(expected.values()):
        raise ValueError("existing OEAL edge count disagrees")
    p1, p2 = traces["black"]["pulse_width_fraction_bounds"]
    header_duration = (5001 - 1) * 0.8e-6
    top_scale = 10 * 400e-6
    zoom_scale = 10 * 20e-6
    endpoint_delta = 3.4264480 - 3.4164480
    return {
        "schema": "oeal.wang-source-fig18/1",
        "doi": DOI,
        "source_url": URL,
        "source_pdf_url": PDF_URL,
        "source_pdf_sha256": PDF_SHA,
        "source_pdf_bytes": PDF_BYTES,
        "source_license": "CC BY 4.0",
        "page": 16,
        "render_rgb_sha256": {str(d): sha(a.astype(np.uint8).tobytes()) for d, a in images.items()},
        "source_conditions": {
            "speed_rpm": 13000,
            "pole_pairs": 2,
            "carrier_hz": 5000,
            "control_period_s": 100e-6,
            "source_panel": "Fig18 improved modulation",
        },
        "display_metadata": {
            "number_of_data": 5001,
            "sampling_interval_s": 0.8e-6,
            "conditional_contiguous_record_duration_s": header_duration,
            "top_view_400us_per_div_times_10_s": top_scale,
            "zoom_view_20us_per_div_times_10_s": zoom_scale,
            "printed_bottom_endpoint_s": [3.4164480, 3.4264480],
            "printed_bottom_endpoint_difference_s": endpoint_delta,
            "top_capture_header_consistent": abs(header_duration - top_scale) < 1e-12,
            "zoom_absolute_endpoint_inconsistent_with_local_scale": abs(endpoint_delta - zoom_scale)
            > 1e-6,
            "actual_zoom_clock_not_admitted": True,
        },
        "trace_color_order": order,
        "traces": traces,
        "ordered_display_events": [
            {"fraction_bounds": f, "color": c, "before": b, "after": a} for f, c, b, a in all_events
        ],
        "existing_oeal_edge_count": native_count,
        "independent_display_edge_count": sum(expected.values()),
        "second_to_first_black_pulse_width_ratio_bounds": [p2[0] / p1[1], p2[1] / p1[0]],
        "limitations": [
            "Same publisher source rendered twice, not independent instruments.",
            "Thresholded visible trace; unknown pixels cannot exclude hidden narrow events.",
            "Colors and high/low are display categories, not assigned physical legs/polarity.",
            "Local 200us scale branch conditional only; inconsistent absolute zoom labels.",
            "No physical gate clock, duty reconstruction, switching energy, losses, "
            "or complete original controller validation.",
        ],
        "original_numerical_reproduction": False,
        "independent_hardware_validation": False,
    }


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
            "schema": "oeal.wang-source-fig18-receipt/1",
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
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        stage = Path(temp) / "stage"
        stage.mkdir()
        (stage / "result.json").write_bytes(result)
        (stage / "receipt.json").write_bytes(receipt)
        if out.exists() or out.is_symlink():
            raise ValueError("fresh output required")
        stage.rename(out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    args = p.parse_args()
    run(args.source_pdf, args.out, args.verify_only)


if __name__ == "__main__":
    main()
