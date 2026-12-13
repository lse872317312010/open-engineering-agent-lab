"""Reconstruct each stored transition without calling a producer or using its coefficients."""

import math

import numpy as np
from binding import BASE, BUDGET, independent, require


def field(z, key):
    return z[key + "_d"] + 1j * z[key + "_q"]


def valid_table(t, z):
    types = dict(
        tick="<i4",
        owner0="<i4",
        owner1="<i4",
        sample_ns="<i8",
        t_ns="<i8",
        clip0="|u1",
        clip1="|u1",
        q_ref="<f8",
    )
    for key in "end err i mem mid pending raw seen u1 u2 v0 v1".split():
        types.update({key + "_" + axis: "<f8" for axis in "dq"})
    types.update({"duty" + n + "_" + p: "<f8" for p in "abc" for n in "01"})
    require(z.keys() == types.keys(), "wrong raw channel list")
    for k, dtype in types.items():
        a = z[k]
        require(
            a.shape == (t.ticks,) and a.dtype.str == dtype and np.isfinite(a).all(), "column: " + k
        )
    k = np.arange(t.ticks, dtype=np.int64)
    ns = round(BASE["period_s"] * 1e9)
    require(np.array_equal(z["tick"], k) and np.array_equal(z["t_ns"], k * ns), "tick clock")
    origin = np.maximum(0, k * ns - t.age_ns)
    require(np.array_equal(z["sample_ns"], origin), "aperture time")
    require(np.array_equal(z["owner0"], k - 1) and np.array_equal(z["owner1"], k), "word owner")
    demand = np.where((BASE["pre_ticks"] <= k) & (k < t.release), t.target_a, 0.0)
    require(np.array_equal(z["q_ref"], demand), "pulse schedule")


def validate(t, z):
    valid_table(t, z)
    v = independent()
    residuals = {}

    def check(key, error, limit="hold_current_a"):
        metric = float(np.max(np.abs(error)))
        residuals[key] = metric
        require(metric <= BUDGET[limit], f"{key}: {metric:.6g}")

    def volts(key, error):
        check(key, error, "command_v")

    i, mid, end = (field(z, k) for k in ("i", "mid", "end"))
    raw, seen, mem, err = (field(z, k) for k in ("raw", "seen", "mem", "err"))
    queued, u1, u2 = (field(z, k) for k in ("pending", "u1", "u2"))
    true = v.Reference(BASE, t.hz, t.scale, "hu_dual", 1000.0)
    controller = v.Reference(
        BASE, t.hz, t.scale if t.bias == "calibrated" else 1, "hu_dual", 1000.0
    )
    check("continuity_a", i - np.r_[0j, end[:-1]])
    volts("queue_v", queued - np.r_[controller.eq, u2[:-1]])
    # Verify against the circular disk in local dq axes, then check independent
    # centered common-mode reconstruction in the stationary axes at each latch.
    requests = np.column_stack([queued, u1]).ravel()
    applied = np.column_stack([field(z, "v0"), field(z, "v1")]).ravel()
    disk = np.array([v.clip(x, true.limit) for x in requests])
    volts("bus_v", applied - disk)
    flags = np.column_stack([z["clip0"], z["clip1"]]).ravel()
    require(
        np.array_equal(flags, abs(requests) > true.limit + BUDGET["clip_epsilon_v"]),
        "clipping mismatch",
    )
    omega = math.tau * t.hz
    h = BASE["period_s"] / 2
    ab = disk * np.exp(1j * omega * (np.arange(t.ticks * 2) * h))
    a, b = ab.real, math.sqrt(3) * ab.imag
    abc = np.array([a, (b - a) / 2, (-b - a) / 2])
    duty = np.array([np.column_stack([z["duty0_" + p], z["duty1_" + p]]).ravel() for p in "abc"])
    centered = abc - (abc.max(axis=0) + abc.min(axis=0)) / 2
    check("duty", duty - (0.5 + centered / BASE["bus_v"]), "duty_abs")
    require(
        duty.min() >= -BUDGET["duty_abs"] and duty.max() <= 1 + BUDGET["duty_abs"], "duty range"
    )
    check("first_a", mid - (true.g * i + true.b * disk[::2] + true.d))
    check("second_a", end - (true.g * mid + true.b * disk[1::2] + true.d))

    # A different time origin and a matrix exponential for each subinterval.
    # Both use only the voltage already held in the previous second interval.
    age = t.age_ns * 1e-9
    left = h - age
    f, c, p = v.plant(dict(BASE, period_s=2 * left), t.hz, t.scale)
    last = disk[1::2][:-1]
    check("raw_a", raw - np.r_[0j, f * mid[:-1] + c * last + p])
    prior = last * np.exp(-1j * omega * left)
    g, b, d = v.plant(dict(BASE, period_s=2 * age), t.hz, t.scale)
    check("split_a", i[1:] - (g * raw[1:] + b * prior + d))
    if t.predicted:
        g, b, d = v.plant(dict(BASE, period_s=2 * age), t.hz, 1)
        expected = np.r_[0j, g * raw[1:] + b * prior + d]
    else:
        expected = raw
    check("seen_a", seen - expected)
    ref = 1j * z["q_ref"]
    check("error_state_a", err - np.r_[0j, ref[:-1] - seen[:-1]])
    # Re-evaluate both command rows for *every* tick, including the last U2
    # that never gets to the bridge. Local checks do not integrate roundoff.
    state = np.column_stack([seen, mem, err, queued - controller.eq])
    words = np.empty((t.ticks, 3), dtype=complex)
    for k, (x, r) in enumerate(zip(state, ref, strict=True)):
        first, second, next_mem = controller.issued(x, r)
        words[k] = first[0], second[0], next_mem
    volts("u1_v", words[:, 0] - u1)
    volts("u2_v", words[:, 1] - u2)
    volts("memory_v", mem - np.r_[0j, words[:-1, 2]])
    return residuals
