"""Lan. Necessary q bounds and simultaneous two-channel ADC feasibility."""

import math
from dataclasses import replace

from benchmarks import ab5_lan as l

# One representative of three identical reset pairs at each level in AB5.
PILOTS = {
    1: (
        "early",
        "2df0628ffbc5b8889ff151e55df685b6374870f1faac2501ae248dfa886f0ff8",
        ((46, 258), (95, 250), (142, -69), (64, 360), (131, 349), (196, -95)),
    ),
    2: (
        "loss",
        "34641f7044302016c71bda897fa4d79ea88d684761c813bcb656a9bc3d4b11f5",
        ((32, 157), (61, 132), (88, -67), (47, 184), (92, 149), (133, -93)),
    ),
}
LSB = l.adc.LSB
T = l.T
ROOT = math.sqrt(3)
RESOLUTION = 1e-11
PAD = 1e-13


def unpack(index):
    name, _, codes = PILOTS[index]
    ticks, gain, _ = l.PILOTS[name]
    rise = T + l.adc.LATENCY - ticks / l.adc.TB
    levels = tuple(complex(a, b * gain) for a, b in zip(*l.lan.LEVELS[index], strict=True))
    return l.lan.MOTORS[index], rise, levels, codes


def ratio_inverse(rise, r, ratio):
    """Invert the decreasing function of x=RT/L, with no finite prior on L."""
    if not (0 < rise <= T and 0 < ratio < T / rise and r > 0):
        raise ValueError("ratio outside positive finite range")

    def f(x):
        return math.expm1(-x) * math.exp(-x * rise / T) / math.expm1(-x * rise / T)

    a, b = 0.0, 1.0
    while f(b) > ratio:
        b *= 2
    for _ in range(70):
        x = (a + b) / 2
        if f(x) > ratio:
            a = x
        else:
            b = x
    return r * T / b


def q_bounds(rise, r, codes, jitter):
    if not 0 < rise - jitter <= rise + jitter <= T:
        raise ValueError("uncertain aperture crosses a segment boundary")
    lo, hi = 0.0, None
    for offset in (0, 3):
        # Individual q uncertainty is 1.5 codes of ia+2*ib.
        p, z = (a + 2 * b for a, b in codes[offset : offset + 2])
        if min(p, z) <= 1.5:
            raise ValueError("unresolved positive pair")
        lower, upper = (z - 1.5) / (p + 1.5), (z + 1.5) / (p - 1.5)
        lo = max(lo, ratio_inverse(rise - jitter, r, lower) - 1e-14)
        if upper < T / (rise + jitter):
            cap = ratio_inverse(rise + jitter, r, upper) + 1e-14
            hi = min(hi or cap, cap)
    if hi is not None and hi <= lo:
        raise ValueError("inconsistent q bounds")
    return lo, hi


def strips(r, u, j, codes, pmin, pmax):
    """Affine shunt currents = intercept + slope * exp(-Rt/L) in slot j."""
    d, q = u.real / r, u.imag / r
    a, b = codes
    if max(a, b) >= 2047 or min(a, b) <= -2048 or j not in (0, 1, 2):
        raise ValueError("unsupported slot or ADC rail")
    const = (1.0, 0.0, -1.0)[j]
    q0, q1 = ((-1.0, -1.0), (1 - pmax, 1 - pmin), (1 + pmin - pmax**2, 1 + pmax - pmin**2))[j]
    for code, offset, low, high in (
        (a, d, -d * pmax**j, -d * pmin**j),
        (
            b,
            (ROOT * q * const - d) / 2,
            (ROOT * q * q0 + d * pmin**j) / 2,
            (ROOT * q * q1 + d * pmax**j) / 2,
        ),
    ):
        if low <= 0 <= high:
            raise ValueError("zero sensitivity in ADC strip")
        sign = 1 if low > 0 else -1
        limits = []
        for edge in (code - 0.5 * sign, code + 0.5 * sign):
            v = edge * LSB - offset
            limits.append((min(v / low, v / high), max(v / low, v / high)))
        yield tuple(limits)


def intersect(r, t, jitter, u, j, codes, lo, hi):
    # Lower and upper bounds on the same y, including a shared ADC aperture.
    def pole(at, h):
        return math.exp(-r * at / h)

    time = tuple((pole(at, lo), pole(at, hi)) for at in (t + jitter, t - jitter))
    bounds = [time, *strips(r, u, j, codes, pole(T, lo), pole(T, hi))]
    lower = max(x[0][0] for x in bounds)
    upper = min(x[1][1] for x in bounds)
    if lower > upper + PAD:
        return -1, 0.0
    # Each interval already contains its own lower endpoint. This matters
    # for a zero-width timing interval, which moves with L.
    inside = all(
        a[0][1] < b[1][0] - PAD
        for m, a in enumerate(bounds)
        for n, b in enumerate(bounds)
        if m != n
    )
    return int(inside), (lower + upper) / 2


def cover(index, jitter):
    motor, t, levels, codes = unpack(index)
    r = motor.stator_resistance_ohm
    qlo, qhi = q_bounds(t, r, codes, jitter)
    if qhi is None:
        raise ValueError("unbounded q interval")
    todo = [(qlo, qhi)]
    rows = []
    while todo:
        lo, hi = todo.pop()
        state = min(
            intersect(r, t, jitter, levels[k // 3], k % 3, ab, lo, hi)[0]
            for k, ab in enumerate(codes)
        )
        if state or hi - lo <= RESOLUTION:
            rows.append(dict(low_h=lo, high_h=hi, classification=state))
        else:
            mid = (hi + lo) / 2
            todo.extend(((mid, hi), (lo, mid)))
    inner = [x for x in rows if x["classification"] > 0]
    outer = [x for x in rows if x["classification"] >= 0]
    if not inner or not outer:
        raise ArithmeticError("no certified code aliases")
    gaps = sum(x["high_h"] - x["low_h"] for x in rows if x["classification"] == 0)
    return dict(
        q_low_h=qlo,
        q_high_h=qhi,
        inner_low_h=inner[0]["low_h"],
        inner_high_h=inner[-1]["high_h"],
        outer_low_h=outer[0]["low_h"],
        outer_high_h=outer[-1]["high_h"],
        unresolved_h=gaps,
        jitter_s=jitter,
        nominal_aperture_s=t,
    ), rows


def witness(index, jitter, lq):
    """Existence construction, not a timing estimator. No ADC from the plant is fed back."""
    m, t, levels, codes = unpack(index)
    motor = replace(m, d_inductance_h=lq, q_inductance_h=lq)
    r = m.stator_resistance_ohm
    rows = []
    for k, ab in enumerate(codes):
        slot = k % 3
        if slot == 0:
            i = z = 0j
        level = levels[k // 3]
        flag, y = intersect(r, t, jitter, level, slot, ab, lq, lq)
        if flag != 1:
            raise ValueError("not inside the feasible cells")
        at = -lq * math.log(y) / r if jitter else t
        if abs(at - t) > jitter + 1e-14:
            raise ArithmeticError("aperture outside declared interval")
        u = complex(level.real, level.imag * (1 - slot))
        adc = l.hold(i, u, at, motor)
        truth = l.d.exact(z, u, at, motor)
        i = l.hold(adc, u, T - at, motor)
        z = l.d.exact(z, u, T, motor)
        a, b, _ = l.sample(adc)
        if (a, b) != ab or l.sample(truth)[:2] != ab:
            raise ArithmeticError("codes distinguish this candidate")
        rows.append(
            dict(
                level_index=k // 3,
                slot=slot,
                lq_h=lq,
                phase_s=at,
                error_s=at - t,
                d_v=u.real,
                q_v=u.imag,
                adc_a=a,
                adc_b=b,
                d_a=adc.real,
                q_a=adc.imag,
                exact_d_a=truth.real,
                exact_q_a=truth.imag,
                gap_a=max(abs(truth - adc), abs(i - z)),
            )
        )
    return rows


def bipolar_check(index):
    """Separate quantization sensitivity from the exact, common-time identity."""
    motor, t, levels, codes = unpack(index)
    r = motor.stator_resistance_ohm
    p = math.exp(-r * T / motor.q_inductance_h)
    y = math.exp(-r * t / motor.q_inductance_h)
    size = (levels[1].imag - levels[0].imag) / r
    exact = [size * v for v in (1 - y, (1 - p) * y, -1 + (1 + p - p**2) * y)]
    total = [a + 2 * b for a, b in codes]
    counts = [v - u for u, v in zip(total[:3], total[3:], strict=True)]
    old = l.bipolar([n * LSB / ROOT for n in counts], r)
    ideal = l.bipolar(exact, r)
    if abs(ideal - motor.q_inductance_h) > 1e-14:
        raise ArithmeticError("common-aperture cancellation")
    return dict(
        previous_bipolar_h=old,
        analog_bipolar_h=ideal,
        ideal_counts=[v * ROOT / LSB for v in exact],
        observed_counts=counts,
        true_pole=p,
        code_pole=(counts[0] + counts[2]) / counts[1],
        relative_condition=1 / abs(math.log(p)),
    )


def run():
    metrics, traces = {}, {}
    for index, (name, source, _) in PILOTS.items():
        motor, _, _, _ = unpack(index)
        check = bipolar_check(index)
        old = check["previous_bipolar_h"]
        for tag, jitter in (("clock", 0.0), ("jitter", 0.5e-6)):
            key = f"m{index}_{tag}"
            result, traces[key + "_boxes"] = cover(index, jitter)
            lo, hi = result["inner_low_h"], result["inner_high_h"]
            inner = [x for x in traces[key + "_boxes"] if x["classification"] > 0]
            if any(x["high_h"] != y["low_h"] for x, y in zip(inner[:-1], inner[1:], strict=True)):
                raise ArithmeticError("disconnected inner cover")
            gaps = []
            for suffix, u in (("left", 0.1), ("right", 0.9)):
                raw = witness(index, jitter, lo + u * (hi - lo))
                traces[key + "_" + suffix] = raw
                gaps.extend(x["gap_a"] for x in raw)
            metrics[key] = (
                result
                | check
                | dict(
                    source_csv=source,
                    case=name,
                    truth_h=motor.q_inductance_h,
                    old_excluded=not result["q_low_h"] <= old <= result["q_high_h"],
                    max_gap_a=max(gaps),
                )
            )
    return metrics, traces
