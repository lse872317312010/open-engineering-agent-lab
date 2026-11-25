"""Complementary bridge blanking, synchronous conduction and three phase-current offsets."""

import math

import numpy as np

from oeal.transforms import clarke


def validate(settings, period):
    keys = {"deadtime_ns", "on_resistance_ohm", "diode_drop_v", "offset_abc_a"}
    if not isinstance(settings, dict) or set(settings) - {"zero_abc_a"} != keys:
        raise ValueError(
            "bridge requires deadtime_ns, on_resistance_ohm, diode_drop_v, offset_abc_a"
        )
    offsets = settings["offset_abc_a"]
    if not isinstance(offsets, list) or len(offsets) != 3:
        raise ValueError("use three phase-current offsets")
    zero = settings.get("zero_abc_a", [0.0, 0.0, 0.0])
    if not isinstance(zero, list) or len(zero) != 3:
        raise ValueError("use three phase-current zero estimates")
    values = [settings[k] for k in ("deadtime_ns", "on_resistance_ohm", "diode_drop_v")]
    if any(type(x) not in (float, int) or not math.isfinite(x) for x in [*values, *offsets, *zero]):
        raise ValueError("bridge parameters must be finite numbers")
    if min(values) < 0 or values[0] * 1e-9 >= period / 2:
        raise ValueError("use nonnegative device parameters and dead time below half a PWM cycle")


def pole_voltages(command, blank, amps, bus, settings):
    # Positive current flows from the bridge into the motor. While both transistors
    # are off it draws from the low-side diode. Sign is held over this integration step.
    amps = np.asarray(amps)
    ideal = np.asarray(command) * bus
    on = ideal - settings["on_resistance_ohm"] * amps
    vf = settings["diode_drop_v"]
    floating = np.where(amps > 0, -vf, np.where(amps < 0, bus + vf, ideal))
    return np.where(blank, floating, on)


def gated_intervals(intervals, physical):
    """Match motulator's upper-gate and blanking states to its pre-blanking command."""
    if physical is None:
        for h, command, voltage in intervals:
            yield h, command, voltage, None
        return
    ideal = list(intervals)
    ends = np.cumsum([row[0] for row in ideal])
    index = 0
    time = 0.0
    previous = None
    last_voltage = None
    duration = 0.0
    durations, states = physical
    for h, (upper, blank) in zip(durations, states, strict=True):
        if h == 0:
            continue
        midpoint = time + h / 2
        while index + 1 < len(ideal) and midpoint >= ends[index]:
            index += 1
        _, command, voltage = ideal[index]
        if h > 1e-15 and not np.array_equal(upper, np.asarray(command) * (1 - blank)):
            raise ValueError("ideal and physical PWM clocks disagree")
        key = (command, tuple(int(x) for x in blank))
        if previous is not None and key != previous:
            yield duration, previous[0], last_voltage, previous[1]
            duration = 0.0
        previous, last_voltage = key, voltage
        duration += h
        time += h
    if previous is not None:
        yield duration, previous[0], last_voltage, previous[1]


def sensed_ab(true_ab, offset_abc):
    return true_ab + np.asarray(clarke(*offset_abc)[:2])
