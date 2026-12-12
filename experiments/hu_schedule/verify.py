"""Independent replay check for the two fixed clock fixtures (not arbitrary user experiments)."""

import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
from zipfile import ZipFile

import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "hu_device" / "evidence"
APP = HERE / "controller-clock.zip"


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def require(ok, key):
    if not ok:
        raise ValueError(key)


def baseline_csv(dest):
    trace = "feedback-j2000-Cr40423-3ph-i200-1.npz"
    with (
        ZipFile(BASE / "feedback/replay.zip") as z,
        np.load(io.BytesIO(z.read("expected/device/" + trace)), allow_pickle=False) as r,
        dest.open("x") as f,
    ):
        cols = ["adc_time_ns", "release_ns", "compute_ns"]
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["k", *cols])
        w.writerows(zip(range(40860), *(r[k] for k in cols), strict=True))


def verify(folder, baseline, portable):
    result = json.loads((folder / "result.json").read_bytes())
    require(result["adapter_sha256"] == sha(APP), "adapter digest")
    require(result["clock_sha256"] == sha(folder / "clock.csv"), "clock digest")
    require(result["kit_sha256"] == sha(BASE / "replay.zip"), "plant digest")
    require(
        result["evidence_level"] == "model_simulated"
        and result["input_type"] == "external_schedule_unverified",
        "claim",
    )
    with ZipFile(BASE / "replay.zip") as kit:
        old = json.loads(kit.read("expected/device/report.json"))["cases"]
        replay = json.loads(kit.read("experiments/hu_paired/replay-contract.json"))
    references = (
        {r["key"]: r for r in old}
        if baseline
        else {r["key"]: r for r in json.loads((HERE / "example.json").read_bytes())["cases"]}
    )
    k = np.arange(40860)
    missed = np.zeros(40860, dtype=bool) if baseline else np.isin(k % 1000, [220, 221])
    require(result["clock"]["misses"] == int(missed.sum()), "missed count")
    require(result["clock"]["ties"] == (0 if baseline else 41), "ties")
    require(result["both_grids_pass"] == baseline, "combined gate")
    require([r["n"] for r in result["cases"]] == [1, 2], "both grids")
    for row in result["cases"]:
        ref = references[row["key"]]
        require(row["profile"] == "external" and row["arm"] == "feedback", "source")
        require(row["direction"] == -1 and row["inner"] == "hu_dual", "fixture")
        require(row["passed"] and row["timing_pass"] == row["joint_pass"] == baseline, "decisions")
        path = folder / (row["key"] + ".npz")
        require(sha(path) == row["sha256"], "waveform hash")
        with np.load(path, allow_pickle=False) as z:
            require(np.array_equal(z["missed"], missed), "events")
            require(np.array_equal(z["owner"], k - missed), "source tick")
            require(np.array_equal(z["slot"], 1 + missed), "source word")
            if not baseline:
                delta = np.where(k == 0, 0, (137 * k) % 5001 - 2500)
                require(
                    np.array_equal(z["adc_time_ns"], np.maximum(0, k * 50000 - 25000) + delta),
                    "nanosecond offset",
                )
                require(np.array_equal(z["slack_ns"][219:222], [1, 0, -1]), "strict boundary")
            for phase in "abc":
                expected = np.where(missed, np.roll(z["u2" + phase], 1), z["u1" + phase])
                require(np.array_equal(expected, z["latch_" + phase]), "latched compare")
            require(
                abs(np.sum(z["series_w"] + z["switch_w"]) * 5e-5 - row["device_j"]) < 1e-10,
                "power ledger",
            )
        require(set(row["arrays"]) == set(ref["arrays"]) and len(row["arrays"]) == 93, "schema")
        different = [k for k, v in ref["arrays"].items() if row["arrays"][k] != v]
        if baseline:
            require(set(different) == set(row["parent_differences"]), "reported differences")
        if portable:
            for name in [
                "release_ns",
                "compute_ns",
                "adc_time_ns",
                "jitter_ns",
                "slack_ns",
                "missed",
            ]:
                require(name not in different, "changed input")
            for name in replay["flags"]:
                require(row[name] == ref[name], name)
            for name, limit in replay["max_abs"].items():
                require(math.isclose(ref[name], row[name], rel_tol=0, abs_tol=limit), name)
        else:
            require(not different and ref["sha256"] == row["sha256"], "fixture mismatch")
        print(row["key"], "different raw digests", different)


def sample_archive():
    with ZipFile(HERE / "sample-run.zip") as f:
        info = f.read("result.json")
        require(info == (HERE / "example.json").read_bytes(), "sample record")
        r = json.loads(info)
        require(hashlib.sha256(f.read("clock.csv")).hexdigest() == r["clock_sha256"], "input data")
        require(len(f.namelist()) == 4, "unexpected ZIP members")
        for row in r["cases"]:
            require(
                hashlib.sha256(f.read(row["trace"])).hexdigest() == row["sha256"], "example wave"
            )


if __name__ == "__main__":
    sample_archive()
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--export", type=Path)
    cli.add_argument("--baseline", type=Path)
    cli.add_argument("--example", type=Path)
    cli.add_argument("--portable", action="store_true")
    args = cli.parse_args()
    if args.export:
        baseline_csv(args.export)
    for directory, base in ((args.baseline, True), (args.example, False)):
        if directory:
            verify(directory, base, args.portable)
