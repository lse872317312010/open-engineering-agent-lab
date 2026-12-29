"""Conditional identifiability for Sheng et al., DOI 10.3390/ai6080173, Eq. (4).

Write an update as a weighted mix of the old six temperatures plus h = Ts κ π.
Weights Ts κ γ and h are nonnegative. Requiring each row sum ≤ 1 leaves
nonnegative self-weight. For unrestricted directed, time-varying rows under
this extra restriction, every point from the old minimum m to maximum M is
attainable before adding h. Hence the exact interval for h is
[max(0, y_next − M), y_next − m]. A negative upper endpoint is impossible.
Without the row-sum restriction a cooling node can use an arbitrarily large
weight on any colder donor. Only cooling an old global minimum is impossible.

For the minimum uniform error E, fix the initial state and boundaries. Given
old latent minimum f and left boundary minimum b, the componentwise smallest
next state within the observation box is max(y_next − E, min(f,b)). If any
component exceeds y_next + E, no other choice can help. A witness starting at
r and ending at k gives E ≥ min((a_r − a_k)/d, min(b[r:k]) − a_k), with
a the observed target minimum, d = 1 for r = 0 and 2 otherwise. The independent
checker combines this lower bound with an explicit feasible trajectory.
If all temperatures including the seed and boundaries can move, lower every
left boundary by E. The zero-error lower envelope then translates down by E.

For fixed initial state, clip the latent minimum to the smallest boundary
over the record. This gives a nondecreasing scalar f. If a_k is always below
this cap, the four-state squared error dominates (f_k − a_k)². Expanding at
f_0 = a_0 gives cross term 2 Σ_r (f_r − f_{r−1}) Σ_{k≥r}(a_0 − a_k).
Nonnegative suffixes certify the constant minimum, provided replacing one
coldest observation by a_0 per step attains it. Otherwise only a lower bound
is reported. No latent temperatures, sensor sequences or fit are exported.

For a reciprocal pair i,j colder than every outside node, internal heat cancels.
With constant positive capacities, C_i Δ_i + C_j Δ_j ≥ 0. Two increments
(+a,−b) and (−c,+d) require b c ≤ a d. With errors ≤ E, replace a,d by
a+2E,d+2E and b,c by b−2E,c−2E. The quadratic terms cancel, giving the
residual bound used below, capped at half the isolation gaps. This cut needs
no row-sum constraint. No feasible parameter estimate is returned.
"""

import math
from fractions import Fraction
from itertools import accumulate, combinations, pairwise
from numbers import Real

import numpy as np

from benchmarks import f_tnn_real_data as real
from experiments.track_f.sheng.model import eq4
from oeal import refined_thermal as rc

from .heat import _series, native_case

DT = real.DT
S, B = [0, 1, 3, 4], [2, 5]
DISPLAY = Fraction(5, 10**6)
CONTROL = {"profile": "1", "tick": "1", "time_s": "s",
           **{name+"_c": "degC" for name in ("x0", "x1", "x2", "x3", "b0", "b1")}}
UNITS = {
    "local": {
        "profile": "1", "intervals": "1", "sign_failures": "1", "monotone_failures": "1",
        "infeasible_rows": "1", "forced_rows": "1", "ambiguous_rows": "1",
        "mean_width_k": "K", "max_shortage_k": "K", "sign_lower_k": "K",
        "sign_after_display_lower_k": "K",
    },
    "floor": {
        "profile": "1", "fixed_minimax_k": "K", "start_s": "s", "stop_s": "s",
        "all_minimax_k": "K", "free_start_s": "s", "free_stop_s": "s",
        "after_display_lower_k": "K", "mse_lower_k2": "K²", "mse_attained": "1",
    },
    "cut": {
        "profile": "1", "opposed_pairs": "1", "conflicts": "1", "i": "1", "j": "1",
        "first_s": "s", "second_s": "s", "residual_lower_k": "K",
    },
}


def _controls():
    """Six OEAL ZOH steps, one explicit pulse and two deliberately inconsistent records."""
    initial, powers = native_case()
    plant = rc.ThermalNetwork(DT, 25)
    plant.temperatures = initial.copy()
    history = np.vstack([initial, *(plant.advance(p) for p in powers)])
    g = -plant.conductance[np.ix_(S, S + B)]
    np.fill_diagonal(g, 0)
    pulse = [np.full(6, 25.)]
    for power in powers[[2, 4]]:
        t = eq4(pulse[-1][:4], pulse[-1][4:], DT, g, 1 / rc.CAPACITIES[S], power[S])
        pulse.append(np.r_[t, 25., 25.])
    # The 0.5 J/K junction has Ts/(RC) = 1.25. Use its 2.5 K undershoot as unit.
    unit = 25 - pulse[-1][2]
    if unit != 2.5:
        raise ValueError("unexpected native pulse")
    opposed = [[a, b, 6, 6, 6, 6] for a, b in ((0, 4), (1, 2), (4, 1), (2, 2))]
    cold = [[a, 6, 6, 6, 6, 6] for a in range(4, -1, -1)]
    return [(0, history[:, S + B]), (1, np.array(pulse)),
            (2, 25 + unit * np.array(opposed)), (3, 25 + unit * np.array(cold))]


def _cases(data):
    """Caller authenticates files via inputs.load. Direct arrays alone have no file identity."""
    if data is None:
        return "synthetic", _controls()
    v = np.asarray(data)
    if (v.ndim != 2 or v.shape[1] != len(real.HEADER) or v.dtype.kind not in "fiu"
            or not np.isfinite(v).all() or np.any(v[:, -1] != np.floor(v[:, -1]))):
        raise ValueError("expected finite real HEADER rows with integral profile IDs")
    if len(v) == 20:
        if not np.array_equal(v[:, -1], np.repeat([17, 71], 10)):
            raise ValueError("expected two distinct ten-row observation blocks")
        mode, ids = "display", [17, 71]
    else:
        mode = "csv" if len(v) == 1_330_816 else "array"
        ids = sorted(real.VAL | real.TEST)
    cols = [real.HEADER.index(key) for key in real.NAMES + real.BOUNDARY]
    cases = []
    for pid in ids:
        indices = np.flatnonzero(v[:, -1] == pid)
        if len(indices) < 2 or np.any(np.diff(indices) != 1):
            raise ValueError("missing or fragmented profile")
        cases.append((pid, v[np.ix_(indices, cols)].astype(float)))
    return mode, _controls() + cases


def _grid(values, display):
    """Double the exact grid for half-differences. Printed temperatures resolve to μK."""
    if display:
        ticks = [Fraction(str(float(x))) * 10**6 for x in values.flat]
        if any(x.denominator != 1 for x in ticks):
            raise ValueError("temperature exceeds printed precision")
        return np.array([2*x.numerator for x in ticks], dtype=object).reshape(values.shape), 2*10**6
    # For the benchmark CSV and OEAL controls, use the exact parsed binary64 values.
    terms = [float(x).as_integer_ratio() for x in values.flat]
    q = 2 * max(den for _, den in terms)
    return np.array([n * (q // d) for n, d in terms], dtype=object).reshape(values.shape), q


def _down(rational):
    """Never round a nonnegative rational lower bound upward."""
    value = float(rational)
    return math.nextafter(value, 0.) if value > rational else value


def _local(pid, z, q, allowance):
    x, y = z[:-1], z[1:, :4]
    m, high = x.min(axis=1)[:, None], x.max(axis=1)[:, None]
    lower, upper = np.maximum(0, y - high), y - m
    width = np.maximum(0, upper - lower)
    valid = int((upper >= 0).sum())
    drops = np.where(x[:, :4] == m, np.maximum(0, m - y), 0).max(axis=1)
    separation = np.sort(x, axis=1)[:, 1] - m[:, 0]
    # With all channels movable by less than half both margins, the coldest
    # state would still be coldest and would still cool, even without a row cap.
    sign = Fraction(np.minimum(drops, separation).max(), 2*q)
    return dict(
        profile=pid, intervals=len(x), sign_failures=int((drops > 0).sum()),
        monotone_failures=int((upper.min(axis=1) < 0).sum()),
        infeasible_rows=upper.size - valid, forced_rows=int((lower > 0).sum()),
        ambiguous_rows=int((width > 0).sum()), mean_width_k=width.sum() / (max(1, valid)*q),
        max_shortage_k=max(0, -upper.min()) / q,
        sign_lower_k=_down(sign), sign_after_display_lower_k=_down(max(0, sign - allowance)),
    )


def _radii(a, b):
    """Return the fixed and all-movable minimax radii with supporting time indices."""
    moving = (0, 0, 0)
    f, r = a[0], 0
    for k in range(1, len(a)):
        f = min(f, b[k-1])
        if f - a[k] > 2*moving[0]:
            moving = ((f - a[k])//2, r, k)
        if a[k] > f:
            f, r = a[k], k
    if not moving[0]:
        return moving, moving

    def violation(e):
        f, r = a[0], 0
        for k in range(1, len(a)):
            f = min(f, b[k-1])
            if f > a[k] + e:
                return r, k
            if f < a[k] - e:
                f, r = a[k] - e, k
        return None

    # All possible witnesses have radii in this integer grid.
    lo, hi = moving[0], max(a) - min(a)
    while lo < hi:
        mid = (lo + hi) // 2
        if violation(mid):
            lo = mid + 1
        else:
            hi = mid
    return (lo, *violation(lo-1)), moving


def _floor(pid, z, q, allowance):
    a, b = z[:, :4].min(axis=1).tolist(), z[:-1, 4:].min(axis=1).tolist()
    (fixed, r, k), (free, s, t) = _radii(a, b)
    # A shortage g needs sum of adjacent endpoint errors >= g. Disjoint intervals
    # cost at least g²/2 each (g² on the first interval with fixed seed).
    prev, best = 0, 0
    for i, boundary in enumerate(b):
        gap = max(0, min(a[i], boundary) - a[i+1])
        prev, best = best, max(best, prev + (1 if i else 2)*gap**2)
    attained = not fixed
    if (fixed and max(a) <= min(b) and min(np.sort(z[1:, :4], axis=1)[:, 1]) >= a[0]
            and min(accumulate(a[0]-v for v in reversed(a[1:]))) >= 0):
        best = 2 * sum((a[0]-v)**2 for v in a[1:])
        attained = True
    mse = Fraction(max(2*fixed**2, best), 8*len(b)*q**2)
    return dict(
        profile=pid, fixed_minimax_k=_down(Fraction(fixed, q)), start_s=r*DT, stop_s=k*DT,
        all_minimax_k=_down(Fraction(free, q)), free_start_s=s*DT, free_stop_s=t*DT,
        after_display_lower_k=_down(max(0, Fraction(free, q) - allowance)),
        mse_lower_k2=_down(mse), mse_attained=int(attained),
    )


def _cut(pid, z, q):
    """Find opposed cold-pair constraints among intervals passing the directed test."""
    opposed = conflicts = 0
    winner = (-1, -1, -1., -1., 0.)
    rows = z.tolist()
    for i, j in combinations(range(4), 2):
        left, right = [], []
        outside = sorted(set(range(6)) - {i, j})
        for k, (old, new) in enumerate(pairwise(rows)):
            gap = min(old[h] for h in outside) - max(old[i], old[j])
            if gap <= 0 or min(new[:4]) < min(old):
                continue
            u, v = new[i] - old[i], new[j] - old[j]
            if u >= 0 > v:
                left.append((Fraction(-v, u-v), k, u, -v, gap))
            if v >= 0 > u:
                right.append((Fraction(v, v-u), k, -u, v, gap))
        if not left or not right:
            continue
        opposed += 1
        low, k, a, b, g = max(left, key=lambda x: x[0])
        high, ell, c, d, h = min(right, key=lambda x: x[0])
        if low > high:
            conflicts += 1
            if conflicts == 1:
                radius = min(Fraction(min(g, h), 2*q), Fraction(b*c-a*d, 2*q*(a+b+c+d)))
                winner = i, j, k*DT, ell*DT, _down(radius)
    return dict(zip(UNITS["cut"], (pid, opposed, conflicts, *winner), strict=True))


def _report(mode, streams):
    synthetic = mode == "synthetic"
    roles = {
        "synthetic": {
            "0": "OEAL 六节点原工况，6 个恒功率区间",
            "1": "显式 Eq. (4)，边界保持 25 °C，10 W 脉冲后归零",
            "2": "构造反例，互易热导要求两种互斥的热容比",
            "3": "构造反例，连续冷端下降",
        },
        "display": {"17": "打印的首十行", "71": "打印的末十行，片段起点重置 k=0"},
        "csv": {"4": "验证", "60": "候选留出", "62": "候选留出", "74": "候选留出"},
        "array": {"4": "接口测试", "60": "接口测试", "62": "接口测试", "74": "接口测试"},
    }
    metrics = {"profiles": len(streams["local"])}
    for prefix, part in (("control", slice(4)), ("input", slice(4, None))):
        local, floor, cuts = [streams[k][part] for k in UNITS]
        if not local:
            continue
        summary = dict(
            intervals=sum(r["intervals"] for r in local),
            sign_failures=sum(r["sign_failures"] for r in local),
            monotone_failures=sum(r["monotone_failures"] for r in local),
            ambiguous_rows=sum(r["ambiguous_rows"] for r in local),
            peak_sign_after_display_lower_k=max(r["sign_after_display_lower_k"] for r in local),
            peak_fixed_minimax_k=max(r["fixed_minimax_k"] for r in floor),
            peak_after_display_lower_k=max(r["after_display_lower_k"] for r in floor),
            cut_conflicts=sum(r["conflicts"] for r in cuts),
            attained_mse_profiles=sum(r["mse_attained"] for r in floor),
        )
        metrics.update({f"{prefix}_{key}": value for key, value in summary.items()})
    return dict(
        scope="Sheng Eq. (4) 的条件可行性、最大绝对误差最小值与热源歧义。"
              + ("仅 OEAL 工程对照和构造反例。" if synthetic else "仅按组诊断，无留出拟合。"),
        parameters=dict(
            mode=mode, period_s=DT, profiles=roles["synthetic"] | roles[mode],
            monotone_row_cap=1,
            synthetic_ids=[0, 1, 2, 3], control_states=[rc.NAMES[i] for i in S],
            control_boundaries=[rc.NAMES[i] for i in B],
            input_states=[] if synthetic else list(real.NAMES),
            input_boundaries=[] if synthetic else list(real.BOUNDARY),
            display_half_width_k=float(DISPLAY) if mode == "display" else 0.,
        ),
        metrics=metrics,
        units={k: v.copy() for k, v in UNITS.items()} | {"oltem_controls": CONTROL},
        protocol="每组从 0 s 起，左端采样边界。热容倒数为正，热源与热导非负。"
                 "有向系数逐行逐时可变。sign 不限步长，最低温度递推附加 Ts κ Σγ ≤ 1。"
                 "mean_width 针对局部可行行的 Ts κ π。fixed 固定初态和边界，"
                 "all 允许六通道含初态同时扰动。MSE 下界在 fixed 下按四目标全部后继样本合计。"
                 "mse_attained=1 表示在有向松弛中有取等构造。工程组 0–3 与输入分列。"
                 "互易约束仅检查通过单调步判据的区间，另加全段固定正热容。"
                 "时间均为组内秒数，cut 无冲突时索引和时间记 −1。"
                 "oltem_controls 只含工程对照，x0–3 在前，边界 b0–1 在后。",
        limitations=[
            "单调步长及固定热容均是附加条件。固定热容矛盾不能排除动态热容网络；无冲突不能证明互易可行。",
            "逐行松弛未绑定共享神经网络、特征、权重或真实 SI 容量，不能代表论文预测精度。",
            "打印片段仅扣除 ±5 μK 显示舍入，不能由此推定传感器精度。候选留出不是已核验论文划分。",
        ],
    )


def _allowance(mode, pid):
    return DISPLAY if mode == "display" and pid in (17, 71) else 0


def run(data=None):
    mode, cases = _cases(data)
    streams = {key: [] for key in UNITS}
    # Only the four synthetic controls are exportable as temperature trajectories.
    streams["oltem_controls"] = [
        dict(zip(CONTROL, (pid, k, k*DT, *map(float, row)), strict=True))
        for pid, v in cases if pid in (0, 1, 2, 3) for k, row in enumerate(v)
    ]
    for pid, values in cases:
        allowance = _allowance(mode, pid)
        z, q = _grid(values, bool(allowance))
        streams["local"].append(_local(pid, z, q, allowance))
        streams["floor"].append(_floor(pid, z, q, allowance))
        streams["cut"].append(_cut(pid, z, q))
    return streams, _report(mode, streams)


def _verify_local(rows, q, record, allowance):
    counts = [0]*5
    widths = separation = shortage = 0
    for x, y in pairwise(rows):
        low, high = min(x), max(x)
        deficit = max(0, low - min(y[:4]))
        counts[1] += deficit > 0
        shortage = max(shortage, deficit)
        cold = False
        for i in range(4):
            if y[i] < low:
                counts[2] += 1
                if x[i] == low:
                    cold = True
                    gap = min(x[:i] + x[i+1:]) - low
                    separation = max(separation, min(gap, low - y[i]))
            else:
                counts[3] += y[i] > high
                width = min(y[i], high) - low
                counts[4] += width > 0
                widths += width
        counts[0] += cold
    n = len(rows)-1
    expected = (n, *counts, widths/(q*max(1, 4*n-counts[2])), shortage/q,
                _down(Fraction(separation, 2*q)),
                _down(max(0, Fraction(separation, 2*q)-allowance)))
    for key, value in zip(list(UNITS["local"])[1:], expected, strict=True):
        # Only this analytic mean depends on SciPy's native matrix exponential.
        # Bound fields and every observation retain strict binary agreement.
        if record["profile"] == 0 and key == "mean_width_k":
            if abs(record[key] - value) > 1e-12:
                raise ValueError("native source width exceeds numerical tolerance")
        elif record[key] != value:
            raise ValueError("incorrect local row feasibility or heat ambiguity")


def _verify_floor(rows, q, record, allowance):
    """Check a dual interval witness and construct four primal temperatures at each step."""
    radii = []
    for free, key, prefix in [(False, "fixed_minimax_k", ""), (True, "all_minimax_k", "free_")]:
        times = [record[prefix + col] for col in ("start_s", "stop_s")]
        r, k = [int(t/DT) for t in times]
        if times != [r*DT, k*DT] or not ((r == k == 0) or 0 <= r < k < len(rows)):
            raise ValueError("invalid cold-floor time witness")
        radius = 0
        if k:
            drop = min(rows[r][:4]) - min(rows[k][:4])
            gap = min(min(row[4:]) for row in rows[r:k]) - min(rows[k][:4])
            radius = min(drop//(2 if free or r else 1), gap//(2 if free else 1))
            if radius <= 0:
                raise ValueError("nonpositive cold-floor witness")
        if record[key] != _down(Fraction(radius, q)):
            raise ValueError("cold-floor dual certificate")
        move = radius if free else 0
        latent = [t - move for t in rows[0][:4]]
        for old, new in pairwise(rows):
            donor = min(*latent, old[4]-move, old[5]-move)
            latent = [max(t - radius, donor) for t in new[:4]]
            if any(x > t + radius for x, t in zip(latent, new[:4], strict=True)):
                raise ValueError("cold-floor certificate has no matching primal")
        radii.append(radius)
    # Reverse path: incremental optimum = positive part of weight − preceding increment.
    gain = total = 0
    for k in range(len(rows)-2, -1, -1):
        gap = max(0, min(rows[k]) - min(rows[k+1][:4]))
        gain = max(0, (1 if k else 2)*gap**2 - gain)
        total += gain
    attained = not radii[0]
    if not attained:
        cap = min(min(x[4:]) for x in rows[:-1])
        start = min(rows[0][:4])
        deviations = [start - min(x[:4]) for x in rows[1:]]
        # Every suffix is nonnegative exactly when no proper prefix exceeds the total.
        if (start <= cap and min(deviations) >= start - cap
                and max(accumulate(deviations, initial=0)) == sum(deviations)):
            candidate = 0
            for row in rows[1:]:
                values = row[:4]
                i = values.index(min(values))
                candidate += (values[i]-start)**2
                values[i] = start
                if min(values) < start:
                    break
            else:
                total = 2*candidate
                attained = True
    mse = Fraction(max(2*radii[0]**2, total), 8*(len(rows)-1)*q**2)
    if record["mse_attained"] != int(attained):
        raise ValueError("MSE attainment certificate")
    if (record["mse_lower_k2"] != _down(mse)
            or record["after_display_lower_k"] != _down(max(0, Fraction(radii[1], q) - allowance))):
        raise ValueError("disjoint interval or display bound")


def _verify_cut(rows, q, record):
    """Sort once per step. Bound the single capacity fraction C_i / (C_i + C_j)."""
    limits = {}
    for k, (x, y) in enumerate(pairwise(rows)):
        order = sorted(range(6), key=x.__getitem__)
        i, j = sorted(order[:2])
        gap = x[order[2]] - x[order[1]]
        if j >= 4 or gap <= 0 or min(y[:4]) < x[order[0]]:
            continue
        u, v = y[i]-x[i], y[j]-x[j]
        if min(u, v) >= 0 or max(u, v) < 0:
            continue
        bound = Fraction(-v, u-v)
        limits.setdefault((i, j), [[], []])[int(u < v)].append((bound, k, gap, abs(u-v)))
    both = conflicts = 0
    witness = (-1, -1, -1., -1., 0.)
    for i, j in sorted(limits):
        lower, upper = limits[i, j]
        if not (lower and upper):
            continue
        both += 1
        lo, p, g, s = max(lower, key=lambda x: (x[0], -x[1]))
        hi, t, h, w = min(upper)
        if lo > hi:
            conflicts += 1
            if conflicts == 1:
                intersection = (lo-hi) / (Fraction(2, s) + Fraction(2, w))
                radius = min(Fraction(min(g, h), 2), intersection) / q
                witness = (i, j, p*DT, t*DT, _down(radius))
    if tuple(record.values())[1:] != (both, conflicts, *witness):
        raise ValueError("incorrect reciprocal cut certificate")


def _check_controls(records, cases):
    """A separate graph expansion for the native and pulse runs. No observation export."""
    free, ground, end, _ = _series()
    initial, powers = native_case()
    seq = iter(records)
    for pid, data in cases[:4]:
        x = initial.copy() if pid == 0 else np.full(6, 25.)
        for k, sample in enumerate(data):
            row = next(seq, {})
            target = x[S+B] if pid < 2 else sample
            if (list(row) != list(CONTROL)
                    or tuple(row.values())[:3] != (pid, k, DT*k)
                    or not np.allclose(tuple(row.values())[3:], target, rtol=0,
                                       atol=1e-10 if pid < 2 else 0)):
                raise ValueError("wrong OLTEM control trajectory")
            if k+1 < len(data) and pid == 0:
                x = 25 + end @ np.r_[x-25, powers[k]]
            if k+1 < len(data) and pid == 1:
                rhs = powers[2+2*k] - (free+ground) @ (x-25)
                x[S] += DT*rhs[S]/rc.CAPACITIES[S]
    if next(seq, None) is not None:
        raise ValueError("unexpected OLTEM temperature record")


def verify(traces, report, data=None):
    mode, cases = _cases(data)
    if set(traces) != set(UNITS) | {"oltem_controls"}:
        raise ValueError("OLTEM stream inventory")
    _check_controls(traces["oltem_controls"], cases)
    for key, fields in UNITS.items():
        if len(traces[key]) != len(cases):
            raise ValueError("missing profile")
        for (pid, _), row in zip(cases, traces[key], strict=True):
            if (list(row) != list(fields) or row["profile"] != pid
                    or not all(isinstance(v, Real) and not isinstance(v, bool)
                               and math.isfinite(v) for v in row.values())):
                raise ValueError("invalid profile, signal or numeric type")
    for i, (pid, values) in enumerate(cases):
        allowance = _allowance(mode, pid)
        z, q = _grid(values, bool(allowance))
        rows = z.tolist()
        _verify_local(rows, q, traces["local"][i], allowance)
        _verify_floor(rows, q, traces["floor"][i], allowance)
        _verify_cut(rows, q, traces["cut"][i])
    if report != _report(mode, traces):
        raise ValueError("OLTEM protocol or metrics")
    return dict(verified_profiles=len(cases), verified_intervals=sum(len(v)-1 for _, v in cases),
                certified_radii=2*len(cases), conflicts=sum(r["conflicts"] for r in traces["cut"]))
