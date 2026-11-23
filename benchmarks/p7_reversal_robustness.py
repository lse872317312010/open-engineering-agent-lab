"""Prepare and verify fixed-gain XFEMM holdouts for temperature and EMF estimate bias."""

import argparse
import itertools
import json
import math
from pathlib import Path

import numpy as np
from p7_export_parameter_curves import columns, initial_field, load_csv
from p7_live_coupling import MotorState
from p7_live_field_loop import flux_tangent
from p7_live_xfemm import LiveXFEMM
from p7_reversal_tuning import LIMITS, fixed_protocol, measures
from p7_takeover_sensitivity import run_window

from oeal.transforms import inverse_clarke

BANDWIDTH = 6000
TEMPERATURES_C = (25, 95)
BIAS_PC = (-3, 3)
SETTLING_LIMIT_S = .00035
HOT_TEMPERATURE_C = 95


def case_id(temperature, bias):
    return f"{temperature}c-{'minus' if bias < 0 else 'plus'}{abs(bias)}"


def cases():
    for temperature, bias in itertools.product(TEMPERATURES_C, BIAS_PC):
        yield case_id(temperature, bias), temperature, bias


def measure_trial(folder, protocol):
    measured = measures(folder, protocol)
    control = load_csv(folder / "control.csv")
    reverse_tick, reverse_ref = protocol["iq_schedule"][-1]
    deadline = reverse_tick * protocol["sample_period_s"] + SETTLING_LIMIT_S
    samples = control[np.isclose(control["end_s"], deadline, atol=1e-13, rtol=0.)]
    if len(samples) != 1:
        raise ValueError(f"expected one control sample at the reversal deadline in {folder}")
    measured["deadline_error_a"] = float(abs(reverse_ref - samples[0]["iq_end_a"]))
    return measured


def nominal_reference(path):
    reference = fixed_protocol(BANDWIDTH)
    baseline = measure_trial(path, reference)
    if not all(baseline["checks"].values()):
        raise ValueError("expected the accepted 6000 rad/s nominal run")
    summary = json.loads((path / "summary.json").read_text(encoding="utf-8"))
    return reference, baseline, summary


def trial_input(reference, tuning_resistance, temperature, bias):
    case = dict(reference, case="p7-fixed-pi-temperature-emf-robustness",
                initial_stator_temp_c=float(temperature),
                controller_tuning_resistance_ohm=tuning_resistance)
    flux = case["commissioned_flux"].copy()
    flux["pm_wb"] *= 1 + bias / 100
    case["commissioned_flux"] = flux
    return case


def hot_recheck_input(reference, tuning_r, bias):
    case = trial_input(reference, tuning_r, HOT_TEMPERATURE_C, bias)
    del case["controller_tuning_resistance_ohm"]
    case["case"] = "p7-hot-ki-resistance-recheck"
    return case


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8")


def prepare(root, reference, tuning_resistance):
    folder = root / "inputs"
    folder.mkdir(parents=True, exist_ok=True)
    for name, temperature, bias in cases():
        write_json(folder / f"{name}.json",
                   trial_input(reference, tuning_resistance, temperature, bias))


def refine_start(root, reference, tuning_r, executable):
    """Halve each first-period field step in the cold, negative-bias corner."""
    output = root / "cold-start-refined"
    case = trial_input(reference, tuning_r, 25, -3)
    field = LiveXFEMM(executable, output / "solver", case["field_mesh_mm"])
    theta = case["initial_theta_mechanical_rad"]

    def sample(current, angle):
        return field.solve(inverse_clarke(*current), angle)

    seed = MotorState(np.zeros(2), theta, case["initial_speed_rad_s"],
                      sample(np.zeros(2), theta))
    tangent = flux_tangent(sample, seed)
    result = run_window(seed, sample, tangent, case, 1., 2, output / "startup.csv",
                        cycles=case["pwm_cycles_per_sample"])
    write_json(output / "summary.json",
               {"case_id": "25c-minus3", "input": case, "substeps": 2,
                "field_solves": field.attempts, **result})


def compare_refinement(root, cold, expected_input):
    path = root / "cold-start-refined" / "summary.json"
    if not path.exists():
        return None
    fine = json.loads(path.read_text(encoding="utf-8"))
    trace = load_csv(path.with_name("startup.csv"))
    peak = float(max(abs(trace["iq_a"])))
    end = float(trace["iq_a"][-1])
    if (fine["case_id"] != cold["case_id"] or fine["substeps"] != 2
            or fine["input"] != expected_input
            or abs(trace["time_s"][-1] - 50e-6) > 1e-14
            or peak != fine["peak_a"] or end != fine["end_a"]):
        raise ValueError("the half-step startup evidence could not be replayed")
    coarse_pass = cold["checks"]["first_dwell_peak"] and cold["checks"]["first_sample"]
    fine_pass = peak <= LIMITS["first_peak_a"] and abs(end) <= LIMITS["first_sample_abs_a"]
    return {"case_id": cold["case_id"], "field_solves": fine["field_solves"],
            "peak_a": peak, "first_sample_a": end, "passed": fine_pass,
            "same_verdict": fine_pass == coarse_pass,
            "peak_delta_a": abs(peak - cold["first_period_peak_iq_a"]),
            "sample_delta_a": abs(end - cold["first_sample_iq_a"])}


def apply_settling_gate(result):
    settling = result["reversal_settling_s"]
    result["checks"]["settling_time_limit"] = (
        settling is not None and settling <= SETTLING_LIMIT_S + 1e-12)
    return all(result["checks"].values())


def verify_hot_recheck(root, reference, tuning_r, coefficients, bias):
    fixed_id = case_id(HOT_TEMPERATURE_C, bias)
    name = f"{fixed_id}-ki-recheck"
    folder = root / name
    path = folder / "summary.json"
    if not path.exists():
        return None
    measured = measure_trial(folder, hot_recheck_input(reference, tuning_r, bias))
    summary = json.loads(path.read_text(encoding="utf-8"))
    r_hot = summary["initial_resistance_ohm"]
    expected_r = .3 * (1 + .00393 * (95 - 25))
    expected = dict(coefficients, ki_d_v_per_as=BANDWIDTH * r_hot,
                    ki_q_v_per_as=BANDWIDTH * r_hot)
    if (abs(r_hot - expected_r) > 1e-12 or summary["controller_tuning_resistance_ohm"] != r_hot
            or summary["controller"] != expected):
        raise ValueError("the hot recheck altered a controller parameter other than Ki")
    measured.update(case_id=name, fixed_case_id=fixed_id, temperature_c=HOT_TEMPERATURE_C,
                    emf_bias_pct=bias,
                    initial_resistance_ohm=r_hot, pi=summary["controller"],
                    passed=apply_settling_gate(measured))
    return measured


def verify(root, reference, baseline, nominal_summary):
    tuning_r = nominal_summary["initial_resistance_ohm"]
    coefficients = nominal_summary["controller"]
    rows = []
    for name, temperature, bias in cases():
        folder = root / name
        requested = trial_input(reference, tuning_r, temperature, bias)
        result = measure_trial(folder, requested)
        reported = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
        study_r = reported["initial_resistance_ohm"]
        expected_r = .3 * (1 + .00393 * (temperature - 25))
        if not math.isclose(study_r, expected_r, abs_tol=1e-12, rel_tol=0.):
            raise ValueError(f"temperature was not applied to the winding resistance in {name}")
        if (reported["controller_tuning_resistance_ohm"] != tuning_r
                or reported["controller"] != coefficients):
            raise ValueError(f"controller gains changed in {name}")
        result.update(case_id=name, temperature_c=temperature, emf_bias_pct=bias,
                      initial_resistance_ohm=study_r, passed=apply_settling_gate(result))
        rows.append(result)
    hot_rechecks = [verify_hot_recheck(root, reference, tuning_r, coefficients, bias)
                    for bias in BIAS_PC]
    return {
        "limits": dict(LIMITS, settling_limit_s=SETTLING_LIMIT_S),
        "pi": coefficients, "tuning_resistance_ohm": tuning_r,
        "nominal": dict(baseline, temperature_c=reference["initial_stator_temp_c"],
                        initial_resistance_ohm=tuning_r, emf_bias_pct=0, case_id="nominal"),
        "all_gains_identical": True, "rows": rows,
        "hot_rechecks": [row for row in hot_rechecks if row is not None],
        "startup_refinement": compare_refinement(
            root, rows[0], trial_input(reference, tuning_r, 25, -3)),
    }


def export_web(root, nominal, reference, result, dest):
    signals = {
        "control": ("start_s", "end_s", "iq_reference_a", "iq_end_a", "vq_command_v"),
        "switching": ("start_s", "end_s", "iq_a", "i_a_a", "i_b_a", "i_c_a", "torque_nm",
                      "load_nm"),
        "thermal": ("time_s", "temp_a_c", "temp_b_c", "temp_c_c", "resistance_ohm_next"),
    }
    runs = {}
    source = [("nominal", nominal), *((row[0], root / row[0]) for row in cases())]
    source.extend((row["case_id"], root / row["case_id"]) for row in result["hot_rechecks"])
    for name, folder in source:
        trace = {"initial_torque_nm": initial_field(folder)["torque_nm"]}
        for kind, keys in signals.items():
            available = columns(load_csv(folder / f"{kind}.csv"))
            trace[kind] = {key: available[key] for key in keys}
        runs[name] = trace
    data = {"protocol": reference, "comparison": result, "runs": runs}
    dest.write_text("window.reversalRobustness = " +
                    json.dumps(data, ensure_ascii=False, allow_nan=False,
                               separators=(",", ":")) + ";\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "evaluate", "refine-start", "prepare-hot"))
    parser.add_argument("root", type=Path)
    parser.add_argument("--nominal", type=Path, required=True)
    parser.add_argument("--web-output", type=Path)
    parser.add_argument("--xfemm", type=Path)
    args = parser.parse_args()
    reference, baseline, summary = nominal_reference(args.nominal)
    if args.action == "prepare":
        prepare(args.root, reference, summary["initial_resistance_ohm"])
    elif args.action == "prepare-hot":
        folder = args.root / "inputs"
        folder.mkdir(parents=True, exist_ok=True)
        for bias in BIAS_PC:
            name = f"{case_id(HOT_TEMPERATURE_C, bias)}-ki-recheck"
            write_json(folder / f"{name}.json",
                       hot_recheck_input(reference, summary["initial_resistance_ohm"], bias))
    elif args.action == "refine-start":
        if not args.xfemm:
            parser.error("refine-start requires --xfemm")
        refine_start(args.root, reference, summary["initial_resistance_ohm"], args.xfemm)
    else:
        result = verify(args.root, reference, baseline, summary)
        write_json(args.root / "robustness-comparison.json", result)
        if args.web_output:
            export_web(args.root, args.nominal, reference, result, args.web_output)
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
