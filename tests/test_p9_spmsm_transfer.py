import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p9_spmsm_transfer import centered_linear_duties  # noqa: E402


def test_centered_linear_duties_preserve_line_voltages():
    duties, span = centered_linear_duties(0, 6 / math.sqrt(3), 0, 6)
    assert duties == pytest.approx((0.5, 1, 0))
    assert span == pytest.approx(1)
    rotated, _ = centered_linear_duties(6 / math.sqrt(3), 0, math.pi / 2, 6)
    assert rotated == pytest.approx(duties)


@pytest.mark.parametrize("bus,q", [(0, 0), (float("nan"), 1), (6, 4)])
def test_unsupported_voltage_is_excluded_from_matched_domain(bus, q):
    with pytest.raises(ValueError):
        centered_linear_duties(0, q, 0, bus)
