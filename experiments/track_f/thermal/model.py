"""Kirchgässner et al., doi:10.1016/j.engappai.2022.105537, Eqs. (8)–(9).

Step adapts the MIT TNNCell by Wilhelm Kirchgässner (AUTHOR-LICENSE.txt).
No trained weights are distributed or generated. See source.md for both experiments.
"""

import csv
from collections.abc import Callable
from pathlib import Path

import numpy as np
from scipy.special import expit

from oeal.refined_thermal import CAPACITIES, LINKS, NAMES, ThermalNetwork

DT = 0.5
SCALE = 100.0
PAIRS = np.triu_indices(6, 1)
SENSOR_FIELDS = ("ambient_c", "coolant_c", "u_d_v", "u_q_v", "i_d_a", "i_q_a", "speed_rpm")
TARGET_FIELDS = ("pm_c", "yoke_c", "tooth_c", "winding_c")
FOLDS = {"V1": [4, 67, 71, 78], "V2": [10, 48, 63], "G": [60, 62, 74]}


def _real(values, shape):
    arr = np.asarray(values)
    if arr.shape != shape or arr.dtype.kind not in "iuf" or not np.all(np.isfinite(arr)):
        raise ValueError(f"expected finite real shape {shape}")
    return arr.astype(float, copy=False)


def features(raw):
    """§3 observations in SENSOR_FIELDS order. Return normalized [a,c,u_s,i_s,ω]."""
    a, c, ud, uq, id_a, iq, rpm = _real(raw, (7,))
    return np.array(
        [a / SCALE, c / SCALE, np.hypot(ud, uq) / 130, np.hypot(id_a, iq) / 100, rpm / 6000]
    )


def step(x, boundary, theta_c, pi, gamma):
    """Eq. (8). The arguments are normalized. No demo clipping or k+1 measurements."""
    x = _real(x, (4,))
    temps = np.concatenate((x, _real(boundary, (2,))))
    pi, gamma = _real(pi, (4,)), _real(gamma, (15,))
    if np.any(pi < 0) or np.any(gamma < 0):
        raise ValueError("nonnegative losses and reciprocal conductances required")
    links = np.zeros((6, 6))
    links[PAIRS] = links[PAIRS[::-1]] = gamma
    with np.errstate(over="ignore", invalid="ignore"):
        kappa = 10.0 ** _real(theta_c, (4,))
        exchange = ((temps - x[:, None]) * links[:4]).sum(axis=1)
        nxt = x + DT * kappa * (pi + exchange)
    if np.any(kappa <= 0) or not np.all(np.isfinite(nxt)):
        raise ValueError("invalid inverse capacitance or nonfinite state")
    return nxt


def activate(name, z):
    """§3.1.1. Biased ELU is ELU + 1, including on the positive branch."""
    if name == "biased_elu":
        return np.maximum(z, 0) + np.exp(np.minimum(z, 0))
    choices = {
        "relu": lambda a: np.maximum(0, a),
        "sigmoid": expit,
        "tanh": np.tanh,
        "sinus": np.sin,
        "linear": lambda a: a,
    }
    if name not in choices:
        raise ValueError("unsupported activation")
    return choices[name](z)


def trained_heads(checkpoint):
    """Supply Eq. (9) arrays explicitly. No defaults or automatic checkpoint conversion.

    theta_c has four base-10 log inverse capacities. pi and gamma are nonempty lists
    of {W, b, activation}. W is [output, input], b is [output]. First-layer columns
    follow [a, c, PM, SY, ST, SW, u_s, i_s, ω]. Convert other layouts before use.
    """
    if not isinstance(checkpoint, dict) or set(checkpoint) != {"theta_c", "pi", "gamma"}:
        raise ValueError("supply a compatible checkpoint with theta_c, pi and gamma")
    theta = _real(checkpoint["theta_c"], (4,))

    def head(key, size):
        layers, width = [], 9
        for layer in checkpoint[key]:
            n = len(layer["b"])
            layers.append(
                (_real(layer["W"], (n, width)), _real(layer["b"], (n,)), layer["activation"])
            )
            width = n
        if width != size:
            raise ValueError(f"{key} must produce {size} outputs")

        def evaluate(z):
            for w, b, name in layers:
                z = activate(name, w @ z + b)
            return np.abs(z)

        return evaluate

    loss, cond = head("pi", 4), head("gamma", 15)
    return lambda z: (theta, loss(z), cond(z))


def profile(initial_c, samples, coefficients: Callable):
    """One complete record per call. Result [0:N] is y[k] in °C, [N] is terminal x."""
    states = [_real(initial_c, (4,)) / SCALE]
    for sample in samples:
        observation = features(sample)
        zeta = np.r_[observation[:2], states[-1], observation[2:]]
        states.append(step(states[-1], observation[:2], *coefficients(zeta)))
    return SCALE * np.asarray(states)


def _sensor_check(excerpt, path):
    columns = ["index", "profile_id", *SENSOR_FIELDS, *TARGET_FIELDS]
    if excerpt["columns"] != columns:
        raise ValueError("unexpected sensor column order")
    data = _real(excerpt["rows"], (20, len(columns)))
    if not (
        np.array_equal(data[:, 0], np.r_[0:10, 1330806:1330816])
        and np.array_equal(data[:, 1], np.repeat([17, 71], 10))
    ):
        raise ValueError("unexpected row or profile IDs")
    fields = [
        "index",
        "profile_id",
        "ambient",
        "coolant",
        "voltage",
        "current",
        "speed",
        "pm",
        "yoke",
        "tooth",
        "winding",
    ]
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        for row in data:
            writer.writerow([int(row[0]), int(row[1]), *features(row[2:9]), *row[9:] / SCALE])
    return len(data)


# Synthetic analogue. No OEAL node is identified with a paper motor temperature.
INTERNAL = [0, 1, 3, 4]
BOUNDARY = [2, 5]


def _native_trace(case, path):
    if case["native_period_s"] != 0.1 or case["duration_s"] != 100:
        raise ValueError("native reference requires 100 s and 0.1 s period")
    fine = ThermalNetwork(case["native_period_s"], case["ambient_c"])
    sampled = ThermalNetwork(DT, case["ambient_c"])
    fine.temperatures = _real(case["initial_c"], (6,)).copy()
    sampled.temperatures = fine.temperatures.copy()
    power = _real(case["powers_w"], (6,))
    conductance = np.zeros((6, 6))
    for a, b, resistance in LINKS:
        conductance[a, b] = conductance[b, a] = 1.0 / resistance
    order = INTERNAL + BOUNDARY
    gamma = conductance[np.ix_(order, order)][PAIRS]
    capacity = CAPACITIES[INTERNAL]
    theta = -np.log10(capacity)
    loss = power[INTERNAL] / SCALE
    x = fine.temperatures[INTERNAL] / SCALE
    from_ambient = np.full(4, case["ambient_c"] / SCALE)
    delta0 = (from_ambient - x) * SCALE
    discrete = np.eye(4) + DT * fine.matrix[np.ix_(INTERNAL, INTERNAL)]
    radius = float(np.max(np.abs(np.linalg.eigvals(discrete))))
    state_names = [NAMES[i] for i in INTERNAL]
    units = {"t_s": "s", "end_s": "s"}
    for prefix, names in [
        ("cell", state_names),
        ("cell_next", state_names),
        ("native", NAMES),
        ("native_next", NAMES),
        ("ambient_start_next", state_names),
    ]:
        units.update({f"{prefix}_{name}_c": "degC" for name in names})
    units.update({f"predicted_delta_{name}_k": "K" for name in state_names})
    units.update({f"rhs_{name}_k_s": "K/s" for name in state_names})
    units.update(rate_error_k_s="K/s", balance_w="W", zoh_error_k="K", gap_k="K")

    units.update(detuning_identity_error_k="K")
    residuals = []
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(units)
        for k in range(round(case["duration_s"] / DT)):
            at_k = fine.temperatures.copy()
            hybrid = at_k.copy()
            hybrid[INTERNAL] = x * SCALE
            rhs = fine.rates(hybrid, power)[INTERNAL]
            boundary = at_k[BOUNDARY] / SCALE
            nxt = step(x, boundary, theta, loss, gamma)
            from_ambient = step(from_ambient, boundary, theta, loss, gamma)
            # Only the initial condition differs. Evaluate the affine sensitivity
            # directly from k=0, separately from both recurrent paths.
            predicted = np.linalg.matrix_power(discrete, k + 1) @ delta0
            observed = (from_ambient - nxt) * SCALE
            if k == 0:
                first = nxt * SCALE
            rates = SCALE * (nxt - x) / DT
            # Closed boundary power sum from OEAL SI ports. Internal exchange cancels.
            _, core, chassis, _, board, sink = hybrid
            net = (
                power[INTERNAL].sum()
                + (chassis - core) / 0.4
                + (chassis - board) / 2
                + (sink - board) / 1.2
            )
            for _ in range(5):
                fine.advance(power)
            ref = fine.temperatures.copy()
            residuals.append(
                [
                    np.max(np.abs(rates - rhs)),
                    capacity @ rates - net,
                    np.max(np.abs(ref - sampled.advance(power))),
                    np.max(np.abs(ref[INTERNAL] - SCALE * nxt)),
                    np.max(np.abs(predicted - observed)),
                ]
            )
            writer.writerow(
                [
                    k * DT,
                    (k + 1) * DT,
                    *(x * SCALE),
                    *(nxt * SCALE),
                    *at_k,
                    *ref,
                    *(from_ambient * SCALE),
                    *predicted,
                    *rhs,
                    *residuals[-1],
                ]
            )
            x = nxt
    return units, first, np.abs(residuals), radius, int(np.count_nonzero(np.abs(observed) > 10))


def _count_interpretation(inputs):
    """Count parameters under the stated topology reading. No weight initialization."""
    spec = inputs["table2_interpretation"]
    counts = {}
    for key in ("loss", "conductance"):
        widths = spec[key + "_widths"]
        if len(widths) != len(spec[key + "_activations"]) + 1:
            raise ValueError("inconsistent Table 2 layer count")
        counts[key] = sum((a + 1) * b for a, b in zip(widths[:-1], widths[1:], strict=True))
    total = sum(counts.values()) + spec["log_capacities"]
    reported = inputs["table3_reported_only"]
    return {
        "interpretation": "Fully connected maps with biases and four inverse-capacity scalars.",
        "parameters_per_branch": counts,
        "interpreted_total": total,
        "matches_printed_hpo_size": total == reported["hpo"]["n_parameters"],
        "reported_only": reported,
    }


def run(inputs: dict, output: Path) -> dict:
    if inputs["period_s"] != DT:
        raise ValueError("paper period must be 0.5 s")
    if inputs["folds"] != FOLDS:
        raise ValueError("fold IDs differ from final §3.1.2")
    if "rows" in inputs["feature_excerpt"]:
        raise ValueError("sensor rows belong in the local-only checker")
    units, first, residuals, radius, outside = _native_trace(
        inputs["native_component"], output / "trace.csv"
    )
    rate, balance, zoh, gap, sensitivity = map(float, residuals.max(axis=0))
    expected = [90 + 1 / 36, 80 - 8 / 21, 62.5, 60 + 49 / 60]
    first_error = float(np.max(np.abs(first - expected)))
    return {
        "scope": "Eq. (8) recurrence and ambient-start sensitivity on synthetic OEAL ports. "
                 "No fitted replay.",
        "missing": [
            "Full DOI-versioned measurements and profile boundaries",
            "Compatible learned coefficients and exact model topology",
            "Seed, fold and checkpoint provenance for Table 3 evaluation",
        ],
        "checkpoint_used": False,
        "source_comparison": _count_interpretation(inputs),
        "checks": {
            "first_step_si": first_error < 1e-11,
            "native_rate_match": rate < 5e-11,
            "cell_power_balance": balance < 5e-10,
            "native_grid_consistency": zoh < 1e-9,
            "euler_gap_visible": bool(residuals[0, 3] > 1),
            "separate_observations": "rows" not in inputs["feature_excerpt"],
            "detuning_identity": sensitivity < 1e-9,
            "frozen_discrete_stability": radius < 1,
        },
        "metrics": {
            "cell_steps": len(residuals),
            "first_step_error_k": first_error,
            "max_rate_error_k_s": rate,
            "max_abs_balance_w": balance,
            "max_native_grid_error_k": zoh,
            "max_cell_to_native_gap_k": gap,
            "max_detuning_identity_error_k": sensitivity,
            "discrete_spectral_radius": radius,
            "states_outside_10k_at_100s": outside,
        },
        "units": units,
        "time_semantics": "One synthetic interval per row. Inputs and native RHS on cell "
        "states at t_s, updated states at end_s. Fixed 0.5 s cell period. "
        "Predicted deltas at end_s are ambient-initialized minus nominal cell.",
    }
