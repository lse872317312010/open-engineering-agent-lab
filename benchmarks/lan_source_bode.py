# ruff: noqa: E501
"""Lan Fig15/17 display crossings and Eq21 matched-pole diagnostic."""

import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.3390/en18164306"
SOURCE = "https://mdpi-res.com/d_attachment/energies/energies-18-04306/article_deploy/energies-18-04306.pdf"
PDF_SHA = "187b02d6bc51cc2673aee1e92a7e82674787e7cf6fde051478383c28b24a6cd1"
PDF_BYTES = 5169302
# Figure, PDF page, magnitude axes: x=100,1000 Hz grid IDs and
# horizontal source marked threshold grid ID. Closed has 0 dB reference.
AXES = {
    (15, "open"): (15, 70, 72, 11, None),
    (15, "closed"): (15, 141, 143, 7, 144),
    (17, "open"): (16, 219, 221, 165, None),
    (17, "closed"): (16, 290, 292, 161, 293),
}
# Exact legend swatches and curve identities, table row order.
CURVES = {
    15: (
        (249, 267, 6378, 258, 11569, 807.2, 1231.8),
        (250, 266, 6366, 252, 11949, 1532.6, 1785.4),
        (251, 265, 6380, 253, 11960, 1186.4, 1446.5),
    ),
    17: (
        (398, 404, 6305, 418, 9303, 764.6, 810.4),
        (400, 403, 6236, 414, 11895, 1186.4, 1446.5),
        (399, 405, 6273, 413, 11843, 1623.8, 1843.0),
    ),
}
LABELS = {
    15: ("KL=.94, KR=1.08", "KL=1.04, KR=.98", "After adjustment"),
    17: ("gamma=.35", "gamma=.5", "gamma=.65"),
}
APERTURES = (0.5, 0.75, 1.5)
PRIOR = {
    "benchmarks/lan_sweep.py": "9a35d1f84fa4c01254273916f1415078b04a2b3eb39099e4ab4b0ad45302412c",
    "benchmarks/lan_source_fig6.py": "926808787615454897de21c1cfd2a1c782fb00b5cd816753dc0757eb7b836d52",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encoded(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def axis(draws, entry):
    _, a, b, t, z = entry
    r, s, q = (draws[i]["rect"] for i in (a, b, t))
    if not (
        r.width < 0.001
        and s.width < 0.001
        and r.height > 50
        and s.height > 50
        and 87 < s.x0 - r.x0 < 92
        and q.height < 0.001
        and q.width > 200
    ):
        raise ValueError("source grid geometry differs")
    if z is None:
        return r.x0, s.x0, q.y0, None
    zero = draws[z]["rect"]
    if zero.width < 200 or zero.height > 0.001 or not 7 < q.y0 - zero.y0 < 8:
        raise ValueError("source marked closed -3 dB geometry differs")
    return r.x0, s.x0, q.y0, zero.y0


def band_hit(a, b, lo, hi):
    """Line clipping in y, no averaging or interpolation of author samples."""
    if a.y == b.y:
        return (a.x, b.x) if lo <= a.y <= hi else ()
    t0, t1 = sorted(((lo - a.y) / (b.y - a.y), (hi - a.y) / (b.y - a.y)))
    t0, t1 = max(0.0, t0), min(1.0, t1)
    return (a.x + (b.x - a.x) * t0, a.x + (b.x - a.x) * t1) if t0 <= t1 else ()


def envelope(path, calibration, target_shift, aperture):
    x100, x1000, target, _ = calibration
    y = target + target_shift
    lo, hi = y - aperture, y + aperture
    xs, exact = [], []
    quads = 0
    for item in path["items"]:
        if item[0] == "qu":
            # Fig15 red path contains clipped far-right filled quads. All
            # vertices must lie outside the considered threshold strip.
            quads += 1
            q = item[1]
            yy = [v.y for v in (q.ul, q.ur, q.ll, q.lr)]
            if min(yy) <= hi and max(yy) >= lo:
                raise ValueError("nonline source shape intersects crossing aperture")
            continue
        if item[0] != "l":
            raise ValueError("unreviewed source shape")
        _, a, b = item
        if not all(math.isfinite(v) for v in (a.x, a.y, b.x, b.y)) or a.x > b.x:
            raise ValueError("source curve non-finite or reversed")
        xs.extend(band_hit(a, b, lo, hi))
        exact.extend(band_hit(a, b, y, y))
    if not xs or not exact:
        raise ValueError("no displayed crossing")

    # Every path segment within threshold band, not just first/last
    # threshold excursion. Independent tick alignment uncertainties.
    def bounds(points, e):
        values = [
            10 ** (2 + (x - a) / (b - a))
            for x, a, b in itertools.product(
                (min(points) - e, max(points) + e), (x100 - e, x100 + e), (x1000 - e, x1000 + e)
            )
        ]
        return [min(values), max(values)]

    return {
        "aperture_pt": aperture,
        "display_hz": bounds(xs, aperture),
        "thin_center_hz": bounds(exact, 0.0),
        "threshold_contact_endpoints": len(exact),
        "outside_band_quad_count": quads,
    }


def extract(pdf):
    path = Path(pdf)
    if path.is_symlink() or not path.is_file() or path.stat().st_size != PDF_BYTES:
        raise ValueError("source PDF identity differs")
    raw = path.read_bytes()
    if sha(raw) != PDF_SHA:
        raise ValueError("source PDF hash differs")
    try:
        import fitz
    except ImportError as exc:
        raise ValueError("optional PyMuPDF needed for source vector analysis") from exc
    rows = []
    with fitz.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 19:
            raise ValueError("source page count differs")
        for fig, specs in CURVES.items():
            page = doc[AXES[fig, "open"][0] - 1]
            draws = page.get_drawings()
            for i, (legend, oi, on, ci, cn, fc, bw) in enumerate(specs):
                swatch = draws[legend]
                for kind, j, n, reported in (("open", oi, on, fc), ("closed", ci, cn, bw)):
                    curve = draws[j]
                    if (
                        curve["color"] != swatch["color"]
                        or len(curve["items"]) != n
                        or not 0.2 < curve["width"] < 0.65
                    ):
                        raise ValueError("source path identity differs")
                    cal = axis(draws, AXES[fig, kind])
                    # Compare marked -3 dB line separately from exact
                    # half-power, under local linear dB axis calibration.
                    shift = (
                        0.0 if kind == "open" else (cal[2] - cal[3]) * (10 * math.log10(2) / 3 - 1)
                    )
                    bands = []
                    for aperture in APERTURES:
                        mark = envelope(curve, cal, 0.0, aperture)
                        half = envelope(curve, cal, shift, aperture)
                        for val in (mark, half):
                            lower, upper = val["display_hz"]
                            val["contains_printed_rounding"] = bool(
                                lower <= reported + 0.05 and upper >= reported - 0.05
                            )
                        bands.append({"marked": mark, "exact": half})
                    rows.append(
                        {
                            "figure": fig,
                            "condition": LABELS[fig][i],
                            "kind": kind,
                            "source_printed_hz": reported,
                            "path_items": n,
                            "stroke_pt": curve["width"],
                            "half_power_shift_pt": shift,
                            "bands": bands,
                        }
                    )
    return rows


def matched(gamma, response_delay, design_delay):
    """Eq21 exact cancellation, conditional source delay parameters only."""
    fc = gamma / (math.tau * design_delay)

    def mag2(w):
        x = w * design_delay / gamma
        return 1 / (1 + x * x - 2 * x * math.sin(w * response_delay))

    def independent(w):
        loop = (
            gamma
            * complex(math.cos(w * response_delay), -math.sin(w * response_delay))
            / complex(0, w * design_delay)
        )
        return abs(loop / (1 + loop)) ** 2

    # First descending half-power crossing, dense bracket guards before bisection.
    old = 1e-9
    for i in range(1, 20001):
        w = i * math.tau * 5
        if mag2(old) > 0.5 >= mag2(w):
            break
        old = w
    else:
        raise ValueError("no half-power crossing")
    lo, hi = old, w
    for _ in range(60):
        mid = (lo + hi) / 2
        if mag2(mid) > 0.5:
            lo = mid
        else:
            hi = mid
    wc = (lo + hi) / 2
    residual = max(
        abs(mag2(v) - independent(v)) for v in (math.tau * 100, math.tau * 500, wc, math.tau * 2000)
    )
    if residual > 1e-12:
        raise ValueError("independent complex parity failed")
    return {
        "predicted_unity_hz": fc,
        "predicted_half_power_hz": wc / math.tau,
        "independent_complex_max_magnitude_squared_residual": residual,
    }


def analyze(pdf):
    rows = extract(pdf)
    models = []
    for gamma, fc, bw in ((0.35, 764.6, 810.4), (0.5, 1186.4, 1446.5), (0.65, 1623.8, 1843.0)):
        out = matched(gamma, 100e-6, 100.32e-6)
        # Match printed fc at each gamma only: this is an equivalent
        # gain/delay quantity, not a measured delay. Intervals from table rounding.
        out.update(
            gamma=gamma,
            source_unity_hz=fc,
            source_bandwidth_hz=bw,
            implied_equivalent_design_delay_us=[
                gamma / (math.tau * (fc + 0.05)) * 1e6,
                gamma / (math.tau * (fc - 0.05)) * 1e6,
            ],
        )
        models.append(out)
    seals = {p: sha((ROOT / p).read_bytes()) for p in PRIOR}
    if seals != PRIOR:
        raise ValueError("prior source evidence code differs")
    return {
        "schema": "oeal.lan-source-bode/1",
        "doi": DOI,
        "source_pdf_sha256": PDF_SHA,
        "source_pdf_bytes": PDF_BYTES,
        "source_pdf_url": SOURCE,
        "license": "CC BY 4.0",
        "prior_code_sha256": seals,
        "display_rows": rows,
        "eq21_matched": models,
        "eq21_assumptions": {
            "nominal_response_delay_us": 100.0,
            "identified_design_delay_us": 100.32,
            "exact_pole_zero_cancellation": True,
        },
        "scientific_acceptance": "not_evaluated",
        "hardware_acceptance": "not_evaluated",
        "limitations": [
            "Display geometry of smoothed published FRF; not raw FFT, acquisition clock, measured timing or full numerical reproduction.",
            "Marked 0 dB and -3 dB lines are distinct; exact half-power uses local dB calibration.",
            "Counterexamples only under declared cancellation and delay assumptions. No author-error inference.",
        ],
    }


def run(pdf, out, verify=False):
    out = Path(out)
    result = encoded(analyze(pdf))
    receipt = encoded(
        {
            "schema": "oeal.lan-source-bode-receipt/1",
            "result_sha256": sha(result),
            "source_pdf_sha256": PDF_SHA,
            "benchmark_sha256": sha(Path(__file__).read_bytes()),
        }
    )
    if verify:
        if (
            out.is_symlink()
            or not out.is_dir()
            or {x.name for x in out.iterdir()} != {"result.json", "receipt.json"}
        ):
            raise ValueError("exact receipt inventory required")
        for name, expected in (("result.json", result), ("receipt.json", receipt)):
            file = out / name
            if file.is_symlink() or not file.is_file() or file.read_bytes() != expected:
                raise ValueError("receipt mismatch")
    else:
        out.mkdir(exist_ok=False)
        (out / "result.json").write_bytes(result)
        (out / "receipt.json").write_bytes(receipt)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    run(a.source_pdf, a.out, a.verify_only)


if __name__ == "__main__":
    main()
