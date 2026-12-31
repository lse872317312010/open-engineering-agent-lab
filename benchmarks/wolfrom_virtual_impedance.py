"""Source-scoped ideal Wolfrom virtual impedance, not observer or hardware validation."""

import argparse
import hashlib
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from oeal.multiphysics import JointParameters, joint_rhs, rk4

DOI = "10.3389/frobt.2026.1793978"
SOURCE_SHA = "05742eb7844e30ad05a354fc09d39b0346e6081d3fd43cf32a1ecdace5aa3439"
SOURCE_SIZE = 1838339
NATIVE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
GEAR, J = 222.0, 1.2445
NU, COULOMB = 0.1e-6, 0.0065
ROOT = Path(__file__).resolve().parents[1]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def exact_source(path):
    path = Path(path).absolute()
    if not path.is_file() or path.resolve() != path or path.stat().st_size != SOURCE_SIZE:
        raise ValueError("exact unlinked Wolfrom VOR required")
    raw = path.read_bytes()
    if not raw.startswith(b"%PDF-") or sha(raw) != SOURCE_SHA:
        raise ValueError("Wolfrom PDF identity differs")
    if sha((ROOT / "src/oeal/multiphysics.py").read_bytes()) != NATIVE_SHA:
        raise ValueError("native joint/RK4 identity differs")


def friction(v):
    """Source Eq6; motor-side viscous and Coulomb friction before reflection."""
    w = GEAR * v
    return NU * w + COULOMB * (1 if w > 0 else -1 if w < 0 else 0)


def motor_command(e, ed, ar, d_hat, f_hat, g_hat, jd, cd, kd):
    """Eq21 exact ordering; input torque is motor-side."""
    if not all(math.isfinite(x) for x in (e, ed, ar, d_hat, f_hat, g_hat, jd, cd, kd)):
        raise ValueError("nonfinite Eq21 port")
    if jd <= 0 or kd <= 0 or cd < 0:
        raise ValueError("invalid conditional virtual impedance")
    return J / (GEAR * jd) * (jd * ar + cd * ed + kd * e - d_hat) + f_hat + (g_hat + d_hat) / GEAR


def rigid_native(q, v, tm, f, g, d, fraction=0.5, spring_offset=0.0):
    """Projected native generalized momentum, NOT finite-stiffness simulation.

    Lift to motor/load coordinates; arbitrary inertia split and spring offset
    are nuisance terms that must cancel in summed reflected momentum.
    Source exact discontinuous friction is passed via reflected load torque,
    rather than OEAL native smoothed Coulomb model.
    """
    if not 0 < fraction < 1 or not all(
        math.isfinite(x) for x in (q, v, tm, f, g, d, spring_offset)
    ):
        raise ValueError("invalid rigid projection")
    jl, jm = J * fraction, J * (1 - fraction) / GEAR**2
    motor = SimpleNamespace(inertia_kg_m2=jm, viscous_friction_nms=0.0)
    params = JointParameters(
        ratio=GEAR,
        load_inertia_kg_m2=jl,
        stiffness_nm_per_rad=1e4,
        damping_nms=0.0,
        motor_coulomb_nm=0.0,
        load_coulomb_nm=0.0,
        load_viscous_nms=0.0,
        transmission_error_rad=0.0,
    )
    y = joint_rhs(
        np.array([GEAR * (q + spring_offset), GEAR * v, q, v]), motor, params, tm, GEAR * f + g + d
    )
    return np.array([v, (GEAR * jm * y[1] + jl * y[3]) / J])


def reference_acc(e, ed, ar, d, jd, cd, kd):
    return ar + (cd * ed + kd * e - d) / jd


def algebra():
    max_diff = 0.0
    counts = {
        "wrong_gear": 0,
        "wrong_load_sign": 0,
        "missing_friction_reflection": 0,
        "missing_observer_disturbance": 0,
    }
    probes = 0
    for jd, cd, kd in ((J, 0.0, 3.2), (J / 2, 3.5, 5.0)):
        for q, v, ar, d in (
            (0.2, 0.3, 1.0, 2.0),
            (-0.4, -0.8, -0.5, -3.0),
            (math.pi / 2, 0.0, 0.0, 1.0),
        ):
            # Nonzero illustrative gravity amplitude tests only the algebra,
            # not an estimate of the source's unreported link mass/centre.
            f, g = friction(v), 7.0 * math.sin(q)
            e, ed = -q, -v
            tm = motor_command(e, ed, ar, d, f, g, jd, cd, kd)
            want = reference_acc(e, ed, ar, d, jd, cd, kd)
            for frac in (0.1, 0.5, 0.9):
                for offset in (-0.003, 0.0, 0.002):
                    got = rigid_native(q, v, tm, f, g, d, frac, offset)[1]
                    max_diff = max(max_diff, abs(got - want))
                    probes += 1
            negative = {
                "wrong_gear": rigid_native(q, v, tm * GEAR, f, g, d)[1],
                "wrong_load_sign": rigid_native(q, v, tm, f, g, -d)[1],
                "missing_friction_reflection": rigid_native(q, v, tm, f / GEAR, g, d)[1],
                "missing_observer_disturbance": rigid_native(
                    q, v, motor_command(e, ed, ar, 0.0, f, g, jd, cd, kd), f, g, d
                )[1],
            }
            for label, got in negative.items():
                counts[label] += int(abs(got - want) > 1e-8)
    if max_diff > 2e-10 or counts != {
        "wrong_gear": 6,
        "wrong_load_sign": 6,
        "missing_friction_reflection": 4,
        "missing_observer_disturbance": 3,
    }:
        raise ValueError(f"algebra or adverse scope differs: {max_diff}, {counts}")
    return {
        "native_momentum_projection_probes": probes,
        "max_acceleration_difference_rad_s2": max_diff,
        "adverse_nonzero_difference_counts_of_6": counts,
        "zero_friction_at_zero_speed_expected": True,
        "observer_disturbance_cancels_at_Jd_equal_J_expected": True,
    }


def free_oracle(t, cd):
    w0 = math.sqrt(3.2 / J)
    a = cd / (2 * J)
    q0 = math.pi / 2
    if a < w0:
        w = math.sqrt(w0**2 - a**2)
        return np.array(
            [
                q0 * math.exp(-a * t) * (math.cos(w * t) + a / w * math.sin(w * t)),
                -q0 * math.exp(-a * t) * w0**2 / w * math.sin(w * t),
            ]
        )
    raise ValueError("free branch not underdamped")


def rising_zero(t_start, old, new, h):
    """Linear rising crossing inside the actual [t_start,t_start+h] bracket."""
    if not all(math.isfinite(x) for x in (t_start, old, new, h)) or h <= 0 or not old < 0 <= new:
        raise ValueError("invalid rising zero bracket")
    return t_start - h * old / (new - old)


def free_release(h, cd=0.0, held=False, q0=math.pi / 2):
    if not math.isfinite(q0) or q0 != math.pi / 2:
        raise ValueError("initial angle must be the exact source 90 degree release in radians")
    x = np.array([q0, 0.0])
    independent = x.copy()
    hits = []
    max_diff = 0.0
    e0 = 0.5 * 3.2 * x[0] ** 2
    n = round(10 / h)
    for k in range(n):
        old = x.copy()
        t = k * h

        # Gravity and friction are ideally, exactly cancelled. No unknown
        # link parameters inserted into the source release.
        def derivative(_time, y, old=old):
            q, v = y
            if held:
                # Hold only net impedance command. Exact friction cancellation
                # remains an oracle; not a sampled real drive model.
                q_ref, v_ref = old
            else:
                q_ref, v_ref = q, v
            f = friction(v)
            tm = motor_command(-q_ref, -v_ref, 0.0, 0.0, f, 0.0, J, cd, 3.2)
            return rigid_native(q, v, tm, f, 0.0, 0.0)

        x = rk4(derivative, t, x, h)
        if held:
            a = (-3.2 * independent[0] - cd * independent[1]) / J
            independent = independent + np.array([h * independent[1] + 0.5 * h * h * a, h * a])
        else:
            independent = free_oracle(t + h, cd)
        max_diff = max(max_diff, float(np.max(np.abs(x - independent))))
        if old[0] < 0 <= x[0]:
            hits.append(rising_zero(t, old[0], x[0], h))
    period = hits[1] - hits[0] if len(hits) >= 2 else None
    e1 = 0.5 * (J * x[1] ** 2 + 3.2 * x[0] ** 2)
    if max_diff > 1e-8 or (period is None and cd == 0):
        raise ValueError("native free release/reference differs or period unavailable")
    return {
        "step_s": h,
        "steps": n,
        "Cd_Nms_per_rad": cd,
        "held_net_torque": held,
        "positive_zero_crossings": len(hits),
        "first_two_rising_crossing_times_s": [float(hit) for hit in hits[:2]],
        "first_two_crossing_period_s": period,
        "continuous_analytic_period_s": 2 * math.pi / math.sqrt(3.2 / J - (cd / (2 * J)) ** 2),
        "relative_virtual_energy_change": float(e1 / e0 - 1),
        "native_reference_max_state_abs": max_diff,
    }


def forced_oracle(t):
    jd, cd, kd, omega = J / 2, 3.5, 5.0, 2 * math.pi
    # tau=100 sin(omega*t), q=-e. Complex input written as Re(-j100 exp(jwt)).
    coeff = 100j / (kd - jd * omega**2 + 1j * cd * omega)
    a = cd / (2 * jd)
    w = math.sqrt(kd / jd - a * a)
    c = -coeff.real
    s = (-(-omega * coeff.imag) + a * c) / w
    exp = np.exp(1j * omega * t)
    tr = math.exp(-a * t)
    q = (coeff * exp).real + tr * (c * math.cos(w * t) + s * math.sin(w * t))
    v = (1j * omega * coeff * exp).real + tr * (
        (-a * c + w * s) * math.cos(w * t) + (-w * c - a * s) * math.sin(w * t)
    )
    return np.array([q, v])


def forced(h):
    jd, cd, kd, omega = J / 2, 3.5, 5.0, 2 * math.pi
    x = np.zeros(2)
    maxdiff = 0.0

    # Source fixed zero reference, 1Hz 100Nm, 10s Eq25 horizon.
    # Initial state here zero is explicit hypothesis, not original VT state.
    def derivative(t, y):
        q, v = y
        d = 100 * math.sin(omega * t)
        f = friction(v)
        cmd = motor_command(-q, -v, 0.0, d, f, 0.0, jd, cd, kd)
        return rigid_native(q, v, cmd, f, 0.0, d)

    n = round(10 / h)
    max_q = max_v = max_cmd = 0.0
    for k in range(n):
        x = rk4(derivative, k * h, x, h)
        maxdiff = max(maxdiff, float(np.max(np.abs(x - forced_oracle((k + 1) * h)))))
        max_q, max_v = max(max_q, abs(x[0])), max(max_v, abs(x[1]))
        max_cmd = max(
            max_cmd,
            abs(
                motor_command(
                    -x[0],
                    -x[1],
                    0.0,
                    100 * math.sin(omega * (k + 1) * h),
                    friction(x[1]),
                    0.0,
                    jd,
                    cd,
                    kd,
                )
            ),
        )
    if maxdiff > 5e-7:
        raise ValueError("forced native/reference differs")
    transfer = -1 / (kd - jd * omega**2 + 1j * cd * omega)
    return {
        "step_s": h,
        "steps": n,
        "zero_initial_state_hypothesis": True,
        "max_angle_rad_unlimited_oracle": float(max_q),
        "max_speed_rad_s_unlimited_oracle": float(max_v),
        "max_requested_motor_torque_Nm_not_measured": float(max_cmd),
        "max_motor_speed_rpm_ideal_rigid_ratio": float(max_v * GEAR * 60 / (2 * math.pi)),
        "angle_speed_excursions_not_hardware_feasibility": True,
        "steady_q_amplitude_rad": 100 * abs(transfer),
        "q_relative_to_resisting_torque_phase_deg": math.degrees(np.angle(transfer)),
        "native_reference_max_state_abs": maxdiff,
    }


def calculate():
    period = 2 * math.pi * math.sqrt(J / 3.2)
    free = [free_release(h) for h in (0.002, 0.001)]
    wrong_cd = free_release(0.001, 3.4)
    sampled = free_release(0.001, held=True)
    forced_rows = [forced(h) for h in (0.002, 0.001)]
    degree_refusal = False
    try:
        free_release(0.001, q0=90)
    except ValueError:
        degree_refusal = True
    if (
        not degree_refusal
        or not 3.915 <= period < 3.925
        or abs(free[-1]["first_two_crossing_period_s"] - period) > 1e-7
    ):
        raise ValueError("release theoretical/source precision gate failed")
    if (
        wrong_cd["continuous_analytic_period_s"] <= 4.5
        or sampled["relative_virtual_energy_change"] <= 0
    ):
        raise ValueError("negative branch not retained")
    return {
        "doi": DOI,
        "source_sha256": SOURCE_SHA,
        "source_bytes": SOURCE_SIZE,
        "runner_sha256": sha(Path(__file__).read_bytes()),
        "native_sha256": NATIVE_SHA,
        "source_scope": (
            "CC BY4 VOR Eq6/16/17/21/23/24 and section5.2 printed values; no raw experimental trace"
        ),
        "algebra": algebra(),
        "free_release": {
            "Jhat_kg_m2": J,
            "Kd_Nm_per_rad": 3.2,
            "q0_rad": math.pi / 2,
            "source_theory_printed_s": 3.92,
            "source_measured_printed_s": 4.00,
            "source_printed_relative_error_pct": 2.04,
            "ideal_period_s": period,
            "theory_rounding_interval_s": [3.915, 3.925],
            "measured_rounding_interval_s": [3.995, 4.005],
            "measured_minus_ideal_s": 4 - period,
            "relative_using_printed_theory_pct": 100 * (4 - 3.92) / 3.92,
            "relative_using_exact_ideal_pct": 100 * (4 - period) / period,
            "ideal_continuous": free,
            "wrong_collision_Cd": wrong_cd,
            "conditional_hold_net_command_1ms": sampled,
            "degrees_as_radians_refused": degree_refusal,
            "actual_free_release_Cd_unknown": True,
        },
        "forced_ideal": {
            "condition": (
                "source virtual test §5.2 1Hz 100Nm resisting, J/Jd=2, Kd5 Cd3.5, "
                "zero reference; zero initial hypothesis"
            ),
            "rows": forced_rows,
            "source_mismatch_metrics_not_reproduced": True,
        },
        "limitations": [
            (
                "Rigid perfect cancellation and instantaneous torque oracle, not finite-stiffness "
                "hardware or author controller."
            ),
            (
                "Source Cd for free release, split inertia, gravity amplitude, torque/speed/travel "
                "limits, actual timings and raw signals unconfirmed. Forced ideal response exceeds "
                "one pi rad and implies very high motor speed; not feasible-hardware evidence."
            ),
            (
                "No filtered HOSM/Simple DOB dynamics, Eq25 disturbance estimation error, "
                "original mismatch instability or collision/safety validation."
            ),
        ],
        "scientific_full_acceptance": False,
        "independent_hardware": False,
    }


def output_path(path, verify_only):
    """Refuse symlinks and noncanonical parent paths before native replay."""
    path = Path(path).absolute()
    if not path.parent.is_dir() or path.parent.resolve() != path.parent or path.is_symlink():
        raise ValueError("canonical unlinked output parent/path required")
    if verify_only:
        if not path.is_file() or path.resolve() != path:
            raise ValueError("exact existing regular output required")
    elif path.exists():
        raise ValueError("fresh output required")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    exact_source(args.source_pdf)
    path = output_path(args.out, args.verify_only)
    raw = (json.dumps(calculate(), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if args.verify_only:
        if output_path(path, True).read_bytes() != raw:
            raise ValueError("exact result replay differs")
    else:
        with output_path(path, False).open("xb") as file:
            file.write(raw)


if __name__ == "__main__":
    main()
