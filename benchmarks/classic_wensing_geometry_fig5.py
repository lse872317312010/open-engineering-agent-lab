# ruff: noqa: E501
"""Private author-proof Fig. 5 audit; never exports marker coordinates."""

import argparse
import hashlib
import json
import math
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import oeal
from oeal.algorithm_model import compile_model
from oeal.paper_source import ingest_source

DOI = "10.1109/TRO.2016.2640183"
PDF_SHA = "839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4"
PDF_BYTES = 4871537
METRICS = (
    ("torque_per_rotor_inertia", -1.6, (0.0, 0.4470893442630768, 0.7411917448043823)),
    ("torque_per_motor_mass", 0.8, (0.850995659828186, 0.32549020648002625, 0.09799344092607498)),
    ("motor_constant_squared", 4.1, (0.9293965101242065, 0.6940871477127075, 0.125490203499794)),
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load_pdf(path):
    import fitz

    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked author-proof PDF required")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA:
        raise ValueError("author-proof PDF digest differs")
    with fitz.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 14:
            raise ValueError("edition page count differs")
        page = doc[6]
        ds = page.get_drawings()
        source = " ".join(page.get_text().split())
        if len(ds) != 222 or not all(
            token in source for token in ("Gap Radius", "Emoteq", "100.5", "10-6", "106")
        ):
            raise ValueError("axis labels or page vector inventory differ")
    return ds


def center(d):
    r = d["rect"]
    return ((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)


def extract(ds):
    # The axis ticks are log10(r/mm) .5,1,1.5,2 and log10(metric) -6,-4,...,6.
    x = [ds[i]["rect"].x0 for i in range(3, 7)]
    y = [ds[i]["rect"].y0 for i in range(7, 14)]
    dx, dy = (x[-1] - x[0]) / 1.5, (y[0] - y[-1]) / 12
    if not (126 < dx < 127 and 9.7 < dy < 9.9):
        raise ValueError("log tick spacing differs")
    if max(abs(v - (x[0] + i * dx / 2)) for i, v in enumerate(x)) > 0.001:
        raise ValueError("radius tick calibration differs")
    if max(abs(v - (y[0] - i * 2 * dy)) for i, v in enumerate(y)) > 0.001:
        raise ValueError("metric tick calibration differs")
    rows = {}
    line_exponents = {}
    for j, (name, _printed, color) in enumerate(METRICS):
        indices = list(range(43 + j * 49, 92 + j * 49))
        legend = ds[191 + j]
        for i in indices + [191 + j]:
            d = ds[i]
            r = d["rect"]
            if (
                d["type"] != "s"
                or d["color"] != color
                or len(d["items"]) != 8
                or not all(item[0] == "l" for item in d["items"])
                or not 4.61 < r.width < 4.62
                or not 4.61 < r.height < 4.62
                or not 0.69 < d["width"] < 0.70
            ):
                raise ValueError("marker or legend vector differs")
        if not 190 < legend["rect"].x0 < 191:
            raise ValueError("legend location differs")
        mark = [center(ds[i]) for i in indices]
        if not all(x[0] < a < x[-1] and y[-1] < b < y[0] for a, b in mark):
            raise ValueError("marker outside plotted axes")
        if any(ds[190]["rect"].intersects(ds[i]["rect"]) for i in indices):
            raise ValueError("source marker intersects legend")
        # Preserve exact coincident paths as all-path weighting; use exact dedup separately.
        rows[name] = [((a - x[0]) / dx + 0.5, (y[0] - b) / dy - 6) for a, b in mark]
        d = ds[40 + j]
        if len(d["items"]) != 1 or d["items"][0][0] != "l" or d["color"] != (0.0, 0.0, 0.0):
            raise ValueError("printed trend line differs")
        _, a, b = d["items"][0]
        line_exponents[name] = -(b.y - a.y) / dy / ((b.x - a.x) / dx)
    # 1-point conservative center/stroke+axis band; 4-point band includes full marker
    # radius 2.31 + half stroke .35 + axis calibration .7, across displayed extent.
    return rows, line_exponents, [(1 / dx, 1 / dy), (4 / dx, 4 / dy)]


def family_rows(rows):
    f = defaultdict(list)
    for x, y in rows:
        f[x].append(y)
    return [(x, math.fsum(v) / len(v)) for x, v in sorted(f.items())]


def fit(rows, eps=(0.0, 0.0)):
    if len(rows) < 2 or not all(math.isfinite(x) and math.isfinite(y) for x, y in rows):
        raise ValueError("finite distinct-radius training rows required")
    n = len(rows)
    mx, my = (math.fsum(v) / n for v in zip(*rows, strict=True))
    xx = math.fsum((x - mx) ** 2 for x, _ in rows) / n
    yy = math.fsum((y - my) ** 2 for _, y in rows) / n
    xy = math.fsum((x - mx) * (y - my) for x, y in rows) / n
    sx, sy = math.sqrt(xx), math.sqrt(yy)
    ex, ey = eps
    if not (0 <= ex < sx and 0 <= ey < math.inf):
        raise ValueError("radius variance not resolved by uncertainty")
    # Centering cannot increase RMS perturbation; Cauchy bounds covariance errors.
    bound = sx * ey + sy * ex + ex * ey
    corners = [(xy + dx) / v for dx in (-bound, bound) for v in ((sx - ex) ** 2, (sx + ex) ** 2)]
    k = xy / xx
    return dict(
        exponent=k,
        slope_bound=[min(corners), max(corners)],
        mx=mx,
        my=my,
        residual_rmse=math.sqrt(math.fsum((y - my - k * (x - mx)) ** 2 for x, y in rows) / n),
    )


def predicted_bounds(train, x, eps):
    ex, ey = eps
    lo, hi = train["slope_bound"]
    d = x - train["mx"]
    q = [k * a for k in (lo, hi) for a in (d - 2 * ex, d + 2 * ex)]
    return [train["my"] - ey + min(q), train["my"] + ey + max(q)]


def aggregate(rows, printed, black, eps):
    if len(rows) != 49:
        raise ValueError("expected 49 plotted paths")
    distinct = sorted(set(rows))
    families = family_rows(rows)
    multiplicity = Counter(Counter(rows).values())
    family_counts = Counter(x for x, _ in rows)
    if len(families) != 9 or sorted(family_counts.values()) != [3, 4, 6, 6, 6, 6, 6, 6, 6]:
        raise ValueError("radius family inventory differs")
    xmax = families[-1][0]
    test = [(x, y) for x, y in rows if x == xmax]
    train = [p for p in families if p[0] != xmax]
    if len(train) != 8 or len(test) != 6:
        raise ValueError("holdout family split differs")
    result = dict(
        plotted_paths=len(rows),
        distinct_marker_centers=len(distinct),
        exact_duplicate_multiplicity_histogram=dict(sorted(multiplicity.items())),
        radius_families=len(families),
        printed_exponent=printed,
        black_line_exponent=black,
        all_path_slope_difference_from_printed=fit(rows)["exponent"] - printed,
        train_family_count=len(train),
        held_family_count=1,
        held_paths=len(test),
    )
    result["fits"] = {}
    for name, subset in (
        ("all_paths", rows),
        ("exact_center_dedup", distinct),
        ("equal_radius_family", families),
        ("train_only_equal_family", train),
    ):
        r = fit(subset)
        result["fits"][name] = {
            "exponent": r["exponent"],
            "residual_rmse_log10": r["residual_rmse"],
            "center_band_slope": fit(subset, eps[0])["slope_bound"],
            "marker_band_slope": fit(subset, eps[1])["slope_bound"],
            "printed_inside_center_band": fit(subset, eps[0])["slope_bound"][0]
            <= printed
            <= fit(subset, eps[0])["slope_bound"][1],
        }
    f = fit(train)
    pred = f["my"] + f["exponent"] * (xmax - f["mx"])
    err = [y - pred for _, y in test]
    target_mean = math.fsum(err) / len(err)
    h = {
        "mean_log10_error_source_display_minus_prediction": target_mean,
        "rmse_log10": math.sqrt(math.fsum(e * e for e in err) / len(err)),
        "mean_ratio_display_to_prediction": 10**target_mean,
    }
    for name, e in zip(("center_band", "marker_band"), eps, strict=True):
        lo, hi = predicted_bounds(fit(train, e), xmax, e)
        h[name] = {
            "individual_path_overlap": sum(lo <= y + e[1] and hi >= y - e[1] for _, y in test),
            "family_mean_overlap": lo <= pred + target_mean + e[1]
            and hi >= pred + target_mean - e[1],
        }
    result["holdout"] = h
    return result


def ideal_ratios(r, length):
    if not all(math.isfinite(v) and v > 0 for v in (r, length)):
        raise ValueError("positive finite normalized geometry required")
    # Normalize source thin-wall mass, inertia and torque against r=l=1.
    mass, inertia, torque = r * length, r * r * r * length, r * r * length
    gear = 1 / torque
    return (torque / mass, torque / inertia, r**3 * length, gear, inertia * gear**2)


SOURCE_PINS = {
    "algorithm_model.py": "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
DERIVED = """Normalized thin-wall geometry derived from Eq38-43; not author executable code.
mass = radius * length
inertia = radius * radius * radius * length
torque = radius * radius * length
density = torque / mass
acceleration = torque / inertia
constant_squared = radius * radius * radius * length
gear_ratio = 1 / torque
reflected = inertia * gear_ratio * gear_ratio
"""


def compiled_geometry():
    for name, digest in SOURCE_PINS.items():
        path = Path(oeal.__file__).resolve().parent / name
        if path.resolve() != path or sha(path.read_bytes()) != digest:
            raise ValueError("reviewed OEAL compiler/source dependency differs")
    with tempfile.TemporaryDirectory() as temp:
        p = Path(temp) / "normalized.txt"
        p.write_text(DERIVED, encoding="utf-8")
        source = ingest_source(
            p, citation=DOI + " derived dimensionless algebra", source_kind="transcription"
        )
    page = source["pages"][0]["text"]
    eqs = []
    for line in DERIVED.splitlines()[1:]:
        name, expr = line.split(" = ")
        start = page.index(line)
        eqs.append(
            dict(
                name=name,
                unit="1",
                expr=expr,
                anchor=dict(page=1, start=start, end=start + len(line), sha256=sha(line.encode())),
            )
        )
    outputs = {
        n: n for n in ("density", "acceleration", "constant_squared", "gear_ratio", "reflected")
    }
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="wensing-fig5-normalized",
            source_sha256=source["source_sha256"],
            period_s=1.0,
            assumptions=[
                "Static dimensionless thin-wall geometric ratios; not a plant or source time step."
            ],
            inputs=dict(radius="1", length="1"),
            parameters={},
            states={},
            equations=eqs,
            outputs=outputs,
            updates={},
        ),
        source,
    )


def compiler_check():
    model = compiled_geometry()
    errors = []
    keys = ("density", "acceleration", "constant_squared", "gear_ratio", "reflected")
    for r in (0.25, 0.5, 1.0, 2.0, 4.0):
        for length in (0.5, 1.0, 2.0, 1 / r):
            # This wrapper's domain check precedes compiler execution.
            expected = ideal_ratios(r, length)
            actual = model.step(dict(radius=r, length=length), {})["outputs"]
            errors.extend(abs(actual[k] - e) for k, e in zip(keys, expected, strict=True))
    if max(errors) > 1e-12:
        raise ValueError("compiled dimensionless geometry disagreement")
    return dict(
        compiled_static_evaluations=20,
        compared_outputs=100,
        max_absolute_error=max(errors),
        derived_anchor_sha=sha(DERIVED.encode()),
        dependency_sha256=SOURCE_PINS,
    )


def ideal_check():
    unconstrained, fixed = [], []
    for r in (0.25, 0.5, 1.0, 2.0, 4.0):
        for length in (0.5, 1.0, 2.0):
            actual = ideal_ratios(r, length)
            expected = (r, 1 / r, r**3 * length, 1 / (r * r * length), 1 / (r * length))
            unconstrained.append(max(abs(a - b) for a, b in zip(actual, expected, strict=True)))
        actual = ideal_ratios(r, 1 / r)
        expected = (r, 1 / r, r * r, 1 / r, 1.0)
        fixed.append(max(abs(a - b) for a, b in zip(actual, expected, strict=True)))
    return dict(
        unconstrained_cases=15,
        fixed_mass_fixed_output_cases=5,
        max_algebraic_error=max(unconstrained + fixed),
        constant_reflected_inertia_only_under_fixed_mass_ideal_gear=True,
        unconstrained_double_radius_fixed_length_reflected_inertia_ratio=ideal_ratios(2, 1)[-1],
        fixed_mass_motor_constant_squared_radius_exponent=2,
        fixed_length_motor_constant_squared_radius_exponent=3,
    )


def build(path):
    rows, lines, eps = extract(load_pdf(path))
    return dict(
        schema="oeal-wensing-fig5-private-aggregate-v1",
        doi=DOI,
        source={
            "edition": "author proof, not VOR",
            "sha256": PDF_SHA,
            "bytes": PDF_BYTES,
            "rights": "private user-authorized source; no public redistribution permission asserted",
        },
        runner_sha256=sha(Path(__file__).read_bytes()),
        scope="Fig5 catalog display, not manufacturer measurements or hardware/plant verification",
        method="all drawn paths (including coincident), deduplicated centers sensitivity, equal-radius family mean; largest-radius family held out before training; no motor identity or axial length",
        uncertainty="deterministic conservative display boxes at 1pt (center/stroke/calibration) and 4pt (whole marker+stroke/calibration); no statistical CI or manufacturer uncertainty; Cauchy covariance bounds",
        metrics={
            name: aggregate(rows[name], printed, lines[name], eps) for name, printed, _ in METRICS
        },
        conditional_ideal_eq38_to43=ideal_check(),
        compiled_normalized_geometry=compiler_check(),
        assumptions="fixed thin-wall stator/rotor thickness and density, current density and average shear stress, fixed wire gauge; negligible edge effects, ideal lossless massless/inertialess gearbox; fixed mass and output torque only for Eq42-43",
        unresolved=[
            "individual motor IDs, axial lengths, independent catalog values and fitting method",
            "manufacturer thermal/electromagnetic comparability and gear losses",
            "no native physical simulation, manufacturer or hardware proof",
        ],
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--out", type=Path)
    g.add_argument("--verify-only", type=Path)
    a = p.parse_args()
    raw = (json.dumps(build(a.pdf), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if a.out:
        with a.out.open("xb") as f:
            f.write(raw)
    elif a.verify_only.read_bytes() != raw:
        raise SystemExit("reviewed aggregate differs")


if __name__ == "__main__":
    main()
