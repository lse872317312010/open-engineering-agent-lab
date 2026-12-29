"""Matched finite electrical trials. Offline only. No callback or model registration."""

import math
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from benchmarks.paper_replay_evidence import archive_stream, digest, publish
from oeal.current_control import (
    CurrentPIParameters,
    CurrentPIState,
    current_control_step,
    radial_limit,
)
from oeal.models import PMSMState, electromagnetic_torque

BASE = "f84cd00b226294a5c8d50afad767a129e7cb7adf"
STAGES = (0.20, 1.12, 0.42, 0.72, 0.20)
WIDTH = 64
N = WIDTH * len(STAGES)
SCENES = ("clean", "noise", "stress")
COLS = (
    "time_s omega_rad_s demand_d_a demand_q_a ref_d_a ref_q_a id_a iq_a adc_d_a adc_q_a "
    "issued_d_v issued_q_v latched_d_v latched_q_v pulse_d_v pulse_q_v cap_v "
    "actuator_d_v actuator_q_v terminal_d_v terminal_q_v end_d_a end_q_a exact_d_a exact_q_a "
    "torque_nm current_limited voltage_limited tripped"
)
HOW = (
    "kT start truth, ADC and reference. Issued in command coordinates, latch and terminal "
    "in local start dq. Terminal for PWM is the mean in the start basis. End and exact at "
    "(k+1)T. Torque at start. Flags cover reference, external voltage cap, stop at tick end."
)


@dataclass(frozen=True)
class Bench:
    period_s: float
    bus_v: float
    ref_a: float
    stop_a: float
    base_lq_h: float
    axis_d: float = 0.0

    def __post_init__(self):
        if not (0 < self.ref_a < self.stop_a and -1 < self.axis_d <= 0):
            raise ValueError("reference range")
        if (
            min(self.period_s, self.bus_v, self.base_lq_h) <= 0
            or not np.isfinite(list(asdict(self).values())).all()
        ):
            raise ValueError("invalid bench")


def challenge(b, scene):
    if scene not in SCENES:
        raise ValueError("unknown challenge")
    axis = np.array([b.axis_d, math.sqrt(1 - b.axis_d**2)])
    demand = b.ref_a * np.repeat(STAGES, WIDTH)[:, None] * axis
    target = np.array([radial_limit(*r, b.ref_a) for r in demand])
    noise = np.zeros((N + 1, 2))
    if scene != "clean":
        noise = (
            0.002
            * b.ref_a
            * np.random.Generator(np.random.PCG64(72903)).uniform(-1, 1, noise.shape)
        )
    cap = np.full(N, b.bus_v / math.sqrt(3))
    pulse = np.zeros((N, 2))
    if scene == "stress":
        cap[96:112] *= 0.72
        pulse[132:148] = 0.03 * b.ref_a * b.base_lq_h / b.period_s * np.array([0.6, -0.8])
    return demand, target, noise, cap, pulse


def trial(k, b, scene_data, motor, w, x, issued, latch, actuator, terminal, end, exact, stop):
    demand, target, noise, limit, pulse = scene_data
    return [
        k * b.period_s,
        w,
        *demand[k],
        *target[k],
        *x,
        *(x + noise[k]),
        *issued,
        *latch,
        *pulse[k],
        limit[k],
        *actuator,
        *terminal,
        *end,
        *exact,
        electromagnetic_torque(PMSMState(*x), motor),
        int(np.linalg.norm(demand[k]) > b.ref_a),
        int(np.linalg.norm(latch + pulse[k]) > limit[k] + 1e-10),
        int(stop),
    ]


def score(root, streams, name, b, scene, rows, status):
    a = np.asarray(rows)
    complete = status == "complete"
    if (
        not len(a)
        or len(a) > N
        or (complete and len(a) != N)
        or bool(a[-1, -1]) == complete
        or np.any(a[:-1, -1])
        or not np.isfinite(a).all()
    ):
        raise ValueError("missing or inconsistent stop")
    if np.max(np.linalg.norm(a[:, 17:19], axis=1) - a[:, 16]) > 1e-8:
        raise ValueError("actuator over limit")
    streams[name] = archive_stream(root, name, COLS, rows, HOW)
    info = dict(
        scene=scene,
        status=status,
        ticks=len(rows),
        speed_rad_s=rows[0][1],
        max_flow_error_a=float(max(np.linalg.norm(a[:, 21:23] - a[:, 23:25], axis=1))),
        peak_endpoint_a=float(max(np.linalg.norm(a[:, 21:23], axis=1))),
        capped_ticks=int(sum(a[:, -2])),
        reference_capped_ticks=int(sum(a[:, -3])),
    )
    if complete:
        e = np.linalg.norm(a[:, 6:8] - a[:, 4:6], axis=1)
        info.update(
            rms_a=float(np.sqrt(np.mean(e**2))),
            iae_as=float(e.sum() * b.period_s),
            final16_rms_a=float(np.sqrt(np.mean(e[-16:] ** 2))),
            peak_after_pulse_a=float(max(e[148:192])),
            torque_range_nm=[float(min(a[:, 25])), float(max(a[:, 25]))],
        )
    return info


def flux_voltage(params, x, w):
    r, d, q, psi = params[:4]
    return np.array([r * x[0] - w * q * x[1], r * x[1] + w * (psi + d * x[0])])


def pi_step(pi, state, ref, adc, dt, ff):
    y = current_control_step(
        pi,
        state,
        reference_d_a=ref[0],
        reference_q_a=ref[1],
        measured_d_a=adc[0],
        measured_q_a=adc[1],
        period_s=dt,
        feedforward_d_v=ff[0],
        feedforward_q_v=ff[1],
    )
    return np.array([y.vd_v, y.vq_v]), y.next_state, y.voltage_limited


def frozen(root, streams, name, b, scene, motor, omega, gain, params, *, drop=0.0, delay=False):
    """Constant estimates. dq ZOH, except a one-tick stationary midpoint word for He."""
    from benchmarks import cd_dq
    from benchmarks.reproduce_hu_fscd import Case, advance_electrical

    if (
        len(params) not in (4, 5)
        or min(params[:4]) <= 0
        or not np.isfinite(params).all()
        or delay
        and (motor.d_inductance_h != motor.q_inductance_h or drop)
    ):
        raise ValueError("invalid frozen model")
    dt = b.period_s
    pi = CurrentPIParameters(*gain[:4], b.bus_v / math.sqrt(3), b.ref_a, gain[4])
    s = challenge(b, scene)
    _, target, noise, cap, pulse = s
    x = np.zeros(2)
    state = CurrentPIState()
    rows = []
    queue = flux_voltage(params, x, omega)
    limited = 0
    if delay:
        case = Case(motor.stator_resistance_ohm, motor.d_inductance_h, omega / math.tau, dt, 1, 0)
        g, h, f = case.substep()
    for k in range(N):
        y = x + noise[k]
        unit = target[k] / np.linalg.norm(target[k])
        ff = flux_voltage(params, y, omega)
        if len(params) == 5:
            ff += params[4] * unit
        command, state, cut = pi_step(pi, state, target[k], y, dt, ff)
        limited += int(cut)
        latch = command
        if delay:
            mid = complex(*queue) * np.exp(0.5j * omega * dt)
            latch = np.array([mid.real, mid.imag])
            queue = command
        u = np.array(radial_limit(*(latch + pulse[k]), cap[k]))
        v = u - drop * unit
        if delay:
            uv = complex(*v) * np.exp(1j * omega * dt * k)
            end = advance_electrical(case, motor, x, k * dt, uv.real, uv.imag, 16)
            z = (
                g * complex(*x)
                + (h * complex(*v) - 1j * omega * f * motor.flux_linkage_wb) / case.inductance
            )
            exact = np.array([z.real, z.imag])
        else:
            end = cd_dq.advance(motor, omega, x, v, dt, 6)
            exact = cd_dq.matrix(motor, omega, dt) @ np.r_[x, v, 1.0]
        stop = np.linalg.norm(end) > b.stop_a
        rows.append(trial(k, b, s, motor, omega, x, command, latch, u, v, end, exact, stop))
        if stop:
            break
        x = end
    return score(root, streams, name, b, scene, rows, "norm_stop" if stop else "complete") | dict(
        frozen=list(params),
        pi_gains=list(gain),
        internal_caps=limited,
        drop_v=drop,
        hold="stationary_midpoint_fifo_1" if delay else "dq_immediate",
    )


def finish(root, binding, doi, b, runs, streams, cases, settings, blockers, checks):
    checks.update(
        flow=all(c["max_flow_error_a"] < 2e-6 for c in cases.values()),
        censoring=all(("rms_a" in c) == (c["status"] == "complete") for c in cases.values()),
    )
    checks = {k: bool(v) for k, v in checks.items()}
    if not (cases and runs and streams and blockers and set(cases) <= set(streams)):
        raise ValueError("empty experiment")
    stem = Path(binding).stem.replace("cd3_", "cd_")
    paths = [
        Path(__file__),
        Path(binding).with_name(stem + ".py"),
        Path(binding).with_name("cd_dq.py"),
    ]
    protocol = dict(
        base=BASE,
        bench=asdict(b),
        cases=cases,
        dependencies={p.name: digest(p) for p in paths},
        stages=list(STAGES),
        ticks_per_stage=WIDTH,
        reference="radial clamp before control",
        noise="PCG64(72903), uniform [-.002,.002] per unit per axis, 321 shared epochs",
        stress="same noise, cap x.72 [96,112), +.03 Iref Lq/T [.6,-.8] V [132,148) at latch",
        convention="zero-based tick, endpoint stop, external speed, unweighted dq norm at kT",
        layers=(
            [
                "representative method only",
                "review controller not applicable",
                "single experiment not applicable",
                "review hardware not applicable",
            ]
            if doi == "10.1109/ACCESS.2021.3072959"
            else [
                "scoped component only",
                "limited native electrical simulation only",
                "paper metrics unverified",
                "hardware unverified",
            ]
        ),
    )
    return publish(root, binding, doi, runs, streams, settings | protocol, blockers, checks)
