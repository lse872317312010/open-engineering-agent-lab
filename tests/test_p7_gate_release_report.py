import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_gate_release_report import COLUMNS, EDGE, metrics  # noqa: E402


def test_voltage_jump_and_strict_current_threshold():
    rows = []
    for t, current, start_v, end_v in [
        (0.094, 0.05, 18, 12),
        (0.094005, 0.001, 14, 13),
        (0.094010, 0, 12, 12),
        (0.094015, 0.002, 12, 12),
        (0.094020, 0.0009, 12, 12),
    ]:
        row = dict.fromkeys(COLUMNS, 0.0)
        row.update(
            end_s=t,
            dwell_s=0.000005,
            i_a_a=current,
            i_b_a=-current,
            bus_start_v=start_v,
            bus_v=end_v,
        )
        rows.append(row)
    m = metrics(rows, 0)
    assert m["peak_bus_v"] == 14
    assert m["peak_bus_side"] == "start"
    assert m["peak_bus_ms"] == pytest.approx(1000 * EDGE)
    assert m["cut_bus_left_v"] == 12
    assert m["cut_bus_right_v"] == 14
    assert m["settled_below_1ma_ms"] == pytest.approx(0.020)
    assert m["last_above_1ma_ms"] == pytest.approx(0.015)
    rows[-1]["i_a_a"] = 0.001
    assert metrics(rows, 0)["settled_below_1ma_ms"] is None
