import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import p9_startup_authority as authority  # noqa: E402


def test_command_at_left_edges_of_load_and_acceleration_steps():
    ticks = np.array([0, 149, 150, 299, 300, 599])
    angle, speed, accel, load, torque = authority.command(2.35, 0.061, 1, ticks)
    slope = 2 / 0.015
    t = ticks * 50e-6
    expected_speed = [0, slope * t[1], 1, slope * t[3], 2, 2]
    expected_accel = np.array([slope, slope, slope, slope, 0, 0])
    expected_load = np.array([0, 0, 0.061, 0.061, 0.061, 0.061])
    # Integrate the ramp analytically, extending with constant speed after 15 ms.
    travel = [0, slope * t[1] ** 2 / 2, 0.00375, slope * t[3] ** 2 / 2, 0.015, 0.0449]
    np.testing.assert_allclose(angle, np.deg2rad(2.35) + travel)
    np.testing.assert_allclose(speed, expected_speed)
    np.testing.assert_allclose(accel, expected_accel)
    np.testing.assert_allclose(load, expected_load)
    np.testing.assert_allclose(
        torque, 0.002 * expected_accel + 1e-5 * np.array(expected_speed) + load
    )


def test_mirrored_command_reverses_travel_velocity_acceleration_load_and_torque():
    ticks = np.arange(600)
    forward = authority.command(2.35, 0.061, 1, ticks)
    reverse = authority.command(-2.35, -0.061, -1, ticks)
    for positive, negative in zip(forward, reverse, strict=True):
        np.testing.assert_allclose(negative, -positive)
    # Load torque has its own sign independent of the commanded travel direction.
    _, _, _, load, torque = authority.command(-2.35, 0.061, -1, np.array([300]))
    np.testing.assert_allclose(load, [0.061])
    np.testing.assert_allclose(torque, [0.061 - 2e-5])


def test_command_excludes_terminal_endpoint_with_no_following_interval():
    with pytest.raises(ValueError, match="interval starts"):
        authority.command(0, 0.042, 1, np.array([600]))


def test_bilinear_torque_bounds_include_internal_current_grid_lines():
    d_nodes = np.array([-0.6, 0.0, 0.6])
    q_nodes = np.array([-1.5, 0.0, 1.5])
    angles = np.array([0, 0.3, -0.21])

    def evaluate(theta, d, q):
        central_d = 1 - np.abs(d) / 0.6
        central_q = 1 - np.abs(q) / 1.5
        torque = np.sin(theta) + central_d * (2 * central_q - 0.5 * q / 1.5)
        return np.zeros_like(torque, dtype=complex), torque

    # All four outer corners return just sin(theta). The maximum is at (0, 0)
    # and the minimum is on the internal d=0 grid line at q=+1.5 A.
    low, high = authority.torque_bounds(evaluate, angles, d_nodes, q_nodes)
    np.testing.assert_allclose(low, np.sin(angles) - 0.5)
    np.testing.assert_allclose(high, np.sin(angles) + 2)
