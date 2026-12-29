"""Independent replay checks for Wróbel et al. (10.3390/en18236113).

No subject model imports. Reconstruct the published test-1 constants directly,
including the conditional stand substitution, and read only evidence files.
"""

import csv
import json
from bisect import bisect_right
from fractions import Fraction as Q
from hashlib import sha256
from itertools import product
from math import lcm
from pathlib import Path

import numpy as np
from scipy.linalg import expm

H, A, P = Q(1, 2000), Q(7, 10), 120
T, TC = Q(203, 1000), Q(26, 10000)  # both mechanical constants are T
SPLIT = T * TC
SCALE = 10**13
Q1 = 4 * A * P * T
Q2 = 2 - T * TC * (4 * A**2 + 2) * P**2
Q3 = Q1 * (SPLIT * P**2 - 1)
Q4 = -T * SPLIT * P**4
KERNELS = ("load_zero", "load_split", "scaled_load_inf", "shaft_inf", "shaft_split",
           "shaft_from_load", "forced_kernel")
FIELDS = ("gain", "drop_zero", "drop_split", "shaft_inf", "shaft_split", "required_drop",
          "required_shaft", "allowed_multi_load", "minimum_max_mae_distance")


def _error(w, v, s, m):
    """Matched simultaneous error update before the coordinate change."""
    return (w - H * (s + Q1*w) / T, v + H * (s - m - Q3*w) / T,
            s + H * (w - v - Q2*w) / TC, m - H * Q4*w)


def _transformed_map():
    columns = []
    for y, s, v, load in ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)):
        w1, w2, sn, ln = _error(y / T, (-SPLIT*v-y) / T, s, load)
        columns.append([w1*T, sn, -T*(w1+w2) / SPLIT, ln])
    return [[str(x) for x in row] for row in zip(*columns, strict=True)]


def _sequence(initial, recurrence):
    """Scalar characteristic recurrence. y[k] = N[k] / (den * 1000**k)."""
    den = lcm(*(x.denominator for x in initial))
    values = [int(y*den*1000**i) for i, y in enumerate(initial)]
    factors = [c*1000**i for i, c in enumerate(recurrence, 1)]
    if any(c.denominator != 1 for c in factors):
        raise ValueError("nonintegral scalar recurrence")
    for i in range(2001):
        if i >= len(initial):
            values.append(sum(c.numerator*values[i-j] for j, c in enumerate(factors, 1)))
        n = values[i] * SCALE
        yield n // den, -((-n) // den), (abs(n)+den-1) // den
        den *= 1000


def _independent_kernels():
    # (z-1)^4 + k(z-1)^3 + d(z-1)^2 + g(z-1) + (h*p)^4.
    # The forced three-state subsystem omits the last term and divides by z-1.
    k = 4*A*P*H
    d = (4*A*A+2)*(P*H)**2
    g = k*(P*H)**2
    quartic = [4-k, -6+3*k-d, 4-3*k+2*d-g, -1+k-d+g-(H*P)**4]
    cubic = [3-k, -3+2*k-d, 1-k+d-g]
    shaft, load = (0, 0, 1, 0), (0, 0, 0, 1)
    seeds = []
    for _ in range(4):
        s, m = shaft[2:]
        t, n = load[2:]
        seeds.append([n, n+m, m, s, s+t, t])
        shaft, load = _error(*shaft), _error(*load)
    series = [_sequence(col, quartic) for col in zip(*seeds, strict=True)]
    series.append(_sequence([0, H*H/SPLIT, 2*H*H/SPLIT], cubic))
    return zip(*series, strict=True)


def _check_kernels(output):
    rows = []
    with (output / "kernels.csv").open(newline="") as stream:
        reader = csv.reader(stream)
        header = ["tick"] + [f"{k}_{end}" for k in KERNELS for end in ("lo", "hi")]
        if next(reader, []) != header:
            raise ValueError("kernel columns")
        for i, (line, expected) in enumerate(zip(reader, _independent_kernels(), strict=True)):
            if list(map(int, line)) != [i] + [x for lo, hi, _ in expected for x in (lo, hi)]:
                raise ValueError(f"outward kernel interval at tick {i}")
            rows.append([r[2] for r in expected])
    return rows


def _certificate(sums, start, count, truncation, b):
    # Recompute Table 2 extrema and sum the pre- and post-release parts separately.
    end = start + count
    gain = Q(sums[0][6] - sums[count-1][6], SCALE)
    multi = Q(49, 1000) if truncation else Q(97, 2000)
    classic = Q(111, 1000) if truncation else Q(221, 2000)
    shaft = Q(321, 10000) if truncation else Q(641, 20000)

    def part(j, left, right):
        return Q(sums[left][j]-sums[right][j], count*SCALE)

    low = [Q(5, 4)*part(j, start, b) + 3*part(j, b, end) for j in (0, 1)]
    high = [Q(5, 4)*part(3, start, end) + gain*Q(17, 4)*part(2, b, end),
            Q(5, 4)*part(4, start, end) + gain*(multi+Q(17, 4)*part(1, b, end))]
    gap = max(Q(0), min((classic-multi-max(low))/2, shaft-high[0], (shaft-high[1])/(1+gain)))
    return [gain, *low, *high, classic-multi, shaft, multi, gap]


def _check_bounds(output):
    rows = _check_kernels(output)
    # Python ints throughout. No floating-point sums or matrix powers.
    sums = [[0]*7]
    for row in reversed(rows):
        sums.append([a+b for a, b in zip(row, sums[-1], strict=True)])
    sums.reverse()
    bounds = json.loads((output / "bounds.json").read_text())
    if (bounds.get("comparison_split_s2") != str(SPLIT) or bounds.get("period_s") != str(H)
            or bounds.get("integer_scale") != SCALE
            or bounds.get("normalized_map") != _transformed_map()):
        raise ValueError("normalized comparison map")
    releases = []
    cases = product(((0, 2000), (1, 2000), (0, 2001)), (False, True))
    with (output / "release.csv").open(newline="") as stream:
        reader = csv.reader(stream)
        if next(reader, []) != ["start", "count", "truncation", "boundary", *FIELDS]:
            raise ValueError("release columns")
        for ((start, count), trunc), report in zip(cases, bounds["conventions"], strict=True):
            first = None
            for b in range(start, 1001):
                values = _certificate(sums, start, count, trunc, b)
                numeric = list(map(float, values))
                if list(map(float, next(reader, []))) != [start, count, int(trunc), b, *numeric]:
                    raise ValueError(f"release inequality at {start}, {count}, {trunc}, {b}")
                if first is None and values[-1] > 0:
                    first = b
            if not all((
                report.get("start") == start, report.get("count") == count,
                report.get("truncation") is trunc, report.get("assumed_change_tick") == 1000,
                report.get("sufficient_first_change_tick") == first,
                report.get("conditional_incompatibility") is (values[-1] > 0),
                report.get("exact") == dict(zip(FIELDS, map(str, values), strict=True)),
                report.get("numeric") == dict(zip(FIELDS, numeric, strict=True)),
            )):
                raise ValueError("nominal bound or onset threshold")
            releases.append(first)
        if next(reader, None) is not None:
            raise ValueError("unexpected release row")
    return releases


def _load(output, name, header, count):
    with (output / name).open() as stream:
        if stream.readline().strip().split(",") != header.split():
            raise ValueError(f"{name} layout")
        values = np.loadtxt(stream, delimiter=",", comments=None, ndmin=2)
    if values.shape != (count, len(header.split())) or not np.isfinite(values).all():
        raise ValueError(f"{name} shape or nonfinite values")
    return values


def _close(actual, expected, tol, name):
    gap = float(np.max(abs(actual - expected)))
    if not gap <= tol:
        raise ValueError(f"{name} differs by {gap}")
    return gap


def _maps(step=H):
    """Augment continuous mechanics by held load and drive. RK4 polynomial is a check."""
    t, c, h = float(T), float(TC), float(step)
    a = np.zeros((5, 5))
    a[:3] = [[0, 0, -1/t, 0, 1/t], [0, 0, 1/t, -1/t, 0], [1/c, -1/c, 0, 0, 0]]
    x, eye = h*a, np.eye(5)
    rk = eye
    for j in (4, 3, 2, 1):
        rk = eye + x @ rk / j
    return eye+x, expm(x), rk


def _horizon(output, maps):
    data = _load(output, "horizon.csv", "test method tick time_s state base first second "
                 "move_box_min move_box_max bound eq5_index", 108)
    expected = []
    for test, (limit, shaft) in enumerate(((3, 3), (3, 1.5), (1.5, 1.5)), 1):
        for m, f in enumerate(maps):
            uv = np.array(list(product((-limit, limit), repeat=2)))
            x = np.tile([0., 0., -1.25, -1.25, 0.], (4, 1))
            for k in range(4):
                for j in range(3):
                    corners = x[:, j]
                    a, b = corners @ uv / (4*limit**2)
                    expected.append([test, m, k, k/2000, j, corners.mean(), a, b,
                                     corners.min(), corners.max(), shaft if j == 2 else 1.5,
                                     int(k < 3)])
                x[:, 4] = uv[:, int(k > 0)]
                x = x @ f.T
    return _close(data, np.asarray(expected), 1e-12, "horizon corners")


def _weights(low, high, bounds):
    """Solve for a mixture of just the two outer endpoints, independently of the center."""
    delta = high - low
    fixed = delta == 0
    blocked = (fixed & (np.abs(low) > bounds)).any(axis=1)
    d = np.where(fixed, 1, delta)
    lhs, rhs = (-bounds-low)/d, (bounds-low)/d
    lower = np.maximum(0, np.where(fixed, 0, np.minimum(lhs, rhs)).max(axis=1))
    upper = np.minimum(1, np.where(fixed, 1, np.maximum(lhs, rhs)).min(axis=1))
    ok = ~blocked & (lower <= upper)
    return np.where(ok, 6*lower-3, 3), np.where(ok, 6*upper-3, -3), ok


def _constraints(rows, test, bank, commands, shaft, f):
    # All simultaneous 3- and 4-sample constraints. Low and high define the segment.
    x = bank[:1998]
    path = [x]
    for offset in (0, 1, 1):
        x = x @ f[:4, :4].T + commands[offset:offset+1998, None, None]*f[:4, 4]
        path.append(x)
    t = np.arange(1998)
    for terminal in (0, 1):
        pred = np.concatenate([u[:, :, :3] for u in path[:3+terminal]], axis=2)
        limits = np.tile([1.5, 1.5, shaft], 3+terminal)
        margin = (limits-np.abs(pred)).min(axis=2)
        low, high, ok = _weights(pred[:, 1], pred[:, 3], limits)
        target = np.column_stack([np.full_like(t, test), t, t/2000, np.full_like(t, terminal),
                                  margin, low, high, margin[:, 0] >= 0, margin[:, 2] >= 0, ok])
        _close(rows[terminal::2], target, 1e-10, "constraint intersections")


def _commands(raw, case):
    # Thresholds where the next of the 242 visible drive columns is nearest.
    cuts = range(1000, 241*2000, 2000)
    columns = np.array([bisect_right(cuts, k*241) for k in range(2000)])
    first, last = raw["drive_endpoints_px"][case]
    marks = np.array([first, *[r[6:8] for r in raw["tests"][case]], last])
    return columns, (1740 - marks[columns].sum(axis=1))*3/164


def _check_graph(output, raw):
    boxes = _load(output, "graph_boxes.csv", "test x time_s ml lo_w1 lo_w2 lo_ms lo_me "
                  "hi_w1 hi_w2 hi_ms hi_me", 720)
    trace = _load(output, "trace.csv", "test x_right time_s me_left ml_left me_right ml_right "
                  "graph_w1 graph_w2 graph_ms native_w1 native_w2 native_ms analytic_w1 "
                  "analytic_w2 analytic_ms free_w1 free_w2 free_ms", 717)
    zoh = _maps(Q(1, 482))[1]
    rk = np.linalg.matrix_power(_maps(Q(1, 2410))[2], 5)
    x = np.arange(1, 241)
    load = np.where(x <= 120, -1.25, .75)

    def step(state, f, second):
        half = f @ state
        half[3:] = second[3:]
        return f @ half

    for j, source in enumerate(raw["tests"]):
        levels = ([208, 456, 622, 870] - np.array(source).reshape(240, 4, 2).transpose(2, 0, 1))
        high, low = levels * [1, 1, 6, 6] / 164
        expected = np.column_stack([np.full(240, j+1), x, x/241, load, low, high])
        _close(boxes[j*240:(j+1)*240], expected, 1e-14, "graph ink intervals")
        mid = (low+high)/2
        left = np.c_[mid[:, :3], load, mid[:, 3]]
        # Two independent half holds with the switch at their shared edge.
        free = left[0]
        for i in range(239):
            first, second = left[i], left[i+1]
            free = step(free, rk, second)
            want = np.r_[j+1, i+2, (i+2)/241, first[[4, 3]], second[[4, 3]], second[:3],
                         step(first, rk, second)[:3], step(first, zoh, second)[:3], free[:3]]
            _close(trace[j*239+i], want, 1e-10, "graph half-bin replay")


def _paths(zoh, euler, command, load, measured):
    """Exponential plant under held inputs, raw observer recursion under measured speed."""
    plant = np.zeros((2000, 4))
    plant[0, 2] = -1.25
    plant[:, 3] = load
    observer = np.empty((2000, 4, 4))
    observer[0] = [[0, 0, m, m] for m in (-3, 0, 3, 0)]
    correction = np.array([Q1/T, Q3/T, Q2/TC, Q4], dtype=float)*float(H)
    for i in range(1999):
        plant[i+1, :3] = zoh[:3, :4] @ plant[i] + zoh[:3, 4]*command[i]
        u = command[[i, i, i, max(0, i-1)]]
        observer[i+1] = (observer[i] @ euler[:4, :4].T + u[:, None]*euler[:4, 4]
                         + (measured[i]-observer[i, :, 0, None])*correction)
    return plant, observer


def _check_replay(output):
    data = Path(__file__).with_name("fig4.json").read_bytes()
    digest = "5a447c4368f517591274511fb3928b1c05eb228183f4dfc410e2136991d2a2ff"
    if sha256(data).hexdigest() != digest:
        raise ValueError("Fig. 4 readings changed")
    raw = json.loads(data)
    _check_graph(output, raw)
    roles = " ".join(f"{role}_{state}_pu" for role in ("low", "single", "high")
                     for state in ("w1", "w2", "ms", "ml"))
    native = _load(output, "native.csv", "test tick time_s figure_x drive_center_pu me_pu "
                   "drive_limit_pu shaft_limit_pu theta1_rad omega1_rad_s theta2_rad omega2_rad_s "
                   "w1_pu w2_pu ms_pu ml_pu analytic_w1_pu analytic_w2_pu analytic_ms_pu "
                   + roles + " stale_ml_pu shaft_outside speed_outside", 6000)
    windows = _load(output, "constraint_windows.csv", "test tick time_s terminal_included "
                    "actual_margin low_margin single_margin high_margin m_min m_max "
                    "actual_ok single_ok some_m_ok", 11988)
    euler, zoh, rk = _maps()
    horizon = _horizon(output, (euler, zoh, rk))
    peak_plant = peak_observer = 0.
    t = np.arange(2000)
    load = np.where(t < 1000, -1.25, .75)
    base = 1450 * np.pi / 30
    for j, x in enumerate(np.split(native, 3)):
        cols, mid = _commands(raw, j)
        limit, shaft = (3 if j < 2 else 1.5), (3 if j == 0 else 1.5)
        cmd = np.clip(mid, -limit, limit)
        _close(x[:, :8], np.column_stack([np.full_like(t, j+1), t, t/2000, cols, mid, cmd,
                                          np.full(2000, limit), np.full(2000, shaft)]),
               1e-14, "command clock")
        pu = x[:, 12:16]
        _close(pu[:, 3], load, 0, "load onset")
        expected, estimates = _paths(zoh, euler, cmd, load, pu[:, 0])
        peak_plant = max(peak_plant, _close(pu, expected, 3e-7, "native vs exponential"))
        _close(x[:, 16:19], expected[:, :3], 1e-10, "analytic trajectory")
        _close(np.c_[x[:, 9], x[:, 11], (x[:, 8]-x[:, 10])/float(TC)]/base, pu[:, :3],
               1e-11, "SI mapping")
        _close(x[0, [8, 10]], [base*(-1.25)*float(TC), 0], 1e-13, "initial angles")
        # The RK4 velocity mean is I + X/2 + X²/6 + X³/24, X = h A.
        delta = euler - np.eye(5)
        average = np.eye(5) + delta/2 + delta@delta/6 + delta@delta@delta/24
        _close(np.diff(x[:, [8, 10]], axis=0),
               float(H)*base*(np.c_[pu[:-1], cmd[:-1]] @ average[:2].T), 1e-11, "SI positions")
        _close(pu[1:, :3], np.c_[pu[:-1], cmd[:-1]] @ rk[:3].T, 1e-10, "RK4 transitions")
        y = np.c_[estimates[:, :3].reshape(2000, 12), estimates[:, 3, 3]]
        peak_observer = max(peak_observer, _close(x[:, 19:32], y, 1e-10, "observer or delay"))
        flags = np.c_[abs(pu[:, 2]) > shaft, np.max(abs(pu[:, :2]), axis=1) > 1.5]
        _close(x[:, 32:], flags, 0, "plant limit flags")
        bank = np.concatenate((pu[:, None], x[:, 19:31].reshape(2000, 3, 4)), axis=1)
        _constraints(windows[j*3996:(j+1)*3996], j+1, bank, cmd, shaft, euler)
    return {"graph_intervals": 717, "native_samples": 6000, "constraint_intersections": 11988,
            "native_vs_exponential_pu": peak_plant, "observer_max_pu": peak_observer,
            "horizon_corner_max_pu": horizon}


def verify(output: Path) -> dict:
    """Raise ValueError on mismatched evidence. No paper-level admission is inferred."""
    try:
        releases = _check_bounds(output)
        return {"outward_kernel_pairs": 14007, "release_rows": 6004,
                "first_sufficient_ticks": releases, **_check_replay(output)}
    except (OSError, IndexError, KeyError, TypeError, AttributeError, csv.Error) as exc:
        raise ValueError("missing or malformed Wróbel evidence") from exc
