"""Requires the optional later OEAL synthetic benchmark on PYTHONPATH."""

import csv
import json

import pytest

from experiments.track_f.followup.legacy_magnetic import GRID, _point, _stationary, audit


@pytest.fixture(scope="module")
def reference(tmp_path_factory):
    benchmark = pytest.importorskip("benchmarks.track_f_synthetic")
    pytest.importorskip("scipy")
    folder = tmp_path_factory.mktemp("magnetic") / "reference"
    benchmark.run(folder)
    return benchmark, folder


def test_static_map(reference, tmp_path):
    report = audit(*reference, tmp_path)
    json.dumps(report, allow_nan=False)
    assert all(v is True for v in report["checks"].values())
    with (tmp_path / "map.csv").open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 60
    assert list(rows[0]) == list(report["units"])
    for row in rows:
        r, k = int(row["radius_a"]), int(row["half_angle_index"])
        assert 0 < k < GRID
        assert _stationary(*_point(r, k)) < 0 <= _stationary(*_point(r, k + 1))
        assert int(row["feasible"]) == (float(row["omega_rad_s"]) == 50)
        assert 50 < float(row["base_speed_rad_s"]) < 300
        assert float(row["frozen_slope_nm_rad"]) < -1e-5


def test_tampered_map(reference, tmp_path):
    benchmark, folder = reference
    with (folder / "magnetic.csv").open(encoding="utf-8") as stream:
        header, *rows = csv.reader(stream)
    rows[0][2:4] = ["0", "1"]  # Still on the current circle, no longer optimal.
    rows[1][6] = "1"
    path = tmp_path / "magnetic.csv"

    def write():
        with path.open("w", newline="", encoding="utf-8") as stream:
            csv.writer(stream).writerows([header, *rows])

    write()
    checks = audit(benchmark, tmp_path, tmp_path)["checks"]
    assert checks["current_circle"]
    failed = ("global_quadrant_optima", "full_derivative", "feasibility_flags", "torque", "voltage")
    for key in failed:
        assert not checks[key]
    rows[-1] = rows[0]
    write()
    with pytest.raises(ValueError, match="duplicate"):
        audit(benchmark, tmp_path, tmp_path)
    rows.pop()
    write()
    with pytest.raises(ValueError, match="incomplete"):
        audit(benchmark, tmp_path, tmp_path)
    rows[0][3] = "nan"
    write()
    with pytest.raises(ValueError, match="invalid"):
        audit(benchmark, tmp_path, tmp_path)
