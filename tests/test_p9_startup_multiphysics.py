"""Check the clocks and standards used for the temperature and bus interventions."""

import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import p9_startup_multiphysics as study


def test_interval_power_uses_cumulative_differences_only_after_initialization():
    class Bridge:
        energy = 0.0

        def observations(self):
            return {field: self.energy for field in study.POWER_FIELDS.values()}

    bridge = Bridge()
    recorder = study.TickObservations(bridge)
    assert recorder()["copper_power_w"] == ""
    bridge.energy = 0.001
    assert recorder()["copper_power_w"] == pytest.approx(20.0)
    bridge.energy = 0.0008
    assert recorder()["bridge_power_w"] == pytest.approx(-4.0)


def test_pair_compares_equal_endpoints_without_scoring_state_after_terminal_event():
    def row(tick, w):
        return dict(
            tick=tick,
            t_s=tick * study.TS,
            speed_rad_s=w,
            speed_ref_rad_s=1.0,
            i_a_a=0.0,
            i_b_a=0.0,
            i_c_a=0.0,
            torque_nm=0.0,
        )

    first = [row(0, 0.0), row(1, 2.0), row(2, 3.0), row(3, 12.0)]
    second = [row(0, 0.0), row(1, 1.0), row(2, 5.0)]
    comparison = study.compare(first, second, ("speed_rad_s",))
    assert comparison["common_steps"] == 2
    assert comparison["second_minus_first"]["speed_rad_s"]["rms"] == pytest.approx((2.5) ** 0.5)
    assert comparison["second_minus_first"]["speed_rad_s"]["end"] == 2.0
    assert comparison["first_metrics"]["end_speed_rad_s"] == 3.0
    second[1]["t_s"] += 0.5 * study.TS
    with pytest.raises(ValueError, match="sampling clock"):
        study.compare(first, second, ("speed_rad_s",))


def test_schema_pins_switched_waveforms_and_edges_for_treatment_pairs():
    ref = json.loads(study.ANCHOR.read_bytes())
    assert (
        ref["switching_report_sha256"]
        == "e60ab9840a577e32b9bcdb444a9017a0f7e3a049b3d8ab948307598e416c3ac0"
    )
    assert {(r["case"], r["arm"]) for r in ref["runs"]} == {
        (c[0], a) for c in study.CASES for a in study.ARMS
    }
    assert len({r["edges_sha256"] for r in ref["runs"]}) == 4
    assert len({r["waveform_sha256"] for r in ref["runs"]}) == 4
    assert dict(study.STARTS) == {"cold": 25.0, "hot": 65.0}
    assert set(study.ABLATIONS) == {"freeze_resistance", "fixed_bus_reading"}
