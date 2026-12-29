"""Create or check a frozen synthetic IP / IPF electrical joint comparison."""
import argparse
import hashlib
import json
import platform
from importlib.metadata import version
from pathlib import Path

import numpy as np
from assess import audit, metrics
from drive import COLUMNS, MAIN, SCENARIOS, baseline, cases, metadata, require, run
from zhang_view import graph

from benchmarks.track_e import evidence, zhang
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json
from oeal.studies import stream

HERE = Path(__file__).resolve().parent
SCRIPT_FILES = ("run.py", "drive.py", "zhang_view.py", "assess.py")
PARTS = {"normal": ("equal", "medium", "light"),
         "stress": ("current", "undervoltage", "high_speed")}


def source_pin():
    return dict(base=MAIN,
                adapter_sha256={p: hashlib.sha256((HERE/p).read_bytes()).hexdigest()
                                for p in SCRIPT_FILES},
                initial_binding_base=evidence.BASE, native_equal=True)


def inputs():
    return dict(
        base=MAIN, doi=zhang.DOI,
        initial="All mechanical, controller and electrical states zero, all temperatures 25 °C.",
        limits="Drive native radial current-reference clamp and Vdc/√3 command clamp with "
               "per-axis current PI back-calculation. No IP integrator clamp. No hard measured "
               "current cap. Thermal stop domain checked at every tick.",
        hypotheses="Table 6 inertias, stiffness from §6, equal-radius law from Eqs. 13–16 "
                   "and 28–36. §5 ζ1=.95 reused for sensitivity. 50 rad/s except high_speed. "
                   "The synthetic opposing step at 0.3 s, backward difference sensor and "
                   "all electrical dynamics are hypotheses. No author amplitude or clock.",
        provenance="Native studies.MOTOR electrical and DEFAULT timing/current-loop fixture. "
                   "Table 6 replaces both inertias and friction is removed. Conditions change "
                   "only the named inertia, the requested speed, or one electrical limit.",
        threshold="Both speeds within ±5% of the command for the final 50 ms inclusive. "
                  "Return is after the last exit, through the window endpoint. Windows split "
                  "at 0.3 s with shared continuous boundary state and right-limit input.",
        cases={key: metadata(label, law) for key, label, law in cases()},
    )


def review(rows, label, law):
    checks = audit(rows, label, law)
    result = metrics(rows, label, law)
    normal = label in ("equal", "medium", "light")
    require((result["status"] == "within_5pct_last_50ms") == normal,
            f"unexpected classification for {label}/{law}")
    if normal:
        require(result["both_initial_return_s"] is not None
                and result["both_load_return_s"] is not None, "incomplete nominal return")
    elif label == "current":
        require(result["steady_id0_nominal_current_margin_a"] < 0
                and result["current_limited_ticks"] > 0, "missing current stress")
    else:
        require(result["steady_id0_nominal_voltage_margin_v"] < 0
                and result["voltage_limited_ticks"] > 0, "missing voltage stress")
    return dict(plant=label, controller=law, metrics=result, checks=checks,
                trace=stream(COLUMNS, rows, "control_ticks_and_endpoint"))


def comparison(runs, settings, selected=SCENARIOS):
    pairs = {}
    for label in selected:
        base, alternative = label+"_ip", label+"_ipf"
        configs = []
        for k in (base, alternative):
            configs.append({key: v for key, v in settings["cases"][k].items()
                            if key not in ("law", "speed_gains")})
        require(configs[0] == configs[1], "inputs must be paired")
        a, b = (runs[k]["metrics"] for k in (base, alternative))
        pairs[label] = dict(
            baseline=base, treatment=alternative, common_inputs_sha256=document_hash(configs[0]),
            delta_ipf_minus_ip={
                field: b[field]-a[field] for field in (
                    "last_50ms_max_abs_rad_s", "load_rms_error_rad_s",
                    "full_load_error_integral_rad", "peak_actual_current_a",
                    "current_limited_ticks", "voltage_limited_ticks")
            })
    return pairs


def record(part, old=None):
    pin = source_pin()
    selected = PARTS[part]
    settings = inputs()
    settings["cases"] = {k: v for k, v in settings["cases"].items()
                         if v["condition"] in selected}
    provenance = evidence.provenance("zhang")
    fixed = {k: baseline(k) for k in ("equal", "current", "undervoltage")}
    runs = {}
    if old is not None:
        require(set(old["runs"]) == set(settings["cases"]), "missing case")
    for key, label, law in cases():
        if label not in selected:
            continue
        if old is None:
            rows = run(label, law)
        else:
            rows = np.asarray(old["runs"][key]["trace"]["samples"])
        runs[key] = review(rows, label, law)
    require(pin == source_pin() and provenance == evidence.provenance("zhang"), "source changed")
    return dict(
        binding="zhang", doi=zhang.DOI, url=zhang.URL, source_pin=pin, provenance=provenance,
        scope="Synthetic sampled IP vs IPF on the native 9-state joint, average inverter, "
              "delayed current PI and two electrical limits. Table 6 mechanics only.",
        paper_hardware_reproduction=False, synthetic_closed_loop_executed=True, partition=part,
        runtime=dict(python=platform.python_version(), numpy=np.__version__,
                     jsonschema=version("jsonschema")),
        limitations=[
            "No hardware inference. The plots and Table 7 are not comparison targets here.",
            "Unknown MR encoder preprocessing, current PI, damping settings and load amplitude.",
            "Non-salient synthetic electrical model and lossless shaft. No switching waveform.",
            "Thermal shutdown is an out-of-domain error. The retained failures are electrical.",
            "Negative load speed under a constant opposing torque is a simulated reversal. "
            "There is no experimental claim about this failure mode.",
        ],
        settings=settings, settings_sha256=document_hash(settings), runs=runs,
        raw_sha256=document_hash({k: v["trace"] for k, v in runs.items()}),
        checks=dict(fixed_current_native_parity=fixed, pairs=comparison(runs, settings, selected)),
        **graph(), **evidence.BOUNDARY)


def export_part(output, part, verify):
    if verify:
        row = evidence.verify_bundle(output)[zhang.DOI]
        digest = row["ledger_object_sha256"]
        old = read_json(output/"ledger"/(digest+".json"))
        doc = record(part, old)
        require(document_hash(doc) == digest and read_json(output/"manifest.json")["source_pin"]
                == doc["source_pin"], "unaligned ledger, implementation or checks")
    else:
        require(not output.exists(), "select a new evidence directory")
        doc = record(part)
        output.mkdir(parents=True, exist_ok=False)
        (output/"ledger").mkdir()
        digest = record_ledger_object(output/"ledger", doc)
        row = evidence.project(output, doc)
        _write_json(output/"results.json", {zhang.DOI: row})
        _write_json(output/"manifest.json", dict(
            bindings=["zhang"], base=evidence.BASE, source_pin=doc["source_pin"],
            index_sha256=hashlib.sha256((output/"results.json").read_bytes()).hexdigest()))
    return dict(doi=zhang.DOI, base=MAIN, digest=digest, result=row,
                outcomes={name: v["metrics"]["status"] for name, v in doc["runs"].items()})


def export(output, verify=False):
    """Keep each six-run ledger below OEAL's 64 MiB document reader limit."""
    if verify:
        require(not output.is_symlink() and {p.name for p in output.iterdir()}
                == {*PARTS, "result.json"}, "missing or unexpected partitions")
    else:
        output.mkdir(parents=True, exist_ok=False)
    summaries, documents, names = {}, {}, []
    for part in PARTS:
        folder = output/part
        summaries[part] = export_part(folder, part, verify)
        documents[part] = read_json(folder/"zhang"/"result.json")
        names.extend(documents[part]["runs"])
    require(sorted(names) == sorted(inputs()["cases"]), "incomplete result")
    joined = dict(doi=zhang.DOI, base=MAIN, partitions=documents, **evidence.BOUNDARY)
    if verify:
        require(document_hash(read_json(output/"result.json")) == document_hash(joined),
                "joined projection changed")
    else:
        _write_json(output/"result.json", joined)
    return dict(doi=zhang.DOI, base=MAIN, partitions=summaries, runs=len(names),
                result_sha256=hashlib.sha256((output/"result.json").read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="new or existing evidence folder")
    parser.add_argument("--verify", action="store_true", help="recheck archive without overwrite")
    parser.add_argument("--inputs", action="store_true", help="print the frozen input manifest")
    args = parser.parse_args()
    if args.inputs and (args.output or args.verify) or not args.inputs and not args.output:
        parser.error("select --inputs or --output DIR [--verify]")
    print(json.dumps(inputs() if args.inputs else export(args.output, args.verify),
                     ensure_ascii=False, indent=2, allow_nan=False))
