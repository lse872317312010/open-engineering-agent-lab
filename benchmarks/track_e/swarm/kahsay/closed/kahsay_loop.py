"""Sampled Kahsay speed/DOB host around OEAL's coupled joint, current PI and inverter."""

import math
from dataclasses import asdict, dataclass, replace
from functools import partial

import numpy as np

from benchmarks.track_e import kahsay as k
from benchmarks.track_e.joint import ideal_joint
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.foc import FOCConfig, decoupling_voltage
from oeal.models import PMSMState, electromagnetic_torque
from oeal.multiphysics import (
    InverterParameters,
    ThermalParameters,
    coupled_rhs,
    joint_terms,
    rk4,
)
from oeal.transforms import inverse_park

OMEGA, TORQUE = 100., 1.  # synthetic bases in rad/s and N m
SPEED_DT = k.DT
DURATION = k.DT*k.LAST
LOAD_AT = k.DT*k.EVENT
CONFIG = FOCConfig(duration_s=DURATION, integration_step_s=50e-6, delay_samples=1,
                   step_time_s=0., iq_reference_a=0.)
# The inner host supplies iq_request at each tick. No reference step from FOCConfig.
THERMAL, INVERTER = ThermalParameters(), InverterParameters()


@dataclass(frozen=True)
class Case:
    mode: str = "dob"
    t2_s: float = k.T2_CASES[0]
    current_limit_a: float = CONFIG.current_limit_a
    bus_v: float = CONFIG.vdc_v
    tau_s: float = .20


CONDITIONS = {
    "nominal": Case(), "two_x": Case(t2_s=k.T2_CASES[1]), "three_x": Case(t2_s=k.T2_CASES[2]),
    "clipped": Case(current_limit_a=3.), "overload": Case(current_limit_a=1.5),
    "low_bus": Case(bus_v=12.), "step": Case(tau_s=0.),
}
CASES = {}
PAIRS = {}
for label, condition in CONDITIONS.items():
    comparator = "direct" if label == "nominal" else label+"_direct"
    CASES[label] = condition
    CASES[comparator] = replace(condition, mode="direct")
    PAIRS[label] = comparator
CASES["drawn"] = Case(mode="drawn")
PAIRS["drawn"] = "direct"

PLANT = ["id_a", "iq_a", "motor_rad", "motor_speed_rad_s", "load_rad", "load_speed_rad_s",
         "winding_c", "case_c", "board_c"]
CURRENT = ["iq_request_a", "iq_reference_a", "vd_v", "vq_v", "alpha_v", "beta_v",
           "current_limited", "voltage_limited", "integral_d_v", "integral_q_v"]
INNER = ["time_s", *PLANT, "load_nm", *CURRENT]
OUTER = [*INNER, "reference_rad_s", "error_rad_s", "shaft_nm", "motor_torque_nm",
         "est_speed_rad_s", "est_shaft_nm", "rate_term_nm", "true_rate_term_nm",
         "integral_nm", "torque_request_nm", "enabled"]


def hardware(case, *, duration=DURATION, h=CONFIG.integration_step_s):
    if case.mode not in ("direct", "dob", "drawn") or not 0 <= case.tau_s < DURATION:
        raise ValueError("invalid speed/DOB mode or reference")
    motor, joint = ideal_joint(k.T1*TORQUE/OMEGA, case.t2_s*TORQUE/OMEGA,
                               TORQUE/(OMEGA*k.TC))
    control = replace(CONFIG, current_limit_a=case.current_limit_a, vdc_v=case.bus_v,
                      duration_s=duration, integration_step_s=h)
    bandwidth = control.bandwidth_per_s
    pi = CurrentPIParameters(
        motor.d_inductance_h*bandwidth, motor.stator_resistance_ohm*bandwidth,
        motor.q_inductance_h*bandwidth, motor.stator_resistance_ohm*bandwidth,
        control.vdc_v/math.sqrt(3), control.current_limit_a, control.tracking_rate_per_s,
    )
    if motor.d_inductance_h != motor.q_inductance_h or control.delay_samples != 1:
        raise ValueError("requires a nonsalient motor and one current tick of delay")
    return motor, joint, control, pi


def parameters(case):
    motor, joint, control, pi = hardware(case)
    return dict(case=asdict(case), motor=asdict(motor), joint=asdict(joint),
                foc=asdict(control), current_pi=asdict(pi), thermal=asdict(THERMAL),
                inverter=asdict(INVERTER),
                torque_constant_nm_per_a=electromagnetic_torque(PMSMState(iq_a=1.), motor))


def speed_request(t, tau):
    return OMEGA*k.REF*(-math.expm1(-t/tau) if tau else 1.)


def advance_observer(t, estimates, speed, torque, *, printed):
    # Predict from the measured pair held over the outer interval. The next
    # speed tick consumes this result. Only the control law sees the current error.
    def rhs(_, state):
        return np.asarray(k.observer(speed/OMEGA, torque/TORQUE, state, printed=printed))

    return rk4(rhs, t, estimates, SPEED_DT)


def execute(case, *, duration=DURATION, h=CONFIG.integration_step_s):
    """Physical SI through the native plant, p.u. strictly inside the speed loop."""
    motor, joint, control, gains = hardware(case, duration=duration, h=h)
    dt = control.control_period_s
    stride = round(SPEED_DT/dt)
    ticks = round(control.duration_s/dt)
    event = round(LOAD_AT/dt)
    if (ticks % stride or abs(stride*dt-SPEED_DT) > 1e-15 or abs(event*dt-LOAD_AT) > 1e-15):
        raise ValueError("command, integration horizon and load edge must align with ticks")
    substeps = math.ceil(dt/control.integration_step_s)
    kt = electromagnetic_torque(PMSMState(iq_a=1.), motor)
    plant = partial(coupled_rhs, motor=motor, joint=joint, thermal=THERMAL,
                    control=control, inverter=INVERTER)
    x = np.array([0.]*6 + [THERMAL.ambient_c]*3)
    state = CurrentPIState()
    pending = (0., 0.)
    estimates, integral = np.zeros(3), 0.
    kp, ki, k1, k4 = k.F7
    outer = np.empty((ticks//stride+1, len(OUTER)))
    inner = np.empty((ticks+1, len(INNER)))

    for i in range(ticks+1):
        t, outer_tick = i*dt, i % stride == 0
        load = k.LOAD*TORQUE if i >= event else 0.
        if x[6] >= THERMAL.stop_winding_c or x[8] >= THERMAL.stop_board_c:
            raise ValueError("thermal stop reached outside this synthetic study")
        machine = PMSMState(x[0], x[1], x[3], x[2])
        if outer_tick:
            ref = speed_request(t, case.tau_s)
            error = (ref-x[3])/OMEGA
            _, _, rate, shaft = joint_terms(x[2:6], joint)
            actual = electromagnetic_torque(machine, motor)
            true_rate = rate/(OMEGA*k.TC)
            if case.mode == "direct":
                estimate = x[3]/OMEGA, shaft/TORQUE, true_rate
            else:
                estimate = estimates
            speed_hat, m, d = estimate
            # Terminal row observes the final sensors. Commands retain the last hold.
            if i < ticks:
                request = TORQUE*(kp*error + integral - k1*m - k4*d)
                iq_request = request/kt

        if i < ticks:
            fd, fq = decoupling_voltage(motor, machine)
            command = current_control_step(
                gains, state, reference_d_a=0., reference_q_a=iq_request,
                measured_d_a=x[0], measured_q_a=x[1], period_s=dt,
                feedforward_d_v=fd, feedforward_q_v=fq,
            )
            applied = pending
            pending = inverse_park(command.vd_v, command.vq_v, motor.pole_pairs*x[2])
            if outer_tick:
                # Freeze only when the integral would deepen reference clipping.
                frozen = command.current_reference_limited and (
                    (iq_request-command.reference_q_a)*error > 0.)
        inner[i] = [t, *x, load, iq_request, command.reference_q_a, command.vd_v,
                    command.vq_v, *applied, float(command.current_reference_limited),
                    float(command.voltage_limited), state.integral_d_v, state.integral_q_v]
        if outer_tick:
            outer[i//stride] = [
                *inner[i], ref, OMEGA*error, shaft, actual, OMEGA*speed_hat, TORQUE*m,
                TORQUE*k4*d, TORQUE*k4*true_rate, TORQUE*integral, request, float(not frozen),
            ]
            if i < ticks:
                if case.mode != "direct":
                    estimates = advance_observer(t, estimates, x[3], actual,
                                                 printed=case.mode == "drawn")
                if not frozen:
                    integral += ki*SPEED_DT*error
        if i == ticks:
            break
        state = command.next_state
        rhs = partial(plant, alpha=applied[0], beta=applied[1], load_nm=load)
        for j in range(substeps):
            x = rk4(rhs, t+j*(dt/substeps), x, dt/substeps)
    if not (np.isfinite(inner).all() and np.isfinite(outer).all()):
        raise ValueError("nonfinite state or command")
    return outer, inner
