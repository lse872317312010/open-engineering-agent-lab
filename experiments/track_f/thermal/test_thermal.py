"""Independent analytic limits, source-unit anchors, and OEAL component checks."""

import csv
import hashlib
import json
from itertools import combinations
from pathlib import Path

import numpy as np
import pytest

from experiments.track_f.thermal.check_sources import RAW, rows_digest, verify
from experiments.track_f.thermal.model import (
    DT,
    _sensor_check,
    activate,
    features,
    profile,
    run,
    step,
    trained_heads,
)


def inputs():
    return json.loads(Path(__file__).with_name("input.json").read_text(encoding="utf-8"))


def test_all_15_isolated_edges_and_signed_reciprocity():
    # Synthetic port probes, never training weights. Independent scalar pair oracle.
    temp = [0.7, 0.2, 0.3, 0.5, 0.4, 0.6]
    cap = np.array([1.0, 10.0, 100.0, 1000.0])
    for position, (i, j) in enumerate(combinations(range(6), 2)):
        gamma = np.zeros(15)
        gamma[position] = 1.5
        actual = step(temp[:4], temp[4:], [0, -1, -2, -3], [0] * 4, gamma)
        expected = np.array(temp[:4])
        flux = 1.5 * (temp[j] - temp[i])
        if i < 4:
            expected[i] += 0.5 * flux / cap[i]
        if j < 4:
            expected[j] -= 0.5 * flux / cap[j]
            assert abs(cap @ (actual - temp[:4])) < 1e-12
        np.testing.assert_allclose(actual, expected, atol=1e-15, rtol=0)


def test_paper_scale_sign_and_initial_conditions():
    np.testing.assert_allclose(features([25, 20, -50, 120, 60, -80, -6000]), [0.25, 0.2, 1, 1, -1])
    data = [[20, 20, 0, 0, 0, 0, 0]] * 3
    initial = [20] * 4
    zetas = []

    def heat_port(zeta):
        zetas.append(zeta)
        return [-1] * 4, [0.2, 0, 0, 0], [0] * 15

    expected = [[20, 20, 20, 20], [21, 20, 20, 20], [22, 20, 20, 20], [23, 20, 20, 20]]
    for _ in range(2):
        np.testing.assert_allclose(profile(initial, data, heat_port), expected)
    np.testing.assert_allclose(zetas[1], [0.2, 0.2, 0.21, 0.2, 0.2, 0.2, 0, 0, 0])
    np.testing.assert_array_equal(step([0.2] * 4, [0.2] * 2, [0] * 4, [0] * 4, [1] * 15), [0.2] * 4)


def test_activation_primitives_do_not_require_fabricated_weights():
    z = np.array([-1.0, 0.0, 1.0])
    np.testing.assert_allclose(activate("biased_elu", z), [1 / np.e, 1.0, 2.0])
    np.testing.assert_allclose(activate("sigmoid", z), [1 / (1 + np.e), 0.5, np.e / (1 + np.e)])
    np.testing.assert_allclose(activate("relu", z), [0, 0, 1])
    np.testing.assert_allclose(activate("sinus", z), np.sin(z))
    np.testing.assert_allclose(activate("tanh", z), np.tanh(z))
    with pytest.raises(ValueError, match="activation"):
        activate("bad", z)
    with pytest.raises(ValueError, match="checkpoint"):
        trained_heads(None)


@pytest.mark.parametrize(
    "slot,bad",
    [
        (0, [0, 0, 0]),
        (1, [0, np.nan]),
        (2, [0, 0, 0, -400]),
        (3, [-1] * 4),
        (4, [-1] * 15),
        (4, [1] * 14),
        (4, [np.inf] * 15),
    ],
)
def test_bad_coefficient_or_state_rejected(slot, bad):
    args = [[0] * 4, [0] * 2, [0] * 4, [0] * 4, [0] * 15]
    args[slot] = bad
    with pytest.raises(ValueError):
        step(*args)


def test_reject_bad_period_and_holdout_leakage(tmp_path):
    cases = inputs()
    cases["period_s"] = 0.1
    with pytest.raises(ValueError, match="period"):
        run(cases, tmp_path)
    cases = inputs()
    cases["folds"]["V1"].append(74)
    with pytest.raises(ValueError, match="fold"):
        run(cases, tmp_path)


def test_native_zoh_and_printed_samples_are_separate(tmp_path):
    result = run(inputs(), tmp_path)
    assert all(result["checks"].values())
    assert result["missing"] and result["checkpoint_used"] is False
    counts = result["source_comparison"]
    assert counts["interpreted_total"] == 1511
    assert counts["matches_printed_hpo_size"] is False
    with (tmp_path / "trace.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert set(rows[0]) == set(result["units"])
    assert len(rows) == 200
    assert float(rows[0]["t_s"]) == 0 and float(rows[-1]["end_s"]) == 100
    assert float(rows[0]["end_s"]) == DT == 0.5
    # At 110 °C the junction has 15 W input, (110-60)/0.8 W out, C=0.5 J/K.
    assert float(rows[0]["cell_next_junction_c"]) == pytest.approx(62.5, abs=1e-12)
    assert float(rows[1]["cell_junction_c"]) == float(rows[0]["cell_next_junction_c"])
    assert float(rows[0]["native_next_junction_c"]) > 63.5
    assert not (tmp_path / "features.csv").exists()
    assert "rows" not in inputs()["feature_excerpt"]


def test_source_check_rejects_changed_bytes_and_values(tmp_path):
    # A local two-block display fixture to test the checker without network access.
    case = inputs()
    excerpt = case["feature_excerpt"]
    # Artificial values exercise format and hash checks, no measurements stored.
    excerpt["rows"] = [[0, *range(len(RAW))], [1, *range(1, len(RAW)+1)]]
    excerpt["rows_sha256_float_json"] = rows_digest(excerpt["rows"])
    blocks = []
    for index, *values in excerpt["rows"]:
        rows = [f"{name} {v} ..." for name, v in zip(RAW, values, strict=True)]
        blocks.append("\n".join([f"{index} ...", *rows, "torque 1"]))
    display = "\n\n".join([*blocks, "[13 rows x 1330816 columns]"])
    cell, notebook = tmp_path / "cell.py", tmp_path / "sample.ipynb"
    cell.write_bytes(b"raise AssertionError('must not execute')")
    data = {"data": {"text/plain": [display]}}
    notebook.write_bytes(json.dumps({"cells": [{}, {}, {"outputs": [data]}]}).encode())
    case["author_cell"]["sha256"] = hashlib.sha256(cell.read_bytes()).hexdigest()
    excerpt["source_sha256"] = hashlib.sha256(notebook.read_bytes()).hexdigest()
    excerpt["cell_2_plain_text_sha256"] = hashlib.sha256(display.encode()).hexdigest()
    assert verify(case, cell, notebook)["printed_rows_matched"] == 2
    excerpt["rows_sha256_float_json"] = "f"*64
    with pytest.raises(ValueError, match="rows differ"):
        verify(case, cell, notebook)
    notebook.write_bytes(b"changed")
    with pytest.raises(ValueError, match="notebook SHA"):
        verify(case, cell, notebook)
    cell.write_bytes(b"changed")
    with pytest.raises(ValueError, match="cell SHA"):
        verify(case, cell, notebook)


def test_reject_malformed_sensor_sources(tmp_path):
    case = inputs()
    case["feature_excerpt"]["columns"].reverse()
    with pytest.raises(ValueError, match="column order"):
        _sensor_check(case["feature_excerpt"], tmp_path / "absent.csv")
    data = inputs()["feature_excerpt"]
    data["rows"] = [[i, 60, *([0]*11)] for i in data["indices"]]
    with pytest.raises(ValueError, match="profile"):
        _sensor_check(data, tmp_path / "absent.csv")
    with pytest.raises(ValueError, match="shape"):
        features([20, 20, 1, 1, 1, 1, np.nan])


def test_detuned_cell_and_analytic_decay_are_independent(tmp_path):
    result = run(inputs(), tmp_path)
    assert result["metrics"]["max_detuning_identity_error_k"] < 1e-9
    assert result["metrics"]["discrete_spectral_radius"] < 1
    with (tmp_path / "trace.csv").open() as stream:
        first, *_, last = list(csv.DictReader(stream))
    # With every active initial temperature at 25 °C, the only junction term is heat.
    assert float(first["ambient_start_next_junction_c"]) == pytest.approx(25 + 0.5 * 15 / 0.5)
    assert float(first["predicted_delta_junction_k"]) == pytest.approx(40.0 - 62.5)
    for name in ("winding", "core", "junction", "board"):
        delta = float(last[f"ambient_start_next_{name}_c"]) - float(last[f"cell_next_{name}_c"])
        assert float(last[f"predicted_delta_{name}_k"]) == pytest.approx(delta, abs=1e-9)
