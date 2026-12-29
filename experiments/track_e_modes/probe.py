"""Six interventions on the E joint. No new plant or numerical integrator."""
from functools import partial

import numpy as np

from experiments.track_e_joint import drive as d
from experiments.track_e_joint import metrics, reference
from experiments.track_e_joint.drive import KT, READ, STRIDE, TS, H, N, require
from oeal.current_control import CurrentPIState, current_control_step
from oeal.foc import decoupling_voltage
from oeal.models import PMSMState, electromagnetic_torque
from oeal.multiphysics import coupled_rhs, joint_terms, rk4
from oeal.transforms import inverse_park

from . import linear

TARGETS = dict(pi_ipf=("ipf", "pi"), pi_dob=("dob", "pi"),
               pi_alt=("w29_alt", "pi"), eso_alt=("w29_alt", "w_sense"))
NEW = (*TARGETS, "w_sense", "w_sign")


def design():
    targets = {}
    for key, (target, sensor) in TARGETS.items():
        s = linear.model(target)
        require(linear.radius(s[0]) < 1, "unstable tracking target")
        f = linear.crossings(s, derivative=True)[0]
        gains = linear.tune(f, sensor)
        ctrl = linear.model(sensor, gains)
        require(linear.radius(ctrl[0]) < 1 and abs(linear.crossings(ctrl)[0]-f) < 1e-8,
                "not the first stable half-power crossing")
        targets[key] = dict(law=sensor, gains=list(gains), target=target, first_hz=f)
    for key in ("w_sense", "w_sign"):
        targets[key] = dict(law=key, gains=None, target=None, first_hz=None)
    return targets


def header(law):
    return d.OUTER if law == "pi" else d.columns("w29")


def branch(law, gains, start, end, load, state):
    """The old host fixes its outer controller. Replace only the sampled dispatch."""
    cfg, pi = d.hardware(d.CASES["nominal"])
    plant = partial(coupled_rhs, motor=d.MOTOR, joint=d.JOINT, thermal=d.host.THERMAL,
                    control=cfg, inverter=d.host.INVERTER)
    x, z, v, prev, memory, request = state
    inner, outer = [], []
    for frame in range(start, end):
        packet = d.capture(x, prev)
        prev = packet
        for tick in range(STRIDE):
            t = (STRIDE*frame+tick)*TS
            if tick == READ:
                ref = d.reference(frame)
                request, updated = linear.request(law, memory, ref, packet, gains)
                require(abs(request) <= KT*15, "unexpected torque clip")
                sense, extra = packet.speed, []
                if law != "pi":
                    sense = memory[2]
                    extra = [*memory[1:], .1*packet.accel+2*packet.rate]
                    require(abs(sense-x[3]) <= d.GUARD, "observer guard")
                outer.append([t, frame*H, *ref, *packet, sense, memory[0], request, request,
                              1., *extra])
                memory = updated
            require(x[6] < d.host.THERMAL.stop_winding_c and
                    x[8] < d.host.THERMAL.stop_board_c, "thermal stop")
            m = PMSMState(x[0], x[1], x[3], x[2])
            fd, fq = decoupling_voltage(d.MOTOR, m)
            cmd = current_control_step(
                pi, z, reference_d_a=0., reference_q_a=request/KT, measured_d_a=x[0],
                measured_q_a=x[1], period_s=TS, feedforward_d_v=fd, feedforward_q_v=fq)
            shaft = joint_terms(x[2:6], d.JOINT)[3]
            inner.append([t, *x, shaft, N*load, electromagnetic_torque(m, d.MOTOR),
                          request/KT, cmd.reference_q_a, cmd.vd_v, cmd.vq_v, *v,
                          z.integral_d_v, z.integral_q_v, cmd.current_reference_limited,
                          cmd.voltage_limited])
            z = cmd.next_state
            rhs = partial(plant, alpha=v[0], beta=v[1], load_nm=N*load)
            v = inverse_park(cmd.vd_v, cmd.vq_v, d.MOTOR.pole_pairs*x[2])
            x = rk4(rhs, t, x, TS)
    return np.asarray(inner), np.asarray(outer), (x, z, v, prev, memory, request)


def simulate(cfg):
    law, gains = cfg["law"], cfg["gains"]
    initial = (np.array([0.]*6+[25.]*3), CurrentPIState(), (0., 0.), d.ZERO,
               np.zeros(1 if law == "pi" else 4), 0.)
    run = partial(branch, law, gains)
    pre, y0, checkpoint = run(0, d.ON, 0., initial)
    mid, y1, loaded = run(d.ON, d.OFF, d.LOAD, checkpoint)
    end, y2, final = run(d.OFF, d.FRAMES, 0., loaded)
    alt, ya, other = run(d.ON, d.OFF, 0., checkpoint)
    return (np.vstack((pre, mid, end)), np.vstack((y0, y1, y2)), final[0],
            alt, ya, other[0])


def verify(cfg, x, y, terminal, *, loaded):
    """Independent identities at actual acquisition and dispatch epochs."""
    law = cfg["law"]
    n = d.FRAMES if loaded else d.OFF
    require(x.shape == (n*STRIDE, len(d.INNER)) and y.shape == (n, len(header(law)))
            and terminal.shape == (9,) and np.isfinite(terminal).all(), "invalid probe size")
    check = reference.check
    check(x[:, 0], np.arange(len(x))*TS, "clock", 0)
    check(x[0, 1:10], [0.]*6+[25.]*3, "start", 0)
    check(y[:, 0], x[READ::STRIDE, 0], "dispatch", 0)
    check(y[:, 1], x[::STRIDE, 0], "capture")
    check(y[:, 2:5], np.column_stack(reference.schedule(y[:, 1])), "reference")
    expected = np.zeros(len(x))
    if loaded:
        expected[10000:16000] = 12.15
    check(x[:, 11], expected, "load")
    enc = np.rint(x[::20, 3:6:2]/d.wang.PITCH)*d.wang.PITCH
    check(y[:, 5:7], enc, "angle", 0)
    check(y[:, 7], np.diff(enc[:, 0], prepend=0.)/.001, "secant")
    twist = enc[:, 0]-81*enc[:, 1]
    rate = np.diff(twist, prepend=0.)/.001
    check(y[:, 8:11], np.column_stack([twist, rate, np.diff(rate, prepend=0.)/.001]), "twist")
    check(y[:, 11], x[::20, 12], "torque")
    check(x[:, 13], np.r_[0., np.repeat(y[:, 14]/.315, 20)[:-1]], "hold")
    check(y[:, 15], .315*x[1::20, 14], "applied request")
    check(y[:, 16], 1., "unclipped")
    check(x[:, -2:], 0., "unexpected saturation")
    signals = dict(zip(d.INNER, x.T, strict=True))
    states = np.vstack((x[:, 1:10], terminal))
    checks = (reference.actuator(signals, d.CASES["nominal"])
              | reference.mechanics(states, signals) | reference.electrical(states, signals))
    kp, ki = cfg["gains"] or (20*.00203, 100*.00203)
    check(y[:, 12], y[:, 7 if law == "pi" else 18], "feedback")
    error = y[:, 3]-y[:, 12]
    check(y[:, 13], np.r_[0., (y[:, 13]+.001*ki*error)[:-1]], "integrator")
    feed = -.00203*(y[:, 19]+y[:, 4]) if law == "w_sign" else 0.
    checks["request_nm"] = check(y[:, 14], kp*error+y[:, 13]+feed, "compensation")
    if law != "pi":
        check(y[:, 20], .1*y[:, 10]+2*y[:, 9], "vibration channel")
        beta = np.array([180., 10800., 216000.])
        a = np.diag([1., 1.], 1)
        a[:, 0] = -beta
        force = np.outer(y[:, 5], beta)
        force[:, 1] += y[:, 15]/.00203
        checks.update(reference.observer(a, y[:, 17:20], force))
    return checks


def inspect(cfg, raw):
    x, y, terminal, alt, ya, other = raw
    cut = d.ON*STRIDE
    unloaded, off = np.vstack((x[:cut], alt)), np.vstack((y[:d.ON], ya))
    stored = verify(cfg, x, y, terminal, loaded=True)
    counter = verify(cfg, unloaded, off, other, loaded=False)
    effect = metrics.pairs("nominal", "pi", x[:len(unloaded)], unloaded)
    effect.pop("unloaded_control")
    return dict(loaded_check=stored, unloaded_check=counter, effect=effect,
                **metrics.summarize("nominal", cfg["law"], x, y, "completed"))
