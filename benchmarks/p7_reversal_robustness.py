"""Prepare and verify fixed-gain XFEMM holdouts for temperature and EMF estimate bias."""

import argparse
import itertools
import json
import math
from pathlib import Path

from p7_export_parameter_curves import columns, initial_field, load_csv
from p7_reversal_tuning import LIMITS, fixed_protocol, measures

BANDWIDTH = 6000
TEMPERATURES_C = (25, 95)
BIAS_PC = (-3, 3)
SETTLING_LIMIT_S = .00035


def cases():
    for temperature, bias in itertools.product(TEMPERATURES_C, BIAS_PC):
        name = f"{temperature}c-{'minus' if bias < 0 else 'plus'}{abs(bias)}"
        yield name, temperature, bias


def nominal_reference(path):
    reference = fixed_protocol(BANDWIDTH)
    baseline = measures(path, reference)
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


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8")


def prepare(root, reference, tuning_resistance):
    folder = root / "inputs"
    folder.mkdir(parents=True, exist_ok=True)
    for name, temperature, bias in cases():
        write_json(folder / f"{name}.json",
                   trial_input(reference, tuning_resistance, temperature, bias))


def verify(root, reference, baseline, nominal_summary):
    tuning_r = nominal_summary["initial_resistance_ohm"]
    coefficients = nominal_summary["controller"]
    rows = []
    for name, temperature, bias in cases():
        folder = root / name
        requested = trial_input(reference, tuning_r, temperature, bias)
        result = measures(folder, requested)
        reported = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
        study_r = reported["initial_resistance_ohm"]
        expected_r = .3 * (1 + .00393 * (temperature - 25))
        if not math.isclose(study_r, expected_r, abs_tol=1e-12, rel_tol=0.):
            raise ValueError(f"temperature was not applied to the winding resistance in {name}")
        if (reported["controller_tuning_resistance_ohm"] != tuning_r
                or reported["controller"] != coefficients):
            raise ValueError(f"controller gains changed in {name}")
        settling = result["reversal_settling_s"]
        result["checks"]["settling_time_limit"] = (
            settling is not None and settling <= SETTLING_LIMIT_S + 1e-12)
        result.update(case_id=name, temperature_c=temperature, emf_bias_pct=bias,
                      initial_resistance_ohm=study_r, passed=all(result["checks"].values()))
        rows.append(result)
    return {
        "limits": dict(LIMITS, settling_limit_s=SETTLING_LIMIT_S),
        "pi": coefficients, "tuning_resistance_ohm": tuning_r,
        "nominal": dict(baseline, temperature_c=reference["initial_stator_temp_c"],
                        initial_resistance_ohm=tuning_r, emf_bias_pct=0, case_id="nominal"),
        "all_gains_identical": True, "rows": rows,
    }


def export_web(root, nominal, reference, result, dest):
    signals = {
        "control": ("start_s", "end_s", "iq_reference_a", "iq_end_a", "vq_command_v"),
        "switching": ("start_s", "end_s", "iq_a", "i_a_a", "i_b_a", "i_c_a", "torque_nm"),
    }
    runs = {}
    for name, folder in [("nominal", nominal), *((row[0], root / row[0]) for row in cases())]:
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
    parser.add_argument("action", choices=("prepare", "evaluate"))
    parser.add_argument("root", type=Path)
    parser.add_argument("--nominal", type=Path, required=True)
    parser.add_argument("--web-output", type=Path)
    args = parser.parse_args()
    reference, baseline, summary = nominal_reference(args.nominal)
    if args.action == "prepare":
        prepare(args.root, reference, summary["initial_resistance_ohm"])
    else:
        result = verify(args.root, reference, baseline, summary)
        write_json(args.root / "robustness-comparison.json", result)
        if args.web_output:
            export_web(args.root, args.nominal, reference, result, args.web_output)
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
