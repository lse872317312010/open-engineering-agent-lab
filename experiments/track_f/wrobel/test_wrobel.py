"""Scope and counterexample tests independent of the replay's returned flags."""

import csv
from pathlib import Path

import numpy as np
import pytest

from experiments.track_f.wrobel import model
from experiments.track_f.wrobel.reference import ackermann, impulse_states, mechanical
from oeal.algorithm_model import compile_model
from oeal.paper_source import ingest_source, read_json

HERE = Path(__file__).parent


def fixture():
    inputs = read_json(HERE / "input.json")
    source = ingest_source(HERE / "source.md", citation=model.DOI, source_kind="transcription")
    return inputs, source


def test_gains_old_state_and_compilable_sign_error():
    data, source = fixture()
    case = data["test1"]
    r = data["stand"]
    h = data["period_s"]
    _, gain, closed = ackermann(r, case)
    spec = model.specification(source, r, case, h)
    algo = compile_model(spec, source)
    old = np.array([0.15, -0.1, -0.2, 0.03])
    command, measurement = -0.15, 0.17
    expected = old + h*(closed @ old + gain*measurement + [command/r["t1_s"], 0, 0, 0])
    sample = {"wm": measurement, "me": command}
    state = model.as_state(old)
    next_state = algo.step(sample, state)["state"]
    np.testing.assert_allclose(model.vector(next_state), expected, rtol=0, atol=1e-12)
    np.testing.assert_array_equal(model.vector(state), old)
    assert next_state["ml"] < old[3]  # q4 is negative
    innovation = next(eq for eq in spec["equations"] if eq["name"] == "innovation")
    innovation["expr"] = "w1-wm"
    wrong = compile_model(spec, source).step(sample, state)["state"]
    assert np.max(abs(model.vector(wrong) - expected)) > .1
    spec["period_s"] *= 2
    with pytest.raises(ValueError, match="clock"):
        compile_model(spec, source)


def test_exact_boundary_impulse_and_unobservable_change_in_command():
    data, _ = fixture()
    _, _, closed = ackermann(data["stand"], data["test1"])
    samples = impulse_states(closed, data["period_s"], np.zeros((1, 4)), 3, 2, 2)
    np.testing.assert_array_equal(samples[:2], np.zeros((2, 1, 4)))
    np.testing.assert_array_equal(samples[2, 0], [0, 0, 0, 2])
    assert samples[3, 0, 1] == pytest.approx(-2*.0005/.203)


def test_fusion_limits_and_failure():
    states = np.eye(4)[:3]
    alpha, fused = model.fuse(states, [1, 2, 4], 1)
    np.testing.assert_allclose(alpha, [4/7, 2/7, 1/7])
    np.testing.assert_allclose(fused, [4/7, 2/7, 1/7, 0])
    np.testing.assert_allclose(model.fuse(states, [7, 14, 28], 1)[0], alpha)
    for bad in ([1, 0, 1], [1, -1, 1], [1, 1], [np.nan, 1, 1], [1, 1, np.inf]):
        with pytest.raises(ValueError):
            model.fuse(states, bad, 1)
    for power in (-1, 0, np.inf, None):
        with pytest.raises(ValueError):
            model.fuse(states, [1, 2, 3], power)


def test_joint_analytic_equilibrium_and_sign():
    d, _ = fixture()
    stand = d["stand"]
    state = np.array([.3, .3, -.4, -.4])
    joint = model.Mechanics(stand)
    si = joint.to_si(state)
    np.testing.assert_allclose(joint.from_si(si, -.4), state, atol=1e-14)
    np.testing.assert_allclose(mechanical(stand, state, -.4, 1.), state, atol=1e-14)
    np.testing.assert_allclose(joint.rate(si, -.4, -.4), np.zeros(3), atol=1e-14)
    assert joint.rate(si, .4, -.4)[0] > 0
    assert joint.rate(si, -.4, .4)[1] < 0


def test_run_preserves_table_mismatch_and_limits(tmp_path):
    data, _ = fixture()
    result = model.run(data, tmp_path)
    assert all(result["checks"].values())
    rows = np.genfromtxt(tmp_path / "trace.csv", names=True, delimiter=",")
    assert len(rows) == 2000 and rows["time_s"][-1] == pytest.approx(.9995)
    assert rows["load_pu"][999] == -1.25 and rows["load_pu"][1000] == .75
    assert rows["single_ml_pu"][1000] == pytest.approx(2, abs=1e-11)
    mae = [np.mean(abs(rows[f"single_{k}_pu"])) for k in ("w1", "w2", "ms", "ml")]
    np.testing.assert_allclose(mae, [0.00040008, .00919969, .02883928, .10480646], atol=1e-8)
    assert result["source_comparison"]["inside_printed_intervals"] == [False]*4
    with (tmp_path / "forecast.csv").open(newline="") as stream:
        forecast = list(csv.DictReader(stream))
    assert len(forecast) == 3*9*4
    assert {row["test"] for row in forecast} == {"1", "2", "3"}
    assert all(row["within_limits"] == "1" for row in forecast)
    data["period_s"] *= 2
    with pytest.raises(ValueError, match="profile"):
        model.run(data, tmp_path)


def test_common_drive_cancels_only_if_torque_is_matched():
    data, source = fixture()
    stand, case, h = data["stand"], data["test1"], data["period_s"]
    observer = compile_model(model.specification(source, stand, case, h), source)
    reduced = compile_model(model.specification(source, stand, case, h, error=True), source)
    matrix, _, _ = ackermann(stand, case)
    x = np.array([.1, -.25, .3, -.2])
    y = np.array([.3, .2, .4, .5])
    expected = model.vector(reduced.step({"jump": .5}, model.as_state(x-y))["state"])
    for drive in (-3., 0., 3.):
        true = x + h*(matrix @ x + [drive/stand["t1_s"], 0, 0, 0]) + [0, 0, 0, .5]
        for mismatch in (0., .25):
            step = observer.step({"wm": float(x[0]), "me": drive + mismatch}, model.as_state(y))
            error = true - model.vector(step["state"])
            residual = [-h*mismatch/stand["t1_s"], 0, 0, 0]
            np.testing.assert_allclose(error-expected, residual, rtol=0, atol=1e-14)


def test_convex_witness_and_scope(tmp_path):
    from fractions import Fraction

    from experiments.track_f.wrobel.bounds import certificate, transition

    data, _ = fixture()
    stand, case, h = data["stand"], data["test1"], data["period_s"]
    _, _, closed = ackermann(stand, case)
    m, den = transition(data)
    np.testing.assert_allclose(np.array(m)/den, np.eye(4)+h*closed, atol=1e-13, rtol=0)
    raw = impulse_states(closed, h, np.array([[0, 0, c, c] for c in [1.75, -1.25, -4.25]]),
                         1999, 1000, 2)[:, :, 3]
    bound = certificate(data, tmp_path, raw)
    assert bound["step_incompatible"] and bound["joint_comparison_incompatible"]
    assert bound["floating_bank_max_violation_pu"] < 1e-12
    assert bound["necessary_upper_abs_single_jump"]["pu"] < 1.83
    # Matrix powers above were built from a dual observer, independently of the certificate.
    hull_distance = np.maximum.reduce((raw.min(1), -raw.max(1), np.zeros(len(raw))))
    lower = bound["lower_two_layer_ml_mae"]["pu"]
    assert .0485 < lower <= hull_distance.mean() <= lower + 4e-12
    upper = bound["upper_ml_mae_reduction_any_common_tail"]["pu"]
    assert np.mean(abs(raw[:, 1])-hull_distance) <= upper
    # Verify early columns by directly multiplying rational column vectors.
    with (tmp_path/"convex_bounds.csv").open(newline="") as stream:
        reader = csv.reader(stream)
        next(reader)
        F = np.array([[Fraction(x, den) for x in row] for row in m], dtype=object)
        current = np.array([[0, 0], [0, 0], [1, 0], [1, 1]], dtype=object)
        for k in range(15):
            tick, ulo, uhi, vlo, vhi = map(int, next(reader))
            u, v = abs(current[3])*10**12
            assert tick == k and ulo <= u <= uhi and vlo <= v <= vhi
            assert uhi-ulo <= 1 and vhi-vlo <= 1
            current = F @ current
    data["test1"]["initial_pu"][2] += .1
    with pytest.raises(ValueError, match="equal initial"):
        certificate(data, tmp_path, raw)
