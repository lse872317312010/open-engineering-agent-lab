"""Independent reconstruction and decision replay for the four-grid experiment."""

import sys
from pathlib import Path

import numpy as np
from margin_review import alignment, inputs
from refine_run import cells, identity
from refinement import (
    GRIDS,
    PRIMARY,
    ROOT,
    axes,
    classify,
    first_change,
    persist,
    reconstruct,
    require,
)
from review_angle import compare, controls, effect, plan, read, record, refusal, sha, write

REF = {r["key"]: r for r in read(ROOT / "controls.json")}
RETAIN = ("speed", "adc_a", "adc_b", "adc_bus", "latch_a", "latch_b", "latch_c")


def against_parent(r, portable):
    if r["key"] not in REF:
        return
    expected = REF[r["key"]]
    actual = r.copy()
    actual.pop("lattice")
    if not portable:
        require(actual == expected, "v80 control drift " + r["key"])
    else:
        base = dict(identity({}), comparisons=[])
        compare(dict(base, cases=[actual]), dict(base, cases=[expected]), True)


def diagnostic(a, b, signals):
    x, y = signals[a["key"]], signals[b["key"]]
    k1, t1 = first_change(x, y, RETAIN[1:4])
    k2, t2 = first_change(x, y, RETAIN[4:7])
    difference = x["speed"] - y["speed"]
    return dict(
        inner=a["inner"],
        grids=[a["n"], b["n"]],
        first_adc=k1,
        adc_count=t1,
        first_latch=k2,
        latch_count=t2,
        window_shift=b["worst_start_tick"] - a["worst_start_tick"],
        peak_speed_difference_rad_s=float(np.max(np.abs(difference))),
        peak_difference_tick=int(np.argmax(np.abs(difference))),
        rms_speed_difference_rad_s=float(np.sqrt(np.mean(difference**2))),
    )


def block(rows, signals):
    require(len(rows) == 8 and len({r["key"] for r in rows}) == 8, "block coverage")
    pi, hu = rows[:4], rows[4:]
    for arm, key in ((pi, "pi"), (hu, "hu_dual")):
        require(
            tuple(r["n"] for r in arm) == GRIDS and all(r["inner"] == key for r in arm), "bad grid"
        )
    r = pi[0]
    shared = ("seed", "direction", "initial_mdeg", "profile", "resistance")
    require(all(v[k] == r[k] for v in rows for k in shared), "unmatched block")
    screens = []
    for i in range(3):
        a, b = pi[i : i + 2], hu[i : i + 2]
        eligible = all(v["joint_pass"] for v in a + b)
        metrics = {}
        for key in plan["metrics"]:
            left, right = ([v[key] for v in side] for side in (a, b))
            result = effect(left, right)
            require(classify(left, right) == result["direction"], "effect disagreement")
            metrics[key] = result
        screens.append(
            dict(
                axis="inner",
                grids=list(GRIDS[i : i + 2]),
                baseline=[v["key"] for v in a],
                candidate=[v["key"] for v in b],
                metrics=metrics,
                eligible=eligible,
                verdict=metrics[PRIMARY]["direction"] if eligible else "ineligible",
                changes=[diagnostic(*arm, signals) for arm in (a, b)],
            )
        )
    passed = all(v["joint_pass"] for v in rows)
    votes = [s["verdict"] for s in screens]
    result = persist(votes, passed)
    speeds = {k: v["speed"] for k, v in signals.items()}
    return dict(
        seed=r["seed"],
        direction=r["direction"],
        initial_mdeg=r["initial_mdeg"],
        keys=[v["key"] for v in rows],
        screens=screens,
        eligible=passed,
        fine=result,
        all_agree=result in ("higher", "lower") and votes[0] == result,
        alignment=[alignment(a, b, speeds) for a, b in zip(pi, hu, strict=True)],
    )


def summary(rows, blocks, settings):
    limiting = {}
    for k, limit, sign in (
        (PRIMARY, 0.12, 1),
        ("worst_peak_rad_s", 0.2, 1),
        ("peak_phase_a", 0.95, 1),
        ("late_deg", 1080, -1),
        ("min_slack_ns", 0, -1),
    ):
        r = max(rows, key=lambda x: x[k] * sign)
        limiting[k] = dict(key=r["key"], value=r[k], headroom=sign * (limit - r[k]))
    forward = [b for b in blocks if b["direction"] == 1]
    return dict(
        cases=len(rows),
        joint_passes=sum(r["joint_pass"] for r in rows),
        controls=sum(r["key"] in REF for r in rows),
        limiting=limiting,
        steps=sum(r["edge_count"] for r in rows),
        windows=sum(r["windows"] for r in rows),
        forward_repeat=None
        if settings
        else len(forward) == 3 and all(b["fine"] == "lower" for b in forward),
    )


def score(out, req):
    settings = req["settings"]
    doc = read(out / "report.json")
    rows = doc.pop("cases")
    require(doc == identity(settings), "study identity")
    expected = cells(settings)
    require(len(rows) == len(expected) == 8 * len(axes(settings)), "coverage")
    blocks = []
    signals = {}
    for i, (c, r) in enumerate(zip(expected, rows, strict=True)):
        path = out / (c.key + ".npz")
        require(sha(path) == r["sha256"], "file hash " + c.key)
        inputs(c, r)
        with np.load(path, allow_pickle=False) as f:
            z = dict(f)
        record(c, r, z, req["portable"])
        reconstruct(r, z)
        against_parent(r, req["portable"])
        if i == 0:
            controls(c, r, z, req["portable"])
            refusal(reconstruct, {**r, "n": 8}, z)
            refusal(
                reconstruct, {**r, "lattice": {**r["lattice"], "end_units_sha256": "0" * 64}}, z
            )
            refusal(inputs, c, {**r, "arrays": {**r["arrays"], "adc_time_ns": None}})
        signals[c.key] = {k: z[k] for k in RETAIN}
        if i % 8 == 7:
            part = rows[i - 7 : i + 1]
            blocks.append(block(part, signals))
            if i == 7:
                refusal(block, part[:-1], signals)
                refusal(block, part[:-1] + [part[0]], signals)
                refusal(block, [{**part[0], "seed": c.seed ^ 1}] + part[1:], signals)
            signals.clear()
    return dict(**doc, cases=rows, blocks=blocks, summary=summary(rows, blocks, settings))


def compare_review(actual, ref, portable):
    settings = actual["settings"]
    if "block" in settings and not ref["settings"]:
        i = settings["block"]
        rows = ref["cases"][8 * i : 8 * i + 8]
        blocks = ref["blocks"][i : i + 1]
        ref = dict(
            ref,
            cases=rows,
            blocks=blocks,
            settings=settings,
            summary=summary(rows, blocks, settings),
        )
    if not portable:
        require(actual == ref, "local replay drift")
        return
    for k in ("schema", "evidence_level", "angle_sha256", "margin_sha256"):
        require(actual[k] == ref[k], "identity " + k)

    def flat(d):
        return dict(d, comparisons=[p for b in d["blocks"] for p in b["screens"]])

    compare(flat(actual), flat(ref), True)
    for c, x, y in zip(cells(settings), actual["cases"], ref["cases"], strict=True):
        inputs(c, y)
        if x["sha256"] != y["sha256"]:
            print("waveform drift", c.key)
    for b, other in zip(actual["blocks"], ref["blocks"], strict=True):
        for k in ("seed", "direction", "keys", "initial_mdeg", "fine", "eligible", "all_agree"):
            require(b[k] == other[k], "replication drift " + k)
        for a, z in zip(b["screens"], other["screens"], strict=True):
            require(a["grids"] == z["grids"] and a["verdict"] == z["verdict"], "primary drift")
    require(actual["summary"]["forward_repeat"] == ref["summary"]["forward_repeat"], "claim drift")


if __name__ == "__main__":
    out = Path(sys.argv[1])
    req = read(ROOT / "request.json")
    result = score(out, req)
    if req["expect"]:
        compare_review(result, read(Path(req["expect"])), req["portable"])
    dest = out / "review.json"
    if dest.exists():
        require(read(dest) == result, "stale review")
    else:
        write(dest, result)
    print("model_simulated", result["summary"])
    for item in result["blocks"]:
        print(
            item["direction"], item["seed"], [p["verdict"] for p in item["screens"]], item["fine"]
        )
