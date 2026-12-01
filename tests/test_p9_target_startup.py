"""Regression coverage for comparable windows, actuation timing and legacy anchors."""

import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import p9_target_startup as study


def test_tracking_counts_every_final_tick_and_censors_early_stops():
    row = dict(speed_rad_s=2.0, speed_ref_rad_s=2.0)
    rows = [row.copy() for _ in range(601)]
    rows[500]["speed_rad_s"] = 1.0
    assert study.tracking(rows, "completed") == dict(
        status="within_band",
        tail_samples=100,
        tail_peak_error_rad_s=0.0,
        terminal_signed_error_rad_s=0.0,
    )
    rows[501]["speed_rad_s"] = 0.5
    assert study.tracking(rows, "completed")["status"] == "outside_band"
    assert study.tracking(rows[:-1], "sampled_overcurrent")["status"] == "censored"
    assert study.tracking(rows, "sampled_overcurrent")["tail_peak_error_rad_s"] is None


def test_issued_vs_actuated_guard_and_the_last_pending_command():
    rows = [
        {},
        dict(guard_active=1, guard_infeasible=0, startup_blend=0.0),
        dict(guard_active=0, guard_infeasible=0, startup_blend=0.5),
        dict(guard_active=1, guard_infeasible=1, startup_blend=1.0),
    ]
    event = dict(controller_diagnostics=dict(guard_active=1))
    data = study.policy_metrics(rows, ("guard_active",), event)
    assert data["guard_active_ticks"] == 2 and data["guard_executed_ticks"] == 1
    assert data["guard_active_fraction"] == pytest.approx(2 / 3)
    assert data["guard_infeasible_ticks"] == 1 and data["pending_at_stop"]
    assert data["alignment_ticks"] == data["blend_ticks"] == 1
    assert data["rejected_interval_guard_active"]
    baseline = study.policy_metrics([{}, {}], (), None)
    assert baseline["completed_steps"] == 1 and baseline["guard_active_ticks"] == 0


def test_legacy_references_cover_each_preserved_arm_and_both_step_sizes():
    frozen = json.loads(study.ORIGINAL.read_text())["reports"]
    assert set(frozen) == {"1", "2"}
    assert len({c[0] for c in study.CASES_STARTUP}) == 5
    for reference in frozen.values():
        assert set(reference["traces"]) == {k[0] for k in study.CASES}
        for pair in reference["traces"].values():
            assert set(pair) == {"native_foc", "target_gain"}
            assert all(len(bytes.fromhex(h)) == 32 for h in pair.values())
