"""Re-score each trace and distinguish joint limits, paired differences and replication."""

import sys
from pathlib import Path

import numpy as np
from margin_protocol import PRIMARY, ROOT, M, axes, claims, decision, noise, verify_inputs
from margin_worker import identity, selected
from review_angle import compare, comparisons, controls, record, refusal
from worker import check, read, sha, v77, write

REF = {r["key"]: r for r in read(ROOT / "anchors.json")}
CLOCK = {k: next(iter(REF.values()))["arrays"][k] for k in v77.CLOCK_KEYS}


def inputs(c, r):
    check(c.seed == r["seed"] and c.initial_mdeg == r["initial_mdeg"], "wrong sample")
    verify_inputs(c.seed, r["arrays"])
    for k, ref in CLOCK.items():
        check(r["arrays"][k] == ref, "changed clock " + k)


def anchor(c, r, portable):
    key = c.key.split("-", 1)[1]
    old = REF[key]
    current = {**r, "key": key, "trace": old["trace"]}
    if not portable:
        check(current == old, "changed v79 reference " + key)
    else:
        fields = dict(identity({}), comparisons=[])
        compare(dict(fields, cases=[current]), dict(fields, cases=[old]), True)


def alignment(pi, hu, signals):
    # Diagnostic only. The score remains the difference of separate maxima.
    def rms(row, start):
        err = signals[row["key"]][start : start + 200] - 10 * row["direction"]
        check(len(err) == 200 and start >= 620, "late window")
        return float(np.sqrt(np.mean(err**2)))

    a, b = pi["worst_start_tick"], hu["worst_start_tick"]
    pa, ha, pb, hb = rms(pi, a), rms(hu, a), rms(pi, b), rms(hu, b)
    delta = hu[PRIMARY] - pi[PRIMARY]
    check(abs(pa - pi[PRIMARY]) < 1e-11 and abs(hb - hu[PRIMARY]) < 1e-11, "window location")
    check(ha - pa - 1e-11 <= delta <= hb - pb + 1e-11, "separate maxima bound")
    return dict(
        n=pi["n"],
        pi_start=a,
        hu_start=b,
        hu_at_pi=ha,
        pi_at_hu=pb,
        delta_at_pi=ha - pa,
        delta_at_hu=hb - pb,
    )


def evaluate(cells, rows, signals):
    pair = comparisons(cells, rows, False)[0]
    a, b = rows[:2], rows[2:]
    verdict = decision([r[PRIMARY] for r in a], [r[PRIMARY] for r in b], pair["eligible"])
    effect = pair["metrics"][PRIMARY]
    check(
        verdict == (effect["direction"] if pair["eligible"] else "ineligible"),
        "decision disagreement",
    )
    c = cells[0]
    pair.update(
        seed=c.seed,
        initial_mdeg=c.initial_mdeg,
        direction=c.direction,
        verdict=verdict,
        alignment=[alignment(p, h, signals) for p, h in zip(a, b, strict=True)],
    )
    return pair


def summary(rows, pairs, settings):
    room = {}
    for key, limit, sign in [
        (PRIMARY, 0.12, 1),
        ("worst_peak_rad_s", 0.2, 1),
        ("peak_phase_a", 0.95, 1),
        ("late_deg", 1080, -1),
        ("min_slack_ns", 0, -1),
    ]:
        r = max(rows, key=lambda r: sign * r[key])
        room[key] = dict(key=r["key"], value=r[key], headroom=sign * (limit - r[key]))
    return dict(
        cases=len(rows),
        passed=sum(r["joint_pass"] for r in rows),
        blocks=len(pairs),
        limiting=room,
        replication=None if settings else claims(pairs),
    )


def validate(out, settings, portable):
    doc = read(out / "report.json")
    rows = doc.pop("cases")
    check(doc == identity(settings), "study identity")
    cells = list(selected(settings))
    check(len(rows) == len(cells) == 4 * len(axes(settings)), "missing rows")
    pairs = []
    signals = {}
    for j, (c, r) in enumerate(zip(cells, rows, strict=True)):
        inputs(c, r)
        path = out / (c.key + ".npz")
        check(sha(path) == r["sha256"], "waveform digest " + c.key)
        with np.load(path, allow_pickle=False) as archive:
            z = dict(archive)
        record(c, r, z, portable)
        signals[c.key] = z["speed"]
        if c.seed == M["anchor_seed"] and c.initial_mdeg == M["anchor_mdeg"]:
            anchor(c, r, portable)
        if j == 0:
            controls(c, r, z, portable)
            refusal(inputs, c, {**r, "seed": c.seed ^ 1})
            refusal(inputs, c, {**r, "arrays": {**r["arrays"], **noise(c.seed ^ 1)}})
            refusal(inputs, c, {**r, "arrays": {**r["arrays"], "jitter_ns": None}})
        if j % 4 == 3:
            pairs.append(evaluate(cells[j - 3 : j + 1], rows[j - 3 : j + 1], signals))
            signals.clear()
    return dict(**doc, cases=rows, comparisons=pairs, summary=summary(rows, pairs, settings))


def expect(actual, reference, portable):
    settings = actual["settings"]
    if set(settings) == {"seed"} and not reference["settings"]:
        # A CI shard has the same controls and must never claim full coverage.
        subset = dict(reference, settings=settings)
        for k in ("cases", "comparisons"):
            subset[k] = [r for r in reference[k] if r["seed"] == settings["seed"]]
        subset["summary"] = summary(subset["cases"], subset["comparisons"], settings)
        reference = subset
    compare(actual, reference, portable)
    for key in ("schema", "evidence_level", "angle_sha256"):
        check(actual[key] == reference[key], "wrong study")
    for a, b in zip(actual["cases"], reference["cases"], strict=True):
        verify_inputs(a["seed"], b["arrays"])
    for a, b in zip(actual["comparisons"], reference["comparisons"], strict=True):
        check(a["verdict"] == b["verdict"], "primary decision drift " + a["candidate"][0])


if __name__ == "__main__":
    out = Path(sys.argv[1])
    req = read(ROOT / "request.json")
    result = validate(out, req["settings"], req["portable"])
    if req["expect"]:
        expect(result, read(Path(req["expect"])), req["portable"])
    dest = out / "review.json"
    if dest.exists():
        check(result == read(dest), "stale review")
    else:
        write(dest, result)
    print("model_simulated", result["summary"], dest)
