"""Analytic stationary holds and outward intervals via python-flint / FLINT Acb."""

import json
from fractions import Fraction
from pathlib import Path

import flint
from flint import acb, acb_poly, arb, ctx
from inputs import CONTRACT_HASH, require, verified

APERTURE_HASH = "461e7a91948f61c136d96e1511e42a8123585d49e07cb78deb83cb8b0296b60f"
PLAN = json.loads(
    verified(Path(__file__).with_name("aperture.json").read_bytes(), APERTURE_HASH, "aperture")
)
require(PLAN["contract"] == CONTRACT_HASH, "parent contract")
require(flint.__version__ == "0.9.0" and flint.__FLINT_VERSION__ == "3.6.0", "unregistered FLINT")
PARAMS = PLAN["flint"]
ctx.prec = PARAMS["precision_bits"]


def rational(x):
    r = Fraction(str(x))
    return arb(r.numerator) / r.denominator


def dyadic(x):
    num, shift = x.man_exp()
    if shift >= 0:
        return Fraction(int(num) << int(shift), 1)
    return Fraction(int(num), 1 << int(-shift))


def bounds(x):
    """Enclose both exact binary endpoints before decimal export. No float conversion."""
    scale = int(PARAMS["export_scale"])
    lo = dyadic(x.lower()) * scale
    hi = dyadic(x.upper()) * scale
    return [lo.numerator // lo.denominator, -((-hi.numerator) // hi.denominator)]


def pencil4(g, q, a, c, d, e, k, f, b):
    z = acb_poly([0, 1])
    p = g * g
    path = a * c * z + a * d + g * a * e
    rhs = f * g * path + (z - p) * (f * a * e + b * (c * z + d))
    return z * z * (z - p) * (z - 1) + k * (z - q) * rhs


def isolate(poly):
    roots = poly.roots(tol=PARAMS["root_tolerance"], maxprec=PARAMS["max_precision_bits"])
    require(len(roots) == poly.degree(), "incomplete Acb isolation")
    rooms = []
    for j, x in enumerate(roots):
        require(poly(x).contains(0), "residual misses zero")
        require(all(not x.overlaps(t) for t in roots[:j]), "overlapping complex roots")
        box = bounds(x.real) + bounds(x.imag) + bounds(abs(x))
        require(
            all(
                0 <= box[i + 1] - box[i] <= PLAN["accept"]["max_export_width_units"]
                for i in (0, 2, 4)
            ),
            "wide enclosure",
        )
        rooms.append(box)
    return sorted(rooms, key=lambda box: (-box[5], box[0], box[2]))


def classify(boxes):
    unit = PARAMS["export_scale"]
    if max(b[5] for b in boxes) < unit:
        return "inside"
    if max(b[4] for b in boxes) > unit:
        return "outside"
    return "unresolved"


def polynomial(hz, scale, gain, age_ns):
    require(isinstance(age_ns, int) and 0 <= age_ns <= 25000, "nanosecond range")
    # Contract interpretation: ±3500/3 Hz, all other decimal inputs exact.
    rate = arb(3500 if hz > 0 else -3500) / 3 if abs(hz) == 3500 / 3 else rational(hz)
    t = arb(1) / 20000
    nominal = arb(1) / 1250
    r = arb(3) / 10
    omega = 2 * arb.pi() * rate

    def hold(length, inductance):
        phase = acb(0, -omega * length).exp()
        decay = (-length * r / inductance).exp()
        return phase * decay, phase * ((1 - decay) / r)

    gn, an = hold(t / 2, nominal)
    actual = nominal * rational(scale)
    g, a = hold(t / 2, actual)
    f, b = hold(t / 2 - arb(age_ns) / 10**9, actual)
    h = an * nominal
    j = h * gn
    k = t * rational(gain) * nominal / abs(h + j) ** 2
    c = 2 * h.conjugate() / t
    d = (j - h).conjugate() / t
    e = (h + j).conjugate() / t
    return pencil4(g, gn * gn, a, c, d, e, k, f, b)


def enclose(hz, scale, gain, age_ns):
    poly = polynomial(hz, scale, gain, age_ns)
    require(poly.degree() == 4, "invalid delayed pencil degree")
    # The structural zero is not passed to Acb. The remaining four roots
    # include a second zero when the sample and control ticks coincide.
    return isolate(poly) + [[0] * 6]
