"""Independent voltage, complementary blanking and sampled offset limits."""

import sys
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_bridge import gated_intervals, pole_voltages, sensed_ab, validate  # noqa: E402

SETTINGS = dict(
    deadtime_ns=500, on_resistance_ohm=0.035, diode_drop_v=0.7, offset_abc_a=[0.01, -0.01, 0]
)


def test_poles_and_readback_follow_electrical_signs():
    currents = np.array([1.0, -0.4, -0.6])
    poles = pole_voltages([1, 0, 1], [0, 1, 1], currents, 11.4, SETTINGS)
    np.testing.assert_allclose(poles, [11.365, 12.1, 12.1])
    poles = pole_voltages([1, 0, 0], [1, 0, 0], currents, 11.4, SETTINGS)
    np.testing.assert_allclose(poles, [-0.7, 0.014, 0.021])
    np.testing.assert_allclose(sensed_ab(np.zeros(2), [0.01, -0.01, 0]), [0.01, -0.01 / np.sqrt(3)])
    np.testing.assert_allclose(sensed_ab(np.zeros(2), [0.01, 0.01, 0.01]), 0, atol=1e-15)
    for bad in (
        {"deadtime_ns": 25000},
        {"diode_drop_v": -1},
        {"offset_abc_a": [0, 1]},
        {"zero_abc_a": [0]},
        {"zero_abc_a": [0, float("inf"), 0]},
    ):
        with pytest.raises(ValueError):
            validate(SETTINGS | bad, 50e-6)


def test_carrier_transition_timing_and_short_pulses():
    pytest.importorskip("motulator")
    if version("motulator") != "0.25.0":
        pytest.skip("carrier timing requires the drive kit’s pinned motulator 0.25.0")
    from p7_live_field_loop import switching_intervals
    from p7_takeover_pwm import TakeoverPWM

    ts = 50e-6
    ideal = TakeoverPWM(0)
    physical = TakeoverPWM(0, deadtime_s=500e-9)
    previous = None
    until = np.zeros(3)
    now = 0.0
    for duty in ([0.5, 0.5, 0.5], [0.001, 0.999, 0.5], [1, 0, 0.01], [0, 1, 0.99]):
        rows = list(gated_intervals(switching_intervals(ideal, ts, duty, 12), physical(ts, duty)))
        assert sum(row[0] for row in rows) == pytest.approx(ts, abs=1e-15)
        for h, cmd, _, blank in rows:
            if previous is not None:
                until[np.asarray(cmd) != previous] = now + 500e-9
            if h > 1e-15:
                assert list(now + h / 2 < until) == list(blank)
            previous = np.asarray(cmd)
            now += h
