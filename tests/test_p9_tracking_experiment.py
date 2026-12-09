"""Endpoint/current/voltage grading and compact, lossless gate-bit evidence."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy.interpolate")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p9_coupled_bridge import SINK_EDGE_COLUMNS
from p9_tracking_experiment import EdgeRecorder, tracking_grade


def test_only_the_full_completed_tail_can_pass():
    rows = [dict(speed_rad_s=1.0, speed_ref_rad_s=0.0) for _ in range(601)]
    for row in rows[-100:]:
        row["speed_rad_s"] = np.float64(0.04)

    def grade(status="completed", peak=0.94, voltage=16):
        return tracking_grade(
            rows, dict(status=status), dict(edge_peak_a=peak, max_bus_v=voltage), 0.04, 0.03
        )

    assert grade()["passed"]
    assert json.loads(json.dumps(grade()))["speed_pass"] is True
    assert not grade(peak=0.95)["passed"]
    assert not grade(voltage=16.00001)["passed"]
    assert not grade(status="sampled_overcurrent")["passed"]
    rows[-100]["speed_rad_s"] = 0.04001
    assert not grade()["speed_pass"]


def test_compact_edges_preserve_numeric_signs_and_gate_order(tmp_path):
    row = dict.fromkeys(SINK_EDGE_COLUMNS, 0.0)
    row.update(
        gate_abc="101", tick=8, end_s=0.0004, ia_a=0.22, ib_a=-0.82, ic_a=0.60, bridge_a=0.82
    )
    rec = EdgeRecorder()
    rec.writerow(tuple(row[k] for k in SINK_EDGE_COLUMNS))
    path = tmp_path / "edges.npz"
    rec.save(path)
    with np.load(path, allow_pickle=False) as z:
        assert z["gate_bits"].tolist() == [5] and z["tick"].tolist() == [8]
        assert z["ib_a"][0] == -0.82 and z["bridge_a"][0] == 0.82
