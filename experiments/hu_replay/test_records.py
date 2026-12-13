"""Fault injections using genuine, already computed trajectories."""

import sys
from copy import deepcopy
from pathlib import Path

import numpy as np
from analyze import verify
from isolates import N
from matrix import groups
from rescore import match, read
from review_angle import refusal


def run(folder):
    d = read(folder / "review.json")
    by = {v["row"]["key"]: v for v in d["records"]}
    closed, _, matrix = next(groups(d["settings"], d["pair"]))
    a, r, b, _, _ = next(iter(matrix.values()))
    noise = np.random.default_rng(a.seed).integers(-1, 2, (N, 4)).astype("<i4")
    noise[0] = 0
    source = verify(folder, a, by[a.key], None, noise, True)
    for cell, field, bad in (
        (a, "initial_word", [1, 2, 3]),
        (a, "joint_pass", not by[a.key]["row"]["joint_pass"]),
        (r, "origin", r.n),
        (b, "trace", a.key + ".npz"),
    ):
        v = deepcopy(by[cell.key])
        v["row"][field] = bad
        refusal(verify, folder, cell, v, None if cell == a else source, noise, True)
    for key in ("sha256", "overridden"):
        entry = deepcopy(by[r.key])
        entry["aux"][key] = None
        refusal(verify, folder, r, entry, source, noise, True)
    refusal(verify, folder, b, by[b.key], dict(source, row=by[closed[-1].key]["row"]), noise, True)
    bad = deepcopy(d)
    bad["blocks"][0]["pairs"][0]["metrics"]["worst_rms_rad_s"]["screen"] = "invalid"
    refusal(match, bad, d, True)
    refusal(match, bad, d, False)
    print("Passed waveform, input, origin, lock, gate and stale decision controls")


if __name__ == "__main__":
    run(Path(sys.argv[1]))
