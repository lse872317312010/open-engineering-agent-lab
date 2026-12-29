"""Synthetic cascaded speed/FOC study of Wang et al., DOI 10.3390/app15105476.

Electrical and mechanical motion use OEAL's coupled_rhs and rk4 exclusively.
Observer/gain, TD, force conversion, clock and limiter choices are experimental.
"""

import math
from dataclasses import asdict, dataclass, replace
from functools import lru_cache, partial

import numpy as np
from scipy.linalg import expm

from benchmarks.track_e import round2_diagnostics as prior
from benchmarks.track_e import wang
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.foc import FOCConfig, decoupling_voltage
from oeal.models import MotorParameters, PMSMState, electromagnetic_torque
from oeal.multiphysics import (
    JOINT_COLUMNS,
    InverterParameters,
    JointParameters,
    ThermalParameters,
    coupled_rhs,
    joint_rhs,
    rk4,
    run_joint,
)
from oeal.studies import DEFAULT, MOTOR
from oeal.transforms import inverse_park

# Earlier mainline synthetic Wang diagnostics, now with a dynamic current loop.
MOTOR_FIX = MotorParameters(**(MOTOR | wang.PHASE))
JOINT = JointParameters(ratio=wang.N)
THERMAL = ThermalParameters()
INVERTER = InverterParameters()
DEFAULT_C = FOCConfig(**DEFAULT)
CONTROL = replace(DEFAULT_C, duration_s=.30, iq_reference_a=0.)
B0, KP, KI = prior.B0, prior.KP, prior.KI
BETA = tuple(prior.BETA.tolist())
MU, DAMP = .1, 2.  # Round 2 lumped coefficients, dimensionless and s^-1
TD = BETA[0]/3  # repeated root of the synthetic observer defines the TD rate
KT = 1.5*MOTOR_FIX.pole_pairs*MOTOR_FIX.flux_linkage_wb
H, TS, DT = wang.PERIOD, CONTROL.control_period_s, prior.DT
FRAME = round(H/TS)
FIRST_READ = math.ceil(wang.LINK_S/TS)
TICKS = round(CONTROL.duration_s/TS)
START = round(CONTROL.step_time_s/TS)
LOAD_TICK = round(.15/TS)
LOAD = .1  # N m, positive opposing torque at reducer output
RATED = wang.RATED_RPM*math.tau/60
INNER = JOINT_COLUMNS[:10]+(
    " iq_ref_a te_actual_nm load_nm held_alpha_v held_beta_v current_limited voltage_limited"
).split()
OUTER = (
    "time_s capture_s arrival_s command_rad_s ref_rad_s ref_accel_rad_s2 motor_code_rad "
    "output_code_rad residual_rad residual_speed_rad_s residual_accel_rad_s2 secant_rad_s "
    "motor_actual_rad_s speed_feedback_rad_s error_rad_s integral_rad pi_rad_s2 "
    "requested_nm accepted_nm enabled"
).split()
ADRC = (
    "z1_rad z2_rad_s z3_rad_s2 innovation_rad f_rad_s2 residual_oracle_rad_s2 "
    "fn_feedback_rad_s2 observer_feed_rad_s2"
).split()


@dataclass(frozen=True)
class Law:
    feed: str
    feedforward: int
    innovation: int = 1


LAWS = {
    "pi": Law("bypass", 0),
    "oracle": Law("oracle", -1),
    "printed": Law("estimate", -1),
    "feed": Law("vibration", -1),
    "fig6": Law("vibration", -1, -1),
    "compatible": Law("vibration", 1),
}
CASES = {f"{k}_100": (k, 100) for k in LAWS} | {
    "pi_1500": ("pi", 1500), "compatible_1500": ("compatible", 1500),
    "printed_1500": ("printed", 1500),
}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def peak(a):
    return float(np.max(np.abs(a)))


def phase(tick):
    return tick*TS


def actuator(x):
    return PMSMState(x[0], x[1], x[3], x[2])


def torque(x):
    return electromagnetic_torque(actuator(x), MOTOR_FIX)


class CurrentLoop:
    """One native run_joint current tick, with an externally supplied q request."""

    def __init__(self, c=CONTROL):
        self.c = c
        m, bw = MOTOR_FIX, c.bandwidth_per_s
        require(c.delay_samples == 1 and c.id_reference_a == 0 and INVERTER.ripple_fraction == 0,
                "fixed bus, one tick hold and zero d reference required")
        ki = m.stator_resistance_ohm*bw
        self.gains = CurrentPIParameters(m.d_inductance_h*bw, ki, m.q_inductance_h*bw, ki,
                                         c.vdc_v/math.sqrt(3), c.current_limit_a,
                                         c.tracking_rate_per_s)
        self.pi = CurrentPIState()
        self.x = np.asarray([0.]*6+[THERMAL.ambient_c]*3)
        self.held = (0., 0.)

    def step(self, tick, request_a, load):
        c, x = self.c, self.x
        require(x[6] < THERMAL.stop_winding_c and x[8] < THERMAL.stop_board_c,
                "fixture outside thermal envelope")
        fd, fq = decoupling_voltage(MOTOR_FIX, actuator(x))
        cmd = current_control_step(
            self.gains, self.pi, measured_d_a=x[0], measured_q_a=x[1],
            reference_d_a=0., reference_q_a=request_a, period_s=c.control_period_s,
            feedforward_d_v=fd, feedforward_q_v=fq,
        )
        t = tick*c.control_period_s
        row = [t, *x, cmd.reference_q_a, torque(x), load, *self.held,
               float(cmd.current_reference_limited), float(cmd.voltage_limited)]
        rhs = partial(coupled_rhs, motor=MOTOR_FIX, joint=JOINT, thermal=THERMAL,
                      control=c, inverter=INVERTER, alpha=self.held[0], beta=self.held[1],
                      load_nm=load)
        self.pi = cmd.next_state
        self.held = inverse_park(cmd.vd_v, cmd.vq_v, MOTOR_FIX.pole_pairs*x[2])
        count = math.ceil(c.control_period_s/c.integration_step_s)
        h = c.control_period_s/count
        for j in range(count):
            self.x = rk4(rhs, t+j*h, self.x, h)
        return row, cmd


def direct_check():
    """No outer controller. Compare against public OEAL for its entire 30 ms fixture."""
    ref = run_joint(MOTOR_FIX, DEFAULT_C, JOINT, THERMAL, INVERTER)["samples"]
    loop = CurrentLoop(DEFAULT_C)
    state = [loop.x]
    for k in range(len(ref)-1):
        loop.step(k, DEFAULT_C.iq_reference_a if k >= START else 0., 0.)
        state.append(loop.x)
    np.testing.assert_array_equal(state, ref[:, 1:10])
    return dict(rows=len(state), max_abs=peak(np.asarray(state)-ref[:, 1:10]))


@dataclass(frozen=True)
class Packet:
    stamp: float
    motor: float
    output: float
    e: float
    velocity: float
    accel: float
    secant: float
    f: float
    oracle: float


def capture(tick, x, load, prev):
    m, o = (round(x[i]/wang.PITCH)*wang.PITCH for i in (2, 4))
    e = m-wang.N*o
    v = (e-prev.e)/H
    a = (v-prev.velocity)/H
    f = MU*a+DAMP*v
    # Only the oracle branch consumes this instantaneous plant decomposition.
    te = torque(x)
    acceleration = joint_rhs(x[2:6], MOTOR_FIX, JOINT, te, load)[1]
    oracle = acceleration-B0*te-f
    return Packet(phase(tick), m, o, e, v, a, (m-prev.motor)/H, f, oracle)


def request(law, y, packet):
    """Pre-update speed PI, Eq. 35 or the explicit sign-alternative comparison."""
    w, a, z1, z2, z3, integral = y
    feedback = packet.secant if law.feed == "bypass" else z2
    error = w-feedback
    pi = KP*error+KI*integral
    fn = packet.oracle if law.feed == "oracle" else z3
    drive = pi+law.feedforward*(a-fn-packet.f)
    if law.feedforward < 0:
        _, original, _ = wang.printed_adrc(
            [z1, z2, z3], theta=packet.motor, omega_ref=w, accel_ref=a,
            integral=integral, f=packet.f, fn=fn, beta=BETA, kps=KP, kis=KI, b0=B0,
        )
        require(abs(original-drive/B0) < 1e-11, "Eq. 35 mismatch")
    return drive/B0, feedback, error, pi, fn


def regulator_rhs(t, y, *, law, target, packet, drive, enable):
    """Held packet, accepted torque command and target for the entire 1 ms frame."""
    w, a, z1, z2, z3, _ = y
    jerk = TD**2*(target-w)-2*TD*a
    if law.feed == "bypass":
        return np.array([a, jerk, 0., 0., 0., enable*(w-packet.secant)])
    p = law.innovation*(z1-packet.motor)
    extra = {"oracle": packet.oracle, "estimate": z3, "vibration": packet.f}[law.feed]
    return np.array([a, jerk, z2-BETA[0]*p, z3+extra+drive-BETA[1]*p,
                     -BETA[2]*p, enable*(w-z2)])


@lru_cache
def transition(law, enable):
    """Independent ZOH matrix exponential of the conditional linear controller only."""
    # Coordinates (w, a, z1, z2, z3, I, target, theta, drive+known, secant).
    a = np.zeros((10, 10))
    a[0, 1] = 1.
    a[1, [0, 1, 6]] = [-TD**2, -2*TD, TD**2]
    a[5, 0] = enable
    if law.feed == "bypass":
        a[5, 9] = -enable
    else:
        signed = law.innovation*np.array(BETA)
        a[2:5, 2], a[2:5, 7] = -signed, signed
        a[2, 3], a[3, 4], a[3, 8] = 1., (2. if law.feed == "estimate" else 1.), 1.
        a[5, 3] = -enable
    return expm(H*a)[:6]


def update(y, law, target, packet, drive, enable):
    args = dict(law=law, target=target, packet=packet, drive=drive, enable=enable)
    rhs = partial(regulator_rhs, **args)
    new = y
    for j in range(round(H/DT)):
        new = rk4(rhs, packet.stamp+FIRST_READ*TS+j*DT, new, DT)
    known = packet.oracle if law.feed == "oracle" else packet.f if law.feed == "vibration" else 0.
    ref = transition(law, enable) @ np.array([*y, target, packet.motor, drive+known, packet.secant])
    return new, np.abs(new-ref)


def settings():
    return dict(
        motor=asdict(MOTOR_FIX), joint=asdict(JOINT), thermal=asdict(THERMAL),
        inverter=asdict(INVERTER), current=asdict(CONTROL),
        initial_state=[0.]*6+[THERMAL.ambient_c]*3, initial_controller=[0.]*6,
        prior_synthetic=dict(kp=KP, ki=KI, beta=list(BETA), b0=B0,
                             km=MU, kc_per_s=DAMP, td_per_s=TD),
        encoder_period_s=H, transport_s=wang.LINK_S, bits=wang.BITS, outer_rk4_s=DT,
        input_step_s=phase(START), load_step_s=phase(LOAD_TICK), output_load_nm=LOAD,
        first_read_s=phase(FIRST_READ), nominal_q_torque_nm_per_a=KT,
        observer_error_guard_rad_s=RATED,
        laws={k:asdict(v) for k, v in LAWS.items()},
    )


def simulate(law_name, rpm, *, control=CONTROL):
    require(law_name in LAWS and rpm in (100, wang.RATED_RPM), "unknown condition")
    require(control.control_period_s == TS and FRAME*TS == H and round(H/DT)*DT == H
            and phase(FIRST_READ-1) < wang.LINK_S <= phase(FIRST_READ)
            and START % FRAME == 0 and LOAD_TICK % FRAME == 0, "clock grid changed")
    law = LAWS[law_name]
    loop = CurrentLoop(control)
    y = np.zeros(6)
    packet = Packet(-H, *([0.]*8))
    q = 0.
    output, current = [], []
    zoh_error = np.zeros(6)
    status = "completed"
    count = round(control.duration_s/TS)
    for tick in range(count):
        load = LOAD if tick >= LOAD_TICK else 0.
        if tick % FRAME == 0:
            packet = capture(tick, loop.x, load, packet)
        ready = tick % FRAME == FIRST_READ
        if ready:
            target = rpm*math.tau/60 if tick >= START else 0.
            nm, feedback, error, pi, fn = request(law, y, packet)
            q = nm/KT
        # The native loop uses exactly this request until the next publication.
        row, cmd = loop.step(tick, q, load)
        current.append(row)
        if not ready:
            continue
        accepted = KT*cmd.reference_q_a
        enable = float(not (cmd.current_reference_limited and error*(nm-accepted) > 0))
        w, a, z1, z2, z3, integral = y
        data = [
            phase(tick), packet.stamp, packet.stamp+wang.LINK_S, target, w, a,
            packet.motor, packet.output, packet.e, packet.velocity, packet.accel, packet.secant,
            row[4], feedback, error, integral, pi, nm, accepted, enable,
        ]
        if law.feed != "bypass":
            feed = {"oracle":packet.oracle, "estimate":z3, "vibration":packet.f}[law.feed]
            data.extend([z1, z2, z3, law.innovation*(z1-packet.motor), packet.f, packet.oracle,
                         fn, feed])
        output.append(data)
        # Fixed diagnostic boundary on the estimate. The last row records the first crossing.
        if law.feed != "bypass" and abs(z2-row[4]) > RATED:
            status = "observer_guard"
            break
        if tick+FRAME < count:
            y, defect = update(y, law, target, packet, B0*accepted, enable)
            zoh_error = np.maximum(zoh_error, defect)
    return dict(law=law_name, rpm=rpm, status=status, outer=np.array(output),
                inner=np.array(current), zoh_error=zoh_error, terminal=loop.x.copy())
