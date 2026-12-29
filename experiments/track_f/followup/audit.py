"""Pin the native fixtures, article transcriptions, unit signatures and Lean names."""

import re
import shutil
import subprocess
from pathlib import Path

from experiments.track_f.audit import ROOT, bound_inputs, check_checkout, numeric_csv, sha
from experiments.track_f.replay import _code
from experiments.track_f_checkout import FIXTURES
from oeal.ir import document_hash
from oeal.paper_source import ingest_source, read_json, validate_anchors, verify_source
from oeal.studies import signal_unit, stream

HERE = Path(__file__).resolve().parent
KEYS = ("wrobel", "yan", "thermal", "sheng")
TIMING = {
    "wrobel": "Each of three tests restarts at k=0. Old state and simultaneous command "
              "at k×500 µs. Direct torque reconstructed from the ideal plot, no MPC law.",
    "yan": "Each of 18 synthetic fixtures restarts at k=0. State at k×100 µs. "
           "Commands at k apply next. Last command repeats. Residuals end at k.",
    "thermal": "One interval per row. time_s for native state and PyTorch pre-update. "
               "next_time_s for next state, Matlab, aligned and unseeded post-update.",
    "sheng": "One heat window per row. Sampled powers averaged on [time_s,next_time_s]. "
             "State outputs at next_time_s. Native drive from the separate 50 µs stream.",
}


def code(archived=False):
    check_checkout()
    extra = [ROOT/name for name in FIXTURES]+sorted(HERE.rglob("*.csv"))+[HERE/"style.css"]
    return _code(archived) | {p.relative_to(ROOT).as_posix(): sha(p) for p in extra}


def load_profile(key):
    if key not in KEYS:
        raise ValueError("unknown paper key")
    previous = bound_inputs(key)[0]
    profile = read_json(HERE/"profiles.json")[key]
    path = HERE/key
    source = ingest_source(path/"source.md", citation=profile["doi"], source_kind="transcription")
    verify_source(source, path/"source.md")
    validate_anchors(source, profile["anchors"].values())
    inputs = read_json(path/"input.json")
    if (profile["doi"] != previous["doi"] or profile["public_text"] != previous["public_text"]
            or inputs.get("doi", profile["doi"]) != profile["doi"]
            or source["source_sha256"] != profile["source_sha256"]
            or sha(path/"input.json") != profile["input_sha256"]
            or sha(path/"Algebra.lean") != profile["proof_sha256"]
            or any(sha(path/f) != digest for f, digest in profile["assets"].items())):
        raise ValueError("unbound transcription, auxiliary inputs, DOI or Lean source")
    return profile, source, inputs


def verify_proof(profile, proof):
    if proof["proof_sha256"] != profile["proof_sha256"]:
        raise ValueError("proof source mismatch")
    if proof["status"] == "not_run":
        if set(proof) != {"proof_sha256", "status"}:
            raise ValueError("unexpected theorem claims")
        return
    if (proof["status"] != "checked" or not proof["version"].startswith("Lean (version 4.29.0,")
            or proof["theorems"] != profile["theorems"]):
        raise ValueError("proof version or claims")
    lines = proof["stdout"].strip().splitlines()
    seen = []
    for line in lines:
        match = re.fullmatch(
            r"'([^']+)' (?:does not depend on any axioms|depends on axioms: \[([^\]]*)\])",
            line,
        )
        if not match:
            raise ValueError("unexpected Lean output")
        seen.append(match[1])
        dependencies = {x.strip() for x in (match[2] or "").split(",") if x.strip()}
        if dependencies-{"propext", "Classical.choice", "Quot.sound"}:
            raise ValueError("unexpected axiom dependency")
    if seen != profile["theorems"] or not seen or len(seen) != len(set(seen)):
        raise ValueError("unverified theorem list")


def audit_proof(key, required=False):
    profile = load_profile(key)[0]
    path = HERE/key
    proof = {"proof_sha256": sha(path/"Algebra.lean")}
    lean = shutil.which("lean")
    if not lean:
        if required:
            raise ValueError("Lean 4.29.0 required")
        return proof | {"status": "not_run"}
    version = subprocess.check_output([lean, "--version"], text=True).strip()
    log = subprocess.check_output([lean, "-DwarningAsError=true", "Algebra.lean"], cwd=path,
                                  text=True, stderr=subprocess.STDOUT, timeout=120)
    proof.update(status="checked", stdout=log, version=version, theorems=profile["theorems"])
    verify_proof(profile, proof)
    return proof


def streams(key, out, profile, report):
    checks = report["checks"]
    if (not checks or sorted(checks) != profile["checks"]
            or not all(type(v) is bool for v in checks.values())
            or not report["scope"] or not report["missing"] or not report["time_semantics"]
            or report["native_trace"] != profile["native"]["file"]):
        raise ValueError("missing component checks, semantics or bound filename")
    for f in profile["files"]:
        if f.endswith(".csv"):
            numeric_csv(out/f)
    result = {}
    for kind, unit_key in [("primary", "units"), ("native", "native_units")]:
        spec, units = profile[kind], report[unit_key]
        name = spec["file"]
        cols, rows = numeric_csv(out/name)
        if (len(rows) != spec["rows"] or set(cols) != set(units)
                or document_hash([[c, units[c]] for c in cols]) != spec["column_units_sha256"]):
            raise ValueError("incorrect column order, units or sample count")
        timing = report["time_semantics"] if kind == "primary" else TIMING[key]
        result[kind] = dict(columns=cols, units=[units[c] for c in cols], samples=rows.tolist(),
                            sample_semantics=timing, origin=name)
        if kind == "native":
            fields = []
            for c in cols:
                try:
                    u = signal_unit(c)
                except ValueError:
                    continue
                if u == {"N m": "N*m"}.get(units[c], units[c]):
                    fields.append(c)
            if len(fields) < 4 or "time_s" not in fields:
                raise ValueError("incomplete SI projection")
            si = stream(fields, rows[:, [cols.index(c) for c in fields]], timing)
            result["native_si"] = si | {"origin": name}
    return result
