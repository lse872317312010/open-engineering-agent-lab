import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_brake_tolerance import requests  # noqa: E402
from p7_brake_tolerance_review import phase_currents  # noqa: E402


def test_drift_preserves_zero_and_pairs_all_operating_points():
    base = dict(
        speed_rad_s=26,
        allocator="period-mean",
        bridge=dict(offset_abc_a=[-0.01, 0.01, 0.0], zero_abc_a=[-0.009, 0.011, 0.0]),
    )
    cases = dict(requests(base))
    assert len(cases) == 18
    for name, r in cases.items():
        assert r["bridge"]["zero_abc_a"] == base["bridge"]["zero_abc_a"]
        assert sum(r["bridge"]["offset_abc_a"]) == pytest.approx(0)
        partner = cases[name.split("-a")[0] + "-a0"]
        assert r | {"ripple_amplitude_a": 0.0} == partner
    assert cases["v108-d-30-a45"]["bridge"]["offset_abc_a"] == [-0.04, 0.04, 0]
    assert base["bridge"]["offset_abc_a"] == [-0.01, 0.01, 0]


def test_tick_start_readback_cannot_replace_dwell_peak():
    sample = dict(
        request={"bridge": {"offset_abc_a": [0.02, -0.02, 0], "zero_abc_a": [0, 0, 0]}},
        signals={
            "dwell": dict(
                tick=[0, 0, 1, 1],
                end_s=[0.01, 0.02, 0.03, 0.04],
                i_a_a=[0.3, 0.6, 1.1, 0.8],
                i_b_a=[-0.15, -0.3, -0.55, -0.4],
                i_c_a=[-0.15, -0.3, -0.55, -0.4],
            ),
            "control": dict(
                tick=[0, 1],
                id_start_a=[0.02, 0.62],
                iq_start_a=[-0.02 / np.sqrt(3)] * 2,
                start_s=[0, 0.02],
                voltage_limited=[0, 1],
            ),
            "sensor": dict(tick=[0, 1], read_electrical_rad=[0.0, 0.0]),
        },
    )
    metrics, trace = phase_currents(sample)
    assert (
        metrics["peak_a"] == 1.1 and metrics["over_ticks"] == 1 and metrics["first_over_tick"] == 1
    )
    assert metrics["true_at_tick_start_a"] == pytest.approx(0.6)
    assert metrics["read_at_tick_start_a"] == pytest.approx(0.62)
    assert trace["peak_a_a"] == [0.6, 1.1]
    sample["signals"]["control"]["id_start_a"][1] = 1.1
    with pytest.raises(ValueError, match="readback"):
        phase_currents(sample)
