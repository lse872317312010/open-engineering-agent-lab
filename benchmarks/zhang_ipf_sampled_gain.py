"""Conditional sampled normalized Table3 IPF gain discrimination (no source clock claim)."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks.track_e import zhang
from oeal.multiphysics import joint_rhs, rk4

ROOT = Path(__file__).resolve().parents[1]
NOTE = "benchmarks/zhang_ipf_sampled_gain.md"
NOTE_SHA = "774ada47b4b29572f10a22af32c938dea5e095c3a1d364b274ea55725fbe81e0"
PINS = {
    "benchmarks/track_e/zhang.py": (
        "463f2dfd5a028278e55fef13e8ff31ebe376fade202648665ee0ff9af85be6ce"
    ),
    "benchmarks/track_e/joint.py": (
        "f98752260efc878b76cf4d48e84109dae4a3db4aa1e41c87cf1245d42e43d2d0"
    ),
    "benchmarks/track_e/swarm/zhang/closed/drive.py": (
        "8f2777c38df6790a35608b7381355a56fc554e44ad2079fa76f044be9cd3cb07"
    ),
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/studies.py": "c0c80073b5129969ac97cd3183b1d0db48ccac006130e5cc3c24a4951c194414",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
# Source-normalized mechanical setup from preexisting Fig6 model.
JM, JL, KS = 1.0, 0.75, 0.75
CLOCKS = (0.01, 0.005)
HORIZON = 30.0
PEAKS = ((272, 101.5), (275, 112), (276, 125))
HISTORICAL_ORIGINAL = "780913d51add32875551285fadb8563d0db3f81d484a407ecbb4157c1d1ab063"
HISTORICAL_CORRECTION = "f80060aa067b27296e99fc6a7ffe629e36c98633c7642b4fc68528efec2162b9"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def exact_step(x, gains, h, reference):
    """Independent common momentum/relative oscillator map (no native state or samples)."""
    wm, wl, delta, z, held, read = x
    kp, ki, td = gains
    omega = math.sqrt(KS * (1 / JM + 1 / JL))
    central = (JM * wm + JL * wl) / (JM + JL)
    rate = wm - wl
    equilibrium = held / JM / omega**2
    c, s = math.cos(omega * h), math.sin(omega * h)
    dnext = equilibrium + (delta - equilibrium) * c + rate * s / omega
    vnext = -(delta - equilibrium) * omega * s + rate * c
    center_next = central + held * h / (JM + JL)
    dxm = central * h + held * h * h / (2 * (JM + JL)) + JL / (JM + JL) * (dnext - delta)
    a = math.exp(-h / td)
    return np.array(
        [
            center_next + JL / (JM + JL) * vnext,
            center_next - JM / (JM + JL) * vnext,
            dnext,
            z + h * ki * (reference - read),
            a * held + (1 - a) * (z - kp * read),
            dxm / h,
        ]
    )


def sampled_matrix(gains, h):
    # Absolute motor angle is intentionally absent; it is a rigid coordinate.
    return np.column_stack([exact_step(e, gains, h, 0.0) for e in np.eye(6)])


def run_case(damping, branch, h):
    g = zhang.design(0.75, damping, 1.0, 1.0, True)
    if branch == "table3_literal":
        _, _, td, ki, kp = zhang.TABLE3[damping]
    elif branch == "equation":
        kp, ki, td = (g[k] for k in ("kp_nms_per_rad", "ki_nm_per_rad", "td_s"))
    else:
        raise ValueError("reviewed gain branch required")
    if h not in CLOCKS:
        raise ValueError("reviewed conditional clock required")
    gains = kp, ki, td
    motor, joint = zhang.ideal_joint(JM, JL, KS)
    count = round(HORIZON / h)
    # Hold plant step fixed; refinement changes controller clock, not solver dt.
    sub = round(h / 0.005)
    dt = h / sub
    plant, oracle = np.zeros(4), np.zeros(6)
    prev_angle = z = f = 0.0
    blend = -math.expm1(-h / td)
    err = np.zeros(6)
    max_local_energy = 0.0
    peak = -math.inf
    peak_tick = last_out = 0
    first_torque = None
    for k in range(count + 1):
        read = (plant[0] - prev_angle) / h
        state = np.array([plant[1], plant[3], plant[0] - plant[2], z, f, read])
        err = np.maximum(err, abs(state - oracle))
        if plant[3] > peak:
            peak, peak_tick = float(plant[3]), k
        if max(abs(plant[1] - 1), abs(plant[3] - 1)) > 0.05:
            last_out = k
        if k == count:
            break
        if f and first_torque is None:
            first_torque = k
        cmd = z - kp * read
        prev_angle = plant[0]
        before_energy = (
            JM * plant[1] ** 2 + JL * plant[3] ** 2 + KS * (plant[0] - plant[2]) ** 2
        ) / 2

        def rhs(t, x, held=f):
            return joint_rhs(x, motor, joint, held, 0.0)

        for j in range(sub):
            plant = rk4(rhs, k * h + j * dt, plant, dt)
        after_energy = (
            JM * plant[1] ** 2 + JL * plant[3] ** 2 + KS * (plant[0] - plant[2]) ** 2
        ) / 2
        max_local_energy = max(
            max_local_energy, abs(after_energy - before_energy - f * (plant[0] - prev_angle))
        )
        oracle = exact_step(oracle, gains, h, 1.0)
        z += h * ki * (1 - read)
        f += blend * (cmd - f)
    radius = float(max(abs(np.linalg.eigvals(sampled_matrix(gains, h)))))
    # Continuous polynomial for exact same gains, not a new native continuous rerun.
    cont = float(max(np.roots([td, 1.0, td * 1.75 + kp, 1.75 + ki, kp, ki]).real))
    # Existing historical display-only Fig6 measured pixel estimates; no new image parse.
    px, py = PEAKS[list(zhang.TABLE3).index(damping)]
    time = (px - 101) * 30 / 857
    speed = (709 - py) * 1.2 / 677
    peak_ok = abs(peak_tick * h - time) <= 4 * 30 / 857 and abs(peak - speed) <= 3 * 1.2 / 677
    if (
        max(err) > 1e-6
        or max_local_energy > 1e-8
        or first_torque != 2
        or radius >= 1
        or not cont < 0
    ):
        raise ValueError("conditional native/reference/stability witness differs")
    return dict(
        zeta1=damping,
        gain_branch=branch,
        clock_s=h,
        gains_kp_ki_td=list(gains),
        controller_ticks=count,
        native_substeps=count * sub,
        plant_step_s=dt,
        first_nonzero_held_torque_tick=first_torque,
        sampled_nonrigid_state_max_reference_error=err.tolist(),
        max_interval_work_energy_error_j=float(max_local_energy),
        sampled_spectral_radius=radius,
        sampled_spectral_abscissa_equivalent_per_s=math.log(radius) / h,
        continuous_same_gain_spectral_abscissa_per_s=cont,
        sampled_load_peak_rad_s=peak,
        sampled_load_peak_time_s=peak_tick * h,
        historical_display_peak_rad_s=speed,
        historical_display_peak_time_s=time,
        historical_display_peak_compatible=peak_ok,
        sampled_both_speed_last_exit_5pct_s=None if last_out == count else (last_out + 1) * h,
        final_speed_motor_load_rad_s=[float(plant[1]), float(plant[3])],
    )


def run():
    if digest(ROOT / NOTE) != NOTE_SHA:
        raise ValueError("reviewed source note differs")
    for name, pin in PINS.items():
        p = ROOT / name
        if p.resolve() != p or digest(p) != pin:
            raise ValueError("reviewed runtime dependency differs")
    cases = [
        run_case(a, b, h)
        for a in zhang.TABLE3
        for b in ("equation", "table3_literal")
        for h in CLOCKS
    ]
    return dict(
        doi=zhang.DOI,
        correction_doi="10.3390/machines14121507",
        source_type="current official indexed article and correction; historical PDF hashes only",
        source_note_sha256=digest(ROOT / NOTE),
        runner_sha256=digest(Path(__file__)),
        runtime_pins=PINS,
        historical_source_pdf_sha256=HISTORICAL_ORIGINAL,
        historical_correction_pdf_sha256=HISTORICAL_CORRECTION,
        source_pdf_freshly_verified=False,
        source_actual_clock_known=False,
        source_table3_literal_gain_conflict_retained=True,
        scope="conditional sampled ideal joint normalized Table3; not author drive or hardware",
        cases=cases,
        source_author_hardware_reproduced=False,
        original_numerical_acceptance=False,
        old_guard_revalidated=False,
    )


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True, allow_nan=False))
