"""Regression tests for field frames, SI torque, and complete endpoint sampling."""

import csv
import math
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy.interpolate")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import p9_spmsm_torque_port as port

from oeal.transforms import inverse_clarke, inverse_park


def test_ideal_torque_in_both_frames_with_omitted_position_term():
    pairs = 4
    frame = 0.77
    d, q = 0.1, -0.4
    pd, pq = 0.06, -0.001
    ia, ib = inverse_park(d, q, frame)
    fa, fb = inverse_park(pd, pq, frame)
    torque = port.fundamental(d, q, pd, pq, pairs)
    assert torque == pytest.approx(-0.1434)
    assert port.fundamental(ia, ib, fa, fb, pairs) == pytest.approx(torque)
    rows = np.array([[0.2, d, q, pd, pq, torque + 0.5], [0.3, 0, 0, pd, 0, 0.5]])
    metrics, estimate, _ = port.score(rows, lambda x: 0.5, pairs)
    assert estimate[1] == 0
    assert metrics["fundamental_rmse_mnm"] == pytest.approx(500)
    assert metrics["corrected_peak_mnm"] == pytest.approx(0.0, abs=1e-12)


def test_cogging_periodic_seam_and_domain():
    grid = np.zeros((91, 6))
    grid[:, 0] = np.deg2rad(np.arange(91))
    grid[:, 5] = np.sin(np.deg2rad(np.arange(91) * 4))
    grid[0, 5], grid[-1, 5] = 0.01, -0.01
    cogging = port.open_torque(grid)
    assert cogging([0, 90, 180]) == pytest.approx([0, 0, 0])
    assert cogging(22.5) == pytest.approx(1, abs=1e-6)
    grid[1, 2] = 1.6
    with pytest.raises(ValueError, match="exceeds"):
        port.score(grid, cogging, 4)


def test_endpoints_use_last_dwell_and_reject_inconsistent_frame(tmp_path, monkeypatch):
    monkeypatch.setattr(port, "TICKS", 2)
    path = tmp_path / "switching.csv"
    rows = []
    theta = math.pi / 8
    for tick in range(2):
        for frac in (0.25, 1):
            row = dict(
                tick=tick,
                end_s=(tick + frac) * port.TS,
                theta_rad=theta,
                id_a=0.0,
                iq_a=-0.2 * frac,
                torque_nm=-0.075 * frac,
            )
            ia, ib = inverse_park(0, row["iq_a"], 4 * theta)
            fa, fb = inverse_park(0.065, -0.0002, 4 * theta)
            row.update(flux_alpha_wb=fa, flux_beta_wb=fb)
            for phase, i, f in zip(
                "abc", inverse_clarke(ia, ib), inverse_clarke(fa, fb, 0.002), strict=True
            ):
                row["i_" + phase + "_a"] = i
                row["flux_" + phase + "_wb"] = f
            rows.append(row)

    def save():
        with path.open("w") as stream:
            w = csv.DictWriter(stream, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

    save()
    selected, errors = port.extract_ticks(path, 0, 4)
    assert list(selected[:, 2]) == pytest.approx([-0.2, -0.2])
    assert max(errors.values()) < 1e-9
    rows[-1]["iq_a"] *= -1
    save()
    with pytest.raises(ValueError, match="transform check"):
        port.extract_ticks(path, 0, 4)
