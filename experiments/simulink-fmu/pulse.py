"""Optional same-binary, different-host pulse witness; not a controller benchmark."""

import argparse
import csv
import hashlib
import json
import math
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FMU_NAME = "oeal-joint.fmu"
FIXTURE = {"dt_s": 5e-6, "ticks": 300, "on_tick": 10, "off_tick": 50, "delay_ticks": 10}
FIELDS = ("time_s", "vq_v", "id_a", "iq_a", "shaft_nm")
STATE_FIELDS = FIELDS[2:]
STATE_TOL = 1e-8


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def input_at(tick, delay=0):
    return float(FIXTURE["on_tick"] + delay <= tick < FIXTURE["off_tick"] + delay)


def write_json(path, result):
    path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def open_trace(model, delay):
    dt = FIXTURE["dt_s"]
    stop_tick = FIXTURE["ticks"]
    model.instantiate()
    try:
        model.setupExperiment(startTime=0.0, stopTime=dt * stop_tick)
        model.enterInitializationMode()
        model.setReal([16], [dt])
        model.exitInitializationMode()
        for i in range(stop_tick + 1):
            vq = input_at(i, delay)
            yield (i * dt, vq, *model.getReal([0, 1, 17]))
            if i < stop_tick:
                model.setReal([12, 13, 14, 15], [0.0, vq, 0.0, 0.0])
                model.doStep(currentCommunicationPoint=i * dt, communicationStepSize=dt)
        model.terminate()
    finally:
        model.freeInstance()


def prepare(out):
    sys.path.insert(0, str(ROOT / "benchmarks"))
    from validate_joint_fmi import OUT, build, slave

    extracted, provenance = build()
    out.mkdir(parents=True, exist_ok=True)
    archive = out / FMU_NAME
    shutil.copyfile(OUT / FMU_NAME, archive)
    if sha256(archive) != provenance["fmu_sha256"]:
        raise ValueError("archive copy does not match the built FMU")
    write_json(out / "fixture.json", FIXTURE)
    write_json(out / "fmu-build.json", provenance)
    for name, delay in (("fmpy", 0), ("fmpy-delayed", FIXTURE["delay_ticks"])):
        with (out / f"{name}.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(FIELDS)
            writer.writerows(open_trace(slave(extracted, name=name), delay))
    aligned = validate_trace(out / "fmpy.csv", 0)
    delayed = validate_trace(out / "fmpy-delayed.csv", FIXTURE["delay_ticks"])
    write_json(out / "fmpy-timing.json", timing_witness(aligned, delayed))


def verify(bundle):
    provenance = json.loads((bundle / "fmu-build.json").read_text(encoding="utf-8"))
    if sha256(bundle / FMU_NAME) != provenance["fmu_sha256"]:
        raise ValueError("FMU SHA-256 changed across hosts")
    if json.loads((bundle / "fixture.json").read_text(encoding="utf-8")) != FIXTURE:
        raise ValueError("fixture differs from the frozen pulse and clock")
    return provenance


def validate_trace(path, delay):
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.reader(stream)
        if tuple(next(reader, ())) != FIELDS:
            raise ValueError(f"unexpected columns: {path}")
        rows = [tuple(map(float, row)) for row in reader]
    if len(rows) != FIXTURE["ticks"] + 1:
        raise ValueError(f"wrong row count: {path}")
    for i, row in enumerate(rows):
        if len(row) != len(FIELDS) or not all(math.isfinite(v) for v in row):
            raise ValueError(f"invalid data row {i}: {path}")
        if abs(row[0] - i * FIXTURE["dt_s"]) > 2e-12:
            raise ValueError(f"wrong timestamp at tick {i}: {path}")
        if row[1] != input_at(i, delay):
            raise ValueError(f"wrong voltage edge at tick {i}: {path}")
    return rows


def max_state_errors(a, b):
    rows = list(zip(a, b, strict=True))
    return {name: max(abs(x[k] - y[k]) for x, y in rows)
            for k, name in enumerate(STATE_FIELDS, 2)}


def timing_witness(aligned, delayed):
    i = FIXTURE["on_tick"] + FIXTURE["delay_ticks"]
    q0, q1 = aligned[i][3], delayed[i][3]
    if abs(q0 - 0.061875) > 1e-6 or abs(q1) > 1e-10:
        raise ValueError(f"pulse phase witness failed at 100 us: {q0:.12g}, {q1:.12g} A")
    errors = max_state_errors(aligned, delayed)
    if errors["iq_a"] <= STATE_TOL:
        raise ValueError("the extra delay did not break parity")
    return {"time_s": aligned[i][0], "iq_a_aligned": q0, "iq_a_delayed": q1,
            "delay_s": FIXTURE["dt_s"] * FIXTURE["delay_ticks"], "max_errors": errors}


def compare(bundle, out):
    provenance = verify(bundle)
    runtime = json.loads((out / "simulink.json").read_text(encoding="utf-8"))
    if runtime.get("arch") != "glnxa64" or runtime.get("release") != "2026a":
        raise ValueError(f"unexpected MATLAB runtime: {runtime}")
    aligned, delayed = [], []
    errors = {}
    for suffix, delay, pair in (("", 0, aligned), ("-delayed", FIXTURE["delay_ticks"], delayed)):
        pair.extend((validate_trace(bundle / f"fmpy{suffix}.csv", delay),
                     validate_trace(out / f"simulink{suffix}.csv", delay)))
        errors[suffix or "aligned"] = max_state_errors(*pair)
    report = {"fmu_sha256": provenance["fmu_sha256"], "git_sha": provenance["code_commit"],
              "fixture": FIXTURE, "runtime": runtime, "max_errors": errors,
              "negative_control": timing_witness(aligned[1], delayed[1]),
              "host_state_tolerance": STATE_TOL}
    write_json(out / "parity.json", report)
    print(json.dumps(report, indent=2, allow_nan=False))
    if any(value > STATE_TOL for group in errors.values() for value in group.values()):
        raise ValueError("Simulink/FMPy parity failed; no backend substitution")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "verify", "compare"))
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.mode == "prepare":
        prepare(args.bundle)
    elif args.mode == "verify":
        verify(args.bundle)
    elif args.output is None:
        parser.error("compare requires --output")
    else:
        compare(args.bundle, args.output)


if __name__ == "__main__":
    main()
