import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_startup_bus import StartupBus  # noqa: E402


def test_finite_source_and_return_paths_have_separate_power_terms():
    link = StartupBus(10.8, 0.95, 1, True, True, 80, 5)
    dt = 5e-6
    for demand in [0.5] * 40 + [-1.0] * 400:
        v0 = link.v
        row = link.commit(dt, demand)
        assert row["source_a"] >= 0 and row["sink_a"] >= 0
        assert row["source_a"] * row["sink_a"] == 0
        assert (link.v - v0) * 1e-4 == pytest.approx(
            dt * (row["source_a"] - row["sink_a"] - demand), abs=1e-16
        )
        assert row["balance_j"] == pytest.approx(0, abs=1e-13)
    assert row["sink_j"] > 0 and row["source_r_j"] > 0
    assert link.sampled_voltage() == row["bus_v"]


def test_latched_sample_drives_next_tick_and_fixed_reading_is_independent():
    link = StartupBus(10.8, 0.95, 1, True, False, 80, 5)
    assert not link.detect(0, np.array([0.94, 0]))
    assert not link.detect(1, np.array([0.95, 0]))
    assert link.detect(2, np.zeros(2))
    link.commit(5e-6, -0.5)
    assert link.v > 10.8 and link.sampled_voltage() == 10.8
