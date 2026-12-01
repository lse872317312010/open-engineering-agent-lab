"""Verify source/sink branch switching and reconstruction without controller or field truth."""

import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy.interpolate")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p9_coupled_bridge import dc_midpoint
from p9_regen_sink_trial import audit_edges


@pytest.mark.parametrize(
    "initial_v,bridge_a,expected_source,expected_sink",
    [(10.8, 1.1, True, False), (11.5, 0.1, False, False), (12.0, -0.8, False, True)],
)
def test_piecewise_midpoint_with_receptive_branch(
    initial_v, bridge_a, expected_source, expected_sink
):
    dt = 40e-6
    v = dc_midpoint(initial_v, bridge_a, dt, True)
    source = max(0.0, 10.8 - v)
    sink = max(0.0, (v - 12.0) / 2.0)
    assert (source > 0) == expected_source
    assert (sink > 0) == expected_sink
    assert 80e-6 * (2 * v - 2 * initial_v) == pytest.approx(
        dt * (source - bridge_a - sink), abs=1e-18
    )
    if not expected_sink:
        assert v == dc_midpoint(initial_v, bridge_a, dt)
    else:
        assert v < dc_midpoint(initial_v, bridge_a, dt)


def test_reader_reconstructs_charge_split_and_detects_corrupted_gates(tmp_path):
    dt = 2e-4
    ia = np.array([-1.0, -1.0, -1.0, -0.5, 0.0])
    mid, end = [], []
    last_v = 10.8
    for ibus in (ia + np.r_[0.0, ia[:-1]]) / 2:
        # Independent scalar KCL solved with bisection, not the production midpoint law.
        low, high = 0.0, 30.0
        for _ in range(70):
            m = (low + high) / 2.0
            source = max(0.0, 10.8 - m)
            sink = max(0.0, (m - 12.0) / 2)
            residual = 80e-6 * (2 * m - 2 * last_v) - dt * (source - ibus - sink)
            if residual > 0:
                high = m
            else:
                low = m
        mid.append((low + high) / 2)
        last_v = low + high - last_v
        end.append(last_v)
    data = dict(
        start_s=dt * np.arange(5),
        end_s=dt * np.arange(1, 6),
        bus_mid_v=np.array(mid),
        bus_v=np.array(end),
        ia_a=ia,
        ib_a=-ia / 2,
        ic_a=-ia / 2,
        gate_bits=np.full(5, 4),
    )
    path = tmp_path / "sample.npz"
    np.savez_compressed(path, **data)
    rec = audit_edges(path)
    assert rec["peak_bus_v"] > 12 and rec["peak_sink_a"] > 0
    assert 0 < rec["first_sink_conduction_ms"] < rec["end_ms"]
    assert rec["sink_port_j"] == pytest.approx(rec["sink_receptive_j"] + rec["sink_resistor_j"])
    assert rec["bridge_j"] < 0 and rec["max_dc_balance_j"] < 1e-15
    data["gate_bits"][1] = 1
    np.savez_compressed(path, **data)
    with pytest.raises(ValueError, match="charge balance"):
        audit_edges(path)
