"""Liu 2011 source Fig.5 analytical and Fig.6 measured error-scale audit."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from benchmarks.classic_paper_components import liu_pair_features, load

PDF_SHA = "e339efb216a6a3a749e80cbe289913ddb115b83257989a96976008460ff0d6a5"
PSI = 0.0776
LD = 0.00324
IQ0, IQ1 = 3.34, 3.46
CURVES = {1: (0.01, 0.10), 2: (0.005, 0.05), 3: (0.001, 0.01), 4: (0.0005, 0.005)}
# Page 6 original analytic chart. Visually selected upper two curves only;
# multiple adjoining ink strokes are kept as an interval, not forced identities.
# id, curve1 y strip, curve2 y strip.
FIG5 = [
    (-1, 1951, 1955, 1984, 1990),
    (-0.5, 1844, 1852, 1921, 1936),
    (0, 1693, 1699, 1853, 1864),
    (0.5, 1782, 1789, 1891, 1905),
    (1, 1891, 1896, 1955, 1961),
    (1.5, 1942, 1947, 1977, 1988),
    (2, 1968, 1970, 1989, 1996),
    (2.5, 1982, 1984, 1997, 2002),
]
# Page 7 actual measured markers. No id=0 marker; line is not sampled.
FIG6 = [
    (-3, 252, 526),
    (-2.5, 300, 524),
    (-2, 348, 528),
    (-1.5, 396, 497),
    (-1, 444, 502),
    (-0.5, 492, 269),
    (-0.25, 516, 246),
    (0.5, 589, 207),
    (1, 637, 455),
    (1.5, 685, 480),
    (2, 733, 481),
    (2.5, 781, 485),
    (3, 829, 489),
]


def exact_error(id1, delta_psi, delta_l):
    d = IQ0 * IQ1 - IQ1**2 - id1**2
    return -(delta_psi * IQ1 * IQ0 + delta_l * id1 * IQ0 * IQ1) / d


def approximate_error(id1, delta_psi, delta_l):
    if np.any(np.asarray(id1) == 0):
        raise ValueError("Eq7 singular at zero injection")
    return delta_psi * IQ1**2 / id1**2 + delta_l * IQ1**2 / id1


def ratio_percent(values):
    return abs(values) / PSI * 100


def overlap(a, b):
    return a[0] <= b[1] and b[0] <= a[1]


def read_pages(pdf):
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != PDF_SHA:
        raise ValueError("exact authorized source required")
    import fitz

    pages = {}
    with fitz.open(pdf) as doc:
        if len(doc) != 12:
            raise ValueError("unreviewed source edition")
        for n in (5, 6):
            p = doc[n].get_pixmap(matrix=fitz.Matrix(3, 3), colorspace=fitz.csGRAY)
            pages[n] = np.frombuffer(p.samples, dtype=np.uint8).reshape(p.height, p.width)
            if pages[n].shape != (2376, 1836):
                raise ValueError("unreviewed source raster")
    return pages


def run(pdf):
    pages = read_pages(pdf)
    features = []
    for d, y1, y2, y3, y4 in FIG5:
        x = round(1069 + (d + 3) * 541 / 6)
        for cur, lo, hi in ((1, y1, y2), (2, y3, y4)):
            if np.count_nonzero(pages[5][lo : hi + 1, x - 1 : x + 2] < 100) < 3:
                raise ValueError("missing reviewed source analytic trace")
            box = [(2019 - hi - 5) * 30 / 349, (2019 - lo + 5) * 30 / 349]
            ds = np.linspace(d - 5 * 6 / 541, d + 5 * 6 / 541, 401)
            dp, dl = CURVES[cur][0] * PSI, CURVES[cur][1] * LD
            exact = ratio_percent(exact_error(ds, dp, dl))
            ebox = [float(min(exact)), float(max(exact))]
            a_box = None
            if ds[0] * ds[-1] > 0:
                approx = ratio_percent(approximate_error(ds, dp, dl))
                a_box = [float(min(approx)), float(max(approx))]
            features.append(
                {
                    "curve": cur,
                    "id_a_nominal": d,
                    "display_percent_interval": box,
                    "eq6_interval": ebox,
                    "eq6_overlap": overlap(box, ebox),
                    "eq7_interval": a_box,
                    "eq7_overlap": None if a_box is None else overlap(box, a_box),
                }
            )
    model = load("liu_adaline")
    rows = []
    for d, x, y in FIG6:
        if np.count_nonzero(pages[6][max(0, y - 4) : y + 5, x - 4 : x + 5] < 100) < 4:
            raise ValueError("missing reviewed original measured marker")
        box = [max(0, (529 - y - 5) * 60 / 368), (529 - y + 5) * 60 / 368]
        comparisons = {}
        for cur, (p, l_fraction) in CURVES.items():
            dp, dl = p * PSI, l_fraction * LD
            # Use Fig5 illustration q currents, source nominal R and
            # arbitrary equal speed 100rad/s for ideal algebra only.
            # No measured Fig6 voltages, q currents or speeds inferred.
            w = 100.0
            r = 0.373
            ud0 = -LD * w * IQ0
            uq0 = r * IQ0 + PSI * w
            ud1 = r * d - (LD + dl) * w * IQ1
            uq1 = r * IQ1 + LD * w * d + (PSI - dp) * w
            out = model.step(liu_pair_features(IQ0, IQ1, d, ud0, ud1, uq0, uq1, w, w), {})[
                "outputs"
            ]
            err = exact_error(d, dp, dl)
            # Independent 4x4 source Eq5 solve, columns R,L,Lq0,psi.
            a = np.array(
                [
                    [0.0, 0.0, -w * IQ0, 0.0],
                    [IQ0, 0.0, 0.0, w],
                    [d, -w * IQ1, 0.0, 0.0],
                    [IQ1, w * d, 0.0, w],
                ]
            )
            direct = np.linalg.solve(a, [ud0, uq0, ud1, uq1])
            discrepancy = {
                "flux_wb": float(max(abs(out["psi"] - PSI - err), abs(out["psi"] - direct[3]))),
                "resistance_ohm": float(abs(out["r_est"] - direct[0])),
                "inductance_h": float(max(abs(out["ld"] - direct[1]), abs(out["lq0"] - direct[2]))),
            }
            comparisons[str(cur)] = {
                "eq6_percent": ratio_percent(err),
                "eq7_percent": ratio_percent(approximate_error(d, dp, dl)),
                "point_overlap_measured_display": box[0] <= ratio_percent(err) <= box[1],
                "generated_direct_errors": discrepancy,
            }
        rows.append(
            {"id_a_nominal": d, "display_percent_interval": box, "illustrative_cases": comparisons}
        )
    dp, dl = CURVES[1][0] * PSI, CURVES[1][1] * LD
    cancellation = -dp / dl
    return {
        "schema": "oeal.classic-liu-error-fig56/1",
        "doi": "10.1109/TIE.2010.2054055",
        "source_sha256": PDF_SHA,
        "fig5_analytic_features": features,
        "fig5_eq6_overlap_count": sum(r["eq6_overlap"] for r in features),
        "fig5_eq7_overlap_count": sum(r["eq7_overlap"] is True for r in features),
        "fig5_eq7_singular_windows": sum(r["eq7_overlap"] is None for r in features),
        "fig6_measured_markers": rows,
        "fig6_overlap_counts_by_illustrative_case": {
            str(c): sum(
                r["illustrative_cases"][str(c)]["point_overlap_measured_display"] for r in rows
            )
            for c in CURVES
        },
        "negative_cancellation_id_a": cancellation,
        "cancellation_abs_exact_percent": ratio_percent(exact_error(cancellation, dp, dl)),
        "negative_3a_exact_percent": ratio_percent(exact_error(-3, dp, dl)),
        "max_generated_direct_errors": {
            k: max(
                c["generated_direct_errors"][k]
                for r in rows
                for c in r["illustrative_cases"].values()
            )
            for k in ("flux_wb", "resistance_ohm", "inductance_h")
        },
        "scope": "source chart displays; Fig5 hypotheses not asserted as Fig6 physical conditions",
        "hardware_acceptance": False,
        "original_experiment_reproduction": False,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    args.out.write_text(
        json.dumps(run(args.source_pdf), indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()
