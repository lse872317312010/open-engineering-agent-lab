import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_trim_envelope import choose, pareto  # noqa: E402


def case(cap, impulse, torque, peak_v=14):
    return dict(
        cap_a=cap,
        scores=dict(
            final_error_mnms=impulse,
            torque_tracking_rms_mnm=torque,
            off_ms=None,
            peak_phase_a=0.4,
            peak_v=peak_v,
        ),
    )


def test_budget_uses_magnitudes_and_includes_exact_boundary():
    grid = [
        case(0, -5, 8),
        case(0.02, -4.9, 10),
        case(0.05, -4.7, 10.02),
        case(0.1, -4.5, 8.5, 16.01),
    ]
    assert choose(grid, 25)["cap_a"] == 0.02
    assert choose(grid, 0)["cap_a"] == 0
    assert choose(grid, 26)["cap_a"] == 0.05
    with pytest.raises(ValueError):
        choose(grid, float("nan"))


def test_dominance_allows_equal_performance():
    assert pareto([case(0, 3, 5), case(0.01, -3, 5), case(0.02, 3, 6), case(0.03, -2, 8)]) == [
        True,
        True,
        False,
        True,
    ]
