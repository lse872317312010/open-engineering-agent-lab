"""Check every off-grid ADC sample against physical equations and its own dwell."""

import numpy as np
from audit import abc, close, unpack, worst
from audit_design import field
from clock_check import COUNT, owners, schedule
from paired import CFG, check

SIGNALS = ("ia", "ib", "bus", "theta", "speed", "tw", "tc")
SOURCE = ("ia_a", "ib_a", "vdc_v", "theta_rad", "speed_rad_s", "tw_c", "tc_c")


def validate(c, z, grid):
    schedule(c.profile, z)
    owners(z)
    stamp = z["adc_time_ns"]
    expected = np.r_[0, np.arange(1, COUNT) * 50e-6 - 25e-6]
    close(z["sample_s"], expected, 2e-15, "unshifted encoder")
    # Reconstruct the exact edge lattice independently of the capture routine.
    unit = 25e-6 / 204800
    end = np.rint(z["edge_end_s"] / unit).astype(np.int64)
    targets = stamp[1:] * 204800 // 25000
    edge = np.searchsorted(end, targets)
    check(np.array_equal(z["probe_edge"], np.r_[-1, edge]), "ADC bracket")
    check(np.all(edge > 0) and np.all(edge < len(end)), "invalid ADC bracket")
    check(np.array_equal(z["edge_half"][edge] // 2, np.arange(COUNT - 1)), "wrong capture interval")
    init = [0, 0, CFG["bus_v"], np.deg2rad(c.setup["angle_deg"]), c.setup["initial_rad_s"], 55, 25]
    partial = end[edge] != targets
    exact = edge[~partial]
    for name, source, value in zip(SIGNALS, SOURCE, init, strict=True):
        data = z["probe_" + name]
        check(data.shape == (COUNT,) and abs(data[0] - value) < 1e-14, "initial probe")
        check(np.array_equal(data[1:][~partial], z["edge_" + source][exact]), "on-grid " + name)
    summary = dict(
        partial_count=int(partial.sum()),
        flux_wb=0.0,
        momentum_rad_s=0.0,
        charge_c=0.0,
        thermal_k=0.0,
        angle_rad=0.0,
    )
    if not np.any(partial):
        return summary
    mark = edge[partial]
    left = mark - 1
    h = (targets[partial] - end[left]) * unit
    check(np.all(h > 0) and np.all(h < (end[mark] - end[left]) * unit), "noncausal aperture")
    ia, ib, bus, theta, w, tw, tc = [z["probe_" + k][1:][partial] for k in SIGNALS]
    ia0, ib0, v0, t0, w0, tw0, tc0 = [z["edge_" + k][left] for k in SOURCE]
    iab = ia + 1j * (ia + 2 * ib) / np.sqrt(3)
    iab0 = ia0 + 1j * (ia0 + 2 * ib0) / np.sqrt(3)
    phase = abc(iab)
    before = abc(iab0)
    rot = np.exp(1j * (grid.zero + 4 * theta))
    mapped = field(grid, theta, iab / rot, shifts=c.shifts)
    flux = rot * (mapped[:, 0] + 1j * mapped[:, 1])
    old = z["edge_flux_alpha_wb"][left] + 1j * z["edge_flux_beta_wb"][left]
    rails = unpack(z["edge_rails"][mark])
    vm = (v0 + bus) / 2
    voltage = vm * 2 / 3 * (rails @ np.exp(2j * np.pi * np.arange(3) / 3))
    wm = (w0 + w) / 2
    tm, cm = (tw0 + tw) / 2, (tc0 + tc) / 2
    resistance = 0.3 * (1 + 0.00393 * (tm - 25))
    iDC = np.sum(rails * (phase + before) / 2, axis=1)
    current = np.maximum(0, 10.8 - vm) - np.maximum(0, (vm - 12) / 2) - iDC
    heat = resistance * np.sum((phase**2 + before**2) / 2, axis=1)
    transfer = (tm - cm) / 0.8
    net = (z["edge_torque_nm"][left] + mapped[:, 3]) / 2 - z["load_nm"][:-1][partial] - 1e-5 * wm
    summary.update(
        flux_wb=worst(flux - old - h * (voltage - resistance * (iab + iab0) / 2)),
        momentum_rad_s=worst(w - w0 - h * net / c.plant_j_kg_m2),
        angle_rad=worst(theta - t0 - h * wm),
        charge_c=worst(80e-6 * (bus - v0) - h * current),
        thermal_k=max(
            worst(tw - tw0 - h * (heat - transfer) / 60),
            worst(tc - tc0 - h * (transfer - (cm - 25) / 2) / 200),
        ),
    )
    bounds(summary)
    return summary


def bounds(info):
    for key, limit in dict(
        flux_wb=3e-10, momentum_rad_s=3e-7, angle_rad=2e-13, charge_c=3e-14, thermal_k=2e-11
    ).items():
        check(0 <= info[key] <= limit, "probe " + key)
