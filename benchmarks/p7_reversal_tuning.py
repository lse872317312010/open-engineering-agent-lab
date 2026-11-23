"""Prepare fixed-gain C-SIL reversal runs and replay their acceptance measurements."""

import argparse
import json
import math
from pathlib import Path

import numpy as np
from check_p7_live_field_loop import check_run
from check_p7_live_field_sil import takeover_metrics

BANDWIDTHS = (4000, 6000, 8000, 10000)
CONTROL_TICKS = 32
CARRIER_CYCLES = 3
LIMITS = {"first_peak_a": .20, "first_sample_abs_a": .05, "phase_peak_a": .60,
          "sampled_overshoot_a": .05, "settling_band_a": .05, "min_improvement_s": .0001}


def fixed_protocol(bandwidth):
    base = Path(__file__).with_name("p7-highspeed-curves.json")
    settings = json.loads(base.read_text(encoding="utf-8"))
    settings.update(case="p7-reversal-pi-tuning", controller_bandwidth_rad_s=float(bandwidth),
                    control_ticks=CONTROL_TICKS, pwm_cycles_per_sample=CARRIER_CYCLES)
    return settings


def prepare(root):
    configs = root / "inputs"
    configs.mkdir(parents=True, exist_ok=True)
    for bandwidth in BANDWIDTHS:
        (configs / f"{bandwidth}.json").write_text(
            json.dumps(fixed_protocol(bandwidth), indent=2, allow_nan=False) + "\n",
            encoding="utf-8")


def measures(directory, bandwidth):
    case, summary, control, switch = check_run(directory)
    if case != fixed_protocol(bandwidth):
        raise ValueError(f"reversal settings differ from the fixed design in {directory}")
    if summary["pwm_carrier_hz"] != 60000. or summary["startup"] != "back-emf":
        raise ValueError("expected 60 kHz and back-EMF preload")
    record = takeover_metrics(case, summary, control, switch)
    if record["max_pwm_delay_replay_error_v"] > .004:
        raise ValueError(f"mismatch in PWM delay for {directory}")
    reverse_tick, reverse_a = case["iq_schedule"][-1]
    positive_tick, positive_a = case["iq_schedule"][1]
    iq_samples = control["iq_end_a"]
    positive_over = max(0., float(max(iq_samples[positive_tick:reverse_tick]) - positive_a))
    negative_over = max(0., float(reverse_a - min(iq_samples[reverse_tick:])))
    phase_peak = max(float(np.max(np.abs(switch[key]))) for key in ("i_a_a", "i_b_a", "i_c_a"))
    if not math.isclose(phase_peak, summary["max_phase_current_a"], abs_tol=1e-12, rel_tol=0.):
        raise ValueError(f"phase peak did not replay in {directory}")
    record.update(
        bandwidth_rad_s=bandwidth, phase_peak_a=phase_peak,
        sampled_positive_overshoot_a=positive_over,
        sampled_reverse_overshoot_a=negative_over, actual_pwm_dwell_count=summary["gate_dwells"],
        max_iq_span_a=float(max(control["iq_peak_to_peak_a"])),
        voltage_limited_samples=int(np.count_nonzero(control["voltage_limited"])),
    )
    thermal = np.genfromtxt(directory / "thermal.csv", dtype=float, delimiter=",", names=True)
    record["total_copper_energy_j"] = float(np.sum(thermal["copper_j"]))
    record["checks"] = {
        "first_dwell_peak": record["first_period_peak_iq_a"] <= LIMITS["first_peak_a"],
        "first_sample": abs(record["first_sample_iq_a"]) <= LIMITS["first_sample_abs_a"],
        "phase_peak": phase_peak <= LIMITS["phase_peak_a"],
        "sampled_overshoot": max(positive_over, negative_over) <= LIMITS["sampled_overshoot_a"],
        "settled": record["reversal_settling_s"] is not None,
    }
    return record


def evaluate(root):
    rows = [measures(root / str(bandwidth), bandwidth) for bandwidth in BANDWIDTHS]
    baseline = rows[0]["reversal_settling_s"]
    eligible = []
    for row in rows:
        settling = row["reversal_settling_s"]
        improvement = baseline - settling if baseline is not None and settling is not None else None
        row["time_saved_s"] = improvement
        qualifies = (improvement is not None and improvement + 1e-12 >= LIMITS["min_improvement_s"]
                     and all(row["checks"].values()))
        row["qualifies"] = qualifies
        if qualifies:
            eligible.append(row)
    selected = min(eligible, key=lambda r: (r["reversal_settling_s"], r["bandwidth_rad_s"]),
                   default=None)
    result = {"limits": LIMITS, "rows": rows,
              "selected_bandwidth_rad_s": selected["bandwidth_rad_s"] if selected else None}
    (root / "reversal-comparison.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, allow_nan=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "evaluate"))
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.root)
    else:
        evaluate(args.root)


if __name__ == "__main__":
    main()
