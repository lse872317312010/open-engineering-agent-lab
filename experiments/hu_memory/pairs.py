"""Group registered paired transitions and expose differences, including adverse moves."""

import numpy as np
from frozen import COST, ORDER, PREC, REGRESSION, b, require
from reference import field


def first(mask):
    ix = np.flatnonzero(mask)
    return int(ix[0]) if ix.size else None


def incident(t, z):
    amp = np.maximum(abs(field(z, "u1")), abs(field(z, "u2")))
    ix = first((amp > 48 / np.sqrt(3) + b.BUDGET["clip_epsilon_v"]) & (z["tick"] >= 5))
    return ix


def equal_prefix(z, a, n, label):
    for k, v in z.items():
        require(np.array_equal(v[:n], a[k][:n]), label + " " + k)


def onset(t, tables):
    dual, edge, off = (tables[p] for p in ORDER)
    # dual issues the unmodified tentative words right up to the first request outside the circle.
    first_raw = incident(t, dual)
    activation = first(off["trigger"])
    require(
        activation == (max(first_raw, t.release) if first_raw is not None else None),
        "trigger origin",
    )
    require(np.array_equal(edge["trigger"], off["trigger"]), "activation changed")
    equal_prefix(
        off, dual, activation if activation is not None else t.ticks, "zero correction vs dual"
    )
    for name in ("pending", "i", "raw", "seen", "mid", "v0", "err", "mem"):
        a, c = (field(z, name)[t.release] for z in (dual, off))
        require(a == c, "changed release carrier " + name)
    for name in ("duty0_a", "duty0_b", "duty0_c", "clip0"):
        require(dual[name][t.release] == off[name][t.release], "early change " + name)
    equal_prefix(
        off, edge, first_raw + 1 if first_raw is not None else t.ticks, "before correction"
    )
    if not np.any(off["charged"]):
        equal_prefix(off, edge, t.ticks, "no active pulse residual")

    def delta(*channels):
        return first(
            np.maximum.reduce([abs(field(off, k) - field(edge, k)) for k in channels])
            > PREC["events"]
        )

    stored = delta("mem")
    sent = delta("u1", "u2")
    physical = delta("mid", "end")
    if stored is not None:
        require(first_raw is not None and stored > first_raw, "memory causality")
    return dict(
        first_over=first_raw,
        active=activation,
        first_memory=stored,
        first_command=sent,
        first_current=physical,
    )


def paired(row):
    m = row["off"]
    return {
        a: {
            name: m["energy"]["total"][name] - row[a]["energy"]["total"][name]
            for name in ("peak_a", "copper_j")
        }
        for a in ("dual", "edge")
    }


def compare(records, ids, label):
    gains = {}
    for gate in ("delivery", "recovered", "joint"):
        pairs = [
            (records[k]["scores"][label][gate], records[k]["scores"]["off"][gate]) for k in ids
        ]
        gains[gate] = dict(
            gained=sum(not u and v for u, v in pairs),
            lost=sum(u and not v for u, v in pairs),
            same=sum(u == v for u, v in pairs),
        )
    costs = {}
    ups = set()
    for m, limit in (("peak_a", COST["comparison_peak_a"]), ("copper_j", COST["comparison_j"])):
        d = {k: records[k]["deltas"][label][m] for k in ids}
        up = [k for k, v in d.items() if v > limit]
        ups.update(up)
        costs[m] = dict(
            higher=len(up),
            lower=sum(v < -limit for v in d.values()),
            unchanged=sum(abs(v) <= limit for v in d.values()),
            max_id=max(d, key=d.get),
            max_delta=max(d.values()),
            min_id=min(d, key=d.get),
            min_delta=min(d.values()),
        )
    return dict(**gains, costs=costs, any_increase=len(ups), dominates_cost=not ups)


def partitions(cases):
    groups = {
        name: [k for k, t in cases.items() if t.group == name]
        for name in sorted({t.group for t in cases.values()})
    }
    if set(cases) != {"user"}:
        parent = [k for k, t in cases.items() if t.group != "reserve"]
        original = [k for k in parent if cases[k].group != "fresh"]
        groups.update(
            parent=parent,
            affected=[k for k in parent if k in REGRESSION],
            large=[k for k in original if abs(cases[k].target_a) >= 5],
            small=[k for k in original if abs(cases[k].target_a) < 5],
            all=list(cases),
        )
        require(
            [len(groups[g]) for g in ("parent", "affected", "reserve", "large", "small")]
            == [244, 14, 24, 138, 82],
            "wrong splits",
        )
    return groups


def summarize(records, cases):
    groups = partitions(cases)
    out = {}
    for g, keys in groups.items():
        row = {
            p: {
                flag: sum(records[k]["scores"][p][flag] for k in keys)
                for flag in ("delivery", "recovered", "joint")
            }
            for p in ORDER
        }
        against = {p: compare(records, keys, p) for p in ("dual", "edge")}
        out[g] = dict(n=len(keys), policies=row, against=against)
    success = None
    if "all" in out:
        kept = all(x["joint"]["lost"] == 0 for x in out["all"]["against"].values())
        target = out["affected"]["policies"]["off"]["joint"] == 14 and kept
        success = dict(
            retain_all=kept,
            repair_affected=target,
            complete_large=target and out["large"]["policies"]["off"]["joint"] == 138,
            nonincreasing=all(x["dominates_cost"] for x in out["all"]["against"].values()),
        )
    return out, success
