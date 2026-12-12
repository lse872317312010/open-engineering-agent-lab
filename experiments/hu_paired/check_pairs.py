"""Validate the saved artifacts and compare full independently computed replays."""

import argparse
from dataclasses import asdict
from pathlib import Path

import numpy as np
from paired import CONTRACT, FOLLOWUP, HERE, PLAN, REG, TICKS, check, read, selection, sha

# isort: split
from common import same_report
from verify_pairs import bandwidth, compare, score

REPLAY = read(HERE / "replay-contract.json")


def validate_record(c, row, signal):
    for k, v in asdict(c).items():
        check(v == row[k], "wrong axis " + k)
    check(row["key"] == c.key and row["trace"] == c.key + ".npz", "wrong identity")
    for k, v in {**score(c, signal), **bandwidth(c.direction, row["tune_rad_s"])}.items():
        same_report(row[k], v, k)
    check(
        set(signal)
        == set("speed phase id iq ref bus torque theta ff winding u1a u1b u1c u2a u2b u2c".split()),
        "archive channels",
    )
    import hashlib

    for k in ("u1a", "u1b", "u1c", "u2a", "u2b", "u2c", "ref_q_a", "feedforward_nm"):
        if k in signal:
            check(signal[k].dtype == np.dtype("<u2") and signal[k].max() <= 4096, "counter")
            a = signal[k].astype("<i4")
        else:
            a = np.repeat(signal["ref" if k == "ref_q_a" else "ff"], 20)
        check(
            row["arrays"][k] == [a.dtype.str, TICKS, hashlib.sha256(a.tobytes()).hexdigest()],
            "issued " + k,
        )
    check(len(row["arrays"]) == 73, "missing raw hashes")
    check(
        row["faraday_wb"] <= 3e-10
        and row["momentum_rad_s"] <= 3e-7
        and row["work_residual_j"] <= 1e-7
        and max(row["dc_balance_j"], row["heat_balance_j"]) <= 1e-8,
        "balance",
    )
    ok = (
        row["monotone"]
        and row["phase_review_pass"]
        and row["speed_pass"]
        and row["late_deg"] >= 360
    )
    check(ok == row["passed"], "joint gate")
    if c.anchor:
        v = row["anchor"]
        check(v["key"] == c.key and v["ticks"] == c.anchor, "anchor identity")
        same = all(
            v["reference"][k] == v["accelerated"][k] for k in ("speed_pass", "phase_review_pass")
        )
        check(
            v["passed"]
            == (same and v["max_speed_delta_rad_s"] <= 0.01 and v["peak_delta_a"] <= 0.03),
            "reference gate",
        )


def validate(folder, block=None):
    report = read(folder / "report.json")
    extra = block in ("C", "G")
    check(
        report["contract"] == sha(FOLLOWUP if extra else CONTRACT)
        and report["schema"] == (REG if extra else PLAN)["schema"],
        "protocol mismatch",
    )
    rows = report["cases"]
    selected = selection(block)
    check(len(rows) == len(selected) > 0, "incomplete matrix")
    for c, r in zip(selected, rows, strict=True):
        path = folder / (c.key + ".npz")
        check(sha(path) == r["sha256"], "trace digest")
        with np.load(path, allow_pickle=False) as z:
            validate_record(c, r, dict(z))
    expected = compare(rows) if not block else []
    same_report(report["comparisons"], expected)
    check(
        report["transfer"]
        == bool(not block and all(r["anchor"]["passed"] for r in rows if "anchor" in r)),
        "transfer gate",
    )
    print("Audited", len(rows), "saved records and", len(expected), "comparisons")
    return report


def reproduce(folder, expected, block=None, portable=False):
    actual = validate(folder, block)
    baseline = read(expected / "report.json")
    rows = [r for r in baseline["cases"] if not block or r["key"].startswith(block)]
    different = 0
    for a, b in zip(actual["cases"], rows, strict=True):
        if a["arrays"] != b["arrays"]:
            different += 1
        if portable:
            for k in REPLAY["flags"] + ["key"]:
                check(a[k] == b[k], a["key"] + " changed " + k)
            for k, tol in REPLAY["max_abs"].items():
                check(abs(a[k] - b[k]) <= tol, a["key"] + " changed " + k)
            if "anchor" in b:
                check(a["anchor"]["passed"] == b["anchor"]["passed"], "anchor changed")
        else:
            check(a == b, "exact replay mismatch " + a["key"])
    if not block and not portable:
        check(actual == baseline, "full experiment differs")
    print("Different raw fingerprints", different, "of", len(rows), "records")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--expected", type=Path)
    cli.add_argument("--block")
    cli.add_argument("--portable", action="store_true")
    a = cli.parse_args()
    if a.expected:
        reproduce(a.folder, a.expected, a.block, a.portable)
    else:
        validate(a.folder, a.block)
