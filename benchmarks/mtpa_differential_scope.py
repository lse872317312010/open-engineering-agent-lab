"""Conditional local flux admissibility of Yan's static MTPA fits, not a source dynamic map."""
import argparse
import hashlib
import json
import math
import os
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import mtpa_motor1_source_law as m1
from benchmarks import mtpa_motor2_source as m2
from benchmarks.p7_local_flux_model import LocalFluxModel
from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.multiphysics import rk4

ROOT = Path(__file__).resolve().parents[1]
PDF_SHA = "bf2a3da6c81d6299ed23a45bb5883139721e6dc25e6961dbaeb45fedca948d8b"
PINS = {
    "benchmarks/mtpa_motor1_source_law.py": (
        "ae5ff33db0362347bbf0c08c2e25ca42f01d70a52dccf71647ee077a4aed8e2f"
    ),
    "benchmarks/mtpa_motor2_source.py": (
        "18b68a65d76c356dac4932ff1ac0d5faec9f66e0cc507d60563c8bb4e11921c1"
    ),
    "benchmarks/p7_local_flux_model.py": (
        "6c3e6b2e8a1f3a202bf68a325cf0ce64215cc5cd414045a98fb9879b053e587b"
    ),
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
}
MOTORS = {
    "M1": ((m1.A, m1.B, m1.C, m1.D, m1.E), .02624, .84, 12., 200., (2., 10.), 800.),
    "M2": ((m2.A, m2.B, m2.C, m2.D, m2.E), .0329, 6., 4., 100., (2., 3.5), 400.),
}
J = np.array([[0., -1.], [1., 0.]])
DT = 100e-6


def digest(path):
    p = Path(path).absolute()
    if p != p.resolve() or not p.is_file():
        raise ValueError("exact unlinked input required")
    return hashlib.sha256(p.read_bytes()).hexdigest()


def flux(i, coeff, ld, cap, mode):
    x, q = i
    if not np.isfinite(i).all() or not 0 <= q or math.hypot(x, q) > cap:
        raise ValueError("conditional positive-q amplitude domain")
    a, b, c, d, e = coeff
    cross = {"literal": 0., "reciprocal": d, "wrong_sign": -d}[mode]
    return np.array([ld*x + d*q + e, (a*q*q+b*q+c)*q + cross*x])


def loop(coeff, ld, cap, q, mode):
    """CCW rectangular line integral via exact cubic-edge Simpson quadrature."""
    pts = [np.array([x, y]) for x, y in
           ((-.25, q-.25), (.25, q-.25), (.25, q+.25), (-.25, q+.25))]
    total = 0.
    for start, end in zip(pts, pts[1:] + pts[:1], strict=True):
        total += float((flux(start, coeff, ld, cap, mode)
                        + 4*flux((start+end)/2, coeff, ld, cap, mode)
                        + flux(end, coeff, ld, cap, mode)) @ (end-start)/6)
    return 1.5*total  # amplitude-invariant dq work-conjugate coenergy integral


def exact_step(mat, r, omega, dv):
    """Independent scalar 2x2 inverse and affine Taylor solution for local x(0)=0."""
    a, b, c, d = mat.ravel()
    inv = np.array([[d, -b], [-c, a]]) / (a*d-b*c)
    rot = np.array([[-c, -d], [a, b]])  # J M
    system = -inv @ (r*np.eye(2) + omega*rot)
    term = DT * (inv @ dv)
    answer = term.copy()
    for k in range(2, 35):
        term = DT * system @ term / k
        answer += term
    return answer


def _model_guard(phi, matrix, accepted):
    try:
        model = LocalFluxModel(phi, matrix)
    except ValueError:
        if accepted:
            raise
        return None
    if not accepted:
        raise ValueError("nonreciprocal map was accepted")
    return model


def local_rhs(key, model, mat, phi, base, cap, rpm, voltage, par, r, omega):
    def rhs(_t, x):
        if not 0 <= (base+x)[1] or np.linalg.norm(base+x) > cap:
            raise ValueError("outside conditional current cap")
        if key == "frozen":
            v = state_derivative(
                PMSMState(*(base+x), rpm*math.tau/60, 0.), PMSMInput(*voltage), par)
            return np.array([v.id_a, v.iq_a])
        # Literal is rejected by the conservative map, retained only as numerical comparator.
        local_phi = model.flux(x) if model is not None else phi+mat@x
        return np.linalg.solve(mat, voltage-r*(base+x)-omega*J@local_phi)
    return rhs


def experiment(pdf):
    if digest(pdf) != PDF_SHA or Path(pdf).stat().st_size != 2373937:
        raise ValueError("exact source PDF differs")
    for name, expected in PINS.items():
        if digest(ROOT/name) != expected:
            raise ValueError("reviewed native dependency differs")
    records, probes = [], []
    for name, (coeff, ld, r, cap, bus, anchors, rated) in MOTORS.items():
        a, b, c, d, e = coeff
        for q in anchors:
            base = np.array([0., q])
            phi = flux(base, coeff, ld, cap, "literal")
            lsec = a*q*q+b*q+c
            ldiff = 3*a*q*q+2*b*q+c
            matrices = {
                "frozen": np.diag([ld, lsec]),
                "literal": np.array([[ld, d], [0., ldiff]]),
                "reciprocal": np.array([[ld, d], [d, ldiff]]),
                "wrong_sign": np.array([[ld, d], [-d, ldiff]]),
            }
            models = {key: _model_guard(phi, mat, key in ("frozen", "reciprocal"))
                      for key, mat in matrices.items()}
            delta = np.array([-.5, q])
            fl = flux(delta, coeff, ld, cap, "literal")
            fr = flux(delta, coeff, ld, cap, "reciprocal")
            torque_l = 4.5*(fl[0]*delta[1]-fl[1]*delta[0])
            torque_r = 4.5*(fr[0]*delta[1]-fr[1]*delta[0])
            work = {key: loop(coeff, ld, cap, q, key)
                    for key in ("literal", "reciprocal", "wrong_sign")}
            expected = {"literal": -1.5*d*.25, "reciprocal": 0.,
                        "wrong_sign": -3*d*.25}
            if max(abs(work[k]-expected[k]) for k in work) > 1e-14:
                raise ValueError("coenergy rectangle identity differs")
            records.append(dict(motor=name, iq_center_a=q, secant_lq_h=lsec,
                                differential_lqq_h=ldiff, cross_dlambda_d_diq_h=d,
                                reciprocal_min_eigenvalue_h=float(
                                    np.linalg.eigvalsh(matrices["reciprocal"])[0]),
                                rectangle_ccw_coenergy_j=work, analytic_coenergy_j=expected,
                                literal_and_wrong_sign_rejected_by_local_map=True,
                                off_axis_id_a=-.5, off_axis_literal_torque_nm=torque_l,
                                off_axis_reciprocal_torque_nm=torque_r,
                                off_axis_torque_change_nm=torque_r-torque_l))
            # Source clock, conditional zero speed and nameplate speed (not author test).
            for rpm in (0., rated):
                omega = 3*math.tau*rpm/60
                equilibrium = r*base + omega*J@phi
                for axis in range(2):
                    dv = np.eye(2)[axis]  # 1V positive perturbation, not recovered stimulus
                    voltage = equilibrium + dv
                    row = dict(motor=name, iq_center_a=q, rpm=rpm, axis="dq"[axis],
                               voltage_norm_v=float(np.linalg.norm(voltage)),
                               ideal_bus_radius_v=bus/math.sqrt(3))
                    if np.linalg.norm(voltage) > bus/math.sqrt(3):
                        probes.append(row | {"status": "voltage_guard", "branches": {}})
                        continue
                    outputs = {}
                    for key, mat in matrices.items():
                        if key == "wrong_sign":
                            continue
                        par = MotorParameters(r, ld, lsec, d*q+e, 3, 1.)
                        model = models[key]

                        rhs = local_rhs(key, model, mat, phi, base, cap, rpm, voltage, par, r,
                                        omega)
                        x = np.zeros(2)
                        for k in range(4):
                            x = rk4(rhs, k*DT/4, x, DT/4)
                        if not 0 <= (base+x)[1] or np.linalg.norm(base+x) > cap:
                            raise ValueError("accepted endpoint outside conditional current cap")
                        exact = exact_step(mat, r, omega, dv)
                        outputs[key] = dict(current_increment_a=x.tolist(),
                                            independent_error_a=float(abs(x-exact).max()))
                    probes.append(row | {"status": "bounded_local_hold", "branches": outputs})
    admitted = sum(x["status"] == "bounded_local_hold" for x in probes)
    return dict(local_hold_branches=3*admitted, native_frozen_holds=admitted,
                reciprocal_local_holds=admitted, rejected_literal_diagnostic_holds=admitted,
                rk4_substeps=12*admitted, voltage_guard_rejections=len(probes)-admitted,
                schema="oeal.mtpa-differential-scope/1", doi=m1.DOI,
                source_pdf_sha256=PDF_SHA, code_sha256=digest(__file__), dependency_sha256=PINS,
                period_s=DT, conditional_peak_caps_a=[12, 4], source_peak_rms_unknown=True,
                geometry=records, held_probes=probes,
                scope="Source steady secant identification at id=0 and static fit. Conditional "
                "local linear voltage witness only; reciprocal completion not author map; "
                "frozen is native PMSM, reciprocal existing LocalFluxModel and common RK4, "
                "literal rejected local map but diagnostic numerical comparator. No author "
                "timing, measured differential map, physical dynamics or hardware acceptance.")


def write_result(pdf, output):
    out = Path(output).absolute()
    if out.parent != out.parent.resolve() or not out.parent.is_dir():
        raise ValueError("real existing output parent required")
    if os.path.lexists(out):
        raise FileExistsError(out)
    result = json.dumps(experiment(pdf), sort_keys=True, indent=2, allow_nan=False) + "\n"
    with tempfile.TemporaryDirectory(dir=out.parent) as td:
        staged = Path(td)/"result.json"
        staged.write_text(result, encoding="utf-8")
        os.link(staged, out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_result(args.pdf, args.output)
