import csv
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_brake_duration import extract_dwell, improvement_windows, read_dwell, trailing  # noqa: E402


def test_partial_edges_and_sign_changing_torque():
    # Error increases linearly from -10 to +10 mNm on [0.5, 1.5] seconds.
    samples = [(0, -0.140), (0.75, -0.125), (2, -0.100)]
    delta, rms = trailing(samples, [s[0] for s in samples], 0.5, 1.5)
    assert delta == pytest.approx(0.0, abs=1e-14)
    assert rms == pytest.approx(10 / math.sqrt(3))
    with pytest.raises(ValueError, match="coverage"):
        trailing(samples, [s[0] for s in samples], 0.5, 2.1)


def test_extract_preserves_boundary_brackets_and_values(tmp_path):
    p = tmp_path / "switching.csv"
    with p.open("w") as f:
        writer = csv.writer(f)
        writer.writerow(("end_s", "torque_nm", "gate_a"))
        for t in (0.0001, 0.075, 0.076, 0.0763, 0.094, 0.097):
            writer.writerow((t, -0.12 + 2 * t, 0))
    dest = tmp_path / "dwell.csv.gz"
    extract_dwell(p, dest)
    actual = read_dwell(dest)
    assert actual == read_dwell(p)[2:]
    opts = (0.07625, 0.080)
    assert trailing(actual, [s[0] for s in actual], *opts) == trailing(
        read_dwell(p), [s[0] for s in read_dwell(p)], *opts
    )
    valid = dest.read_bytes()
    p.write_text("end_s,torque_nm\n0.076,-.13\n0.095,-.1\n")
    with pytest.raises(ValueError, match="missing final"):
        extract_dwell(p, dest)
    assert dest.read_bytes() == valid


def test_strict_windows_need_all_points_and_keep_single_ticks():
    clock = [t * 0.05 for t in range(6)]
    pairs = [
        ([1.0] * 6, [0.9, 0.9, 0.0, 1.0, 0.9, 0.9]),
        ([-1.0] * 6, [-1.0 + 1e-12, -0.8, 1.0, -0.8, -0.8, -0.8]),
    ]
    assert improvement_windows(clock, pairs) == [
        dict(start_ms=0.05, end_ms=0.05, samples=1),
        dict(start_ms=0.20, end_ms=0.25, samples=2),
    ]
    with pytest.raises(ValueError, match="complete clock"):
        improvement_windows(clock, pairs + [([1.0], [0.0])])
