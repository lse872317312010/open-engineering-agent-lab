"""Sheng et al., 10.3390/ai6080173. Weight-free operators and scoped replay fixtures."""

import csv
from itertools import pairwise
from math import dist, hypot, sqrt
from pathlib import Path

import numpy as np

from oeal.refined_thermal import CAPACITIES, LINKS, NAMES, ThermalNetwork
from oeal.transforms import inverse_clarke

FEATURE_UNITS = {
    "u_q": "V", "coolant": "degC", "u_d": "V", "motor_speed": "rpm",
    "i_d": "A", "i_q": "A", "ambient": "degC", "torque": "N m", "i_s": "A", "u_s": "V",
}


def _port(data, shape, name):
    values = np.asarray(data)
    if (values.shape != shape or values.dtype.kind not in "fiu"
            or not np.isfinite(values).all()):
        raise ValueError(f"{name} requires finite real values of shape {shape}")
    return values.astype(float, copy=False)


def features(row):
    """Raw Fig. 15 observable inputs, with no inferred preprocessing or target leakage."""
    inputs = _port([row[key] for key in list(FEATURE_UNITS)[:8]], (8,), "measurements")
    uq, _, ud, _, id_a, iq_a, _, _ = inputs
    return np.r_[inputs, hypot(id_a, iq_a), hypot(ud, uq)]


def _descriptor(channels, theta):
    """Fig. 8. Keep the channel descriptor and direct state input distinguishable."""
    u = np.asarray(channels)
    if u.ndim != 3 or min(u.shape) < 1:
        raise ValueError("SC-SE expects a nonempty H x W x C tensor")
    u = _port(u, u.shape, "features")
    signal = np.r_[u.mean(axis=(0, 1)), _port(theta, (4,), "state")]
    return u, signal


def sc_se(channels, theta, excite):
    """§3.3. The caller supplies the excitation network on [channel means, state]."""
    u, signal = _descriptor(channels, theta)
    gates = _port(excite(signal), (u.shape[2],), "attention")
    return _port(u * gates, u.shape, "weighted features")


def fig9_loss(xi, theta, affine, excite):
    """Inference for Fig. 9 only. affine(layer_index, vector) supplies each trained map."""
    state = _port(theta, (4,), "state")
    x = np.r_[_port(xi, (13,), "Fig. 9 inputs"), state]
    for layer, width in enumerate((128, 128, 64, 8)):
        x = _port(affine(layer, x), (width,), f"loss layer {layer}")
        if layer < 3:
            x = np.where(x >= 0, x, 0.2104 * x)
    x = sc_se(x.reshape(1, 1, 8), state, excite)[0, 0]
    # Dropout (p = 0.5) is inactive during inference.
    return np.maximum(_port(affine(4, x), (4,), "loss projection"), 0)


def eq4(theta, boundary, period_s, gamma, kappa, pi):
    """Eq. (4) on four states. γ columns are the states followed by two boundaries."""
    t = _port(theta, (4,), "state")
    z = np.r_[t, _port(boundary, (2,), "boundaries")]
    dt = float(_port(period_s, (), "period"))
    g = _port(gamma, (4, 6), "conductance")
    inv_c = _port(kappa, (4,), "inverse heat capacity")
    p = _port(pi, (4,), "power")
    if dt <= 0 or np.any(inv_c <= 0) or np.any(g < 0) or np.any(p < 0) or g.diagonal().any():
        raise ValueError("require Ts, κ > 0, π, γ >= 0, no self-links")
    net = p + (g * (z - t[:, None])).sum(axis=1)
    return _port(t + dt * inv_c * net, (4,), "next state")


def oltem_step(xi, theta, boundary, period_s, *, conductance_map, conductance_excite,
               conductance_project, kappa_net, loss_affine, loss_excite):
    """Fig. 10 wiring. Supply all learned functions and consistently scaled inputs."""
    x, t = _port(xi, (13,), "Fig. 9 inputs"), _port(theta, (4,), "state")
    weighted = sc_se(conductance_map(x, t), t, conductance_excite)
    gamma = conductance_project(weighted)
    kappa = kappa_net(x, t)
    pi = fig9_loss(x, t, loss_affine, loss_excite)
    return eq4(t, boundary, period_s, gamma, kappa, pi)


def _feature_trace(rows, output):
    units = {"row": "index", "profile_id": "id", **FEATURE_UNITS, "ref_i_s": "A", "ref_u_s": "V"}
    errors = []
    with (output / "features.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(units)
        for row in rows:
            vector = features(row)
            refs = [sqrt(2 / 3) * hypot(*inverse_clarke(row[k + "_d"], row[k + "_q"]))
                    for k in ("i", "u")]
            writer.writerow([row["row"], row["profile_id"], *vector, *refs])
            errors.append(abs(vector[-2:] - refs))
    current, voltage = np.max(errors, axis=0)
    return units, float(current), float(voltage)


def _conditioning_trace(rows, output):
    """Hold the same probe features fixed. Vary only the four diagnostic state inputs."""
    units = {"profile_id": "id", "row_a": "index", "row_b": "index", "fixed_i_s": "A",
             "fixed_u_s": "V", "se_delta_a": "A", "se_delta_v": "V", "sc_se_delta_k": "K",
             "observed_delta_k": "K"}
    targets = ("pm", "stator_yoke", "stator_tooth", "stator_winding")
    units.update({f"delta_{name}_k": "K" for name in targets})
    checks = []
    with (output / "conditioning.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(units)
        for a, b in pairwise(rows):
            if a["profile_id"] != b["profile_id"] or b["row"] != a["row"] + 1:
                continue
            frozen = features(a)[-2:].reshape(1, 1, 2)
            ta, tb = ([row[k] for k in targets] for row in (a, b))
            _, za = _descriptor(frozen, ta)
            _, zb = _descriptor(frozen, tb)
            delta = zb - za
            actual, reference = float(np.linalg.norm(delta[2:])), dist(ta, tb)
            writer.writerow([a["profile_id"], a["row"], b["row"], *za[:2], *delta[:2],
                             actual, reference, *delta[2:]])
            checks.append(not delta[:2].any() and actual > 0 and abs(actual - reference) <= 1e-12)
    return units, len(checks) == 4 and all(checks)


def _attention_probes(attention, loss):
    """Analytic wiring probes only. No parameter fitting or learned outputs."""
    channels = np.asarray(attention["channels_hwc"])
    observed = sc_se(channels, attention["state"], lambda z: (z[:2] + z[-2:]) / 10)
    expected = channels * attention["expected_gates"]

    def selector(i, x):
        if i == 0:
            return np.pad(np.r_[x[:4], x[-4:]], (0, 120))
        if i == 4:
            return [-x[0], x[1], x[2], x[7]]
        return x[:(128, 128, 64, 8)[i]]

    pi = fig9_loss(loss["xi"], loss["state"], selector, lambda z: np.tile(z[-4:], 2))
    return {
        "synthetic_sc_se": bool(np.allclose(observed, expected, rtol=0, atol=1e-14)),
        "synthetic_fig9": bool(np.allclose(pi, [0.5 * 0.2104**3, 1, 0, 1], rtol=0, atol=1e-14)),
    }, {"weighted_hwc": observed.tolist(), "fig9_output": pi.tolist()}


def _refine(data, output, active, boundary, g):
    """Distinguish Eq. (4) truncation from a port or heat-flow sign error."""
    units = {"substeps": "count", "period_s": "s", "first_local_k": "K", "end_error_k": "K",
             "native_junction_end_c": "degC", "eq4_junction_end_c": "degC"}
    if data["first_interval_substeps"] != [2**i for i in range(8)]:
        raise ValueError("expected refinement by powers of two from 1 through 128")
    power = _port(data["powers_w"][0], (6,), "native powers")
    initial = _port(data["initial_c"], (6,), "native state")
    inv_c = 1 / CAPACITIES[active]
    local, end, endpoints = [], [], []
    with (output / "refinement.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(units)
        for n in data["first_interval_substeps"]:
            dt = data["period_s"] / n
            network = ThermalNetwork(period_s=dt, ambient_c=data["ambient_c"])
            network.temperatures = initial.copy()
            estimate = initial[active]
            for i in range(n):
                b = network.temperatures[boundary]
                estimate = eq4(estimate, b, dt, g, inv_c, power[active])
                native = network.advance(power)
                if i == 0:
                    local.append(abs(estimate - native[active]).max())
            end.append(abs(estimate - native[active]).max())
            endpoints.append(native)
            writer.writerow([n, dt, local[-1], end[-1], native[3], estimate[2]])
    metrics = {
        "first_local_halving_ratio": float(local[-2] / local[-1]),
        "end_error_halving_ratio": float(end[-2] / end[-1]),
        "native_endpoint_drift_k": float(abs(np.array(endpoints) - endpoints[0]).max()),
    }
    checks = {
        "second_order_local_error": 3.8 <= metrics["first_local_halving_ratio"] <= 4.2,
        "first_order_global_error": 1.9 <= metrics["end_error_halving_ratio"] <= 2.1,
        "native_endpoint_invariant": metrics["native_endpoint_drift_k"] <= 1e-10,
    }
    return units, metrics, checks


def _native_trace(data, output):
    """Check Eq. (4) on a partition of OEAL's native six-node network, retaining its names."""
    if data["order"] != list(NAMES):
        raise ValueError("native node order mismatch")
    active, boundary = [0, 1, 3, 4], [2, 5]  # case and sink have direct ambient paths
    dt = data["period_s"]
    if dt != 0.5:
        raise ValueError("the native replay expects the fixed 0.5 s clock")
    network = ThermalNetwork(period_s=dt, ambient_c=data["ambient_c"])
    network.temperatures = _port(data["initial_c"], (6,), "native state").copy()
    estimate = network.temperatures[active]
    caps = CAPACITIES[active]
    links = np.zeros((6, 6))
    for i, j, resistance in LINKS:
        links[i, j] = links[j, i] = 1 / resistance
    g = links[np.ix_(active, active + boundary)]
    units = {"time_s": "s", "next_time_s": "s", "case_c": "degC", "sink_c": "degC",
             "step_residual_k": "K", "balance_residual_w": "W"}
    suffixes = {"c": "degC", "power_w": "W", "native_rate_k_s": "K/s", "eq4_next_c": "degC",
                "native_next_c": "degC", "rollout_c": "degC", "rollout_next_c": "degC"}
    for node in active:
        units.update({f"{NAMES[node]}_{s}": u for s, u in suffixes.items()})
    step_errors, balances, rollout_errors = [], [], []
    with (output / "trace.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(units)
        for k, power in enumerate(data["powers_w"]):
            ports = _port(power, (6,), "native powers")
            t, b = network.temperatures[active], network.temperatures[boundary]
            p = ports[active]
            rates = network.rates(network.temperatures, ports)[active]
            local = eq4(t, b, dt, g, 1 / caps, p)
            forecast = eq4(estimate, b, dt, g, 1 / caps, p)
            native = network.advance(ports)[active]
            heat_in = p.sum() + (g[:, 4:] * (b - estimate[:, None])).sum()
            balance = caps @ (forecast - estimate) / dt - heat_in
            residual = abs(local - t - dt * rates).max()
            step_errors.append(residual)
            balances.append(abs(balance))
            rollout_errors.append(forecast - native)
            if k == 0:
                hand_error = abs(local - t - [1/36, -8/21, -47.5, 49/60]).max()
            row = [k * dt, (k + 1) * dt, *b, residual, balance]
            for a in range(4):
                row.extend([t[a], p[a], rates[a], local[a], native[a], estimate[a], forecast[a]])
            writer.writerow(row)
            estimate = forecast
    errors = np.asarray(rollout_errors)
    metrics = {
        "step_max_residual_k": float(max(step_errors)),
        "heat_balance_max_residual_w": float(max(balances)),
        "first_step_hand_error_k": float(hand_error),
        "first_junction_zoh_gap_k": float(abs(errors[0, 2])),
    }
    for i, node in enumerate(active):
        metrics[f"{NAMES[node]}_rollout_mse_k2"] = float(np.mean(errors[:, i]**2))
        metrics[f"{NAMES[node]}_rollout_max_abs_k"] = float(abs(errors[:, i]).max())
    checks = {
        "native_rates": metrics["step_max_residual_k"] <= 1e-11,
        "reciprocal_heat_balance": metrics["heat_balance_max_residual_w"] <= 1e-10,
        "hand_computed_increments": metrics["first_step_hand_error_k"] <= 1e-11,
        "discrete_update_differs_from_zoh": metrics["first_junction_zoh_gap_k"] > 1,
    }
    refinement_units, refinement_metrics, refinement_checks = _refine(
        data, output, active, boundary, g
    )
    metrics.update(refinement_metrics)
    checks.update(refinement_checks)
    return units, refinement_units, metrics, checks


def run(inputs: dict, output: Path) -> dict:
    units, refinement_units, metrics, checks = _native_trace(inputs["native_fixture"], output)
    if "rows" in inputs["rounded_author_excerpt"]:
        raise ValueError("sensor rows belong in the local-only checker")
    reported = inputs["reported_only"]
    deltas = {
        name: {
            key: np.round(np.subtract(reported[name][key], reference), 2).tolist()
            for key, reference in reported["table3"].items()
        }
        for name in ("table3_without_sc_se", "table3_without_enhanced_loss")
    }
    gates, probe = _attention_probes(
        inputs["synthetic_attention_probe"], inputs["synthetic_fig9_probe"]
    )
    checks.update(gates)
    return {
        "scope": (
            "Component only. Eq. (4) on OEAL's synthetic thermal network, SC-SE and Fig. 9 "
            "analytic routing probes. Published ablation checks are separate. "
            "Rollout errors compare discrete updates with native held-power dynamics."
        ),
        "missing": [
            "Complete verified data, exact profile IDs, cleaning, scaling and initial states.",
            "Weights, conductance and inverse-capacity maps, excitation MLPs, load factor.",
            "Reconciliation of 10 vs 13 features, 112 vs 128 widths and Fig. 12 vs Table 3.",
        ],
        "time_semantics": (
            "At k sample case and sink and hold powers over [k Ts, (k+1) Ts), Ts = 0.5 s. "
            "Local Eq. (4) restarts from the native state. Rollout feeds back its own estimate. "
            "The first interval is refined separately."
        ),
        "units": units,
        "refinement_units": refinement_units,
        "checks": checks,
        "metrics": metrics,
        "synthetic_probes_dimensionless": probe,
        "reported_only": reported,
        "reported_ablation_minus_full": deltas,
    }
