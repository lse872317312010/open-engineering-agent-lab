"""Check the portable kit's public numeric interfaces without invoking a long native solve."""

import sys
from pathlib import Path

import pytest

pytest.importorskip("skfem")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_drive_experiment import average_torque_per_tick  # noqa: E402
from p7_drive_field_point import parse_request  # noqa: E402


def test_torque_mean_weights_nonuniform_dwells_and_carries_endpoint_across_ticks():
    field = {"tick": [0, 0, 1], "dwell_s": [.25, .75, 1.], "torque_nm": [2., 4., -4.]}
    assert average_torque_per_tick(field, 0., 2, 1.) == [2.5, 0.]
    with pytest.raises(ValueError, match="incomplete"):
        average_torque_per_tick(field, 0., 3, 1.)


def test_static_field_request_requires_a_balanced_finite_three_wire_excitation():
    case = {"schema": "oeal.field-request.v1", "angle_deg": .25,
            "current_abc_a": [0., .4, -.4], "grid": "grid1-open"}
    assert parse_request(case) == (.25, [0., .4, -.4], "grid1-open")
    for phases in ([0, .4, .4], [True, -.6, -.4], [0, float("nan"), 1]):
        with pytest.raises(ValueError):
            parse_request(case | {"current_abc_a": phases})
