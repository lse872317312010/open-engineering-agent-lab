"""A sampled Zhang speed law connected to OEAL's existing nine-state joint.

Only input scheduling and outer feedback are added. The fixed run_joint interface
accepts constant load and dq-reference steps. This adapter calls the same native
stages to supply a dynamic iq request and a right-continuous load step.
"""

import math
from dataclasses import asdict, dataclass
from functools import partial

import numpy as np

from benchmarks.track_e import zhang
from benchmarks.track_e.joint import ideal_joint
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.foc import FOCConfig, decoupling_voltage
from oeal.models import PMSMState, electromagnetic_torque
from oeal.multiphysics import (
    JOINT_COLUMNS,
    InverterParameters,
    ThermalParameters,
    coupled_rhs,
    inverter_voltage,
    joint_terms,
    losses,
    rk4,
    run_joint,
)
from oeal.studies import DEFAULT
from oeal.transforms import inverse_park

MAIN = "1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f"
H = DEFAULT["control_period_s"]
DT = DEFAULT["integration_step_s"]
DURATION = .6
EVENT = round(.3 / H)
N = round(DURATION / H)
KS, JL, ZETA = 2.33, .000130, .95
THERMAL = ThermalParameters()
INVERTER = InverterParameters()
COLUMNS = JOINT_COLUMNS + (
    "reference_rad_s paper_tl_nm load_nm measured_rad_s integral_nm command_nm "
    "torque_request_nm iq_request_a iq_reference_a current_limited integral_d_v "
    "integral_q_v feedforward_d_v feedforward_q_v vd_v vq_v voltage_limited "
    "command_alpha_v command_beta_v held_alpha_v held_beta_v electromagnetic_nm enabled "
    "applied_d_v applied_q_v"
).split()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


@dataclass(frozen=True)
class Condition:
    inertia: str
    speed_rad_s: float = 50.
    bus_v: float = DEFAULT["vdc_v"]
    current_a: float = DEFAULT["current_limit_a"]


SCENARIOS = {
    "equal": Condition("100"),
    "medium": Condition("073"),
    "light": Condition("056"),
    "current": Condition("100", current_a=.75),
    "undervoltage": Condition("100", bus_v=12.),
    "high_speed": Condition("100", speed_rad_s=200.),
}


def cases():
    for label in SCENARIOS:
        for treatment in ("ip", "ipf"):
            yield f"{label}_{treatment}", label, treatment


def setup(label, law, step=DT):
    cond = SCENARIOS[label]
    require(law in ("ip", "ipf", "native_baseline"), "unknown speed law")
    jm = zhang.RIG[cond.inertia][0]
    baseline = law == "native_baseline"
    motor, joint = ideal_joint(jm, JL, KS)
    config = FOCConfig(**(DEFAULT | dict(
        integration_step_s=step, vdc_v=cond.bus_v, current_limit_a=cond.current_a,
        duration_s=DEFAULT["duration_s"] if baseline else DURATION,
        step_time_s=DEFAULT["step_time_s"] if baseline else 0.,
        iq_reference_a=DEFAULT["iq_reference_a"] if baseline else 0.,
    )))
    gain = zhang.design(JL/jm, ZETA, math.sqrt(KS/JL), jm, law == "ipf")
    kt = 1.5*motor.pole_pairs*motor.flux_linkage_wb
    omega = config.bandwidth_per_s
    p = CurrentPIParameters(
        motor.d_inductance_h*omega, motor.stator_resistance_ohm*omega,
        motor.q_inductance_h*omega, motor.stator_resistance_ohm*omega,
        config.vdc_v / math.sqrt(3), config.current_limit_a, config.tracking_rate_per_s)
    require((config.delay_samples, config.control_period_s, H, DT, N, EVENT)
            == (1, 50e-6, 50e-6, 5e-6, 12000, 6000)
            and motor.d_inductance_h == motor.q_inductance_h and INVERTER.ripple_fraction == 0.
            and INVERTER.deadtime_s == 0. and INVERTER.device_drop_v == 0.,
            "fixture or clock changed")
    return cond, motor, joint, config, gain, kt, p


def metadata(label, law):
    cond, motor, joint, c, gain, kt, p = setup(label, law)
    return dict(
        condition=label, law=law, motor=asdict(motor), joint=asdict(joint), control=asdict(c),
        thermal=asdict(THERMAL), inverter=asdict(INVERTER), demand=asdict(cond),
        speed_gains=gain, current_pi=asdict(p), kt_nm_per_a=kt, opposing_nm=kt,
        load_change_tick=EVENT, samples=N+1, substeps=math.ceil(H/c.integration_step_s),
        iq_source="dynamic torque_request_nm/Kt replaces the zero iq_reference_a in FOCConfig",
        load_source="Zero until 0.3 s. Then one synthetic ampere equivalent, opposing sign.",
    )


def run(label, law, *, step=DT, stop=None):
    cond, motor, joint, c, g, kt, params = setup(label, law, step)
    fixed = law == "native_baseline"
    ticks = round(c.duration_s/H)
    count = ticks if stop is None else stop
    require(0 < count <= ticks, "invalid duration")
    substeps = math.ceil(H/step)
    dt = H/substeps
    kp, ki, td = g["kp_nms_per_rad"], g["ki_nm_per_rad"], g["td_s"]
    blend = -math.expm1(-H/td) if td else 0.
    x = np.array([0.]*6+[THERMAL.ambient_c]*3)
    pi = CurrentPIState()
    pending = (0., 0.)
    z = filtered = previous_angle = 0.
    rows = np.empty((count+1, len(COLUMNS)))
    for k in range(count+1):
        t = k*H
        time_state = PMSMState(x[0], x[1], x[3], x[2])
        measured = x[3] if fixed else (x[2]-previous_angle)/H
        demand = cond.speed_rad_s if not fixed else 0.
        load = kt if not fixed and k >= EVENT else 0.
        # No hidden ideal bypass after a thermal trip. Stop the run if this
        # domain is left. The delivered failures exercise electrical limits.
        require(x[6] < THERMAL.stop_winding_c and x[8] < THERMAL.stop_board_c, "thermal stop")
        if k < count:
            ip = z-kp*measured
            torque = filtered if td else ip
            iq = torque/kt
            if fixed:
                iq = c.iq_reference_a if k >= round(c.step_time_s/H) else 0.
            state = PMSMState(x[0], x[1], measured, x[2])
            fd, fq = decoupling_voltage(motor, state)
            out = current_control_step(
                params, pi, reference_d_a=0., reference_q_a=iq, measured_d_a=x[0],
                measured_q_a=x[1], period_s=H, feedforward_d_v=fd, feedforward_q_v=fq)
            new = inverse_park(out.vd_v, out.vq_v, motor.pole_pairs*x[2])
            command = (ip, torque, iq, out.reference_q_a, float(out.current_reference_limited))
            electrical = (fd, fq, out.vd_v, out.vq_v, float(out.voltage_limited), *new)
        # The endpoint has no new command. Latch the final prior command
        # for display and expose the pending voltage as native run_joint does.
        vd, vq, bus = inverter_voltage(t, x, *pending, motor, c, THERMAL, INVERTER)
        _, copper, board = losses(motor, THERMAL, x[6], x[0], x[1])
        rows[k] = (
            t, *x, joint_terms(x[2:6], joint)[3], copper, board, bus, math.hypot(vd, vq), 0.,
            demand, -load, load, measured, z, *command, pi.integral_d_v, pi.integral_q_v,
            *electrical, *pending, electromagnetic_torque(time_state, motor),
            float(k<count), vd, vq)
        if k == count:
            break
        previous_angle = x[2]
        if not fixed:
            z += H*ki*(demand-measured)
            filtered += blend*(ip-filtered)
        pi = out.next_state
        rhs = partial(coupled_rhs, motor=motor, joint=joint, thermal=THERMAL, control=c,
                      inverter=INVERTER, alpha=pending[0], beta=pending[1], load_nm=load)
        for j in range(substeps):
            x = rk4(rhs, t+j*dt, x, dt)
        pending = new
    return rows


def baseline(label):
    _, motor, joint, control, _, _, _ = setup(label, "native_baseline")
    ref = run_joint(motor, control, joint=joint, thermal=THERMAL, inverter=INVERTER)
    adapter = run(label, "native_baseline")[:, :len(JOINT_COLUMNS)]
    require(ref["columns"] == JOINT_COLUMNS and np.array_equal(adapter, ref["samples"]),
            "fixed-current disagreement with unmodified OEAL run_joint")
    return dict(rows=len(adapter), columns=len(JOINT_COLUMNS), max_abs_error=0.)
