import sys
from pathlib import Path

import pytest

BENCH = Path(__file__).resolve().parents[1] / "benchmarks"
sys.path.insert(0, str(BENCH))
from p9_figure4_reference import sample_lines  # noqa: E402
from p9_score_fig4 import score, summarize  # noqa: E402


def test_folded_and_vertical_published_lines_retain_all_intersections():
    samples = sample_lines([(0, 0), (0.02, 2), (0.01, 3), (0.03, 3), (0.03, 5)])
    assert samples["low"][:5] == [0, 1, 2, 3, None]
    assert samples["high"][:5] == [0, 3, 3, 5, None]
    assert samples["values"][:5] == [0, 2, 2.5, 4, None]


def test_score_uses_shared_support_and_signed_model_minus_publication():
    report = summarize([0, 0.01, 0.02], [0, 0.5, 0.5], [None, 0.75, 0])
    assert report["points"] == 2
    assert report["rmse_pu"] == pytest.approx((0.3125 / 2) ** 0.5)
    assert report["bias_pu"] == 0.125
    assert report["time_of_max_s"] == 0.02
    assert report["signed_error_at_max_pu"] == 0.5
    assert report["max_abs_rpm"] == 750


def test_nonfinite_trace_clock_is_rejected(tmp_path):
    target = tmp_path / "paper"
    target.mkdir()
    with (target / "trace.csv").open("w") as f:
        f.write("t_s,w_m_pu,w_ref_pu\n")
        for i in range(8001):
            f.write(f"{i / 1000 if i != 1000 else 'nan'},0,0\n")
    with pytest.raises(ValueError, match="1 ms"):
        score(BENCH / "assets/p9-fig4-reference.json", tmp_path)
