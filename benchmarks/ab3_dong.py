"""Diagnose the local first-vector shortlist. The timer and q-first pair rule stay fixed."""

import csv
import math
from dataclasses import replace

from benchmarks import ab_hd as d
from benchmarks.paper_replay_evidence import digest
from oeal.agent_tools import record_ledger_object
from oeal.paper_source import read_json

OLD_LEDGER = "d501933c4ea5698e867d1e2507483de2a1b4031148d9ae6859a88ff629e7a602"
FIRST = d.exact(0j, d.A, d.T)
ONE_D, ONE_Q = FIRST.real, FIRST.imag
FULL = tuple(range(1, 7))
POLICIES = ("full", "p2", "p5", "p10", "p30", "event", "direction")


def target(k, holdout):
    if holdout:
        scale = -0.75 if k < 17 else 1.2 if k < 47 else 0.35 if k < 71 else -1.1
    else:
        scale = 1.0 if k < 30 else -1.0 if k < 60 else 0.5
    return 1j * ONE_Q * scale


def decision(policy, k, previous, i, ref):
    if policy not in POLICIES:
        raise ValueError("unknown shortlist policy")
    if not k:
        return FULL, "start"
    if previous not in FULL:
        raise ValueError("invalid previous vector")
    local = ((previous - 2) % 6 + 1, previous, previous % 6 + 1)
    reason = "local"
    if policy == "event":
        if abs(i.real) > ONE_D:
            reason = "d_excursion"
        elif abs(i.imag - ref.imag) > ONE_Q:
            reason = "q_jump"
    elif policy == "direction":
        # Euler L1 shortlist: among the two horizontal vectors the d sign
        # suffices. Among four diagonals, choose the opposing residual signs.
        # Refresh conservatively at sign boundaries or if either can be missing.
        demand = ref - (1 - d.R * d.T / d.L) * i
        horizontal = 1 if demand.real > 0 else 4
        if demand.imag > 0:
            diagonal = 2 if demand.real > 0 else 3
        else:
            diagonal = 6 if demand.real > 0 else 5
        if min(abs(demand.real), abs(demand.imag)) <= 1e-10:
            reason = "axis_boundary"
        elif horizontal not in local or diagonal not in local:
            reason = "direction_gap"
    elif policy == "full" or k % int(policy[1:]) == 0:
        reason = "scheduled"
    if reason == "local":
        return local, reason
    return local + tuple(j for j in FULL if j not in local), reason


def choose(i, ref, active, include):
    # Only the requested first-vector slopes are evaluated by this online path.
    slopes = d.slopes(i, active)
    ranking = []
    for j in active:
        e = i + d.T * slopes[j] - ref
        ranking.append((abs(e.real) + abs(e.imag), j))
    score, first = min(ranking, key=lambda p: p[0])
    a = d.VECTORS[first]
    pairs = []
    for j in (0, (first - 2) % 6 + 1, first % 6 + 1):
        pair = d._q_pair(i, a, d.VECTORS[j], ref, include)
        if pair is not None:
            pairs.append((*pair, j))
    cost, t, second = min(pairs, key=lambda p: p[0])
    return dict(
        first=first,
        second=second,
        first_s=t,
        slope_calls=len(slopes),
        first_scores=len(ranking),
        first_cost_a=score,
        pair_attempts=3,
        pairs=len(pairs),
        q_cost_a=cost[0],
        d_cost_a=cost[1],
    )


def audit(i, ref, action, include):
    """Post-choice only. Score every primary and enumerate the entire 1 us pair grid."""

    def score(j):
        e = i + d.T * ((d.VECTORS[j] - d.R * i) / d.L) - ref
        return abs(e.real) + abs(e.imag)

    best = min(FULL, key=score)
    first = int(action["first"])
    a = d.VECTORS[first]
    grid = []
    for j in (0, (first - 2) % 6 + 1, first % 6 + 1):
        b = d.VECTORS[j]
        if not include and abs(a.imag - b.imag) / d.L < d.EPS:
            continue
        for us in range(51):
            x = d.endpoint(i, a, b, us * 1e-6)
            grid.append((abs(x.imag - ref.imag), abs(x.real - ref.real)))
    q = min(v[0] for v in grid)
    # A floating near-tie is a diagnostic, never an online tie-break.
    direct = min(v[1] for v in grid if v[0] <= q + 1e-12)
    return dict(
        offline_first=best,
        omission_a=score(first) - score(best),
        offline_grid=len(grid),
        grid_q_excess_a=float(action["q_cost_a"]) - q,
        near_tie_d_excess_a=float(action["d_cost_a"]) - direct,
    )


def trial(policy, include, holdout):
    motor = replace(d.M, d_inductance_h=1.1 * d.L, q_inductance_h=1.1 * d.L) if holdout else d.M
    i = closed = 0j
    previous = 0
    rows = []
    for k in range(90):
        ref = target(k, holdout)
        active, reason = decision(policy, k, previous, i, ref)
        act = choose(i, ref, active, include)
        previous = act["first"]
        a, b, t = d.VECTORS[previous], d.VECTORS[act["second"]], act["first_s"]
        before = i
        i = d.hold(d.hold(i, a, t, motor), b, d.T - t, motor)
        closed = d.exact(d.exact(closed, a, t, motor), b, d.T - t, motor)
        rows.append(
            dict(
                k=k,
                ref_q_a=ref.imag,
                before_d_a=before.real,
                before_q_a=before.imag,
                trigger=reason,
                active=" ".join(map(str, active)),
                d_a=i.real,
                q_a=i.imag,
                error_a=abs(i - ref),
                reference_error_a=abs(i - closed),
            )
            | act
            | audit(before, ref, act, include)
        )
    return rows


def summary(rows):
    def rms(values):
        return math.sqrt(math.fsum(x * x for x in values) / len(rows))

    return dict(
        dq_rms_a=rms(r["error_a"] for r in rows),
        d_rms_a=rms(r["d_a"] for r in rows),
        q_rms_a=rms(r["q_a"] - r["ref_q_a"] for r in rows),
        peak_d_a=max(abs(r["d_a"]) for r in rows),
        maximum_reference_error_a=max(r["reference_error_a"] for r in rows),
        excluded_better_first=sum(r["omission_a"] > 1e-10 for r in rows),
        full_ticks=sum(r["trigger"] != "local" for r in rows),
        trigger_counts={
            s: sum(r["trigger"] == s for r in rows)
            for s in (
                "start",
                "local",
                "scheduled",
                "d_excursion",
                "q_jump",
                "axis_boundary",
                "direction_gap",
            )
        },
        derivative_calls=sum(r["slope_calls"] for r in rows),
        first_scores=sum(r["first_scores"] for r in rows),
        pair_attempts=sum(r["pair_attempts"] for r in rows),
        pairs=sum(r["pairs"] for r in rows),
        offline_grid=sum(r["offline_grid"] for r in rows),
        max_grid_q_gap_a=max(abs(r["grid_q_excess_a"]) for r in rows),
        near_tie_d_losses=sum(r["near_tie_d_excess_a"] > 1e-9 for r in rows),
    )


def resource_floor(rows):
    """Same first-vector path. Each unavailable winner requires a full refresh."""
    required = 1
    for a, b in zip(rows[:-1], rows[1:], strict=True):
        prior = int(a["first"])
        required += int(b["first"]) not in ((prior - 2) % 6 + 1, prior, prior % 6 + 1)
    return dict(required_full=required, min_slopes_for_same_primary=3 * (len(rows) + required))


def archived(folder):
    ledger = folder / "ledger"
    record = read_json(ledger / (OLD_LEDGER + ".json"))
    if record_ledger_object(ledger, record, verify_existing=True) != OLD_LEDGER or record[
        "binding"
    ] != digest(d.__file__):
        raise ValueError("Dong input ledger or benchmark mismatch")
    traces, metrics = {}, {}
    for name, old in record["runs"].items():
        path = folder / (name + ".csv")
        if path.is_symlink() or digest(path) != old["sha256"]:
            raise ValueError("diagnosis bytes changed")
        with path.open(newline="", encoding="utf8") as f:
            rows = list(csv.DictReader(f, strict=True))
        if len(rows) != 90:
            raise ValueError("wrong diagnostic horizon")
        key = "archive_" + name
        traces[key] = rows
        metrics[key] = dict(**old, imported=True, source_ledger=OLD_LEDGER)
        if name.endswith("_full"):
            metrics[key].update(resource_floor(rows))
    return traces, metrics


def run(folder):
    traces, metrics = archived(folder)
    for include in (False, True):
        label = "tie" if include else "skip"
        for holdout in (False, True):
            prefix = ("test_" if holdout else "base_") + label + "_"
            for policy in POLICIES:
                if not holdout and policy in ("full", "p30"):
                    continue  # Use the immutable native results of the separate diagnosis.
                key = prefix + policy
                rows = traces[key] = trial(policy, include, holdout)
                m = metrics[key] = summary(rows)
                ref = metrics[prefix + "full" if holdout else "archive_" + label + "_full"]
                if policy == "full":
                    m.update(resource_floor(rows))
                m.update(
                    policy=policy,
                    include_equal=include,
                    holdout=holdout,
                    delta_full_rms_a=m["dq_rms_a"] - ref["dq_rms_a"],
                    within_d_span=m["peak_d_a"] <= 2 * ONE_D,
                    fewer_than_six_per_tick=m["derivative_calls"] < 6 * len(rows),
                )
    return dict(
        doi="10.3390/en17010147",
        metrics=metrics,
        traces=traces,
        method="首选 Euler L1，次选精确分段 q 优先再 d，1 µs。原诊断只读导入。"
        "固定周期 2/5/10 拍、误差触发及方向触发。留出集另含每拍及 30 拍重选。",
        parameters=dict(
            bus_v=d.BUS,
            R_ohm=d.R,
            L_h=d.L,
            holdout_L_h=1.1 * d.L,
            T_s=d.T,
            threshold_d_a=ONE_D,
            threshold_q_a=ONE_Q,
            gates="peak |d| <= 2*threshold_d, slopes < 540, RMS delta vs full <= 0",
        ),
        pending="三项约束逐项保留。旧诊断固定每拍七次斜率，新试验按实际候选调用。"
        "离线穷举不进入在线决策。作者选矢量、硬件时序、实际负载仍待核。",
    )
