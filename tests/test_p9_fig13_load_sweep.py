import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1] / "benchmarks"
sys.path.insert(0, str(ROOT))
from p9_fig13_load_sweep import response  # noqa: E402


def test_load_observation_window_speed_base_and_current_vector_norm():
    t = np.array([0, 0.75, 1.0, 1.5])
    # A pre-load peak is deliberately larger than any post-load current.
    raw = {
        "speed": (t, np.array([0.0, 0.49, 0.4, 0.52])),
        "torque": (t, np.array([0, 0, 1, 0.75])),
        "id": (t, np.array([99.0, 0.0, 3.0, 0.0])),
        "iq": (t, np.array([99.0, 0.0, 4.0, 0.0])),
    }
    cfg = dict(
        schedule=dict(load_step_s=0.75, speed_step_pu=0.5, load_step_nm=14.6),
        nominal=dict(f_nom=50),
        motor=dict(n_p=2),
        solver=dict(stop_s=1.5),
    )
    row = response(cfg, dict(current_peak_a=2, torque_nm=20), raw, 1.0)
    assert row["speed_dip_rpm"] == pytest.approx((0.49 - 0.4) * 1500)
    assert row["final_offset_rpm"] == pytest.approx(0.02 * 1500)
    assert row["peak_current_a"] == 10 and row["peak_current_time_s"] == 1
    assert row["final_torque_nm"] == 15
    raw["iq"] = (t + 0.01, raw["iq"][1])
    with pytest.raises(ValueError, match="clocks"):
        response(cfg, dict(current_peak_a=2, torque_nm=20), raw, 1.0)
