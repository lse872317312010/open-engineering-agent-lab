"""Test the unchanged P7 12 V / 2 ohm receptive branch on the v54 bus excursion."""

import argparse
import csv
import json
import math
import tempfile
from pathlib import Path

import numpy as np
from p9_startup_multiphysics import CASES, STARTS, coupled_run
from p9_target_loop import TABLE_SHA, prepare, sha

FIELDS = ("start_s", "end_s", "bus_mid_v", "bus_v", "ia_a", "ib_a", "ic_a")
LIMIT = 16.0


def pack_edges(source, dest):
    with source.open(newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    data = {key: np.array([float(row[key]) for row in rows]) for key in FIELDS}
    if any(len(r["gate_abc"]) != 3 or set(r["gate_abc"]) - set("01") for r in rows):
        raise ValueError("invalid recorded gates")
    data["gate_bits"] = np.array([int(r["gate_abc"], 2) for r in rows], dtype=np.uint8)
    np.savez_compressed(dest, **data)


def audit_edges(path):
    # Reconstruct from state and gates; no recorded integrated powers or sink currents are inputs.
    with np.load(path, allow_pickle=False) as z:
        start, end, vm, ve, ia, ib, ic = (z[k] for k in FIELDS)
        code = z["gate_bits"]
    dt = end - start
    if (
        not len(dt)
        or any(
            v.shape != dt.shape or not np.isfinite(v).all()
            for v in (start, end, vm, ve, ia, ib, ic, code)
        )
        or np.any(dt <= 0)
        or start[0] != 0
        or np.max(abs(start[1:] - end[:-1]), initial=0) > 1e-13
        or not np.isin(code, np.arange(8)).all()
    ):
        raise ValueError("invalid sink evidence timing, gate code, or samples")
    v0 = np.r_[10.8, ve[:-1]]
    if np.max(abs(vm - (v0 + ve) / 2)) > 5e-10:
        raise ValueError("inconsistent DC midpoint")
    i = np.array([ia, ib, ic]).T
    if np.max(abs(i.sum(axis=1))) > 2e-12:
        raise ValueError("unbalanced three-phase circuit")
    gates = (code[:, None] & np.array([4, 2, 1])) != 0
    current = (i + np.vstack((np.zeros(3), i[:-1]))) / 2
    ibus = (gates * current).sum(axis=1)
    source = np.maximum(0, 10.8 - vm)
    sink = np.maximum(0, (vm - 12) / 2)
    source_energy = np.cumsum(dt * 10.8 * source)
    resistor_energy = np.cumsum(dt * source**2)
    bridge_energy = np.cumsum(dt * vm * ibus)
    absorbed = np.cumsum(dt * vm * sink)
    ideal_sink = np.cumsum(dt * 12 * sink)
    heat = np.cumsum(dt * 2 * sink**2)
    capacitor = 40e-6 * (ve**2 - 10.8**2)
    balance = source_energy - resistor_energy - bridge_energy - absorbed - capacitor
    q_error = 80e-6 * (ve - v0) - dt * (source - ibus - sink)
    if (
        max(abs(q_error)) > 2e-15
        or max(abs(balance)) > 5e-12
        or max(abs(absorbed - ideal_sink - heat)) > 5e-13
    ):
        raise ValueError("sink energy or signed bus charge balance failed")
    conducting = np.flatnonzero(sink > 0)
    threshold = np.flatnonzero((v0 <= 12) & (ve > 12))
    first = int(threshold[0]) if len(threshold) else None
    onset = (
        (start[first] + dt[first] * (12 - v0[first]) / (ve[first] - v0[first]))
        if first is not None
        else None
    )
    peak_v = float(max(10.8, max(ve)))
    peak_a = max(0, (peak_v - 12) / 2)
    return dict(
        intervals=len(dt),
        end_ms=float(end[-1] * 1000),
        peak_bus_v=peak_v,
        sampled_edges_above_16=int(np.sum(ve > LIMIT)),
        first_sink_conduction_ms=None if onset is None else float(onset * 1000),
        first_positive_midpoint_ms=float((start[conducting[0]] + dt[conducting[0]] / 2) * 1000)
        if len(conducting)
        else None,
        positive_midpoint_intervals=len(conducting),
        peak_midpoint_sink_a=float(max(sink)),
        peak_sink_a=peak_a,
        peak_sink_port_w=peak_v * peak_a,
        peak_resistor_w=2 * peak_a**2,
        sink_port_j=float(absorbed[-1]),
        sink_receptive_j=float(ideal_sink[-1]),
        sink_resistor_j=float(heat[-1]),
        bridge_j=float(bridge_energy[-1]),
        source_j=float(source_energy[-1]),
        source_r_j=float(resistor_energy[-1]),
        capacitor_j=float(capacitor[-1]),
        max_dc_balance_j=float(max(abs(balance))),
        final_dc_balance_j=float(balance[-1]),
        max_substep_charge_balance_c=float(max(abs(q_error))),
    )


def write_curves(writer, coarse, rows, baseline, initial):
    for r, ref in zip(rows, baseline, strict=True):
        if int(ref["tick"]) != r["tick"] or abs(float(ref["t_s"]) - r["t_s"]) > 1e-12:
            raise ValueError("reference control clock differs")
        writer.writerow(
            (
                initial,
                coarse,
                r["t_s"] * 1000,
                r["speed_ref_rad_s"],
                r["bus_v"],
                ref["bus_v"],
                r["speed_rad_s"],
                ref["speed_rad_s"],
                max(abs(r[f"i_{p}_a"]) for p in "abc"),
                max(abs(float(ref[f"i_{p}_a"])) for p in "abc"),
                r["sink_port_j"],
                r["sink_receptive_j"],
                r["sink_resistor_j"],
                r["winding_c"],
                r["torque_nm"],
            )
        )


def verify_output(output):
    report = json.loads((output / "report.json").read_text())
    if sha(output / "curves.csv") != report["curves_sha256"]:
        raise ValueError("curve hash mismatch")
    for run in report["runs"]:
        path = output / run["evidence_path"]
        if sha(path) != run["evidence_sha256"] or audit_edges(path) != run["sink"]:
            raise ValueError("sink reconstruction differs from report")
    return report


def run(table_path, upstream, primary, refined, output):
    output.mkdir(exist_ok=True, parents=True)
    case = next(c for c in CASES if c[0] == "blind_positive")
    runs = []
    with (
        (output / "curves.csv").open("w", newline="") as stream,
        tempfile.TemporaryDirectory(dir=output) as tmp,
    ):
        table, core, tuned = prepare(table_path, Path(tmp))
        writer = csv.writer(stream)
        writer.writerow(
            (
                "initial_winding_c",
                "substeps",
                "time_ms",
                "speed_ref_rad_s",
                "sink_bus_v",
                "base_bus_v",
                "sink_speed_rad_s",
                "base_speed_rad_s",
                "sink_peak_phase_a",
                "base_peak_phase_a",
                "sink_port_j",
                "sink_receptive_j",
                "sink_resistor_j",
                "sink_winding_c",
                "sink_torque_nm",
            )
        )
        for n, refdir in ((1, primary), (2, refined)):
            report = json.loads((refdir / "report.json").read_text())
            if report["field_table_sha256"] != TABLE_SHA or report["integration_substeps"] != n:
                raise ValueError("expected same target field and refinement")
            for thermal, initial in STARTS:
                (base,) = (
                    x
                    for x in report["runs"]
                    if x["case"] == case[0]
                    and x["arm"] == "alignment_guard"
                    and x["thermal"] == thermal
                )
                refpath = refdir / base["trace_path"]
                if sha(refpath) != base["trace_sha256"]:
                    raise ValueError("baseline waveform hash mismatch")
                with refpath.open(newline="") as f:
                    refrows = list(csv.DictReader(f, delimiter="\t"))
                rows, rec = coupled_run(
                    table,
                    core,
                    tuned,
                    upstream,
                    case,
                    "alignment_guard",
                    thermal,
                    initial,
                    n,
                    Path(tmp),
                    regen_sink=True,
                )
                expected_cfg = base["bridge_config"] | {
                    "sink_reference_v": 12.0,
                    "sink_series_ohm": 2.0,
                }
                if (
                    rec["bridge_config"] != expected_cfg
                    or rec["controller_config"] != base["controller_config"]
                ):
                    raise ValueError("paired trials changed other controller or bridge parameters")
                evidence = output / f"{thermal}-s{n}-edges.npz"
                pack_edges(Path(tmp) / rec["edges_path"], evidence)
                audited = audit_edges(evidence)
                summary = rec["bridge_summary"]
                for k in (
                    "source_j",
                    "source_r_j",
                    "bridge_j",
                    "capacitor_j",
                    "sink_port_j",
                    "sink_receptive_j",
                    "sink_resistor_j",
                ):
                    if not math.isclose(audited[k], summary[k], abs_tol=5e-13, rel_tol=1e-11):
                        raise ValueError(f"independently integrated energy differs: {k}")
                if abs(audited["peak_bus_v"] - summary["max_bus_v"]) > 1e-10:
                    raise ValueError("independently integrated peak differs")
                common = min(len(rows), len(refrows))
                write_curves(writer, n, rows[:common], refrows[:common], initial)
                runs.append(
                    dict(
                        case=case[0],
                        arm="alignment_guard",
                        thermal=thermal,
                        initial_winding_c=initial,
                        substeps=n,
                        status=rec["status"],
                        status_no_sink=base["status"],
                        end_ms=rec["stop_ms"],
                        tracking=rec["tracking"],
                        metrics=rec["metrics"],
                        sampled_phase_peak_a=rec["metrics"]["peak_phase_a"],
                        edge_phase_peak_a=summary["edge_peak_a"],
                        base_peak_bus_v=base["bridge_summary"]["max_bus_v"],
                        base_end_bus_v=base["bridge_summary"]["bus_v"],
                        end_bus_v=summary["bus_v"],
                        base_tracking=base["tracking"],
                        base_trace_sha256=base["trace_sha256"],
                        base_report_sha256=sha(refdir / "report.json"),
                        evidence_path=evidence.name,
                        evidence_sha256=sha(evidence),
                        sink=audited,
                        common_steps=common - 1,
                    )
                )
    report = dict(
        schema="oeal.p9.regen-sink.v1",
        case=case[0],
        angle_deg=case[1],
        signed_load_nm=case[2],
        role="post-baseline intervention using existing P7 receptive branch",
        controller_domain_marker_v=LIMIT,
        source_branch_v=10.8,
        sink_reference_v=12.0,
        sink_series_ohm=2.0,
        endpoint_peak_method=(
            "max of resolved bus substep endpoints; first conduction interpolated at 12 V crossing"
        ),
        evidence_columns=[*FIELDS, "gate_bits"],
        field_table_sha256=TABLE_SHA,
        curves_sha256=sha(output / "curves.csv"),
        runs=runs,
    )
    (output / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return verify_output(output)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--verify-directory", type=Path)
    for key in ("table", "upstream", "primary", "refined", "output"):
        cli.add_argument("--" + key, type=Path)
    args = cli.parse_args()
    if args.verify_directory:
        verify_output(args.verify_directory)
    else:
        if any(
            getattr(args, k) is None for k in ("table", "upstream", "primary", "refined", "output")
        ):
            cli.error("specify all input/output paths, or --verify-directory")
        run(args.table, args.upstream, args.primary, args.refined, args.output)
