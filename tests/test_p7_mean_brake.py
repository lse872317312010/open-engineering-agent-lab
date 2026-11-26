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
    np.testing.assert_allclose([q, y], [-.3, 1.])
    np.testing.assert_allclose(updates, [[15, 1., 1., -.3]])
    fb = PeriodMeanBrake(LinearField(), -0.3, 0.6, 1.0)
    fb.command(0, 0, 1.0)
    assert fb.command(1, 15, 1.0)[0] == -0.6
    assert fb.command(2, 14, -1.0)[2] == []
    assert fb.command(3, 29, -1.0)[2] == []
    assert fb.command(4, 30, -1.0)[0] == pytest.approx(0.1)
    fb.reset()
    assert fb.command(0, 0, 0)[0] == pytest.approx(-0.3)
