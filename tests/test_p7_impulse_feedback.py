import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_impulse_feedback import ImpulseFeedback  # noqa: E402


def make(**kw):
    return ImpulseFeedback(
        dict(
            sample_period_s=0.001,
            rotor_inertia_kg_m2=0.002,
            viscous_damping_nm_per_rad_s=0.01,
            impulse_gain_a_per_nms=65,
            reference_current_limit_a=0.88,
        )
        | kw
    )


def test_uses_past_load_and_encoder_differences():
    f = make(impulse_load_scale=0.5)
    f.sample(0, 1, 0, None, 0)
    assert f.sample(1, 1.02, 0.1, -0.12, -0.3)[1]["impulse_est_nms"] == 0
    out, s = f.sample(2, 1.04, 0.4, -0.12, -0.3)
    assert s["impulse_est_nms"] == pytest.approx(0.00005 + 0.0002)
    assert out == pytest.approx(-0.3 + 65 * (-0.00012 - 0.00025))
    f.sample(3, 1.06, 0, None, 0)
    assert f.sample(4, 1.08, 0, -0.12, -0.3)[1]["impulse_est_nms"] == 0


def test_delayed_trim_and_current_cap():
    f = make(impulse_enable_ms=2)
    f.sample(0, 0, 0, None, 0)
    f.sample(1, 0, 0, -1, -0.8)
    assert f.sample(2, 1, 0, -1, -0.8)[0] == -0.8
    out, s = f.sample(3, 2, 0, -1, -0.8)
    assert out == -0.88
    assert s["trim_applied_a"] == pytest.approx(-0.08)
    assert s["trim_requested_a"] < -0.2


@pytest.mark.parametrize("cap", [0, 0.0125, 0.05, 0.15])
def test_custom_cap_bounds_both_current_directions(cap):
    for direction in (-1, 1):
        f = make(impulse_trim_limit_a=cap)
        f.sample(0, 0, 0, None, 0)
        f.sample(1, 0, 0, -1, 0)
        out, status = f.sample(2, direction, 0, -1, 0)
        assert out == pytest.approx(-direction * cap)
        assert status["trim_applied_a"] == out


@pytest.mark.parametrize("cap", [-0.01, 0.89, float("nan"), float("inf")])
def test_invalid_explicit_trim_cap(cap):
    with pytest.raises(ValueError, match="trim limit"):
        make(impulse_trim_limit_a=cap)
