"""Verify trajectory mechanics, continuous angular extrema, current bounds and field integrity."""

import math
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import p9_tracking_plan as plan
from scipy.interpolate import CubicSpline


def test_signed_references_and_disjoint_tuning_sectors():
    cases = plan.planned_cases()
    assert len({c["initial_deg"] for c in cases}) == 6
    assert {c["partition"] for c in cases[:2]} == {"training"}
    assert {c["partition"] for c in cases[2:]} == {"held_out"}
    t = np.array([0.0, 0.0075, 0.00875, 0.01, 0.012, 0.024, 0.030])
    for plus, minus in zip(cases[::2], cases[1::2], strict=True):
        p, n = plan.reference(plus, t), plan.reference(minus, t)
        assert p[1][4] == pytest.approx(0.2)
        assert p[1][-1] == pytest.approx(0.4)
        assert p[3][1] == 0 and p[3][2] == pytest.approx(plus["load_magnitude_nm"] / 2)
        assert p[3][3] == pytest.approx(plus["load_magnitude_nm"])
        assert p[0][-1] - p[0][0] == pytest.approx(0.4 * (0.03 - 0.024 / 2))
        for x, y in zip(p[1:], n[1:], strict=True):
            assert x == pytest.approx(-y)
        assert p[4] == pytest.approx(plan.INERTIA * p[2] + plan.DAMPING * p[1] + p[3])
        for candidate in (plus, minus):
            theta, w, a, _, _ = plan.reference(
                candidate, np.array([0.004 - 0.000001, 0.004, 0.004 + 0.000001])
            )
            assert (theta[2] - theta[0]) / (2e-6) == pytest.approx(w[1], abs=1e-8)
            assert (w[2] - w[0]) / (2e-6) == pytest.approx(a[1], abs=1e-6)
    legacy = plan.reference(plan.historical_cases()[0], t)
    assert legacy[1][-1] == 2.0
    assert legacy[2][0] == pytest.approx(2 / 0.015)
    assert legacy[3][1] == 0.042


def test_corridor_checks_interior_extrema_and_angular_seam():
    knots = np.arange(91)
    values = np.cos(2 * np.pi * knots / 90)
    values[-1] = values[0]
    curve = CubicSpline(knots, values, bc_type="periodic")
    centers = np.array([89.99, 45.01])
    upper = plan.corridor_extreme(curve, centers, 0.025, True)
    lower = plan.corridor_extreme(curve, centers, 0.025, False)
    assert upper[0] == pytest.approx(1, abs=1e-12)
    assert lower[1] == pytest.approx(-1, abs=1e-12)
    assert upper[1] > lower[1] and lower[0] < upper[0]


def test_inverse_respects_current_grid_and_infeasible_samples_are_missing():
    required = np.array([0.0, 0.1, 0.3, 0.55, 1.0, 1.001, -0.1])
    q = plan.inverse_current(required, *[np.full(len(required), v) for v in (0.0, 0.3, 1.0)])
    assert q[:5] == pytest.approx([-0.5, -1 / 3, 0, 0.5 * 0.25 / 0.7, 0.5])
    assert all(math.isnan(x) for x in q[-2:])
