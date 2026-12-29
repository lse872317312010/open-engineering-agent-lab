"""Synthetic drive → power windows → native RC and Sheng Eq. (4), without learned maps."""

import csv
import json
from hashlib import sha256
from math import fsum

import numpy as np

from experiments.track_f.sheng.model import _descriptor, eq4
from oeal.models import MotorParameters
from oeal.multiphysics import ThermalParameters, losses
from oeal.multirate import ThermalWindowClock
from oeal.refined_thermal import CAPACITIES, LINKS, NAMES, ThermalNetwork
from oeal.studies import run_study
from oeal.thermal_observation import assess_temperature_observations

ACTIVE, BOUNDARY = [0, 1, 3, 4], [2, 5]


def _heat(powers):
    copper, device = powers
    return np.array([copper, 0.0, 0.0, device, 0.0, 0.0])


class _Sink:
    """Convert ThermalWindowClock factors back to watts, without rescaling heat."""

    def __init__(self, dt_s, ambient_c, scales):
        self.dt_s, self.scales = dt_s, scales
        self.rc = ThermalNetwork(dt_s, ambient_c)

    def step_average(self, factors):
        return self.rc.advance(_heat(self.scales * factors))


def _write(path, units, rows):
    with path.open("x", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(units)
        w.writerows(rows)


def _cumulative(rate, period):
    return np.vstack([np.zeros(2), np.cumsum((rate[1:] + rate[:-1]) * (period / 2), axis=0)])


def _driver(output, study, dt):
    """Log native control rows. Compare sampled losses with the driver storage balance."""
    stream = study["streams"]["control"]
    data = np.asarray(stream["samples"])
    names = stream["columns"]
    ctx = study["context"]
    control = ctx["control"]
    thermal = ThermalParameters(**ctx["thermal"])
    motor = MotorParameters(**ctx["motor"])
    t = data[:, 0]
    if (stream["sample_semantics"] != "control_ticks_and_endpoint"
            or names[0] != "time_s" or not np.isfinite(data).all()
            or len(t) != round(control["duration_s"] / dt) + 1
            or not np.allclose(t, np.arange(len(t)) * dt, atol=1e-14, rtol=0)):
        raise ValueError("native study clock mismatch")
    p = data[:, [names.index("copper_w"), names.index("board_loss_w")]]
    if np.any(p < 0) or np.any(data[:, names.index("tripped")]):
        raise ValueError("unexpected native loss or trip")
    i = np.hypot(data[:, names.index("id_a")], data[:, names.index("iq_a")])
    tw, tc, tb = (data[:, names.index(k + "_c")] for k in ("winding", "case", "board"))
    r = motor.stator_resistance_ohm * (1 + thermal.copper_alpha_per_k * (tw - 25))
    independently = np.c_[1.5 * r * i**2, 1.5 * thermal.rds_ohm * i**2
                          + thermal.switching_j_per_a * thermal.switching_hz * i]
    # The joint gives instantaneous power, not a solver-integrated energy state.
    energy = _cumulative(p, dt)
    flow = np.c_[(tw - tc) / thermal.winding_case_k_per_w,
                 (tb - tc) / thermal.board_case_k_per_w
                 + (tb - thermal.ambient_c) / thermal.board_ambient_k_per_w]
    storage = np.c_[thermal.winding_j_per_k * (tw - tw[0]),
                    thermal.board_j_per_k * (tb - tb[0])]
    recovered = storage + _cumulative(flow, dt)
    fine = ThermalNetwork(dt, thermal.ambient_c)
    fine_states = np.vstack([fine.temperatures.copy(), *[
        fine.advance(_heat((a + b) / 2)) for a, b in zip(p[:-1], p[1:], strict=True)
    ]])
    units = dict(zip(names, stream["units"], strict=True))
    units.update(copper_j="J", device_j="J", recovered_copper_j="J", recovered_device_j="J")
    units.update({f"fine_{name}_c": "degC" for name in NAMES})
    _write(output / "native_control.csv", units, np.c_[data, energy, recovered, fine_states])
    scales = losses(motor, thermal, thermal.ambient_c,
                    control["id_reference_a"], control["iq_reference_a"])[1:]
    screen = assess_temperature_observations(fine_states)
    metrics = {
        "native_peak_loss_formula_error_w": float(np.max(abs(independently - p))),
        "native_peak_storage_gap_j": float(np.max(abs(energy - recovered))),
        "native_copper_j": float(energy[-1, 0]), "native_device_j": float(energy[-1, 1]),
        "native_noise_screen": screen["status"], "native_fine_span_k": screen["span_k"],
    }
    return p, energy, fine_states, np.asarray(scales), units, metrics


def _window_sum(p, a, b, dt):
    """Endpoint weights 1/2, interior weights 1. No cumulative differencing."""
    return np.array([dt * (fsum(col[1:-1]) + (col[0] + col[-1]) / 2)
                     for col in p[a:b + 1].T])


def _rates(t, power):
    """Signed edge flows with the order and resistances of the pinned native network."""
    winding, core, case, junction, board, sink = t
    wc = (winding - core) / .6
    cc = (core - case) / .4
    cb = (case - board) / 2
    jb = (junction - board) / .8
    bs = (board - sink) / 1.2
    heat = np.array([power[0] - wc, wc - cc, power[1] - jb, cb + jb - bs])
    return heat / CAPACITIES[ACTIVE], jb


def _windows(clock, p, energy, fine, dt):
    rc, period = clock.sink.rc, clock.sink.dt_s
    g = np.zeros((6, 6))
    for i, j, resistance in LINKS:
        g[i, j] = g[j, i] = 1 / resistance
    ports = g[np.ix_(ACTIVE, ACTIVE + BOUNDARY)]
    cut = ports.copy()
    cut[2, 3] = cut[3, 2] = 0
    kappa = 1 / CAPACITIES[ACTIVE]
    state = disconnected = rc.temperatures[ACTIVE]
    for k, e in enumerate(energy):
        start = rc.temperatures.copy()
        packet = clock.sample(k, e)
        if packet is None:
            continue
        a, b = packet["start_tick"], packet["end_tick"]
        if (b != k or a != k - clock.ratio or packet["control_count"] != b - a
                or b % clock.ratio or a < 0):
            raise ValueError("misaligned thermal window")
        mean = packet["mean_power_w"]
        loss = _heat(mean)[ACTIVE]
        local = eq4(start[ACTIVE], start[BOUNDARY], period, ports, kappa, loss)
        rates, exchange = _rates(start, mean)
        # Channel descriptors from 50 native control intervals. No excitation weights.
        channels = ((p[a:b] + p[a + 1:b + 1]) / 2).reshape(-1, 1, 2)
        _, z = _descriptor(channels, state)
        _, removed = _descriptor(channels, disconnected)
        state = eq4(z[2:], start[BOUNDARY], period, ports, kappa, loss)
        disconnected = eq4(removed[2:], start[BOUNDARY], period, cut, kappa, loss)
        native = packet["outputs"]
        # Causal single-step comparison with the identical input, state and boundaries.
        isolated = eq4(start[ACTIVE], start[BOUNDARY], period, cut, kappa, loss)
        change = (isolated - local) * CAPACITIES[ACTIVE] / period
        yield {
            "time_s": a * dt, "next_time_s": b * dt, "start_tick": a, "end_tick": b,
            "copper_j": packet["energy_j"][0], "device_j": packet["energy_j"][1],
            "copper_w": mean[0], "device_w": mean[1],
            "case_start_c": start[2], "sink_start_c": start[5],
            "descriptor_copper_w": z[0], "descriptor_device_w": z[1],
            "descriptor_state_gap_k": np.max(abs(z[2:] - removed[2:])),
            "descriptor_power_gap_w": np.max(abs(z[:2] - removed[:2])),
            "junction_to_board_w": exchange, "cut_local_junction_delta_w": change[2],
            "cut_local_board_delta_w": change[3],
            "window_error_j": np.max(abs(packet["energy_j"] - _window_sum(p, a, b, dt))),
            "endpoint_power_gap_w": np.max(abs(p[b] - mean)),
            "descriptor_error_w": np.max(abs(z[:2] - mean)),
            "cut_local_error_w": np.max(abs(change - [0, 0, exchange, -exchange])),
            "eq4_rate_error_k_s": np.max(abs((local - start[ACTIVE]) / period - rates)),
            "native_rate_error_k_s": np.max(abs(rc.rates(start, _heat(mean))[ACTIVE] - rates)),
            "hold_gap_k": np.max(abs(native - fine[b])),
            "rollout_gap_k": np.max(abs(native[ACTIVE] - state)),
            **{f"native_{n}_c": val for n, val in zip(NAMES, native, strict=True)},
            **{f"eq4_{NAMES[j]}_c": state[i] for i, j in enumerate(ACTIVE)},
            **{f"cut_{NAMES[j]}_c": disconnected[i] for i, j in enumerate(ACTIVE)},
        }


def _unit(name):
    suffixes = {"_tick": "index", "_k_s": "K/s", "_s": "s", "_j": "J", "_w": "W",
                "_c": "degC", "_k": "K"}
    return next(unit for suffix, unit in suffixes.items() if name.endswith(suffix))


def run_native(root, output, config):
    source = (root / config["fixture"]).read_bytes()
    if sha256(source).hexdigest() != config["fixture_sha256"]:
        raise ValueError("native drive fixture SHA-256 mismatch")
    study = run_study(json.loads(source))
    dt = study["context"]["control"]["control_period_s"]
    p, energy, fine, scales, raw_units, metrics = _driver(output, study, dt)
    period_ns = config["thermal_period_ns"]
    sink = _Sink(period_ns * 1e-9, study["context"]["thermal"]["ambient_c"], scales)
    clock = ThermalWindowClock(sink, source_powers_w=scales, control_period_ns=round(dt * 1e9),
                               thermal_period_ns=period_ns)
    if (len(energy) - 1) % clock.ratio:
        raise ValueError("partial last thermal window")
    rows = list(_windows(clock, p, energy, fine, dt))
    units = {key: _unit(key) for key in rows[0]}
    _write(output / "native.csv", units, [r.values() for r in rows])
    fields = ("window_error_j", "endpoint_power_gap_w", "descriptor_error_w",
              "descriptor_power_gap_w", "descriptor_state_gap_k", "cut_local_error_w",
              "eq4_rate_error_k_s", "native_rate_error_k_s", "hold_gap_k", "rollout_gap_k")
    peaks = {key: float(max(r[key] for r in rows)) for key in fields}
    metrics.update({f"peak_{k}": v for k, v in peaks.items()})
    metrics.update(native_windows=len(rows), native_control_samples=len(energy),
                   cut_junction_rise_k=float(rows[-1]["cut_junction_c"]
                                             - rows[-1]["eq4_junction_c"]),
                   cut_board_fall_k=float(rows[-1]["eq4_board_c"] - rows[-1]["cut_board_c"]))
    checks = {
        "native_clock": len(rows) == 8 and clock.next_tick == 401 and clock.ratio == 50,
        "native_loss_law": metrics["native_peak_loss_formula_error_w"] < 1e-11,
        "native_storage_crosscheck": metrics["native_peak_storage_gap_j"] < 5e-6,
        "native_integral": peaks["window_error_j"] < 1e-13 and peaks["endpoint_power_gap_w"] > 1,
        "native_rate_check": peaks["native_rate_error_k_s"] < 1e-11
        and peaks["eq4_rate_error_k_s"] < 1e-10,
        "native_state_conditioning": peaks["descriptor_error_w"] < 1e-11
        and peaks["descriptor_power_gap_w"] == 0 and peaks["descriptor_state_gap_k"] > 0,
        "native_reciprocal_cut": peaks["cut_local_error_w"] < 1e-9
        and metrics["cut_junction_rise_k"] > 0 and metrics["cut_board_fall_k"] > 0,
    }
    return {
        "native_trace": "native.csv", "native_units": units,
        "native_control": "native_control.csv", "native_control_units": raw_units,
        "native_experiment_sha256": study["experiment_sha256"],
        "native_raw_sha256": study["raw_sha256"], "metrics": metrics, "checks": checks,
    }
