"""Checks for the source component, using analytic probes and OEAL's own RC fixture."""

import csv
import json
from pathlib import Path

import numpy as np
import pytest

from experiments.track_f.sheng.model import (
    eq4,
    features,
    fig9_loss,
    oltem_step,
    run,
    sc_se,
)

INPUT = json.loads(Path(__file__).with_name("input.json").read_text())
PROBE = INPUT["synthetic_fig9_probe"]


def test_feature_order_and_no_target_or_profile_leakage():
    sample = dict(u_q=4, u_d=-3, coolant=20, motor_speed=600, i_d=5, i_q=-12, ambient=24, torque=2)
    result = features({**sample, "pm": 50, "stator_yoke": 70, "profile_id": 19})
    np.testing.assert_array_equal(result, [4, 20, -3, 600, 5, -12, 24, 2, 13, 5])
    np.testing.assert_array_equal(result, features(sample))
    with pytest.raises(ValueError):
        fig9_loss(result, PROBE["state"], None, None)


def test_eq4_reciprocity_and_normalization():
    t = np.array([25.0, 35.0, 40.0, 38.0])
    b = np.array([20.0, 10.0])
    cap = np.array([2.0, 3.0, 4.0, 5.0])
    power = np.array([0.0, 0.0, 3.0, 1.0])
    gamma = np.zeros((4, 6))
    gamma[0, 1] = gamma[1, 0] = 1
    gamma[2, 4] = gamma[3, 5] = 0.5
    after = eq4(t, b, 0.5, gamma, 1 / cap, power)
    # One 10 W exchange cancels, two boundary flows remove 10 W and 14 W.
    np.testing.assert_allclose(after - t, [2.5, -5 / 3, -7 / 8, -13 / 10], atol=1e-13, rtol=0)
    assert cap @ (after - t) == pytest.approx(-10)
    transformed = eq4((t - 25) / 100, (b - 25) / 100, 0.5, gamma, 1 / cap, power / 100)
    np.testing.assert_allclose(transformed, (after - 25) / 100, atol=1e-14, rtol=0)


def test_invalid_thermal_ports():
    ports = [np.ones(4), np.ones(2), 0.5, np.zeros((4, 6)), np.ones(4), np.zeros(4)]
    np.testing.assert_array_equal(eq4(*ports), np.ones(4))
    for i, bad in [(0, [1, np.nan, 2, 3]), (1, [2]), (2, 0), (2, np.inf), (2, True),
                   (3, np.eye(4, 6)), (3, -np.ones((4, 6))), (4, np.zeros(4)), (5, -np.ones(4))]:
        with pytest.raises(ValueError):
            eq4(*ports[:i], bad, *ports[i + 1:])


def test_attention_descriptor_and_state():
    u = np.array(INPUT["synthetic_attention_probe"]["channels_hwc"])

    def gate(vector):
        np.testing.assert_array_equal(vector, [4, 5, 1, 2, 3, 4])
        return [0.25, 0.5]

    np.testing.assert_array_equal(sc_se(u, [1, 2, 3, 4], gate), u * [0.25, 0.5])
    for invalid in ([1], [1, np.inf]):
        with pytest.raises(ValueError):
            sc_se(u, [1, 2, 3, 4], lambda _, result=invalid: result)


def test_fig9_wiring_and_recurrent_step():
    """Synthetic routing functions exercise both SC-SE paths without a checkpoint."""
    seen = []

    def route(index, x):
        seen.append((index, len(x)))
        if index == 0:
            return np.pad(np.r_[x[:4], x[-4:]], (0, 120))
        if index == 4:
            return [-x[0], x[1], x[2], x[7]]
        return x[:(128, 128, 64, 8)[index]]

    def gamma_projection(h):
        np.testing.assert_array_equal(h, [[[1, 1]]])
        gamma = np.zeros((4, 6))
        gamma[0, 4], gamma[1, 5] = h[0, 0]
        return gamma

    after = oltem_step(
        PROBE["xi"], PROBE["state"], [0.75, 1.5], 0.5,
        conductance_map=lambda x, t: [[[2, 4]]],
        conductance_excite=lambda z: [z[-3], z[-4]],
        conductance_project=gamma_projection,
        kappa_net=lambda x, t: [2, 1, 1, 1],
        loss_affine=route,
        loss_excite=lambda z: np.tile(z[-4:], 2),
    )
    assert seen == [(0, 17), (1, 128), (2, 128), (3, 64), (4, 8)]
    np.testing.assert_allclose(after, [0.75 + 0.5 * 0.2104**3, 1.5, 0.75, 1.5], rtol=1e-14)
    with pytest.raises(ValueError):
        fig9_loss(PROBE["xi"], PROBE["state"], lambda i, x: np.zeros(112), None)


def test_replay_preserves_reference_gap_and_coordinates(tmp_path):
    result = run(INPUT, tmp_path)
    assert all(result["checks"].values())
    assert result["missing"]
    with (tmp_path / "trace.csv").open() as file:
        records = list(csv.DictReader(file))
    assert set(result["units"]) == set(records[0])
    np.testing.assert_array_equal([float(row["time_s"]) for row in records], np.arange(6) / 2)
    assert float(records[0]["junction_eq4_next_c"]) == pytest.approx(62.5)
    assert float(records[0]["junction_native_next_c"]) > 63.5
    assert records[1]["junction_c"] == records[0]["junction_native_next_c"]
    assert records[1]["junction_rollout_c"] == records[0]["junction_eq4_next_c"]
    assert not (tmp_path / "features.csv").exists()
    assert "rows" not in INPUT["rounded_author_excerpt"]
    json.dumps(result, allow_nan=False)


def test_time_refinement_and_rejection_of_swapped_ports(tmp_path):
    result = run(INPUT, tmp_path)
    with (tmp_path / "refinement.csv").open() as file:
        records = list(csv.DictReader(file))
    assert set(records[0]) == set(result["refinement_units"])
    np.testing.assert_array_equal([int(r["substeps"]) for r in records], 2 ** np.arange(8))
    for key, lower, upper in [("first_local_k", 3.8, 4.2), ("end_error_k", 1.9, 2.1)]:
        errors = np.array([float(row[key]) for row in records])
        assert np.all(np.diff(errors) < 0)
        assert lower < errors[-2] / errors[-1] < upper
    np.testing.assert_allclose(
        [float(row["native_junction_end_c"]) for row in records],
        83.09651201070874, rtol=0, atol=1e-10,
    )
    data = INPUT["native_fixture"]
    bad = {**INPUT, "native_fixture": {**data, "order": data["order"][::-1]}}
    with pytest.raises(ValueError, match="order mismatch"):
        run(bad, tmp_path)
    bad = {**INPUT, "native_fixture": {**data, "first_interval_substeps": [1, 2, 0]}}
    with pytest.raises(ValueError, match="refinement"):
        run(bad, tmp_path)


def test_conditional_descriptor_and_state_blind_counterexample(tmp_path):
    assert "rows" not in INPUT["rounded_author_excerpt"]
    u = np.array([[[2, 3]]])

    def ignore_suffix(z):
        return z[:2] / 5

    first = sc_se(u, [1, 2, 3, 4], ignore_suffix)
    second = sc_se(u, [5, 6, 7, 8], ignore_suffix)
    np.testing.assert_array_equal(first, second)


def test_published_ablations_preserve_worst_case_reversals(tmp_path):
    result = run(INPUT, tmp_path)
    audit = result["reported_ablation_minus_full"]
    assert audit["table3_without_sc_se"]["mse_c2"] == [0.17, 0.61, 0.29, 0.77]
    assert audit["table3_without_sc_se"]["max_abs_c"] == [0.7, -1.0, -0.9, -1.2]
    assert audit["table3_without_enhanced_loss"]["mse_c2"] == [0.81, 1.08, 0.93, 1.06]
    assert audit["table3_without_enhanced_loss"]["max_abs_c"] == [0.6, -0.3, -1.1, -0.5]
    for metric in ("mse_c2", "max_abs_c"):
        rows = result["reported_only"]
        assert np.all(np.array(rows["fig12"][metric]) != rows["table3"][metric])
