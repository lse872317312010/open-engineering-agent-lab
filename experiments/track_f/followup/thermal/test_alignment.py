"""Small synthetic sentinels check data flow only. No model parameters or predictions."""

import numpy as np
import pytest

from experiments.track_f.followup.thermal.alignment import (
    BLIND,
    MATLAB,
    MEASURED,
    TORCH,
    demo_features,
    epochs,
    fit_scaler,
    rollout,
)


def test_no_cross_profile_scaling_leakage_in_strict_mode():
    # Diagnostic rows. Mutate only the held-out profile, including its final row.
    groups = {1: np.array([[1, -3], [-2, 2]]), 2: np.array([[1, 1], [4, -6]])}
    assert fit_scaler(groups, MEASURED, [1]).tolist() == [2, 3]
    assert fit_scaler(groups, TORCH, [1]).tolist() == [4, 6]
    groups[2][-1] = [-100, 99]
    assert fit_scaler(groups, BLIND, [1]).tolist() == [2, 3]
    assert fit_scaler(groups, MATLAB, [1]).tolist() == [100, 99]
    for ids in ([], [4], [1, 1]):
        with pytest.raises(ValueError):
            fit_scaler(groups, MEASURED, ids)
    with pytest.raises(ValueError, match="zero"):
        fit_scaler({1: [[0, 1]]}, BLIND, [1])


def test_dq_norm_after_scaling_and_dynamic_column_order():
    names = ["u_q", "coolant", "u_d", "motor_speed", "i_d", "i_q", "ambient", "torque"]
    data = [[3, 40, -4, -5, 6, -8, 20, 15]]
    actual = demo_features(names, data, [3, 8, 5, 12, 8, 5])[0]
    expected = [1, 0.2, -0.5, -1, 0.5, -1, 0.1, 3, np.sqrt(1.25), np.sqrt(1.25)]
    np.testing.assert_allclose(actual, expected)
    with pytest.raises(ValueError, match="eight"):
        demo_features(names + ["pm"], data, [3, 8, 5, 12, 8, 5])


def test_epoch_shift_initialization_and_blind_independence():
    for mode in (MATLAB, MEASURED, BLIND):
        assert [a.tolist() for a in epochs(3, mode)] == [[1, 2], [2, 3]]
    assert [a.tolist() for a in epochs(3, TORCH)] == [[1, 2, 3], [1, 2, 3]]

    # A deterministic counter increments by the input, isolating indexing
    # independently of the thermal equations and avoiding a learned head.
    def counter(state, inp):
        return state + inp

    x = np.array([[1.0], [2.0], [3.0]]) / 200
    y = np.repeat([[10.0], [20.0], [30.0]], 4, axis=1)
    for mode, expect in [(TORCH, [10, 11, 13]), (MATLAB, [21, 23]), (MEASURED, [11, 13])]:
        out = rollout(mode, x, counter, targets_c=y)
        np.testing.assert_allclose(out[:, 0], expect)
    np.testing.assert_allclose(rollout(BLIND, x, counter, ambient_c=25)[:, 0], [26, 28])
    y[1:] = np.nan
    np.testing.assert_allclose(rollout(MEASURED, x, counter, targets_c=y)[:, 0], [11, 13])
    with pytest.raises(ValueError, match="initial"):
        rollout(MATLAB, x, counter, targets_c=y)
    with pytest.raises(ValueError, match="blind"):
        rollout(BLIND, x, counter, targets_c=y, ambient_c=25)
    with pytest.raises(ValueError, match="two epochs"):
        epochs(1, MATLAB)


def test_reconstruct_each_interval_from_native_csv(tmp_path):
    import csv

    from experiments.track_f.followup.thermal.model import run
    from oeal.refined_thermal import NAMES, ThermalNetwork

    result = run(tmp_path)
    units = result["native_units"]
    for name in NAMES:
        assert units[f"power_{name}_w"] == "W"
        assert units[f"native_{name}_c"] == units[f"native_next_{name}_c"] == "degC"
    with (tmp_path / result["native_trace"]).open() as src:
        rows = list(csv.DictReader(src))
    internal = [0, 1, 3, 4]

    def temperatures(row, prefix, indices):
        return np.array([float(row[f"{prefix}_{NAMES[i]}_c"]) for i in indices])

    plant = ThermalNetwork(0.5, float(rows[0]["ambient_c"]))
    previous = {
        "matlab_post": temperatures(rows[0], "native_next", internal),
        "measured_post": temperatures(rows[0], "native", internal),
        "blind_post": np.full(4, plant.ambient_c),
    }
    for row in rows:
        assert float(row["ambient_c"]) == plant.ambient_c
        power = np.array([float(row[f"power_{name}_w"]) for name in NAMES])
        start = temperatures(row, "native", range(6))
        end = temperatures(row, "native_next", range(6))
        plant.temperatures = start.copy()
        # One native 0.5 s hold versus the five 0.1 s source substeps.
        np.testing.assert_allclose(plant.advance(power), end, atol=1e-10, rtol=0)
        for mode, seed in previous.items():
            hybrid = start.copy()
            hybrid[internal] = seed
            expected = seed + 0.5 * plant.rates(hybrid, power)[internal]
            actual = temperatures(row, mode, internal)
            np.testing.assert_allclose(expected, actual, atol=1e-11, rtol=0)
            previous[mode] = actual
