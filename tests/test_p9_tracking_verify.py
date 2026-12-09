import math
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import p9_tracking_verify as verify  # noqa: E402


@pytest.mark.parametrize(
    ("name", "origin", "sign"), [("train_positive", 7.34, 1), ("train_negative", 7.66, -1)]
)
def test_cosine_training_motion_and_load_have_independent_ramps(name, origin, sign):
    times = np.array([0, 0.0075, 0.00875, 0.010, 0.012, 0.024, 0.030])
    angle, speed, accel, load, torque = verify.reference_motion(name, times)
    np.testing.assert_allclose(speed[[0, 4, 5, 6]], sign * np.array([0, 0.2, 0.4, 0.4]))
    np.testing.assert_allclose(
        accel[[0, 4, 5, 6]], [0, sign * 0.2 * math.pi / 0.024, 0, 0], atol=1e-13
    )
    np.testing.assert_allclose(load, sign * np.array([0, 0, 0.0075, 0.015, 0.015, 0.015, 0.015]))
    travel = np.array([0, 0.2 * (0.012 - 0.024 / math.pi), 0.0048, 0.0072])
    np.testing.assert_allclose(angle[[0, 4, 5, 6]], origin + sign * np.rad2deg(travel))
    np.testing.assert_allclose(torque, 0.002 * accel + 1e-5 * speed + load)


def test_prior_nominal_keeps_original_ramp_horizon_and_step_load():
    times = np.array([0, 0.00745, 0.0075, 0.01495, 0.015, 0.03])
    angle, speed, accel, load, torque = verify.reference_motion("prior_nominal", times)
    ramp = 2 / 0.015
    np.testing.assert_allclose(speed, [0, ramp * times[1], 1, ramp * times[3], 2, 2])
    np.testing.assert_allclose(accel, [ramp, ramp, ramp, ramp, 0, 0])
    np.testing.assert_allclose(load, [0, 0, 0.042, 0.042, 0.042, 0.042])
    np.testing.assert_allclose(angle[[0, 2, 4, 5]], np.rad2deg([0, 0.00375, 0.015, 0.045]))
    np.testing.assert_allclose(torque, 0.002 * accel + 1e-5 * speed + load)


def test_tracking_tail_uses_all_100_endpoints_and_includes_exact_error_limit():
    omega = np.zeros(601)
    ref = np.zeros_like(omega)
    omega[500] = 9  # Exactly 25 ms is outside the scored tail.
    omega[501] = -0.04
    result = verify.verdict(omega, ref, 0.9, 0.94, 16.0, True, 0.04)
    assert result["tracking"] and result["electrical"] and result["joint"]
    assert result["tail_peak_rad_s"] == 0.04
    omega[501] = -0.041  # A clean terminal sample cannot erase this earlier excursion.
    result = verify.verdict(omega, ref, 0.9, 0.94, 16.0, True, 0.04)
    assert not result["tracking"] and result["electrical"] and not result["joint"]


@pytest.mark.parametrize(
    ("sample", "edge", "bus", "checks"),
    [
        (0.95, 0.95, 10.8, (False, False, True)),
        (0.94, 0.95, 16.0, (True, False, True)),
        (0.1, 0.2, 16.0001, (True, True, False)),
    ],
)
def test_good_tracking_with_an_electrical_violation(sample, edge, bus, checks):
    speed = np.full(601, 0.4)
    result = verify.verdict(speed, speed, sample, edge, bus, True, 0.04)
    assert result["tracking"] and not result["electrical"] and not result["joint"]
    assert tuple(result[k] for k in ("sample_current_ok", "dwell_current_ok", "bus_ok")) == checks


def test_truncated_prefix_cannot_pass_even_when_all_observed_errors_are_zero():
    speed = np.full(598, 0.4)
    result = verify.verdict(speed, speed, 0.1, 0.2, 10.8, False, 0.04)
    assert result["tail_peak_rad_s"] is None
    assert not result["tracking"] and not result["joint"]


def test_periodic_range_finds_stationary_points_across_repeated_angle_seams():
    def curve(degrees):
        return np.cos(np.deg2rad(4 * degrees))

    lo, hi = verify.periodic_range(
        curve, np.array([0, 45]), np.array([84.0, 37.0, -96.0]), np.array([99.0, 48.0, -81.0])
    )
    np.testing.assert_allclose(lo, [curve(99), -1, curve(-81)])
    np.testing.assert_allclose(hi, [1, curve(37), 1])
