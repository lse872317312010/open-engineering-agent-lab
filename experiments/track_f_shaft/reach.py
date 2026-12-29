"""Endpoint witnesses for the recorded pre-states. No missing decisions are imputed."""

from itertools import product

import numpy as np

from experiments.track_f.wrobel.reference import mechanical

from . import bounds, cause, control

PAIRS = list(product((-1., -.5, 0., .5, 1.), repeat=2))


def _questions(traces, stops):
    # At k=18 the queue is known but unserved. Free-input witnesses there are
    # diagnostics and never become an issued command or a native transition.
    for r in traces["contrasts"][8:]:
        for truth, matched, timing in product((0, 1), (0, 1), ("d1", "d0", "same_end")):
            if timing == "same_end" and not (truth and matched):
                continue
            role = "pre" if truth else "est"
            state = [r[f"{role}_{s}_pu"] for s in cause.STATE]
            yield 0, r["tick"], truth, matched, timing, r["queue_pu"], state
    # Distinguish estimated refusal from physical loss of feasibility on other histories.
    for mode in ("legacy_d0", "predictor_only", "truth_nominal"):
        i = control.MODES.index(mode)
        stop = stops[mode]
        last = [r for r in traces["native"] if r["mode"] == i][-1]
        timing = "d0" if mode == "legacy_d0" else "d1"
        pending = last["command_pu"] if timing == "d1" else 0.
        true = [last[f"{s}_pu"] for s in cause.STATE[:3]]+[stop["load_pu"]]
        for truth in (0, 1):
            matched = int(truth or mode == "predictor_only")
            # truth_nominal already consults the exact current state.
            yield (i, stop["tick"], int(truth or mode == "truth_nominal"), matched, timing,
                   pending, true if truth else stop["estimate_pu"])


def _identity(item):
    mode, tick, truth, matched, timing, pending, state = item
    return dict(mode=mode, tick=tick, time_s=tick*.005, truth=truth, matched=matched,
                queued=int(timing == "d1"), endpoints=3 if timing == "d0" else 4,
                pending_pu=pending, **{f"x_{n}_pu": v for n, v in zip(cause.STATE, state,
                                                                     strict=True)})


def run(traces, stops):
    rows, certificates = [], []
    for item in _questions(traces, stops):
        _, _, _, matched, timing, pending, state = item
        cert = {}
        row = bounds.evaluate(state, pending if timing == "d1" else None, matched=matched,
                              same_end=timing == "same_end", certificate=cert)
        rows.append(_identity(item) | row)
        certificates.append(cert)
    return rows, certificates


def verify(traces, stops, certificates):
    """Independent primal, sparse dual and all 25 discrete paths via oscillator identities."""
    peak = width = 0.
    cases = traces["feasibility"]
    for item, row, cert in zip(_questions(traces, stops), cases, certificates, strict=True):
        mode, tick, truth, matched, timing, pending, state = item
        if any(row[k] != v for k, v in _identity(item).items()):
            raise ValueError("wrong pre-state or clock for reachability")
        table = (dict(t1_s=.203, t2_s=.203, tc_s=.0026) if matched
                 else dict(t1_s=.25, t2_s=.30, tc_s=.01))
        order = {"d1": "(queue,u,v,v)", "d0": "(u,v,v)", "same_end": "(u,v,v,v)"}[timing]
        if order not in cert["inequality_order"]:
            raise ValueError("wrong hold order")

        def slacks(u, v, m=table, x=state, kind=timing, q=pending):
            order = {"d1": (q, u, v, v), "d0": (u, v, v), "same_end": (u, v, v, v)}
            values = []
            for action in order[kind]:
                x = mechanical(m, x, action, .005)
                values.extend([x[0], -x[0], x[1], -x[1], x[2], -x[2]])
            return np.tile([.8, .8, .8, .8, .6, .6], len(order[kind]))-values

        grid = np.array([slacks(u, v) for u, v in PAIRS])
        scores = grid.min(axis=1)
        support = np.flatnonzero(scores >= 0).tolist()
        bits = sum(1 << i for i in support)
        first = sum(1 << i for i in {j//5 for j in support})
        alive = [int(sum(grid[:, :j].min(axis=1) >= 0)) for j in range(6, grid.shape[1]+1, 6)]
        empty = alive.index(0)+1 if 0 in alive else 0
        if ([row[c] for c in ("feasible_pairs", "pair_mask", "first_mask", "first_empty_stage")]
                != [len(support), bits, first, empty] or cert["prefix_counts"] != alive):
            raise ValueError("wrong discrete support")
        if not mode and not truth and not matched and timing == "d1":
            actual = traces["decisions"][int(tick)]["feasible_pairs"] if tick < 18 else 0
            if len(support) != actual:
                raise ValueError("unmatched legacy decision")
        indexes = cert["dual_support"]
        if (not indexes or len(indexes) != len(cert["dual_weights"])
                or sorted(set(indexes)) != indexes or min(indexes) < 0
                or max(indexes) >= grid.shape[1] or min(cert["dual_weights"]) <= 0):
            raise ValueError("invalid dual support")
        weights = np.zeros(grid.shape[1])
        weights[cert["dual_support"]] = cert["dual_weights"]
        if not np.all(weights >= 0) or not weights.sum() > 0:
            raise ValueError("invalid dual")
        weights /= weights.sum()
        rhs = slacks(0, 0)
        residual = [(rhs-slacks(1, 0))@weights, (rhs-slacks(0, 1))@weights]
        penalty = sum(map(abs, residual))
        u, v = row["relaxed_u_pu"], row["relaxed_v_pu"]
        a, b = row["lower_pu"], row["upper_pu"]
        if (not (max(abs(u), abs(v)) <= 1 and 0 <= b-a < 1e-8)
                or (row["u_pu"], row["v_pu"]) not in PAIRS
                or any(cert[c] != row[c] for c in ("lower_pu", "upper_pu", "relaxed_u_pu",
                                                    "relaxed_v_pu"))):
            raise ValueError("invalid primal or enclosure")
        shaft = .6-grid[:, 4]
        actual = [row["discrete_pu"], min(slacks(row["u_pu"], row["v_pu"])),
                  row["first_min_pu"], row["first_max_pu"], row["first_best_margin_pu"],
                  a, b, cert["dual_rhs_pu"], cert["box_penalty_pu"], *cert["residual_uv_pu"]]
        expected = [scores.max(), scores.max(), shaft.min(), shaft.max(),
                    grid[:, :6].min(axis=1).max(), min(slacks(u, v)), weights@rhs+penalty,
                    weights@rhs, penalty, *residual]
        gap = float(np.max(abs(np.subtract(actual, expected))))
        if not gap < 2e-12:
            raise ValueError("invalid relaxed witness or command margin")
        peak, width = max(peak, gap), max(width, b-a)
    return dict(cases=len(cases), paths=25*len(cases), max_witness_gap_pu=peak,
                widest_bracket_pu=width, handover=_handover(traces))


def _handover(traces):
    """A single load-box counterexample to retaining the old u, not a native sample."""
    event = traces["monitor"][-1]
    k = int(event["tick"])
    old = traces["contrasts"][k]
    q, u = old["queue_pu"], event["proposed_pu"]
    if not event["switched"] or k != 13 or q != .5 or u != .5:
        raise ValueError("unexpected handover")
    table = dict(t1_s=.203, t2_s=.203, tc_s=.0026)

    def at(load, v):
        state = [old[f"pre_{s}_pu"] for s in cause.STATE[:3]]+[load]
        for action in (q, u, v):
            state = mechanical(table, state, action, .005)
        return float(state[2])

    zero, worst = at(0., -1.), at(.2, -1.)
    slope = at(.2, 0.)-worst
    if not (zero < .6 < worst and slope > 0):
        raise ValueError("no robust counterexample")
    return dict(tick=k, endpoint_s=(k+3)*.005, queue_pu=q, retained_pu=u, minimum_v_pu=-1.,
                original_load_pu=0., box_load_pu=.2, original_load_forecast_pu=zero,
                box_load_forecast_pu=worst, slope_per_v=slope, executed=False)
