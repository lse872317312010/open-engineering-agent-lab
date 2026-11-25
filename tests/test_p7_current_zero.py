"""Check independent zero-current validation and capture rejection."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_current_zero import capture, estimate  # noqa: E402


def test_holdout_does_not_train_zero():
    train = [(0, 2, -2, 0), (1, 4, -4, 0)]
    check = [(0, 4, -4, 1), (1, 4, -4, -1)]
    report = estimate(train, check)
    assert report["zero_abc_a"] == [3, -3, 0]
    assert report["holdout_mean_after_a"] == [1, -1, 0]
    assert report["holdout_rms_before_a"] == [4, 4, 1]
    assert report["holdout_rms_after_a"] == [1, 1, 1]


@pytest.mark.parametrize("last", ["0,0,0,0", "1,nan,0,0", "1,,0,0"])
def test_bad_capture_rejected(tmp_path, last):
    path = tmp_path / "capture.csv"
    path.write_text("time_ms,ia_a,ib_a,ic_a\n0,0,0,0\n" + last + "\n")
    with pytest.raises(ValueError):
        capture(path)
