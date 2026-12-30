# ruff: noqa: E501
"""Hu fixed24 Fig15 vector-frequency display vs archived conditional DFT.

Reads exact local source and historical user-owned archive only; no simulation,
raster rendering, graph reconstruction or execution of archive HTML.
"""

from __future__ import annotations

import argparse
import base64
import cmath
import csv
import hashlib
import io
import itertools
import json
import math
import os
import re
import subprocess
import tempfile
from pathlib import Path

DOI = "10.1109/tte.2025.3619989"
PDF = (4287763, "785cbaadc2ccc0520bf99ac14cf90da2f4a531fa864be0dd7e69eea1be5c02f6")
PDF_TEXT = (100440, "881c6104a1dbb02bc90dc59ffb190b4a97220d311782c6fcc0c256f43654afb2")
ARCHIVE = (7709984, "2b0b0243af6b6fd95b1e2836f5ab9bfa3cac697601bbf9a3161023ef22b2e967")
MANIFEST = (261, "516e482d6546498ef6597fcf569ff41e4408ab32c850da89dcb8c710fc1c3e4a")
ARCHIVE_NAME = "OEAL-AB-R3-results.html"
MANIFEST_NAME = "OEAL-AB-R3-SHA256SUMS.txt"
TRACES = (
    (
        "3921174ea4ff70c0ff95dee2b0492977826404c56a500aa30c2566279008f7e3",
        "c29e64a22b59441709f4b8e6bdd479581cf596ba72fff5601f3c6f2bb60d7352",
    ),
    (
        "7a5c8018a8992385d08d11a6d5e9b06947035e661498c754835ccae0a4c98670",
        "be833892e4fcfc753b167f79b0bdf20b9f6e9823a39930691d617b7b7241cbad",
    ),
    (
        "ae45a594cf37b902f35ac2b41c7095fcece28e38e98b5298da7d6abbdb0dd564",
        "05690d71bf1e378f2897b9d5635e7bd8fa2be8b7894ee25cea8f2ebcac99a527",
    ),
    (
        "c0adec5242e165cea7abfc64a5dba0f73460c3ab36825cff04ace9c7e9215c92",
        "1ccd6af4b0645e77f08f8edd7f36ae1a5c558c53dc12e37be64cda44936afdf8",
    ),
)
PATHS = ((822, 823, 1080), (887, 888, 1085), (948, 949, 1090), (1011, 1012, 1095))
COUNTS = ((33, 32), (32, 29), (33, 30), (33, 32))
GLYPHS = {
    796: (1, 18, 23, 21, 21),
    797: (1, 18, 21, 21, 21),
    798: (1, 23, 21, 21),
    799: (21,),
    800: (23, 21, 21),
    801: (18, 21, 21, 21),
    802: (18, 23, 21, 21),
    816: (1, 32, 21),
    817: (1, 22, 23),
    818: (1, 22, 21),
    819: (1, 18, 23),
    820: (1, 18, 21),
    1079: (13,),
    1084: (38,),
    1089: (55,),
    1094: (22,),
}
HZ_POINTS = (250, 500, 750, 1000, 1250, 1450)
TS = 0.0002


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(path, pin):
    path = Path(path).absolute()
    if path.resolve() != path or not path.is_file() or path.stat().st_size != pin[0]:
        raise ValueError("exact unlinked source required")
    raw = path.read_bytes()
    if sha(raw) != pin[1]:
        raise ValueError("exact source digest differs")
    return raw


def source(pdf):
    raw = exact(pdf, PDF)
    txt = subprocess.run(
        ["pdftotext", "-layout", "-enc", "UTF-8", "-", "-"],
        input=raw,
        capture_output=True,
        check=True,
        timeout=30,
    ).stdout
    if (len(txt), sha(txt)) != PDF_TEXT:
        raise ValueError("reviewed source extraction differs")
    text = " ".join(txt.decode().split())
    if not all(
        x in text
        for x in (
            "Fig. 15. Disturbance rejection test by virtually injecting voltage disturbance",
            "10 kHz switching",
            "Th = 50 µs",
            "αA = 0.2",
            "K = 0.3",
            "∆uq = 20V",
        )
    ):
        raise ValueError("reviewed source condition differs")
    return raw


def archive(root):
    manifest = exact(root / MANIFEST_NAME, MANIFEST)
    records = dict(x.split(maxsplit=1)[::-1] for x in manifest.decode().splitlines())
    if records[ARCHIVE_NAME] != ARCHIVE[1]:
        raise ValueError("archived report manifest differs")
    raw = exact(root / ARCHIVE_NAME, ARCHIVE)
    html = raw.decode("utf-8")
    out = []
    for m, pins in enumerate(TRACES, 1):
        pair = []
        for suffix, pin, n in (("", pins[0], 211), ("_frequency", pins[1], 301)):
            needle = rf'<a href="data:text/csv;base64,([^"]+)" download="Hu_f15_m{m}{suffix}.csv">[^<]+</a> · (\d+) 行 <small>([0-9a-f]+)</small>'
            found = re.findall(needle, html)
            if len(found) != 1:
                raise ValueError("exact archived member not unique")
            encoded, count, digest = found[0]
            blob = base64.b64decode(encoded, validate=True)
            if digest != pin or sha(blob) != pin or int(count) != n:
                raise ValueError("archived member differs")
            reader = csv.DictReader(io.StringIO(blob.decode()))
            rows = list(reader)
            if len(rows) != n:
                raise ValueError("archived row count differs")
            pair.append(rows)
        out.append(pair)
    return out


def dft_check(pair):
    rows, fr = pair
    for k, q in enumerate(rows):
        if (
            int(q["k"]) != k
            or abs(float(q["time_s"]) - k * TS) > 1e-14
            or int(q["clip"]) != 0
            or float(q["load_q_v"]) != (20.0 if k >= 10 else 0.0)
            or float(q["ref_d"]) != 0
            or float(q["ref_q"]) != 1.6
        ):
            raise ValueError("archived synthetic clock/condition differs")
    x = [complex(float(q["id"]), float(q["iq"])) for q in rows[10:]]
    impulse = [(b - a) / 20j for a, b in zip(x[:-1], x[1:], strict=True)]
    result = {}
    maximum = 0.0
    analytic_max = 0.0
    for hz, q in zip(range(-1500, 1501, 10), fr, strict=True):
        if int(q["hz"]) != hz:
            raise ValueError("archived signed frequency grid differs")
        h = sum(v * cmath.exp(-1j * math.tau * hz * TS * (k + 1)) for k, v in enumerate(impulse))
        expected = float(q["native_a_v"])
        maximum = max(maximum, abs(abs(h) - expected))
        analytic_max = max(analytic_max, abs(expected - float(q["analytic_a_v"])))
        if hz:
            db = float(q["db_a_v"])
            if abs(20 * math.log10(expected) - db) > 1e-11:
                raise ValueError("archived dB convention differs")
            result[hz] = db
    if maximum > 1e-12 or analytic_max > 1e-10:
        raise ValueError("independent archived DFT parity differs")
    return result, maximum, analytic_max


def glyph_counts(path):
    # Group continuous outline subpaths, then merge contours with overlapping
    # horizontal bounding boxes. Retain only group item counts, not glyph paths.
    seg = []
    previous = None
    for it in path["items"]:
        if it[0] == "re":
            r = it[1]
            seg.append((r.x0, r.x1, 1))
            previous = None
            continue
        pts = it[1:]
        if any(not hasattr(p, "x") for p in pts):
            raise ValueError("unreviewed glyph outline")
        if (
            previous is None
            or abs(previous.x - pts[0].x) > 0.01
            or abs(previous.y - pts[0].y) > 0.01
        ):
            seg.append((min(p.x for p in pts), max(p.x for p in pts), 1))
        else:
            x0, x1, n = seg[-1]
            seg[-1] = (min(x0, *(p.x for p in pts)), max(x1, *(p.x for p in pts)), n + 1)
        previous = pts[-1]
    merged = []
    for x0, x1, n in sorted(seg):
        if merged and x0 < merged[-1][1]:
            a, b, k = merged[-1]
            merged[-1] = (a, max(b, x1), k + n)
        else:
            merged.append((x0, x1, n))
    return tuple(n for _, _, n in merged)


def mid(rect, axis):
    return (getattr(rect, axis + "0") + getattr(rect, axis + "1")) / 2


def interval(vals, axis_a, axis_b, out_a, out_b, trace_guard, axis_guard):
    # Independent axis end and trace uncertainty; no confidence interval.
    candidates = [
        out_a + (v - a) * (out_b - out_a) / (b - a)
        for v, a, b in itertools.product(
            (min(vals) - trace_guard, max(vals) + trace_guard),
            (axis_a - axis_guard, axis_a + axis_guard),
            (axis_b - axis_guard, axis_b + axis_guard),
        )
    ]
    return [min(candidates), max(candidates)]


def aperture(points, x, guard):
    # Clip segments to an x window; refuse missing/partial visible support.
    if x - guard < min(p[0] for p in points) or x + guard > max(p[0] for p in points):
        return None
    ys = []
    for (a, u), (b, v) in zip(points[:-1], points[1:], strict=True):
        if a == b:
            if x - guard <= a <= x + guard:
                ys.extend((u, v))
            continue
        lo = max(min(a, b), x - guard)
        hi = min(max(a, b), x + guard)
        if lo <= hi:
            ys.extend(u + (v - u) * (z - a) / (b - a) for z in (lo, hi))
    return ys or None


def graphics(raw):
    import fitz

    with fitz.open(stream=raw, filetype="pdf") as pdf:
        if len(pdf) != 12 or pdf[8].get_images():
            raise ValueError("reviewed vector page differs")
        ds = pdf[8].get_drawings()
    if len(ds) != 1098 or any(glyph_counts(ds[i]) != sig for i, sig in GLYPHS.items()):
        raise ValueError("reviewed axis/legend outlines differ")
    # Numeric outlines support signed ticks -1500..1500/500 and -30..-10/5,
    # consistent with earlier paper review. Axis title is outlined in PDF.
    xleft, xmid, xright = (mid(ds[i]["rect"], "x") for i in (768, 771, 774))
    ybottom, ytop = (mid(ds[i]["rect"], "y") for i in (775, 779))
    if abs((xright - xmid) - (xmid - xleft)) > 0.005:
        raise ValueError("reviewed x calibration differs")
    axes = dict(x_left=xleft, x_center=xmid, x_right=xright, y_bottom=ybottom, y_top=ytop)
    rows = []
    peaks = []
    for m, (indices, counts) in enumerate(zip(PATHS, COUNTS, strict=True), 1):
        legend = ds[indices[2]]["color"]
        for side, i, count in zip((-1, 1), indices[:2], counts, strict=True):
            d = ds[i]
            if d["color"] != legend or len(d["items"]) != count or abs(d["width"] - 1) > 0.01:
                raise ValueError("reviewed curve/legend differs")
            points = []
            for op, a, b in d["items"]:
                if op != "l":
                    raise ValueError("unreviewed vector curve")
                p = (float(a.x), float(a.y))
                q = (float(b.x), float(b.y))
                if points and math.dist(points[-1], p) > 0.01:
                    raise ValueError("noncontiguous displayed polyline")
                if not points:
                    points.append(p)
                points.append(q)
            if any((p[0] - xmid) * side < 0 for p in points) or any(
                b[0] < a[0] for a, b in zip(points[:-1], points[1:], strict=True)
            ):
                raise ValueError("signed curve support differs")
            top = min(points, key=lambda p: p[1])
            # Peak is maximum of displayed polyline only, not continuous plant maximum.
            # Include all vertices indistinguishable from top within twice stroke guard.
            cutoff = top[1] + 2
            floor = [p[0] for p in points if p[1] <= cutoff]
            for (a, u), (b, v) in zip(points[:-1], points[1:], strict=True):
                if (u - cutoff) * (v - cutoff) < 0:
                    floor.append(a + (b - a) * (cutoff - u) / (v - u))
            peaks.append(
                dict(
                    m=m,
                    side=side,
                    center_hz=(top[0] - xleft) * 3000 / (xright - xleft) - 1500,
                    center_db=-30 + (top[1] - ybottom) * 20 / (ytop - ybottom),
                    wide_frequency_hz=interval(floor, xleft, xright, -1500, 1500, 1.0, 0.5),
                    narrow_amplitude_db=interval([top[1]], ybottom, ytop, -30, -10, 0.5, 0.25),
                    wide_amplitude_db=interval([top[1]], ybottom, ytop, -30, -10, 1.0, 0.5),
                )
            )
            for f in (side * c for c in HZ_POINTS):
                x = xleft + (f + 1500) * (xright - xleft) / 3000
                center = aperture(points, x, 0.0)
                small = aperture(points, x, 0.75)
                wide = aperture(points, x, 1.5)
                # A clipped/missing support (plot floor) is not a measured number.
                if center is None or wide is None:
                    rows.append(dict(m=m, f_hz=f, status="unresolved_visible_support"))
                    continue
                if interval(wide, ybottom, ytop, -30, -10, 1.0, 0.5)[0] <= -30:
                    rows.append(dict(m=m, f_hz=f, status="unresolved_plot_floor"))
                    continue
                rows.append(
                    dict(
                        m=m,
                        f_hz=f,
                        status="vector_display_interval",
                        center_db=-30
                        + (sum(center) / len(center) - ybottom) * 20 / (ytop - ybottom),
                        narrow_db=None
                        if small is None
                        else interval(small, ybottom, ytop, -30, -10, 0.5, 0.25),
                        wide_db=interval(wide, ybottom, ytop, -30, -10, 1.0, 0.5),
                    )
                )
    return axes, rows, peaks


def run(pdf, archive_root):
    raw = source(pdf)
    data = archive(Path(archive_root))
    axes, rows, peaks = graphics(raw)
    reports = {}
    freq = {}
    for m, pair in enumerate(data, 1):
        d, error, ana = dft_check(pair)
        freq[m] = d
        reports[m] = dict(
            samples=211,
            frequencies=301,
            independent_dft_max_abs_A_per_V=error,
            archived_native_analytic_magnitude_max_abs_A_per_V=ana,
        )
    comparisons = []
    for row in rows:
        r = row.copy()
        if row["status"] == "vector_display_interval":
            val = freq[row["m"]][row["f_hz"]]
            r["archive_db"] = val
            r["wide_overlap"] = row["wide_db"][0] <= val <= row["wide_db"][1]
            r["narrow_overlap"] = (
                None
                if row["narrow_db"] is None
                else row["narrow_db"][0] <= val <= row["narrow_db"][1]
            )
        comparisons.append(r)
    for q in peaks:
        fh, db = max(
            ((f, d) for f, d in freq[q["m"]].items() if f * q["side"] > 0), key=lambda r: r[1]
        )
        q.update(
            archive_peak_db=db,
            archive_peak_hz=fh,
            archive_peak_amplitude_overlap=q["wide_amplitude_db"][0]
            <= db
            <= q["wide_amplitude_db"][1],
            archive_peak_frequency_overlap=q["wide_frequency_hz"][0]
            <= fh
            <= q["wide_frequency_hz"][1],
        )
    orders = {}
    for side in (-1, 1):
        group = [q for q in peaks if q["side"] == side]
        orders[str(side)] = dict(
            display_centers_strict=all(
                a["center_db"] < b["center_db"] for a, b in zip(group[:-1], group[1:], strict=True)
            ),
            display_wide_intervals_strict=all(
                a["wide_amplitude_db"][1] < b["wide_amplitude_db"][0]
                for a, b in zip(group[:-1], group[1:], strict=True)
            ),
            archive_peaks_strict=all(
                a["archive_peak_db"] < b["archive_peak_db"]
                for a, b in zip(group[:-1], group[1:], strict=True)
            ),
        )
    return dict(
        schema="oeal.hu-fig15-vector-archive/1",
        doi=DOI,
        pdf_sha=PDF[1],
        pdf_bytes=PDF[0],
        pdf_text_sha=PDF_TEXT[1],
        accepted_manuscript_personal_use_only=True,
        archive_sha=ARCHIVE[1],
        archive_manifest_sha=MANIFEST[1],
        archive_member_hashes=[list(q) for q in TRACES],
        runner_sha=sha(Path(__file__).read_bytes()),
        axis_calibration=axes,
        frequency_label_interpretation="outlined signed numeric ticks, prior R3 frequency reading, not text-extracted plot titles",
        caption_prose_vs_display_ambiguity=True,
        archive_conditions=dict(
            n=4,
            delay_m=[1, 2, 3, 4],
            period_s=TS,
            subperiod_s=50e-6,
            sw_hz=10000,
            K=0.3,
            alpha_A=0.2,
            virtual_q_V=20,
            archive_step_s=0.002,
            archive_synthetic_flux_Wb=0.03,
            raw_author_ADC_voltage_clock_known=False,
        ),
        archived_dft_check=reports,
        selected_frequency_comparisons=comparisons,
        display_peak_comparisons=peaks,
        peak_rank=orders,
        source_figure_reconstructed=False,
        raster_rendered=False,
        old_native_simulation_rerun=False,
        actual_author_spectrum_known=False,
        actual_author_time_waveform_known=False,
        hardware_acceptance=False,
        scientific_acceptance=False,
    )


def encode(v):
    return (json.dumps(v, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", required=True, type=Path)
    p.add_argument("--archive-root", required=True, type=Path)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--out", type=Path)
    g.add_argument("--verify-only", type=Path)
    a = p.parse_args()
    result = encode(run(a.pdf, a.archive_root))
    if a.verify_only:
        if a.verify_only.read_bytes() != result:
            raise ValueError("exact report replay differs")
    else:
        with tempfile.NamedTemporaryFile(dir=a.out.parent, delete=False) as f:
            f.write(result)
            tmp = f.name
        try:
            os.link(tmp, a.out)
        finally:
            os.unlink(tmp)


if __name__ == "__main__":
    main()
