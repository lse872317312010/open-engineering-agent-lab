"""Matched synthetic outer loops. Only OEAL advances the joint, inverter, FOC and heat."""
import math
from dataclasses import asdict, dataclass, replace
from functools import partial
from typing import NamedTuple

import numpy as np

from benchmarks.track_e import kahsay, liu, wang, zhang
from benchmarks.track_e import round2_diagnostics as prior
from benchmarks.track_e.swarm.kahsay.closed import kahsay_loop as host
from oeal.current_control import CurrentPIState, current_control_step
from oeal.foc import decoupling_voltage
from oeal.models import PMSMState, electromagnetic_torque
from oeal.multiphysics import coupled_rhs, joint_terms, rk4, run_joint
from oeal.trajectories import joint_reference
from oeal.transforms import inverse_park

N, H, TS = wang.N, wang.PERIOD, host.CONFIG.control_period_s
STRIDE, READ = round(H/TS), math.ceil(wang.LINK_S/TS)
FRAMES, START, RAMP, ON, OFF = 1200, 20, 150, 500, 800
SPEED, LOAD = 10., .15
OMEGA = host.OMEGA
MOTOR, BASE, _, _ = host.hardware(host.Case())
JM, JL, K = MOTOR.inertia_kg_m2, BASE.load_inertia_kg_m2, BASE.stiffness_nm_per_rad
JOINT = replace(BASE, ratio=N, load_inertia_kg_m2=JL*N*N, stiffness_nm_per_rad=K*N*N)
KT = electromagnetic_torque(PMSMState(iq_a=1.), MOTOR)
GUARD = wang.RATED_RPM*math.tau/60
IP = {law: zhang.design(JL/JM, .95, math.sqrt(K/JL), JM, law == "ipf")
      for law in ("ip", "ipf")}
# The common command and measurement clocks are research choices, not author settings.
PAPERS = {"zhang": ("pi", "ip", "ipf"), "liu": ("position_pi", "cta", "modified"),
          "wang": ("pi", "wpi", "w29", "w29_alt"), "kahsay": ("pi", "dob")}
PROBES = {"zhang": (), "liu": ("standard", "reference_iq"),
          "wang": ("w28", "w29_split", "wfig6"), "kahsay": ("drawn",)}
BASELINES = {"zhang": "ip", "liu": "position_pi", "wang": "wpi", "kahsay": "pi"}


@dataclass(frozen=True)
class Condition:
    amps: float = 15.
    bus: float = 48.
    load: float = LOAD
    antiwindup: bool = True


CASES = {"nominal": Condition(), "unloaded": Condition(load=0.),
         "limited": Condition(.75), "windup": Condition(.75, antiwindup=False),
         "overload": Condition(.30), "low_bus": Condition(bus=3.)}


def plan(papers):
    return sorted({(case, law) for p in papers for case in CASES for law in
                   PAPERS[p]+(PROBES[p] if case == "nominal" else ())})


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def hardware(c, dt=TS):
    _, _, control, pi = host.hardware(host.Case(current_limit_a=c.amps, bus_v=c.bus),
                                      duration=FRAMES*H, h=dt)
    require((H, TS, READ, STRIDE, N, OMEGA, host.TORQUE, control.delay_samples) ==
            (.001, 50e-6, 1, 20, 81, 100., 1., 1) and H == 2*host.SPEED_DT
            and MOTOR.viscous_friction_nms == 0 and H == 2*prior.DT, "fixture drift")
    return control, pi


def settings():
    return dict(motor=asdict(MOTOR), joint=asdict(JOINT), thermal=asdict(host.THERMAL),
                inverter=asdict(host.INVERTER), kt_nm_per_a=KT, speed_rad_s=SPEED,
                reflected=dict(jm_kg_m2=JM, jl_kg_m2=JL, stiffness_nm_per_rad=K),
                outer_s=H, bits=wang.BITS, transport_s=wang.LINK_S, read_tick=READ,
                frames=FRAMES, start=START, ramp=RAMP, load_on=ON, load_off=OFF,
                guard_rad_s=GUARD, q_input="dynamic outer request / Kt",
                cases={k: asdict(c) | dict(foc=asdict(hardware(c)[0]), pi=asdict(hardware(c)[1]))
                       for k, c in CASES.items()}, zhang=IP, kahsay_f7=kahsay.F7,
                bases=[OMEGA, host.TORQUE], dob_corrections=kahsay.corrections(),
                wang=dict(kp=prior.KP, ki=prior.KI, b0=1/JM, beta=prior.BETA.tolist(),
                          synthetic_mu=.1, synthetic_c_per_s=2.),
                liu=dict(alpha=liu.ALPHA, beta=liu.BETA, obs=liu.OBS, L=liu.L, B=liu.B),
                position_gain_per_s=prior.KP)


def reference(frame):
    """Half-cosine speed, exact integral and derivative. All in motor SI."""
    t = max(0, frame-START)*H
    duration = RAMP*H
    if frame >= START+RAMP:
        return SPEED*(t-duration/2), SPEED, 0.
    rate = math.pi/duration
    speed = joint_reference(t, 0., dict(position_start_s=0., position_step_rad=SPEED,
                                        position_cycle_period_s=2*duration))
    return SPEED/2*(t-math.sin(rate*t)/rate), speed, SPEED/2*rate*math.sin(rate*t)


class Packet(NamedTuple):
    theta: float
    output: float
    speed: float
    twist: float
    rate: float
    accel: float
    torque: float


ZERO = Packet(*([0.]*7))
INNER = ("time_s id_a iq_a motor_rad motor_rad_s output_rad output_rad_s winding_c case_c "
         "board_c shaft_nm load_nm electromagnetic_nm request_a reference_a vd_v vq_v "
         "held_alpha_v held_beta_v integral_d_v integral_q_v current_limited voltage_limited"
         ).split()
OUTER = ("time_s capture_s ref_rad ref_rad_s ref_rad_s2 motor_code_rad output_code_rad "
         "measured_rad_s twist_rad twist_rad_s twist_rad_s2 measured_nm feedback_rad_s "
         "integral_nm request_nm accepted_nm enabled").split()


def columns(law):
    if law in ("dob", "drawn"):
        return OUTER+["speed_hat_rad_s", "shaft_hat_nm", "rate_term_nm"]
    if law in ("standard", "modified", "reference_iq"):
        return OUTER+["speed_hat_rad_s", "rho_hat_rad_s2"]
    if law.startswith("w") and law != "wpi":
        return OUTER+["z1_rad", "z2_rad_s", "z3_rad_s2", "f_rad_s2"]
    return OUTER+(["filtered_nm"] if law == "ipf" else [])


def capture(x, last):
    theta, out = (round(float(x[j])/wang.PITCH)*wang.PITCH for j in (2, 4))
    twist = theta-N*out
    rate = (twist-last.twist)/H
    return Packet(theta, out, (theta-last.theta)/H, twist, rate, (rate-last.rate)/H,
                  KT*float(x[1]))


def control(law, y, ref, p, aw):
    """One packet. y = integral contribution in Nm, then up to three branch states."""
    i, a, b, d = map(float, y)
    angle, speed, accel = ref
    sensed = p.speed
    err = speed-sensed
    extra = []
    z = y[1:].copy()
    if law in IP:
        g = IP[law]
        raw = i-g["kp_nms_per_rad"]*sensed
        request = raw
        if law == "ipf":
            request = a
            z[0] += -math.expm1(-H/g["td_s"])*(raw-a)
            extra = [a]
        delta = H*g["ki_nm_per_rad"]*err
    elif law in ("pi", "position_pi", "dob", "drawn"):
        kp, ki, k1, k4 = kahsay.F7
        if law == "position_pi":
            err += prior.KP*(angle-p.theta)
        request = kp*err/OMEGA+i
        delta = H*ki*err/OMEGA
        if law in ("dob", "drawn"):
            request -= k1*b+k4*d
            extra = [a*OMEGA, b, k4*d]
            for j in range(2):
                z = host.advance_observer(j*host.SPEED_DT, z, sensed, p.torque,
                                          printed=law == "drawn")
    elif law in (*liu.OBS, "reference_iq"):
        mode = "modified" if law == "reference_iq" else law
        # Exact acceleration-port conversion for a frictionless motor. Shaft is unknown.
        iq = (p.torque/JM+liu.BETA*sensed)/liu.ALPHA
        state = PMSMState(0., iq, sensed, p.theta)
        q, (dz, dh, dr) = liu.control(state, ref, (i/JM, a, b), mode, law == "reference_iq")
        request = JM*(liu.ALPHA*q-liu.BETA*sensed)
        delta = H*JM*dz
        if mode != "cta":
            extra = [a, b]
            z[:2] += H*np.array([dh, dr])
    elif law == "wpi":
        request = JM*prior.KP*err+i
        delta = JM*H*prior.KI*err
    else:
        require(law in ("w29", "w29_alt", "w28", "w29_split", "wfig6"), "unknown law")
        sensed = b
        f = .1*p.accel+2*p.rate
        extra = [a, b, d, f]
        # Eq.29 no extra feed estimates total disturbance. Eq.35 with fn_hat=z3-f.
        fn = d-f if law in ("w29", "w29_alt") else d
        _, request, error = wang.printed_adrc(
            z, theta=p.theta, omega_ref=speed, accel_ref=accel, integral=i/(JM*prior.KI),
            f=f, fn=fn, beta=prior.BETA, kps=prior.KP, kis=prior.KI, b0=1/JM)
        if law == "w29_alt":
            request = JM*(prior.KP*error+accel-d)+i
        delta = JM*H*prior.KI*error
    accepted = min(max(request, -KT*aw.amps), KT*aw.amps)
    enabled = not (aw.antiwindup and (request-accepted)*delta > 0)
    if law.startswith("w") and law != "wpi":
        def eso(_, v):
            feed = v[2] if law == "w28" else f if law == "wfig6" else 0.
            innovation = p.theta-v[0] if law == "wfig6" else v[0]-p.theta
            return np.array([v[1], v[2]+feed+accepted/JM, 0.])-prior.BETA*innovation

        for j in range(2):
            z = rk4(eso, j*prior.DT, z, prior.DT)
    return (sensed, i, request, accepted, float(enabled), *extra), np.r_[i+enabled*delta, z]


def run(case, law, *, frames=FRAMES, dt=TS, fixed=False):
    """Inner rows are pre-step states. Terminal is stored separately without an extra command."""
    cond = CASES[case]
    c, gains = hardware(cond, dt)
    count = frames*STRIDE
    require(0 < frames <= FRAMES and count == int(count), "bad horizon")
    plant = partial(coupled_rhs, motor=MOTOR, joint=JOINT, thermal=host.THERMAL,
                    control=c, inverter=host.INVERTER)
    x = np.array([0.]*6+[host.THERMAL.ambient_c]*3)
    pi, held, y, p = CurrentPIState(), (0., 0.), np.zeros(4), ZERO
    step = math.ceil(TS/dt)
    inner, outer = np.empty((count, len(INNER))), []
    request = 0.
    status = "completed"
    for k in range(count):
        t = k*TS
        frame, phase = divmod(k, STRIDE)
        load = N*cond.load if fixed or ON <= frame < OFF else 0.
        if fixed:
            request = 5. if frame >= 5 else 0.
        elif not phase:
            p = capture(x, p)
        elif phase == READ:
            ref = reference(frame)
            data, y = control(law, y, ref, p, cond)
            request = data[2]/KT
            outer.append([t, frame*H, *ref, *p, *data])
            if law.startswith("w") and law != "wpi" and abs(data[0]-x[3]) > GUARD:
                status = "observer_guard"
        require(x[6] < host.THERMAL.stop_winding_c and x[8] < host.THERMAL.stop_board_c,
                "outside thermal envelope")
        state = PMSMState(x[0], x[1], x[3], x[2])
        fd, fq = decoupling_voltage(MOTOR, state)
        cmd = current_control_step(
            gains, pi, reference_d_a=0., reference_q_a=request, measured_d_a=x[0],
            measured_q_a=x[1], period_s=TS, feedforward_d_v=fd, feedforward_q_v=fq)
        shaft = joint_terms(x[2:6], JOINT)[3]
        inner[k] = [t, *x, shaft, load, electromagnetic_torque(state, MOTOR), request,
                    cmd.reference_q_a, cmd.vd_v, cmd.vq_v, *held, pi.integral_d_v,
                    pi.integral_q_v, cmd.current_reference_limited, cmd.voltage_limited]
        pi = cmd.next_state
        rhs = partial(plant, alpha=held[0], beta=held[1], load_nm=load)
        held = inverse_park(cmd.vd_v, cmd.vq_v, MOTOR.pole_pairs*x[2])
        for j in range(step):
            x = rk4(rhs, t+j*(TS/step), x, TS/step)
        if status != "completed":
            break
    return inner[:k+1], np.asarray(outer), x, status


def native_check():
    c, _ = hardware(CASES["nominal"])
    c = replace(c, duration_s=.015, step_time_s=.005, iq_reference_a=5.)
    expected = run_joint(MOTOR, c, JOINT, host.THERMAL, host.INVERTER, load_nm=N*LOAD)
    rows, _, terminal, _ = run("nominal", "pi", frames=15, fixed=True)
    actual = np.vstack((rows[:, 1:10], terminal))
    np.testing.assert_array_equal(expected["samples"][:, 1:10], actual)
    return dict(states=9, samples=len(actual), max_abs=0.)
