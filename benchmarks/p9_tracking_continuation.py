"""Test a longer constant-speed hold and a quantized shaft sensor on the frozen B sector."""

import argparse
import csv
import json
import math
import tempfile
from collections import deque
from pathlib import Path

import numpy as np
from p9_target_loop import TS, prepare, sha
from p9_tracking_controller import TorqueMap
from p9_tracking_experiment import run_case
from p9_tracking_plan import planned_cases

BITS = 14
WINDOW_SAMPLES = 41  # 2 ms between first and last sample at 20 kHz
POST_START = round(0.030 / TS)
HOLD = 0.250
BAND = 0.04
COLUMNS = (
    "tick",
    "t_s",
    "speed_ref_rad_s",
    "speed_rad_s",
    "theta_rad",
    "torque_nm",
    "load_nm",
    "id_a",
    "iq_a",
    "bus_v",
    "winding_c",
    "i_a_a",
    "i_b_a",
    "i_c_a",
    "encoder_angle_rad",
    "encoder_speed_rad_s",
    "torque_limited",
    "iq_reference_a",
)


class DigitalEncoder:
    """Absolute shaft code; least-squares velocity over past unwrapped readings only."""

    def __init__(self, bits=BITS):
        if type(bits) is not int or not 2 <= bits <= 30:
            raise ValueError("encoder resolution must be an integer from 2 to 30 bits")
        self.codes = 2**bits
        self.scale = math.tau / self.codes
        self.samples = deque(maxlen=WINDOW_SAMPLES)
        self.previous_code = None
        self.position_counts = 0
        self.transitions = 0
        self.calls = 0

    def __call__(self, mechanical_angle):
        code = round(mechanical_angle / self.scale) % self.codes
        if self.previous_code is None:
            self.position_counts = code
        else:
            half = self.codes // 2
            delta = (code - self.previous_code + half) % self.codes - half
            self.position_counts += delta
            self.transitions += int(delta != 0)
        self.previous_code = code
        self.calls += 1
        self.samples.append(self.position_counts)
        n = len(self.samples)
        center = (n - 1) / 2
        denominator = n * (n * n - 1) / 12
        speed = 0.0
        if denominator:
            speed = (
                math.fsum((i - center) * (v - self.samples[0]) for i, v in enumerate(self.samples))
                * self.scale
                / (denominator * TS)
            )
        return code * self.scale, speed


def response(rows, after_tick):
    points = [r for r in rows if r["tick"] > after_tick]
    errors = [abs(r["speed_rad_s"] - r["speed_ref_rad_s"]) for r in points]
    first = next((r for r, e in zip(points, errors, strict=True) if e > BAND), None)
    return dict(
        samples=len(points),
        in_band_samples=sum(int(e <= BAND) for e in errors),
        peak_error_rad_s=max(errors, default=None),
        first_outside_ms=first["t_s"] * 1000 if first else None,
        rmse_rad_s=math.sqrt(math.fsum(e * e for e in errors) / len(points)) if points else None,
    )


def sensor_error(rows, adapter):
    if adapter is None:
        return None
    # A command issued at sample k is logged beside the plant at k+1.
    errors = [
        b["encoder_speed_rad_s"] - a["speed_rad_s"]
        for a, b in zip(rows[:-1], rows[1:], strict=True)
    ]
    angles = [
        abs(math.remainder(b["encoder_angle_rad"] - a["theta_rad"], math.tau))
        for a, b in zip(rows[:-1], rows[1:], strict=True)
    ]
    if not errors:
        return dict(valid_measurement_pairs=0)
    if max(angles) > adapter.scale / 2 + 1e-12:
        raise ValueError("encoder angle differs from its physical sample by over half a code")
    return dict(
        valid_measurement_pairs=len(errors),
        code_transitions=adapter.transitions,
        peak_angle_error_deg=math.degrees(max(angles)),
        velocity_rmse_rad_s=math.sqrt(math.fsum(e * e for e in errors) / len(errors)),
    )


def run(table_path, upstream, plan, primary, refined, output):
    plan_hash = sha(plan / "plan.json")
    output.mkdir(parents=True, exist_ok=True)
    commissioned = TorqueMap.from_file(table_path)
    cases = [case for case in planned_cases() if case["key"].startswith("holdout_b_")]
    results, fidelity, history = [], [], {}
    with tempfile.TemporaryDirectory(dir=output, prefix=".solve-") as tmp:
        table, core, tuned = prepare(table_path, Path(tmp))
        for substeps, published in ((1, primary), (2, refined)):
            main = json.loads((published / "report.json").read_bytes())
            if main["plan_sha256"] != plan_hash or main["substeps"] != substeps:
                raise ValueError("reference settings or physical clock mismatch")
            for case in cases:
                key = case["key"]
                base = next(
                    r for r in main["runs"] if r["case"] == key and r["arm"] == "encoder_map"
                )
                basefile = published / base["trace_path"]
                if sha(basefile) != base["trace_sha256"]:
                    raise ValueError("reference trace digest mismatch")
                base_bytes = basefile.read_bytes()
                for mode, duration in (("ideal_hold", HOLD), ("digital_start", 0.030)):
                    path = Path(tmp) / f"{key}-{mode}-s{substeps}"
                    path.mkdir()
                    sensor = DigitalEncoder() if mode == "digital_start" else None
                    rows, rec = run_case(
                        table,
                        core,
                        tuned,
                        upstream,
                        case,
                        "encoder_map",
                        substeps,
                        path,
                        commissioned=commissioned,
                        horizon_s=duration,
                        encoder_adapter=sensor,
                    )
                    full = path / rec["trace_path"]
                    if mode == "ideal_hold" and not full.read_bytes().startswith(base_bytes):
                        raise RuntimeError(
                            "extended trial does not reproduce the frozen startup waveform"
                        )
                    minimal = output / f"{key}-{mode}-s{substeps}.tsv"
                    with minimal.open("w", newline="") as stream:
                        writer = csv.DictWriter(
                            stream, fieldnames=COLUMNS, extrasaction="ignore", delimiter="\t"
                        )
                        writer.writeheader()
                        writer.writerows(rows)
                    physical = rec["bridge_summary"]
                    results.append(
                        dict(
                            case=key,
                            mode=mode,
                            substeps=substeps,
                            horizon_ms=duration * 1000,
                            status=rec["status"],
                            stop_ms=rec["stop_ms"],
                            tracking=rec["tracking"],
                            end_speed_rad_s=rows[-1]["speed_rad_s"],
                            peak_phase_a=physical["edge_peak_a"],
                            max_bus_v=physical["max_bus_v"],
                            after_30ms=response(rows, POST_START) if mode == "ideal_hold" else None,
                            encoder_errors=sensor_error(rows, sensor),
                            trace=minimal.name,
                            trace_sha256=sha(minimal),
                            native_trace_sha256=rec["trace_sha256"],
                            native_edges_sha256=rec["edges_sha256"],
                            baseline_trace_sha256=base["trace_sha256"],
                            baseline_tail=base["tracking"],
                        )
                    )
                    signals = np.array(
                        [
                            [
                                r[k]
                                for k in (
                                    "speed_rad_s",
                                    "id_a",
                                    "iq_a",
                                    "torque_nm",
                                    "bus_v",
                                    "winding_c",
                                )
                            ]
                            for r in rows
                        ]
                    )
                    if substeps == 1:
                        history[(key, mode)] = (signals, rec["status"])
                    else:
                        original, status = history[(key, mode)]
                        n = min(len(original), len(signals))
                        diff = np.max(np.abs(original[:n] - signals[:n]), axis=0)
                        within = bool(
                            (diff <= np.array([0.02, 0.01, 0.01, 0.01, 0.005, 0.002])).all()
                        )
                        same_event = (
                            status == rec["status"] and abs(len(original) - len(signals)) <= 1
                        )
                        fidelity.append(
                            dict(
                                case=key,
                                mode=mode,
                                common_ms=(n - 1) * TS * 1000,
                                same_event_within_tick=same_event,
                                signals_within_bounds=within,
                                qualified=within and same_event,
                                peak_differences=dict(
                                    zip(
                                        (
                                            "speed_rad_s",
                                            "id_a",
                                            "iq_a",
                                            "torque_nm",
                                            "bus_v",
                                            "winding_c",
                                        ),
                                        diff,
                                        strict=True,
                                    )
                                ),
                            )
                        )
    report = dict(
        schema="oeal.p9.tracking-continuation.v1",
        plan_sha256=plan_hash,
        band_rad_s=BAND,
        encoder_bits=BITS,
        velocity_window_samples=WINDOW_SAMPLES,
        control_period_s=TS,
        encoder_reading=(
            "nearest absolute shaft code; causal OLS velocity from code history; "
            "no added noise, bias or read delay"
        ),
        runs=results,
        refinement=fidelity,
    )
    (output / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("table", "upstream", "plan", "primary", "refined", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    run(args.table, args.upstream, args.plan, args.primary, args.refined, args.output)
