"""Compare frozen sensorless and encoder tracking policies on the coupled switched target."""

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np
from p9_coupled_bridge import SINK_EDGE_COLUMNS, CoupledBridge
from p9_pmsm_preflight import COMMIT, TREE_SHA256
from p9_startup_multiphysics import TickObservations
from p9_startup_switching import LEVELS
from p9_target_controller import _read_upstream
from p9_target_loop import TABLE_SHA, TS, prepare, sha, trial
from p9_target_startup import POLICY_FIELDS, build
from p9_tracking_controller import ENCODER_FIELDS, EncoderTracking, TorqueMap
from p9_tracking_plan import PROTOCOL, historical_cases, planned_cases, reference

ARMS = ("sensorless_guard", "encoder_pi", "encoder_map")
EDGE_FIELDS = (
    "tick",
    "start_s",
    "end_s",
    "gate_abc",
    "ia_a",
    "ib_a",
    "ic_a",
    "bus_mid_v",
    "bus_v",
    "source_a",
    "bridge_a",
    "sink_a",
    "copper_w",
    "winding_c",
    "case_c",
    "dc_balance_j",
    "thermal_balance_j",
)


class EdgeRecorder:
    def __init__(self):
        self.rows = []
        self.columns = [SINK_EDGE_COLUMNS.index(name) for name in EDGE_FIELDS]

    def writerow(self, values):
        self.rows.append(tuple(values[k] for k in self.columns))

    def save(self, path):
        data = {}
        for name, col in zip(EDGE_FIELDS, zip(*self.rows, strict=True), strict=True):
            if name == "gate_abc":
                data["gate_bits"] = np.asarray([int(s, 2) for s in col], dtype=np.uint8)
            else:
                data[name] = np.asarray(col, dtype=np.int32 if name == "tick" else np.float64)
        np.savez_compressed(path, **data)


def tracking_grade(rows, record, physical, cap, horizon_s):
    done = record["status"] == "completed" and len(rows) == round(horizon_s / TS) + 1
    tail = rows[-100:] if done else []
    tail_peak = max(
        (float(abs(r["speed_rad_s"] - r["speed_ref_rad_s"])) for r in tail), default=None
    )
    speed_ok = done and len(tail) == 100 and tail_peak <= cap
    current_ok = physical["edge_peak_a"] < 0.95
    bus_ok = physical["max_bus_v"] <= 16.0
    return dict(
        completed=done,
        tail_samples=len(tail),
        tail_band_rad_s=cap,
        tail_peak_error_rad_s=tail_peak,
        speed_pass=speed_ok,
        edge_current_pass=current_ok,
        bus_pass=bus_ok,
        passed=speed_ok and current_ok and bus_ok,
    )


def run_case(
    table,
    core,
    tuned,
    upstream,
    case,
    arm,
    substeps,
    output,
    *,
    commissioned=None,
    horizon_s=0.030,
    encoder_adapter=None,
    controller_adapter=None,
    extra_diagnostics=(),
):
    if arm not in ARMS or substeps not in (1, 2):
        raise ValueError("unknown tracking arm or unsupported subdivision")
    if arm == "encoder_map" and commissioned is None:
        raise ValueError("provide offline commissioned torque map")
    is_encoder = arm != "sensorless_guard"
    if not is_encoder and encoder_adapter is not None:
        raise ValueError("sensorless arm has no shaft measurement port")
    if is_encoder:
        _read_upstream(upstream)
        policy = EncoderTracking(core, tuned, commissioned if arm == "encoder_map" else None)
        if encoder_adapter is not None:
            policy.config["sensor"] = "caller supplied encoder angle/velocity transducer"
    else:
        policy = build("alignment_guard", upstream)
    if controller_adapter is not None:
        policy = controller_adapter(policy)
    from motulator.common.model import CarrierComparison

    ticks = round(horizon_s / TS)
    times = np.arange(ticks + 1) * TS
    theta, omega, accel, load, torque = reference(case, times)

    def profile(t):
        k = round(t / TS)
        return float(omega[k]), float(load[k])

    edges = EdgeRecorder()
    bridge = CoupledBridge(
        CarrierComparison(N=LEVELS, return_complex=False), edges, 25.0, regen_sink=True
    )
    rows, rec = trial(
        table,
        upstream,
        core,
        tuned,
        case["key"],
        case["initial_deg"],
        case["load_magnitude_nm"],
        case["direction"],
        arm,
        substeps,
        output,
        controller_instance=policy,
        diagnostic_fields=(*(ENCODER_FIELDS if is_encoder else POLICY_FIELDS), *extra_diagnostics),
        advance_interval=bridge,
        sampled_bus=bridge.sampled_voltage,
        interval_observations=TickObservations(bridge),
        reference_profile=profile,
        encoder_feedback=is_encoder,
        encoder_adapter=encoder_adapter,
        horizon_s=horizon_s,
    )
    for row in rows:
        k = row["tick"]
        row.update(
            speed_rpm=row["speed_rad_s"] * 30 / math.pi,
            speed_ref_rpm=row["speed_ref_rad_s"] * 30 / math.pi,
            ideal_mechanical_angle_rad=theta[k],
            analytic_ref_accel_rad_s2=accel[k],
            ideal_required_torque_nm=torque[k],
        )
    trace = output / rec["trace_path"]
    with trace.open("w", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=list(rows[0]), delimiter="\t")
        w.writeheader()
        w.writerows(rows)
    edge_path = trace.with_name(arm + "-edges.npz")
    edges.save(edge_path)
    physical = bridge.summary()
    cap = 0.2 if case["partition"] == "historical" else min(0.2, 0.1 * abs(float(omega[-1])))
    rec.update(
        case=case["key"],
        partition=case["partition"],
        arm=arm,
        substeps=substeps,
        horizon_s=horizon_s,
        trace_sha256=sha(trace),
        edges_path=edge_path.relative_to(output).as_posix(),
        edges_sha256=sha(edge_path),
        bridge_config=bridge.config,
        bridge_summary=physical,
        tracking=tracking_grade(rows, rec, physical, cap, horizon_s),
    )
    return rows, rec


def run(table_path, upstream, output, substeps, plan):
    plan_path = plan / "plan.json"
    design = json.loads(plan_path.read_text())
    if (
        design["schema"] != "oeal.p9.tracking-plan.v1"
        or design["field_table_sha256"] != TABLE_SHA
        or design["protocol_sha256"] != sha(PROTOCOL)
        or design["protocol"] != json.loads(PROTOCOL.read_text())
        or design["duration_s"] != 0.03
        or design["period_s"] != TS
        or design["closed_loop_data_used"]
    ):
        raise ValueError(
            "planning evidence must match the frozen tracking protocol and field table"
        )
    table, core, tuned = prepare(table_path, output)
    commissioned = TorqueMap.from_file(table_path)
    runs = []
    for case in planned_cases() + historical_cases():
        for arm in ARMS:
            _, rec = run_case(
                table, core, tuned, upstream, case, arm, substeps, output, commissioned=commissioned
            )
            runs.append(rec)
    report = dict(
        schema="oeal.p9.tracking.v1",
        substeps=substeps,
        horizon_s=0.03,
        sample_period_s=TS,
        upstream_commit=COMMIT,
        upstream_python_tree_sha256=TREE_SHA256,
        plan_sha256=sha(plan_path),
        protocol_sha256=sha(PROTOCOL),
        table_sha256=TABLE_SHA,
        arms=ARMS,
        cases=planned_cases() + historical_cases(),
        initial_winding_c=25.0,
        case_ambient_c=25.0,
        sink_reference_v=12.0,
        sink_resistance_ohm=2.0,
        runs=runs,
    )
    (output / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for k in ("table", "upstream", "output", "plan"):
        cli.add_argument("--" + k, type=Path, required=True)
    cli.add_argument("--substeps", type=int, choices=(1, 2), default=1)
    args = cli.parse_args()
    run(args.table, args.upstream, args.output, args.substeps, args.plan)
