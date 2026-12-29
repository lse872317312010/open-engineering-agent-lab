"""Post-hoc exact stationarity and torque enclosures on the sampled current circles."""

import csv
from fractions import Fraction as Q
from itertools import pairwise
from math import gcd, lcm

from numpy.polynomial import Polynomial

SCALE = 10**12


def _q(x):
    return Q(str(x))


def _coefficients(amp, law):
    """Coefficients of (1+z)^4 D^4 times the Eq. (20) residual for z = t/(1−t)."""
    a, b, c, d, e, ld = law
    one = Polynomial([Q(1)])
    z = Polynomial([Q(0), Q(1)])
    D, X, Y = (one+z)**2+z**2, -2*amp*z*(one+z), amp*(one+2*z)
    first = ((ld-c)*D**2-3*a*Y**2-2*b*Y*D)*X**2
    second = (2*d*Y+e*D)*X*D**2
    third = ((c-ld)*D**2+b*Y*D+a*Y**2)*Y**2
    poly = ((first+second+third)*(one+z)**4).coef
    if len(poly) != 13 or any(not isinstance(x, Q) for x in poly):
        raise ValueError("nonrational or unexpected polynomial degree")
    den = lcm(*(x.denominator for x in poly))
    raw = [int(den*x) for x in poly]
    divisor = gcd(*raw)
    return [x//divisor for x in raw]


def _test_at(coefficients, cursor):
    """Evaluate a positive multiple of the polynomial at z = cursor/(SCALE−cursor)."""
    return sum(c*cursor**i*(SCALE-cursor)**(12-i) for i, c in enumerate(coefficients))


def _bracket(amp, law, pairs, coeff, pole_pairs):
    a, b, c, d, e, ld = law
    if not (amp > 0 and max(a, b, d) <= 0 and (a*amp+b)*amp+c > ld and e+d*amp > 0):
        raise ValueError("saliency, monotonicity or flux sign outside proof scope")
    signs = [x > 0 for x in coeff if x]
    if not signs[0] or signs[-1] or sum(s != t for s, t in pairwise(signs)) != 1:
        raise ValueError("expected exactly one variation in z")
    x, q = pairs
    center = (-x*SCALE)//(amp+q)
    lo, hi = center-1, center+2
    if not (0 < lo < hi < SCALE and _test_at(coeff, lo) > 0 > _test_at(coeff, hi)):
        raise ValueError("candidate outside stationary bracket")

    def endpoints(k):
        r = Q(k, SCALE)
        return amp*(1-r*r)/(1+r*r), 2*amp*r/(1+r*r)

    qmax, xmin = endpoints(lo)
    qmin, xmax = endpoints(hi)
    gain = Q(3*pole_pairs, 2)
    lower = gain*qmin*(e+d*qmax+((a*qmax+b)*qmax+c-ld)*xmin)
    upper = gain*qmax*(e+d*qmin+((a*qmin+b)*qmin+c-ld)*xmax)
    return lo, hi, (lower*SCALE)//1, -((-upper*SCALE)//1)


def certify(motors, points, output):
    """Descartes sign test for isolated positive currents. No new optimization run."""
    columns = ["motor", "scheme", "phase_peak_a", "t_lower", "t_upper",
               "max_nm_lower", "max_nm_upper", *(f"z{i}" for i in range(13))]
    widths, outside = [], 0
    with (output/"angular_bounds.csv").open("x", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        for row in points:
            amp = _q(row["phase_peak_a"])
            if amp == 0:
                continue
            index, mode = row["motor"], row["scheme"]
            motor = motors[index-1]
            a, b, c, d, e, ld = map(_q, (motor[k] for k in (
                "a_h_per_a2", "b_h_per_a", "c_h", "d_wb_per_a", "e_wb", "ld_h")))
            law = (a if mode >= 2 else 0, b if mode >= 2 else 0, c, d if mode == 3 else 0, e, ld)
            coeff = _coefficients(amp, law)
            pairs = _q(row["id_a"]), _q(row["iq_a"])
            lo, hi, lnm, hnm = _bracket(amp, law, pairs, coeff, motor["pole_pairs"])
            widths.append(hnm-lnm)
            outside += int(not lnm <= _q(row["scheme_torque_nm"])*SCALE <= hnm)
            writer.writerow([index, mode, row["phase_peak_a"], lo, hi, lnm, hnm, *coeff])
    return {
        "scope": "Unique maximum for each nonzero sampled current on the stated "
                 "scheme objective and exact decimal fits. No magnetic identification claim.",
        "nonzero_circles": len(widths), "zero_points": len(points)-len(widths),
        "integer_scale_t_and_nm": SCALE, "sign_changes_per_circle": 1,
        "max_interval_width_nm": max(widths)/SCALE,
        "scheme_torques_outside_intervals": outside,
    }
