"""One-ADC half-slot timing and delayed finite-vector decisions on a locked shaft."""

import math
from dataclasses import asdict
from functools import cache

from benchmarks import ab4_dong as dg
from benchmarks import ab_hd as d
from benchmarks.ab5_control import clip
from benchmarks.ab5_shaft import TRIP, rms
from oeal.foc import average_svpwm

HUO = ("pi", "stale", "model", "literal", "axis")
H_CASES = ("pulse", "shift", "reverse")
DONG = ("single", "zero", "adjacent", "constrained")
D_CASES = ("aligned", "rotated", "shift", "skew")
N = 144
START = 12
STOP = 108


def performance(rows, count, start, cap, block=None):
    part = rows[start:]
    if block is not None:
        status = "blocked_tangent"
    elif rows[-1]["peak_a"] > TRIP:
        status = "current_trip"
    elif len(rows) != count:
        raise ValueError("short run without a stop event")
    elif max(r["error_a"] for r in rows[-20:]) > 0.02 * cap:
        status = "residual"
    else:
        status = "recovered"
    return dict(
        status=status,
        native_ticks=len(rows),
        current_request_limit_a=cap,
        trip_a=TRIP,
        bus_v=d.BUS,
        ref_clips=sum(r["clipped_ref"] for r in rows),
        measured_rms_a=rms([r["error_a"] for r in part]) if part else None,
        peak_error_a=max((r["error_a"] for r in part), default=None),
        peak_current_a=max(r["peak_a"] for r in rows),
        end_rms_a=rms([r["error_a"] for r in rows[-20:]]) if len(rows) == count else None,
        current_gap_a=max(r["gap_a"] for r in rows),
    )


@cache
def midpoint(mode):
    """Restrict the paper graph to the selected q branch before evaluating tan."""
    if mode not in ("literal", "axis"):
        raise ValueError("unknown midpoint hypothesis")
    src = d.ingest_source(d.SOURCE, citation=d.CITATION, source_kind="transcription")
    spec = d.spec(src)
    output, term = "iq2_" + mode, "tql" if mode == "literal" else "tqa"
    spec["equations"] = [e for e in spec["equations"] if e["name"] in ("eq_" + mode, output)]
    ports = ("id", "iq", "rq", "y", term) if mode == "literal" else ("iq", "rq", "y", term)
    spec["inputs"] = {k: spec["inputs"][k] for k in ports}
    spec["outputs"] = dict(mid=output, error="eq_" + mode)
    spec["assumptions"] = ["Locked d=0, one ADC, 1 A normalization and y=0.1 A assumed."]
    return d.compile_model(spec, src)


def estimate(mode, q, ref, held):
    if mode in ("pi", "stale"):
        return q
    if mode == "model":
        return d.exact(1j * q, 1j * held, d.H).imag
    error = ref if mode == "literal" else ref - q
    tan = d.normalized_tan(error)
    data = dict(iq=q, rq=ref, y=0.1)
    data.update(dict(id=0.0, tql=tan) if mode == "literal" else dict(tqa=tan))
    out = midpoint(mode).step(data)["outputs"]
    if abs(out["error"] - error) > 1e-12 or abs(out["mid"] - q - 0.1 * tan) > 1e-10:
        raise ArithmeticError("midpoint equation")
    return out["mid"]


def pulse(k, case):
    if case not in H_CASES:
        raise ValueError("unknown pulse")
    level = 1.6 if case == "reverse" else 0.4
    return level * (0 if k < START or k >= STOP else 1 if k < 48 else -1 if k < 80 else 0.6)


def half_loop(mode, case):
    if mode not in HUO:
        raise ValueError("unknown Huo comparator")
    motor = dg.scaled(d.M, 1.2, 0.8) if case == "shift" else d.M
    rows, slots = [], []
    state, i, z, held = d.CurrentPIState(), 0j, 0j, 0.0
    cap, block = 1.2, None
    for k in range(N):
        request = pulse(k, case)
        ref = min(cap, max(-cap, request))
        q = i.imag
        err = ref if mode == "literal" else ref - q
        if mode in ("axis", "literal") and abs(err) >= math.pi / 2:
            block = dict(k=k, q_a=q, ref_a=ref, normalized_error=err, pending_v=held)
            break
        pred = estimate(mode, q, ref, held)
        old = state.integral_q_v
        if mode == "pi":
            u, state, c = d.pi_step(state, q, ref, d.T)
            words = [(u, c), (u, c)]
        else:
            u, state, c = d.pi_step(state, q, ref, d.H)
            v, state, b = d.pi_step(state, pred, ref, d.H)
            words = [(u, c), (v, b)]
        # Staging completes before this instrument observes either half.
        for j, (v, c) in enumerate(words):
            epoch = 2 * k + j
            stage = average_svpwm(0.0, v, d.BUS)[1]
            i = d.hold(i, 1j * held, d.H, motor)
            z = d.exact(z, 1j * held, d.H, motor)
            slots.append(
                dict(
                    k=k,
                    word=j + 1,
                    epoch=epoch,
                    issue_epoch=2 * k,
                    scheduled=epoch + 1,
                    applied_from=epoch - 1,
                    time_s=epoch * d.H,
                    clipped=int(c),
                    staged_v=stage,
                    applied_v=held,
                    instrument_a=i.imag,
                    exact_a=z.imag,
                    gap_a=abs(i - z),
                )
            )
            held = stage
        mid = slots[-2]["instrument_a"]
        peak = max(abs(q), abs(mid), abs(i))
        rows.append(
            dict(
                k=k,
                time_s=k * d.T,
                ref_q_a=ref,
                request_q_a=request,
                clipped_ref=int(ref != request),
                q_a=q,
                error_a=abs(q - ref),
                estimate_a=pred,
                old_v=old,
                new_v=state.integral_q_v,
                peak_a=peak,
                gap_a=max(a["gap_a"] for a in slots[-2:]),
            )
        )
        if peak > TRIP:
            break
    metrics = performance(rows, N, START, cap, block)
    metrics.update(
        period_s=d.T,
        block=block,
        actual=asdict(motor),
        nominal=asdict(d.M),
        voltage_clips=sum(s["clipped"] for s in slots),
        applied_clips=sum(s["clipped"] for s in slots[:-1]),
        midpoint_rms_a=rms(
            [
                abs(r["estimate_a"] - s["instrument_a"])
                for r, s in zip(rows, slots[::2], strict=True)
            ][START:]
        ),
    )
    return metrics, rows, slots


def field(case):
    if case not in D_CASES:
        raise ValueError("unknown timer case")
    layout = dg.Case(0 if case == "aligned" else 15, case == "shift")
    motor = dg.scaled(layout.motor, 1.2, 0.8) if layout.mismatch else layout.motor
    return layout, motor


def request(k):
    if k < START or k >= STOP:
        return 0j
    if k < 44:
        return (k - START + 1) / 32 * (1.0 + 3.8j)
    if k < 76:
        return -1.6 - 2.7j
    return complex(2.6 * math.cos((k - 76) * 0.16), 1.5)


def choose(mode, layout, x, ref):
    if mode not in DONG:
        raise ValueError("unregistered action set")
    active = (0, *dg.FULL) if mode == "single" else dg.FULL
    _, a = dg.primary(layout, active, x, ref)
    if mode == "single":
        return a, 0, dg.TIMER, 1
    if mode == "zero":
        costs = []
        for us in range(dg.TIMER + 1):
            v = d.exact(x, layout.vectors[a], us * 1e-6, layout.motor)
            e = d.exact(v, 0j, (dg.TIMER - us) * 1e-6, layout.motor) - ref
            costs.append((abs(e.imag), abs(e.real), us))
        q = min(costs)[0]
        ties = [p for p in costs if p[0] <= q + dg.TOL]
        direct = min(p[1] for p in ties)
        n = next(p[2] for p in ties if p[1] <= direct + dg.TOL)
        return a, 0, n, len(costs)
    method = "cap" if mode == "constrained" else "full"
    b, n, _, feasible = dg.choose(layout, a, x, ref, method)
    if not feasible:
        return 0, 0, 0, 0
    return a, b, n, feasible


def pair(i, word, vectors, motor, propagator):
    a, b, us = word
    if type(us) is not int or not 0 <= us <= dg.TIMER or min(a, b) < 0 or max(a, b) > 6:
        raise ValueError("switching word outside timer")
    mid = propagator(i, vectors[a], us * 1e-6, motor)
    return mid, propagator(mid, vectors[b], (dg.TIMER - us) * 1e-6, motor)


def timer_loop(mode, case):
    layout, motor = field(case)
    rows = []
    pending = (0, 0, 0)
    i = z = 0j
    for k in range(N):
        cmd = request(k)
        ref = clip(cmd, layout.cap)
        vs = layout.vectors
        _, pred = pair(i, pending, vs, layout.motor, d.exact)
        a, b, us, count = choose(mode, layout, pred, ref)
        old, other, n = pending
        # Skew shifts an interior edge only. Constant words never acquire a new edge.
        applied = n - int(case == "skew" and 0 < n < dg.TIMER)
        word = (old, other, applied)
        mid, end = pair(i, word, vs, motor, d.hold)
        exact_mid, z = pair(z, word, vs, motor, d.exact)
        peak = max(abs(i), abs(mid), abs(end))
        rows.append(
            dict(
                k=k,
                time_s=k * d.T,
                ref_d_a=ref.real,
                ref_q_a=ref.imag,
                request_d_a=cmd.real,
                request_q_a=cmd.imag,
                clipped_ref=int(abs(cmd) > layout.cap),
                d_a=i.real,
                q_a=i.imag,
                error_a=abs(i - ref),
                pred_d_a=pred.real,
                pred_q_a=pred.imag,
                staged_1=a,
                staged_2=b,
                staged_us=us,
                admissible=count,
                scheduled=k + 1,
                applied_from=k - 1,
                applied_1=old,
                applied_2=other,
                applied_us=applied,
                mid_d_a=mid.real,
                mid_q_a=mid.imag,
                next_d_a=end.real,
                next_q_a=end.imag,
                peak_a=peak,
                exact_mid_d_a=exact_mid.real,
                exact_mid_q_a=exact_mid.imag,
                exact_d_a=z.real,
                exact_q_a=z.imag,
                gap_a=max(abs(z - end), abs(exact_mid - mid)),
            )
        )
        i, pending = end, (a, b, us)
        if peak > TRIP:
            break
    stats = performance(rows, N, START, layout.cap)
    stats.update(
        period_s=d.T,
        actual=asdict(motor),
        nominal=asdict(layout.motor),
        angle_deg=layout.angle_deg,
        current_excess=sum(r["peak_a"] > layout.cap + dg.TOL for r in rows),
        endpoint_excess=sum(
            math.hypot(r["next_d_a"], r["next_q_a"]) > layout.cap + dg.TOL for r in rows
        ),
        no_action=sum(not r["admissible"] for r in rows),
        active_slopes=(7 if mode == "single" else 6) * len(rows),
        timed_pairs={"single": 0, "zero": 51, "adjacent": 153, "constrained": 153}[mode]
        * len(rows),
        full_active_ticks=sum(
            (r["applied_1"] != 0 and r["applied_us"] == dg.TIMER)
            or (r["applied_2"] != 0 and r["applied_us"] == 0)
            for r in rows
        ),
        rms_d_a=rms([r["d_a"] - r["ref_d_a"] for r in rows[START:]]),
        rms_q_a=rms([r["q_a"] - r["ref_q_a"] for r in rows[START:]]),
    )
    return stats, rows


def run(name):
    if name not in ("Huo", "Dong"):
        raise ValueError("unknown locked comparison")
    metrics, traces = {}, {}
    for case in H_CASES if name == "Huo" else D_CASES:
        for mode in HUO if name == "Huo" else DONG:
            key = mode + "_" + case
            if name == "Huo":
                metrics[key], traces[key], traces[key + "_slots"] = half_loop(mode, case)
            else:
                metrics[key], traces[key] = timer_loop(mode, case)
    return metrics, traces
