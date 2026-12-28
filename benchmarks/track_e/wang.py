"""Wang et al. (2025). Native joint readout and isolated printed ADRC equations."""

import math
from decimal import Decimal
from fractions import Fraction

import numpy as np

from oeal.foc import FOCConfig
from oeal.model_view import _node, _param
from oeal.models import MotorParameters, PMSMState, electromagnetic_torque
from oeal.multiphysics import JOINT_COLUMNS, JointParameters, joint_rhs, joint_terms, run_joint
from oeal.studies import DEFAULT, MOTOR, stream

N = 81  # Eq. 1, Table 1
PERIOD = 0.001  # s, §3.1.1, Fig. 5. This is only the encoder record clock.
RATED_RPM = 1500  # Table 1
BITS = 20
PITCH = math.tau / 2**BITS
# A conditional interpretation of the single phase inductance in Table 1.
PHASE = dict(stator_resistance_ohm=.25, d_inductance_h=.0049, q_inductance_h=.0049)
LINK_S = 40e-6  # §3.2.2. The relative delay of the two measurements is unknown.
DOI = "10.3390/app15105476"
URL = "https://www.mdpi.com/2076-3417/15/10/5476"


def encoder(motor, output):
    """Eq. 14, matching (..., 3) mechanical angle, speed, acceleration in SI."""
    high, low = np.asarray(motor, dtype=float), np.asarray(output, dtype=float)
    if not high.size or high.shape != low.shape or high.shape[-1:] != (3,):
        raise ValueError("synchronous triples required")
    result = high - N*low
    if not np.isfinite(result).all():
        raise ValueError("nonfinite encoder residual")
    return result


def forces(error, *, m, c, k, alpha):
    """Eq. 19 with y = alpha*theta in m. Returns load and vibration forces in N."""
    theta, omega, accel = error
    result = k*alpha*theta, alpha*(m*accel + c*omega)
    if not all(map(math.isfinite, (*result, m, c, k, alpha))) or m <= 0 or c < 0 or k <= 0:
        raise ValueError("invalid force evaluation")
    return result


def _terms(z, beta_error, pi, accel_ref, f, fn):
    # Keep b0*T* factored. No b0, beta or PI gains are needed at zero errors.
    drive = pi - (accel_ref - (fn + f))  # Eq. 35
    rates = z[1] - beta_error[0], z[2] + fn + drive - beta_error[1], -beta_error[2]  # Eq. 28
    return rates, drive


def printed_adrc(z, *, theta, omega_ref, accel_ref, integral, f, fn, beta, kps, kis, b0):
    """Pointwise Eqs. 28, 32–35. Both f and unknown fn required in rad/s².

    Returns observer rates, T* (N m) and the integral state's derivative (rad/s).
    Do not pass Eq. 19 force directly. No tracking differentiator or time update.
    """
    if len(z) != 3 or len(beta) != 3 or b0 == 0:
        raise ValueError("three observer states and gains, nonzero b0 required")
    error = omega_ref - z[1]
    rates, drive = _terms(z, [b*(z[0]-theta) for b in beta],
                          kps*error + kis*integral, accel_ref, f, fn)
    if not all(map(math.isfinite, (*rates, drive, b0, drive/b0, error))):
        raise ValueError("invalid ADRC evaluation")
    return rates, drive/b0, error


def _sign_audit():
    # Exact arithmetic in unit directions of (f, fn, a*), with z3 = fn.
    observer, tracking = [], []
    for f, fn, a in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
        rates, drive = _terms((0, 0, fn), (0, 0, 0), 0, a, f, fn)
        acceleration = f + fn + drive  # Eq. 27
        observer.append(rates[1] - acceleration)
        tracking.append(acceleration - a)
    if observer != [-1, 1, 0] or tracking != [2, 2, -2]:
        raise ValueError("printed observer or command sign changed")
    return dict(unit_directions_rad_s2=["f", "fn", "accel_ref"],
                observer_minus_plant_rad_s2=observer, plant_minus_reference_rad_s2=tracking)


def _timing_audit():
    # Eq. 1 at constant rated speed. Compare common and differential latency.
    speed = RATED_RPM*math.tau/60
    now = np.array([PERIOD*speed, speed, 0.0])
    late = np.array([(PERIOD-LINK_S)*speed, speed, 0.0])
    common = encoder(late, late/N)[0]
    lag = encoder(now, late/N)[0]
    lead = encoder(late, now/N)[0]
    arcsec = np.degrees([common, lag, lead])*3600
    if not np.allclose(arcsec, [0, 1296, -1296], rtol=0, atol=1e-10):
        raise ValueError("rated-speed encoder delay check failed")
    return dict(common_delay_arcsec=float(arcsec[0]), output_only_delay_arcsec=float(arcsec[1]),
                motor_only_delay_arcsec=float(arcsec[2]))


def _rounded_angles(angles):
    """Assume both encoders are aligned, single-turn 20 bit, nearest code, unwrapped."""
    motor, output = np.rint(angles/PITCH)*PITCH
    residual = motor - N*output
    delta = residual - (angles[0] - N*angles[1])
    if not np.all(np.abs(delta) <= (1+N)*PITCH/2 + 1e-12):
        raise ValueError("quantized angle exceeds independent half-code error bound")
    return motor, output, residual, delta


def _resolution_audit():
    # Constant rated motor speed, exact 1 ms clock. One relative code phase cycle.
    motor_step = Fraction(2**BITS*RATED_RPM, 60*1000)
    steps = (motor_step/N).denominator
    counts = [round(k*motor_step)-N*round(k*motor_step/N) for k in range(steps)]
    time = PERIOD*np.arange(steps)
    theta = time*RATED_RPM*math.tau/60
    measured = _rounded_angles(np.stack((theta, theta/N)))[2]
    np.testing.assert_allclose(measured, np.array(counts)*PITCH, atol=1e-12, rtol=0)
    arcsec = 360*3600/2**BITS
    return dict(period_ticks=steps, counts=counts, pitch_arcsec=arcsec,
                half_code_bound_arcsec=(1+N)*arcsec/2,
                rigid_peak_abs_arcsec=max(map(abs, counts))*arcsec)


def _published_deltas():
    # Table 2, p. 16 versus the abstract, p. 1. Keep printed units and decimal precision.
    rows = [
        ("mm", "0.599", "0.231", 1, "mm", "0.533"),
        ("mm/s", "9.65", "4.77", 1, "mm/s", "10.12"),
        ("m/s²", "0.47", "0.33", 1000, "mm/s²", "0.49"),
    ]
    audit = []
    for unit, vector, adrc, scale, target, reported in rows:
        delta = (Decimal(vector) - Decimal(adrc))*scale
        audit.append(dict(table2_unit=unit, vector=vector, adrc=adrc, comparison_unit=target,
                          direct_decrease=float(delta), abstract_decrease=reported,
                          matches=delta == Decimal(reported)))
    return audit


def _check(data, ticks, control, joint, motor, torque, error):
    # Recover Eq. 14 independently from native strain plus transmission error.
    theta, wm, out, wl = data[:, 3:7].T
    strain = np.array([joint_terms(row, joint)[1] for row in data[ticks, 3:7]])
    expected = 81*(strain + joint.transmission_error_rad*np.sin(theta[ticks]))
    expected_te = 1.5*motor.pole_pairs*motor.flux_linkage_wb*data[ticks, 2]
    # Centered five-point stencil on native ticks. Avoid boundaries and the step.
    idx = ticks[1:-1]
    idx = idx[idx != round(control.step_time_s/control.control_period_s)]
    positions = np.column_stack((theta-81*out, wm-81*wl))
    fd = (positions[idx-2] - 8*positions[idx-1] + 8*positions[idx+1] - positions[idx+2])
    derivative_error = np.abs(fd/(12*control.control_period_s) - error[np.isin(ticks, idx), 1:])
    defects = dict(
        angle_rad=float(np.max(np.abs(error[:, 0] - expected))),
        torque_nm=float(np.max(np.abs(torque - expected_te))),
        speed_rad_s=float(derivative_error[:, 0].max()),
        acceleration_rad_s2=float(derivative_error[:, 1].max()),
    )
    limits = dict(angle_rad=1e-12, torque_nm=1e-12, speed_rad_s=1e-6, acceleration_rad_s2=0.1)
    if any(not v <= limits[k] for k, v in defects.items()):
        raise ValueError(f"Wang reference mismatch {defects}")
    negative = dict(
        reciprocal_ratio_rad=float(np.max(np.abs(theta[ticks]-out[ticks]/81-expected))),
        stale_output_rad=float(np.max(np.abs(theta[ticks[1:]]-81*out[ticks[:-1]]-expected[1:]))),
    )
    if any(not v > 1e-3 for v in negative.values()):
        raise ValueError("Wang negative control lost sensitivity")
    return dict(max_abs_error=defects, limits=limits, derivative_count=len(idx),
                rigid_rated_speed_hypotheses=_timing_audit(),
                table2_vs_abstract=_published_deltas(),
                negative_max_abs_error=negative, negative_min_rad=1e-3, **_sign_audit())


ACCEL = ["motor_accel_rad_s2", "load_accel_rad_s2"]
OUTPUTS = ["theta_e1_rad", "omega_e1_rad_s", "a_e1_rad_s2"]
ROUNDED = ["motor_code_rad", "output_code_rad", "theta_code_rad", "code_error_rad"]
INPUTS = JOINT_COLUMNS[3:7]


def _joint_case(motor, joint, control, label):
    """Run the same native fixture, then read synchronized encoder signals."""
    raw = run_joint(motor, control, joint, load_nm=0.0)
    data = raw["samples"]
    if (raw["columns"] != JOINT_COLUMNS or data.shape != (601, len(JOINT_COLUMNS))
            or not np.isfinite(data).all() or np.any(data[:, -1])):
        raise ValueError("unexpected native trace layout, nonfinite value or trip")
    ticks = np.arange(0, len(data), round(PERIOD/control.control_period_s))
    if (len(ticks) != 31 or not np.allclose(data[:, 0], np.arange(601)*50e-6, rtol=0, atol=1e-15)
            or not np.allclose(data[ticks, 0], np.arange(31)/1000, rtol=0, atol=1e-15)):
        raise ValueError("native or encoder clock mismatch")

    x = data[ticks, 3:7]
    torque = np.array([electromagnetic_torque(PMSMState(d, q, w, th), motor)
                       for d, q, th, w in data[ticks, 1:5]])
    rates = np.array([joint_rhs(state, motor, joint, te, 0.0)
                      for state, te in zip(x, torque, strict=True)])
    error = encoder(np.column_stack((x[:, :2], rates[:, 1])),
                    np.column_stack((x[:, 2:], rates[:, 3])))
    checks = _check(data, ticks, control, joint, motor, torque, error)
    codes = _rounded_angles(x[:, [0, 2]].T)
    columns = ["time_s", *INPUTS, "te_nm", *ACCEL, *OUTPUTS, *ROUNDED]
    values = np.column_stack((data[ticks, 0], x, torque, rates[:, [1, 3]], error, *codes))
    native = dict(trace=stream(JOINT_COLUMNS, data, "control_ticks_and_endpoint"), fixture=label)
    obs = dict(trace=stream(columns, values, "macro_ticks_and_endpoint"), fixture=label,
               peak_abs_theta_arcsec=math.degrees(float(np.abs(error[:, 0]).max()))*3600,
               peak_abs_code_error_arcsec=math.degrees(float(np.abs(codes[-1]).max()))*3600)
    return native, obs, checks, raw["parameters"]


def probe():
    """Two synthetic native fixtures. Each has a control and an encoder stream."""
    joint, control = JointParameters(ratio=N), FOCConfig(**DEFAULT)
    raw, obs, checks, params = _joint_case(MotorParameters(**MOTOR), joint, control, "default")
    other = MotorParameters(**(MOTOR | PHASE))
    rl, rl_obs, rl_checks, rl_params = _joint_case(other, joint, control, "table1_phase")
    if (params | {"motor": params["motor"] | PHASE}) != rl_params:
        raise ValueError("unexpected change beyond the phase R/L sensitivity")
    checks["table1_phase"] = {key: rl_checks[key] for key in (
        "max_abs_error", "negative_max_abs_error", "derivative_count")}
    checks["resolution"] = _resolution_audit()
    runs = dict(native_control=raw, encoder=obs, phase_control=rl, phase_encoder=rl_obs)
    nodes = [
        _node("joint", None, "Synthetic OEAL joint", "oeal.multiphysics.run_joint",
              "Native PI, PMSM, flexible reducer and thermal states",
              [_param("N", N, "1", "Table 1"), _param("Ts", control.control_period_s, "s")], []),
        _node("torque", "joint", "Torque readout", "oeal.models.electromagnetic_torque",
              "Eq. 23 under Ld = Lq", [], []),
        _node("rates", "joint", "Instantaneous accelerations", "oeal.multiphysics.joint_rhs",
              "Evaluate the RHS at the sampled state with zero external load", [], []),
        _node("sensor", None, "Motor-referred differences", DOI + " Eqs. 14–17",
              "motor − N × output", [_param("encoder_period", PERIOD, "s", "§3.1.1")], []),
        _node("rounding", "sensor", "Conditional encoder rounding", DOI + " Table 1",
              "Round both angles to the nearest single-turn code before applying Eq. 14",
              [_param("bits", BITS, "bit", "if both sensors use this resolution")], []),
    ]
    owners = {**dict.fromkeys(JOINT_COLUMNS, "joint"), "te_nm": "torque",
              **dict.fromkeys(ACCEL, "rates"), **dict.fromkeys(OUTPUTS, "sensor"),
              **dict.fromkeys(ROUNDED, "rounding")}
    targets = {**{key: ["rates", "sensor"] for key in INPUTS}, "iq_a": ["torque"],
               "te_nm": ["rates"], **{key: ["sensor"] for key in ACCEL},
               "theta_e1_rad": ["rounding"]}
    for name in ("motor_angle_rad", "load_angle_rad"):
        targets[name].append("rounding")
    return dict(
        doi=DOI, url=URL, title="Robot Joint Vibration Suppression Method Based on Improved ADRC",
        scope="Eqs. 14–17 on two synthetic native fixtures, phase R/L and encoder sensitivity. "
              "Isolated Eq. 19 and ADRC algebra only.",
        settings=params | dict(
            load_nm=0.0, encoder_period_s=PERIOD,
            timing_audit_only=dict(rpm=RATED_RPM, link_s=LINK_S),
            fixture="oeal.studies.MOTOR and DEFAULT, N from Table 1",
            table1_phase_override=PHASE, rounded_angle_hypothesis=dict(
                bits_per_turn=BITS, rounding="nearest, ties even, no offset, both encoders"),
        ),
        checks=checks, runs=runs, nodes=nodes, owners=owners, targets=targets,
        limitations=[
            "Synchronous unwrapped angles. Quantization and unilateral delay are separate "
            "sensitivity checks. Real resolution, timing and filtering of both channels unknown.",
            "The second fixture sets Rs to 0.25 ohm, Ld = Lq to 4.9 mH. Other motor parameters "
            "remain synthetic. The phase-to-dq interpretation is conditional.",
            "Eq. 28 and Fig. 6 disagree on innovation sign and fn vs f. Eq. 19 force needs "
            "an unspecified conversion to angular acceleration.",
            "Missing gains, vibration parameters, TD implementation and raw data (by request). "
            "No ADRC feedback, six-axis trajectory or suppression claim.",
            "Direct Table 2 differences do not yield the abstract's low-speed decreases. "
            "Table 3 lists 300 and 400 mm/s for the two runs under one 300 mm/s caption.",
        ],
    )
