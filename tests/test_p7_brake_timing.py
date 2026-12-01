import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_brake_timing import DELAYS, END_S, FIT, TAIL_S, select, tail_metrics, tail_samples  # noqa: E402


def test_worst_fit_point_and_off_fallback():
    rows = {
        (a, load, 1, d): dict(eligible=True, improvement_pct=0) for a, load in FIT for d in DELAYS
    }
    assert select(rows) == 0
    for a, load in FIT:
        rows[a, load, 1, 80]["improvement_pct"] = 2
        rows[a, load, 1, 92]["improvement_pct"] = 1
    rows[0.28, 0.042, 1, 80]["eligible"] = False
    assert select(rows) == 92


def test_linear_window_interpolates_and_integrates_square(tmp_path):
    p = tmp_path / "switching.csv"
    p.write_text("end_s,torque_nm\n0.09,-0.12225\n0.094,-0.11825\n0.097,-0.11525\n")
    samples = list(tail_samples(p))
    assert [x for x, _ in samples] == [TAIL_S, 0.094, END_S]
    delta = END_S - TAIL_S
    assert tail_metrics(samples, 1000 * delta**2 / 2) == pytest.approx(1000 * delta / math.sqrt(3))
    with pytest.raises(ValueError, match="impulse"):
        tail_metrics(samples, 1)
