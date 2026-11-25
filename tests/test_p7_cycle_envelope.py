"""Check the static torque allocation against analytic voltage and current limits."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_cycle_envelope import CycleEnvelope, windows  # noqa: E402


def example():
    coeff = np.zeros((4, 180, 3, 4))
    coeff[3, :, :, 0] = [-.4, .1, .6]
    return CycleEnvelope(dict(schema="oeal.cycle-envelope.v1", pole_pairs=4, step_deg=.5,
                              electrical_zero_rad=0., model_sha256={}, resistance_ohm=1.,
                              seam={"passed": True}, coefficients=coeff))


def test_projection_clamps_torque_and_checks_line_voltage():
    env = example()
    cmd = env.command(0, -.4, 0, np.sqrt(3) / 2)
    assert cmd["status"] == "clipped"
    assert cmd["iq_a"] == pytest.approx(-.5)
    assert cmd["applied_nm"] == pytest.approx(-.15)
    for angle in (-90, 0, 90, 180):
        cmd = env.command(angle, -.12, 0, 12)
        assert cmd["status"] == "within"
        assert cmd["iq_a"] == pytest.approx(-.44)
    assert env.command(0, -.12, 0, 12, .2)["iq_a"] == pytest.approx(-.2)
    assert env.command(0, -.12, 0, 12, 0)["iq_a"] == pytest.approx(0.)
    with pytest.raises(ValueError):
        env.command(0, -.12, 0, 0)


def test_disconnected_voltage_windows_and_common_mode_invariance():
    volts = np.array([[0,0,0],[2,-2,0],[0,0,0]], dtype=float)
    observed = windows(volts, 1., 1.)
    assert observed == [(0,-1.,-.75),(1,.75,1.)]
    assert windows(volts + np.array([[1.],[10.],[-12.]]), 1., 1.) == observed
    assert windows(np.repeat([[2.,0.,-2.]], 3, axis=0), 3.5, 1.) == []
