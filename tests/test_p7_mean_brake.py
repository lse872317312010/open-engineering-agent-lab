import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_mean_brake import PeriodMeanBrake  # noqa: E402


class LinearField:
    def nodes(self, _angle):
        return (np.array([[-1.0], [0.0], [1.0]]),)

    def sample(self, _angle, q):
        return ([q],)


def test_crossings_are_causal_and_startup_is_excluded():
    controller = PeriodMeanBrake(LinearField(), -0.3, 0.88, 0.5)
    assert controller.command(0, 5, 0)[2] == []
    assert controller.command(1, 20, 0)[2] == []
    q, _, events = controller.command(3, 50, 0)
    np.testing.assert_allclose(events, [[30, 5 / 3, 0, -0.45], [45, 8 / 3, 0, -0.6]])
    assert q == pytest.approx(-0.6)


def test_feedforward_clipping_and_reversal_restart():
    ff = PeriodMeanBrake(LinearField(), -0.3, 0.6, 0.0)
    ff.command(0, 0, 1.2)
    q, y, updates = ff.command(1, 15, 1.4)
    np.testing.assert_allclose([q, y], [-0.3, 1.0])
    np.testing.assert_allclose(updates, [[15, 1.0, 1.0, -0.3]])
    fb = PeriodMeanBrake(LinearField(), -0.3, 0.6, 1.0)
    fb.command(0, 0, 1.0)
    assert fb.command(1, 15, 1.0)[0] == -0.6
    assert fb.command(2, 14, -1.0)[2] == []
    assert fb.command(3, 29, -1.0)[2] == []
    assert fb.command(4, 30, -1.0)[0] == pytest.approx(0.1)
    fb.reset()
    assert fb.command(0, 0, 0)[0] == pytest.approx(-0.3)


def test_mesh_correction_uses_time_weight_and_dense_mean():
    from p7_mean_mesh_review import analyze

    points = [
        dict(angle_deg=k / 2, time_s=(k / 30) ** 2, table_mnm=400, refined_mnm=400 + (k / 30) ** 2)
        for k in range(31)
    ]
    (row,) = analyze(points, [dict(start_deg=0, end_deg=15, mean_mnm=-120)])
    assert row["correction_mnm"] == pytest.approx(0.5)
    assert row["correction_1deg_mnm"] == pytest.approx(0.5)
    assert row["estimated_refined_mnm"] == pytest.approx(-119.5)
    with pytest.raises(ValueError, match="31"):
        analyze(points[:-1], [dict(start_deg=0, end_deg=15, mean_mnm=-120)])


def test_ripple_uses_cogging_phase_and_reserves_bias_current():
    class PeriodicField(LinearField):
        def nodes(self, angle):
            return (super().nodes(angle)[0] + 0.8 * np.sin(np.deg2rad(24 * angle)),)

    controller = PeriodMeanBrake(PeriodicField(), -0.7, 0.88, 0.0, 0.48)
    for tick, angle in enumerate([0, 3.75, 7.5, 11.25, 15, 18.75]):
        command = controller.command(tick, angle, 0.0)[0]
        assert command == pytest.approx(-0.7 - 0.18 * np.sin(np.deg2rad(24 * angle)))
    flat = PeriodMeanBrake(LinearField(), -0.3, 0.88, 0.0, 0.48)
    assert flat.command(0.0, 3.75, 0.0)[0] == pytest.approx(-0.3)


def test_ripple_check_requires_three_matching_sectors_and_all_three_gates():
    from copy import deepcopy

    from p7_ripple_review import compare

    base = dict(
        request={"dc_bus_v": 11.4, "allocator": "period-mean"},
        target_mnm=-120,
        result_sha256="abc",
        windows=[
            dict(
                start_deg=i,
                end_deg=i + 15,
                peak_to_peak_mnm=100,
                instant_error_rms_mnm=50,
                mean_mnm=-120,
            )
            for i in (0, 15, 30)
        ],
    )
    d = deepcopy(base)
    d["request"]["ripple_amplitude_a"] = 0.48
    d["pass"] = True
    for w in d["windows"]:
        w["peak_to_peak_mnm"] = 89
    compare(d, base)
    assert d["ripple_pass"] and d["worst_reduction_pct"] == pytest.approx(11)
    for w in d["windows"]:
        w["peak_to_peak_mnm"] = 90
    compare(d, base)
    assert d["ripple_pass"] and d["worst_reduction_pct"] == 10
    d["pass"] = False
    compare(d, base)
    assert not d["ripple_pass"]
    d["pass"] = True
    d["windows"][-1]["end_deg"] = 60
    compare(d, base)
    assert d["worst_reduction_pct"] is None and not d["ripple_pass"]
    d["request"]["dc_bus_v"] = 13.0
    with pytest.raises(ValueError, match="match"):
        compare(d, base)


def test_ramp_uses_engagement_clock_and_restarts_on_reset():
    controller = PeriodMeanBrake(LinearField(), -0.3, 0.88, 0.0, ramp_s=0.01)
    for tick, expected in enumerate([0, -0.15, -0.30, -0.30]):
        value, _, _ = controller.command(4 + tick * 0.005, 5 + tick, 0)
        assert value == pytest.approx(expected)
    controller.reset()
    assert controller.command(6, 9, 0)[0] == 0


@pytest.mark.parametrize("duration", [-1, float("nan"), float("inf")])
def test_invalid_brake_ramp_rejected(duration):
    with pytest.raises(ValueError, match="ramp"):
        PeriodMeanBrake(LinearField(), -0.3, 0.88, 0.0, ramp_s=duration)


def test_phase_correction_uses_end_boundary_and_wraps_with_electrical_period():
    bias = [0.006, 0.001, 0.002, 0.003, 0.004, 0.005]
    observer = PeriodMeanBrake(LinearField(), -0.2, 0.88, 1.0, sector_bias_nm=bias)
    observer.command(0, 75, 0)
    _, _, events = observer.command(2, 105, 0)
    np.testing.assert_allclose([ev[2] for ev in events], [-0.006, -0.001])
    np.testing.assert_allclose([ev[3] for ev in events], [-0.394, -0.593])


def test_phase_calibration_rejects_incomplete_or_nonfinite_values():
    for invalid in [[0.0] * 5, [float("nan")] * 6]:
        with pytest.raises(ValueError, match="six"):
            PeriodMeanBrake(LinearField(), -0.3, 0.88, 0.0, sector_bias_nm=invalid)
