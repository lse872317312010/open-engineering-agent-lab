"""Configure, execute and independently reduce a switched SPMSM local-field-table trial."""

import argparse
import csv
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from check_p7_live_field_loop import check_run
from check_p7_live_field_sil import pwm_delay_voltage_error
from p7_drive_experiment import SCHEMA, average_torque_per_tick, protocol
from p7_live_field_loop import write_json
from p7_slotted_reversal_report import logged_sample
from p7_slotted_torque_control_report import reference_records, replay_reference

REQUEST = "oeal.local-drive.v1"
RESULT = "oeal.local-response.v1"


def configure(kit, request, *, native_cycle=False, cycle=False):
    extra = {"ticks", "angle_deg", "speed_rad_s"}
    if (
        not isinstance(request, dict)
        or request.get("schema") != REQUEST
        or not extra <= request.keys()
    ):
        raise ValueError("expected a complete local-drive v1 request")
    cycle_options = {
        "dc_bus_v", "current_limit_a", "allocator", "bridge", "field_substeps",
        "mean_feedback_gain", "ripple_amplitude_a",
    }
    options = cycle_options if cycle else set()
    base = {
        key: value
        for key, value in request.items()
        if key not in extra | {"encoder_offset_deg"} | options
    }
    base["schema"] = SCHEMA
    case = protocol(kit, base)
    if cycle:
        steps = request.get("field_substeps", 1)
        if type(steps) is not int or steps not in (1, 2):
            raise ValueError("use one or two field integration steps per gate dwell")
        if steps != 1:
            case["field_substeps"] = steps
        if "bridge" in request:
            from p7_bridge import validate

            validate(request["bridge"], case["sample_period_s"] / case["pwm_cycles_per_sample"])
            case["bridge"] = request["bridge"]
        mode = request.get("allocator", "static")
        if mode not in ("static", "preview", "preview-slew", "period-mean"):
            raise ValueError("unknown torque allocator mode")
        if "ripple_amplitude_a" in request:
            amp = request["ripple_amplitude_a"]
            if mode != "period-mean" or type(amp) not in (int, float) or not 0 <= amp <= 1:
                raise ValueError("ripple_amplitude_a requires period-mean and 0 to 1 A")
            case["ripple_amplitude_a"] = amp
        if mode == "period-mean":
            gain = request.get("mean_feedback_gain", 0.65)
            if type(gain) not in (float, int) or not 0 <= gain <= 1:
                raise ValueError("mean_feedback_gain must be in [0, 1]")
            case["mean_feedback_gain"] = gain
        elif "mean_feedback_gain" in request:
            raise ValueError("mean_feedback_gain requires the period-mean allocator")
        if mode != "static":
            case["cycle_allocator"] = mode
        bus = request.get("dc_bus_v", case["dc_bus_v"])
        limit = request.get("current_limit_a", case["reference_current_limit_a"])
        if (
            any(type(v) not in (int, float) or not math.isfinite(v) for v in (bus, limit))
            or bus <= 0
            or not 0 < limit <= 1
        ):
            raise ValueError("cycle trials need a positive bus and 0 < current limit <= 1 A")
        case["dc_bus_v"] = bus
        case["reference_current_limit_a"] = limit
        case["iq_schedule"] = [
            [tick, max(-limit, min(limit, q))] for tick, q in case["iq_schedule"]
        ]
    ticks = request["ticks"]
    if type(ticks) is not int or ticks < case["control_ticks"] or ticks % case["thermal_ticks"]:
        raise ValueError("use at least 16 control ticks and whole two-tick thermal windows")
    angle, speed = request["angle_deg"], request["speed_rad_s"]
    max_angle = 90 if native_cycle else 1
    if (
        any(type(v) not in (int, float) or not math.isfinite(v) for v in (angle, speed))
        or not 0 <= angle <= max_angle
    ):
        raise ValueError(
            f"use a mechanical start angle in [0, {max_angle}] degrees and finite speed"
        )
    case["control_ticks"] = ticks
    case["initial_speed_rad_s"] = speed
    case["initial_theta_mechanical_rad"] = math.radians(angle)
    offset = request.get("encoder_offset_deg", 0.0)
    if type(offset) not in (float, int) or not math.isfinite(offset):
        raise ValueError("encoder offset must be a finite mechanical angle in degrees")
    biases = case["sensor_mechanical_bias_samples_deg"]
    if offset:
        biases[:] = [bias + offset for bias in biases]
        case["encoder_offset_applied_deg"] = offset
    biases.extend([biases[-1]] * (ticks - len(biases)))
    return case


def reduce_run(root, envelope=None):
    case, summary, control, field = check_run(root, require_acceptance=False)
    if envelope is None:
        reference = replay_reference(root, case, control, field)
    elif case.get("cycle_allocator") == "period-mean":
        from p7_mean_brake_replay import replay_mean

        reference = replay_mean(root, envelope, case, control)
    else:
        from p7_cycle_replay import replay

        reference = replay(root, envelope, case, control, field)
    if not np.allclose(control["iq_reference_a"], reference, rtol=0.0, atol=1e-12):
        raise ValueError("control log differs from independent command lookup")
    initial = logged_sample(root / "field-start")
    torque = average_torque_per_tick(
        field, initial.torque_nm, case["control_ticks"], case["sample_period_s"]
    )
    at_end = np.r_[np.flatnonzero(np.diff(field["tick"])), len(field) - 1]
    if not np.allclose(field["end_s"][at_end], control["end_s"], atol=1e-14, rtol=0.0):
        raise ValueError("gate dwells do not end on control boundaries")
    refs = {int(row["tick"]): row for row in reference_records(root)}
    rows = []
    for i, end in enumerate(at_end):
        ref = refs.get(i)
        target = 1000 * float(ref["target_torque_nm"]) if ref else None
        mapped = ref["mapped_torque_nm"] if ref else ""
        mean_mnm = 1000 * torque[i]
        rows.append(
            {
                "tick": i,
                "start_ms": control["start_s"][i] * 1000,
                "end_ms": control["end_s"][i] * 1000,
                "mean_mnm": mean_mnm,
                "target_mnm": target,
                "error_mnm": mean_mnm - target if target is not None else None,
                "mapped_mnm": 1000 * float(mapped) if mapped else None,
                "lookup": ref["status"] if ref else "forward",
                "angle_deg": math.degrees(field["theta_rad"][end]),
                "speed_rad_s": field["speed_rad_s"][end],
                "iq_a": control["iq_end_a"][i],
                "iq_ref_a": reference[i],
                "voltage_limited": bool(control["voltage_limited"][i]),
            }
        )
    limit = next((r["start_ms"] for r in rows if r["lookup"] == "negative_limit"), None)
    closest = min(
        (r for r in rows if r["target_mnm"] is not None), key=lambda r: abs(r["error_mnm"])
    )
    fastest = summary.get("transient_field") in {"local-field-table", "cycle-field-table"}
    thermal = np.atleast_1d(np.genfromtxt(root / "thermal.csv", delimiter=",", names=True))
    sensor = np.atleast_1d(np.genfromtxt(root / "sensor-angle.csv", delimiter=",", names=True))
    from p7_bridge_audit import audit

    bridge_errors = audit(case, control, field, sensor)
    clocks = {
        name: {column: data[column].tolist() for column in data.dtype.names}
        for name, data in (
            ("dwell", field),
            ("control", control),
            ("thermal", thermal),
            ("sensor", sensor),
        )
    }
    return {
        "schema": RESULT,
        **({"bridge_audit": bridge_errors} if bridge_errors else {}),
        "signals": clocks,
        "transient_field": summary.get("transient_field", "xfemm"),
        "backend": "table" if fastest else "xfemm",
        "rows": rows,
        "config": case,
        "duration_ms": rows[-1]["end_ms"],
        "first_current_limit_ms": limit,
        "closest_tick": closest["tick"],
        "pwm_error_v": pwm_delay_voltage_error(case, summary, control, field),
        "runtime_s": summary["wall_time_s"],
        "queries": summary.get("table_queries", 0),
        "native_solves": summary["xfemm_solves_nominal"] + summary["xfemm_solves_refined"],
        "mesh_torque_delta_mnm": 1000 * summary["final_mesh_torque_absolute_difference_nm"],
        "table_sha256": summary.get("table_sha256"),
    }


def report_html(response, path):
    import plotly.graph_objects as go
    from p7_drive_html import save_report
    from plotly.subplots import make_subplots

    rows = response["rows"]
    fig = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        subplot_titles=("周期平均转矩与反向目标 (mN·m)", "q 轴电流 (A)", "机械角 (°)"),
    )
    mapped_label = "指令对应角平均转矩" if "mean_updates" in response else "已发指令对应转矩"
    for row, key, label in (
        (1, "mean_mnm", "实际周期均值"),
        (1, "target_mnm", "反向目标"),
        (1, "mapped_mnm", mapped_label),
        (1, "present_mnm", "本拍静态可行转矩"),
        (2, "iq_a", "拍末电流"),
        (2, "iq_ref_a", "本拍指令"),
        (3, "angle_deg", "真实机械角"),
    ):
        if not any(r.get(key) is not None for r in rows):
            continue
        fig.add_trace(
            go.Scatter(
                x=[r["end_ms"] for r in rows], y=[r.get(key) for r in rows],
                mode="lines", name=label,
            ),
            row=row,
            col=1,
        )
    fig.update_layout(template="plotly_white", height=880, hovermode="x unified")
    fig.update_xaxes(title_text="控制拍末时间 (ms)", row=3, col=1)
    field_description = (
        "驻留步使用原生 XFEMM 场解。"
        if response["backend"] == "xfemm"
        else "驻留步场表覆盖相对机械角 0 至 1°。"
    )
    if response.get("transient_field") == "cycle-field-table":
        field_description = "驻留步使用可周期延拓的三维 dq 磁链与转矩场表。"
    bridge_label = "含桥臂非理想项的逆变器" if "bridge" in response["config"] else "理想开关"
    save_report(
        path,
        "SPMSM_001 电驱耦合实验",
        (
            f"观察窗 {response['duration_ms']:.3f} ms，"
            f"末周期平均转矩 {rows[-1]['mean_mnm']:.3f} mN·m。"
            f"控制、{bridge_label}和定子热场按原时钟推进。{field_description}"
        ),
        fig,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--xfemm", type=Path, required=True)
    parser.add_argument("--kit", type=Path, required=True)
    parser.add_argument("--native", action="store_true", help="use native transient field solves")
    parser.add_argument("--wide", action="store_true", help="use the full-cycle transient table")
    parser.add_argument("--cycle", action="store_true", help="apply the full-cycle torque governor")
    args = parser.parse_args()
    kit = args.kit.resolve()
    table = kit / "model/local-field-table.json"
    if args.wide:
        if args.native or not args.cycle:
            parser.error("--wide requires the field-table cycle mode")
        table = kit / "model/cycle-plant.json"
    if args.native and not args.cycle:
        parser.error("--native uses the cycle allocator")
    if not args.native and not table.is_file():
        parser.error(f"experimental kit lacks {table.name}")
    request = json.loads(args.request.read_text())
    case = configure(kit, request, native_cycle=args.native or args.wide, cycle=args.cycle)
    out = args.output.resolve()
    out.mkdir(parents=True)
    write_json(out / "request.json", request)
    write_json(out / "input.json", case)
    log = out / "run"
    cmd = [
        sys.executable,
        str(Path(__file__).with_name("p7_live_field_loop.py")),
        "--xfemm",
        str(args.xfemm.resolve()),
        "--slotted-bundle",
        str(kit / "model"),
        "--protocol",
        str(out / "input.json"),
        "--output",
        str(log),
        "--controller",
        "c-f32",
        "--startup",
        "back-emf",
    ]
    if "field_substeps" in case:
        cmd.extend(["--field-substeps", str(case["field_substeps"])])
    if args.wide:
        cmd.append("--periodic-field")
    if not args.native:
        cmd.extend(["--field-table", str(table)])
    envelope = kit / "model/cycle-envelope.json" if args.cycle else None
    if envelope:
        cmd.extend(["--cycle-envelope", str(envelope)])
    status = subprocess.run(cmd).returncode
    failure = log / "failure.json"
    if failure.is_file():
        reason = json.loads(failure.read_text())["error"]
        raise RuntimeError(f"drive simulation stopped: {reason}. See {log}")
    if status not in (0, 1) or not (log / "summary.json").is_file():
        raise RuntimeError(f"incomplete drive simulation, see {log}")
    result = reduce_run(log, envelope)
    if "bridge" in case or case.get("cycle_allocator") == "period-mean":
        result["request"] = request
    if envelope:
        result["schema"] = "oeal.cycle-trial.v1"
        result["native_checks"] = json.loads((log / "summary.json").read_text())["checks"]
        if case.get("cycle_allocator") == "period-mean":
            with (log / "mean-command.csv").open() as stream:
                result["mean_observer"] = [
                    {k: float(v) for k, v in row.items()} for row in csv.DictReader(stream)
                ]
            update_log = log / "mean-update.csv"
            result["mean_updates"] = []
            if update_log.exists():
                with update_log.open() as stream:
                    result["mean_updates"] = [
                        {k: float(v) for k, v in row.items()} for row in csv.DictReader(stream)
                    ]
        else:
            with (log / "envelope-command.csv").open() as stream:
                for command in csv.DictReader(stream):
                    row = result["rows"][int(command["tick"])]
                    row["required_v"] = float(command["required_v"])
                    if "present_nm" in command:
                        row["present_mnm"] = 1000 * float(command["present_nm"])
                        row["preview_deg"] = float(command["preview_deg"])
                    row["min_torque_nm"] = float(command["min_nm"])
                    row["max_torque_nm"] = float(command["max_nm"])
        result["cycle_envelope_sha256"] = json.loads((log / "summary.json").read_text())[
            "cycle_envelope_sha256"
        ]
    report_html(result, out / "result.html")
    write_json(out / "result.json", result)
    print(f"{out / 'result.html'}")


if __name__ == "__main__":
    main()
