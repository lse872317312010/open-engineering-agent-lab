"""Offline experimental bindings. No new study profiles or acceptance gates."""

import copy
import csv
import hashlib
import io
import platform
import re
import subprocess
from importlib.metadata import version
from pathlib import Path

import numpy as np
from jsonschema import Draft202012Validator

import oeal
from benchmarks.track_e import kahsay, liu, wang, zhang
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.model_view import _signal
from oeal.paper_pipeline import _write_json
from oeal.paper_source import ingest_source, read_json, validate_anchors
from oeal.studies import SCHEMA, signal_unit

ROOT = Path(__file__).resolve().parents[2]
BASE = "2afcdca77f75e93babd9d613a26ef5111f49a2e3"
PAPERS = dict(zhang=zhang, liu=liu, wang=wang, kahsay=kahsay)
NOTES = {
    "zhang": "d8ac49d542ede21eb47ffb528804e3794e0b714642410f5a2f0f12662450a526",
    "liu": "ba58e8e73f71dd4db92fbd86b204f0e63539c84d6b167ce6440b9ffea1e18edb",
    "wang": "7e68be0e48f997ad86419e9e2c36ff2e1cc018c8d1fa57f83526f8c9d42e330f",
    "kahsay": "25856b4a4908a4b5b60695e9f62e6f5e68384a01aed39cedb1ada112a8788d90",
}
NATIVE = ("__init__.py agent_tools.py current_control.py foc.py foc_io.py ir.py model_view.py "
          "models/__init__.py models/pmsm.py multiphysics.py paper_pipeline.py paper_source.py "
          "studies.py transforms.py schemas/ir-0.1.json schemas/ir-0.2.json "
          "schemas/asset-lock.json").split()
NATIVE_HASH = "5253c0194016035b8538670abb7103bfcb875c25990f5cd611d53375d1046b81"
STREAM = Draft202012Validator(SCHEMA["$defs"]["Stream"])
PROOFS = dict(zhang=["shaftPower", "ip", "ipf", "kpFourth", "table3"],
              liu=["ctaState", "observerBound"],
              wang=["esoResidual", "lsefResidual", "implicitAcceleration"],
              kahsay=["twoMass", "drawnObserver"])
BOUNDARY = dict(backend="native", status="simulated_bounded_component",
                evidence_level="model_simulated", scientific_acceptance="not_evaluated",
                closed_loop_admission="blocked_experimental_binding_only")


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def provenance(name):
    """Pin reviewed transcriptions and the native implementation used by the bindings."""
    native = {"src/oeal/"+f: _sha((ROOT/"src/oeal"/f).read_bytes()) for f in NATIVE}
    if (Path(oeal.__file__).resolve().parent != ROOT/"src/oeal"
            or document_hash(native) != NATIVE_HASH):
        raise ValueError("use the pinned OEAL native files on PYTHONPATH=src:.")
    module = PAPERS[name]
    path = f"examples/paper/track_e_{name}.md"
    source = ingest_source(ROOT/path, citation=f"{module.DOI} {module.URL}",
                           source_kind="transcription")
    body = source["pages"][0]["text"]
    if source["source_sha256"] != NOTES[name] or module.DOI not in body or module.URL not in body:
        raise ValueError("reviewed source note mismatch")
    sections = list(re.finditer(r"^## .+$", body, re.M))
    anchors = {}
    for idx, section in enumerate(sections):
        start = section.start()
        end = sections[idx+1].start() if idx+1 < len(sections) else len(body)
        anchors[section.group()[3:]] = dict(page=1, start=start, end=end,
                                            sha256=_sha(body[start:end].encode()))
    validate_anchors(source, anchors.values())
    files = [name+".py", "evidence.py", "__main__.py", "Algebra.lean"]
    if name in ("zhang", "kahsay"):
        files.append("joint.py")
    paths = ["benchmarks/track_e/"+f for f in files] + [
        f"tests/test_track_e_{name}.py", "tests/test_track_e_evidence.py",
    ]
    return dict(base=BASE, transcription=source, path=path, section_anchors=anchors,
                native_sha256=native,
                adapter_sha256={p: _sha((ROOT/p).read_bytes()) for p in paths})


def lean_audit():
    """Require all axiom reports under the existing Hu formal project's allowlist."""
    path = "benchmarks/track_e/Algebra.lean"
    release = subprocess.check_output(["lean", "--version"], text=True).strip()
    if not release.startswith("Lean (version 4.29.0,"):
        raise ValueError("use the pinned Lean 4.29.0 toolchain")
    raw = subprocess.check_output(["lean", path], cwd=ROOT, text=True, stderr=subprocess.STDOUT)
    reports = {}
    for line in raw.splitlines():
        match = re.fullmatch(r"'TrackE\.(\w+)' (?:does not depend on any axioms|"
                             r"depends on axioms: \[([^\]]*)\])", line)
        if not match or match[1] in reports:
            raise ValueError(f"unexpected Lean output {line!r}")
        deps = match[2].split(", ") if match[2] else []
        if set(deps) - {"propext", "Classical.choice", "Quot.sound"}:
            raise ValueError("disallowed axiom")
        reports[match[1]] = deps
    if set(reports) != {key for group in PROOFS.values() for key in group}:
        raise ValueError("missing or unexpected Lean theorem")
    return dict(version=release, axioms=reports, scope="transcribed algebra only")


def execute(name, *, extended=False, lean=None):
    module = PAPERS[name]
    before = provenance(name)
    result = module.probe(extended=extended) if name == "liu" else module.probe()
    if before != provenance(name) or (result["doi"], result["url"]) != (module.DOI, module.URL):
        raise ValueError("source or implementation mismatch")
    runtime = dict(python=platform.python_version(), numpy=np.__version__,
                   jsonschema=version("jsonschema"))
    if name in ("zhang", "kahsay"):
        runtime["scipy"] = version("scipy")
    algebra = dict(status="not_run")
    if lean:
        algebra = lean | dict(status="checked", axioms={k: lean["axioms"][k] for k in PROOFS[name]})
    return result | BOUNDARY | dict(
        binding=name, provenance=before, runtime=runtime, lean=algebra,
        settings_sha256=document_hash(result["settings"]),
        raw_sha256=document_hash({key: run["trace"] for key, run in result["runs"].items()}),
    )


def _csv(trace):
    STREAM.validate(trace)
    cols, rows = trace["columns"], trace["samples"]
    data = np.asarray(rows, dtype=float)
    if (cols[0] != "time_s" or trace["units"] != [signal_unit(c) for c in cols]
            or len(set(cols)) != len(cols) or data.shape != (len(rows), len(cols))
            or not np.isfinite(data).all() or not np.all(np.diff(data[:, 0]) > 0)):
        raise ValueError("invalid stream layout, units, values or clock")
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(cols)
    writer.writerows(rows)
    return output.getvalue().encode()


def _epoch(binding, column):
    if column == "time_s":
        return "row"
    if binding == "liu":
        if column in ("alpha_v", "beta_v", "load_nm"):
            return "held on [t[k],t[k+1])"
        if column in ("integral_d_v", "integral_q_v", "z_rad_s2",
                      "speed_hat_rad_s", "rho_hat_rad_s2"):
            return "pre-update memory at t[k]"
        if column in ("iq_ref_a", "vd_v", "vq_v", "voltage_limited"):
            return "command at t[k]"
    if binding == "wang" and column == "voltage_abs_v":
        return "applied at t[k], last hold at endpoint"
    return "t[k]"


def _view(record):
    """The registered FOC projection has a fixed signal set. Reuse its primitives only."""
    nodes = copy.deepcopy(record["nodes"])
    ids = {n["id"]: n for n in nodes}
    signals, edges = [], []
    if len(ids) != len(nodes) or any(n["signals"] for n in nodes):
        raise ValueError("duplicate node or prepopulated signals")
    columns = {col for run in record["runs"].values() for col in run["trace"]["columns"]}
    if set(record["owners"]) != columns or set(record["targets"]) - columns:
        raise ValueError("unmatched graph column")
    for node in nodes:
        seen = set()
        parent = node["id"]
        while parent is not None:
            if parent in seen or parent not in ids:
                raise ValueError("invalid node hierarchy")
            seen.add(parent)
            parent = ids[parent]["parent"]
    for key, run in sorted(record["runs"].items()):
        trace = run["trace"]
        owners = run.get("owners", record["owners"])
        targets = run.get("targets", record["targets"])
        if ("owners" in run and set(owners) != set(trace["columns"])) or (
                "targets" in run and set(targets) - set(trace["columns"])):
            raise ValueError("unmatched run graph column")
        for col, unit in zip(trace["columns"], trace["units"], strict=True):
            owner = owners[col]
            if owner not in ids:
                raise ValueError("unknown signal owner")
            sid = key+"."+col
            bypass = run.get("controller") == "cta" and owner == "observer"
            epoch = "not_recorded" if bypass else _epoch(record["binding"], col)
            signal = _signal(sid, owner, col, unit, epoch, recorded=not bypass)
            signal.update(column=None if bypass else col, run=key)
            if bypass:
                signal.update(reason="observer bypassed, inactive zero placeholder in raw trace")
                i = trace["columns"].index(col)
                if targets.get(col) or any(row[i] != 0 for row in trace["samples"]):
                    raise ValueError("active signal in bypassed observer")
            signals.append(signal)
            ids[owner]["signals"].append(sid)
            consumers = targets.get(col, [])
            if len(set(consumers)) != len(consumers) or set(consumers) - ids.keys():
                raise ValueError("invalid consumer")
            edges.extend(dict(source=owner, target=node, signal=sid, unit=unit)
                         for node in consumers)
    return dict(nodes=nodes, signals=signals, edges=edges)


def project(output, record, *, verify=False):
    """Project a verified ledger object. All numerical results come from that object."""
    name = record["binding"]
    if (record["doi"] != PAPERS[name].DOI or record["url"] != PAPERS[name].URL
            or record["provenance"] != provenance(name)
            or record["settings_sha256"] != document_hash(record["settings"])
            or any(record[k] != v for k, v in BOUNDARY.items()) or not record["runs"]):
        raise ValueError("unmatched evidence identity or scope")
    digest = record_ledger_object(output/"ledger", record, verify_existing=True)
    if record["raw_sha256"] != document_hash({k: r["trace"] for k, r in record["runs"].items()}):
        raise ValueError("stream digest mismatch")
    result = {k: v for k, v in record.items() if k not in ("runs", "owners", "targets", "nodes")}
    result.update(ledger_object_sha256=digest, runs={}, view=_view(record))
    directory = output/name
    if not verify:
        directory.mkdir()
    else:
        _contents(directory, {"result.json", *(k+".csv" for k in record["runs"])})
    for key, run in sorted(record["runs"].items()):
        if not re.fullmatch(r"[A-Za-z0-9_-]+", key):
            raise ValueError("invalid run ID")
        trace = run["trace"]
        raw = _csv(trace)
        csv_path = directory/(key+".csv")
        if verify:
            if csv_path.is_symlink() or csv_path.read_bytes() != raw:
                raise ValueError("CSV differs from ledger")
        else:
            with csv_path.open("xb") as f:
                f.write(raw)
        metadata = {k: v for k, v in run.items() if k not in ("trace", "owners", "targets")}
        metadata["trace"] = {k: v for k, v in trace.items() if k != "samples"}
        metadata["trace"].update(csv=csv_path.name, csv_sha256=_sha(raw),
                                 rows=len(trace["samples"]), trace_sha256=document_hash(trace))
        result["runs"][key] = metadata
    path = directory/"result.json"
    if verify:
        if path.is_symlink() or document_hash(read_json(path)) != document_hash(result):
            raise ValueError("projection differs from ledger")
    else:
        _write_json(path, result)
    return dict(binding=name, ledger_object_sha256=digest, result=f"{name}/result.json",
                result_sha256=_sha(path.read_bytes()), runs=len(result["runs"]),
                stored_rows=sum(r["trace"]["rows"] for r in result["runs"].values()),
                scope=result["scope"], **BOUNDARY)


def replay(output, names, *, extended=False, lean=False):
    names = list(names)
    if not names or len(set(names)) != len(names) or set(names) - PAPERS.keys():
        raise ValueError("invalid selection")
    audit = lean_audit() if lean else None
    output.mkdir(parents=True, exist_ok=False)
    (output/"ledger").mkdir()
    index = {}
    for name in names:
        record = execute(name, extended=extended, lean=audit)
        record_ledger_object(output/"ledger", record)
        index[record["doi"]] = project(output, record)
    _write_json(output/"results.json", index)
    _write_json(output/"manifest.json", dict(
        bindings=names, base=BASE, index_sha256=_sha((output/"results.json").read_bytes()),
    ))
    return index


def _contents(directory, expected):
    entries = list(directory.iterdir())
    if (directory.is_symlink() or any(p.is_symlink() for p in entries)
            or {p.name for p in entries} != expected):
        raise ValueError("unexpected, missing or linked bundle entry")


def verify_bundle(output):
    manifest = read_json(output/"manifest.json")
    names = manifest["bindings"]
    if (not names or len(names) != len(set(names)) or set(names) - PAPERS.keys()
            or manifest["base"] != BASE
            or manifest["index_sha256"] != _sha((output/"results.json").read_bytes())):
        raise ValueError("invalid manifest or index hash")
    _contents(output, {"results.json", "manifest.json", "ledger", *names})
    index = read_json(output/"results.json")
    if set(index) != {PAPERS[name].DOI for name in names}:
        raise ValueError("manifest and index selection differ")
    _contents(output/"ledger", {row["ledger_object_sha256"]+".json" for row in index.values()})
    for doi, row in index.items():
        digest = row["ledger_object_sha256"]
        if not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError("invalid digest")
        record = read_json(output/"ledger"/(digest+".json"))
        if doi != record["doi"] or row != project(output, record, verify=True):
            raise ValueError("index differs from ledger")
    return index
