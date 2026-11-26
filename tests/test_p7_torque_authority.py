"""Extrema must include the zero-current knot of the piecewise-linear field slice."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_torque_authority import current_range  # noqa: E402


@pytest.mark.parametrize(
    ("nodes", "limit", "expected"),
    [
        ((1, 3, 0), 0.5, (1.5, 3)),
        ((3, 0, 2), 0.5, (0, 1.5)),
        ((1, 3, 0), 0, (3, 3)),
        ((-1, 2, 5), 1, (-1, 5)),
    ],
)
def test_current_range(nodes, limit, expected):
    assert current_range(nodes, limit) == expected
