"""Wang 10.3390/app15105476. Synthetic closed speed control around the native OEAL joint."""

import argparse
import hashlib
import inspect
import json
import platform
import sys
from importlib.metadata import version
from pathlib import Path

import numpy as np
import wang_checks as checks
import wang_loop as w

from benchmarks.track_e import evidence, wang
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.model_view import _node, _param
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json
from oeal.studies import stream

HERE = Path(__file__).resolve().parent
MAIN = "1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f"
PINNED = {
    "round2_diagnostics.py": "3e0b344612da13df67ff6e24f798933a5e6ce7af00b7d95c2f8b97e9d43f2210",
    "wang.py": "d175840061c5fbe97922e85313a637377f59cee44781b32db2e2c528e14bffd3",
    "evidence.py": "85a32c1973488819a4b27a263e76f55975d0e87e4537d826078e19fed86e835b",
}


def hashes():
    parent = Path(evidence.__file__).resolve().parent
    actual = {k:hashlib.sha256((parent/k).read_bytes()).hexdigest() for k in PINNED}
    w.require(actual == PINNED, "mainline Track E source mismatch")
    files = ["run.py", "wang_loop.py", "wang_checks.py", "test_closed_wang.py"]
    return dict(base=MAIN, hashes=actual, native_hash=evidence.NATIVE_HASH,
                extension_sha256={k:hashlib.sha256((HERE/k).read_bytes()).hexdigest()
                                  for k in files})


def loc(func):
    return f"{Path(inspect.getfile(func)).name}:{inspect.getsourcelines(func)[1]}"


def nodes():
    return [
        _node("clock", None, "Measurement clock", loc(w.simulate), "Transport before publication",
              [_param("H", w.H, "s"), _param("delay", wang.LINK_S, "s")], []),
        _node("target", None, "Speed command", loc(w.simulate), "Mechanical speed step",
              [_param("step", w.phase(w.START), "s")], []),
        _node("td", None, "Tracking differentiator", loc(w.regulator_rhs), "Repeated real pole",
              [_param("rate", w.TD, "s^-1")], []),
        _node("joint", None, "OEAL native coupled PMSM", loc(w.coupled_rhs),
              "Electrical, flexible, frictional and thermal state",
              [_param("N", wang.N, "1"), _param("h", w.CONTROL.integration_step_s, "s")], []),
        _node("load", None, "External load", loc(w.simulate), "Positive opposes output rotation",
              [_param("step", w.LOAD, "N*m")], []),
        _node("packet", None, "Encoder packet", loc(w.capture), "Unwrapped nearest codes",
              [_param("bits", wang.BITS, "bits")], []),
        _node("force", None, "Vibration input", loc(w.capture), "Backward differences in Eq. 19",
              [_param("km", w.MU, "1"), _param("kc", w.DAMP, "s^-1")], []),
        _node("oracle", None, "Plant decomposition", loc(w.capture),
              "Measured actuator torque and native acceleration at capture", [], []),
        _node("eso", None, "Extended state observer", loc(w.regulator_rhs),
              "Variant recorded per case",
              [_param(f"beta{k}", b, f"s^-{k}") for k,b in enumerate(w.BETA, 1)], []),
        _node("speed", None, "Speed PI", loc(w.request), "Conditional integral hold",
              [_param("Kp", w.KP, "s^-1"), _param("Ki", w.KI, "s^-2")], []),
        _node("torque", None, "Torque request", loc(w.request), "Eq. 35 or comparison law",
              [_param("b0", w.B0, "rad/s^2/(N*m)")], []),
        _node("foc", None, "Native current PI", loc(w.current_control_step),
              "Direct commutation, decoupling, limits, delayed stationary voltage",
              [_param("Imax", w.CONTROL.current_limit_a, "A"),
               _param("Vbus", w.CONTROL.vdc_v, "V"), _param("T", w.TS, "s")], []),
    ]


def wiring(law, columns, inner):
    if inner:
        owners = dict.fromkeys(w.INNER, "joint")
        owners.update(dict.fromkeys([w.INNER[10], *w.INNER[13:]], "foc"))
        owners["load_nm"] = "load"
        targets = dict(
            id_a=["foc"], iq_a=["foc"], motor_angle_rad=["packet", "foc"],
            load_angle_rad=["packet"], motor_speed_rad_s=["foc"],
            held_alpha_v=["joint"], held_beta_v=["joint"], load_nm=["joint"],
            current_limited=["speed"],
        )
        if law.feed != "bypass":
            targets["te_actual_nm"] = ["oracle"]
    else:
        owners = dict.fromkeys(w.OUTER, "speed")
        owners.update(dict.fromkeys(w.OUTER[:3], "clock"))
        owners.update(dict.fromkeys(w.OUTER[4:6], "td"))
        owners.update(dict.fromkeys(w.OUTER[6:12], "packet"))
        owners.update(command_rad_s="target", motor_actual_rad_s="joint",
                      requested_nm="torque", accepted_nm="foc")
        targets = dict(command_rad_s=["td"], ref_rad_s=["speed"], requested_nm=["foc"],
                       pi_rad_s2=["torque"])
        if law.feed == "bypass":
            targets["secant_rad_s"] = ["speed"]
        else:
            owners.update(dict.fromkeys(w.ADRC, "eso"))
            owners.update(f_rad_s2="force", residual_oracle_rad_s2="oracle")
            targets.update(motor_code_rad=["eso"], residual_speed_rad_s=["force"],
                           residual_accel_rad_s2=["force"], f_rad_s2=["torque", "oracle"],
                           ref_accel_rad_s2=["torque"], accepted_nm=["eso"], z2_rad_s=["speed"],
                           fn_feedback_rad_s2=["torque"])
            if law.feed == "oracle":
                owners.update(fn_feedback_rad_s2="oracle", observer_feed_rad_s2="oracle")
                targets["observer_feed_rad_s2"] = ["eso"]
            elif law.feed == "vibration":
                owners["observer_feed_rad_s2"] = "force"
                targets["observer_feed_rad_s2"] = ["eso"]
    owners["time_s"] = "clock"
    w.require(set(owners) == set(columns), "graph ownership")
    return dict(owners=owners, targets=targets)


def graph(runs):
    owners = {k:v for r in runs.values() for k,v in r["owners"].items()}
    return dict(nodes=[n for n in nodes() if n["id"] in set(owners.values())],
                owners=owners, targets={})


def case_view(runs):
    view = evidence._view(dict(binding="wang", runs=runs, **graph(runs)))
    for signal in view["signals"]:
        col = signal["column"]
        if col == "time_s":
            continue
        if signal["run"].endswith("_inner"):
            if col.startswith("held_"):
                signal["epoch"] = "stationary hold on [t,t+50us)"
            elif col in {"iq_ref_a", "current_limited", "voltage_limited"}:
                signal["epoch"] = "new current PI action at t"
            else:
                signal["epoch"] = "pre-update native state or input at t"
        elif col in w.OUTER[6:12]+["f_rad_s2","residual_oracle_rad_s2"]:
            signal["epoch"] = "captured at capture_s, available at arrival_s"
        else:
            signal["epoch"] = "published at t, pre-update controller state"
    return view


def record():
    source = evidence.provenance("wang")
    pin = hashes()
    direct = w.direct_check()
    data, runs, scenarios = {}, {}, {}
    for name, (mode, rpm) in w.CASES.items():
        print(f"Computing {name}", file=sys.stderr, flush=True)
        law = w.LAWS[mode]
        simulation = w.simulate(mode, rpm)
        check, metrics = checks.inspect(simulation), checks.metrics(simulation)
        status = simulation["status"]
        if status == "completed":
            limited = metrics["current_limited_ticks"] or metrics["voltage_limited_ticks"]
            status = "saturated" if limited else "nominal"
        data[name] = simulation
        pair = {}
        for suffix, table, cols in [("", "outer", w.OUTER+([] if mode=="pi" else w.ADRC)),
                                    ("_inner", "inner", w.INNER)]:
            pair[name+suffix] = dict(
                trace=stream(cols, simulation[table], "solver_samples"), law=mode, rpm=rpm,
                condition=name, status=status, period_s=w.TS if suffix else w.H,
                clock="PI ticks before each physical advance" if suffix else "outer read ticks",
                **wiring(law, cols, bool(suffix)))
        runs.update(pair)
        terminal = dict(zip(w.JOINT_COLUMNS[1:10], simulation["terminal"].tolist(), strict=True))
        scenarios[name] = dict(
            law=mode, rpm=rpm, status=status, metrics=metrics, checks=check,
            streams=list(pair), view=case_view(pair), terminal=terminal,
        )
    for key, case in data.items():
        scenarios[key]["comparison"] = checks.paired(case, data[f"pi_{case['rpm']}"])
    w.require(scenarios["fig6_100"]["status"] == "observer_guard"
              and scenarios["feed_100"]["status"] == "nominal"
              and scenarios["compatible_100"]["status"] == "nominal"
              and scenarios["compatible_1500"]["status"] == "saturated",
              "expected synthetic boundaries absent")
    inputs = w.settings()
    w.require(pin == hashes() and source == evidence.provenance("wang"), "source changed")
    return dict(
        **evidence.BOUNDARY, binding="wang", doi=wang.DOI, url=wang.URL,
        title="Robot Joint Vibration Suppression Method Based on Improved ADRC",
        scope="Closed synthetic speed controller over native current FOC and flexible joint. "
              "Gains, timing, wiring and actuator conventions are experimental.",
        provenance=source, synthetic_pin=pin, settings=inputs,
        settings_sha256=document_hash(inputs),
        runtime=dict(python=platform.python_version(), numpy=np.__version__,
                     scipy=version("scipy"), jsonschema=version("jsonschema")),
        checks=dict(direct_native=direct), scenarios=scenarios, runs=runs, **graph(runs),
        raw_sha256=document_hash({k:v["trace"] for k,v in runs.items()}),
    )


def export(output, verify=False):
    result = record()
    if verify:
        evidence._contents(output, {"ledger", "wang", "summary.json"})
        evidence._contents(output/"ledger", {document_hash(result)+".json"})
    else:
        output.mkdir(parents=True, exist_ok=False)
        (output/"ledger").mkdir()
    record_ledger_object(output/"ledger", result, verify_existing=verify)
    summary = evidence.project(output, result, verify=verify)
    summary.update(doi=wang.DOI, base=MAIN, raw_sha256=result["raw_sha256"],
                   direct_check=result["checks"]["direct_native"],
                   scenarios={k:dict(status=v["status"], law=v["law"], rpm=v["rpm"],
                                     metrics=v["metrics"], comparison=v["comparison"],
                                     streams=v["streams"]) for k,v in result["scenarios"].items()})
    path = output/"summary.json"
    if verify:
        w.require(document_hash(read_json(path)) == document_hash(summary), "wrong summary")
    else:
        _write_json(path, summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    options = parser.parse_args()
    print(json.dumps(export(options.output, options.verify), indent=2, allow_nan=False))
