"""Regression tests for gate non-overlap, terminal capture, commissioning and the paper route."""

import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

BENCH = Path(__file__).resolve().parents[1] / "benchmarks"
sys.path.insert(0, str(BENCH))
from p9_deadtime_bridge import ComplementaryGates, PoleCapture, measurements  # noqa: E402
from p9_resistance_commission import PLATEAU, plateau_fit  # noqa: E402
from p9_resistance_custom import validate  # noqa: E402
from p9_resistance_experiment import compensation_matrix, matrix, select_estimates  # noqa: E402
from p9_run_paper import resistance_experiment  # noqa: E402


def test_blanking_spans_period_boundary_and_short_pulse():
    gates = ComplementaryGates(500e-9)
    t = 50e-6
    a = (0, 0, 0)
    b = (1, 0, 0)
    c = (0, 1, 0)
    previous = list(gates.intervals([(a, 49.8e-6), (b, 0.2e-6)], 0.0))
    after = list(gates.intervals([(b, 0.1e-6), (c, 2e-6)], t))
    assert previous[-1][3] == (True, False, False)
    assert after[0][3] == (True, False, False)
    assert after[1][3] == (True, True, False) and after[-1][3] == (False, False, False)
    assert math.isclose(after[1][1], t + 0.6e-6, abs_tol=1e-15)
    assert all(hi > lo for lo, hi, _, _ in previous + after)
    assert list(ComplementaryGates(0).intervals([(a, 1e-6), (b, 1e-6)], 0))[-1][3] == (
        False,
        False,
        False,
    )


def test_pole_capture_exposes_only_completed_quantized_period():
    cap = PoleCapture(100_000_000)
    cap.segment(0, 12.504e-6, (1, 0, 1))
    assert cap.last == (0.5, 0.5, 0.5)
    cap.segment(12.504e-6, 50e-6, (0, 1, 1))
    cap.latch()
    assert cap.last == (0.25, 0.75, 1.0)
    cap.segment(50e-6, 100e-6, (0, 0, 0))
    assert cap.last == (0.25, 0.75, 1.0)
    cap.latch()
    assert cap.last == (0.0, 0.0, 0.0)
    assert measurements((-2.1, 0, 2.1), 21) == ((-2.0, 0.0, 2047 / 1024), 4095 * 20 / 4096)


def test_half_clock_shared_edge_is_counted_once():
    cap = PoleCapture(100_000_000)
    edge = 100.5 / cap.hz
    cap.segment(0.0, np.nextafter(edge, -np.inf), (1, 1, 1))
    cap.segment(np.nextafter(edge, np.inf), 50e-6, (1, 1, 1))
    cap.latch()
    assert cap.last == (1.0, 1.0, 1.0)


def test_fixture_separates_resistance_from_blanking_and_excludes_validation():
    cur = np.repeat(np.array([0.18, -0.18, 0.42, -0.42, 0.3, -0.3]) * (0.3 + 0.9j), PLATEAU)
    sign = np.sign(cur.real) * (3.0 + 8j)
    u = 0.347 * cur + (0.01 + 0.02j)
    cmd = u + 0.012 * sign
    y = u.copy()
    y[4 * PLATEAU :] += 0.007
    fit = plateau_fit(cur, cmd, y, sign)
    assert fit["pole_resistance_ohm"] == pytest.approx(0.347)
    assert fit["joint_resistance_ohm"] == pytest.approx(0.347)
    assert fit["joint_deadtime_s"] == pytest.approx(0.012 * 50e-6)
    assert fit["validation_pole_error_v"] == pytest.approx(0.007)
    assert fit["command_apparent_ohm"] > 0.347
    assert select_estimates("compensated_pole", fit) == pytest.approx((0.347, 0.012))
    with pytest.raises(ValueError):
        plateau_fit(cur, cmd, y, cur)


def test_registered_pairs_and_custom_range():
    cases = list(matrix()) + list(compensation_matrix())
    assert len(cases) == len({(c["key"], t, b, m) for c, t, b, m in cases}) == 32
    cfg = json.loads((BENCH.parent / "examples/p9-resistance-case.json").read_bytes())
    validate(cfg)
    for k, v in (
        ("deadtime_ns", -1),
        ("temperature_c", math.nan),
        ("direction", True),
        ("method", "wrong"),
    ):
        with pytest.raises(ValueError):
            validate({**cfg, k: v})
    commands, inputs = resistance_experiment(
        Path("upstream"), Path("inputs/cycle-plant.json"), Path("out")
    )
    assert [cmd[0].name for cmd in commands] == [
        "p9_resistance_experiment.py",
        "p9_resistance_verify.py",
        "p9_resistance_convergence.py",
        "p9_resistance_field.py",
    ]
    assert all(f.is_file() for f in inputs)


def test_four_step_selection_includes_a_changed_steady_window():
    from p9_resistance_convergence import selected

    base = {"key": "example", "passed": False, "steady": {"passed": False}}
    changed = {**base, "steady": {"passed": True}}
    assert selected([base], [changed]) == [(base, changed)]
    assert selected([base], [base]) == []


def test_native_point_rejects_out_of_map_currents_before_running_solver(tmp_path):
    from p9_resistance_point import run

    path = tmp_path / "request.json"
    path.write_text(json.dumps({"angle_deg": 52.3, "id_a": 0.61, "iq_a": 0.32}))
    with pytest.raises(ValueError, match="id"):
        run(path, tmp_path / "solver", tmp_path / "table", tmp_path / "output")
    assert not (tmp_path / "output").exists()
