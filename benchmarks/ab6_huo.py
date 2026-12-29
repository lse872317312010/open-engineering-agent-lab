"""Huo. Keep arithmetic rejection separate from first-hit register timing."""

import math

from benchmarks import ab5_locked as old
from benchmarks import ab_hd as d
from benchmarks.huo_paper_binding import pwm_cycle
from oeal.foc import average_svpwm
from oeal.transforms import clarke

H = 250
PERIOD = 2 * H
TICK = d.T / PERIOD
Y = 0.1
NORM = 1.0
REASONS = ("accepted", "outside_principal", "increment_bound", "true_q_error")


def root():
    lo, hi = 0.0, math.pi / 2
    for _ in range(50):
        z = (lo + hi) / 2
        if Y * math.tan(z) <= 2 * NORM * z:
            lo = z
        else:
            hi = z
    return lo, hi


def gate(i, ref, mode="axis"):
    if mode not in ("axis", "literal") or not math.isfinite(abs(i) + abs(ref)):
        raise ValueError("invalid operating point")
    error = ref - (i.imag if mode == "axis" else i.real)
    z = error / NORM
    if abs(z) >= math.pi / 2:
        return 1, None
    tan = d.normalized_tan(z)
    delta = Y * tan
    if abs(delta) > 2 * abs(error):
        return 2, None
    e = ref - i.imag
    if delta * (delta - 2 * e) > 0:
        return 3, None
    ports = dict(iq=i.imag, rq=ref, y=Y)
    ports.update(dict(tqa=tan) if mode == "axis" else dict(id=i.real, tql=tan))
    out = old.midpoint(mode).step(ports)["outputs"]
    if abs(out["mid"] - i.imag - delta) > 1e-12 or out["error"] != error:
        raise ArithmeticError("wrong reconstruction")
    return 0, out["mid"]


def compares(v):
    if not math.isfinite(v) or abs(v) > d.LIMIT:
        raise ValueError("outside voltage disk")
    duty = average_svpwm(0.0, v, d.BUS)[2]
    result = tuple(round((1 - u) * H) for u in duty)
    if min(result) <= 0 or max(result) >= H:
        raise ValueError("unrealizable interior compare")
    return result


def window(before, after):
    if (
        len(before) != 3
        or len(after) != 3
        or any(type(n) is not int or not 0 < n < H for n in (*before, *after))
    ):
        raise ValueError("three valid compares required")
    low, high = 1, PERIOD - 1
    for a, b in zip(before, after, strict=True):
        if a != b:
            low = max(low, a + 1)
            high = min(high, PERIOD - max(a, b))
    return low, high


def next_window(after, following):
    window(after, following)
    return max([H + 1] + [PERIOD - b + 1 for b, c in zip(after, following, strict=True) if b != c])


def switches(before, after, write, following, second):
    if type(write) is not int or not 0 < write < PERIOD:
        raise ValueError("register epoch")
    if type(second) is not int or not max(write, H) < second <= PERIOD:
        raise ValueError("second register epoch")
    lo, hi = window(before, after)
    valid = lo <= write <= hi and next_window(after, following) <= second
    events = {}
    correct = True
    for j, (a, b) in enumerate(zip(before, after, strict=True)):
        events_j = {0: a, write: b}
        if second < PERIOD:
            events_j[second] = following[j]
        result = pwm_cycle(events_j, half=H, first_hit=True)
        correct &= result["edges"] == [[a, 1], [PERIOD - b, 0]]
        for tick, value in result["edges"]:
            events.setdefault(tick, []).append((j, value))
    if correct != valid:
        raise ArithmeticError("first-hit proof fails")
    return correct, events


def period(i, z, before, after, write, following, second, k, *, diagnostic=False):
    valid, events = switches(before, after, write, following, second)
    if not valid and not diagnostic:
        raise ValueError("no first-hit schedule")
    points = sorted({0, H, PERIOD, *events})
    bits = [0, 0, 0]
    rows = []
    area = 0j
    for start, end in zip(points[:-1], points[1:], strict=True):
        for index, value in events.get(start, ()):
            bits[index] = value
        v = d.BUS * complex(*clarke(*bits)[:2])
        dt = (end - start) * TICK
        i = d.hold(i, v, dt)
        z = d.exact(z, v, dt)
        area += v * (end - start)
        rows.append(
            dict(
                k=k,
                start=start,
                end=end,
                time_s=k * d.T + start * TICK,
                write=write,
                second=second,
                a=bits[0],
                b=bits[1],
                c=bits[2],
                d_v=v.real,
                q_v=v.imag,
                next_d_a=i.real,
                next_q_a=i.imag,
                exact_d_a=z.real,
                exact_q_a=z.imag,
                gap_a=abs(i - z),
            )
        )
    target = d.BUS * complex(
        *clarke(*((PERIOD - a - b) / PERIOD for a, b in zip(before, after, strict=True)))[:2]
    )
    deviation = abs(area / PERIOD - target)
    if valid and (deviation > 1e-12 or any(bits)):
        raise ArithmeticError("carrier integral mismatch")
    return i, z, rows, deviation


def transition(before, after, following):
    lo, hi = window(before, after)
    if lo <= 1 or hi >= PERIOD - 1:
        raise ArithmeticError("transition lacks both counterexamples")
    # Exhaustive digital event check at one command transition, no plant sweep.
    hits = [
        write for write in range(1, PERIOD) if switches(before, after, write, following, PERIOD)[0]
    ]
    if hits != list(range(lo, hi + 1)):
        raise ArithmeticError("wrong write interval")
    next_low = next_window(after, following)
    later = [n for n in range(H + 1, PERIOD + 1) if switches(before, after, H, following, n)[0]]
    if later != list(range(next_low, PERIOD + 1)):
        raise ArithmeticError("wrong preload interval")
    rows = []
    trace = []
    pairs = [(w, PERIOD) for w in (lo - 1, lo, hi, hi + 1)] + [(H, next_low - 1), (H, next_low)]
    for write, second in pairs:
        i, _, segments, error = period(
            0j, 0j, before, after, write, following, second, 0, diagnostic=True
        )
        trace.extend(segments)
        rows.append(
            dict(
                write=write,
                second=second,
                valid=int(lo <= write <= hi and second >= next_low),
                d_a=i.real,
                q_a=i.imag,
                end_bits=sum(segments[-1][k] for k in "abc"),
                area_error_v=error,
                gap_a=max(x["gap_a"] for x in segments),
            )
        )
    return rows, trace


def run():
    lo, hi = root()
    domain = []
    for i, ref, literal in (
        (0j, 0.0, 0),
        (0j, lo - 1e-6, 0),
        (0j, hi + 1e-6, 0),
        (0j, 1.55, 0),
        (0j, math.pi / 2, 0),
        (1.2j, -1.2, 0),
        (1.2j, 1.2, 1),
    ):
        code, _ = gate(i, ref, "literal" if literal else "axis")
        domain.append(dict(d_a=i.real, q_a=i.imag, ref_q_a=ref, literal=literal, rejection=code))
    state = d.CurrentPIState()
    i = z = 0j
    pending = compares(0.0)
    samples, slots = [], []
    for k in range(17):
        ref = 1.2 if k < 16 else -1.2
        code, pred = gate(i, ref)
        if code:
            stop = dict(
                k=k,
                q_a=i.imag,
                d_a=i.real,
                ref_q_a=ref,
                reason=REASONS[code],
                error_a=ref - i.imag,
                pending=list(pending),
            )
            break
        v1, state, _ = d.pi_step(state, i.imag, ref, d.H)
        v2, state, _ = d.pi_step(state, pred, ref, d.H)
        after, following = compares(v1), compares(v2)
        start, end = window(pending, after)
        if k == 0:
            edges, edge_segments = transition(pending, after, following)
        # Both words are committed before the read-only midpoint instrument.
        x, z, segments, error = period(i, z, pending, after, H, following, PERIOD - 1, k)
        mid = next(s["next_q_a"] for s in segments if s["end"] == H)
        samples.append(
            dict(
                k=k,
                time_s=k * d.T,
                d_a=i.real,
                q_a=i.imag,
                ref_q_a=ref,
                estimate_a=pred,
                instrument_a=mid,
                word1_v=v1,
                word2_v=v2,
                issue_epoch=2 * k,
                down_epoch=2 * k + 1,
                next_up_epoch=2 * k + 2,
                lower=start,
                upper=end,
                low_after_adc=min(pending),
                write=H,
                second=PERIOD - 1,
                next_lower=next_window(after, following),
                old_a=pending[0],
                old_b=pending[1],
                old_c=pending[2],
                down_a=after[0],
                down_b=after[1],
                down_c=after[2],
                new_a=following[0],
                new_b=following[1],
                new_c=following[2],
                area_error_v=error,
            )
        )
        slots.extend(segments)
        i, pending = x, following
    else:
        raise ArithmeticError("unrejected reversal")
    return dict(
        tick_s=TICK,
        norm_a=NORM,
        y_a=Y,
        lower=lo,
        upper=hi,
        stop=stop,
        next_earliest=max(v["next_lower"] for v in samples),
        earliest=max(v["lower"] for v in samples),
        latest=min(v["upper"] for v in samples),
        low_ticks=min(v["low_after_adc"] for v in samples),
        max_gap_a=max(s["gap_a"] for s in slots + edges),
        max_midpoint_error_a=max(abs(r["instrument_a"] - r["estimate_a"]) for r in samples),
        reasons=list(REASONS),
    ), dict(
        domain=domain, edges=edges, edge_segments=edge_segments, samples=samples, segments=slots
    )
