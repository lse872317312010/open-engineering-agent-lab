"""Optional same-binary, different-host pulse witness; not a controller benchmark."""

import argparse
import csv
import hashlib
import json
import math
import shutil
import sys
import tempfile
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


def read_json(path):
    """Reject ambiguous evidence before comparing fields or selecting a host."""
    def unique_object(pairs):
        values = {}
        for key, value in pairs:
            if key in values:
                raise ValueError("duplicate field in joint pulse evidence")
            values[key] = value
        return values

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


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


def build_fixture(out):
    sys.path.insert(0, str(ROOT / "benchmarks"))
    from validate_joint_fmi import OUT, build

    _, provenance = build()
    out.mkdir(parents=True, exist_ok=True)
    archive = out / FMU_NAME
    shutil.copyfile(OUT / FMU_NAME, archive)
    if sha256(archive) != provenance["fmu_sha256"]:
        raise ValueError("archive copy does not match the built FMU")
    write_json(out / "fixture.json", FIXTURE)
    write_json(out / "fmu-build.json", provenance)


def run_open(bundle, out):
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "fmpy-witness.json", {"host": "fmpy", "passed": False})
    verify(bundle)
    sys.path.insert(0, str(ROOT / "benchmarks"))
    from fmpy import extract
    from validate_joint_fmi import slave

    with tempfile.TemporaryDirectory() as work:
        extracted = extract(str(bundle / FMU_NAME), unzipdir=work)
        for name, delay in (("fmpy", 0), ("fmpy-delayed", FIXTURE["delay_ticks"])):
            with (out / f"{name}.csv").open("w", newline="", encoding="utf-8") as stream:
                writer = csv.writer(stream)
                writer.writerow(FIELDS)
                writer.writerows(open_trace(slave(extracted, name=name), delay))
    receipt = record_host(bundle, out, "fmpy")
    write_json(out / "fmpy-timing.json", receipt["timing"])


def prepare(out):
    """Preserve the previous combined local invocation."""
    build_fixture(out)
    run_open(out, out)


def verify(bundle, expected_commit=None):
    provenance = read_json(bundle / "fmu-build.json")
    if sha256(bundle / FMU_NAME) != provenance["fmu_sha256"]:
        raise ValueError("FMU SHA-256 changed across hosts")
    if read_json(bundle / "fixture.json") != FIXTURE:
        raise ValueError("fixture differs from the frozen pulse and clock")
    if expected_commit is not None and provenance["code_commit"] != expected_commit:
        raise ValueError("FMU build belongs to another source checkout")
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


def host_evidence(bundle, out, host):
    provenance = verify(bundle)
    paths = (out / f"{host}.csv", out / f"{host}-delayed.csv")
    raw = {path.name: sha256(path) for path in paths}
    runtime = None
    if host == "simulink":
        metadata = out / "simulink.json"
        runtime = read_json(metadata)
        if runtime.get("arch") != "glnxa64" or runtime.get("release") != "2026a":
            raise ValueError(f"unexpected MATLAB runtime: {runtime}")
        warnings = runtime.get("simulation_warning_counts")
        if not isinstance(warnings, list) or len(warnings) != 2 or any(
            type(count) is not int or count != 0 for count in warnings
        ):
            raise ValueError("Simulink archive must record zero warnings in both simulations")
        raw[metadata.name] = sha256(metadata)
    aligned = validate_trace(paths[0], 0)
    delayed = validate_trace(paths[1], FIXTURE["delay_ticks"])
    receipt = {
        "passed": True,
        "host": host,
        "fmu_sha256": provenance["fmu_sha256"],
        "code_commit": provenance["code_commit"],
        "fixture_sha256": sha256(bundle / "fixture.json"),
        "payload_sha256": raw,
        "timing": timing_witness(aligned, delayed),
        "runtime": runtime,
    }
    return receipt, (aligned, delayed)


def record_host(bundle, out, host):
    path = out / f"{host}-witness.json"
    write_json(path, {"host": host, "passed": False})
    receipt, _ = host_evidence(bundle, out, host)
    write_json(path, receipt)
    return receipt


def compare(bundle, out, fmpy_dir=None, report_path=None):
    # Legacy archives place the open traces in the fixture directory. New,
    # separately produced artifacts must also pass the host-receipt check.
    path = report_path if report_path is not None else out / "parity.json"
    write_json(path, {"passed": False})
    split = fmpy_dir is not None
    if not split:
        fmpy_dir = bundle
    matlab, m = host_evidence(bundle, out, "simulink")
    open_host, f = host_evidence(bundle, fmpy_dir, "fmpy")
    if split:
        for directory, host in ((out, matlab), (fmpy_dir, open_host)):
            receipt = read_json(directory / f"{host['host']}-witness.json")
            if receipt.get("passed") is not True or receipt != host:
                raise ValueError(f"host receipt differs from raw evidence: {host['host']}")
    errors = {"aligned": max_state_errors(f[0], m[0]),
              "-delayed": max_state_errors(f[1], m[1])}
    passed = all(value <= STATE_TOL for group in errors.values() for value in group.values())
    report = {"passed": passed, "fmu_sha256": matlab["fmu_sha256"],
              "git_sha": matlab["code_commit"], "fixture": FIXTURE, "runtime": matlab["runtime"],
              "max_errors": errors, "negative_control": matlab["timing"],
              "host_state_tolerance": STATE_TOL}
    write_json(path, report)
    print(json.dumps(report, indent=2, allow_nan=False))
    if not passed:
        raise ValueError("Simulink/FMPy parity failed; no backend substitution")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode",
        choices=("prepare", "build-fixture", "verify", "run-open", "check-simulink", "compare"),
    )
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--fmpy-dir", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--expected-commit")
    args = parser.parse_args()
    if args.mode == "prepare":
        prepare(args.bundle)
    elif args.mode == "build-fixture":
        build_fixture(args.bundle)
    elif args.mode == "verify":
        verify(args.bundle, args.expected_commit)
    elif args.output is None:
        parser.error(f"{args.mode} requires --output")
    elif args.mode == "run-open":
        run_open(args.bundle, args.output)
    elif args.mode == "check-simulink":
        record_host(args.bundle, args.output, "simulink")
    else:
        compare(args.bundle, args.output, args.fmpy_dir, args.report)


if __name__ == "__main__":
    main()
