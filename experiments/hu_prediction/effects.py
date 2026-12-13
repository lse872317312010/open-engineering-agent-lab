"""Contrasts are paired changes in pass counts, not independent samples."""

from design import ADVERSE, ARMS, FOCUS, PAIRS, PICK, REF, old, require

GATES = ("delivery", "recovered", "joint")
COSTS = {"peak_a": old.COST["comparison_peak_a"], "copper_j": old.COST["comparison_j"]}


def compared(records, keys, other):
    moves = {}
    for g in GATES:

        def difference(k, gate=g):
            scores = records[k]["scores"]
            return int(scores[PICK][gate]) - int(scores[other][gate])

        moves[g] = tally([difference(k) for k in keys])
    ups = set()
    costs = {}
    for name, tol in COSTS.items():
        vals = {}
        for k in keys:
            row = records[k]["scores"]
            vals[k] = row[PICK]["energy"]["total"][name] - row[other]["energy"]["total"][name]
        higher = {k for k, v in vals.items() if v > tol}
        ups.update(higher)
        costs[name] = dict(
            higher=len(higher),
            lower=sum(v < -tol for v in vals.values()),
            same=sum(abs(v) <= tol for v in vals.values()),
            maximum=max(vals.values()),
            minimum=min(vals.values()),
        )
    return dict(**moves, costs=costs, any_increase=len(ups), higher=sorted(ups))


def tally(delta):
    return dict(
        gained=sum(x > 0 for x in delta),
        lost=sum(x < 0 for x in delta),
        same=delta.count(0),
        net=sum(delta),
    )


def differences(scores):
    a, b, c, d = [int(scores[p]["joint"]) for p in ("raw_on", "raw_off", "pred_on", "pred_off")]
    return dict(
        prediction_on=c - a,
        prediction_off=d - b,
        off_raw=b - a,
        off_predicted=d - c,
        interaction=(d - b) - (c - a),
    )


def paired(records, keys, cases):
    counts = {p: {g: sum(records[k]["scores"][p][g] for k in keys) for g in GATES} for p in ARMS}
    against = {p: compared(records, keys, p) for p in ARMS if p != PICK}
    lost = []
    fail = []
    for k in keys:
        scores = records[k]["scores"]
        if not scores[PICK]["joint"]:
            fail.append(k)
            if any(v["joint"] for v in scores.values()):
                lost.append(k)
    delayed = [differences(records[k]["scores"]) for k in keys if cases[k].age_ns]
    effects = None
    if delayed:
        effect = {name: tally([r[name] for r in delayed]) for name in delayed[0]}
        average = dict(
            prediction=(effect["prediction_on"]["net"] + effect["prediction_off"]["net"])
            / (2 * len(delayed)),
            off=(effect["off_raw"]["net"] + effect["off_predicted"]["net"]) / (2 * len(delayed)),
            interaction=effect["interaction"]["net"] / len(delayed),
        )
        effects = dict(n=len(delayed), contrasts=effect, mean=average)
    return dict(
        n=len(keys),
        counts=counts,
        against=against,
        effects=effects,
        lost=sorted(lost),
        failed=sorted(fail),
    )


def groups(cases):
    if set(cases) == {"user"}:
        return {"local": ["user"]}
    inherited = list(PAIRS)
    focus = [k for k, g in PAIRS.items() if set(g.values()) & FOCUS]
    mirror = [k for k, g in PAIRS.items() if set(g.values()) & ADVERSE]
    blind = [k for k, t in cases.items() if t.group == "blind"]
    probe = [k for k, t in cases.items() if t.group == "boundary"]
    require(
        [len(x) for x in [inherited, focus, mirror, blind, probe]] == [160, 8, 2, 128, 40],
        "case counts",
    )
    result = dict(
        inherited=inherited,
        affected=focus,
        adverse=mirror,
        targeted=focus + mirror,
        blind=blind,
        boundary=probe,
        primary=inherited + blind,
    )
    for key in inherited:
        result.setdefault(cases[key].group, []).append(key)
    for key in probe:
        result.setdefault("age_" + str(cases[key].age_ns), []).append(key)
    return result


def summarize(records, cases):
    out = {k: paired(records, keys, cases) for k, keys in groups(cases).items()}
    if "local" in out:
        return out, None
    result = dict(
        targeted_repair=not out["targeted"]["failed"],
        retained_inherited=not out["inherited"]["lost"],
        retained_blind=not out["blind"]["lost"],
        no_loss=not out["primary"]["lost"],
        full_blind=not out["blind"]["failed"],
        cost_blind=out["blind"]["against"][REF]["any_increase"] == 0,
        cost_primary=out["primary"]["against"][REF]["any_increase"] == 0,
    )
    return out, result
