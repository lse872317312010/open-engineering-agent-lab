"""Rational exclusions for Fang Eq. 14 and an integer enclosure for Fig. 13(c)."""

from fractions import Fraction as F
from math import comb

from benchmarks.ab6_proof import add, div, minus, mul, require, square, taylor, z

S = 10**12
N = 160


def center():
    # (i,p,g*f,g*u_old), theta0=.00375, issue-to-load fraction=1/2.
    t = F(3, 800)
    decay = taylor(z(-F(4, 225)))
    a = mul(decay, taylor(z(0, -t)))
    b = div(mul(minus(z(1), decay), taylor(z(0, -3 * t / 2))), z(F(8, 1125)))
    c, b1, q = z(1, -t), z(".85"), z(".00225")
    pred = [minus(c, b1), b1, z(-1), z(1)]
    bias = [minus(z(), q), q, z(1), z()]
    command = [minus(x, mul(c, y)) for x, y in zip(bias, pred, strict=True)]
    mat = [[a, z(), z(), b], pred, bias, command]
    # The Taylor remainders and rounding are covered by 20 units per cell.
    d = [[20] * 4 for _ in range(4)]
    d[0][0] += 750_000_000
    d[0][3] += 8_437_500_000
    d[1][0] += 750_000_000
    for j, (r, i) in enumerate(pred):
        d[3][j] += ceil(750_000_000 * (abs(r) + abs(i)), 1)
    d[3][0] += 751_000_000
    return [[tuple(round(u * S) for u in value) for value in row] for row in mat], d


def product(a, b):
    x, y = a
    u, v = b
    return x * u - y * v, x * v + y * u


def dot(a, b):
    v = [product(x, y) for x, y in zip(a, b, strict=True)]
    return sum(x for x, _ in v), sum(y for _, y in v)


def ceil(n, d=S):
    return -(-n // d)


def bound(m, v):
    return [ceil(sum(x * y for x, y in zip(row, v, strict=True))) for row in m]


def certificate():
    """Use exact integer matrix powers, then round nonnegative bounds upwards."""
    m, spread = center()
    power = [[(int(i == j), 0) for i in range(4)] for j in range(4)]
    pulse = [(0, 0)] * 4
    powers, homogeneous, driven, trace = [], [], [], []
    scale, peak, tail, word_gain = 1, 0, 0, 0
    for n in range(N + 1):
        mag = [[ceil(S * (abs(x) + abs(y)), scale) for x, y in row] for row in power]
        powers.append(mag)
        growth = [sum(row) for row in mag]
        error = [0] * 4
        for k in range(n):
            kernel = powers[n - 1 - k]
            for j, val in enumerate(bound(kernel, homogeneous[k])):
                growth[j] += val
            if n <= 40:
                for j, val in enumerate(bound(kernel, driven[k])):
                    error[j] += val
        homogeneous.append(bound(spread, growth))
        word_gain = max(word_gain, growth[3])
        if n <= 40:
            cover = [
                ceil(S * (abs(x) + abs(y)), scale) + error[j] for j, (x, y) in enumerate(pulse)
            ]
            driven.append(bound(spread, cover))
            peak = max(peak, cover[3])
            x, y = pulse[0]
            delta = ceil(S * (5 * abs(x) + abs(5 * y - scale)), 5 * scale) + error[0]
            trace.append(dict(n=n, current_error_bound_a=delta / S, word_bound_a=cover[3] / S))
            if n >= 31:
                tail = max(tail, delta)
            if n == 40:
                # Incremental equilibrium (r, r, (C-1)*r+u, u), |u|<=.002.
                x, y = pulse[1]
                dp = ceil(S * (5 * abs(x) + abs(5 * y - scale)), 5 * scale) + error[1]
                residual = max(delta, dp, cover[2] + 3 * S // 1000, cover[3] + S // 500)
        if n < 40:
            pulse = [dot(row, pulse) for row in m]
            x, y = pulse[3]
            pulse[3] = (x, y + scale * S // 5)
        if n < N:
            power = [[dot(row, col) for col in zip(*power, strict=True)] for row in m]
            scale *= S
    gain = max(growth)
    # Full blocks contract. The remainder contributes at most word_gain.
    later = S // 500 + ceil(word_gain * residual)
    voltage = 225 * (max(peak, later) + S // 500)
    require(gain < S and 100 * tail < 3 * S and 3 * voltage**2 < (100 * S) ** 2, "P3 enclosure")
    return dict(
        scale=S,
        power=N,
        block_norm=gain / S,
        tail_a=tail / S,
        residual_a=residual / S,
        word_gain=word_gain / S,
        later_scaled_word_a=later / S,
        voltage_v=voltage / S,
        low_rad_s=30,
        high_rad_s=45,
    ), trace


# h = beta1, b2 in the voltage-state convention, Table 2 modulus, test radius
TABLE = {
    "p1": (z(".85", "-.15"), z(".9", ".7"), ".9235", ".956", "2.2257"),
    "p2": (z(".85", "-.15"), z(".15", ".2"), ".9913", ".9924", "2.1986"),
    "p3": (z(".85"), z(".50625"), ".9712", ".98", "3.518"),
}


def schur(t, h, b2, radius):
    """Necessary strict inequalities for the cubic of Eq. 14 inside radius."""
    c = z(1, -t)
    v = mul(c, minus(c, h))
    q = div(b2, z(90))
    p = [
        z(radius**3),
        mul(z(-(radius**2)), add(z(1), h)),
        mul(z(radius), add(v, h, q)),
        minus(z(), v),
    ]
    margins = []
    while len(p) > 1:
        a, b = p[0], p[-1]
        margins.append(square(a) - square(b))
        p = [
            minus(mul(x, (a[0], -a[1])), mul(b, (y[0], -y[1])))
            for x, y in zip(p[:-1], p[:0:-1], strict=True)
        ]
    return margins


def norm_test(t, h, b2):
    """Either unstable, or a specific point of the unit circle exceeds 12/5."""
    margins = schur(t, h, b2, F(1))
    c = z(1, -t)
    v, q = mul(c, minus(c, h)), div(b2, z(90))
    for k in (-3, -2, -1, 1, 2, 3):
        x = div(z(5, k), z(5, -k))
        f = mul(minus(x, z(1)), minus(x, h))
        num = add(f, f, q)
        den = add(mul(x, add(f, q)), mul(v, minus(x, z(1))))
        margins.append(144 * square(den) - 25 * square(num))
    return margins


def bernstein(values):
    # Interpolate at u=k/n using forward differences. Convert powers to Bernstein.
    n = len(values) - 1
    basis, coeff = [F(1)], [F(0)] * (n + 1)
    for k in range(n + 1):
        for j, x in enumerate(basis):
            coeff[j] += x * values[0]
        values = [b - a for a, b in zip(values, values[1:], strict=False)]
        basis = [(n * a - k * b) / (k + 1) for a, b in zip([0] + basis, basis + [0], strict=True)]
    return [sum(coeff[j] * comb(i, j) / comb(n, j) for j in range(i + 1)) for i in range(n + 1)]


def split(p):
    left, right = [], []
    while p:
        left.append(p[0])
        right.append(p[-1])
        p = [(a + b) / 2 for a, b in zip(p, p[1:], strict=False)]
    return left, right[::-1]


def exclude(polys, depth=0):
    for j, p in enumerate(polys):
        if max(p) < 0:
            return [(depth, j)]
    require(depth < 20, "unproved Schur region")
    a, b = zip(*(split(p) for p in polys), strict=True)
    return exclude(a, depth + 1) + exclude(b, depth + 1)


def table_check():
    result = {}
    for name, (h, b2, published, lower, peak) in TABLE.items():
        samples = [schur(F(k, 8) - 1, h, b2, F(lower)) for k in range(17)]
        cells = exclude([bernstein(v) for v in zip(*samples, strict=True)])
        gains = [norm_test(F(k, 8) - 1, h, b2) for k in range(17)]
        witnesses = exclude([bernstein(v) for v in zip(*gains, strict=True)])
        result[name] = dict(
            table_hinf=float(peak),
            stable_hinf_floor=2.4,
            gain_cells=len(witnesses),
            table_radius=float(published),
            lower_radius=float(lower),
            cells=len(cells),
            depth=max(depth for depth, _ in cells),
        )
    return result
