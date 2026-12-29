"""Gier Eq13 validated author frozen-row evidence; no dynamic or hardware admission.

Supply the exact local PDF and official supplement ZIP. The historical base in
result.json is the original audited 10e2 evidence identity, not the executing
checkout's commit. Runtime pinned native files and exact output bytes are checked
independently; a different-byte replay requires a new reviewed version.
Requires a trusted interpreter, clean reviewed checkout and private inputs/
output parent without malicious cache or concurrent modification. Fixed source
hashes verify file identity, not a hostile-host attestation.
"""

import argparse
import csv
import hashlib
import inspect
import io
import json
import tempfile
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np

from benchmarks import gierczynski_identification as g
from oeal import algorithm_model, paper_pipeline, paper_source
from oeal.algorithm_model import compile_model
from oeal.paper_source import ingest_source

BASE = "10e2db0705b5af226f26696a48d869e9d37ab7fa"
PDF_SHA = "4b31229e5f03aeffc8551ce7b7360a96d178d5d27f0b487a94e32a8aed7e2763"
PINNED = {
    "benchmarks/gierczynski_identification.py": (
        "df779cc3cf1e4fe349735a1facf8c89b80ce2ee8c680f99dba62981d41702faf"
    ),
    "examples/paper/gierczynski_identification.md": (
        "48ccde2c94957db0d6d51832ef59d59adcc7fc5aefcf00be0f44d2352b88682e"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": (
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078"
    ),
    "src/oeal/paper_pipeline.py": (
        "4e517c93a3de18e58a0d8cc53195eaa4ccc6805dbb43c35316697e168a0bb40f"
    ),
}


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


REPO = Path(__file__).resolve().parents[1]
PDF_SIZE = 3863038
SUPPLEMENT_SIZE = 1506741
SUPPLEMENT_SHA = "5eb81626c8d7eb80063eaa0421496d849a9c4ad49902457a7e28d9686c5c9649"
NOTE_SHA = "50863424ecbbe966ba8912042c8941b6b7039c90a5305b0d90862225792a26ea"
SEALED_OUTPUTS = {
    "result.json": "a5d75a3bbe053aa600bfa22bfc6afcdeeb921e7532bd086d539abf9128f5f7b2",
    "derived-errors.csv": "bc7f6e1f1c273fc4b66d94a17cd90a52824985c10255de88aff139bd0fe6e532",
}


def verify_inputs(pdf, archive):
    if not __debug__:
        raise RuntimeError("Gier Eq13 replay requires assertions enabled")
    if pdf.is_symlink() or not pdf.is_file():
        raise ValueError("Gier source PDF must be a regular non-symlink file")
    if archive.is_symlink() or not archive.is_file():
        raise ValueError("Gier supplementary ZIP must be a regular non-symlink file")
    if pdf.stat().st_size != PDF_SIZE or digest(pdf) != PDF_SHA:
        raise ValueError("Exact Gier 6096 source PDF size or SHA-256 mismatch")
    if archive.stat().st_size != SUPPLEMENT_SIZE or digest(archive) != SUPPLEMENT_SHA:
        raise ValueError("Exact official Gier supplementary ZIP size or SHA-256 mismatch")
    if g.SUPPLEMENT_SHA256 != SUPPLEMENT_SHA:
        raise ValueError("Native supplement contract differs")
    for name, h in PINNED.items():
        if digest(REPO / name) != h:
            raise ValueError(f"OEAL source pin mismatch: {name}")
    bindings = (
        (g, "benchmarks/gierczynski_identification.py"),
        (algorithm_model, "src/oeal/algorithm_model.py"),
        (paper_source, "src/oeal/paper_source.py"),
        (paper_pipeline, "src/oeal/paper_pipeline.py"),
    )
    for module, name in bindings:
        if Path(inspect.getfile(module)).resolve() != (REPO / name).resolve():
            raise ValueError(f"Imported OEAL module not from pinned checkout: {name}")
    if digest(Path(__file__).with_name("gier_eq13_transcription.md")) != NOTE_SHA:
        raise ValueError("Eq13 transcription pin mismatch")


def verify_output(out):
    if (
        not out.is_dir()
        or out.is_symlink()
        or {p.name for p in out.iterdir()} != set(SEALED_OUTPUTS)
        or any(not p.is_file() or p.is_symlink() for p in out.iterdir())
    ):
        raise ValueError("Missing or unexpected Gier Eq13 evidence files")
    for name, expected in SEALED_OUTPUTS.items():
        if digest(out / name) != expected:
            raise ValueError(f"Historical sealed Gier Eq13 output mismatch: {name}")


def _render(pdf, archive, out):
    # The verified original archived numerical script is retained below.
    import openpyxl

    out.mkdir(parents=True, exist_ok=False)
    rows, wbsha = g.observations(archive)
    # Separate workbook parser, shared formulas expanded, all 2084 x15 numeric cells compared.
    counts = Counter()
    max_cell = 0.0
    nc = 0
    expected_headers = [
        "id",
        "iq",
        "ud",
        "uq",
        "omega_el",
        "ud1",
        "ud2",
        "R1",
        "R2",
        "R",
        "PsiD",
        "PsiQ",
        "trq calc",
        "T_mes",
        "T_mes_K",
    ]
    expected_units = [
        "[A]",
        "[A]",
        "[V]",
        "[V]",
        "[rad/sec]",
        "[V]",
        "[V]",
        "[Ohm]",
        "[Ohm]",
        "[Ohm]",
        "[Vs]",
        "[Vs]",
        "[Nm]",
        "[Nm]",
        "[Nm]",
    ]
    with zipfile.ZipFile(archive) as z:
        for q in range(1, 5):
            blob = z.read(f"SupplementaryMaterials/Results_Q{q}.xlsx")
            ws = openpyxl.load_workbook(io.BytesIO(blob), data_only=False).worksheets[0]
            ds = openpyxl.load_workbook(io.BytesIO(blob), data_only=True).worksheets[0]
            assert ws.title == ds.title == "Arkusz1"
            assert [ws.cell(5, c).value for c in range(2, 17)] == expected_headers
            assert [ws.cell(6, c).value for c in range(2, 17)] == expected_units
            obs = {n: d for Q, n, d in rows if Q == q}
            allowed = {
                n
                for n in range(1, ds.max_row + 1)
                if all(isinstance(ds.cell(n, c).value, (int, float)) for c in range(2, 17))
            }
            assert set(obs) == allowed and len(obs) == 521
            for n, d in obs.items():
                for c, key in zip(range(2, 17), g.COLS, strict=True):
                    max_cell = max(max_cell, abs(float(ds.cell(n, c).value) - d[key]))
                    nc += 1
                formulas = {
                    "I": f"=ABS(G{n}/100)",
                    "J": f"=ABS(H{n}/100)",
                    "K": f"=(I{n}+J{n})/2",
                    "L": f"=(E{n}-K{n}*C{n})/F{n}",
                    "M": f"=-(D{n}-K{n}*B{n})/F{n}",
                    "N": f"=3/2*4*(L{n}*C{n}-M{n}*B{n})",
                    "P": f"=-O{n}",
                }
                for c, expected in formulas.items():
                    f = str(ws[f"{c}{n}"].value).replace(" ", "").upper()
                    if c == "K" and f == f"=AVERAGE(I{n}:J{n})":
                        counts[f"Q{q}_K_AVERAGE"] += 1
                    else:
                        assert f == expected.upper(), (q, n, c, f)
                        counts[f"Q{q}_{c}_arithmetic"] += 1
    assert max_cell == 0 and nc == 2084 * 15
    # Compile Eq13 independent reviewed transcription; bind R to unchanged native Eq7/4 model.
    note = Path(__file__).with_name("gier_eq13_transcription.md")
    src13 = ingest_source(note, citation=g.DOI, source_kind="transcription")
    text = src13["pages"][0]["text"]
    eqs = []
    for prefix, name, expr in [
        ("Before effective resistance:", "R_before", "ud_before/id_cal"),
        ("After effective resistance:", "R_after", "ud_after/id_cal"),
        ("Two-sided resistance:", "R_mean", "(R_before+R_after)/2"),
    ]:
        line = next(v for v in text.splitlines() if v.startswith(prefix))
        start = text.index(line)
        eqs.append(
            dict(
                name=name,
                unit="V/A",
                expr=expr,
                anchor=dict(
                    page=1,
                    start=start,
                    end=start + len(line),
                    sha256=hashlib.sha256(line.encode()).hexdigest(),
                ),
            )
        )
    spec = dict(
        schema="oeal.algorithm-spec/1",
        id="gier-static-eq13",
        source_sha256=src13["source_sha256"],
        period_s=1,
        assumptions=["Static row index, nominal -100 A at zero q."],
        inputs={"ud_before": "V", "ud_after": "V"},
        parameters={"id_cal": {"unit": "A", "value": -100.0}},
        states={},
        equations=eqs,
        outputs={e["name"]: e["name"] for e in eqs},
        updates={},
    )
    m13 = compile_model(spec, src13)
    src = g.ingest_source(g.SOURCE, citation=g.DOI, source_kind="transcription")
    m = compile_model(g.specification(src), src)
    modes = [
        "two_sided",
        "before_only",
        "after_only",
        "table_73mohm",
        "winding_43p6mohm",
        "retrospective_all_row_mean",
    ]
    retrospective = float(np.mean([d["R"] for _, _, d in rows]))
    resid = Counter()
    group = {q: [] for q in range(1, 5)}
    derived = []
    drift = []
    flux_deltas = {n: [] for n in modes}
    max_gap = 0.0
    for q, n, d in rows:
        r = m13.step({"ud_before": d["ud1"], "ud_after": d["ud2"]})["outputs"]
        a = -d["ud1"] / 100.0
        b = -d["ud2"] / 100.0
        mean = (a + b) / 2
        assert d["ud1"] < 0 and d["ud2"] < 0
        for key, orig, reference in [
            ("R_before", "r1", a),
            ("R_after", "r2", b),
            ("R_mean", "R", mean),
        ]:
            resid[key + "_cache_ohm"] = max(resid[key + "_cache_ohm"], abs(r[key] - d[orig]))
            resid[key + "_independent_ohm"] = max(
                resid[key + "_independent_ohm"], abs(r[key] - reference)
            )
        resid["torque_sign_correction_nm"] = max(
            resid["torque_sign_correction_nm"], abs(d["corrected_torque"] + d["measured_torque"])
        )
        rr = [r["R_mean"], r["R_before"], r["R_after"], 0.073, 0.0436, retrospective]
        err = []
        phi = []
        tor = []
        sensitivity = -6 * (d["id"] ** 2 + d["iq"] ** 2) / d["omega"]
        for k, R in enumerate(rr):
            u = {name: d[name] for name in ("id", "iq", "ud", "uq", "omega")}
            u["R"] = R
            v = m.step(u)["outputs"]
            fd = (d["uq"] - R * d["iq"]) / d["omega"]
            fq = (R * d["id"] - d["ud"]) / d["omega"]
            power_t = (
                6
                * (d["ud"] * d["id"] + d["uq"] * d["iq"] - R * (d["id"] ** 2 + d["iq"] ** 2))
                / d["omega"]
            )
            resid["independent_flux_wb"] = max(
                resid["independent_flux_wb"], abs(fd - v["dflux"]), abs(fq - v["qflux"])
            )
            resid["independent_power_torque_nm"] = max(
                resid["independent_power_torque_nm"], abs(power_t - v["torque"])
            )
            err.append(v["torque"] - d["corrected_torque"])
            phi.append([v["dflux"], v["qflux"]])
            tor.append(v["torque"])
            if k == 0:
                for field in ["dflux", "qflux", "torque"]:
                    resid[field + "_cached"] = max(
                        resid[field + "_cached"], abs(v[field] - d[field])
                    )
        for k, mode in enumerate(modes):
            flux_deltas[mode].append([phi[k][0] - phi[0][0], phi[k][1] - phi[0][1]])
            max_gap = max(max_gap, abs(tor[k] - tor[0] - sensitivity * (rr[k] - rr[0])))
        group[q].append(err)
        drift.append((b - a) * 1000)
        derived.append(
            [
                q,
                n,
                (b - a) * 1000,
                abs(sensitivity) / 1000,
                *err,
                *[tor[k] - tor[0] for k in range(1, 6)],
                *[phi[k][0] - phi[0][0] for k in range(1, 6)],
                *[phi[k][1] - phi[0][1] for k in range(1, 6)],
            ]
        )
    assert max(resid.values()) < 1e-10 and max_gap < 1e-10

    def stats(values):
        a = np.asarray(values)
        return dict(
            rms=float(np.sqrt(np.mean(a * a))),
            mean=float(np.mean(a)),
            mae=float(np.mean(abs(a))),
            max_abs=float(max(abs(a))),
            min=float(min(a)),
            max=float(max(a)),
        )

    groups = {}
    for q in range(5):
        a = np.asarray(group[q] if q else [e for q1 in range(1, 5) for e in group[q1]])
        groups[str(q)] = {
            "rows": len(a),
            "mode": {k: stats(a[:, i]) for i, k in enumerate(modes)},
            "two_sided_better_abs_rows": {
                k: int(np.sum(abs(a[:, 0]) < abs(a[:, i]))) for i, k in enumerate(modes[1:], 1)
            },
            "two_sided_worse_abs_rows": {
                k: int(np.sum(abs(a[:, 0]) > abs(a[:, i]))) for i, k in enumerate(modes[1:], 1)
            },
            "two_sided_above_2p5_percent_rated_rows": int(np.sum(abs(a[:, 0]) > 0.025 * 163)),
        }
    with (out / "derived-errors.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            ["quadrant", "sheet_row", "post_minus_pre_mohm", "abs_sensitivity_nm_per_mohm"]
            + [f"torque_error_{k}_nm" for k in modes]
            + [f"torque_delta_{k}_nm" for k in modes[1:]]
            + [f"dflux_delta_{k}_wb" for k in modes[1:]]
            + [f"qflux_delta_{k}_wb" for k in modes[1:]]
        )
        w.writerows(derived)
    summary = dict(
        schema="oeal.gier.eq13-static-resistance-audit/1",
        base=BASE,
        source_pdf_sha=PDF_SHA,
        supplement_sha=digest(archive),
        workbook_sha=wbsha,
        pinned_sources=PINNED,
        eq13_transcription_sha=src13["source_sha256"],
        existing_eq7_transcription_sha=src["source_sha256"],
        rows=len(rows),
        formula_counts=dict(counts),
        independent_numeric_cells=nc,
        independent_raw_reader_max=max_cell,
        compiled_eq13_rows=len(rows),
        compiled_eq7_to_4_rows=len(rows) * len(modes),
        max_residuals=dict(resid),
        max_linear_sensitivity_residual_nm=max_gap,
        groups=groups,
        post_minus_pre_mohm=stats(drift),
        post_not_above_pre_count=sum(x <= 0 for x in drift),
        retrospective_mean_ohm=retrospective,
        mode_notes={
            "table_73mohm": "source equivalent path nominal",
            "winding_43p6mohm": "source motor winding-only inappropriate negative comparator",
            "retrospective_all_row_mean": "descriptive full-data lookahead; no predictive holdout",
        },
        contrast_flux_rms_wb={
            k: float(np.sqrt(np.mean(np.sum(np.asarray(v) ** 2, axis=1))))
            for k, v in flux_deltas.items()
        },
        derived_csv_sha=digest(out / "derived-errors.csv"),
        scope=(
            "Independent frozen author row chain; nominal calibration current "
            "not measured average; "
            "no raw dynamic voltage/speed/current time-series, no true independently measured "
            "path R, "
            "no direct flux truth."
        ),
        scientific_acceptance="not_evaluated",
        hardware_acceptance="not_evaluated",
    )
    (out / "result.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(
        json.dumps(
            {
                k: v
                for k, v in summary.items()
                if k not in ["groups", "pinned_sources", "workbook_sha", "formula_counts"]
            },
            indent=2,
        )
    )
    print(json.dumps(groups["0"], indent=2))

    return summary


def run(pdf, archive, out, *, verify_only=False):
    verify_inputs(pdf, archive)
    if verify_only:
        verify_output(out)
        with tempfile.TemporaryDirectory(prefix="oeal-gier-eq13-verify-") as tmp:
            fresh = Path(tmp) / "fresh"
            _render(pdf, archive, fresh)
            verify_output(fresh)
            for name in SEALED_OUTPUTS:
                if digest(fresh / name) != digest(out / name):
                    raise ValueError(f"Gier Eq13 replay differs: {name}")
    else:
        if out.exists() or out.is_symlink():
            raise FileExistsError(f"Output directory must be fresh: {out}")
        # Stage on the same filesystem as the final path. A failed render or
        # exact-hash check leaves no final evidence directory (the temporary
        # stage is removed). This assumes a private parent and no hostile race.
        out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".oeal-gier-eq13-stage-", dir=out.parent) as tmp:
            fresh = Path(tmp) / "fresh"
            _render(pdf, archive, fresh)
            verify_output(fresh)
            if out.exists() or out.is_symlink():
                raise FileExistsError(f"Output directory must remain fresh: {out}")
            fresh.rename(out)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", required=True, type=Path)
    parser.add_argument("--supplement", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        return run(args.source_pdf, args.supplement, args.output_dir, verify_only=args.verify_only)
    except (OSError, ValueError, RuntimeError, ImportError, AssertionError) as exc:
        parser.error(str(exc) or "Gier Eq13 data contract assertion failed")


if __name__ == "__main__":
    raise SystemExit(main())
