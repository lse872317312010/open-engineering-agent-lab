"""Verify logged gate timing, pole voltages and controller measurements independently."""

import math

import numpy as np

from oeal.transforms import clarke, park


def audit(case, control, field, sensor):
    if "bridge" not in case:
        return {}
    device = case["bridge"]
    bus = case["dc_bus_v"]
    current = np.column_stack([field[f"i_{p}_a"] for p in "abc"])
    start = np.vstack((np.zeros(3), current[:-1]))
    gates = np.column_stack([field[f"gate_{p}"] for p in "abc"])
    blank = np.column_stack([field[f"blank_{p}"] for p in "abc"])
    if not np.isin(gates, [0, 1]).all() or not np.isin(blank, [0, 1]).all():
        raise ValueError("invalid gate or blanking bit")
    t = field["start_s"]
    until = np.full(3, -math.inf)
    for i in range(len(t)):
        if i:
            until[gates[i] != gates[i - 1]] = t[i] + device["deadtime_ns"] * 1e-9
        midpoint = t[i] + 0.5 * field["dwell_s"][i]
        if np.any((until > midpoint) != blank[i]) and field["dwell_s"][i] > 1e-14:
            raise ValueError("independent complementary blanking clock differs")
        if np.any((until > t[i] + 1e-14) & (until < field["end_s"][i] - 1e-14)):
            raise ValueError("unsplit blanking transition")
    expected = bus * gates - start * device["on_resistance_ohm"]
    diode = np.where(start < 0, bus + device["diode_drop_v"], -device["diode_drop_v"])
    expected = np.where(blank.astype(bool), np.where(start == 0, bus * gates, diode), expected)
    poles = np.column_stack([field[f"pole_{p}_v"] for p in "abc"])
    ab = np.asarray([clarke(*p)[:2] for p in expected])
    actual = np.column_stack([field["v_alpha_v"], field["v_beta_v"]])
    ix = np.r_[0, np.flatnonzero(np.diff(field["tick"])) + 1]
    if len(ix) != len(control) or not np.array_equal(sensor["tick"], control["tick"]):
        raise ValueError("sampled current clock mismatch")
    sensed = start[ix] + device["offset_abc_a"] - device.get("zero_abc_a", 0.)
    dq = np.asarray(
        [
            park(*clarke(*p)[:2], angle)
            for p, angle in zip(sensed, sensor["read_electrical_rad"], strict=True)
        ]
    )
    measured = np.column_stack([control["id_start_a"], control["iq_start_a"]])
    errors = dict(
        pole_v=float(np.max(abs(poles - expected))),
        voltage_ab_v=float(np.max(abs(actual - ab))),
        current_dq_a=float(np.max(abs(dq - measured))),
    )
    if max(errors.values()) > 1e-10:
        raise ValueError(f"independent bridge replay mismatch: {errors}")
    return errors
