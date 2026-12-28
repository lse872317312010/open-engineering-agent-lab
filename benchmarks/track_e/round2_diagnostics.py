"""Bounded E mechanical diagnostics; not paper acceptance or controller admission."""

import argparse
import hashlib
import json
import math
from functools import partial
from pathlib import Path

import numpy as np

from benchmarks.track_e import liu, wang
from oeal.models import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.multiphysics import JointParameters, joint_rhs, rk4
from oeal.studies import MOTOR

MOTOR_FIX = MotorParameters(**MOTOR)
JOINT = JointParameters(
    ratio=wang.N, transmission_error_rad=0., motor_coulomb_nm=0.,
    load_coulomb_nm=0., load_viscous_nms=0.,
)
B0 = 1 / MOTOR_FIX.inertia_kg_m2
KP, KI = 20., 100.
BETA = np.array([180., 10800., 216000.])
DT = .0005
WANG_COLUMNS = (
    "time_s reference_rad_s motor_rad_s output_rad_s command_nm acceleration_rad_s2 "
    "f_rad_s2 residual_rad_s2 estimated_residual_rad_s2 direct_feedthrough_error "
    "acceleration_command_error"
).split()


def wang_feedthrough(x, load):
    """Evaluate two real native RHS calls at the exact same mechanical state."""
    at_zero = joint_rhs(x, MOTOR_FIX, JOINT, 0., load)
    at_one = joint_rhs(x, MOTOR_FIX, JOINT, 1/B0, load)

    def residual(rates):
        return wang.encoder(
            np.array([x[0], x[1], rates[1]]),
            np.array([x[2], x[3], rates[3]]),
        )

    e0, e1 = residual(at_zero), residual(at_one)
    if abs(e1[2] - e0[2] - 1.) >= 1e-11:
        raise ValueError("direct acceleration feedthrough changed")
    return e0


def wang_evaluate(t, x, mode, mu, load):
    """Synthetic unknown f map with fn replaced by z3; exact implicit solution."""
    if mode not in ("compatible", "printed_estimate_substitution"):
        raise ValueError("unknown controller candidate")
    e0 = wang_feedthrough(x[:4], load)
    f0 = mu * e0[2] + 2. * e0[1]
    z = x[4:7]
    reference, ar = 3*t, 3.
    pi = KP * (reference - z[1]) + KI * x[7]
    sign = 1 if mode == "compatible" else -1
    denominator = 1 + sign*mu
    if abs(denominator) < 1e-10:
        raise ValueError("implicit acceleration loop singular")
    drive = (pi + sign*(ar - z[2] - f0)) / denominator
    motion = joint_rhs(x[:4], MOTOR_FIX, JOINT, drive/B0, load)
    residual = wang.encoder(
        np.array([x[0], x[1], motion[1]]),
        np.array([x[2], x[3], motion[3]]),
    )
    f = mu * residual[2] + 2 * residual[1]
    unknown = motion[1] - drive - f
    e = z[0] - x[0]
    observer = np.array([z[1], z[2] + drive + (f if sign == 1 else z[2]), 0.]) - BETA*e
    error = drive + sign*(z[2] + f - ar) - pi
    return np.r_[motion, observer, reference-z[1]], [
        t, reference, x[1], x[3], drive/B0, motion[1], f, unknown, z[2],
        residual[2] - e0[2] - drive, error,
    ]


def _wang_derivative(t, x, *, mode, mu, load):
    return wang_evaluate(t, x, mode, mu, load)[0]


def wang_run(mode, mu):
    x = np.zeros(8)
    rows = []
    for idx in range(601):
        t = idx * DT
        load = .1 if idx >= 300 else 0.
        _, row = wang_evaluate(t, x, mode, mu, load)
        rows.append(row)
        if idx < 600:
            x = rk4(partial(_wang_derivative, mode=mode, mu=mu, load=load), t, x, DT)
    rows = np.array(rows)
    if np.max(abs(rows[:, -2:])) >= 1e-8:
        raise ValueError("implicit or feedthrough residual exceeds tolerance")
    return rows


def liu_symbolic():
    """Optional exact symbolic re-derivation on the feasible Appendix A coordinates."""
    import sympy as sy

    s, h = sy.symbols("s h", positive=True)
    u, v = sy.symbols("u v", real=True)
    a1, a2, a3, a4 = map(sy.Integer, liu.OBS["modified"])
    if (a1, a2, a3, a4) != (100, 30, 300, 50):
        raise ValueError("Table 3 gains changed")
    p = sy.Matrix([
        [4*a3+a1*a1, a1*a2, -a1],
        [a1*a2, 2*a4+a2*a2, -a2],
        [-a1, -a2, 2],
    ]) / 2
    minors = [p[:n, :n].det() for n in (1, 2, 3)]
    if not all(x > 0 for x in minors):
        raise ValueError("quadratic form not positive definite")
    xi = sy.Matrix([s, s*s, v])
    de1 = -a1*s - a2*s*s + v
    de2 = -a3 - a4*s*s + u
    dxi = sy.Matrix([de1/(2*s), de1, de2])
    derivative = sy.expand((2*xi.T*p*dxi)[0])
    center = a1*s + a2*s*s
    weight = a1/(2*s) + a2
    damping = 500*s*(3*s+10)*(s*s+6)
    completed = -weight*(v-center-u/weight)**2 - damping + u*center + u*u/weight
    if sy.simplify(derivative-completed) != 0:
        raise ValueError("square completion mismatch")
    numerator = sy.factor((-damping+h*center+h*h/weight)*(-10*(3*s+5))/s)
    coeffs = sy.Poly(numerator, s).all_coeffs()
    if coeffs != [
        45000, 225000, 520000-900*h, 1350000-4500*h, 1500000-5000*h-h*h,
    ] or not all(c.subs(h, 280) > 0 for c in coeffs):
        raise ValueError("bounded-rate polynomial mismatch")
    witness = {s: sy.Rational(1, 100), u: 300}
    positive = derivative.subs(witness | {v: (center+u/weight).subs(witness)})
    if positive <= 0:
        raise ValueError("positive-derivative counterexample changed")
    return dict(
        p_principal_minors=list(map(str, minors)),
        completion_identity=str(completed),
        positive_polynomial_coefficients=list(map(str, coeffs)),
        certified_bound_h2_example=280,
        upper_threshold_h2_numeric=(-5000+math.sqrt(31_000_000))/2,
        h2_300_feasible_positive_derivative=str(positive),
        limitation="V derivative on e1 != 0 only, no finite-time or sampled-controller proof",
    )


def liu_local():
    """Use current native PMSM RHS to recompute one-sided rho rates."""
    for name, run in liu.probe()["runs"].items():
        data = np.asarray(run["trace"]["samples"])
        cols = run["trace"]["columns"]
        channels = {col: data[:, i] for i, col in enumerate(cols)}
        motor = MotorParameters(**run["motor"])
        kt = 1.5 * motor.pole_pairs * motor.flux_linkage_wb
        alpha = kt/motor.inertia_kg_m2 - liu.ALPHA
        beta = motor.viscous_friction_nms/motor.inertia_kg_m2 - liu.BETA
        slopes = []
        needed = ("id_a", "iq_a", "speed_rad_s", "angle_rad", "vd_v", "vq_v", "load_nm")
        for row in zip(*(channels[c] for c in needed), strict=True):
            state = PMSMState(*row[:4])
            rhs = state_derivative(state, PMSMInput(*row[4:]), motor)
            slopes.append(alpha*rhs.iq_a - beta*rhs.mechanical_speed_rad_s)
        edge = np.flatnonzero(np.diff(channels["load_nm"]) != 0) + 1
        if len(edge) != 1:
            raise ValueError("expected one discontinuity in local fixture")
        clean = np.delete(np.asarray(slopes), edge)
        flag = np.isin(np.arange(len(data)), edge).astype(int)
        yield (
            name, [*cols, "rho_rate_one_sided_rad_s3", "load_edge_excluded"],
            np.c_[data, np.asarray(slopes), flag],
            dict(
                one_sided_max_abs_rho_dot_sample=float(np.max(abs(clean))),
                discontinuity_load_nm=float(np.diff(channels["load_nm"])[edge[0]-1]),
                sample_above_h2_280_count=int(np.sum(abs(clean) > 280)),
                scope="240-tick local initialized probe, not full-history state",
            ),
        )


def _csv(folder, name, columns, data):
    path = folder / f"{name}.csv"
    np.savetxt(path, data, delimiter=",", header=",".join(columns), comments="")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def export(folder, *, symbolic=False):
    folder.mkdir(parents=True, exist_ok=False)
    wdir, ldir = folder/"wang", folder/"liu"
    wdir.mkdir()
    ldir.mkdir()
    w, local = {}, {}
    for mode in ("compatible", "printed_estimate_substitution"):
        for mu in (.1, .5):
            rows = wang_run(mode, mu)
            name = f"{mode}-{mu}"
            w[name] = dict(
                initial_accel=float(rows[0, 5]),
                peak_tracking_error=float(abs(rows[:, 1]-rows[:, 2]).max()),
                max_implicit_residual=float(abs(rows[:, -2:]).max()),
                raw_sha256=_csv(wdir, name, WANG_COLUMNS, rows),
            )
    try:
        wang_run("printed_estimate_substitution", 1.)
    except ValueError as exc:
        if str(exc) != "implicit acceleration loop singular":
            raise
        negative = str(exc)
    else:
        raise ValueError("negative singularity missed")
    for name, cols, data, case in liu_local():
        local[name] = case | dict(raw_sha256=_csv(ldir, name, cols, data))
    output = dict(
        status="simulated_bounded_component",
        evidence_level="model_simulated",
        scientific_acceptance="not_evaluated",
        closed_loop_admission="blocked_experimental_binding_only",
        wang=dict(
            source=wang.URL, scope="synthetic ideal torque ratio-81 fixture",
            assumptions="f=mu*e_accel+2*e_speed; fn replaced by z3; no TD; arbitrary gains",
            singular_negative=negative, kp=KP, ki=KI, beta=BETA.tolist(), cases=w,
        ),
        liu=dict(
            source=liu.URL, symbolic=liu_symbolic() if symbolic else {"status": "not_run"},
            local_native=local,
        ),
    )
    (folder/"summary.json").write_text(json.dumps(output, indent=2, allow_nan=False)+"\n")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--symbolic", action="store_true", help="requires optional SymPy")
    args = parser.parse_args()
    print(json.dumps(export(args.output, symbolic=args.symbolic), indent=2, allow_nan=False))
