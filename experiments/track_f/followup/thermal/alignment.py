"""Separate raw-row conventions at wkirgsn/thermal-nn@531f2275 and strict controls.

Only the index protocols, scaling and readout are adapted. No author model,
checkpoint or trainable layer is initialized. See source.md for source locations.
"""

import csv
from typing import NamedTuple

import numpy as np

from experiments.track_f.thermal.model import BOUNDARY, DT, INTERNAL, PAIRS, step
from oeal.refined_thermal import AMBIENT_LINKS, CAPACITIES, LINKS, NAMES, ThermalNetwork

SCALE = 200


class Mode(NamedTuple):
    name: str
    train_only: bool
    initial_target_row: int  # one-based, zero means no target supplied
    post: bool


TORCH = Mode("pytorch_demo", False, 1, False)
MATLAB = Mode("matlab_demo", False, 2, True)
MEASURED = Mode("strict_measured", True, 1, True)
BLIND = Mode("strict_blind", True, 0, True)
MODES = (TORCH, MATLAB, MEASURED, BLIND)


def fit_scaler(profiles, mode, train_ids=()):
    """Per-column absolute maxima for non-temperatures, on whole specified profiles."""
    ids = tuple(train_ids) if mode.train_only else tuple(profiles)
    if mode not in MODES or not ids or len(set(ids)) != len(ids) or not set(ids) <= profiles.keys():
        raise ValueError("provide a valid profile split and protocol")
    maximum = None
    for pid in ids:
        x = np.asarray(profiles[pid], dtype=float)
        if x.ndim != 2 or min(x.shape) < 1 or not np.isfinite(x).all():
            raise ValueError("nonempty finite per-profile feature matrices required")
        peak = np.max(np.abs(x), axis=0)
        if maximum is not None and maximum.shape != peak.shape:
            raise ValueError("inconsistent input columns")
        maximum = peak if maximum is None else np.maximum(maximum, peak)
    if np.any(maximum == 0):
        raise ValueError("zero denominator in fitted scaler")
    return maximum


def demo_features(columns, raw, maxima):
    """Append scaled dq norms after normalizing components. Preserve supplied raw column order."""
    names = list(columns)
    x = np.asarray(raw, dtype=float).copy()
    if (
        len(set(names)) != len(names)
        or set(names) != {"ambient", "coolant", "motor_speed", "torque", "u_d", "u_q", "i_d", "i_q"}
        or x.ndim != 2
        or x.shape[1] != len(names)
        or not np.isfinite(x).all()
    ):
        raise ValueError("expected eight demo inputs without targets and profile_id")
    temp = [names.index(c) for c in ("ambient", "coolant")]
    other = [j for j in range(len(names)) if j not in temp]
    maxima = np.asarray(maxima, dtype=float)
    if maxima.shape != (len(other),) or not np.isfinite(maxima).all() or np.any(maxima <= 0):
        raise ValueError("invalid scaler")
    x[:, temp] /= SCALE
    x[:, other] /= maxima
    norms = [np.hypot(x[:, names.index(k + "_d")], x[:, names.index(k + "_q")]) for k in ("i", "u")]
    return np.column_stack([x, *norms])


def epochs(n, mode):
    """One-based raw input and target rows, reset at every profile."""
    if mode not in MODES or n < 2:
        raise ValueError("a known mode and at least two epochs are required")
    inputs = np.arange(1, n + 1 - int(mode.post))
    return inputs, inputs + int(mode.post)


def rollout(mode, inputs, transition, *, targets_c=None, ambient_c=None):
    """One profile. Inputs and transition are normalized. Return emitted temperatures in °C."""
    u = np.asarray(inputs, dtype=float)
    if u.ndim != 2 or not np.isfinite(u).all():
        raise ValueError("finite profile inputs required")
    rows, _ = epochs(len(u), mode)
    init = mode.initial_target_row
    if init:
        if targets_c is None or ambient_c is not None:
            raise ValueError("supply a measured initialization only")
        state = np.asarray(targets_c[init - 1], dtype=float) / SCALE
    else:
        if targets_c is not None or ambient_c is None:
            raise ValueError("blind mode takes an ambient value and no target data")
        state = np.full(4, float(ambient_c) / SCALE)
    if state.shape != (4,) or not np.isfinite(state).all():
        raise ValueError("four finite initial temperatures required")
    emitted = []
    for k in rows - 1:
        nxt = np.asarray(transition(state.copy(), u[k]), dtype=float)
        if nxt.shape != (4,) or not np.isfinite(nxt).all():
            raise ValueError("invalid transition")
        nxt = np.clip(nxt, -1, 5)
        emitted.append(nxt if mode.post else state)
        state = nxt
    return SCALE * np.asarray(emitted)


def _native_profile(case, ambient_start):
    system = ThermalNetwork(case["native_period_s"], case["ambient_c"])
    if not ambient_start:
        system.temperatures = np.array(case["initial_c"], dtype=float)
    samples = [system.temperatures.copy()]
    repeat = round(DT / system.period_s)
    if repeat < 1 or repeat * system.period_s != DT:
        raise ValueError("native steps must divide the demo timebase")
    for _ in range(round(case["duration_s"] / DT)):
        for _ in range(repeat):
            system.advance(case["powers_w"])
        samples.append(system.temperatures.copy())
    return system, np.asarray(samples)


def _native_scaler(config, histories, ambient, output):
    # Non-temperature diagnostic channels from OEAL boundary rejection powers.
    paths = {
        pid: np.column_stack([(t[:, j] - ambient) / r for j, r in AMBIENT_LINKS])
        for pid, t in histories.items()
    }
    train = config["native_train_profiles"]
    held = config["native_holdout_profiles"]
    if set(train) & set(held) or set(train + held) != set(paths):
        raise ValueError("diagnostic profiles must partition native runs")
    all_data = fit_scaler(paths, TORCH)
    fitted = fit_scaler(paths, MEASURED, train)
    with (output / "scalers.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["node", "all_max_w", "train_max_w", "all_over_train"])
        for (node, _), a, b in zip(AMBIENT_LINKS, all_data, fitted, strict=True):
            writer.writerow([node, a, b, a / b])
    return int(np.count_nonzero(all_data > fitted)), float(max(all_data / fitted))


def native_alignment(config, case, output):
    if config["dt_s"] != DT or config["temperature_scale_c"] != SCALE:
        raise ValueError("unexpected demo timebase or scale")
    order = INTERNAL + BOUNDARY
    if config["native_roles"] != [NAMES[j] for j in order]:
        raise ValueError("unexpected native port order")
    plant, t = _native_profile(case, False)
    _, alternate = _native_profile(case, True)
    count, ratio = _native_scaler(config, {0: t, 1: alternate}, case["ambient_c"], output)
    power = np.array(case["powers_w"])
    links = np.zeros((6, 6))
    for i, j, r in LINKS:
        links[i, j] = links[j, i] = 1 / r
    conductance = links[np.ix_(order, order)][PAIRS]

    def transition(state, boundary):
        return step(
            state, boundary, -np.log10(CAPACITIES[INTERNAL]), power[INTERNAL] / SCALE, conductance
        )

    y = t[:, INTERNAL]
    x = t[:, BOUNDARY] / SCALE
    runs = [rollout(mode, x, transition, targets_c=y) for mode in MODES[:3]]
    torch, matlab, measured = runs
    blind = rollout(BLIND, x, transition, ambient_c=case["ambient_c"])
    with (output / "epochs.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            ["mode", "train_only", "seed_target_row", "post", "input_row", "target_row"]
        )
        for code, mode in enumerate(MODES):
            for i, j in zip(*epochs(len(t), mode), strict=True):
                writer.writerow(
                    [code, int(mode.train_only), mode.initial_target_row, int(mode.post), i, j]
                )

    units = {"time_s": "s", "next_time_s": "s", "input_row": "index", "target_row": "index"}
    units["ambient_c"] = "degC"
    units.update({f"power_{node}_w": "W" for node in NAMES})
    for label in ("native", "native_next"):
        units.update({f"{label}_{node}_c": "degC" for node in NAMES})
    for label in (
        "torch_pre",
        "torch_next_pre",
        "matlab_post",
        "measured_post",
        "blind_post",
    ):
        units.update({f"{label}_{NAMES[j]}_c": "degC" for j in INTERNAL})
    units.update(shift_error_k="K", seed_effect_k="K", blind_effect_k="K", linear_error_k="K")
    # Constant physical coefficients make seed differences propagate linearly.
    a = np.eye(4) + DT * plant.matrix[np.ix_(INTERNAL, INTERNAL)]
    deltas = np.array([y[1] - y[0], case["ambient_c"] - y[0]])
    errors = []
    with (output / "native_alignment.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(units)
        for k in range(len(t) - 1):
            expected = deltas @ np.linalg.matrix_power(a, k + 1).T
            observed = np.array([matlab[k] - measured[k], blind[k] - measured[k]])
            residuals = [
                max(abs(torch[k + 1] - measured[k])),
                *np.max(abs(observed), axis=1),
                np.max(abs(expected - observed)),
            ]
            errors.append(residuals)
            writer.writerow(
                [
                    DT * k,
                    DT * (k + 1),
                    k + 1,
                    k + 2,
                    case["ambient_c"],
                    *power,
                    *t[k],
                    *t[k + 1],
                    *torch[k],
                    *torch[k + 1],
                    *matlab[k],
                    *measured[k],
                    *blind[k],
                    *residuals,
                ]
            )
    # Independent first update with the pinned native SI derivative.
    first = []
    for seed, emitted in [(y[0], measured), (y[1], matlab), (deltas[1] + y[0], blind)]:
        initial = t[0].copy()
        initial[INTERNAL] = seed
        first.append(max(abs(seed + DT * plant.rates(initial, power)[INTERNAL] - emitted[0])))
    shift, seed, ambient, residual = np.max(errors, axis=0)
    metrics = {
        "native_intervals": len(errors),
        "max_epoch_alignment_error_k": float(shift),
        "max_matlab_seed_effect_k": float(seed),
        "max_blind_seed_effect_k": float(ambient),
        "max_seed_identity_error_k": float(residual),
        "first_native_rate_error_k": float(max(first)),
        "native_scale_channels_changed": count,
        "native_max_scale_ratio": ratio,
    }
    checks = {
        "torch_initial_epoch": bool(np.allclose(torch[0], y[0], rtol=0, atol=1e-12)),
        "post_equals_next_pre": bool(shift < 1e-11),
        "native_first_updates": bool(max(first) < 1e-11),
        "seed_response": bool(seed > 0 and ambient > 0 and residual < 1e-9),
        "heldout_scaling_effect": count == len(AMBIENT_LINKS),
    }
    return t[:, order], units, metrics, checks
