"""Check the PWM delay and optional initial duty against the voltage integral."""

import sys
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pytest

from oeal.transforms import clarke

pytest.importorskip("motulator")
if version("motulator") != "0.25.0":
    pytest.skip("the live field loop uses the motulator 0.25.0 PWM API", allow_module_level=True)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_takeover_pwm import TakeoverPWM  # noqa: E402

sys.path.pop(0)


def voltage_integral(pwm, command):
    dt, gates = pwm(50e-6, command)
    voltage = np.asarray([clarke(*(12 * gate[0]))[:2] for gate in gates])
    return dt @ voltage / 50e-6


@pytest.mark.parametrize("initial", [None, (.5, .56, .44)])
def test_takeover_commits_first_control_duty_after_exactly_one_sample(initial):
    cold1, cold2 = (.56, .5, .44), (.5, .5, .5)
    pwm = TakeoverPWM(1, initial)
    expectations = [np.zeros(2) if initial is None else clarke(*(12 * np.array(initial)))[:2],
                    clarke(*(12 * np.array(cold1)))[:2], np.zeros(2)]
    for duty, expected in zip((cold1, cold2, cold2), expectations, strict=True):
        np.testing.assert_allclose(voltage_integral(pwm, duty), expected, atol=.004, rtol=0)


def test_three_carrier_cycles_preserve_a_full_control_period_of_delay():
    duration = 50e-6
    preload = (.50, .56, .44)
    next_duty = (.52, .42, .58)
    carrier = TakeoverPWM(1, preload, cycles_per_sample=3)
    # Compare all segments with three independently scheduled carrier periods.
    carrier_reference = TakeoverPWM(0)
    for queued, applied in ((next_duty, preload), (preload, next_duty)):
        durations, gates = carrier(duration, queued)
        expected = [carrier_reference(duration / 3, applied) for _ in range(3)]
        np.testing.assert_allclose(durations, np.concatenate([part[0] for part in expected]),
                                   atol=1e-15, rtol=0)
        np.testing.assert_array_equal(gates, np.concatenate([part[1] for part in expected]))
        assert durations.sum() == pytest.approx(duration, abs=1e-15)
        voltage = np.asarray([clarke(*(12 * gate[0]))[:2] for gate in gates])
        average = durations @ voltage / duration
        np.testing.assert_allclose(average, clarke(*(12 * np.array(applied)))[:2],
                                   atol=.004, rtol=0)
