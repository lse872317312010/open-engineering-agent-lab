"""Checks independent of the chart data, profile assignments, and published scores."""

import csv
import json
from math import fsum

import pytest

from experiments.track_f.followup.sheng import native_drive
from oeal.ir import document_hash
from oeal.multiphysics import JOINT_COLUMNS


@pytest.fixture(scope="module")
def drive(tmp_path_factory):
    from pathlib import Path

    here = Path(__file__).parent
    cfg = json.loads((here / "input.json").read_bytes())["native"]
    out = tmp_path_factory.mktemp("sheng-drive")
    rec = native_drive.run_native(here.parents[3], out, cfg)

    def read(key):
        with (out / rec[key]).open(newline="") as stream:
            return [{k: float(v) for k, v in r.items()} for r in csv.DictReader(stream)]

    return rec, read("native_trace"), read("native_control")


def test_export_reconstructs_native_raw_stream(drive):
    result, windows, control = drive
    assert len(windows) == 8 and len(control) == 401
    assert list(windows[0]) == list(result["native_units"])
    assert list(control[0]) == list(result["native_control_units"])
    assert result["native_units"]["eq4_rate_error_k_s"] == "K/s"
    raw = {
        "columns": JOINT_COLUMNS,
        "units": [result["native_control_units"][name] for name in JOINT_COLUMNS],
        "samples": [[row[name] for name in JOINT_COLUMNS] for row in control],
        "sample_semantics": "control_ticks_and_endpoint",
    }
    assert document_hash({"control": raw}) == result["native_raw_sha256"]
    assert all(v is True for v in result["checks"].values())
    assert result["metrics"]["native_noise_screen"] == "unknown"


def test_reintegrate_on_actual_timestamps(drive):
    result, windows, control = drive
    assert all(r["iq_a"] == 0 for r in control[:102]) and control[102]["iq_a"] > 0
    for i, r in enumerate(windows):
        assert (r["start_tick"], r["end_tick"]) == (50 * i, 50 * i + 50)
        block = control[50 * i:50 * i + 51]
        assert (r["time_s"], r["next_time_s"]) == (block[0]["time_s"], block[-1]["time_s"])
        for source, name in [("copper_w", "copper"), ("board_loss_w", "device")]:
            integral = fsum((b["time_s"] - a["time_s"]) * (a[source] + b[source]) / 2
                            for a, b in zip(block[:-1], block[1:], strict=True))
            assert abs(integral - r[name + "_j"]) < 1e-14
            assert abs(integral - 0.0025 * r[name + "_w"]) < 1e-14
    # A right-endpoint substitution fails at the first powered window.
    assert abs(windows[2]["copper_w"] - control[150]["copper_w"]) > 4
    assert result["metrics"]["native_peak_storage_gap_j"] < 5e-6
    assert 0 < result["metrics"]["peak_hold_gap_k"] < 1e-4
    assert 0 < result["metrics"]["peak_rollout_gap_k"] < .002


def test_cut_direction_and_first_powered_increment(drive):
    _, windows, _ = drive
    for r in windows[:2]:
        assert r["native_junction_c"] == r["eq4_board_c"] == 25
    # At ambient, all conductive terms vanish. The port at junction has C = 0.5 J/K.
    start = windows[2]
    assert start["eq4_junction_c"] == pytest.approx(25 + start["device_j"] / .5, abs=1e-11)
    assert start["eq4_board_c"] == 25
    for i, r in enumerate(windows[3:], 3):
        old = windows[i - 1]
        flow = (old["native_junction_c"] - old["native_board_c"]) / .8
        assert flow > 0 and r["cut_local_junction_delta_w"] == pytest.approx(flow, abs=1e-9)
        assert r["cut_local_board_delta_w"] == pytest.approx(-flow, abs=1e-9)
        assert r["cut_junction_c"] > r["eq4_junction_c"]
        assert r["cut_board_c"] < r["eq4_board_c"]
        assert r["cut_winding_c"] == r["eq4_winding_c"]
    assert windows[-1]["descriptor_state_gap_k"] > 0
    assert windows[-1]["descriptor_power_gap_w"] == 0


def test_invalid_native_fixture_is_rejected_before_any_simulation(tmp_path):
    (tmp_path / "fixture.json").write_text("{}")
    cfg = {"fixture": "fixture.json", "fixture_sha256": "0" * 64}
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        native_drive.run_native(tmp_path, tmp_path, cfg)
