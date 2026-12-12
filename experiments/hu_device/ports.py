"""Independent scalar port laws, tick balances and first-order thermal checks."""

import numpy as np

T = 50e-6
FIELDS = ("leg_ohm", "switch_w", "series_w", "junction_c", "board_c", "sink_c")


def worst(a):
    return float(np.max(np.abs(a)))


def require(ok, label):
    if not ok:
        raise ValueError(label)


def check_ports(vm, draw, ac, series, switch):
    err = worst(vm * draw - ac - series - switch)
    require(err <= 2e-9, "bridge power mismatch")
    return err


def thermal_residual(log):
    # Independent trapezoidal audit of the exact linear propagation.
    rel = log[:, 3:] - 25.0
    prev = np.vstack([np.zeros(3), rel[:-1]])
    j, b, s = ((prev + rel) / 2).T
    jb = (j - b) / 0.8
    bs = (b - s) / 1.2
    power = log[:, 1] + log[:, 2]
    rates = np.column_stack(((power - jb) / 0.5, (jb - bs - b / 2) / 25.0, (bs - s / 3) / 100.0))
    err = worst(rel - prev - T * rates)
    heat = worst(np.cumsum(T * (power - b / 2 - s / 3)) - rel @ np.array([0.5, 25.0, 100.0]))
    require(err <= 1e-8 and heat <= 2e-7, "junction, board or sink heat mismatch")
    return err, heat


def check_ticks(arm, z):
    log = np.column_stack([z[k] for k in FIELDS])
    require(np.isfinite(log).all() and np.all(log[:, :3] >= 0.0), "invalid loss")
    temp, heat = thermal_residual(log)
    amps = np.r_[0.0, np.hypot(z["id"], z["iq"])[:-1]]
    switch = 2.4 * amps if arm in ("both", "feedback", "delayed") else np.zeros_like(amps)
    leg = np.full_like(amps, 0 if arm == "anchor" else 0.02)
    if arm in ("feedback", "delayed"):
        leg *= 1.0 + 0.004 * np.r_[0.0, z["junction_c"][:-1] - 25.0]
    require(worst(leg - z["leg_ohm"]) < 1e-13, "wrong tick or frozen resistance")
    require(worst(switch - z["switch_w"]) < 1e-11, "wrong switching current")
    if arm == "anchor":
        require(worst(z["series_w"]) == 0, "loss in bypass")
    else:
        require(np.sum(z["series_w"]) > 0, "missing series loss")
    return dict(
        temperature_step_k=temp,
        device_balance_j=heat,
        conduction_j=float(T * np.sum(z["series_w"])),
        switching_j=float(T * np.sum(z["switch_w"])),
        device_j=float(T * np.sum(z["series_w"] + z["switch_w"])),
        peak_junction_c=float(np.max(z["junction_c"])),
        final_junction_c=float(z["junction_c"][-1]),
        final_r_ohm=float(z["leg_ohm"][-1]),
    )


def edge_ports(z, dt, vm, iab, phase, before, bridge, voltage, rails, tick):
    r = z["leg_ohm"][tick]
    sw = z["switch_w"][tick]
    m = (phase + before) / 2
    conduction = r * np.sum(m * m, axis=1)
    active = 1.5 * np.real(voltage * np.conj((iab[1:] + iab[:-1]) / 2))
    # From independent capacitor KCL, not just a replay of the shunt formula.
    end = z["edge_vdc_v"]
    feed = z["edge_source_a"] - z["edge_sink_a"] - 80e-6 * np.diff(end, prepend=10.8) / dt
    incoming = bridge + sw / vm
    require(worst((feed - incoming) * dt) < 3e-14, "device branch KCL")
    residual = check_ports(vm, incoming, active, conduction, sw)
    first = np.flatnonzero(np.r_[True, np.diff(tick) != 0])
    mean = np.add.reduceat(dt * conduction, first) / T
    agreement = worst(mean - z["series_w"])
    require(agreement <= 2e-8, "edge to tick conduction")
    require(
        worst(np.cumsum(dt * (vm * feed - active - conduction - sw))) <= 2e-7,
        "cumulative terminal energy",
    )
    return dict(
        port_error_w=residual,
        mean_error_w=agreement,
        terminal_j=float(dt @ active),
        dc_draw_j=float(dt @ (vm * feed)),
        peak_drop_v=worst(r[:, None] * m),
    )
