"""Test field-domain guards, SI mechanics, and censored-run comparison rules."""

import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))

import p9_target_loop as study
from p7_live_coupling import MotorState
from p7_live_xfemm import FieldSample

from oeal.transforms import inverse_clarke


class LinearTestField:
    zero = 0.0

    def sample(self, ab, theta):
        d, q = study.park(*ab, study.P * theta)
        assert abs(d) <= 0.6 + 1e-12 and abs(q) <= 1.5 + 1e-12
        return FieldSample(
            np.array(inverse_clarke(*ab)),
            np.array(inverse_clarke(*(ab * 0.001))),
            0.0,
            [0.0, 0.0],
            0,
            0,
        )


def test_domain_trial_never_evaluates_field_outside_characterized_hull():
    field = LinearTestField()
    current = np.array([0.59, 0.0])
    state = MotorState(current, 0.0, 0.0, field.sample(current, 0.0))
    with pytest.raises(study.DomainStop) as caught:
        study.field_step(field, state, 0.0, study.TS, np.array([1.0, 0.0]), 0.0, np.eye(2) * 0.001)
    d = caught.value.detail
    assert d["last_id_a"] <= 0.6 < d["trial_id_a"]
    assert 0 < d["attempted_ms"] - d["last_in_domain_ms"] <= study.TS / 128 * 1000 + 1e-12
    assert state.current_ab_a[0] == 0.59


def test_signed_load_actually_moves_free_rotor_and_terminal_clock():
    field = LinearTestField()
    zeros = np.zeros(2)
    for sign in (-1, 1):
        initial = MotorState(zeros, 0.0, 0.0, field.sample(zeros, 0.0))
        final, f, w = study.field_step(
            field, initial, 0.0, study.TS, zeros, sign * 0.061, np.eye(2) * 0.001
        )
        expected = -sign * 0.061 * study.TS / (study.J + study.B * study.TS / 2)
        assert final.speed_rad_s == pytest.approx(expected)
        assert final.theta_rad == pytest.approx(study.TS * expected / 2)
        assert f <= 2e-10 and w <= 3e-7
    assert study.speed_command(study.RAMP / 2, -1) == pytest.approx(-1)
    assert study.speed_command(study.END, 1) == 2.0


def test_prefix_scoring_excludes_initialization_and_includes_trip_sample():
    zero = dict(
        speed_rad_s=0.0, speed_ref_rad_s=0.0, i_a_a=0.0, i_b_a=0.0, i_c_a=0.0, torque_nm=0.0
    )
    trip = dict(zero, speed_rad_s=1.0, speed_ref_rad_s=2.0, i_b_a=-0.97)
    rest = dict(zero, speed_rad_s=5.0, speed_ref_rad_s=2.0)
    assert study.metrics([zero])["speed_rmse_rad_s"] is None
    prefix = study.metrics([zero, trip])
    assert prefix["speed_rmse_rad_s"] == 1
    assert prefix["peak_phase_a"] == 0.97
    assert study.metrics([zero, trip, rest])["speed_rmse_rad_s"] == pytest.approx(np.sqrt(5))


def test_matched_load_checks_entire_prefix_and_first_loaded_endpoint():
    from p9_target_matched_load import MATCHED_LOAD, NOMINAL_LOAD, compare

    boundary = round(study.LOAD_TIME / study.TS)
    row = dict(
        speed_rad_s="0",
        id_a="0",
        iq_a="0",
        torque_nm="0",
        i_a_a="0",
        i_b_a="0",
        i_c_a="0",
        load_nm="0",
    )
    nominal = [row.copy() for _ in range(boundary + 2)]
    matched = [r.copy() for r in nominal]
    nominal[-1]["load_nm"] = str(NOMINAL_LOAD)
    matched[-1]["load_nm"] = str(MATCHED_LOAD)
    matched[-1]["speed_rad_s"] = "-0.000475"
    result = compare(nominal, matched)
    assert result["identical_unloaded_rows"] == boundary + 1
    assert result["matched_minus_nominal_at_ms"]["7.55"]["speed_rad_s"] == -0.000475
    with pytest.raises(ValueError, match="post-load"):
        compare(nominal[:-1], matched[:-1])
    matched[boundary]["iq_a"] = "0.1"
    with pytest.raises(ValueError, match="before load onset"):
        compare(nominal, matched)
