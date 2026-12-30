"""Independent decimal transcription and SI matrix checks. No call to model.py."""

import math
from decimal import Decimal as D
from decimal import localcontext
from fractions import Fraction as Q

import numpy as np


def require(ok, what):
    if not ok:
        raise ValueError(what)


def close(a, b, what):
    err = abs(a - b)
    require(math.isclose(a, b, rel_tol=5e-14, abs_tol=5e-14), what)
    return float(err)


def friction(p, speed, *, wrong_exponent=False):
    """Evaluate both printed logistics directly, with the exact input binary64."""
    with localcontext() as c:
        c.prec = 48
        v = D.from_float(speed)
        a, b, d, e, f, g, s, w, k, *tail = (D(str(u)) for u in p)
        sign = (v > 0) - (v < 0)
        # The API compares binary64 inputs with a binary64 table endpoint.
        if tail:
            t, slope, limit = tail
            if speed < -float(limit):
                return float(-t + slope * (v + limit))
            if speed > float(limit):
                return float(t + slope * (v - limit))
        first = a / (1 + (-b * (v + d)).exp()) - a / (1 + (-b * d).exp())
        r = v * sign / w
        decay = k * r if wrong_exponent else r**k
        return float(
            first + e * v + f * sign * v * v + g * v**3 + (s - a / 2) * sign * (-decay).exp()
        )


def passive_bound(p):
    """Exact lower bound on the positive-speed polynomial factor of Table 3."""
    a, b, shift, e, f, g, s, w, k, t, slope, limit = map(lambda x: Q(str(x)), p)
    bound = e + f * limit
    require(
        shift == 0 and min(a, b, w, k, limit, t, slope, s - a / 2, bound) > 0 and f <= 0 <= g,
        "no Table 3 dissipation certificate",
    )
    # Component signs for x>0: logistic difference >0, exponential >0,
    # x(e+fx+gx²) >= x(e+f*limit), outer magnitude >= t.
    return str(bound)


def motor_map(variant, p):
    """Motor radians to [metres downward, radians] without compiler normalisation."""
    d = np.diag(p["N"][2:])
    screw = np.array([[0.020 / math.tau, 0.020 / math.tau], [0, 1]])
    if variant == "printed":
        return screw @ d
    require(variant == "reciprocal", "unknown direction")
    return np.linalg.solve(d.T, screw.T).T


def ports(variant, p, inputs, actual):
    g = motor_map(variant, p)
    w = np.array([inputs["motor3"], inputs["motor4"]])
    effort = np.array([inputs["lead"] * math.tau / 0.020, inputs["spin"]])
    z, r = g @ w
    motor = g.T @ effort
    a = z * math.tau / 0.020 - r
    expected = dict(
        nut3=a,
        nut4=r,
        axial=a + r,
        t3=motor[0],
        t4=motor[1],
        i3=motor[0] / 0.37,
        i4=motor[1] / 0.37,
        loadPower=effort @ (g @ w),
        motorPower=motor @ w,
    )
    require(expected.keys() == actual.keys(), "port coverage")
    errors = {k: close(actual[k], x, k) for k, x in expected.items()}
    # Omitting the off-diagonal reaction is WRONG even for pure spin.
    bad = float(expected["loadPower"] - (motor[0] * w[0] + g[1, 1] * effort[1] * w[1]))
    close(bad, float(g[0, 1] * effort[0] * w[1]), "cross-work term")
    residual = actual["loadPower"] - actual["motorPower"]
    close(residual, 0.0, "virtual work")
    return [
        float(z),
        float(r),
        *effort.tolist(),
        *motor.tolist(),
        float(motor @ w),
        residual,
        bad,
    ], errors


def inertia(variant, p):
    """Projected rotor mass and cross term with physical, mixed units."""
    g = motor_map(variant, p)
    rotor = np.diag(p["J"][2:])
    inv = np.linalg.inv(g)
    projected = inv.T @ rotor @ inv
    require(np.all(np.linalg.eigvalsh(projected) > 0), "rotor metric not positive")
    for velocity in (np.array([0.01, 0.0]), np.array([0.0, 1.0]), np.array([0.01, -1.0])):
        w = np.linalg.solve(g, velocity)
        close(velocity @ projected @ velocity, w @ rotor @ w, "kinetic energy")
    return dict(
        m33_kg=float(projected[0, 0]),
        m34_kg_m=float(projected[0, 1]),
        m44_kg_m2=float(projected[1, 1]),
    )


def appendix(p):
    """Single-input witnesses against combining the printed A and Y descriptions."""
    a1, a2, _ = p["Geometry"]
    results = {}
    for t in ["A6", "A7"]:
        _, m2c2x, _, _, m3, _, j4, j4m = p[t]
        # q2=pi/2. First test ddq4=1, second dq1=-1, third ddq1=1.
        y47 = j4m - j4
        y22 = a1 * (a2 * m3 + m2c2x)
        missing = m3 * (a1 * a1 + a2 * a2)
        require(y47 < 0 < j4 + j4m and y22 > 0 and missing > 0, "regressor witness")
        results[t] = dict(
            A16_nm=j4m + j4,
            A26_A32_nm=y47,
            A18_nm=-y22,
            A27_A29_nm=y22,
            A11_minus_A25_nm=missing,
            A30_at_rest_n=-m3 * 9.80665,
            A30_plus_same_gravity_n=-2 * m3 * 9.80665,
        )
    return results
