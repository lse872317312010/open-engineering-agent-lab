"""Run or verify four paper-specific native studies in an isolated directory."""

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.track_f import report as baseline_page
from experiments.track_f.audit import BASE, sha
from experiments.track_f.audit import HERE as BASELINE
from experiments.track_f.followup import audit, dashboard, dataset, existing, recheck
from experiments.track_f.followup.audit import KEYS
from experiments.track_f.followup.view import project
from experiments.track_f.replay import replay as baseline
from experiments.track_f_checkout import ARCHIVES
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json, write_manifest
from oeal.paper_source import read_json

SCOPE = {
    "wrobel": "Actuator replay and timestamped feasibility with generated observers. "
              "Paper MPC and fusion settings unresolved.",
    "yan": "Dynamic synthetic FOC at frozen magnetic points, separate from static MTPA. "
           "Differential magnetic map and prototype dynamics unresolved.",
    "thermal": "Native heat-balance and demo alignment. Trained inference unresolved.",
    "sheng": "One-way OEAL drive losses into a thermal and descriptor test. "
             "No learned OLTEM heads or confirmed split.",
}


def _tree(root):
    files = {}
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            raise ValueError("symlink in evidence")
        if p.is_file() and p != root/"manifest.json":
            files[p.relative_to(root).as_posix()] = sha(p)
    return files


def _proofs(required):
    with ThreadPoolExecutor(max_workers=2) as pool:
        tasks = {k: pool.submit(audit.audit_proof, k, required) for k in KEYS}
        return {k: task.result() for k, task in tasks.items()}


def _provenance(root, previous, verify, require_lean, archived):
    path = root/"provenance.json"
    fixed = {
        "schema": "oeal.track-f-native-provenance/1",
        "base_commit": BASE, "code": audit.code(archived),
        "existing": existing.attach(root, verify), "dataset": dataset.receipt(),
        "baseline_provenance_sha256": sha(root/"baseline/provenance.json"),
        "baseline_ledger_sha256": {r["key"]: r["ledger_object_sha256"] for r in previous},
    }
    if not archived:
        stored = read_json(root/"baseline/provenance.json")
        if "checkout" not in stored:
            raise ValueError("historical baseline outside a fixed archive")
        fixed["checkout"] = stored["checkout"]
    if verify:
        saved = read_json(path)
        if saved != fixed | {"lean": saved["lean"]} or set(saved["lean"]) != set(KEYS):
            raise ValueError("component provenance changed")
        for k in KEYS:
            audit.verify_proof(audit.load_profile(k)[0], saved["lean"][k])
        if require_lean and saved["lean"] != _proofs(True):
            raise ValueError("Lean replay differs")
        return saved
    p = fixed | {"lean": _proofs(require_lean)}
    _write_json(path, p)
    return p


def _evidence(key, out, provenance, previous, report):
    profile, source, inputs = audit.load_profile(key)
    if read_json(out/"source.json") != source or previous["doi"] != profile["doi"]:
        raise ValueError("upstream source binding")
    files = {p.name: sha(p) for p in sorted(out.iterdir())
             if p.name not in ("result.json", "view.json", "index.html")}
    if set(files) != {"source.json", *profile["files"]}:
        raise ValueError("extra or missing evidence files")
    streams = audit.streams(key, out, profile, report)
    checked = recheck.verify(key, out, report)
    proofs = provenance["lean"][key]
    return {
        "schema": "oeal.track-f-native/1", "key": key, "doi": profile["doi"],
        "base_commit": BASE, "public_text": profile["public_text"],
        "evidence_level": "model_simulated", "scientific_acceptance": "not_evaluated",
        "closed_loop_admission": "blocked", "registered_study": False,
        "component_checks_passed": (all(report["checks"].values()) and
                                    previous["component_checks_passed"]),
        "scope": SCOPE[key], "baseline_ledger_object_sha256": previous["ledger_object_sha256"],
        "existing_synthetic": (provenance["existing"]["by_doi"][profile["doi"]]
                               if provenance["existing"] else None),
        "provenance_sha256": document_hash(provenance), "source_sha256": profile["source_sha256"],
        "input_sha256": profile["input_sha256"], "source_manifest_sha256": document_hash(source),
        "lean_status": proofs["status"], "lean_theorems": proofs.get("theorems", []),
        "profile": profile, "inputs": inputs, "implementation": report, "csv_recheck": checked,
        "files": files, "native_trace": profile["native"]["file"],
        "native_trace_sha256": files[profile["native"]["file"]],
        "sample_count": len(streams["primary"]["samples"]),
        "native_sample_count": len(streams["native"]["samples"]),
        "raw_sha256": document_hash(streams), "streams": streams,
    }


def _one(root, provenance, previous, verify):
    key = previous["key"]
    out = root/key
    ledger = root/"ledger"
    if verify:
        result = read_json(out/"result.json")
        digest = result["ledger_object_sha256"]
        if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError("invalid ledger digest")
        saved = read_json(ledger/f"{digest}.json")
        report = saved["implementation"]
    else:
        out.mkdir()
        write_manifest(out/"source.json", audit.load_profile(key)[1])
        model = import_module(f"experiments.track_f.followup.{key}.model")
        report = model.run(out)
    record = _evidence(key, out, provenance, previous, report)
    digest = record_ledger_object(ledger, record, verify_existing=verify)
    summary = {k: v for k, v in record.items() if k not in ("inputs", "profile", "streams")}
    summary["ledger_object_sha256"] = digest
    view = project(ledger, record)
    if verify:
        if (result != summary or saved != record or read_json(out/"view.json") != view):
            raise ValueError("record, summary or view mismatch")
    else:
        _write_json(out/"result.json", summary)
        _write_json(out/"view.json", view)
    page = dashboard.detail(out, summary, view, record["streams"]["native"])
    _page(out/"index.html", page, verify)
    return summary


def _page(path, html, verify):
    if verify:
        if path.read_bytes() != html.encode("utf-8"):
            raise ValueError("rendered page changed")
    else:
        with path.open("x", newline="", encoding="utf-8") as f:
            f.write(html)


def _index(items):
    fields = ("key", "native_trace", "native_trace_sha256", "native_sample_count",
              "existing_synthetic",
              "component_checks_passed", "ledger_object_sha256", "baseline_ledger_object_sha256",
              "scope", "scientific_acceptance", "closed_loop_admission", "lean_status")
    return {
        "schema": "oeal.track-f-native-index/1", "base_commit": BASE,
        "by_doi": {r["doi"]: {k: r[k] for k in fields} | {
            "html": r["key"]+"/index.html", "result": r["key"]+"/result.json",
            "ledger": "ledger/"+r["ledger_object_sha256"]+".json",
            "native_csv": r["key"]+"/"+r["native_trace"]} for r in items},
    }


def replay(root: Path, *, verify=False, require_lean=False, _reference=None):
    if root.resolve().is_relative_to(BASELINE) or root.is_symlink():
        raise ValueError("use a separate output directory")
    audit.code()
    ref = root if verify else _reference
    archived = ref is not None and sha(ref/"manifest.json") == ARCHIVES[BASE][0]
    if verify:
        if _tree(root) != read_json(root/"manifest.json"):
            raise ValueError("file inventory or content changed")
    else:
        root.mkdir(parents=True, exist_ok=False)
        (root/"ledger").mkdir()
    original = baseline(root/"baseline", verify=verify, require_lean=require_lean,
                        _reference=ref/"baseline" if ref else None)
    if not verify:
        baseline_page.build(root/"baseline")
    provenance = _provenance(root, original, verify, require_lean, archived)
    if [r["key"] for r in original] != list(KEYS):
        raise ValueError("DOI order")
    results = [_one(root, provenance, row, verify) for row in original]
    if {p.name for p in (root/"ledger").iterdir()} != {
        r["ledger_object_sha256"]+".json" for r in results
    }:
        raise ValueError("ledger inventory changed")
    index = _index(results)
    _page(root/"index.html", dashboard.index(results), verify)
    if verify:
        if index != read_json(root/"index.json"):
            raise ValueError("index mismatch")
    else:
        _write_json(root/"index.json", index)
        _write_json(root/"manifest.json", _tree(root))
        if archived and sha(root/"manifest.json") != ARCHIVES[BASE][0]:
            raise ValueError("historical replay differs from the fixed archive")
    return results


def reproduce(root: Path, require_lean=False):
    """A second execution includes every first-stage check and compares all bytes."""
    results = replay(root, verify=True, require_lean=require_lean)
    with TemporaryDirectory() as directory:
        other = Path(directory)/"independent"
        replay(other, require_lean=require_lean, _reference=root)
        first, second = _tree(root), _tree(other)
        if first != second:
            mismatches = sorted(k for k in first.keys() | second if first.get(k) != second.get(k))
            raise ValueError("fresh replay byte mismatch: "+str(mismatches))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--verify", action="store_true", help="recompute checks on stored CSVs")
    group.add_argument("--reproduce", action="store_true", help="rebuild and compare all bytes")
    parser.add_argument("--require-lean", action="store_true", help="execute Lean 4.29.0 audits")
    args = parser.parse_args()
    print(json.dumps(audit.check_checkout()), file=sys.stderr)
    if args.reproduce:
        items = reproduce(args.output, args.require_lean)
    else:
        items = replay(args.output, verify=args.verify, require_lean=args.require_lean)
    print(json.dumps(_index(items), ensure_ascii=False, indent=2))
    raise SystemExit(int(not all(r["component_checks_passed"] for r in items)))
