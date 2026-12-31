"""Qu Fig12 constant-speed source criterion, conditional native joint projection."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import secrets
import stat
import subprocess
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

from benchmarks.frontier_qu_double_position import (
    DOI,
    DT,
    JL,
    JM,
    KP,
    KS,
    KT,
    KVI,
    KVP,
    PDF_SHA,
    N,
    T,
    models,
    source_guard,
)
from benchmarks.track_e.joint import ideal_joint
from oeal.multiphysics import joint_rhs, rk4

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "benchmarks/frontier_qu_double_position.py":
        "f5d2995dd5b9b3b5ddc3bcdfc32d18fefea69aa83a62ffd43e4429d413b79917",
    "benchmarks/track_e/joint.py":
        "f98752260efc878b76cf4d48e84109dae4a3db4aa1e41c87cf1245d42e43d2d0",
    "src/oeal/models/__init__.py":
        "e2b59295bde93e12b922876d581058f3fa578d72234d1a7ee72aa74938fbe57d",
    "src/oeal/models/pmsm.py":
        "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/studies.py":
        "c0c80073b5129969ac97cd3183b1d0db48ccac006130e5cc3c24a4951c194414",
}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_pdf(path):
    path = Path(path).absolute()
    if path.resolve() != path or not path.is_file():
        raise ValueError("canonical Qu source path required")
    source_guard(path)
    text = subprocess.run(
        ["pdftotext", "-f", "9", "-l", "12", "-layout", str(path), "-"],
        stdout=subprocess.PIPE, check=True, text=True,
    ).stdout
    terms = ("differentiates the", "position command", "0.25", "constant-speed segment",
             "200 rpm", "2.4691 rpm", "84.4%")
    if not all(x in text for x in terms):
        raise ValueError("Qu source text criterion differs")
    for rel, pin in PINS.items():
        if digest(ROOT / rel) != pin:
            raise ValueError("native implementation identity differs")


def analytic_error(control_speed, effective_gain):
    """Constant-load relative equilibrium with zero velocity error, no LESO."""
    if not all(math.isfinite(x) for x in (control_speed, effective_gain)):
        raise ValueError("nonfinite gain or command")
    return (1.0 - effective_gain) * control_speed / KP


def experiment(scale, torque_gain, effective_gain, load_nm, dt, duration, *, speed_rpm=200.0):
    """Physical joint in reference-moving coordinates, independent affine matrix."""
    import numpy as np
    from scipy.linalg import expm

    if not all(math.isfinite(x) for x in (scale, torque_gain, effective_gain, load_nm, dt, duration,
                                          speed_rpm)) or min(scale, torque_gain, dt, duration) <= 0:
        raise ValueError("invalid conditional native branch")
    count = round(duration / dt)
    if count < 1 or not math.isclose(count * dt, duration, rel_tol=1e-12):
        raise ValueError("nonintegral native time grid")
    _, A, _, parity = models(N, scale, torque_gain, "blend")
    poles = np.linalg.eigvals(A)
    rho3 = max(abs(1 + poles * DT + (poles * DT)**2 / 2 + (poles * DT)**3 / 6))
    rho4 = max(abs(1 + poles * dt + (poles * dt)**2 / 2 + (poles * dt)**3 / 6
                   + (poles * dt)**4 / 24))
    row = dict(scale=scale, torque_gain=torque_gain, effective_gain=effective_gain,
               load_Nm=load_nm, motor_reference_rpm=speed_rpm, dt_s=dt, duration_s=duration,
               maximum_real_pole_per_s=float(max(poles.real)), source_ode3_radius=float(rho3),
               native_rk4_radius=float(rho4), old_native_matrix_parity=parity)
    if max(poles.real) >= 0 or rho4 >= 1 or rho3 >= 1:
        return row | dict(status="rejected_unstable_or_step_grid", native_ticks=0)
    # State x: rotor displacement/velocity relative to rigid reference, load
    # displacement/velocity relative to load reference, PI integral, LP correction
    # in rotor-equivalent rad. Actual physical velocities = relative + reference.
    motor, joint = ideal_joint(JM, JL, KS)
    joint = replace(joint, ratio=N)
    wm_ref = speed_rpm * math.tau / 60
    wl_ref = wm_ref / N
    control_speed = scale * wm_ref
    feed_error = (effective_gain - 1.0) * control_speed

    def rhs(x):
        pos_error = -scale * (x[0] + x[5])
        speed_error = KP * pos_error - scale * x[1] + feed_error
        torque = torque_gain * (KVP * speed_error + x[4])
        # joint_rhs uses mechanical relative positions and actual velocities;
        # no friction term (unknown), rigid reference strain rate is zero.
        physical = [x[0], x[1] + wm_ref, x[2], x[3] + wl_ref]
        mech = joint_rhs(physical, motor, joint, torque, load_nm)
        return np.array([mech[0] - wm_ref, mech[1], mech[2] - wl_ref, mech[3],
                         KVI * speed_error, (N * x[2] - x[0] - x[5]) / T])

    # Independent affine forcing derived without invoking native RHS. The A
    # matrix is the prior independently expanded physical coordinate model.
    forcing = np.array([0., torque_gain * KVP / JM * feed_error, 0., -load_nm / JL,
                        KVI * feed_error, 0.])
    eq = -np.linalg.solve(A, forcing)
    expected = analytic_error(control_speed, effective_gain)
    # Independent equilibrium physical balance: shaft torque=load, motor
    # torque=load/N, x_l=e in controller units with negative tracking error sign.
    expected_state = np.array([-expected / scale + N * load_nm / KS, 0.,
                               -expected / (scale * N), 0.,
                               load_nm / (N * torque_gain), -N * load_nm / KS])
    eq_error = float(np.max(abs(eq - expected_state)))
    ref_stride = max(1, round(.01 / dt))
    reference_step = expm(A * (ref_stride * dt))
    x = np.zeros(6)
    ref = x.copy()
    max_error = 0.0
    for k in range(count):
        x = np.asarray(rk4(lambda _t, q: rhs(q), k * dt, x, dt))
        if (k + 1) % ref_stride == 0:
            ref = eq + reference_step @ (ref - eq)
            max_error = max(max_error, float(max(abs(x - ref))))
        if not np.all(np.isfinite(x)):
            raise ValueError("native nonfinite")
    ref_end = eq + expm(A * duration) @ (-eq)
    error = -scale * (x[0] + x[5])
    load_error = -x[2]
    return row | dict(status="completed_conditional", native_ticks=count,
        analytic_control_error_rad=expected, analytic_physical_load_error_rad=expected/(scale*N),
        independent_equilibrium_state_max_error=eq_error,
        independent_equilibrium_rhs_max_abs=float(max(abs(rhs(expected_state)))),
        native_final_control_error_rad=float(error), native_final_load_error_rad=float(load_error),
        native_final_load_speed_rad_s=float(x[3] + wl_ref),
        native_vs_independent_max_sample_state_abs=max_error,
        native_final_state_max_abs_error=float(max(abs(x-ref_end))),
        native_final_vs_equilibrium_control_error_rad=float(error-expected),
        analytic_equilibrium_load_torque_Nm=load_nm,
        native_final_shaft_torque_Nm=float(KS * (x[0]/N-x[2])))


def run(pdf):
    verify_pdf(pdf)
    # The printed .25 is not assumed effective unity. Same-coordinate,
    # unity, raw rotor feedforward into output, raw output into rotor, and
    # an explicitly hypothetical x4 normalization are distinguishable.
    rows = []
    for scale, gain, labels in ((1/N, 1., (0., .25, 1., .25*N, .25/N)),
                                (1/N, KT, (0., .25, 1.)), (1., 1., (.25, .25/N)),
                                (1., KT, (.25, .25/N))):
        for eff in labels:
            rows.append(experiment(scale, gain, eff, 0., DT, 2.0))
    # Independent refinement and constant-load witness: not source load.
    for eff in (.25, 1.):
        rows.append(experiment(1/N, KT, eff, 1., DT, 2.0))
        rows.append(experiment(1/N, KT, eff, 1., DT/2, 2.0))
    return dict(doi=DOI, source_sha256=PDF_SHA, runner_sha256=digest(__file__),
        core_pins=PINS, source_fig12_printed_coefficient=.25,
        source_claim="position tracking error eliminated during constant-speed segment",
        source_fig12_speed_unknown=True, source_feedforward_normalization_unknown=True,
        source_fig9_text=("differentiate position command; "
                          "no gain conversion specified in extracted text"),
        source_fig9_graphical_block_labels_not_verified=True,
        conditional_motor_speed_rpm=200., source_experiment_approx_load_speed_rpm=2.4691,
        source_fig12_not_the_section6_experiment=True,
        source_load_inertia_kg_m2=JL, source_motor_inertia_kg_m2=JM,
        source_stiffness_Nm_rad=KS, source_ratio=N, source_Kt_Nm_A=KT,
        source_gains=[KP,KVP,KVI], source_T_s=T, source_solver_ode3_step_s=DT,
        native_solver="existing OEAL joint_rhs and rk4; not source ode3",
        assumed_zero_friction_backlash_transmission_error=True, source_unknown_load_torque=True,
        native_initial_relative_state_zero=True, native_initial_rigid_speed_at_command=True,
        native_no_leso=True, prior_leso_relative_degree_gate_unchanged=True,
        source_84_4_percent_vibration_not_reproduced=True, rows=rows,
        branch_labels={"same_coordinate_literal":.25,"unity_effective":1.,
                       "raw_rotor_feedforward_to_output":.25*N,
                       "raw_output_feedforward_to_rotor_unstable":.25/N,
                       "conditional_inverse_ratio_attenuation_output":.25/N,
                       "hypothetical_x4_of_printed_gain_is_unity_not_source_evidence":1.},
        original_scientific_acceptance=False, independent_hardware_acceptance=False)


@contextmanager
def output_directory(path):
    # Same canonical parent descriptor protocol as chen_idv_affrls_loop.
    p = Path(path).absolute()
    if ".." in p.parts or not p.name:
        raise ValueError("normalized output path required")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(p.anchor, flags)
    try:
        for part in p.parent.parts[1:]:
            nxt = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = nxt
        yield p, fd
    finally:
        os.close(fd)


def _same_parent(p, fd):
    with output_directory(p) as (_, check):
        a, b = os.fstat(fd), os.fstat(check)
        if (a.st_dev, a.st_ino) != (b.st_dev, b.st_ino):
            raise ValueError("output parent changed")


def publish(pdf, output, *, verify_only=False):
    source = Path(pdf).absolute()
    if source.resolve() != source or not source.is_file():
        raise ValueError("canonical Qu source path required")
    with output_directory(output) as (p, fd):
        if p.is_relative_to(source.parent):
            raise ValueError("output must be outside source-local directory")
        try:
            existing = os.stat(p.name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            existing = None
        if verify_only:
            if existing is None or not stat.S_ISREG(existing.st_mode):
                raise ValueError("verify-only requires existing regular result")
            if existing.st_size > 1024*1024:
                raise ValueError("oversized result")
        elif existing is not None:
            raise FileExistsError("output already exists")
        raw = (json.dumps(run(source), indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
        _same_parent(p,fd)
        if verify_only:
            readfd = os.open(p.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
            with os.fdopen(readfd,"rb") as stream:
                actual = os.fstat(stream.fileno())
                if (not stat.S_ISREG(actual.st_mode) or actual.st_size != len(raw)
                        or (actual.st_ino, actual.st_dev) != (existing.st_ino, existing.st_dev)
                        or stream.read(len(raw)+1) != raw):
                    raise ValueError("existing result differs from exact replay")
            _same_parent(p,fd)
            return
        tmp = ".qu-feedforward-stage-" + secrets.token_hex(16)
        stage = os.open(tmp,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=fd)
        try:
            with os.fdopen(stage,"wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            _same_parent(p,fd)
            os.link(tmp,p.name,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
        finally:
            os.unlink(tmp,dir_fd=fd)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--verify-only",action="store_true")
    args=parser.parse_args()
    publish(args.pdf,args.output,verify_only=args.verify_only)


if __name__ == "__main__":
    main()
