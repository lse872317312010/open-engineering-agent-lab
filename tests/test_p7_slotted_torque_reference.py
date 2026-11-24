"""The sampled lookup follows a linear torque limit and stays inside the measured domain."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_slotted_torque_reference import ReverseTorqueReference  # noqa: E402

sys.path.pop(0)


def test_torque_reference_interpolates_before_inverting_and_reports_current_limit():
    config = {
        "mechanical_angles_deg": [0., .5], "iq_axis_a": [-1., 0.],
        "upper_torque_nm": [[-.4, 0.], [-.1, .3]], "target_torque_nm": -.12,
    }
    table = ReverseTorqueReference(config, current_limit=1.)
    iq, torque, status = table.select(.25)
    assert iq == pytest.approx(-.675)
    assert torque == pytest.approx(-.12)
    assert status == "within_map"
    assert table.select(.5) == (-1., -.1, "negative_limit")
    assert table.select(-.001) is None
    assert table.select(.501) is None


def test_torque_reference_rejects_nonmonotonic_torque_or_a_different_current_limit():
    config = {
        "mechanical_angles_deg": [0., .5], "iq_axis_a": [-1., 0.],
        "upper_torque_nm": [[-.4, 0.], [.3, .3]], "target_torque_nm": -.12,
    }
    with pytest.raises(ValueError, match="strictly increase with q"):
        ReverseTorqueReference(config, current_limit=1.)
    with pytest.raises(ValueError, match="configured negative current limit"):
        ReverseTorqueReference(config, current_limit=.8)
