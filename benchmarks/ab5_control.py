"""Frozen-design current controllers for the A/B matched-load experiment."""

import cmath
import math
from dataclasses import dataclass
from functools import cache

import numpy as np

from benchmarks import ab4_jiang as jiang
from benchmarks import cd_wang as db
from benchmarks import fang_binding as fang
from benchmarks import fang_timing_limits as gains
from benchmarks import reproduce_hu_fscd as hu
from benchmarks import wang_rst_binding as wang
from benchmarks import yuan_rotating as yuan
from oeal.algorithm_model import compile_model
from oeal.current_control import (
    CurrentPIParameters,
    CurrentPIState,
    current_control_step,
    radial_limit,
)
from oeal.models import MotorParameters
from oeal.paper_source import ingest_source, read_json
from oeal.studies import DEFAULT, MOTOR

T = 100e-6
W = gains.W
M = MotorParameters(**MOTOR)
R, L, PSI = M.stator_resistance_ohm, M.d_inductance_h, M.flux_linkage_wb
SP = ("pi", "dpcc", "fang", "fang_post", "fang_applied", "fang_scale", "yuan", "yuan_post", "wang")
HALF = ("pi_half", "hu")
IP = ("pi_ip", "printed", "corrected")


@dataclass(frozen=True)
class Design:
    mode: str

    def __post_init__(self):
        if self.mode not in SP + HALF + IP:
            raise ValueError("unregistered controller timing")

    @property
    def motor(self):
        return jiang.j.MOTOR if self.mode in IP else M

    @property
    def period(self):
        return jiang.j.H if self.mode in IP else T

    @property
    def w(self):
        return jiang.OMEGA if self.mode in IP else W

    @property
    def slots(self):
        return 2 if self.mode in HALF else 1

    @property
    def bus(self):
        return jiang.BUS if self.mode in IP else DEFAULT["vdc_v"]

    @property
    def limit(self):
        return self.bus / math.sqrt(3)

    @property
    def max_ref(self):
        return 12.0 if self.mode in IP else DEFAULT["iq_reference_a"]

    def clock(self):
        m = self.motor
        return hu.Case(
            m.stator_resistance_ohm, m.d_inductance_h, self.w / math.tau, self.period, self.slots, 1
        )

    def preload(self):
        # Load-frame nominal back EMF compensation, shared across a cohort.
        if self.mode in IP:
            return self.motor.flux_linkage_wb * (jiang.TURN - 1) / self.period
        _, b, e = self.clock().substep()
        return 1j * self.w * PSI * e / b


def clip(z, limit):
    return complex(*radial_limit(z.real, z.imag, limit))


def rst(r, lq, omega):
    """Wang design 2 retuned by matching polynomial coefficients."""
    decay = math.exp(-r * T / lq)
    a = decay * cmath.exp(-1j * omega * T)
    b = -math.expm1(-r * T / lq) / r * cmath.exp(-2j * omega * T)
    p, t = wang.P, decay
    target = np.convolve([1, -t], [1, -3 * p, 3 * p**2, -(p**3)])
    s1, s3 = a + target[1], -target[4] / a
    s = (1, s1, -1 - s1 - s3, s3)
    residual = target - np.convolve([1, -a], s)
    if max(abs(residual[[0, 1, 4]])) > 1e-12:
        raise ValueError("Wang pole matching failed")
    pole = tuple(residual[2:4] / b)
    scale = sum(pole) / (1 - t)
    return t, s, pole, (scale, -t * scale)


def pin(r, lq):
    gain = yuan.BETA * lq / T
    gamma = 1 - r * T / lq - 1j * W * T
    beta, sigma = yuan.BETA, yuan.SIGMA
    ki = gain * ((1 + sigma) * (1 - gamma) + beta) / (1 + beta)
    kn = gain * ((sigma - beta) * (beta + gamma) - beta) / (1 + beta)
    return gain, gamma, ki, kn


@cache
def bind(mode):
    """Use the reviewed equation graph; replace only explicit design coefficients."""
    if mode in ("fang", "fang_scale"):
        src = ingest_source(
            fang.PAPER / "fang_mfcc.md", citation=gains.DOI, source_kind="transcription"
        )
        spec = read_json(fang.PAPER / "fang_mfcc.json")
        changes = dict(g=T / L, wt=W * T)
        if mode == "fang_scale":
            b2 = gains.B2 * gains.G / changes["g"]
            changes.update(b2r=b2.real, b2i=b2.imag)
    elif mode == "yuan":
        src = yuan.source()
        spec = yuan.specification(src, W)
        gain, _, ki, kn = pin(R, L)
        changes = dict(
            kp=gain, f=gain, kir=ki.real, kii=ki.imag, knr=kn.real, kni=kn.imag, emf=W * PSI
        )
    elif mode == "wang":
        src = ingest_source(wang.SOURCE, citation=wang.DOI, source_kind="transcription")
        spec = wang.specification(src, 50, 2)
        _, s, r, t = rst(R, L, W)
        changes = {}
        for name, terms in (("S", s[1:]), ("R", r), ("T", t)):
            for k, v in enumerate(terms, int(name == "S")):
                changes[f"{name}{k}d"] = float(v.real)
                changes[f"{name}{k}q"] = float(v.imag)
    elif mode == "dpcc":
        src = db.reviewed(db.TEXT, "Delayed deadbeat Eq. 12–13 only", db.SHA)
        spec = db.spec(src)
        wanted = ("pa", "pb", "nexta", "nextb")
        spec["equations"] = [eq for eq in spec["equations"] if eq["name"] in wanted]
        for key in ("H", "M", "L"):
            del spec["inputs"][key]
        spec["outputs"] = dict(nexta="nexta", nextb="nextb")
        changes = dict(R=R, Ls=L, psi=PSI, T=T)
    elif mode == "jiang":
        src = ingest_source(jiang.j.SOURCE, citation=jiang.j.DOI, source_kind="transcription")
        return compile_model(jiang.j.specification(src), src)
    else:
        raise ValueError("unknown IR")
    if spec["period_s"] != T:
        raise ValueError("controller sample interval")
    spec["id"] = "ab5-" + mode
    spec["assumptions"] = ["Engineering transfer to OEAL MOTOR, design 500 rad/s, 100 us."]
    for name, value in changes.items():
        spec["parameters"][name]["value"] = value
    return compile_model(spec, src)


def proportional(s):
    m = s.motor
    rate = DEFAULT["bandwidth_per_s"]
    kd, kq = rate * m.d_inductance_h, rate * m.q_inductance_h
    ki = rate * m.stator_resistance_ohm
    opts = CurrentPIParameters(kd, ki, kq, ki, s.limit, s.max_ref, DEFAULT["tracking_rate_per_s"])
    # The preload aligns the common first physical word. All speed coefficients
    # are frozen, including those of PI and the predictive comparator.
    ff = s.preload()
    half = s.slots == 2
    turn = cmath.exp(1j * s.w * s.period / s.slots)
    in_load_frame = half or s.mode in IP
    bias = ff if in_load_frame else turn * ff
    state = CurrentPIState()

    def issue(i, ref, held):
        nonlocal state
        v = bias + s.w * complex(-m.q_inductance_h * i.imag, m.d_inductance_h * i.real)
        resp = current_control_step(
            opts,
            state,
            reference_d_a=ref.real,
            reference_q_a=ref.imag,
            measured_d_a=i.real,
            measured_q_a=i.imag,
            period_s=s.period,
            feedforward_d_v=v.real,
            feedforward_q_v=v.imag,
        )
        e = ref - i
        raw = v + complex(
            state.integral_d_v + (kd + s.period * ki) * e.real,
            state.integral_q_v + (kq + s.period * ki) * e.imag,
        )
        state = resp.next_state
        actual = complex(resp.vd_v, resp.vq_v)
        gap = abs(actual - clip(raw, s.limit))

        def project(v):
            return (v * turn, v * turn**2) if half else (v * turn if in_load_frame else v,)

        issue.limited = project(actual)
        return project(raw), gap

    return issue


def observer(s):
    scaled = s.mode == "fang_scale"
    model = bind("fang_scale" if scaled else "fang")
    b2 = gains.B2 * (gains.G * L / T if scaled else 1)
    prior = s.preload() * cmath.exp(1j * W * T)
    state = model.initial_state | dict(fd=prior.real, fq=prior.imag)
    prediction, bias = 0j, prior

    def issue(i, ref, held):
        nonlocal state, prior, prediction, bias
        if s.mode == "fang_applied":
            prior = held
        issue.probe = dict(
            prior_d_v=prior.real,
            prior_q_v=prior.imag,
            held_d_v=held.real,
            held_q_v=held.imag,
            old_fd_v=state["fd"],
            old_fq_v=state["fq"],
            old_pd_a=state["pd"],
            old_pq_a=state["pq"],
        )
        inputs = dict(
            i_d=i.real, i_q=i.imag, r_d=ref.real, r_q=ref.imag, v_d=prior.real, v_q=prior.imag
        )
        step = model.step(inputs, state)
        state, out = step["state"], step["outputs"]
        u = complex(out["u_d"], out["u_q"])
        err = i - prediction
        c = 1 - 1j * W * T
        prediction = c * i + T / L * (prior - bias) - gains.B1 * err
        bias -= b2 * err
        direct = (ref - c * prediction) * L / T + bias
        prior = clip(u, s.limit) if s.mode == "fang_post" else u
        return (u,), abs(u - direct)

    return issue


def pin_loop(s):
    model = bind("yuan")
    gain, gamma, _, _ = pin(R, L)
    rot = cmath.exp(2j * W * T)
    emf = 1j * W * PSI
    m = s.preload() * cmath.exp(-1j * W * T) - emf
    offset = (1 + yuan.SIGMA) * m
    state = model.initial_state | dict(
        old_intd=offset.real, old_intq=offset.imag, old_u1d=m.real, old_u1q=m.imag
    )
    e1 = e2 = delta = 0j
    v1 = v2 = offset

    def issue(i, ref, held):
        nonlocal state, e1, e2, v1, v2, m, delta
        issue.probe = dict(
            stored_d_v=state["old_u1d"],
            stored_q_v=state["old_u1q"],
            correction_d_v=delta.real,
            correction_q_v=delta.imag,
        )
        result = model.step(yuan.sample(ref, i, delta), state)
        state, out = result["state"], result["outputs"]
        raw = complex(out["u_d"], out["u_q"])
        beta, sigma = yuan.BETA, yuan.SIGMA
        e = ref - i
        v = (
            gain * (e + (sigma - gamma) * e1 + (beta - sigma * gamma) * e2)
            + (1 - beta) * v1
            + beta * v2
        )
        m = v - gain * i - sigma * m
        direct = rot * (m + emf)
        delta = 0j
        if s.mode == "yuan_post":
            delta = (clip(raw, s.limit) - raw) / rot
            m = clip(direct, s.limit) / rot - emf
        e1, e2, v1, v2 = e, e1, v, v1
        return (raw,), abs(raw - direct)

    return issue


def two_dof(s):
    model = bind("wang")
    t, ss, r, tt = rst(R, L, W)
    n = (ss[1] + t, *ss[2:])
    ff = s.preload() * cmath.exp(1j * W * T)
    state = model.initial_state
    residual = [0j] * 3
    history = [0j] * 3
    old_ref = old_i = old_v = 0j

    def issue(i, ref, held):
        nonlocal state, old_ref, old_i, old_v, residual, history
        step = model.step(dict(rd=ref.real, rq=ref.imag, id=i.real, iq=i.imag), state)
        out = step["outputs"]
        v = complex(out["cmdd"], out["cmdq"]) - complex(np.dot(n, residual))
        direct = (
            tt[0] * ref + tt[1] * old_ref - r[0] * i - r[1] * old_i + t * old_v - np.dot(n, history)
        )
        state = step["state"] | dict(u1d=v.real, u1q=v.imag)
        limited = clip(v + ff, s.limit) - ff
        history = [limited, *history[:2]]
        residual = [limited - v, *residual[:2]]
        old_ref, old_i, old_v = ref, i, v
        return (v + ff,), float(abs(v - direct))

    return issue


def deadbeat(s):
    model = bind("dpcc")
    turn = cmath.exp(1j * W * T)
    d0, d1 = turn - 1, turn * (turn - 1)

    def issue(i, ref, held):
        # Coordinates frozen at this ADC angle. No preliminary PWM split is used.
        target = ref * turn**2
        data = dict(
            ia=i.real,
            ib=i.imag,
            ua=held.real,
            ub=held.imag,
            refa=target.real,
            refb=target.imag,
            d0a=d0.real,
            d0b=d0.imag,
            d1a=d1.real,
            d1b=d1.imag,
        )
        out = model.step(data, model.initial_state)["outputs"]
        raw = complex(out["nexta"], out["nextb"])
        pred = i + (T * (held - R * i) - PSI * d0) / L
        check = pred + (T * (raw - R * pred) - PSI * d1) / L
        return (raw,), abs(check - target) * L / T

    return issue


def dual(s):
    c = s.clock()
    g, p, q, (a, b, y, d) = hu.paper_parts(c, True)
    gain = hu.K * L / hu.paper_normalizer(p, q)
    eta = -(c.n + 2 * c.m - 1) / 2
    ra = 0.1 / T * L * cmath.exp(1j * eta * c.w * c.h)
    turn = cmath.exp(1j * c.w * c.h)
    ff = u2 = s.preload()
    e1 = e2 = old = dv_old = memory = residual = 0j

    def issue(i, ref, held):
        nonlocal u2, e1, e2, old, dv_old, memory, residual
        e = ref - i
        dv = gain * (e + (p * ra / L - g) * e1 + q * ra / L * e2)
        raw2 = u2 + y * dv + d * dv_old - ra * (i - old)
        raw1 = raw2 - (y - a) * dv
        v = memory + gain * (e - g * e1) + gain * ra / L * (p * e1 + q * e2)
        bias = ff + residual - ra * i
        gap = max(abs(raw1 - bias - a * v - b * memory), abs(raw2 - bias - y * v - d * memory))
        u2 = clip(raw2, s.limit)
        residual += u2 - raw2
        old, e1, e2, dv_old, memory = i, e, e1, dv, v
        return (raw1 * turn, raw2 * turn**2), gap

    return issue


def salient(s):
    model = bind("jiang")
    motor = s.motor

    def issue(i, ref, held):
        v, pred = jiang.inverse(motor, model, s.mode, i, held, ref)
        emf = motor.flux_linkage_wb * (jiang.TURN - 1) / s.period
        current = complex(pred.real, pred.real if s.mode == "printed" else pred.imag)
        inc = v - motor.stator_resistance_ohm * current - emf
        target = pred + s.period * complex(
            inc.real / motor.d_inductance_h, inc.imag / motor.q_inductance_h
        )
        return (v * jiang.TURN,), abs(target - ref * jiang.TURN) * motor.q_inductance_h / s.period

    return issue


def controller(s):
    return dict(
        pi=proportional,
        pi_half=proportional,
        pi_ip=proportional,
        dpcc=deadbeat,
        fang=observer,
        fang_post=observer,
        fang_scale=observer,
        fang_applied=observer,
        yuan=pin_loop,
        yuan_post=pin_loop,
        wang=two_dof,
        hu=dual,
        printed=salient,
        corrected=salient,
    )[s.mode](s)


def linear_fang(mode, m):
    """Fixed speed, no clips. Four complex states [i, pred, bias, last command]."""
    if mode not in ("fang", "fang_post", "fang_applied", "fang_scale"):
        raise ValueError("not a Fang design")
    r, lq = m.stator_resistance_ohm, m.q_inductance_h
    a = cmath.exp(complex(-r / lq, -W) * T)
    b = -math.expm1(-r * T / lq) / r * cmath.exp(-2j * W * T)
    c, g = 1 - 1j * W * T, T / L
    b2 = gains.B2 * (gains.G / g if mode == "fang_scale" else 1)
    turn = cmath.exp(-1j * W * T) if mode == "fang_applied" else 1
    pred = np.array([c - gains.B1, gains.B1, -g, g * turn])
    bias = np.array([-b2, b2, 1.0, 0.0])
    matrix = np.array([[a, 0, 0, b], pred, bias, bias - c / g * pred])
    return float(max(abs(np.linalg.eigvals(matrix))))
