"""Analytical fixed-flux-gradient and fixed-torque limit of the coupling driver."""

import sys
from pathlib import Path

import numpy as np
import pytest

from oeal.transforms import inverse_clarke

pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_live_coupling import MotorState, advance  # noqa: E402
from p7_live_xfemm import FieldSample  # noqa: E402

sys.path.pop(0)


def test_live_field_circuit_matches_resistive_and_mechanical_limits():
    inductance = np.array([.002, .003])
    resistance, load, inertia, damping, dt = .4, .02, .003, .01, .00015
    initial_i = np.array([.4, -.6])
    voltage = np.array([.8, -.3])
    torque, initial_speed, initial_angle = .1, 1.5, .6

    def field(current_ab, _):
        return FieldSample(
            np.asarray(inverse_clarke(*current_ab)),
            np.asarray(inverse_clarke(*(inductance * current_ab + [0.025, 0.001]))),
            torque, np.zeros(2), 0, 0,
        )

    state = MotorState(initial_i, initial_angle, initial_speed, field(initial_i, initial_angle))
    step = advance(state, dt, voltage, resistance, load, inertia, damping,
                   np.diag(inductance), field, flux_tolerance=1e-12, speed_tolerance=1e-12)
    expected_i = ((inductance - dt * resistance / 2) * initial_i + dt * voltage) / (
        inductance + dt * resistance / 2)
    expected_speed = ((inertia - dt * damping / 2) * initial_speed + dt * (torque - load)) / (
        inertia + dt * damping / 2)
    np.testing.assert_allclose(step.state.current_ab_a, expected_i, atol=1e-12, rtol=0)
    assert step.state.speed_rad_s == pytest.approx(expected_speed, abs=1e-12)
    assert step.state.theta_rad == pytest.approx(
        initial_angle + dt * (initial_speed + expected_speed) / 2, abs=1e-12)
