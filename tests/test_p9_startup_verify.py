import math
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import p9_startup_verify as verify  # noqa: E402


def test_wrap_degrees_on_either_side_of_pi():
    radians = np.deg2rad([179, 181, -179, -181, 541, -541])
    np.testing.assert_allclose(verify.wrap_deg(radians), [179, -179, -179, 179, -179, 179])


def test_physical_alignment_at_handover_and_on_censored_prefix():
    ticks = np.arange(121)
    zero = np.deg2rad(3)
    theta = np.deg2rad(np.interp(ticks, [0, 40, 80, 120], [44.5, 43.0, 40.0, -0.5]))
    physical_angle = zero + 4 * theta
    result = verify.alignment_outcome(ticks, physical_angle)
    assert result["initial_deg"] == pytest.approx(-179)
    assert result["after_2ms_deg"] == pytest.approx(175)
    assert result["after_4ms_deg"] == pytest.approx(163)
    assert result["handover_6ms_deg"] == pytest.approx(1)
    assert result["abs_error_reduced_at_handover"]
    assert result["inside_5deg_at_handover"]
    stopped = verify.alignment_outcome(ticks[:-1], physical_angle[:-1])
    assert stopped["after_4ms_deg"] == pytest.approx(163)
    for key in ("handover_6ms_deg", "abs_error_reduced_at_handover", "inside_5deg_at_handover"):
        assert stopped[key] is None


def test_two_tick_prediction_against_exact_rl_current_and_delayed_commands():
    resistance, inductance, period = 0.34716, 0.00135, 50e-6
    a = math.exp(-resistance * period / inductance)
    b = (1 - a) / resistance
    disturbance = 0.25 - 0.4j
    issued = np.array([4 + 1j, -2 + 3j, 0.4j, 1 - 2j, -1 + 1.5j])
    candidate = issued + np.array([2j, -1, 1 + 2j, -1j, 3])
    # At command tick k, issued[k-1] drives the next interval; issued[k] drives the one after.
    applied = np.r_[0j, 0j, issued[:-1]]
    current = np.empty(len(applied), dtype=complex)
    current[0] = 0.1 + 0.13j
    for endpoint in range(1, len(current)):
        current[endpoint] = a * current[endpoint - 1] + b * (applied[endpoint] - disturbance)

    estimated, pending, raw, final = verify.two_tick_prediction(current, applied, candidate, issued)
    assert len(estimated) == len(pending) == len(raw) == len(final) == len(issued)
    assert estimated[0] == 0j
    assert pending[0] == pytest.approx(a * current[0])
    assert final[0] == pytest.approx(a**2 * current[0] + b * issued[0])
    np.testing.assert_allclose(estimated[1:], disturbance, atol=2e-14)
    np.testing.assert_allclose(pending[1:], current[2:], atol=2e-14)
    np.testing.assert_allclose(final[1:-1], current[3:], atol=2e-14)
    np.testing.assert_allclose(raw - final, b * (candidate - issued), atol=2e-14)

    # A command at k=2 cannot observe the current measured at the end of that interval.
    altered = current.copy()
    altered[3:] += 11 - 17j
    perturbed = verify.two_tick_prediction(altered, applied, candidate, issued)
    for original, changed in zip((estimated, pending, raw, final), perturbed, strict=True):
        np.testing.assert_array_equal(original[:3], changed[:3])


def test_policy_score_matches_issued_prediction_to_two_ticks_later():
    # An exact RL plant without a disturbance has zero forecast error. The last
    # command is still queued when the trace ends and has no scored endpoint.
    a = math.exp(-0.34716 * 50e-6 / 0.00135)
    b = (1 - a) / 0.34716
    issued = np.array([0.6 + 0.1j, -0.9j, 1.2 + 0.8j, 3j])
    applied = np.r_[0j, 0j, issued[:-1]]
    current = [0j]
    for voltage in applied[1:]:
        current.append(a * current[-1] + b * voltage)
    current = np.array(current)
    rows = [{}]
    for k, command in enumerate(issued):
        next_current = current[k + 1]
        predicted = abs(a * next_current + b * command)
        row = {
            "align_iref_a": 0,
            "startup_blend": 1,
            "internal_speed_ref_rad_s": 0,
            "guard_active": 0,
            "guard_limit_a": 0.54,
            "guard_infeasible": 0,
            "predicted_pending_current_a": abs(next_current),
            "predicted_raw_current_a": predicted,
            "predicted_issued_current_a": predicted,
        }
        for key, value in [
            ("v_vhz", command),
            ("v_candidate", command),
            ("v_issued", command),
            ("disturbance", 0j),
        ]:
            row[key + "_alpha_v"], row[key + "_beta_v"] = value.real, value.imag
        rows.append(row)
    clock = np.arange(len(current)) * 50e-6
    data = {"t_s": clock, "speed_ref_rad_s": np.zeros_like(clock)}
    counts = dict(guard_active_ticks=0, guard_executed_ticks=0, guard_infeasible_ticks=0)
    result = verify.audit_policy(
        rows, "guard_only", data, {"policy_metrics": counts}, current, applied, np.r_[0j, issued]
    )
    assert result["two_tick_prediction_rmse_a"] == pytest.approx(0, abs=1e-14)
    assert result["two_tick_prediction_peak_abs_a"] == pytest.approx(0, abs=1e-14)
