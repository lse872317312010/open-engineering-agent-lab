import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_brake_horizon import DwellIntegral  # noqa: E402


def test_partial_dwell_integral_handles_slopes_and_both_edges():
    q = DwellIntegral([0, 1, 3], [-2, 2, 2])
    np.testing.assert_allclose(q.at([0, 0.5, 1, 2, 3]), [0, -0.5, 0, 2, 4])
    with pytest.raises(ValueError, match="outside"):
        q.at(3.1)
    with pytest.raises(ValueError, match="increasing"):
        DwellIntegral([0, 0], [1, 2])
