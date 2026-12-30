"""Gao 2017 source Table III, Fig7 and reported efficiency condition audit."""

import argparse
import hashlib
import json
import os
import tempfile
from decimal import Decimal, localcontext
from pathlib import Path

from benchmarks.classic_paper_components import gao_features, load

DOI = "10.1109/IROS.2017.8206141"
PDF_SHA = "bd60e493be864429e03e7c77d7dd1b153e536d1012dac8e7b3f0541093ac4313"
PDF_BYTES = 1423712
# Original p3032 Table III, all displayed digits preserved, not original rows.
TABLE = (
    ("velocity", "0.8875", "38.52", "0.1812", 3),
    ("velocity_load", "0.9368", "26.51", "0.1181", 6),
    ("velocity_temperature_load", "0.9872", "5.215", "0.02501", 8),
)
ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/classic_paper_components.py":
        "a5cd8b637eccf37aba84153a74f0935a707f84413219dcc3807fe430ae2199aa",
    "examples/paper/classic_gao.json":
        "94e99d24c2f0a0969e4bfb9043ea3b99ed7d461a47d3a0a486e344a1fc0082e3",
    "examples/paper/classic_gao.md":
        "e9e61434e121c4b754ad5accaf876338e14c756877d961131323eecda32d4f35",
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(path):
    p = Path(path).absolute()
    if not p.is_file() or p.resolve() != p or p.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked Gao PDF required")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA:
        raise ValueError("Gao exact source differs")
    return raw


def decimal_interval(label):
    n = Decimal(label)
    h = Decimal(5).scaleb(n.as_tuple().exponent - 1)
    return n - h, n + h


def table_audit():
    # The printed prose names adjusted R^2 but sample mask, N and RMSE denominator
    # not reported. Treat conventional same-unweighted-target, RMSE=sqrt(SSE/n),
    # Radj=1-(SSE/(n-p-1))/(SST/(n-1)) as an explicit conditional hypothesis.
    rows = []
    with localcontext() as ctx:
        ctx.prec = 40
        for label, fit, rm, rp, p in TABLE:
            f, m, q = map(Decimal, (fit, rm, rp))
            fl, fh = decimal_interval(fit)
            ml, mh = decimal_interval(rm)
            # (1-Radj)/RMSE^2 is proportional to 1/(n-p-1) if common dataset.
            lo = (1 - fh) / (mh * mh)
            hi = (1 - fl) / (ml * ml)
            rows.append(
                dict(
                    model=label,
                    source_fitness=fit,
                    source_rmse=rm,
                    source_rmspe=rp,
                    source_parameter_count=p,
                    rmse_ratio=float(m / Decimal(TABLE[0][2])),
                    rmspe_ratio=float(q / Decimal(TABLE[0][3])),
                    resid_factor=float((1 - f) / (m * m)),
                    resid_factor_rounding_interval=[float(lo), float(hi)],
                    implied_unadjusted_target_variance=float(m * m / (1 - f)),
                )
            )
        a, b, c = rows
        amin, amax = a["resid_factor_rounding_interval"]
        cmin, cmax = c["resid_factor_rounding_interval"]
        # n integer > pmax+1, so n>=10 and (n-4)/(n-9) <= 6.
        ratio = c["resid_factor"] / a["resid_factor"]
        bounds = [cmin / amax, cmax / amin]
        max_ratio = 6.0
        if bounds[0] <= max_ratio:
            raise ValueError("adjusted R2 conditional exclusion no longer supported")
    return dict(
        table3=rows,
        conditional_residual_factor_ratio=ratio,
        conditional_residual_factor_rounding_interval=bounds,
        standard_shared_dataset_max_ratio=max_ratio,
        standard_shared_dataset_min_n=10,
        standard_shared_dataset_compatible=False,
    )


def bars(raw, rows):
    import fitz

    doc = fitz.open(stream=raw, filetype="pdf")
    if len(doc) != 6:
        raise ValueError("Gao source page count differs")
    page = doc[5]
    if page.rect.width != 612 or page.rect.height != 792:
        raise ValueError("Gao source geometry differs")
    drawings = page.get_drawings()
    # Source Fig7 colored filled bars, matching black-outline rectangles.
    backs = [
        d["rect"]
        for d in drawings
        if d["fill"] == (1.0, 1.0, 1.0)
        and 85 < d["rect"].x0 < 86
        and 187 < d["rect"].width < 189
        and 98 < d["rect"].height < 99
    ]
    if len(backs) != 1:
        raise ValueError("Gao Fig7 plot background not uniquely found")
    plot = backs[0]
    candidates = []
    for d in drawings:
        r, c = d["rect"], d["fill"]
        if not (
            c
            and d["type"] == "f"
            and plot.x0 < r.x0 < r.x1 < plot.x1
            and abs(r.y1 - plot.y1) < 0.01
            and 11 < r.width < 12
            and r.height > 10
        ):
            continue
        label = (
            "velocity"
            if c[0] == 0 and c[1] == 0 and 0.74 < c[2] < 0.76
            else "velocity_load"
            if c[0] == 1 and 0.49 < c[1] < 0.52 and c[2] == 0
            else "velocity_temperature_load"
            if c == (0.0, 1.0, 0.0)
            else None
        )
        if label is None:
            continue
        outlines = [
            o
            for o in drawings
            if o["type"] == "s"
            and o["color"] == (0.0, 0.0, 0.0)
            and all(abs(x - y) < 0.001 for x, y in zip(o["rect"], r, strict=True))
        ]
        if len(outlines) != 1 or outlines[0]["width"] != 0.5:
            raise ValueError("Gao Fig7 outline cross-check failed")
        candidates.append((r.x0, label, r.height / plot.height))
    candidates.sort()
    expected = [v[0] for v in TABLE] * 2
    if [x[1] for x in candidates] != expected:
        raise ValueError("Gao Fig7 six bar identity differs")
    out = []
    for i, (_, label, display) in enumerate(candidates):
        metric = "rmse_ratio" if i < 3 else "rmspe_ratio"
        ref = rows[i % 3][metric]
        # 0.5pt outline plus same plot-axis endpoint uncertainty, normalized.
        guard = 1.0 / plot.height
        out.append(
            dict(
                metric=metric,
                model=label,
                display_ratio=display,
                table_normalized_ratio=ref,
                abs_difference=abs(display - ref),
                geometric_guard=guard,
                compatible=abs(display - ref) <= guard,
            )
        )
    return out


def operating_point():
    for p, h in PINS.items():
        if sha((ROOT / p).read_bytes()) != h:
            raise ValueError("Gao native source-bound model implementation differs")
    n = load("gao").step(gao_features(80, 15, 450), {})["outputs"]["friction_norm"]
    with localcontext() as ctx:
        ctx.prec = 40
        d = Decimal
        v, t, load_torque = map(d, ("80", "15", "450"))
        ref = (
            d("58.47")
            + (d("322.6") - d("1.374") * t) * (1 - (-v / (d("12.32") + d("3.125") * t)).exp())
            + (d(".114") + d(".02908") * (-v / d("2.585")).exp()) * load_torque
        )
        eff = load_torque / (load_torque + ref)
    if abs(n - float(ref)) > 1e-10 or not 333.5 <= n < 334.5:
        raise ValueError("Gao reported operating-point friction differs")
    return dict(
        source_speed_deg_s=80,
        source_temperature_c=15,
        source_load_permille=450,
        source_friction_rounded_permille=334,
        source_efficiency_less_than_percent=58,
        native_friction_permille=n,
        decimal_reference_permille=float(ref),
        native_reference_gap=abs(n - float(ref)),
        conditional_efficiency_percent=float(100 * eff),
        efficiency_scope="steady useful load/(load+friction), same output-side torque scale",
    )


def audit(path):
    raw = source(path)
    r = table_audit()
    r["fig7"] = bars(raw, r["table3"])
    r["source_condition"] = operating_point()
    return dict(
        paper_doi=DOI,
        source_pdf_sha256=PDF_SHA,
        source_pages=6,
        source_raw_data_rows=0,
        full_paper_acceptance=False,
        hardware_acceptance=False,
        author_model_statistics_recomputed_from_raw=False,
        **r,
    )


def canonical(r):
    return (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def publish(path, raw, verify_only=False):
    """Bind output to an existing unlinked parent and never replace files."""
    p = Path(path).absolute()
    if not p.parent.is_dir() or p.parent.resolve() != p.parent or p.is_symlink():
        raise ValueError("Gao output requires an unlinked existing parent/file")
    if verify_only:
        if not p.is_file() or p.stat().st_size != len(raw) or p.read_bytes() != raw:
            raise ValueError("Gao source metric aggregate differs")
        return
    if p.exists():
        raise ValueError("Gao output already exists")
    # Publish a complete same-filesystem result without any overwrite, even if
    # another process creates the target after the initial existence check.
    fd, name = tempfile.mkstemp(dir=p.parent, prefix=".gao-metric-", suffix=".tmp")
    tmp = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(tmp, p)
    finally:
        tmp.unlink()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", required=True)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    b = canonical(audit(a.source_pdf))
    publish(a.out, b, a.verify_only)


if __name__ == "__main__":
    main()
