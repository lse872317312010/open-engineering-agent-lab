import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_mean_brake import PeriodMeanBrake  # noqa: E402


class LinearField:
    def nodes(self, _angle):
        return (np.array([[-1.0], [0.0], [1.0]]),)

    def sample(self, _angle, q):
        return ([q],)


def test_crossings_are_causal_and_startup_is_excluded():
    controller = PeriodMeanBrake(LinearField(), -0.3, 0.88, 0.5)
    assert controller.command(0, 5, 0)[2] == []
    assert controller.command(1, 20, 0)[2] == []
    q, _, events = controller.command(3, 50, 0)
    np.testing.assert_allclose(events, [[30, 5 / 3, 0, -0.45], [45, 8 / 3, 0, -0.6]])
    assert q == pytest.approx(-0.6)


def test_feedforward_clipping_and_reversal_restart():
    ff = PeriodMeanBrake(LinearField(), -0.3, 0.6, 0.0)
    ff.command(0, 0, 1.2)
    q, y, updates = ff.command(1, 15, 1.4)
    np.testing.assert_allclose([q, y], [-0.3, 1.0])
    np.testing.assert_allclose(updates, [[15, 1.0, 1.0, -0.3]])
    fb = PeriodMeanBrake(LinearField(), -0.3, 0.6, 1.0)
    fb.command(0, 0, 1.0)
    assert fb.command(1, 15, 1.0)[0] == -0.6
    assert fb.command(2, 14, -1.0)[2] == []
    assert fb.command(3, 29, -1.0)[2] == []
    assert fb.command(4, 30, -1.0)[0] == pytest.approx(0.1)
    fb.reset()
    assert fb.command(0, 0, 0)[0] == pytest.approx(-0.3)


def test_mesh_correction_uses_time_weight_and_dense_mean():
    from p7_mean_mesh_review import analyze

    points = [
        dict(angle_deg=k / 2, time_s=(k / 30) ** 2, table_mnm=400, refined_mnm=400 + (k / 30) ** 2)
        for k in range(31)
    ]
    (row,) = analyze(points, [dict(start_deg=0, end_deg=15, mean_mnm=-120)])
    assert row["correction_mnm"] == pytest.approx(0.5)
    assert row["correction_1deg_mnm"] == pytest.approx(0.5)
    assert row["estimated_refined_mnm"] == pytest.approx(-119.5)
    with pytest.raises(ValueError, match="31"):
        analyze(points[:-1], [dict(start_deg=0, end_deg=15, mean_mnm=-120)])
