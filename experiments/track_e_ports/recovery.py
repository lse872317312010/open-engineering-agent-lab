"""Outer interval witness for an unknown, constant opposing torque at t=0.300 s."""

from fractions import Fraction as F

from experiments.track_e_crosschecks.source.zhang import bounds as b

Q = b.Q
T7 = [88, 57, 100, 78, 110, 82]
# Conservative earlier endpoints. The last-digit treatment of 0.1 s needs
# a separate branch. No conclusion on that branch from this enclosure.
EARLIEST_MS = (87, 56, 99, 77, 105, 81)
# Exploratory lower witnesses for adaptive subdivision. The interval checks,
# not the numerical scan that suggested these targets, justify the bounds.
GOAL = (28, 55, 24, 55, F(61, 4), 55)
PLOTS = [
    (710, 35, 371),
    (735, 48, 403),
    (724, 29, 375),
    (717, 36, 375),
    (727, 40, 366),
    (708, 34, 369),
]


def jump(q2, lo, hi, pair):
    # Load velocity unit D=opposing torque/(JL*omega), normalized tau=omega*t.
    # y(0)=y''(0)=y''''(0)=0, y'(0)=1, y'''(0)=-1/q².
    # y1 = y''+2by'+y, y0=y1''+2ay1'+y1.
    ipf = q2[0] != Q
    v = b.point([[0]] * (4 + int(ipf)))
    b0, b1 = pair
    u0 = Q - b.ceildiv(Q * Q, q2[0])
    u1 = Q - Q * Q // q2[1]
    b.set_range(v, -4, 0, 2 * b0, 2 * b1)
    b.set_range(v, -3, 0, u0, u1)
    v.m[-1, 0] = Q
    if ipf:
        b.set_range(v, 0, 0, 2 * (lo + b0) * u0 // Q, b.ceildiv(2 * (hi + b1) * u1, Q))
    return v


def bound(seq, terms, x, start):
    values = b.grid(seq, x, start + 8, 8)
    mass = values.mag.max()
    norm = b.operator_norm(terms[0])
    block = b.operator_norm(seq[12])
    if block >= Q:
        return None
    # 256 strips of width 1/8 cover 32 units. Bound the time derivatives
    # through five and use ||A||_inf<=5 at distance 1/16 for the remainder.
    # The operator norm over 32 units is below one on accepted cells.
    middle = sum((part @ values).mag for part in terms).max()
    rem = b.ceildiv(norm * mass * 2 * 5**6, Q * 720 * 16**6)
    future = b.ceildiv(2 * norm * mass * block, Q * Q)
    return max(middle + rem, future)


def cell(key, lo, hi, earliest):
    r, q2, w, *_ = b.system_key(key)
    a, c, x, p = b.cascade(r, q2, lo, hi)
    v = jump(q2, lo, hi, p)
    seq = b.powers(a)
    terms = b.derivative_rows(a, c)
    # reference residue for both channels at all t>=0.3 s
    start = 128 * 3 * w[0] // (10 * Q)
    initial = bound(seq, terms, x, start)
    if initial is None or initial >= Q // 20:
        return None
    early = 128 * 13 * w[0] // (1000 * Q)
    witness = c @ b.advance(seq, v, early)
    g = (witness.m - witness.r)[1, 0]
    if g <= 0:
        return None
    d0 = earliest * 128 * w[0] // (1000 * Q)
    late = bound(seq, terms, v, d0)
    if not late:
        return None
    # For any channel reaching the edge of the 5% strip after d0, the
    # triangle inequality gives a lower bound on D and hence the early dip.
    lower_D = F(5 * Q - 100 * initial, 2 * late)
    lower_drop = lower_D * F(g, Q) - F(50 * initial, Q)
    return lower_drop, dict(
        a=[str(lo), str(hi)],
        residual_Q=str(initial),
        early_128=early,
        onset_128=d0,
        early_Q=str(g),
        late_Q=str(late),
        drop=float(lower_drop),
        required_nm=float(lower_D * F(w[0], Q) * b.JL),
    )


def solve(i, earliest, threshold, depth=12):
    key = list(b.CASES)[i]
    initial = b.system_key(key)[3]

    def visit(lo, hi, d):
        v = cell(key, lo, hi, earliest)
        if v is not None and v[0] > threshold:
            yield v[1]
        elif d >= depth:
            raise ValueError("too wide")
        else:
            mid = (lo + hi) // 2
            yield from visit(lo, mid, d + 1)
            yield from visit(mid, hi, d + 1)

    return list(visit(initial, Q, 0))


def enclose():
    """Uniform in both damping ratios on the ordered equal-radius family."""
    results = {}
    for i, key in enumerate(b.CASES):
        bot, top, y = PLOTS[i]
        w = b.system_key(key)[2]
        first = b.system_key(key)[3]
        data = solve(i, EARLIEST_MS[i], GOAL[i])
        for row in data:
            left, right = map(int, row["a"])
            b.require(left == first and first < right <= Q, "damping cover")
            b.require(0 < row["early_128"] * 10 * Q < 128 * w[0], "witness outside first 100 ms")
            first = right
        b.require(first == Q, "damping endpoint")
        dip = min(row["drop"] for row in data)
        obs = 50 - (bot - y) * 70 / (bot - top)
        results[key] = dict(
            figure=i + 14,
            printed_ms=T7[i],
            earliest_ms=EARLIEST_MS[i],
            necessary_load_lower_nm=min(r["required_nm"] for r in data),
            necessary_early_dip_lower_rad_s=dip,
            nominal_axis_dip_rad_s=obs,
            discrepancy_lower_rad_s=dip - obs,
            requires_reverse=dip > 50,
            excluded_for_peak_budgets_rad_s={str(e): dip > obs + e for e in (1, 2, 4, 6)},
            subdivisions=data,
            threshold=str(GOAL[i]),
            covers_half_last_digit=i != 2,
        )
    return dict(
        fixed_point_scale=str(Q),
        by_case=results,
        conditions="Table 6 nominal, ±5% about 50, continuous ideal torque, opposing step. "
        "Read as an implication of a late exit. Fig.16 at ±50 ms not excluded.",
    )
