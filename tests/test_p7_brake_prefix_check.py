import hashlib
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from p7_brake_prefix_check import integrals, prefix  # noqa: E402


def test_native_prefix_requires_exact_rows_and_extra_reference_data(tmp_path):
    early = tmp_path / "short.csv"
    full = tmp_path / "long.csv"
    early.write_bytes(b"time,value\r\n1,0\r\n")
    full.write_bytes(early.read_bytes() + b"2,4\r\n")
    assert prefix(early, full) == dict(
        data_rows=1, sha256=hashlib.sha256(early.read_bytes()).hexdigest()
    )
    full.write_bytes(early.read_bytes())
    with pytest.raises(ValueError, match="proper prefix"):
        prefix(early, full)
    full.write_bytes(b"time,value\r\n1,2\r\n2,4\r\n")
    with pytest.raises(ValueError, match="line 2"):
        prefix(early, full)


def test_partial_dwell_edges_keep_square_integral():
    # y = 2t - 1; exact integrals on [0.25, 1.75].
    signed, rms = integrals([0.0, 1.0, 2.0], [-1, 1, 3], 0.25, 1.75)
    assert signed == pytest.approx(1.5)
    assert rms == pytest.approx(math.sqrt(1.75))
