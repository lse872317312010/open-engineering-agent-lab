"""Angle-indexed inversion, identical speed law, measurement isolation and saturation."""

import math
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy.interpolate")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p9_tracking_controller import IQ_MAX, EncoderTracking, TorqueMap


class Capture:
    def step(self, params, state, inputs):
        self.params, self.inputs = params, inputs
        return 0, [0.0] * 8


def fixture():
    angle = np.deg2rad(np.arange(91)) * 4
    zero = 0.08 * np.cos(angle)
    return TorqueMap(np.column_stack((zero - 0.36 * 1.5, zero, zero + 0.40 * 1.5)))


def test_only_change_is_torque_conversion_with_unequal_current_slopes():
    table = fixture()
    core = Capture()
    mapped = EncoderTracking(core, (0.0011, 0.00135), table)
    linear = EncoderTracking(Capture(), (0.0011, 0.00135))
    args = dict(
        i_abc_a=(0, 0, 0),
        dc_bus_v=10.8,
        speed_ref_rad_s=0.0,
        encoder_position_rad=0.0,
        encoder_speed_rad_s=0.0,
    )
    mapped.step(**args)
    linear.step(**args)
    assert mapped.diagnostics["torque_request_nm"] == linear.diagnostics["torque_request_nm"] == 0
    assert linear.diagnostics["iq_reference_a"] == 0
    assert mapped.diagnostics["iq_reference_a"] == pytest.approx(-0.08 / 0.36)
    assert core.inputs[1] == pytest.approx(-0.08 / 0.36)
    assert table.bounds(0) == pytest.approx(table.bounds(math.pi / 2))
    assert table.bounds(-math.pi / 4)[1] == pytest.approx(-0.08)
    with pytest.raises(TypeError):
        mapped.step(**args, actual_field_torque_nm=1.2)


def test_saturated_command_holds_integrator_and_uses_causal_acceleration():
    c = EncoderTracking(Capture(), (0.0011, 0.00135), fixture())
    args = dict(i_abc_a=(0, 0, 0), dc_bus_v=9.0, encoder_position_rad=0.0, encoder_speed_rad_s=0.0)
    c.step(**args, speed_ref_rad_s=1.0)
    assert c.diagnostics["reference_accel_rad_s2"] == pytest.approx(20000)
    assert c.diagnostics["iq_reference_a"] == pytest.approx(IQ_MAX)
    assert c.diagnostics["torque_limited"] == 1 and c.integrator == 0
    c.step(**args, speed_ref_rad_s=1.0)
    assert c.diagnostics["reference_accel_rad_s2"] == 0
    assert c.core.params[4] == pytest.approx(9 / math.sqrt(3))
