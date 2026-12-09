import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p9_tracking_continuation import BAND, BITS, TS, DigitalEncoder, response, sensor_error  # noqa: E402


@pytest.mark.parametrize("direction", [-1, 1])
def test_past_code_slope_unwraps_in_both_directions(direction):
    transducer = DigitalEncoder()
    scale = math.tau / 2**BITS
    # One code per sample across the absolute zero crossing.
    for k in range(90):
        raw = direction * (k - 40) * scale
        measured, speed = transducer(raw)
        assert abs(math.remainder(raw - measured, math.tau)) < 1e-13
        if k:
            assert speed == pytest.approx(direction * scale / TS, rel=1e-12)
        else:
            assert speed == 0
    assert transducer.transitions == 89


def test_static_encoder_does_not_synthesize_velocity_from_sub_resolution_motion():
    transducer = DigitalEncoder()
    for i in range(300):
        assert transducer(0.49 * transducer.scale * math.sin(i / 20)) == (0.0, 0.0)
    assert transducer.transitions == 0


def test_sustained_grade_keeps_transient_failure_even_if_terminal_speed_recovers():
    rows = [dict(tick=k, t_s=k * TS, speed_ref_rad_s=0.4, speed_rad_s=0.4) for k in range(6)]
    rows[3]["speed_rad_s"] = np.float64(0.4 + 2 * BAND)
    scored = response(rows, after_tick=2)
    assert json.loads(json.dumps(scored)) == scored
    assert scored["samples"] == 3 and scored["in_band_samples"] == 2
    assert scored["first_outside_ms"] == pytest.approx(1000 * 3 * TS)
    assert response(rows, after_tick=6)["peak_error_rad_s"] is None


def test_encoder_errors_compare_measurements_with_command_sample_before_motion():
    t = DigitalEncoder()
    rows = [dict(theta_rad=0.0, speed_rad_s=0.0)]
    a, v = t(0)
    rows.append(
        dict(theta_rad=0.0005, speed_rad_s=0.013, encoder_angle_rad=a, encoder_speed_rad_s=v)
    )
    s = sensor_error(rows, t)
    assert s["velocity_rmse_rad_s"] == 0 and s["peak_angle_error_deg"] == 0
