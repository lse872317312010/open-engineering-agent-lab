"""Reconstruct the applied voltage from all six duties, then verify control memory."""

import math

import numpy as np
from basis import CFG, POLICIES, b, require
from reference import field, valid_table

FLAGS = ("charged", "trigger", "horizon")


def physics(t, z):
    core = {k: a for k, a in z.items() if k not in FLAGS}
    valid_table(t, core)
    for name in FLAGS:
        a = z.get(name)
        require(a is not None and a.dtype.str == "|u1" and a.shape == (t.ticks,), name + " flag")
    v = b.independent()
    errors = {}

    def check(name, value, budget):
        errors[name] = float(np.max(abs(value)))
        require(errors[name] <= b.BUDGET[budget], name + " residual")

    def amps(name, value):
        check(name, value, "hold_current_a")

    def volts(name, value):
        check(name, value, "command_v")

    duties = np.array([np.column_stack([z["duty0_" + p], z["duty1_" + p]]).ravel() for p in "abc"])
    tol = b.BUDGET["duty_abs"]
    require(duties.min() >= -tol and duties.max() <= 1 + tol, "invalid rail")
    check("centering", duties.min(axis=0) + duties.max(axis=0) - 1, "duty_abs")
    rotation = np.exp(2j * math.pi / 3)
    stationary = 2 * CFG["bus_v"] / 3 * np.array([1, rotation, rotation.conjugate()]) @ duties
    omega = t.hz * math.tau
    elapsed = CFG["period_s"] / 2 * np.arange(t.ticks * 2)
    recovered = stationary * np.exp(-1j * omega * elapsed)
    applied = np.column_stack([field(z, "v0"), field(z, "v1")]).ravel()
    volts("duty_voltage_v", recovered - applied)
    check("duty_fraction", abs(recovered - applied) / CFG["bus_v"], "duty_abs")
    requests = np.column_stack([field(z, "pending"), field(z, "u1")]).ravel()
    radius = CFG["bus_v"] / math.sqrt(3)
    desired = np.array([v.clip(word, radius) for word in requests])
    volts("bus_v", applied - desired)
    mask = abs(requests) > radius + b.BUDGET["clip_epsilon_v"]
    flags = np.column_stack([z["clip0"], z["clip1"]]).ravel()
    require(np.array_equal(flags, mask), "clip transitions")

    i, mid, end = (field(z, k) for k in ("i", "mid", "end"))
    amps("continuity_a", i - np.r_[0j, end[:-1]])
    g, c, d = v.plant(CFG, t.hz, t.scale)
    before = np.column_stack((i, mid)).ravel()
    after = np.column_stack((mid, end)).ravel()
    amps("physical_a", after - g * before - c * recovered - d)
    # Reconstruct the currents from stationary waveforms at both clock origins.
    age = t.age_ns * 1e-9
    raw = field(z, "raw")
    f, b0, q = v.plant(dict(CFG, period_s=CFG["period_s"] - 2 * age), t.hz, t.scale)
    amps("raw_a", raw - np.r_[0j, f * mid[:-1] + b0 * recovered[1:-1:2] + q])
    past = stationary[1:-1:2] * np.exp(-1j * omega * z["sample_ns"][1:] * 1e-9)

    def project(scale):
        a, u, off = v.plant(dict(CFG, period_s=2 * age), t.hz, scale)
        return np.r_[0j, a * raw[1:] + u * past + off]

    amps("rest_a", i - project(t.scale))
    amps("feedback_a", field(z, "seen") - (project(1) if t.predicted else raw))
    return errors


def command(t, z, policy, tune):
    v = b.independent()
    ref = v.Reference(CFG, t.hz, t.scale if t.bias == "calibrated" else 1, POLICIES[policy], tune)
    if policy in ("bounded", "edge"):
        # With a calibrated bias its value changes, the nominal dynamic maps do not.
        planner = v.Reachability(CFG, t.hz, 1, ref.eq)
    seen, mem, err, queued, first, second = (
        field(z, k) for k in ("seen", "mem", "err", "pending", "u1", "u2")
    )
    require(abs(mem[0]) + abs(err[0]) <= 1e-12, "uninitialized command")
    queue_error = float(max(abs(queued - np.r_[ref.eq, second[:-1]])))
    require(queue_error <= b.BUDGET["command_v"], "pending word mismatch")
    expected = np.zeros((t.ticks, 4), dtype=complex)
    reason = 0
    limited = False
    for k in range(t.ticks):
        target = 1j * z["q_ref"][k]
        state = np.array([seen[k], mem[k], err[k], queued[k] - ref.eq])
        a, c, next_mem = ref.issued(state, target)
        u1, u2 = a[0], c[0]
        next_err = target - seen[k]
        over = max(abs(u1), abs(u2)) > ref.limit + b.BUDGET["clip_epsilon_v"]
        limited = limited or bool(over and target)
        require(z["charged"][k] == limited, "wrong pulse clipping history")
        if k >= t.release and not reason:
            if limited and policy in ("bounded", "edge"):
                reason = 1
            elif policy == "edge" and over:
                reason = 2
        require(z["trigger"][k] == reason, "wrong trigger or lost latch")
        horizon = 0
        if reason:
            pending = v.clip(queued[k], ref.limit)
            u1, u2, horizon, *_ = planner.allocate(seen[k], pending)
            next_mem = next_err = 0j
        require(z["horizon"][k] == horizon, "nominal horizon mismatch")
        expected[k] = (u1, u2, next_mem, next_err)
    checks = dict(
        u1_v=abs(first - expected[:, 0]),
        u2_v=abs(second - expected[:, 1]),
        memory_v=abs(mem[1:] - expected[:-1, 2]),
        previous_a=abs(err[1:] - expected[:-1, 3]),
    )
    out = dict(queued_v=queue_error)
    for name, diff in checks.items():
        out[name] = float(max(diff))
        require(
            out[name] <= b.BUDGET["command_v" if name.endswith("_v") else "hold_current_a"],
            "wrong " + name,
        )
    return out
