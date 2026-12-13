"""Locate the first physical transition independently of control-tick interpolation.

This read-only audit runs in a temporary, already authenticated release tree. The
additional event times are descriptive. They do not introduce a decision rule.
"""

import json
import sys
from pathlib import Path

import numpy as np
from analyze import integer_gates
from isolates import discrepancy, require
from matrix import load_npz
from refinement import reconstruct

HALF = 819200
COLUMNS = ("adc_time_ns", "release_ns", "compute_ns", "slack_ns", "owner", "slot") + tuple(
    prefix + p for prefix in ("u1", "u2", "latch_") for p in "abc"
)


def change(t, x, y):
    if x == y:
        return None
    return dict(units=int(t), left=int(x), right=int(y))


def first_distinct(a, x, b, y):
    """Compare actual steps at the union of event starts, incl. skipped/no-op cuts."""
    require(a.size == x.size and b.size == y.size and a[-1] == b[-1], "event grids")
    if x[0] != y[0]:
        return change(0, x[0], y[0])
    i = np.flatnonzero(x[1:] != x[:-1])
    j = np.flatnonzero(y[1:] != y[:-1])
    count = min(len(i), len(j))
    unequal = np.flatnonzero(
        (a[i[:count]] != b[j[:count]]) | (x[i[:count] + 1] != y[j[:count] + 1])
    )
    if not unequal.size and len(i) == len(j):
        return None
    k = unequal[0] if unequal.size else count
    t = min(a[i[k]] if k < len(i) else a[-1], b[j[k]] if k < len(j) else b[-1])
    ans = change(t, x[np.searchsorted(a, t, side="right")], y[np.searchsorted(b, t, side="right")])
    require(ans is not None, "event transition mismatch")
    return ans


def first_at_lattice(coarse, target, entry):
    x = coarse["rails"].repeat(2)
    y = target["rails"]
    end = target["end"]
    require(np.array_equal(coarse["end"], end[1::2]), "different fixed dwell grid")
    require(discrepancy(x, y, end) == entry, "fixed rail event")
    require(not np.any((x ^ y) & (7 ^ target["blank"])), "changed outside dead time")
    i = entry["first"]
    if i is None:
        return None
    start = int(end[i - 1]) if i else 0
    return dict(
        **change(start, x[i], y[i]),
        stop_units=int(end[i]),
        command=int(target["command"][i]),
        blank=int(target["blank"][i]),
    )


def physical(a, b, stamp):
    def difference(kind):
        v = first_distinct(a["end"], a[kind], b["end"], b[kind])
        if v is not None:
            require(stamp is not None and v["units"] >= stamp, "plant changed before latch")
        return v

    result = {key: difference(key) for key in ("command", "blank", "rails")}
    cmd, rails = result["command"], result["rails"]
    if rails is not None:
        require(cmd is not None and rails["units"] >= cmd["units"], "rails before command")
    return result


def digital(a, d, event):
    k, h = event["first_issue"], event["first_applied_half"]
    if k is None:
        require(h is None, "unissued compare")
        return dict(issue=None, latched=None)
    start = 50000 * k + int(a["release_ns"][k])
    ready = start + int(a["compute_ns"][k])
    require(
        int(a["adc_time_ns"][k]) + (2500 if k else 0) <= start <= ready,
        "aperture before task",
    )
    require(all(t["stamp_ns"] <= start for t in event["thresholds"]), "late sample")
    issue = dict(start_ns=start, ready_ns=ready, slack_ns=int(a["slack_ns"][k]))
    if h is None:
        return dict(issue=issue, latched=None)
    tick = h // 2
    name, index = ("latch_", tick) if h % 2 else ("u2", tick - 1)
    owner = int(a["owner"][tick]) if h % 2 else tick - 1
    slot = int(a["slot"][tick]) if h % 2 else 2
    require(owner >= k and ready <= h * 25000, "premature PWM")
    pair = [[int(z[name + p][index]) for p in "abc"] for z in (a, d)]
    require(pair[0] != pair[1], "no compare difference at first applied half")
    return dict(
        issue=issue,
        latched=dict(units=h * HALF, owner=owner, slot=slot, left=pair[0], right=pair[1]),
    )


def decode(folder, entry):
    r, aux = entry["row"], entry["aux"]
    z = load_npz(folder / r["trace"], r["sha256"], COLUMNS)
    z.update(load_npz(folder / aux["file"], aux["sha256"], ("rails",)))
    end = reconstruct(r, z)
    _, cmd, blank = integer_gates(r, z, end)
    return dict(z, end=end, command=cmd, blank=blank)


def analyze_arm(folder, arm, records):
    a, b, c, d = (decode(folder, records[arm["cases"][k]]) for k in "ABCD")
    times = digital(a, d, arm["events"])
    first = times["latched"]
    stamp = first["units"] if first is not None else None
    # Compare A to B at identical coarse words. Compare C to D at fine words.
    # On one grid, changing only the word sequence gives B->D or A->C.
    return dict(
        **times,
        fixed_coarse=first_at_lattice(a, b, arm["forward_rails"]),
        fixed_fine=first_at_lattice(c, d, arm["reverse_rails"]),
        fine_response=physical(b, d, stamp),
        coarse_response=physical(a, c, stamp),
    )


def timeline(folder):
    d = json.loads((folder / "review.json").read_bytes())
    records = {v["row"]["key"]: v for v in d["records"]}
    events = {}
    for block in d["blocks"]:
        for pair in block["pairs"]:
            for arm in pair["arms"].values():
                events[arm["cases"]["B"]] = analyze_arm(folder, arm, records)
    return dict(schema="oeal.hu.replay.events.v1", half_units=HALF, half_ns=25000, by_pwm=events)


if __name__ == "__main__":
    data = timeline(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
