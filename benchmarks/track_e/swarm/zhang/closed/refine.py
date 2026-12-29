"""Halve RK4 intervals only, preserving controller periods, limits and input edges."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from assess import audit, metrics
from drive import COLUMNS, DT, MAIN, H, N, require, run

from oeal.paper_pipeline import _write_json

SELECT = ("equal", "current", "undervoltage", "high_speed")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def create(output):
    output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).resolve()
    files = [source, source.with_name("drive.py"), source.with_name("assess.py")]
    record = dict(base=MAIN, clock_s=H, fine_step_s=DT/2, coarse_step_s=DT,
                  raw_columns=COLUMNS, source_sha256={f.name: sha(f) for f in files}, runs={})
    for label in SELECT:
        key = label+"_ipf"
        fine = run(label, "ipf", step=DT/2)
        path = output/(key+".npz")
        np.savez_compressed(path, samples=fine)
        record["runs"][key] = dict(npz=path.name, npz_sha256=sha(path),
                                   checks=audit(fine, label, "ipf"),
                                   metrics=metrics(fine, label, "ipf"))
    _write_json(output/"result.json", record)
    return record


def compare(output, against):
    doc = json.loads((output/"result.json").read_bytes())
    source = Path(__file__).resolve()
    files = [source, source.with_name("drive.py"), source.with_name("assess.py")]
    require(doc["source_sha256"] == {f.name: sha(f) for f in files}
            and doc["base"] == MAIN and doc["raw_columns"] == COLUMNS
            and (doc["clock_s"], doc["fine_step_s"], doc["coarse_step_s"]) == (H, DT/2, DT)
            and set(doc["runs"]) == {label+"_ipf" for label in SELECT}, "refinement identity")
    base = against/"result.json"
    primary = json.loads(base.read_bytes())
    result = dict(base=MAIN, fine_metadata_sha256=sha(output/"result.json"),
                  coarse_metadata_sha256=sha(base), runs={})
    for label in SELECT:
        key = label+"_ipf"
        part = "normal" if label == "equal" else "stress"
        fine_record = doc["runs"][key]
        fine_path = output/(key+".npz")
        coarse_path = against/part/"zhang"/(key+".csv")
        item = primary["partitions"][part]["runs"][key]
        require(fine_record["npz"] == fine_path.name
                and sha(fine_path) == fine_record["npz_sha256"]
                and sha(coarse_path) == item["trace"]["csv_sha256"], "raw digest")
        with np.load(fine_path, allow_pickle=False) as data:
            require(data.files == ["samples"], "array selection")
            fine = data["samples"]
        coarse = np.loadtxt(coarse_path, delimiter=",", skiprows=1)
        require(audit(fine, label, "ipf") == fine_record["checks"]
                and metrics(fine, label, "ipf") == fine_record["metrics"]
                and coarse.shape == fine.shape == (N+1, len(COLUMNS)), "fine run mismatch")
        delta = dict(zip(COLUMNS, np.max(abs(coarse-fine), axis=0).tolist(), strict=True))
        require(max(delta.values()) < 1e-6 and delta["time_s"] == 0.
                and delta["current_limited"] == delta["voltage_limited"] == 0.,
                "time step sensitivity exceeds threshold")
        result["runs"][key] = dict(max_abs_by_column=delta, rows=N+1)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--against", type=Path)
    p.add_argument("--report", type=Path)
    p.add_argument("--verify", action="store_true")
    opts = p.parse_args()
    if bool(opts.against) != bool(opts.report) or (opts.verify and not opts.against):
        p.error("--against and --report must be supplied together for comparisons")
    if opts.against:
        data = compare(opts.output, opts.against)
        if opts.verify:
            require(json.loads(opts.report.read_bytes()) == data, "comparison changed")
        else:
            _write_json(opts.report, data)
    else:
        data = create(opts.output)
    print(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2))
