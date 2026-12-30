"""Liu fixed24 Tests 2–4 source vector metrics, not a reconstructed simulation."""

import argparse
import hashlib
import json
import math
from pathlib import Path

from benchmarks.track_e import liu
from benchmarks.zhu_deadbeat_prediction import output_paths, publish

DOI = "10.3390/en17122974"
PDF_SHA = "f012e54bd0bfa442a9ab14e9d763180f1430d5ed633da275f14b12cc99b67064"
PDF_BYTES = 3120671
ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/track_e/liu.py": "f869512f541ee16260be2b42709fa1ef8edf6f468a127016f6f15a9885e4e41a",
    "benchmarks/liu_source_test1.py": (
        "d922cb4670da367f18f58cdc23c62b16225c8fb632c14d2cc91bd603b27e29b4"
    ),
}
# page/grid/zero line/time extent/y extent/load epoch/next command edge, path index/count.
PLOTS = (
    (10, 374, 7, 5.0, 10.0, 10.0, 8.0, 10.0, ((407, 3415), (408, 3820), (409, 3917))),
    (11, 334, 20, 8.0, 19.0, 9.0, 13.0, 15.0, ((387, 306), (388, 227), (389, 179))),
    (12, 337, 17, 8.0, 19.0, 6.0, 13.0, 15.0, ((384, 295), (385, 223), (386, 186))),
)
LEGEND = ((371, 370, 372), (391, 390, 392), (334, 333, 335))
LABELS = ("cta", "standard", "modified")
TABLE = (
    ((6.85, 1.35), (6.44, 0.88), (5.71, 0.65)),
    ((7.03, 1.34), (6.60, 0.87), (5.83, 0.65)),
    ((3.96, 1.06), (3.72, 0.69), (3.38, 0.53)),
)
PROBES = (8.5, 9.5, 10.25, 10.5, 11.0, 12.0, 13.0, 14.0, 15.25, 15.5, 16.0, 17.5, 18.0)
GUARDS = (0.35, 0.6)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path, digest, size=None):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file() or (size is not None and p.stat().st_size != size):
        raise ValueError("exact unlinked input required")
    raw = p.read_bytes()
    if sha(raw) != digest:
        raise ValueError("source identity differs")
    return raw


def kind(color):
    if color is None:
        return "other"
    r, g, b = color
    if r > 0.9 and g < 0.1 and b < 0.1:
        return "modified"
    if b > 0.9 and r < 0.1 and g < 0.5:
        return "cta"
    if max(color) < 0.01:
        return "standard"
    return "other"


def segments(draw, count, label, grid, xspan, yscale, zero):
    if (
        len(draw["items"]) != count
        or kind(draw["color"]) != label
        or not 0.45 < draw["width"] < 0.46
    ):
        raise ValueError("source path count/color/width differs")
    out = []
    prev = None
    for k, a, b in draw["items"]:
        if k != "l" or (prev is not None and (a.x, a.y) != prev):
            raise ValueError("source path disconnected or unsupported")
        if min(a.x, b.x) < grid.x0 - 0.1 or max(a.x, b.x) > grid.x1 + 0.1:
            raise ValueError("source path outside x aperture")
        out.append(
            tuple(
                (
                    xspan[0] + (p.x - grid.x0) * (xspan[1] - xspan[0]) / grid.width,
                    (zero - p.y) * yscale,
                )
                for p in (a, b)
            )
        )
        prev = (b.x, b.y)
    return out


def clipped(parts, lo, hi):
    for (x, y), (u, v) in parts:
        if x > u:
            x, u, y, v = u, x, v, y
        a, b = max(x, lo), min(u, hi)
        if a > b:
            continue
        if x == u:
            yield ((a, y), (b, v))
        else:
            yield ((a, y + (v - y) * (a - x) / (u - x)), (b, y + (v - y) * (b - x) / (u - x)))


def extrema(parts, lo, hi):
    values = [y for s in clipped(parts, lo, hi) for _, y in s]
    if not values:
        raise ValueError("no source vector support")
    return min(values), max(values)


def last_excursion(parts, lo, hi, band):
    """Latest visible piecewise-linear threshold crossing, not source sample/settling clock."""
    if band <= 0:
        raise ValueError("display guard masks the whole band")
    last = lo
    for (a, y), (b, v) in clipped(parts, lo, hi):
        if abs(v) > band:
            last = max(last, b)
        elif abs(y) > band:
            target = math.copysign(band, y)
            last = max(last, a if a == b else a + (b - a) * (target - y) / (v - y))
    return last


def overlap(value, bounds, printed=0.005):
    return value - printed <= bounds[1] and value + printed >= bounds[0]


def metric(parts, scale_x, scale_y, event, cutoff, end, guard):
    dx, dy = scale_x * guard, scale_y * guard
    mn, mx = extrema(parts, event, cutoff)
    peak = max(abs(mn), abs(mx))
    peak_bounds = [max(0.0, peak - dy), peak + dy]

    def settle(stop):
        return [
            max(0.0, last_excursion(parts, event, stop, 0.1 + dy) - event - dx),
            last_excursion(parts, event, stop, 0.1 - dy) - event + dx,
        ]

    return dict(
        guard_pt=guard,
        visible_peak_deg=peak_bounds,
        local_last_excursion_s=settle(cutoff),
        full_last_excursion_s=settle(end),
    )


def reference_deg(t, spacing):
    return sum(
        (360.0 if k % 2 else -360.0)
        * (1 - 6 * math.exp(-5 * (t - k * spacing)) + 5 * math.exp(-6 * (t - k * spacing)))
        for k in range(1, int(t // spacing) + 1)
    )


def command_checks(drawings, page):
    grid = drawings[6]["rect"]
    # Red legend Reference is above blue CTA-PC; labels checked against source text.
    count = 475 if page.number == 10 else 484
    ref = segments(
        drawings[60],
        count,
        "modified",
        grid,
        (8.0, 19.0),
        450 / grid.height,
        grid.y1 - grid.height / 9,
    )
    # Separate analytic formula from existing reviewed OEAL candidate function.
    out = []
    for t in PROBES:
        xg = 0.6 * 11 / grid.width
        yg = 0.6 * 450 / grid.height
        mn, mx = extrema(ref, t - xg, t + xg)
        bounds = [mn - yg, mx + yg]
        values = [reference_deg(t, spacing) for spacing in (5.0, 2.5)]
        native = [
            math.degrees(liu.reference(3, round(t * liu.HZ), literal)[0])
            for literal in (False, True)
        ]
        if max(abs(a - b) for a, b in zip(values, native, strict=True)) > 1e-9:
            raise ValueError("existing reference candidate differs from independent formula")
        out.append(
            dict(
                time_s=t,
                source_display_deg=bounds,
                candidates_deg=values,
                overlap=[overlap(x, bounds, 0.0) for x in values],
            )
        )
    return out


def run(pdf):
    raw = pin(pdf, PDF_SHA, PDF_BYTES)
    for path, h in PINS.items():
        pin(ROOT / path, h)
    if tuple(liu.TABLES[1:]) != TABLE:
        raise ValueError("prior source tables differ")
    import fitz

    rows = []
    commands = []
    with fitz.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 18:
            raise ValueError("source page count differs")
        for index, (pg, grid_idx, zero_idx, start, end, yspan, event, cutoff, paths) in enumerate(
            PLOTS
        ):
            page = doc[pg - 1]
            draws = page.get_drawings()
            grid = draws[grid_idx]["rect"]
            zero = draws[grid_idx]["items"][zero_idx][1].y
            if tuple(kind(draws[j]["color"]) for j in LEGEND[index]) != LABELS:
                raise ValueError("legend color differs")
            txt = page.get_text()
            if not all(s in txt for s in ("CTA-PC", "standard STA-DO", "(deg)")):
                raise ValueError("source labels differ")
            if pg > 10 and "Reference" not in txt:
                raise ValueError("reference label differs")
            for col, (label, (j, count)) in enumerate(zip(LABELS, paths, strict=True)):
                path = segments(
                    draws[j], count, label, grid, (start, end), yspan / grid.height, zero
                )
                b = [
                    metric(
                        path, (end - start) / grid.width, yspan / grid.height, event, cutoff, end, g
                    )
                    for g in GUARDS
                ]
                peak, settle = TABLE[index][col]
                for m in b:
                    m.update(
                        peak_overlap=overlap(peak, m["visible_peak_deg"]),
                        local_overlap=overlap(settle, m["local_last_excursion_s"]),
                        full_overlap=overlap(settle, m["full_last_excursion_s"]),
                    )
                rows.append(
                    dict(
                        test=index + 2,
                        controller=label,
                        source_page=pg,
                        segments=count,
                        reverse_segments=sum(a[0] > b[0] for a, b in path),
                        equal_x_segments=sum(a[0] == b[0] for a, b in path),
                        load_epoch_s=event,
                        local_cutoff_s=cutoff,
                        display_end_s=end,
                        source_peak_deg=peak,
                        source_settle_s=settle,
                        guards=b,
                    )
                )
            if pg > 10:
                commands.append(dict(test=index + 2, rows=command_checks(draws, page)))
    return dict(
        doi=DOI,
        source_pdf_sha256=PDF_SHA,
        source_pdf_bytes=PDF_BYTES,
        entry_sha256=sha(Path(__file__).read_bytes()),
        code_pins=PINS,
        rows=rows,
        command_display=commands,
        source_band_deg=0.1,
        source_raw_samples_available=False,
        source_settling_algorithm_known=False,
        source_curve_is_simulation_not_hardware=True,
        source_reference_interpretation="conditional Eq14 5s edges vs literal 5s full period",
        native_controller_rerun=False,
        scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    output_paths(args.output)
    r = run(args.pdf)
    raw = (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    rec = (
        json.dumps(
            dict(
                doi=DOI,
                source_sha256=PDF_SHA,
                result_sha256=sha(raw),
                entry_sha256=r["entry_sha256"],
                code_pins=PINS,
            ),
            sort_keys=True,
            indent=2,
        )
        + "\n"
    ).encode()
    publish(args.output, raw, rec)


if __name__ == "__main__":
    main()
