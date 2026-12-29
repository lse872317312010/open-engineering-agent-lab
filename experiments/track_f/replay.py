"""Run the four independent Track F probes in a new directory, or verify saved evidence."""

import argparse
import json
import platform
import sys
from importlib.metadata import version
from pathlib import Path

from experiments import track_f_checkout as checkout
from experiments.track_f.audit import (
    BASE,
    HERE,
    ROOT,
    THEOREMS,
    bound_inputs,
    check_checkout,
    inspect_trace,
    lean_audit,
    numeric_csv,
    sha,
    verify_lean,
)
from experiments.track_f.sheng import model as sheng
from experiments.track_f.thermal import model as thermal
from experiments.track_f.view import project
from experiments.track_f.wrobel import model as wrobel
from experiments.track_f.yan import model as yan
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json, write_manifest
from oeal.paper_source import read_json, verify_source
from oeal.studies import stream

MODELS = {"wrobel": wrobel, "yan": yan, "thermal": thermal, "sheng": sheng}


def _code(archived=False):
    base = [ROOT / "LICENSE", ROOT / "reports/p6-dashboard.html",
            *(ROOT / "src/oeal").rglob("*.py"),
            *(ROOT / "src/oeal/schemas").glob("*.json")]
    adapter = [f for f in HERE.rglob("*")
               if f.suffix in {".py", ".lean", ".html", ".json", ".txt", ".md"}]
    code = {f.relative_to(ROOT).as_posix(): sha(f) for f in sorted(base + adapter)}
    if archived:
        receipt = check_checkout()
        if receipt["changed_dispatch"]:
            raise ValueError("verify historical dispatchers at the reviewed pin")
        for name in receipt["added_modules"]:
            del code[name]  # The runtime receipt retains their actual hashes.
        original = checkout.frozen_adapter(HERE)
        for name in checkout.HISTORICAL:
            code["experiments/track_f/"+name] = original[name]
    else:
        code["experiments/track_f_checkout.py"] = sha(Path(checkout.__file__))
    return code


def _files(directory, excluded=()):
    return {p.name: sha(p) for p in sorted(directory.iterdir()) if p.name not in excluded}


def _streams(key, out, report, cols, rows):
    # Keep non-SI fields and static sweep coordinates honest. They do not form
    # a registered IR 0.2 simulation. Also export a genuine studies.stream subset.
    semantics = report["time_semantics"]
    full = dict(columns=cols, units=[report["units"][c] for c in cols], samples=rows.tolist(),
                sample_semantics=semantics, origin="trace.csv")
    origin = "trace.csv"
    if key == "wrobel":
        origin = "test1_plant.csv"
        cols, rows = numeric_csv(out / origin)
        fields = ["time_s", "theta1_rad", "omega1_rad_s", "theta2_rad", "omega2_rad_s"]
        semantics = "Independent native free response with endpoint. No feedback."
    elif key == "yan":
        fields = ["phase_peak_a", "id_a", "iq_a", "torque_nm", "equation17_nm"]
    else:
        fields = [c for c in cols if report["units"][c] in {"s", "degC", "W"}]
    si = stream(fields, rows[:, [cols.index(c) for c in fields]], semantics)
    return {"primary": full, "native_si": si | {"origin": origin}}


def _summary(record, digest):
    summary = {k: v for k, v in record.items() if k not in {"streams", "inputs", "profile"}}
    return summary | {
        "ledger_object_sha256": digest, "trace_sha256": record["files"]["trace.csv"],
        "sample_count": len(record["streams"]["primary"]["samples"]),
        "source_sha256": record["profile"]["source_sha256"],
        "input_sha256": record["profile"]["input_sha256"],
        "public_text": record["profile"]["public_text"],
        "disposition": record["profile"]["disposition"],
    }


def run_one(key, root, provenance):
    profile, manifest, inputs = bound_inputs(key)
    out = root / key
    out.mkdir()
    write_manifest(out / "source.json", manifest)
    report = MODELS[key].run(inputs, out)
    if document_hash(inputs) != document_hash(read_json(HERE / key / "input.json")):
        raise ValueError("mutated inputs")
    cols, rows, audit = inspect_trace(key, out / "trace.csv", profile, inputs, report)
    checks = report["checks"]
    if not checks or any(type(flag) is not bool for flag in checks.values()):
        raise ValueError("missing or ambiguous component checks")
    streams = _streams(key, out, report, cols, rows)
    record = {
        "schema": "oeal.track-f-component/1", "key": key, "doi": profile["doi"],
        "base_commit": BASE, "profile": profile, "inputs": inputs,
        "provenance_sha256": document_hash(provenance),
        "source_manifest_sha256": document_hash(manifest),
        "files": _files(out), "raw_sha256": document_hash(streams), "streams": streams,
        "evidence_level": "model_simulated", "scientific_acceptance": "not_evaluated",
        "closed_loop_admission": "blocked", "registered_study": False,
        "implementation": report, "csv_recheck": audit,
        "component_checks_passed": all(checks.values()),
        "lean_status": provenance["lean"]["status"],
        "lean_theorems": (["TrackF."+t for t in THEOREMS[key]]
                          if provenance["lean"]["status"] == "checked" else []),
    }
    ledger = root / "ledger"
    digest = record_ledger_object(ledger, record)
    _write_json(out / "view.json", project(ledger, record))
    result = _summary(record, digest)
    _write_json(out / "result.json", result)
    return result


def verify_one(root, key, provenance):
    out = root / key
    profile, source, inputs = bound_inputs(key)
    verified = verify_source(read_json(out / "source.json"), HERE / key / "source.md")
    result = read_json(out / "result.json")
    digest = result["ledger_object_sha256"]
    if not isinstance(digest, str) or len(digest) != 64 or set(digest) - set("0123456789abcdef"):
        raise ValueError("invalid ledger digest")
    ledger = root / "ledger"
    record = read_json(ledger / f"{digest}.json")
    if record_ledger_object(ledger, record, verify_existing=True) != digest:
        raise ValueError("wrong ledger binding")
    checked = provenance["lean"]["status"] == "checked"
    theorems = ["TrackF."+t for t in THEOREMS[key]] if checked else []
    checks = record["implementation"]["checks"]
    if (record["lean_status"] != provenance["lean"]["status"]
            or record["lean_theorems"] != theorems or not checks
            or any(type(flag) is not bool for flag in checks.values())
            or record["component_checks_passed"] is not all(checks.values())
            or record["evidence_level"] != "model_simulated"
            or record["schema"] != "oeal.track-f-component/1"):
        raise ValueError("inconsistent evidence level, checks or proof scope")
    if (source != verified or document_hash(source) != record["source_manifest_sha256"]
            or record["profile"] != profile or record["inputs"] != inputs
            or record["provenance_sha256"] != document_hash(provenance)
            or record["base_commit"] != BASE or record["doi"] != profile["doi"]
            or record["key"] != key or record["scientific_acceptance"] != "not_evaluated"
            or record["closed_loop_admission"] != "blocked" or record["registered_study"]
            or record["files"] != _files(out, {"view.json", "result.json"})):
        raise ValueError(f"{key}: modified evidence or scope")
    report = record["implementation"]
    cols, rows, audit = inspect_trace(key, out / "trace.csv", profile, inputs, report)
    streams = _streams(key, out, report, cols, rows)
    if (document_hash(streams) != record["raw_sha256"] or streams != record["streams"]
            or audit != record["csv_recheck"] or result != _summary(record, digest)
            or read_json(out / "view.json") != project(ledger, record)):
        raise ValueError(f"{key}: trace, projection or summary mismatch")
    return result


def _index(results):
    return {
        "base_commit": BASE, "scientific_acceptance": "not_evaluated",
        "by_doi": {r["doi"]: {k: r[k] for k in (
            "key", "component_checks_passed", "disposition", "lean_status",
            "sample_count", "trace_sha256", "ledger_object_sha256", "closed_loop_admission",
        )} for r in results},
    }


def replay(root: Path, keys=tuple(MODELS), *, verify=False, require_lean=False, _reference=None):
    receipt = check_checkout()
    keys = tuple(keys)
    if not keys or set(keys)-MODELS.keys() or len(set(keys)) != len(keys):
        raise ValueError("expected distinct paper keys")
    if root.resolve().is_relative_to(HERE):
        raise ValueError("keep replay output outside the experiment sources")
    ref = root if verify else _reference
    archived = ref is not None and sha(ref/"provenance.json") == checkout.ARCHIVES[BASE][1]
    saved = read_json(ref/"provenance.json") if ref is not None else {}
    origin = {} if archived else {
        "checkout": checkout.producer(receipt, saved.get("checkout", {}).get("actual_head"))
    }
    if verify:
        provenance = saved
        verify_lean(provenance["lean"])
        if (provenance["base_commit"] != BASE or provenance["code"] != _code(archived)
                or provenance.get("checkout") != origin.get("checkout")):
            raise ValueError("code changed since replay")
        if require_lean and provenance["lean"] != lean_audit(True):
            raise ValueError("Lean evidence mismatch")
        results = [verify_one(root, key, provenance) for key in keys]
        ids = {r["ledger_object_sha256"]+".json" for r in results}
        if ids != {path.name for path in (root/"ledger").iterdir()}:
            raise ValueError("unexpected ledger objects")
        if _index(results) != read_json(root / "index.json"):
            raise ValueError("inconsistent DOI index")
        return results

    provenance = {
        **origin, "base_commit": BASE, "code": _code(archived), "python": platform.python_version(),
        "packages": {pkg: version(pkg) for pkg in ("numpy", "scipy", "jsonschema")},
        "lean": lean_audit(require_lean),
    }
    root.mkdir(parents=True, exist_ok=False)
    (root / "ledger").mkdir()
    _write_json(root / "provenance.json", provenance)
    results = [run_one(key, root, provenance) for key in keys]
    _write_json(root / "index.json", _index(results))
    return replay(root, keys, verify=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--paper", choices=MODELS, help="one isolated probe, default all four")
    parser.add_argument("--verify", action="store_true", help="read back an existing replay")
    parser.add_argument("--require-lean", action="store_true", help="require Lean 4.29.0 and audit")
    args = parser.parse_args()
    print(json.dumps(check_checkout()), file=sys.stderr)
    keys = [args.paper] if args.paper else tuple(MODELS)
    batch = replay(args.output, keys, verify=args.verify, require_lean=args.require_lean)
    for record in batch:
        print(record["doi"], record["sample_count"], record["trace_sha256"], record["disposition"])
    raise SystemExit(int(not all(r["component_checks_passed"] for r in batch)))
