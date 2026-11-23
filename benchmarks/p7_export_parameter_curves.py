"""Check full parameter-curve logs and export exact numeric columns for publication."""

import argparse
import json
from pathlib import Path

import numpy as np
from check_p7_live_field_loop import check_run
from check_p7_live_field_sil import pwm_delay_voltage_error
from p7_angle_reference import periodic_back_emf

from oeal.transforms import clarke


def load_csv(path):
    data = np.atleast_1d(np.genfromtxt(path, delimiter=",", names=True))
    if not data.size or not all(np.isfinite(data[name]).all() for name in data.dtype.names):
        raise ValueError(f"empty or nonfinite numeric curve in {path}")
    return data


def columns(data):
    return {name: data[name].tolist() for name in data.dtype.names}


def initial_field(directory):
    lines = (directory / "field-start" / "last-solver.log").read_text().splitlines()
    row = next(line for line in lines if line.startswith("OEAL "))
    values = np.fromstring(row.removeprefix("OEAL "), sep=" ")
    if values.shape != (11,) or not np.isfinite(values).all():
        raise ValueError("the slotless initial native field could not be verified")
    alpha, beta, _ = clarke(*values[3:6])
    return dict(zip(
        ("flux_a_wb", "flux_b_wb", "flux_c_wb", "torque_nm", "gap_bx_t", "gap_by_t",
         "flux_alpha_wb", "flux_beta_wb"),
        map(float, (*values[3:9], alpha, beta)), strict=True))


def dynamic_run(directory, carrier_hz):
    case, summary, control, switch = check_run(directory)
    thermal = load_csv(directory / "thermal.csv")
    delay_error = pwm_delay_voltage_error(case, summary, control, switch)
    if summary["pwm_carrier_hz"] != carrier_hz or delay_error > .004:
        raise ValueError("PWM frequency or held-duty voltage differs from the frozen protocol")
    flux = np.array([switch[key] for key in ("flux_a_wb", "flux_b_wb", "flux_c_wb")])
    native_ab = np.array([clarke(*row)[:2] for row in flux.T]).T
    if not np.allclose(native_ab, [switch["flux_alpha_wb"], switch["flux_beta_wb"]],
                       atol=1e-14, rtol=0):
        raise ValueError("the native phase fluxes do not recover the stored αβ flux")
    by_tick = [switch[switch["tick"] == i] for i in range(len(control))]
    span = [np.ptp(np.r_[control["iq_start_a"][i], record["iq_a"]])
            for i, record in enumerate(by_tick)]
    if not np.allclose(span, control["iq_peak_to_peak_a"], atol=1e-13, rtol=0):
        raise ValueError("the stored intraperiod spans differ from the native endpoints")
    peak = float(max(abs(by_tick[0]["iq_a"])))
    end = float(control["iq_end_a"][0])
    metrics = {
        "first_peak_a": peak, "first_end_a": end, "first_passed": peak <= .20 and abs(end) <= .05,
        "max_iq_span_a": float(max(span)), "phase_peak_a": summary["max_phase_current_a"],
        "final_iq_a": summary["final_iq_a"],
        "final_iq_error_a": float(control["iq_reference_a"][-1] - control["iq_end_a"][-1]),
        "max_winding_rise_k": float(max(summary["final_winding_temp_c"])
                                    - case["initial_stator_temp_c"]),
        "total_copper_energy_j": float(sum(thermal["copper_j"])),
        "max_pwm_delay_error_v": delay_error,
        "max_flux_residual_wb": summary["max_flux_residual_wb"],
        "max_speed_residual_rad_s": summary["max_speed_residual_rad_s"],
        "max_thermal_balance_j": summary["max_thermal_balance_j"],
    }
    return {
        "parameters": case, "summary": summary, "metrics": metrics,
        "initial": initial_field(directory),
        "control": columns(control), "switching": columns(switch), "thermal": columns(thermal),
    }


def static_curves(directory):
    summary = json.loads((directory / "summary.json").read_text())
    angle = load_csv(directory / "open-angle.csv")
    grid = load_csv(directory / "load-current.csv")
    angles = np.linspace(0., 90., 13)
    currents = np.linspace(-4., 4., 5)
    id_grid, iq_grid = np.meshgrid(currents, currents, indexing="ij")
    if (not summary["passed"] or len(angle) != 13 or len(grid) != 25
            or not np.allclose(angle["theta_mech_deg"], angles, atol=1e-12, rtol=0)
            or not np.array_equal(grid["id_a"], id_grid.ravel())
            or not np.array_equal(grid["iq_a"], iq_grid.ravel())):
        raise ValueError("the frozen slotted machine grids did not complete")
    flux = np.array([angle[key] for key in ("flux_a_wb", "flux_b_wb", "flux_c_wb")]).T
    emf = np.array([angle[key] for key in ("emf_a_v", "emf_b_v", "emf_c_v")]).T
    expected = periodic_back_emf(flux[:-1], summary["emf_speed_rpm"] * np.pi / 30)
    if not np.allclose(emf, np.vstack((expected, expected[0])), atol=1e-12, rtol=0):
        raise ValueError("open-circuit EMF does not reproduce from the angular flux sampling")
    values = columns(grid)
    shape = id_grid.shape
    # Preserve diagonal measurements and derive the other two Jacobian entries from the same grid.
    for name, label, axis in (("ldq_diff_h", "flux_d_wb", 1), ("lqd_diff_h", "flux_q_wb", 0)):
        derivative = np.gradient(grid[label].reshape(shape), currents, axis=axis, edge_order=2)
        values[name] = derivative.ravel().tolist()
    return {"summary": summary, "angle": columns(angle), "grid": values}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--fast", type=Path, required=True)
    parser.add_argument("--slotted", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    runs = {"20": dynamic_run(args.baseline, 20000.), "60": dynamic_run(args.fast, 60000.)}
    settings = []
    for run in runs.values():
        stable = run["parameters"].copy()
        del stable["pwm_cycles_per_sample"]
        settings.append(stable)
    if settings[0] != settings[1]:
        raise ValueError("the two closed-loop inputs must differ only in the carrier")
    data = {"runs": runs, "slotted": static_curves(args.slotted)}
    args.output.write_text("window.parameterCurveData = " +
                           json.dumps(data, ensure_ascii=False, allow_nan=False,
                                      separators=(",", ":")) + ";\n", encoding="utf-8")
    print(json.dumps({key: row["metrics"] for key, row in runs.items()}, indent=2))


if __name__ == "__main__":
    main()
