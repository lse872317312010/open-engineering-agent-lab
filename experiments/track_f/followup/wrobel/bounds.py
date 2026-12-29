"""Conditional Table 2 certificate, independent of all three mechanical time constants."""

from fractions import Fraction as Q
from math import lcm

from experiments.track_f.followup.wrobel.ratios import interval


def normalize(paper):
    """One common matrix in coordinates Y, S, V and (P0/P)L, at any P=T2*Tc>0."""
    stand, case = paper["stand"], paper["test1"]
    h, a, p = (Q(str(x)) for x in (paper["period_s"], case["a"], case["p_per_s"]))
    split = Q(str(stand["t2_s"]))*Q(str(stand["tc_s"]))
    if min(split, h, a, p) <= 0:
        raise ValueError("positive time constants, period and gains required")
    k, d, g = 4*a*p, (4*a*a+2)*p*p, 4*a*p**3
    F = [
        [1-h*k, -h, 0, 0],
        [h*d, 1, h, 0],
        [h*g, 0, 1, h/split],
        [h*split*p**4, 0, 0, 1],
    ]
    return F, h, split


def _integer_powers(matrix, columns, count):
    """Each yielded matrix is F**k restricted to selected columns, times denominator."""
    den = lcm(*(x.denominator for row in matrix for x in row))
    m = [[int(x*den) for x in row] for row in matrix]
    v = [[int(i == j) for i in range(len(m))] for j in columns]
    power = 1
    for _ in range(count):
        yield v, power
        v = [[sum(x*y for x, y in zip(row, col, strict=True)) for row in m] for col in v]
        power *= den


def kernels(paper, count, scale):
    """Return signed scaled enclosures, using exact division once per field and tick."""
    if not (type(count) is int and type(scale) is int and count > 3 and scale > 0):
        raise ValueError("positive integer scale and window required")
    matrix, h, split = normalize(paper)
    inp = h/split
    full = _integer_powers(matrix, [1, 3], count)
    reduced = _integer_powers([r[:3] for r in matrix[:3]], [2], count)

    def enclosure(num, den):
        floor, rem = divmod(num*scale, den)
        return floor, floor+int(bool(rem))

    for (cols, den), ([v], div) in zip(full, reduced, strict=True):
        s, load = cols
        # Endpoints for P in [0,P0] and lambda=P0/P in [0,1]. For lambda=0
        # the scaled load is the contribution from the unit shaft alone.
        values = [load[3], s[3]+load[3], s[3], s[1], s[1]+load[1], load[1]]
        yield (*[enclosure(x, den) for x in values],
               enclosure(v[1]*inp.numerator, div*inp.denominator))


def assumptions(paper):
    """A single error and three bank initial errors each lie on the (S,L) diagonal."""
    case = paper["test1"]
    initial = list(map(lambda x: Q(str(x)), case["initial_pu"]))
    if any(initial[:2]) or initial[2] != initial[3]:
        raise ValueError("both velocities must vanish, initial torques equal")
    bank = [Q(str(x)) for x in case["bank_initial_pairs_pu"]]
    if len(bank) != 3 or bank[case["classic_index"]] != 0:
        raise ValueError("expected the zero classic observer within the bank")
    c = initial[3]
    return abs(c), max(map(abs, bank)), max(abs(c-x) for x in bank)


def _prefix(bounds):
    """Upper sums, before division by the common integer scale."""
    sums = [[0]*len(bounds[0])]
    for row in bounds:
        sums.append([prev+max(abs(a), abs(b))
                     for prev, (a, b) in zip(sums[-1], row, strict=True)])
    return sums


def _limits(data, truncation):
    table = data["table2"]
    target_s = interval(table[2][1], truncation)[0]
    target_l = interval(table[3][1], truncation)[0]
    target_m = interval(table[3][2], truncation)[1]
    return target_s, target_l-target_m, target_m


def _window(prefix, scale, initial, limits, start, count, boundary):
    """Worst endpoint in each convexity case. Outputs are rational upper bounds."""
    end = start+count
    if not 0 <= start <= boundary < end < len(prefix):
        raise ValueError("inconsistent sample convention")
    c, gap, radius = initial
    target_s, target_drop, target_m = limits
    mass = count*scale

    def total(j, frm):
        return Q(prefix[end][j]-prefix[frm][j], mass)

    def reduction(j):
        return c*total(j, start)+(gap-c)*total(j, boundary)

    # For a zero forced state at boundary before a jump in L, convolution
    # lags are 1..end-boundary-1. Include all lags up to count-1 conservatively.
    gain = Q(prefix[count-1][6], scale)
    drop_zero = reduction(0)
    drop_split = reduction(1)
    shaft_inf = c*total(3, start)+gain*radius*total(2, boundary)
    shaft_split = c*total(4, start)+gain*(target_m+radius*total(1, boundary))
    # If each of the three true MAEs differed by at most eps from some
    # publication-compatible entry, the respective bounds relax by at most
    # 2 eps, eps and (1+gain) eps. A positive lower bound excludes an exact fit.
    eps = min((target_drop-max(drop_zero, drop_split))/2, target_s-shaft_inf,
              (target_s-shaft_split)/(1+gain))
    return dict(gain=gain, drop_zero=drop_zero, drop_split=drop_split,
                shaft_inf=shaft_inf, shaft_split=shaft_split,
                required_drop=target_drop, required_shaft=target_s,
                allowed_multi_load=target_m, minimum_max_mae_distance=max(eps, Q(0)))


def sweep(paper, data, bounds):
    """Find a sufficient delay before the first load change, not a necessary one."""
    prefix = _prefix(bounds)
    initial = assumptions(paper)
    if initial[1] < initial[0]:
        raise ValueError("monotonicity of the release sweep requires gap >= |classic|")
    spec = data["rules"]
    boundary, scale = spec["nominal_first_change_tick"], spec["scale"]
    if Q(str(paper["test1"]["fig4_reading"]["jump_s"])) != boundary*Q(str(paper["period_s"])):
        raise ValueError("boundary conflicts with Figure 4 reading")
    rows, results = [], []
    for start, count in spec["windows"]:
        for truncation in (False, True):
            limits = _limits(data, truncation)
            first, previous = None, None
            for b in range(start, boundary+1):
                result = _window(prefix, scale, initial, limits, start, count, b)
                eps = result["minimum_max_mae_distance"]
                if previous is not None and eps < previous:
                    raise ArithmeticError("release bound is not monotone")
                if first is None and eps > 0:
                    first = b
                previous = eps
                rows.append((start, count, int(truncation), b, *map(float, result.values())))
            results.append({
                "start": start, "count": count, "truncation": truncation,
                "sufficient_first_change_tick": first, "assumed_change_tick": boundary,
                "exact": {k: str(v) for k, v in result.items()},
                "numeric": {k: float(v) for k, v in result.items()},
                "conditional_incompatibility": bool(result["minimum_max_mae_distance"] > 0),
            })
    return results, ["start", "count", "truncation", "boundary", *result], rows
