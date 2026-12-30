"""Dong source Fig6/11/12 harmonic-aperture audit, not native reproduction.

Requires exact authorized publisher PDF and three publisher JPEGs. Extracts
the original embedded chart images locally for a second-resolution check.
No raw source, raw waveforms, author FFT configuration or new hardware claims.
"""

import argparse
import hashlib
import io
import itertools
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.3390/en17010147"
URL = "https://www.mdpi.com/1996-1073/17/1/147"
PDF_URL = "https://mdpi-res.com/d_attachment/energies/energies-17-00147/article_deploy/energies-17-00147.pdf"
PDF_SHA = "be703cddd893f64c83d1b7ec5b84a31581aa7a48afa1b02e9285f8c10cc4ee40"
PDF_BYTES = 8259636
NATIVE_SHA = "b530c76d38bf224ac51f2630bd25eef880e48b32250fff651655fe88f566225f"
LEDGER_SHA = "7e457301cb7be7ee69d64a0f11a60cc59702166b39296e99d55ec10897575449"
# SHA, bytes, 550-pixel height, PDF page, embedded source-image dimensions, URL query.
PINS = {
    6: (
        "9da25fca16f6c60f43009d50ab7d28eba81d5696516564d6021c52a50f7eee3c",
        61342,
        587,
        7,
        (2772, 2960),
        "1703678833",
    ),
    11: (
        "3641640c7e1b808a0edbbbe97178690fa1ee979866ae6ffc9ae4272ce0e9212d",
        65036,
        596,
        9,
        (3176, 3440),
        "1703678842",
    ),
    12: (
        "b2187c6b996581253cbcfb500a51718566bd3f4fb3f326c5a4b5dbc03fd16a36",
        14672,
        134,
        10,
        (4088, 996),
        "1703678843",
    ),
}
# Manually reviewed chart axes in original 550px coordinates:
# (order0..N bar centers, bottom=0%, second labelled tick y/value,
#  top crop boundary, printed total THD).
CAL = {
    6: (
        ((361, 380, 399, 418, 438, 456, 476, 495, 514, 533), 140, 53.5, 1.0, 8, 5.18),
        ((361, 380, 398, 416, 433, 451, 469, 487, 504, 522), 334, 209, 1.2, 199, 4.65),
        ((358, 376, 394, 412, 430, 448, 465, 484, 501, 518), 530, 405, 1.2, 394, 3.94),
    ),
    11: (
        ((354, 374, 394, 414, 434, 454, 473, 493, 513, 533), 152, 49.5, 1.5, 15, 5.26),
        ((357, 377, 396, 416, 436, 456, 475, 495, 515, 535), 344, 206.5, 1.5, 206, 4.78),
        ((355, 375, 395, 415, 434, 454, 474, 493, 513, 533), 539, 401.5, 1.5, 401, 4.17),
    ),
    12: (
        ((31, 40, 49, 58, 67, 76, 85, 94, 103, 112, 122, 130, 140), 95, 18, 1.5, 4, 4.28),
        ((227, 235, 244, 253, 262, 271, 280, 289, 298, 307, 316, 325, 334), 96, 4.5, 1.4, 4, 3.86),
        ((420, 429, 439, 449, 458, 468, 477, 487, 496, 506, 516, 525, 534), 98, 15, 1.2, 3, 3.25),
    ),
}
MODES = ("CQCD-MPCC", "IQCD-MPCC", "LCDV-MPCC")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def jbytes(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def pinned(path, size, digest):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != size:
        raise ValueError(f"Source identity/size mismatch: {path.name}")
    raw = path.read_bytes()
    if len(raw) != size or sha(raw) != digest:
        raise ValueError(f"Source hash mismatch: {path.name}")
    return raw


def source_url(n):
    return (
        "https://mdpi-res.com/energies/energies-17-00147/article_deploy/html/images/"
        f"energies-17-00147-g{n:03d}-550.jpg?{PINS[n][5]}="
    )


def read_sources(root):
    raw = pinned(root / "source.pdf", PDF_BYTES, PDF_SHA)
    if not raw.startswith(b"%PDF-"):
        raise ValueError("Invalid exact source PDF")
    jpgs = {n: pinned(root / f"fig{n:03d}.jpg", p[1], p[0]) for n, p in PINS.items()}
    from PIL import Image

    if not shutil.which("pdfimages"):
        raise ValueError("Optional Poppler pdfimages required for embedded source check")
    result = {}
    with tempfile.TemporaryDirectory(prefix="oeal-dong-source-") as folder:
        tmp = Path(folder)
        pdf = tmp / "input.pdf"
        pdf.write_bytes(raw)
        for n, (_, _, height, page, dim, _) in PINS.items():
            jpeg = jpgs[n]
            with Image.open(io.BytesIO(jpeg)) as im:
                if im.size != (550, height) or im.format != "JPEG":
                    raise ValueError("Publisher image dimensions differ")
                low = np.array(im.convert("RGB"), dtype=np.int16)
            prefix = tmp / f"p{page}"
            subprocess.run(
                ["pdfimages", "-f", str(page), "-l", str(page), "-png", str(pdf), str(prefix)],
                check=True,
                capture_output=True,
                timeout=40,
            )
            matches = []
            for image in sorted(tmp.glob(f"p{page}-*.png")):
                with Image.open(image) as im:
                    if im.size == dim:
                        matches.append(np.array(im.convert("RGB"), dtype=np.int16))
            if len(matches) != 1:
                raise ValueError("Embedded source image identity not unique")
            high = matches[0]
            result[n] = (low, high, sha(high.astype(np.uint8).tobytes()))
    return result


def bar_bounds(image, source_height, cal, order):
    """Blue ink top in center columns; perturb color, x, y anchors and ink.

    All coordinates normalized to the published 550px rendition.
    The reported envelope is raster calibration/ink uncertainty only.
    """
    centers, y0, y1, value, top, _ = cal
    if not (
        0 <= order < len(centers)
        and 0 <= top <= y1 < y0 < source_height
        and y0 - y1 > 2
        and 1 <= centers[order] <= 548
        and image.ndim == 3
        and image.shape[2] == 3
        and value > 0
    ):
        raise ValueError("Invalid chart calibration")
    sx = image.shape[1] / 550
    sy = image.shape[0] / source_height
    x = centers[order]
    rows = np.arange(image.shape[0]) / sy
    tops = []
    for dx, threshold in itertools.product((-1, 0, 1), (25, 40, 60)):
        col = round((x + dx) * sx)
        r, g, b = image[:, col].astype(int).T
        idx = np.flatnonzero((b - r > threshold) & (b - g > 10) & (rows >= top) & (rows <= y0 + 1))
        if len(idx) and rows[idx[-1]] >= y0 - 3 and len(idx) >= 0.7 * (idx[-1] - idx[0] + 1):
            tops.append(float(rows[idx[0]]))
    if len(tops) < 3 or max(tops) - min(tops) > 3.5:
        raise ValueError(f"Ambiguous bar readback order {order}")
    candidates = [
        max(0.0, (y0 + dy0 - y) * value / (y0 + dy0 - y1 - dy1))
        for y, dy0, dy1 in itertools.product((min(tops) - 2, max(tops) + 2), (-1, 1), (-1, 1))
    ]
    return dict(
        amplitude_pct=[min(candidates), max(candidates)],
        top_ref_pixel_range=[min(tops), max(tops)],
        successful_masks=len(tops),
    )


def energy(intervals):
    if not intervals or any(not (0 <= lo <= hi and math.isfinite(hi)) for lo, hi in intervals):
        raise ValueError("Invalid amplitude bounds")
    return [math.fsum(lo * lo for lo, hi in intervals), math.fsum(hi * hi for lo, hi in intervals)]


def residual(visible, total):
    """Conditional unexplained energy, only if exact same normalization."""
    lo, hi = visible
    tl, th = total
    if not (0 <= lo <= hi and 0 < tl <= th and math.isfinite(th)):
        raise ValueError("Invalid visible/total squared energy")
    if lo > th:
        raise ValueError("Visible harmonics exceed total under common normalization")
    missing = [max(0.0, tl - hi), max(0.0, th - lo)]
    share = [max(0.0, 1 - hi / tl), max(0.0, 1 - lo / th)]
    return missing, share


def difference(a, b):
    return [a[0] - b[1], a[1] - b[0]]


def panel(n, i, low, high):
    cal = CAL[n][i]
    first = 1 if n == 12 else 2
    orders = list(range(first, len(cal[0])))
    values = []
    bands = {}
    for h in orders:
        small = bar_bounds(low, PINS[n][2], cal, h)
        big = bar_bounds(high, PINS[n][2], cal, h)
        a, b = small["amplitude_pct"], big["amplitude_pct"]
        if max(a[0], b[0]) > min(a[1], b[1]):
            raise ValueError("Publisher JPEG and original PDF raster envelopes disjoint")
        union = [min(a[0], b[0]), max(a[1], b[1])]
        bands[h] = union
        values.append(
            dict(order=h, publisher_jpeg=small, pdf_embedded=big, conservative_union_pct=union)
        )
    e = energy(list(bands.values()))
    printed = cal[-1]
    t = [(printed - 0.005) ** 2, (printed + 0.005) ** 2]
    missing, share = residual(e, t)
    chosen = (6, 12) if n == 12 else (5, 7)
    return dict(
        figure=n,
        method=MODES[i],
        kind="torque_dc_normalized"
        if n == 12
        else "simulation_phase_current"
        if n == 6
        else "hardware_phase_current",
        reported_total_pct=printed,
        visible_orders=orders,
        bars=values,
        visible_squared_pct2=e,
        visible_rss_pct=[math.sqrt(x) for x in e],
        total_squared_pct2=t,
        unseen_squared_pct2=missing,
        unseen_rss_pct=[math.sqrt(x) for x in missing],
        unseen_energy_fraction=share,
        selected_orders=list(chosen),
        selected_squared_pct2=energy([bands[h] for h in chosen]),
    )


def comparison(a, b):
    if (
        a["figure"] != b["figure"]
        or a["kind"] != b["kind"]
        or a["selected_orders"] != b["selected_orders"]
        or a["method"] == b["method"]
    ):
        raise ValueError("Cannot compare different source figure/metric identities")
    order_a = {x["order"]: x["conservative_union_pct"] for x in a["bars"]}
    order_b = {x["order"]: x["conservative_union_pct"] for x in b["bars"]}
    total = difference(a["total_squared_pct2"], b["total_squared_pct2"])
    low = difference(a["visible_squared_pct2"], b["visible_squared_pct2"])
    selected = difference(a["selected_squared_pct2"], b["selected_squared_pct2"])
    unseen = difference(a["unseen_squared_pct2"], b["unseen_squared_pct2"])
    return dict(
        figure=a["figure"],
        from_method=a["method"],
        to_method=b["method"],
        total_reduction_pct2=total,
        visible_reduction_pct2=low,
        selected_reduction_pct2=selected,
        selected_order_amplitude_reduction_pct={
            str(h): difference(order_a[h], order_b[h]) for h in a["selected_orders"]
        },
        unseen_reduction_pct2=unseen,
        total_positive_lower_bound=total[0] > 0,
        selected_fraction_of_total_reduction=[selected[0] / total[1], selected[1] / total[0]]
        if total[0] > 0 and selected[0] >= 0
        else None,
    )


def render(source_root):
    # Bind to original OEAL source/ledger, not to any unreviewed simulation.
    code = ROOT / "benchmarks/ab8_dong_rotating_switching.py"
    if sha(code.read_bytes()) != NATIVE_SHA:
        raise ValueError("Historical native Dong source identity differs")
    ledger = json.loads((ROOT / "docs/fixed24-followup-ledger.json").read_text())
    if (
        len(
            [
                r
                for r in ledger["receipts"]
                if r["doi"] == DOI
                and r["sha256"] == LEDGER_SHA
                and r["scientific_acceptance"] == "not_evaluated"
            ]
        )
        != 1
    ):
        raise ValueError("Historical Dong ledger identity differs")
    sources = read_sources(source_root)
    panels = []
    fixtures = []
    for n, (low, high, pixel_sha) in sources.items():
        fixtures.append(
            dict(
                figure=n,
                publisher_url=source_url(n),
                publisher_jpeg_sha256=PINS[n][0],
                pdf_page=PINS[n][3],
                embedded_rgb_shape=list(high.shape),
                embedded_rgb_u8_sha256=pixel_sha,
            )
        )
        panels.extend(panel(n, i, low, high) for i in range(3))
    comparisons = []
    for n in CAL:
        pp = [p for p in panels if p["figure"] == n]
        comparisons.extend(comparison(pp[i], pp[j]) for i, j in ((0, 1), (0, 2), (1, 2)))
    current = [p for p in panels if p["figure"] != 12]
    if min(p["unseen_energy_fraction"][0] for p in current) < 0.70:
        raise ValueError("Expected source current spectrum-aperture distinction not recovered")
    report = dict(
        schema="oeal.dong.source-harmonic-aperture/1",
        doi=DOI,
        source=URL,
        source_pdf_url=PDF_URL,
        source_pdf_sha256=PDF_SHA,
        source_pdf_bytes=PDF_BYTES,
        source_figures=fixtures,
        source_scope="Figs6/11 at 1600 rpm, 10 Nm; Fig12 torque magnitude relative to DC",
        source_simulation_table2={
            "rated_voltage_V": 300,
            "rated_power_kW": 4,
            "rated_current_A": 18,
            "rated_speed_rpm": 3000,
            "rated_torque_Nm": 10,
            "pole_pairs": 4,
            "resistance_ohm": 0.15,
            "inductance_H": 0.001625,
        },
        source_experiment_table3={
            "motor_label": "180ST-M",
            "rated_power_kW": 4.5,
            "dc_supply": "DS1020",
            "actual_dc_voltage_V": None,
        },
        source_simulation_and_experiment_same_plant_verified=False,
        old_native_benchmark_sha256=NATIVE_SHA,
        old_ledger_archive_sha256=LEDGER_SHA,
        old_native_fft_scope="Eight electrical cycles sampled current; harmonic orders 2..40",
        source_fft_normalization_and_limit_verified=False,
        raw_author_fft_or_waveforms_verified=False,
        native_closed_loop_reproduced=False,
        hardware_acceptance="not_evaluated",
        scientific_acceptance="not_evaluated",
        panels=panels,
        comparisons=comparisons,
        scope=(
            "Conditional algebra: if plotted Mag percentages and printed THD share "
            "the same denominator and window, missing squared energy includes unshown "
            "orders/other components. Torque DC denominator is separate from current. "
            "No FFT reconstruction or attribution to particular unseen orders."
        ),
    )
    result = jbytes(report)
    return {
        "result.json": result,
        "receipt.json": jbytes(
            {
                "schema": "oeal.dong.source-harmonic-receipt/1",
                "benchmark_sha256": sha(Path(__file__).read_bytes()),
                "artifacts": {"result.json": {"sha256": sha(result), "bytes": len(result)}},
            }
        ),
    }


def run(root, out, verify=False):
    root, out = Path(root), Path(out)
    if out.is_symlink() or (out.exists() and not verify):
        raise ValueError("Output must be fresh or verify-only")
    if verify and not out.is_dir():
        raise ValueError("Missing output")
    files = render(root)
    if verify:
        if set(files) != {p.name for p in out.iterdir()}:
            raise ValueError("Receipt inventory differs")
        for n, raw in files.items():
            p = out / n
            if p.is_symlink() or not p.is_file() or p.read_bytes() != raw:
                raise ValueError("Receipt replay mismatch")
    else:
        with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
            stage = Path(tmp) / "result"
            stage.mkdir()
            for n, raw in files.items():
                p = stage / n
                p.write_bytes(raw)
                if p.read_bytes() != raw:
                    raise ValueError("Staged bytes differ")
            if out.exists() or out.is_symlink():
                raise ValueError("Output must remain fresh")
            stage.rename(out)
    return json.loads(files["result.json"])


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-root", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args(argv)
    try:
        run(a.source_root, a.out, a.verify_only)
    except (OSError, ValueError, RuntimeError, ImportError, subprocess.SubprocessError) as exc:
        p.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
