"""Independent exact rational check of the printed Fang Lyapunov matrix.

Only the standard library is used. No OEAL source or NumPy is imported.
The Taylor remainder and perturbation inequalities are stated in the note.
"""

import json
import sys
from fractions import Fraction as F
from math import factorial
from pathlib import Path


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def z(a=0, b=0):
    return F(str(a)), F(str(b))


def add(*terms):
    return tuple(map(sum, zip(*terms, strict=True)))


def mul(a, b):
    x, y = a
    u, v = b
    return x * u - y * v, x * v + y * u


def div(a, b):
    x, y = b
    v = mul(a, (x, -y))
    return tuple(k / (x * x + y * y) for k in v)


def minus(a, b):
    return add(a, mul(z(-1), b))


def square(a):
    return a[0] ** 2 + a[1] ** 2


def taylor(a):
    p = z(1)
    for k in range(11, 0, -1):
        p = add(z(1), div(mul(a, p), z(k)))
    return p


def embed(m):
    top = [[v[0] for v in row] + [-v[1] for v in row] for row in m]
    bottom = [[v[1] for v in row] + [v[0] for v in row] for row in m]
    return top + bottom


def prod(a, b):
    return [
        [sum(x * y for x, y in zip(row, col, strict=True)) for col in zip(*b, strict=True)]
        for row in a
    ]


def diff(a, b):
    return [[x - y for x, y in zip(r, s, strict=True)] for r, s in zip(a, b, strict=True)]


def scale(x, a):
    return [[x * y for y in row] for row in a]


def pd(a):
    require(a == [list(col) for col in zip(*a, strict=True)], "matrix symmetry")
    pivots = []
    while a:
        pivot = a[0][0]
        require(pivot > 0, "non-positive exact LDL pivot")
        pivots.append(float(pivot))
        a = [
            [v - row[0] * col / pivot for v, col in zip(row[1:], a[0][1:], strict=True)]
            for row in a[1:]
        ]
    return min(pivots)


def verify(m):
    require(m["low_factor"] == 0.075 and m["high_factor"] == 0.1, "gain range")
    p = embed(
        [
            [z(x, y) for x, y in zip(left, right, strict=True)]
            for left, right in zip(m["matrix_real"], m["matrix_imag"], strict=True)
        ]
    )
    eye = [[F(int(i == j)) for i in range(8)] for j in range(8)]
    checks = {}
    checks["P_minus_0.99I"] = pd(diff(p, scale(F(".99"), eye)))
    checks["275I_minus_P"] = pd(diff(scale(275, eye), p))
    for index, bound in ((0, ".680"), (3, ".677")):
        unit = [
            [value if row % 4 == index else F(0) for value in vals] for row, vals in enumerate(eye)
        ]
        checks["projection_" + str(index)] = pd(diff(scale(F(bound) ** 2, p), unit))
    # x <= 0.1. Taylor truncation error <= exp(0.1)*0.1^12/12! < 3e-21.
    require(F(10, 9) * F(1, 10) ** 12 / factorial(12) < F("3e-21"), "Taylor remainder")
    decay = taylor(z("-.0375"))
    a = mul(decay, taylor(z(0, "-.05")))
    b = div(mul(minus(z(1), decay), taylor(z(0, "-.1"))), z(".0375"))
    d = div(mul(z(0, -15), minus(z(1), a)), z(".3", ".4"))
    kw = div(minus(z(1), a), b)
    c = z(1, "-.05")
    k = [z(1), z(1), minus(add(kw, c), z(1)), kw]
    v = [[x] for x in [val[0] for val in k] + [val[1] for val in k]]
    k_norm2 = prod(list(zip(*v, strict=True)), prod(p, v))[0][0]
    require(square(b) > F(".96") ** 2, "input divisor")
    require(square(div(d, b)) < F("1.8749") ** 2, "bias")
    require(square(kw) < F(".0626") ** 2 and k_norm2 < F("2.3151") ** 2, "equilibrium derivative")
    b1 = z(".85", "-.15")
    pred = [minus(c, b1), b1, z(-1), z(1)]
    for factor in (".075", ".100"):
        q = mul(z(F(factor) / 8), z(".9", ".7"))
        bias = [minus(z(), q), q, z(1), z()]
        command = [minus(x, mul(c, y)) for x, y in zip(bias, pred, strict=True)]
        mat = embed([[a, z(), z(), b], pred, bias, command])
        require(sum(x * x for row in mat for x in row) < 25, "Frobenius bound")
        qmat = diff(p, prod(list(zip(*mat, strict=True)), prod(p, mat)))
        checks["Q_" + factor + "_minus_0.28I"] = pd(diff(qmat, scale(F(".28"), eye)))
    eps = F("1e-15")
    require(275 * (10 + eps) * eps < F("1e-10"), "Q remainder")
    rho, ref = F("2.3"), F(".96")
    require(275 * F(".138") ** 2 < rho**2, "inner ball")
    vt = F("1.875") + F(".677") * rho
    vs = F("1.875") + (F(".063") + F(".677") * F("2.316")) * ref
    require(max(vt, vs) ** 2 < 12, "voltage headroom")
    it = F(".680") * rho
    isc = (1 + F(".680") * F("2.316")) * ref
    require(F("27.713") ** 2 > 768, "upper voltage")
    require(max(it, isc) + (F("27.713") + 15) / 8 < 15, "intersample trip bound")
    return dict(
        exact_positive_pivots_minima=checks,
        nominal_step_bound_a=float(ref),
        inner_radius_a=0.138,
        uniform_decay_lower=0.27,
    )


if __name__ == "__main__":
    path = next((Path(sys.argv[1]) / "Fang" / "ledger").glob("*.json"))
    print(
        json.dumps(
            verify(json.loads(path.read_text(encoding="utf8"))["metrics"]["certificate"]), indent=2
        )
    )
