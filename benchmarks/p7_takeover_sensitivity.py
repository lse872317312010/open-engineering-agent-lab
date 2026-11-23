"""Sweep the first PWM period with actual field/circuit/mechanical coupling."""

import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path

import numpy as np
from p7_live_coupling import MotorState, advance
from p7_live_field_loop import flux_tangent, record, switching_intervals, write_json
from p7_live_xfemm import LiveXFEMM
from p7_takeover_pwm import TakeoverPWM

from oeal.foc import average_svpwm
from oeal.transforms import inverse_clarke, inverse_park, park

DIRECTORY = Path(__file__).resolve().parent
CASES = {
    "nominal-speed": (12., (-1., 0., .6, .8, 1., 1.2, 1.4)),
    "near-nominal": (12., (.9, 1.1)),
    "reverse-speed": (-12., (1.,)),
    "high-speed-nominal": (48., (1.,)),
    "high-speed-near": (48., (.97, 1., 1.03)),
    "high-speed-bias": (48., (.8, 1.2)),
    "high-speed": (48., (0., .8, 1., 1.2)),
}
PEAK_LIMIT_A = .20
SAMPLED_LIMIT_A = .05


def run_window(seed, sample, tangent, case, factor, substeps, path, *, cycles):
    ts = case["sample_period_s"]
    bus = case["dc_bus_v"]
    r = .3 * (1 + .00393 * (case["initial_stator_temp_c"] - 25))
    feedforward = seed.speed_rad_s * case["commissioned_flux"]["pm_wb"]
    _, _, preload = average_svpwm(*inverse_park(0., factor * feedforward, seed.theta_rad), bus)
    carrier = TakeoverPWM(case["duty_delay_samples"], preload, cycles_per_sample=cycles)
    # This subsequent PI command cannot reach the bridge within the first period.
    _, _, incoming = average_svpwm(*inverse_park(0., feedforward, seed.theta_rad), bus)
    state, now, peak, flux_residual = seed, 0., 0., 0.
    average = np.zeros(2)
    for h, gates, voltage in switching_intervals(carrier, ts, incoming, bus):
        average += h * voltage / ts
        dt = h / substeps
        for _ in range(substeps):
            step = advance(
                state, dt, voltage, r, 0., case["rotor_inertia_kg_m2"],
                case["viscous_damping_nm_per_rad_s"], tangent, sample,
                flux_tolerance=case["flux_residual_tolerance_wb"],
                speed_tolerance=case["speed_residual_tolerance_rad_s"],
            )
            state = step.state
            now += dt
            id_a, iq_a = park(*state.current_ab_a, state.theta_rad)
            peak = max(peak, abs(iq_a))
            flux_residual = max(flux_residual, step.flux_residual_wb)
            record(path, {
                "time_s": now, "dt_s": dt, "gate_a": gates[0], "gate_b": gates[1],
                "gate_c": gates[2], "va_v": voltage[0], "vb_v": voltage[1],
                "id_a": id_a, "iq_a": iq_a, "torque_nm": state.field.torque_nm,
                "flux_alpha_wb": state.flux_ab_wb[0], "flux_beta_wb": state.flux_ab_wb[1],
            })
    if not math.isclose(now, ts, abs_tol=1e-14, rel_tol=0.):
        raise RuntimeError("first PWM period failed to close")
    iq = float(iq_a)
    return {"speed_rad_s": seed.speed_rad_s, "factor": factor, "peak_a": float(peak),
            "end_a": iq, "peak_ok": bool(peak <= PEAK_LIMIT_A),
            "end_ok": abs(iq) <= SAMPLED_LIMIT_A, "flux_residual_wb": flux_residual,
            "voltage_ab_average_v": average.tolist(), "csv": path.name}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xfemm", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--group", choices=tuple(CASES), required=True)
    parser.add_argument("--substeps", type=int, choices=(1, 2), default=1)
    parser.add_argument("--carrier-cycles", type=int, choices=(1, 2, 3, 4), default=1)
    args = parser.parse_args()
    case = json.loads((DIRECTORY / "p7-live-field-sil.json").read_text(encoding="utf-8"))
    speed, factors = CASES[args.group]
    field = LiveXFEMM(args.xfemm, args.output / "solver", case["field_mesh_mm"])
    theta = case["initial_theta_mechanical_rad"]

    def sample(current, angle):
        return field.solve(inverse_clarke(*current), angle)

    seed = MotorState(np.zeros(2), theta, speed, sample(np.zeros(2), theta))
    tangent = flux_tangent(sample, seed)
    rows = []
    for index, factor in enumerate(factors):
        result = run_window(seed, sample, tangent, case, factor, args.substeps,
                            args.output / f"case-{index}.csv", cycles=args.carrier_cycles)
        rows.append(result)
        print(f'{speed:+.0f} rad/s, k={factor:+.2f}, peak {result["peak_a"]:.4f} A, '
              f'end {result["end_a"]:+.4f} A', flush=True)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=DIRECTORY, text=True)
    write_json(args.output / "summary.json", {
        "group": args.group, "substeps": args.substeps, "protocol": case,
        "carrier_cycles_per_sample": args.carrier_cycles,
        "carrier_hz": args.carrier_cycles / case["sample_period_s"],
        "limits": {"peak_a": PEAK_LIMIT_A, "end_abs_a": SAMPLED_LIMIT_A},
        "oeal_commit": commit.strip(), "field_solves": field.attempts,
        "xfemm_binary_sha256": hashlib.sha256(args.xfemm.read_bytes()).hexdigest(), "rows": rows,
    })


if __name__ == "__main__":
    main()
