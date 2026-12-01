import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import p9_target_verify as verify  # noqa: E402


def test_signed_ramp_and_mirrored_prefix_score():
    times = [-0.001, 0, 0.0075, 0.015, 0.03]
    assert [verify.reference("holdout", t) for t in times] == [0, 0, 1, 2, 2]
    assert [verify.reference("mirror", t) for t in times] == [0, 0, -1, -2, -2]
    # The run stops during the ramp. Score only the two retained endpoints.
    endpoints = [0.00375, 0.0075]
    forward = verify.speed_metrics(endpoints, [0.25, 0.5], "holdout")
    reverse = verify.speed_metrics(endpoints, [-0.25, -0.5], "mirror")
    assert forward == pytest.approx(
        {"samples": 2, "rmse_rad_s": np.sqrt(0.15625), "peak_rad_s": 0.5, "bias_rad_s": -0.375}
    )
    assert reverse == pytest.approx({**forward, "bias_rad_s": 0.375})


def test_speed_score_without_an_accepted_endpoint():
    assert verify.speed_metrics([], [], "mirror") == {
        "samples": 0,
        "rmse_rad_s": None,
        "peak_rad_s": None,
        "bias_rad_s": None,
    }


def test_stationary_preserves_amplitude_and_rejects_common_mode():
    angles = np.array([0, np.pi / 2, -2.31])
    balanced = 2.4 * np.cos(angles[:, None] - np.array([0, 2 * np.pi / 3, -2 * np.pi / 3]))
    common = np.array([5.4, -1.8, 0.19])[:, None]
    expected = 2.4 * np.exp(1j * angles)
    np.testing.assert_allclose(verify.stationary(balanced + common), expected, atol=1e-14)
    np.testing.assert_allclose(verify.stationary(balanced), expected, atol=1e-14)


def test_actual_bridge_rejects_same_tick_command():
    times = np.array([0, verify.PERIOD, 2 * verify.PERIOD])
    requested = np.array([[0.5, 0.5, 0.5], [0.8, 0.4, 0.2], [0.1, 0.8, 0.4]])
    # The recorded voltages are consistent with the applied duties, but the
    # bridge applies each new command immediately instead of holding it one tick.
    voltage = verify.stationary(verify.BUS * requested)
    data = {
        "tick": np.arange(3),
        "t_s": times,
        "speed_ref_rad_s": [verify.reference("nominal", t) for t in times],
        "load_nm": np.zeros(3),
        "v_alpha_v": voltage.real,
        "v_beta_v": voltage.imag,
    }
    for index, phase in enumerate("abc"):
        data[f"i_{phase}_a"] = np.zeros(3)
        data[f"applied_duty_{phase}"] = requested[:, index]
        data[f"requested_duty_{phase}"] = requested[:, index]

    def unexpected_field(*args):
        pytest.fail("bridge timing must be checked before replaying the field")

    with pytest.raises(ValueError, match="physical actuation delay"):
        verify.verify_trace("nominal", "native_foc", data, {}, 0.0, unexpected_field, True)


def test_check_rejects_nan():
    with pytest.raises(ValueError, match="phase current"):
        verify.check("phase current", [0.0, np.nan], [0.0, 0.0])
