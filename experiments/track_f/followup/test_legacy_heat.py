"""Supplemental tests enabled when the later synthetic benchmark is available."""

import csv
import json

import numpy as np
import pytest

from experiments.track_f.followup.legacy_heat import audit


@pytest.fixture(scope="module")
def fixture(tmp_path_factory):
    benchmark = pytest.importorskip("benchmarks.track_f_synthetic")
    reference = tmp_path_factory.mktemp("legacy_heat") / "reference"
    benchmark.run(reference)
    return benchmark, reference


def test_capture_heat(fixture, tmp_path):
    benchmark, reference = fixture
    originals = (benchmark.ThermalNetwork, benchmark.thermal_euler, benchmark.tnn_euler)
    result = audit(benchmark, reference, tmp_path)
    assert (benchmark.ThermalNetwork, benchmark.thermal_euler, benchmark.tnn_euler) == originals
    assert all(v is True for v in result["checks"].values())
    json.dumps(result, allow_nan=False)
    with (tmp_path / "heat.csv").open() as f:
        values = list(csv.DictReader(f))
    assert len(values) == 300 and list(values[0]) == list(result["units"])
    assert result["units"]["power_board_w"] == "W"
    assert result["units"]["rate_junction_k_s"] == "K/s"
    assert result["units"]["expected_delta_junction_k"] == "K"
    first = values[0]
    # At the first junction, (4 W + (32 - 38) K / 0.8 K/W) / 0.5 J/K = -7 K/s.
    assert float(first["rate_junction_k_s"]) == -7
    assert float(first["oltem_next_junction_c"]) == 34.5
    assert float(first["perturbed_next_junction_c"]) == 35.75
    assert float(first["expected_delta_junction_k"]) == pytest.approx(1.25, abs=1e-12)
    for i, row in enumerate(values):
        assert float(row["time_s"]) == i / 2 and float(row["next_time_s"]) == (i + 1) / 2
        if i:
            for label in ("native", "tnn", "oltem", "perturbed"):
                for node in ("winding", "core", "junction", "board"):
                    assert row[f"{label}_{node}_c"] == values[i - 1][f"{label}_next_{node}_c"]
            for node in ("case", "sink"):
                assert row[f"native_{node}_c"] == values[i - 1][f"native_next_{node}_c"]
        assert float(row["zoh_error_k"]) < 1e-10
    metrics = result["metrics"]
    assert metrics["max_wrong_sign_error_k"] == pytest.approx(15.0)
    assert metrics["max_wrong_boundary_error_k"] > 0.0005
    assert metrics["max_euler_zoh_gap_k"] == pytest.approx(1.5134024719522, abs=1e-10)


def test_reject_altered_summary(fixture, tmp_path):
    benchmark, reference = fixture
    report = json.loads((reference / "summary.json").read_bytes())
    report["TNN_and_OLTEM"]["detuning_K"] = 1
    (tmp_path / "summary.json").write_text(json.dumps(report))
    output = tmp_path / "result"
    output.mkdir()
    with pytest.raises(ValueError, match="thermal summary"):
        audit(benchmark, tmp_path, output)
    assert not list(output.iterdir())


def test_bad_heat_ports_rejected(fixture):
    benchmark, _ = fixture
    g = np.zeros((4, 6))
    g[0, 1] = -1
    with pytest.raises(ValueError, match="invalid thermal ports"):
        benchmark.thermal_euler(np.zeros(4), np.zeros(2), g, np.ones(4), np.ones(4), 0.5)
    with pytest.raises(ValueError, match="invalid TNN conductances"):
        benchmark.tnn_euler(np.zeros(4), np.zeros(2), np.zeros(14), np.zeros(4), np.ones(4))
