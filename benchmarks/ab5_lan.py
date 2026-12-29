"""Lan pulse estimates transferred once into a held-out, quantized current loop."""

import math
from dataclasses import asdict
from functools import cache

import numpy as np

from benchmarks import ab_hd as d
from benchmarks import lan_adc as adc
from benchmarks import lan_sweep as lan
from benchmarks.ab5_locked import performance
from benchmarks.ab5_shaft import TRIP
from oeal.algorithm_model import compile_model
from oeal.foc import average_svpwm

# Trigger lead in 75 MHz counts, positive and negative q excitation gains.
PILOTS = dict(
    late=(95, 1.0, 1.0), early=(750, 1.0, 1.0), loss=(95, 0.95, 0.95), asym=(95, 1.0, 0.90)
)
MODES = ("peak", "rise", "bipolar")
N, START, RATE = 160, 10, 2500.0
T = lan.T


def hold(i, u, h, m):
    c = lan.Case(m.stator_resistance_ohm, m.d_inductance_h, 0.0, h, 1, 0)
    x = lan.advance_electrical(c, m, np.array([i.real, i.imag]), 0.0, u.real, u.imag, 16)
    return complex(*x)


def sample(i):
    a, b, q = adc.read_abc(i.real, i.imag)
    return int(a), int(b), float(q)


def bipolar(delta, r):
    """Equal intervals, reset pair and opposite signed pulses of equal gain."""
    plus, zero, minus = delta
    if min(plus, zero) < lan.DELTA_MIN:
        raise ValueError("unresolved bipolar pair")
    pole = (plus + minus) / zero
    if not 0 < pole < 1:
        raise ValueError("inconsistent bipolar decay")
    return -r * T / math.log(pole)


def interval(delta, r):
    # A and B each round within 0.5 LSB. Sum both levels conservatively.
    # Three pulses. Work in sums of integer Clarke codes so a boundary
    # exactly at one is not mistaken for a finite upper inductance.
    counts = [v * 3 * math.sqrt(3) / adc.LSB for v in delta]
    if any(abs(v - round(v)) > 1e-8 for v in counts):
        raise ValueError("delta is not from three quantized pairs")
    plus, zero, minus = map(round, counts)
    pad = 9
    if zero <= pad or plus + minus <= 2 * pad:
        raise ValueError("no positive quantization bound")
    lo = (plus + minus - 2 * pad) / (zero + pad)
    hi = (plus + minus + 2 * pad) / (zero - pad)
    return dict(
        min_pole=lo,
        max_pole=hi,
        compatible=lo < 1,
        min_h=-r * T / math.log(lo) if lo < 1 else None,
        max_h=-r * T / math.log(hi) if hi < 1 else None,
    )


@cache
def model():
    src = adc.source()
    return compile_model(adc.specification(src), src)


def identify(index, case):
    lead, gain, negative = PILOTS[case]
    rise = T + adc.LATENCY - lead / adc.TB
    if not 0 < rise < T or lead / adc.TB > adc.events()[0]:
        raise ValueError("pulse sample outside common aperture")
    m = lan.MOTORS[index]
    r, lq, u1, u2 = adc.motor(index)
    rows = []
    for j in range(6):
        level = j // 3
        ud, uq = (pair[level] for pair in lan.LEVELS[index])
        i = z = 0j
        for slot, factor in enumerate((gain, 0.0, -negative)):
            u = complex(*average_svpwm(ud, uq * factor, lan.VDC)[:2])
            point = hold(i, u, rise, m)
            truth = d.exact(z, u, rise, m)
            i = hold(point, u, T - rise, m)
            z = d.exact(z, u, T, m)
            ca, cb, q = sample(point)
            rows.append(
                dict(
                    pair=j,
                    level=level,
                    slot=slot,
                    trigger_lead=lead,
                    time_s=slot * T + rise,
                    command_v=uq * (1 - slot),
                    applied_d_v=u.real,
                    applied_q_v=u.imag,
                    adc_a=ca,
                    adc_b=cb,
                    q_a=q,
                    analog_d_a=point.real,
                    analog_q_a=point.imag,
                    exact_q_a=truth.imag,
                    next_d_a=i.real,
                    next_q_a=i.imag,
                    gap_a=max(abs(i - z), abs(truth - point)),
                )
            )
    raw = np.array([p["q_a"] for p in rows]).reshape(2, 3, 3)
    peak = raw.max(axis=2)
    sample_pair = dict(h=T, u1=u1, u2=u2, i1=float(peak[0].mean()), i2=float(peak[1].mean()))
    lan.q_guard(sample_pair)
    inputs = dict(h=T, u1=u1, u2=u2, r=r, d0=0.0)
    for j, level in enumerate(peak, 1):
        inputs.update({f"p{j}{col}": float(v) for col, v in zip("abc", level, strict=True)})
    estimated = model().step(inputs)["outputs"]["Lq_est"]
    means = raw.mean(axis=1)
    rising = sample_pair | dict(i1=float(means[0, 0]), i2=float(means[1, 0]))
    _, rl = adc.invert(rising, 0.0, r, rise)
    delta = [float(x) for x in means[1] - means[0]]
    failed = ""
    try:
        bi = bipolar(delta, r)
    except ValueError as exc:
        failed = str(exc)
        bi = None
    if (bi is None) != (case == "asym"):
        raise ArithmeticError("unexpected negative-control result")
    analog = [rows[9 + i]["exact_q_a"] - rows[i]["exact_q_a"] for i in range(3)]
    bounds = interval(delta, r)
    check = None
    if gain == negative:
        check = abs(bipolar(analog, r) - lq)
        if check > 1e-12 or not bounds["min_pole"] <= math.exp(-r * T / lq) <= bounds["max_pole"]:
            raise ArithmeticError("bipolar reference check failed")
    errors = dict(peak=estimated, rise=rl, bipolar=bi)
    return dict(
        estimate_h=errors,
        adc_interval=bounds,
        analog_error_h=check,
        bias_pct={k: 100 * (v / lq - 1) if v else None for k, v in errors.items()},
        true_h=lq,
        r_ohm=r,
        delta_a=delta,
        lead_ticks=lead,
        rise_s=rise,
        gain_plus=gain,
        gain_minus=negative,
        blocked=failed,
        peak_on_zero=int((raw.argmax(axis=2) == 1).sum()),
        peak_current_a=max(math.hypot(z["next_d_a"], z["next_q_a"]) for z in rows),
        current_gap_a=max(z["gap_a"] for z in rows),
    ), rows


def target(k):
    return 0.0 if k < START or k >= 115 else 4.0 if k < 45 else -2.0 if k < 80 else 1.0


def transfer(index, estimate):
    """All calibrations feed the same new 48 V test, no use of analog truth in control."""
    m = lan.MOTORS[index]
    cap = 3.0
    kp, ki = RATE * estimate, RATE * m.stator_resistance_ohm
    pi = d.CurrentPIParameters(kp, ki, kp, ki, lan.VDC / math.sqrt(3), cap, RATE)
    state = d.CurrentPIState()
    rows = []
    i = z = held = 0j
    for k in range(N):
        request = target(k)
        ca, cb, q = sample(i)
        out = d.current_control_step(
            pi,
            state,
            reference_d_a=0.0,
            reference_q_a=request,
            measured_d_a=0.0,
            measured_q_a=q,
            period_s=T,
        )
        stage = complex(*average_svpwm(out.vd_v, out.vq_v, lan.VDC)[:2])
        end = hold(i, held, T, m)
        z = d.exact(z, held, T, m)
        peak = max(abs(i), abs(end))
        ref = max(-cap, min(cap, request))
        rows.append(
            dict(
                k=k,
                time_s=k * T,
                adc_a=ca,
                adc_b=cb,
                adc_q_a=q,
                q_a=i.imag,
                request_q_a=request,
                ref_q_a=ref,
                error_a=abs(i.imag - ref),
                clipped_ref=int(request != ref),
                old_v=state.integral_q_v,
                staged_v=stage.imag,
                clipped=int(out.voltage_limited),
                scheduled=k + 1,
                applied_from=k - 1,
                applied_v=held.imag,
                next_q_a=end.imag,
                exact_q_a=z.imag,
                peak_a=peak,
                gap_a=abs(z - end),
            )
        )
        i, held, state = end, stage, out.next_state
        if peak > TRIP:
            break
    metrics = performance(rows, N, START, cap)
    metrics.update(
        period_s=T,
        actual=asdict(m),
        estimate_h=estimate,
        kp=kp,
        ki=ki,
        voltage_clips=sum(r["clipped"] for r in rows),
        applied_clips=sum(r["clipped"] for r in rows[:-1]),
    )
    return metrics, rows


def run():
    pilots, loops, traces = {}, {}, {}
    for index, m in lan.MOTORS.items():
        key = f"m{index}_fixed"
        loops[key], traces[key] = transfer(index, m.q_inductance_h)
        for case in PILOTS:
            tag = f"m{index}_{case}"
            spec, traces["pilot_" + tag] = identify(index, case)
            pilots[tag] = spec
            # The asymmetric pulse changes only the negative half. Replaying
            # identical peak and rising estimates would duplicate the late pilot.
            if case == "asym":
                continue
            for mode in MODES:
                key = tag + "_" + mode
                loops[key], traces[key] = transfer(index, spec["estimate_h"][mode])
    return dict(pilots=pilots, loops=loops), traces
