"""Three bounded checks. Each thermal DOI projects the same generated CSVs."""

import csv
import io
import platform
from importlib import import_module
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np

from benchmarks.paper_inventory import FIXTURES, ROUND, inventory
from experiments import track_f_checkout as checkout
from experiments.track_f.audit import ROOT, bound_inputs, check_checkout, numeric_csv, sha
from experiments.track_f_supplement import recheck, view
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_metadata import normalize_doi
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json
from oeal.studies import signal_unit, stream

HERE = Path(__file__).resolve().parent
ARCHIVE_HASH = "b4d4d7737c288a52e0b613c35ce4f2035924b34cec27904c85eb96c05e1ac2ae"
VERIFIERS = {"yan": recheck.magnetic, "thermal": recheck.thermal, "wrobel": recheck.observer}
LIMITS = dict(evidence_level="model_simulated", scientific_acceptance="not_evaluated",
              closed_loop_admission="blocked", registered_study=False, paper_reproduced=False,
              author_data_used=False, trained_weights_used=False)


def catalogue(doi=None):
    if sha(HERE/"archive.json") != ARCHIVE_HASH:
        raise ValueError("historical reference changed")
    archive = read_json(HERE/"archive.json")
    scope = read_json(HERE/"scope.json")
    rows = {r["doi"]: r for r in inventory()[0] if r["group"] == "F" and r["in_fixed_24"]}
    if set(rows) != set(archive["by_doi"]) or len(scope) != 4:
        raise ValueError("unexpected Track F roster")
    for key, info in scope.items():
        d = info["doi"]
        profile, _, _ = bound_inputs(key)
        if (archive["by_doi"][d]["key"] != key or profile["doi"] != d
                or rows[d]["scientific_acceptance"] != LIMITS["scientific_acceptance"]
                or info["study"] != ("thermal" if key == "sheng" else key)
                or not info["missing"] or info["sources"][0] != profile["public_text"]
                or info["data_audit"]["exact_raw_bytes_verified"] is not False
                or info["data_audit"]["exact_data_license_verified"] is not False):
            raise ValueError("unbound supplement")
        info["inventory"] = {k: rows[d][k] for k in ("lookup", "command", "evidence", "scope")}
        info["source_sha256"] = profile["source_sha256"]
        info["component_input_sha256"] = profile["input_sha256"]
    if doi is not None:
        scope = {k: v for k, v in scope.items() if v["doi"] == normalize_doi(doi)}
        if not scope:
            raise ValueError("DOI outside Track F")
    return scope, archive


def _provenance(receipt, scope):
    paths = [ROOT/ROUND, ROOT/"benchmarks/paper_inventory.py", *FIXTURES,
             *HERE.glob("*.py"), HERE/"scope.json", HERE/"archive.json",
             *(ROOT/p for p in checkout.SOURCES)]
    return {"checkout": receipt, "code": {p.relative_to(ROOT).as_posix(): sha(p)
                                          for p in sorted(paths)},
            "python": platform.python_version(), "numpy": version("numpy"),
            "scipy": version("scipy") if any(k != "yan" for k in scope) else None,
            "dois": [v["doi"] for v in scope.values()]}


def _read_group(root, name, archive, report):
    """Hash the raw stream once. The ledger stores descriptors and points to the local CSV."""
    if report["native_reference_commit"] != archive["source_commit"]:
        raise ValueError("wrong reference revision")
    tables, descriptors = {}, {}
    for path, ref in archive["csv"].items():
        if not path.startswith(name+"/"):
            continue
        raw = root/"data"/path
        cols, values = numeric_csv(raw)
        units = report["units"] if name == "yan" else report["units"][raw.name]
        if (len(values) != ref["rows"] or cols != list(units)
                or document_hash(list(units.items())) != ref["columns_units_sha256"]):
            raise ValueError("CSV schema, units or length changed")
        tables[raw.name] = cols, values
        # Custom units (p.u., H and A/s) stay in the complete recorded stream.
        si = []
        for col in cols:
            try:
                if signal_unit(col) == units[col]:
                    si.append(col)
            except ValueError:
                continue
        clock = report["time_semantics"]
        projection = stream(si, values[:, [cols.index(c) for c in si]], clock)
        digest = sha(raw)
        descriptors[raw.name] = {
            "origin": "data/"+path, "columns": cols, "units": list(units.values()),
            "sample_semantics": clock, "sample_count": len(values), "sha256": digest,
            "samples_sha256": document_hash(values.tolist()), "si_columns": si,
            "si_sha256": document_hash(projection), "historical_sha256": ref["sha256"],
            "historical_bytes_match": digest == ref["sha256"],
        }
    if not report["checks"] or not all(x is True for x in report["checks"].values()):
        raise ValueError("model checks failed")
    audit = VERIFIERS[name](tables, report)
    _write_json(root/"data"/name/"report.json", report)
    return report, descriptors, audit, tables


def _paper(root, key, info, group, provenance, archive):
    report, streams, checks, tables = group
    doi, name, primary = info["doi"], info["study"], info["primary"]
    case = report["papers"][doi] if name == "thermal" else report
    if (case.get("doi", doi) != doi or case.get("operator") != info.get("operator")
            or any(case[k] != LIMITS[k] for k in ("closed_loop_admission", "paper_reproduced",
                                                  "scientific_acceptance"))):
        raise ValueError("paper scope changed")
    path = "data/"+name+"/report.json"
    record = {
        "schema": "oeal.track-f-supplement/1", "key": key, "doi": doi, **LIMITS,
        "base_commit": provenance["checkout"]["evidence_base"], "profile": info,
        "provenance_sha256": document_hash(provenance), "component_checks_passed": True,
        "raw_sha256": document_hash(streams), "streams": streams, "csv_recheck": checks,
        "report": path, "report_sha256": sha(root/path), "scope": info["boundary"],
        "data_audit": info["data_audit"], "missing": info["missing"],
        "sample_count": streams[primary]["sample_count"], "native_csv": streams[primary]["origin"],
        "native_trace_sha256": streams[primary]["sha256"], "reference": archive["by_doi"][doi],
        "reference_archive_sha256": archive["native_archive_sha256"],
        "supplement_archive_sha256": archive["archive_sha256"],
    }
    ledger = root/"ledger"
    digest = record_ledger_object(ledger, record)
    graph = view.project(ledger, record)
    result = {k: v for k, v in record.items() if k not in {"profile", "streams"}}
    result.update(ledger_object_sha256=digest, ledger="ledger/"+digest+".json",
                  html=key+"/index.html", result=key+"/result.json", view=key+"/view.json")
    (root/key).mkdir()
    _write_json(root/result["result"], result)
    _write_json(root/result["view"], graph)
    page = view.detail(result, info, report, streams, tables)
    (root/result["html"]).write_bytes(page.encode())
    return result


def _files(root):
    files = {}
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            raise ValueError("link in supplement")
        if not p.is_dir() and p != root/"manifest.json":
            files[p.relative_to(root).as_posix()] = sha(p)
    return files


def _generate(root, scope, archive, receipt):
    root.mkdir(parents=True, exist_ok=False)
    (root/"ledger").mkdir()
    provenance = _provenance(receipt, scope)
    _write_json(root/"provenance.json", provenance)
    groups, by_doi = {}, {}
    for key, info in scope.items():
        name = info["study"]
        if name not in groups:
            model = import_module(f"experiments.track_f_supplement.{name}")
            report = model.run(root/"data"/name)
            groups[name] = _read_group(root, name, archive, report)
        by_doi[info["doi"]] = _paper(root, key, info, groups[name], provenance, archive)
    index = {"schema": "oeal.track-f-supplement-index/1", "by_doi": by_doi,
             "base_commit": receipt["evidence_base"], "actual_head": receipt["actual_head"],
             "archive": archive["library_file"], "archive_sha256": archive["archive_sha256"]}
    _write_json(root/"index.json", index)
    (root/"index.html").write_bytes(view.index(index, scope).encode())
    _write_json(root/"manifest.json", _files(root))
    return index


def replay(root, doi=None, *, verify=False):
    if (Path.cwd().resolve() != ROOT or root.is_symlink()
            or any(root.resolve().is_relative_to(ROOT/p) for p in ("experiments", "src"))):
        raise ValueError("run from OEAL root with a separate output directory")
    receipt = check_checkout()
    if not receipt["synthetic_benchmark"]:
        raise ValueError("supplement needs the reviewed synthetic benchmark")
    scope, archive = catalogue(doi)
    if any(k != "yan" for k in scope):
        from importlib.util import find_spec

        if find_spec("scipy") is None:
            raise ValueError("thermal and observer probes require the optional SciPy package")
    if not verify:
        return _generate(root, scope, archive, receipt)
    files = _files(root)
    if files != read_json(root/"manifest.json"):
        raise ValueError("changed evidence inventory")
    recorded = read_json(root/"provenance.json")["checkout"]
    owner = checkout.producer(receipt, recorded["actual_head"])
    # Only these small probes run. No four-paper baseline or follow-up run is invoked.
    with TemporaryDirectory() as folder:
        other = Path(folder)/"fresh"
        index = _generate(other, scope, archive, owner)
        if files != _files(other) or sha(root/"manifest.json") != sha(other/"manifest.json"):
            raise ValueError("supplement differs from source-bound replay")
    return index


def compare(root, archive_path):
    """Read an optional previously delivered Library ZIP without extracting its contents."""
    archive = read_json(HERE/"archive.json")
    if sha(HERE/"archive.json") != ARCHIVE_HASH or sha(archive_path) != archive["archive_sha256"]:
        raise ValueError("wrong Library archive")
    result = {}
    with ZipFile(archive_path) as bundle:
        for path, ref in archive["csv"].items():
            local = root/"data"/path
            if not local.exists():
                continue
            group, filename = path.split("/")
            rows = csv.reader(io.StringIO(
                bundle.read(f"supplement/{group}/results/{filename}").decode()
            ))
            names, values = numeric_csv(local)
            if next(rows) != names:
                raise ValueError("reference columns changed")
            prior = np.asarray(list(rows), dtype=float)
            if values.shape != prior.shape or not np.isfinite(prior).all():
                raise ValueError("reference shape changed")
            discrete = {"fused", "delayed", "tick", "candidates", "applied_pu", "second_pu",
                        "first_pu", "observer_pu", "time_s", "next_time_s", "alpha"}
            for j, col in enumerate(names):
                if col in discrete and not np.array_equal(values[:, j], prior[:, j]):
                    raise ValueError("discrete decision or epoch changed")
            delta = float(np.max(abs(values-prior)))
            if delta > 1e-8:
                raise ValueError("reference numeric discrepancy")
            result[path] = {"byte_identical": sha(local) == ref["sha256"],
                            "rows": len(values), "max_abs_in_recorded_units": delta}
    if not result or len(result) != len(list(root.rglob("*.csv"))):
        raise ValueError("missing or unexpected CSV")
    return result
