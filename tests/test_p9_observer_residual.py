"""Guard against scoring an observer output against the following plant endpoint."""

import csv
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("scipy.interpolate")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import p9_observer_residual as audit


@pytest.mark.parametrize("shift_clock", [False, True])
def test_torque_time_alignment_and_offline_addition(tmp_path, monkeypatch, shift_clock):
    table = tmp_path / "table.json"
    table.write_text("{}")
    monkeypatch.setattr(audit, "TABLE_SHA", audit.sha(table))
    monkeypatch.setattr(
        audit,
        "CyclePlant",
        lambda *args: SimpleNamespace(sample=lambda ab, theta: SimpleNamespace(torque_nm=theta)),
    )
    trace = tmp_path / "trace.tsv"
    with trace.open("w", newline="") as stream:
        w = csv.writer(stream, delimiter="\t")
        w.writerow(
            [
                "tick",
                "t_s",
                "theta_rad",
                "i_a_a",
                "i_b_a",
                "i_c_a",
                "flux_alpha_wb",
                "flux_beta_wb",
                "torque_nm",
                "tau_est_nm",
            ]
        )
        w.writerows(
            [
                [0, 0, 4, 0, 0, 0, 0, 0, 5, ""],
                [1, 0.001, 5, 0, 0, 0, 0, 0, 7, 1],
                [2, 0.003 if shift_clock else 0.002, 6, 0, 0, 0, 0, 0, 999, 2],
            ]
        )
    run = dict(trace_path=trace.name, trace_sha256=audit.sha(trace), completed_steps=2)
    report = dict(
        sample_s=0.001,
        pole_pairs=4,
        geometry_zero_rad=0.0,
        cycle_table_sha256=audit.sha(table),
        cases=[dict(key="test", controllers=dict(observer_vhz=run, observer_vhz_target_gain=run))],
    )
    (tmp_path / "report.json").write_text(json.dumps(report))
    if shift_clock:
        with pytest.raises(ValueError, match="clocks"):
            audit.compare(tmp_path, table)
        return
    first, second = audit.compare(tmp_path, table)["cases"]
    for arm in (first, second):
        assert arm["aligned_time_range_ms"] == [0.0, 1.0]
        assert arm["estimated_minus_field_range_nm"] == [-5.0, -4.0]
        assert arm["estimated_vs_field_rms_nm"] == pytest.approx(math.sqrt(20.5))
        assert arm["observed_plus_open_vs_field_rms_nm"] == 0.0
