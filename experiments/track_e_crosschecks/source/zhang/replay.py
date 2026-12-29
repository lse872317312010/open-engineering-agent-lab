"""Reproduce Zhang's ideal and sampled torque experiments and analytic bounds."""
import argparse
import hashlib
import json
import math
import platform
from importlib.metadata import version
from pathlib import Path

import continuum
import numpy as np
import panels
import sampled
import zproof
from bounds import CASES, require

from benchmarks.track_e import evidence
from benchmarks.track_e import zhang as z
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.model_view import _node
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json

HERE = Path(__file__).resolve().parent
FILES = ("bounds.py", "sampled.py", "panels.py", "continuum.py", "zproof.py",
         "ZhangSampling.lean", "replay.py")
MAIN = "1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def continuous_cases():
    for case in CASES:
        tag, mode = case.split("_")
        jm = z.RIG[tag][0]
        ipf = mode == "ipf"
        r = .00013/jm
        lo = (math.sqrt(r)+(math.sqrt(1+r)-1 if ipf else 0))/2
        # Permit the last-bit parenthesization of the empirical design validator.
        a_min = np.nextafter(lo, math.inf).item()
        for label, a in (("min", a_min), ("95", .95), ("max", 1.)):
            yield case+"_continuous_"+label, case, jm, a, ipf


def continuous(case, jm, a, ipf, bounds):
    run = z._case(jm, .00013, 2.33, a, ipf, rig=True)
    raw = np.asarray(run["trace"]["samples"])
    band = bounds[case]["ideal_settling_ms_open_closed"]
    observed = {}
    for name, columns in (("motor", [5]), ("load", [7]), ("both", [5, 7])):
        ms = sampled.last_return(raw[:, columns])*.1
        start, end = band[name]
        require(start < ms <= end+.100000001, "native settling outside enclosure")
        observed[name] = ms
    owners = dict(zip(z.COLUMNS,
                      ["ports"]*4+["joint"]*5+["analog"]*2+["analog_drive"]+["oracle"]*2,
                      strict=True))
    targets = dict(reference_rad_s=["analog", "oracle"], motor_speed_rad_s=["analog"],
                   command_nm=["analog_drive"], motor_nm=["joint"], load_nm=["joint"],
                   paper_tl_nm=["oracle"])
    return run | dict(case=case, native_settling_ms=observed, owners=owners, targets=targets)


def record(data, coverage, lean, prior=None):
    pin = {name: sha(HERE/name) for name in FILES}
    provenance = evidence.provenance("zhang")
    runs = {}
    graph = sampled.graph()
    graph["nodes"].extend([
        _node("analog", None, "Continuous IP", z.DOI+" Eqs. 4–5",
              "dz/dt=KI(r−ωm), u=z−KP ωm", [], []),
        _node("analog_drive", None, "Continuous ideal torque", z.DOI+" Eqs. 17–18",
              "IP Tm=u, IPF Td dTm/dt=u−Tm", [], []),
        _node("oracle", None, "Shaft-coordinate reference", "zhang._oracle",
              "E=exp(A dt)", [], []),
    ])
    for key, case, jm, damping, filtered in continuous_cases():
        runs[key] = continuous(case, jm, damping, filtered, coverage["summary"])
        for col, owner in runs[key]["owners"].items():
            graph["owners"].setdefault(col, owner)
    for key, args in sampled.choices(data):
        trace = None if prior is None else np.asarray(prior["runs"][key]["trace"]["samples"])
        r = sampled.make_run(*args, rows=trace)
        r["owners"] = dict(zip(sampled.COLUMNS, sampled.SOURCES, strict=True))
        r["targets"] = sampled.wiring(r["sensor"])
        runs[key] = r
    settings = dict(
        source_base=MAIN, original_binding_base=evidence.BASE, local_sha256=pin,
        coverage_sha256=document_hash(coverage), reading_sha256=document_hash(data),
        initial="Zero, including history and delay. 50 rad/s reference at zero.",
        clock="To 0.3 s before loading. Continuous native RK4 100 us. Sampled OEAL control "
              "50 us, 10 x 5 us RK4, backward angular difference unless noted.",
        order="Tick angles → motor reading → z[k]−KP ym[k] → raw or pre-update lag → "
              "optional single-tick delay → constant torque. Update z, lag, history and "
              "queue once per hold. Endpoint commands are diagnostic, not dispatched.",
        conditions="Table 6 and §6, unrounded ratios. Continuous boundary cases and ζ₁=.95. "
                   "All sampled cases reuse §5 ζ₁=.95. Physical and sensed outputs separate.",
        settled="First tick after last exit from 50±2.5 rad/s, through 0.3 s. "
                "Tick arrays are motor, load, both. Continuous enclosures are separate.",
        quantum="Consecutive contour-edge level hypothesis from Fig. 14 alone. "
                "Unwrapped nearest count=floor(θ/(h Δω)+1/2), no wrap or offset.",
    )
    require(pin == {name: sha(HERE/name) for name in FILES}
            and evidence.provenance("zhang") == provenance, "implementation drift")
    return dict(binding="zhang", doi=z.DOI, url=z.URL, provenance=provenance,
                runtime=dict(python=platform.python_version(), numpy=np.__version__,
                             scipy=version("scipy"), pillow=version("pillow")),
                scope="Ideal torque only. Continuous equal-radius reference bounds, "
                      "sampled backward-angle speed loop and contour sensitivity.",
                limitations=["No applied-voltage/current model or raw MR sensor data in this "
                             "supplement. The separate electrical closure is synthetic.",
                             "No sampling rate, quantizer or damping was identified. "
                             "Renders and times are numerical checks, not hardware data."],
                settings=settings, settings_sha256=document_hash(settings), lean=lean,
                runs=runs, raw_sha256=document_hash({k: v["trace"] for k, v in runs.items()}),
                **evidence.BOUNDARY, **graph)


def compact(doc, data, coverage):
    result = {}
    for case in CASES:
        selected = {k: v["metrics"] for k, v in doc["runs"].items()
                    if v["case"] == case and "metrics" in v}
        analog = doc["runs"][case+"_continuous_95"]["native_settling_ms"]
        def both(name, source=selected, prefix=case):
            return round(source[prefix+"_"+name]["physical"]["settling_ms"][-1], 8)
        quantized = [v["sensed"]["settling_ms"][-1] for k, v in selected.items()
                     if k.startswith(case+"_q")]
        result[case] = dict(
            table7_ms=CASES[case][1], continuous_bounds=coverage["summary"][case],
            continuous_95_ms=analog["both"], direct_ms=both("direct"), diff_ms=both("diff"),
            delayed_ms=both("delayed"), sensed_candidates_ms=[min(quantized), max(quantized)],
            worst_tick_error=max(max(v["max_abs_oracle_error_by_column"].values())
                                 for v in selected.values()),
        )
    return dict(
        doi=z.DOI, base=MAIN, whole_record_sha256=document_hash(doc),
        whole_raw_sha256=doc["raw_sha256"],
        scope=doc["scope"], evidence=doc["evidence_level"], acceptance=doc["scientific_acceptance"],
        lean=doc["lean"]["status"],
        rows=sum(len(v["trace"]["samples"]) for v in doc["runs"].values()),
        continuous_runs=18, digital_runs=len(doc["runs"])-18, cases=result,
        common_scale=coverage["common_scale"],
        dark_columns={i: {phase: p["scans"]["128"][phase]["columns_beyond_5pct_by_px"]["3"]
                          for phase in ("reference", "disturbance")}
                      for i, p in data["panels"].items()})


def subset(doc, case):
    runs = {k: v for k, v in doc["runs"].items() if v["case"] == case}
    return doc | dict(partition=case, runs=runs,
                      raw_sha256=document_hash({k: v["trace"] for k, v in runs.items()}))


def export(root, verify, proofs):
    path = root/"native"
    old = None
    if verify:
        require(not path.is_symlink() and set(p.name for p in path.iterdir()) == set(CASES),
                "invalid partition collection")
        old, digests = {"runs": {}}, {}
        for case in CASES:
            folder = path/case
            row = evidence.verify_bundle(folder)[z.DOI]
            digest = row["ledger_object_sha256"]
            digests[case] = digest
            partition = read_json(folder/"ledger"/(digest+".json"))
            require(partition["partition"] == case
                    and not old["runs"].keys() & partition["runs"].keys(), "partition mismatch")
            old["runs"].update(partition["runs"])
        prev = read_json(root/"coverage.json")
        lean = read_json(root/"lean.json")
        if proofs:
            require(zproof.checked() == lean, "different Lean checks")
    else:
        require(not root.exists(), "select a new directory")
        prev = None
        lean = zproof.checked() if proofs else dict(status="not_run")
    data = panels.readings()
    coverage = continuum.enclosure(prev)
    doc = record(data, coverage, lean, old)
    summary = compact(doc, data, coverage)
    summary["ledger_by_case"] = {k: document_hash(subset(doc, k)) for k in CASES}
    files = {"panels.json": data, "coverage.json": coverage, "lean.json": lean,
             "summary.json": summary}
    if verify:
        require(digests == summary["ledger_by_case"], "ledger mismatch")
        require(set(p.name for p in root.iterdir()) == set(files) | {"native"},
                "unexpected selection")
        for name, value in files.items():
            require(not (root/name).is_symlink()
                    and document_hash(read_json(root/name)) == document_hash(value),
                    "changed "+name)
    else:
        for case in CASES:
            folder = path/case
            (folder/"ledger").mkdir(parents=True)
            part = subset(doc, case)
            record_ledger_object(folder/"ledger", part)
            _write_json(folder/"results.json", {z.DOI: evidence.project(folder, part)})
            _write_json(folder/"manifest.json", dict(bindings=["zhang"], base=evidence.BASE,
                                                    index_sha256=sha(folder/"results.json")))
        for name, value in files.items():
            _write_json(root/name, value)
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--lean", action="store_true")
    ap.add_argument("--verify", action="store_true")
    opts = ap.parse_args()
    print(json.dumps(export(opts.output, opts.verify, opts.lean), indent=2, allow_nan=False))
