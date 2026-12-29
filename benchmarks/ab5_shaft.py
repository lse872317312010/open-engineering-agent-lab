"""Shared four-state OEAL drive, with an independent stationary-flux reference."""

import cmath
import math
from dataclasses import asdict, replace

from benchmarks import ab5_control as ctrl
from oeal.foc import _advance_hold, average_svpwm
from oeal.models import PMSMState, electromagnetic_torque

CASES = ("soft", "offset", "demand", "shift")
COUNT = 260
START = 35
REST = 185
THETA = 0.37
TRIP = 15.0
STEP = ctrl.DEFAULT["integration_step_s"]
PAPERS = dict(
    Fang=("fang", "fang_post", "fang_applied", "fang_scale"),
    Yuan=("yuan", "yuan_post"),
    Hu=("pi_half", "hu"),
    Wang=("wang",),
    Jiang=ctrl.IP,
    Common=("pi", "dpcc"),
)


def motor(s, case):
    if case not in CASES:
        raise ValueError("unregistered shaft test")
    m = s.motor
    if case == "shift":
        return replace(
            m,
            stator_resistance_ohm=1.25 * m.stator_resistance_ohm,
            d_inductance_h=0.75 * m.d_inductance_h,
            q_inductance_h=0.75 * m.q_inductance_h,
        )
    return m


def schedule(s, case, k):
    if not 0 <= k < COUNT or case not in CASES:
        raise ValueError("shaft schedule")
    ip = s.mode in ctrl.IP
    low = case in ("soft", "offset")
    amplitude = (2.0 if ip else 0.5) if low else 1.4 * s.max_ref
    step = 0j if k < START or k >= REST else 1j if k < 85 else -0.25 - 0.6j if k < 135 else 0.45j
    requested = step * amplitude
    load = (8.0 if ip else 0.45) * (1 if 65 <= k < 120 else -0.5 if 120 <= k < 180 else 0)
    return requested, ctrl.clip(requested, s.max_ref), load


def initial(s, case):
    p = s.motor.pole_pairs
    return PMSMState(0.01 if case == "offset" else 0.0, 0.0, s.w / p, THETA / p)


class Flux:
    """Independent observer. No resetting or controller calls after initialisation."""

    def __init__(self, m, x):
        lam = complex(m.flux_linkage_wb + m.d_inductance_h * x.id_a, m.q_inductance_h * x.iq_a)
        ab = lam * cmath.exp(1j * m.pole_pairs * x.mechanical_angle_rad)
        self.z = (ab.real, ab.imag, x.mechanical_speed_rad_s, x.mechanical_angle_rad)
        self.m = m

    def currents(self, z):
        a, b, _, theta = z
        m = self.m
        turn = cmath.exp(1j * m.pole_pairs * theta)
        rot = complex(a, b) / turn
        i = complex((rot.real - m.flux_linkage_wb) / m.d_inductance_h, rot.imag / m.q_inductance_h)
        return i, i * turn

    def hold(self, voltage, load, duration):
        from scipy.integrate import solve_ivp

        m = self.m

        def rhs(_, z):
            a, b, speed, _ = z
            _, current = self.currents(z)
            d = voltage - m.stator_resistance_ohm * current
            torque = 1.5 * m.pole_pairs * (a * current.imag - b * current.real)
            return (
                d.real,
                d.imag,
                (torque - load - m.viscous_friction_nms * speed) / m.inertia_kg_m2,
                speed,
            )

        sol = solve_ivp(rhs, (0.0, duration), self.z, method="DOP853", atol=1e-13, rtol=1e-11)
        if not sol.success:
            raise ArithmeticError("flux reference did not integrate")
        self.z = sol.y[:, -1]
        i, _ = self.currents(self.z)
        return i, float(self.z[2]), float(self.z[3])


def run_one(mode, case, *, instrument=True):
    s = ctrl.Design(mode)
    actual = motor(s, case)
    issue = ctrl.controller(s)
    x = initial(s, case)
    reference = Flux(actual, x) if instrument else None
    n = s.slots
    dt = s.period / n
    held = s.preload() * cmath.exp(1j * THETA)
    samples, slots = [], []
    for k in range(COUNT):
        theta = x.mechanical_angle_rad * actual.pole_pairs
        turn = cmath.exp(1j * theta)
        requested, ref, load = schedule(s, case, k)
        current = complex(x.id_a, x.iq_a)
        words, gap = issue(current, ref, held / turn)
        if len(words) != n or not math.isfinite(gap):
            raise ValueError("bad command cohort")
        peak = abs(current)
        samples.append(
            dict(
                k=k,
                time_s=k * s.period,
                theta_e_rad=theta,
                speed_rad_s=x.mechanical_speed_rad_s,
                load_nm=load,
                torque_nm=electromagnetic_torque(x, actual),
                request_d_a=requested.real,
                request_q_a=requested.imag,
                ref_d_a=ref.real,
                ref_q_a=ref.imag,
                clipped_ref=int(abs(requested) > s.max_ref),
                d_a=current.real,
                q_a=current.imag,
                error_a=abs(current - ref),
                command_check_v=gap,
            )
        )
        samples[-1].update(getattr(issue, "probe", {}))
        # All commands were staged at the single ADC epoch. The second command
        # never observes a simulated midpoint. FIFO length is one physical slot.
        for j, raw in enumerate(words):
            epoch = k * n + j
            ab = getattr(issue, "limited", words)[j] * turn
            a, b, duty = average_svpwm(ab.real, ab.imag, s.bus)
            voltage = complex(a, b)
            pieces = round(dt / STEP)
            for _ in range(pieces):
                x = _advance_hold(actual, x, (held.real, held.imag), load, dt / pieces, STEP)
                peak = max(peak, math.hypot(x.id_a, x.iq_a))
            slots.append(
                dict(
                    k=k,
                    word=j + 1,
                    epoch=epoch,
                    issue_epoch=k * n,
                    scheduled=epoch + 1,
                    applied_from=epoch - 1,
                    time_s=epoch * dt,
                    demand_d_v=raw.real,
                    demand_q_v=raw.imag,
                    clipped=int(abs(raw) > s.limit + 1e-9),
                    staged_alpha_v=a,
                    staged_beta_v=b,
                    duty_a=duty[0],
                    duty_b=duty[1],
                    duty_c=duty[2],
                    applied_alpha_v=held.real,
                    applied_beta_v=held.imag,
                    next_d_a=x.id_a,
                    next_q_a=x.iq_a,
                    next_speed_rad_s=x.mechanical_speed_rad_s,
                    next_angle_rad=x.mechanical_angle_rad,
                )
            )
            if reference is not None:
                az, ws, phi = reference.hold(held, load, dt)
                slots[-1].update(
                    flux_d_a=az.real,
                    flux_q_a=az.imag,
                    flux_speed_rad_s=ws,
                    flux_angle_rad=phi,
                    flux_gap_a=abs(az - complex(x.id_a, x.iq_a)),
                )
            held = voltage
        samples[-1].update(peak_a=peak, trip=int(peak > TRIP))
        if peak > TRIP:
            break
    return samples, slots


def rms(values):
    return math.sqrt(math.fsum(x * x for x in values) / len(values))


def summary(mode, case, rows, slots):
    s = ctrl.Design(mode)
    window = rows[START:]
    tail = rows[-20:]
    tripped = rows[-1]["trip"] == 1
    if tripped:
        status = "current_trip"
    elif max(x["error_a"] for x in tail) > 0.02 * s.max_ref:
        status = "residual"
    else:
        status = "recovered"
    return dict(
        status=status,
        native_ticks=len(rows),
        n=s.slots,
        period_s=s.period,
        measured_rms_a=rms([r["error_a"] for r in window]) if window else None,
        peak_error_a=max((r["error_a"] for r in window), default=None),
        peak_current_a=max(r["peak_a"] for r in rows),
        peak_request_v=max(math.hypot(q["demand_d_v"], q["demand_q_v"]) for q in slots),
        end_rms_a=None if tripped else rms([r["error_a"] for r in tail]),
        ref_clips=sum(r["clipped_ref"] for r in rows),
        voltage_clips=sum(r["clipped"] for r in slots),
        applied_clips=sum(r["clipped"] for r in slots[:-1]),
        fixed_radius=ctrl.linear_fang(mode, motor(s, case)) if mode.startswith("fang") else None,
        peak_speed_change_rad_s=max(abs(r["speed_rad_s"] - s.w / s.motor.pole_pairs) for r in rows),
        command_gap_v=max(r["command_check_v"] for r in rows),
        prior_gap_v=max(
            math.hypot(r["prior_d_v"] - r["held_d_v"], r["prior_q_v"] - r["held_q_v"]) for r in rows
        )
        if mode.startswith("fang")
        else None,
        correction_v=max(math.hypot(r["correction_d_v"], r["correction_q_v"]) for r in rows)
        if mode.startswith("yuan")
        else None,
        current_gap_a=max(r["flux_gap_a"] for r in slots),
        speed_gap_rad_s=max(abs(r["flux_speed_rad_s"] - r["next_speed_rad_s"]) for r in slots),
        angle_gap_rad=max(abs(r["flux_angle_rad"] - r["next_angle_rad"]) for r in slots),
        bus_v=s.bus,
        current_request_limit_a=s.max_ref,
        trip_a=TRIP,
        design_w_rad_s=s.w,
        actual=asdict(motor(s, case)),
        nominal=asdict(s.motor),
    )


def sensitivity(soft, offset):
    if len(soft) != len(offset) or len(soft) != COUNT:
        return dict(status="incomplete")
    err = [
        math.hypot(a["d_a"] - b["d_a"], a["q_a"] - b["q_a"])
        for a, b in zip(soft, offset, strict=True)
    ]
    return dict(
        status="measured",
        initial_a=err[0],
        peak_gain=max(err) / err[0],
        last20_gain=max(err[-20:]) / err[0],
    )


def run(name):
    traces, metrics = {}, {}
    for mode in PAPERS[name]:
        for case in CASES:
            key = mode + "_" + case
            rows, slots = run_one(mode, case)
            traces[key], traces[key + "_slots"] = rows, slots
            metrics[key] = summary(mode, case, rows, slots)
        metrics[mode + "_soft"]["sensitivity"] = sensitivity(
            traces[mode + "_soft"], traces[mode + "_offset"]
        )
    return metrics, traces
