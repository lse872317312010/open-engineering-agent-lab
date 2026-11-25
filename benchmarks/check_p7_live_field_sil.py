"""Compare C-driven takeovers and independently check when duty updates reach the gates."""

import argparse
import json
from pathlib import Path

import numpy as np
from check_p7_live_field_loop import check_run

from oeal.transforms import clarke


def pwm_delay_voltage_error(case, summary, control, switch):
    bus = case["dc_bus_v"]
    sample = case["sample_period_s"]
    if summary["controller_backend"] != "c-f32" or summary["feedforward"] != "commissioned":
        raise ValueError("expected the native C kernel and commissioned feedforward")
    first = np.asarray(summary["initial_pwm_duties"] or [0., 0., 0.])
    commands = np.column_stack([control[label] for label in ("duty_a", "duty_b", "duty_c")])
    gate_voltage = np.column_stack([switch[label] for label in ("v_alpha_v", "v_beta_v")])
    if "bridge" in case:
        # Audit the delayed PWM command before physical conduction modifies its voltage.
        gates = np.column_stack([switch[f"gate_{p}"] for p in "abc"])
        gate_voltage = np.asarray([clarke(*(bus * row))[:2] for row in gates])
    max_dwell_voltage_error = 0.
    for tick, duty in enumerate(np.vstack([first, commands[:-1]])):
        used = switch["tick"] == tick
        average = switch["dwell_s"][used] @ gate_voltage[used] / sample
        expected = np.asarray(clarke(*(bus * duty))[:2])
        max_dwell_voltage_error = max(max_dwell_voltage_error,
                                      float(np.max(np.abs(average - expected))))
    return max_dwell_voltage_error


def takeover_metrics(case, summary, control, switch):
    max_dwell_voltage_error = pwm_delay_voltage_error(case, summary, control, switch)
    sample = case["sample_period_s"]
    reverse_tick, reverse_a = case["iq_schedule"][-1]
    reverse_error = np.abs(control["iq_end_a"][reverse_tick:] - reverse_a)
    sustained_error = np.maximum.accumulate(reverse_error[::-1])[::-1]
    sustained = np.flatnonzero(sustained_error <= .05)
    peak_iq = np.max(np.abs(switch["iq_a"][switch["tick"] == 0]))
    return {
        "first_period_peak_iq_a": float(peak_iq),
        "first_sample_iq_a": float(control["iq_end_a"][0]),
        "reversal_settling_s": float((sustained[0] + 1) * sample) if sustained.size else None,
        "final_iq_a": float(control["iq_end_a"][-1]),
        "final_reverse_error_a": float(reverse_error[-1]),
        "max_pwm_delay_replay_error_v": max_dwell_voltage_error,
        "max_same_input_pi_error": float(np.max(control["same_input_pi_error"])),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cold", type=Path)
    parser.add_argument("preload", type=Path)
    parser.add_argument("preload_half", type=Path)
    parser.add_argument("--slotted", type=Path)
    args = parser.parse_args()
    runs = [check_run(directory) for directory in (args.cold, args.preload, args.preload_half)]
    cases = [run[0] for run in runs]
    if not cases[0] == cases[1] == cases[2]:
        raise ValueError("all three runs must use the frozen SIL case")
    if [run[1]["startup"] for run in runs] != ["zero", "back-emf", "back-emf"]:
        raise ValueError("expected a cold baseline and two preloaded runs")
    if [run[1]["field_substeps_per_dwell"] for run in runs] != [1, 1, 2]:
        raise ValueError("expected field substeps of 1, 1 and 2")
    cold, preload, half = [takeover_metrics(*run) for run in runs]
    ratio = preload["first_period_peak_iq_a"] / cold["first_period_peak_iq_a"]
    delta_iq = float(np.max(np.abs(runs[1][2]["iq_end_a"] - runs[2][2]["iq_end_a"])))
    delta_torque = abs(runs[1][1]["final_torque_nm"] - runs[2][1]["final_torque_nm"])
    checks = {
        "one_period_delay_and_preload_independently_replayed":
            max(m["max_pwm_delay_replay_error_v"] for m in (cold, preload, half)) <= .004,
        "startup_peak_reduced": ratio <= .55,
        "first_sample_within_50ma":
            max(abs(preload["first_sample_iq_a"]), abs(half["first_sample_iq_a"])) <= .05,
        "reversal_settles": all(m["reversal_settling_s"] is not None
                                and m["reversal_settling_s"] <= .0009 for m in (preload, half)),
        "half_step_current_agrees": delta_iq <= .03,
        "half_step_torque_agrees": delta_torque <= .001,
    }
    slotted = None
    if args.slotted is not None:
        case, summary, control, switch = check_run(args.slotted)
        error = pwm_delay_voltage_error(case, summary, control, switch)
        slotted = {"max_pwm_delay_replay_error_v": error, "final_iq_a": summary["final_iq_a"],
                   "final_torque_nm": summary["final_torque_nm"]}
        checks["slotted_pwm_and_circuit_replay"] = (
            error <= .004 and summary["pole_pairs"] == 4
            and summary["pyleecan_femm_cross_check"] is not None
        )
    passed = all(checks.values())
    print(json.dumps({"passed": passed, "checks": checks, "cold": cold,
                      "preload": preload, "preload_half": half,
                      "slotted": slotted, "peak_reduction_fraction": 1 - ratio,
                      "half_step_max_sample_iq_difference_a": delta_iq,
                      "half_step_final_torque_difference_nm": delta_torque},
                     indent=2, allow_nan=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
