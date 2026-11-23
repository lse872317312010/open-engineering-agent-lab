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
