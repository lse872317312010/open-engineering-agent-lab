"""Open JSON/CSV interface to the native FOC benchmark."""

import csv
import hashlib
import json
import math
from dataclasses import asdict
from pathlib import Path

from oeal import __version__
from oeal.foc import FOCConfig, simulate_foc
from oeal.metrics import b1_passes, current_step_metrics
from oeal.models import MotorParameters, PMSMState
from oeal.transforms import clarke, park

COLUMNS = [
    "time_s", "id_a", "iq_a", "mechanical_speed_rad_s", "mechanical_angle_rad",
    "vd_v", "vq_v", "duty_a", "duty_b", "duty_c", "id_reference_a",
    "iq_reference_a", "voltage_limited",
]


def validate_native_voltage_epochs(rows, motor, config, delay):
    """Check native average-inverter dq voltage against its recorded duty/angle epoch.

    This is a redundant signal consistency check, not a reconstruction of an
    unrecorded command or proof of hardware actuation. Legacy endpoints carry
    the previous sample's voltage and angle; fractional endpoints re-express
    the final hold at the final plant angle.
    """
    if len(rows) < 2 or any(len(row) != len(COLUMNS) for row in rows):
        raise ValueError("native FOC voltage epoch trace shape mismatch")
    fractional = 0 < delay < config.control_period_s
    atol = max(1e-10, config.vdc_v * 1e-12)
    for k, row in enumerate(rows):
        duties = row[7:10]
        if any(not -1e-12 <= duty <= 1 + 1e-12 for duty in duties):
            raise ValueError(f"native FOC duty outside the average inverter domain at row {k}")
        angle_row = rows[k-1] if k == len(rows)-1 and not fractional else row
        alpha, beta, _ = clarke(*duties)
        expected = park(alpha * config.vdc_v, beta * config.vdc_v,
                        motor.pole_pairs * angle_row[4])
        if not all(math.isclose(got, want, abs_tol=atol, rel_tol=1e-12)
                   for got, want in zip(row[5:7], expected, strict=True)):
            raise ValueError(f"native FOC voltage angle epoch mismatch at row {k}")
    if delay and any(abs(duty - .5) > 1e-12 for duty in rows[0][7:10]):
        raise ValueError("native FOC delayed run initial hold mismatch")
    if not fractional and any(a != b for a, b in zip(
        rows[-1][5:10], rows[-2][5:10], strict=True,
    )):
        raise ValueError("native FOC carried endpoint voltage mismatch")


def run_foc(config_path: Path, output_dir: Path):
    raw = config_path.read_bytes()
    config = json.loads(raw)
    unknown = set(config) - {
        "model", "control", "initial_state", "load_torque_nm", "actuation_delay_s",
    }
    if unknown:
        raise ValueError(f"unknown config fields: {sorted(unknown)}")
    motor = MotorParameters(**config["model"])
    settings = FOCConfig(**config["control"])
    initial = PMSMState(**config.get("initial_state", {}))
    actuation_delay = config.get("actuation_delay_s")
    trace = simulate_foc(
        motor, settings, initial, config.get("load_torque_nm", 0.0),
        actuation_delay_s=actuation_delay,
    )
    metrics = current_step_metrics(
        trace.samples, settings.step_time_s, settings.iq_reference_a,
        settings.vdc_v / (3 ** 0.5),
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    trace_path = output_dir / "trace.csv"
    with trace_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(COLUMNS)
        writer.writerows(trace.samples)
    summary = {
        "evidence_level": "model_simulated",
        "run_metadata": {
            "oeal_version": __version__, "config_sha256": hashlib.sha256(raw).hexdigest(),
            "trace_sha256": hashlib.sha256(trace_path.read_bytes()).hexdigest(),
            "integrator": "rk4_stationary_voltage_hold",
        },
        "model": asdict(motor), "control": asdict(settings),
        "metrics": metrics, "b1_acceptance_passed": b1_passes(metrics),
        "limitations": "Synthetic parameters; ideal average inverter; no hardware measurement.",
    }
    if actuation_delay is not None:
        summary["run_metadata"]["actuation_delay_s"] = actuation_delay
    summary_path = output_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    return trace_path, summary_path
