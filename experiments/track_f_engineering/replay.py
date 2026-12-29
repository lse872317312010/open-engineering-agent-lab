"""Source-bound paired engineering checks, with the fixed Track F catalogue and ledger."""

import csv
from importlib import import_module
from importlib.metadata import version
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments import track_f_checkout as checkout
from experiments.track_f.audit import ROOT, check_checkout, numeric_csv, sha
from experiments.track_f_supplement import replay as base
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json
from oeal.studies import signal_unit, stream

from . import view

HERE = Path(__file__).resolve().parent
GROUP = {"wrobel": "drive", "yan": "magnet", "thermal": "heat", "sheng": "heat"}
LIMITS = {**base.LIMITS, "hardware_verified": False, "author_measurements_used": False}


def _provenance(owner, scope):
    data = base._provenance(owner, scope)
    data["scipy"] = version("scipy")
    # Include the imported sibling, fixed inventory and the actual new producer separately.
    files = [HERE/f for f in ("__main__.py", "replay.py", "view.py", "panel.js",
                              "drive.py", "heat.py", "magnet.py")]
    files.append(ROOT/"experiments/track_f_checkout.py")
    data["code"].update({p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(files)})
    # A complete new directory may be under review before integration. All imported helpers
    # outside it, and the module after integration, must agree with actual Git blobs.
    names = list(data["code"])
    lines = checkout._git(ROOT, "ls-tree", "-rz", "HEAD", "--", *names).split("\0")
    tracked = {line.split("\t")[1]: line.split()[2] for line in lines if line}
    new = {str(p.relative_to(ROOT)) for p in files if p.parent == HERE}
    if set(names)-tracked.keys() not in (set(), new):
        raise ValueError("missing or partly tracked engineering source")
    actual = checkout._git(ROOT, "hash-object", "--no-filters", "--", *tracked).splitlines()
    if actual != list(tracked.values()) or any((ROOT/p).resolve() != ROOT/p for p in names):
        raise ValueError("modified engineering source")
    return data


def read_trace(path):
    """Read finite numeric samples without trusting the summary or the HTML."""
    names, values = numeric_csv(path)
    return [dict(zip(names, row, strict=True)) for row in values.tolist()]


def _trial(root, name):
    model = import_module(f"{__package__}.{name}")
    rows, report = model.run()
    units = report["units"]
    path = f"data/{name}.csv"
    with (root/path).open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(units), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    rows = read_trace(root/path)
    reference = model.verify(rows)
    if (not reference or not report["metrics"]
            or any(abs(reference[k]-v) > 1e-8 for k, v in report["metrics"].items()
                   if k in reference)):
        raise ValueError("missing or inconsistent engineering reference")
    if name == "magnet":
        a, b = report["paired_torque_delta_nm"], reference["paired_torque_delta_nm"]
        if a.keys() != b.keys() or any(abs(v-b[k]) > 1e-9 for k, v in a.items()):
            raise ValueError("unmatched torque comparison")
    _write_json(root/f"data/{name}.json", report)
    # Keep the full custom units in the descriptor. Only supported SI signals use studies.stream.
    si = []
    for column, unit in units.items():
        try:
            if signal_unit(column) == unit:
                si.append(column)
        except ValueError:
            continue
    projection = stream(si, [[r[c] for c in si] for r in rows], report["protocol"])
    evidence = {
        "origin": path, "sha256": sha(root/path), "columns": list(units),
        "units": list(units.values()), "sample_count": len(rows),
        "sample_semantics": report["protocol"], "si_columns": si,
        "si_sha256": document_hash(projection),
    }
    return rows, report, evidence, reference


def _generate(root, scope, owner):
    root.mkdir(parents=True, exist_ok=False)
    (root/"data").mkdir()
    (root/"ledger").mkdir()
    source = _provenance(owner, scope)
    _write_json(root/"provenance.json", source)
    groups, results = {}, {}
    for key, info in scope.items():
        name, doi = GROUP[key], info["doi"]
        if name not in groups:
            groups[name] = _trial(root, name)
        rows, report, trace, reference = groups[name]
        path = f"data/{name}.json"
        entry = dict(
            schema="oeal.track-f-engineering/1", **LIMITS, key=key, doi=doi, study=name,
            backend="oeal.native", base_commit=owner["evidence_base"],
            actual_head=owner["actual_head"], provenance_sha256=document_hash(source),
            report=path, report_sha256=sha(root/path), csv_recheck=reference,
            native_csv=trace["origin"], native_trace_sha256=trace["sha256"],
            raw_sha256=document_hash({name: trace}), published_inputs=view.INPUTS[key],
            sample_count=len(rows), scope=view.SCOPE[key], missing=info["missing"],
            data_audit=info["data_audit"], sources=info["sources"],
        )
        # The prior supplement's clock, tests and filenames do not apply to these experiments.
        profile = {k: info[k] for k in ("component_input_sha256", "source_sha256", "inventory")}
        record = entry | {"profile": profile, "streams": {name: trace}}
        digest = record_ledger_object(root/"ledger", record)
        record_ledger_object(root/"ledger", record, verify_existing=True)
        result = entry | dict(ledger_object_sha256=digest, ledger="ledger/"+digest+".json",
                              html=key+"/index.html", result=key+"/result.json",
                              view=key+"/view.json")
        graph = view.project(result, report, rows)
        (root/key).mkdir()
        _write_json(root/result["result"], result)
        _write_json(root/result["view"], graph)
        (root/result["html"]).write_bytes(view.detail(result, graph, rows).encode())
        results[doi] = result
    index = dict(schema="oeal.track-f-engineering-index/1", by_doi=results,
                 base_commit=owner["evidence_base"], actual_head=owner["actual_head"])
    _write_json(root/"index.json", index)
    (root/"index.html").write_bytes(view.index(index).encode())
    _write_json(root/"manifest.json", base._files(root))
    return index


def replay(root, doi=None, *, verify=False):
    if (Path.cwd().resolve() != ROOT or root.is_symlink()
            or any(root.resolve().is_relative_to(ROOT/p) for p in ("experiments", "src"))):
        raise ValueError("choose a separate output from the OEAL root")
    receipt = check_checkout()
    if not receipt["synthetic_benchmark"]:
        raise ValueError("reviewed Track F benchmark required")
    if find_spec("scipy") is None:
        raise ValueError("these paired checks require the optional SciPy research dependency")
    scope, _ = base.catalogue(doi)
    if not verify:
        return _generate(root, scope, receipt)
    files = base._files(root)
    if files != read_json(root/"manifest.json"):
        raise ValueError("changed engineering evidence")
    producer = read_json(root/"provenance.json")["checkout"]["actual_head"]
    owner = checkout.producer(receipt, producer)
    with TemporaryDirectory() as folder:
        fresh = Path(folder)/"fresh"
        index = _generate(fresh, scope, owner)
        if files != base._files(fresh) or sha(root/"manifest.json") != sha(fresh/"manifest.json"):
            raise ValueError("engineering evidence differs from source-bound replay")
    return index
