"""Run the controlled PWM bridge, finite-element motor, physical DC bus and winding together."""

import argparse
import csv
import json
import math
import tempfile
from pathlib import Path

from p9_startup_switching import EDGE_COLUMNS as STIFF_EDGES
from p9_startup_switching import LEVELS, SwitchedInterval
from p9_target_loop import (
    BUS,
    END,
    LOAD_TIME,
    RAMP,
    TABLE_SHA,
    TRIP,
    TS,
    R,
    metrics,
    prepare,
    sha,
    trial,
)
from p9_target_startup import CASES_STARTUP, POLICY_FIELDS, build, tracking

ANCHOR = Path(__file__).with_name("assets") / "p9-v53-switched-reference.json"
CASES = tuple(c for c in CASES_STARTUP if c[0] in ("nominal", "blind_positive"))
ARMS = ("target_gain", "alignment_guard")
STARTS = (("cold", 25.0), ("hot", 65.0))
ABLATIONS = ("freeze_resistance", "fixed_bus_reading")
POWER_FIELDS = dict(
    copper_power_w="copper_j",
    source_power_w="source_j",
    bridge_power_w="bridge_j",
    cooling_power_w="cooling_j",
)


def compare(first, second, fields):
    n = min(len(first), len(second)) - 1
    if n < 0:
        raise ValueError("comparison requires initialized waveforms")
    if any(
        a["tick"] != b["tick"] or abs(a["t_s"] - b["t_s"]) > 1e-12
        for a, b in zip(first[: n + 1], second[: n + 1], strict=True)
    ):
        raise ValueError("waveforms must share the complete sampling clock")
    deltas = {}
    for k in fields:
        values = [b[k] - a[k] for a, b in zip(first[1 : n + 1], second[1 : n + 1], strict=True)]
        deltas[k] = dict(
            rms=math.sqrt(math.fsum(v * v for v in values) / n) if n else None,
            peak_abs=max(map(abs, values)) if values else None,
            end=second[n][k] - first[n][k],
        )
    return dict(
        common_steps=n,
        common_ms=n * TS * 1000,
        second_minus_first=deltas,
        first_metrics=metrics(first[: n + 1]),
        second_metrics=metrics(second[: n + 1]),
    )


class TickObservations:
    """Add interval-average power to the original cumulative physical energy ledger."""

    def __init__(self, bridge):
        self.bridge = bridge
        self.previous = None

    def __call__(self):
        state = dict(self.bridge.observations())
        accumulated = {k: state[k] for k in POWER_FIELDS.values()}
        for power, energy in POWER_FIELDS.items():
            state[power] = (
                (accumulated[energy] - self.previous[energy]) / TS if self.previous else ""
            )
        self.previous = accumulated
        return state


def stiff_reference(table, core, tuned, upstream, case, arm, frozen, folder):
    key, angle, load, sign = case
    policy = build(arm, upstream)
    from motulator.common.model import CarrierComparison

    edge_path = folder / (key + "-" + arm + "-edges.tsv")
    with edge_path.open("w", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t")
        writer.writerow(STIFF_EDGES)
        bridge = SwitchedInterval(CarrierComparison(N=LEVELS, return_complex=False), writer)
        rows, rec = trial(
            table,
            upstream,
            core,
            tuned,
            key,
            angle,
            load,
            sign,
            arm,
            1,
            folder,
            controller_instance=policy,
            advance_interval=bridge,
            diagnostic_fields=POLICY_FIELDS if arm == "alignment_guard" else (),
        )
    checks = dict(waveform_sha256=rec["trace_sha256"], edges_sha256=sha(edge_path))
    if any(checks[k] != frozen[k] for k in checks):
        raise ValueError(f"stiff/fixed-resistance reference does not reproduce v53 {key}/{arm}")
    return rows, dict(
        case=key,
        arm=arm,
        status=rec["status"],
        stop_ms=rec["stop_ms"],
        sampled_peak_a=rec["metrics"]["peak_phase_a"],
        edge_peak_a=bridge.peak_a,
        copper_energy_j=bridge.copper_energy_j,
        edge_count=bridge.edge_count,
        **checks,
    )


def coupled_run(
    table,
    core,
    tuned,
    upstream,
    case,
    arm,
    thermal,
    initial,
    substeps,
    output,
    ablation=None,
    *,
    regen_sink=False,
):
    from p9_coupled_bridge import EDGE_COLUMNS, SINK_EDGE_COLUMNS, CoupledBridge

    key, angle, load, sign = case
    control = build(arm, upstream)
    from motulator.common.model import CarrierComparison

    suffix = arm + "-" + thermal + ("-" + ablation if ablation is not None else "")
    folder = output / key
    folder.mkdir(exist_ok=True)
    edge_path = folder / (suffix + "-edges.tsv")
    with edge_path.open("w", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t")
        writer.writerow(SINK_EDGE_COLUMNS if regen_sink else EDGE_COLUMNS)
        bridge = CoupledBridge(
            CarrierComparison(N=LEVELS, return_complex=False),
            writer,
            initial,
            freeze_resistance=ablation == "freeze_resistance",
            fixed_bus_reading=ablation == "fixed_bus_reading",
            regen_sink=regen_sink,
        )
        observations = TickObservations(bridge)
        rows, rec = trial(
            table,
            upstream,
            core,
            tuned,
            key,
            angle,
            load,
            sign,
            suffix,
            substeps,
            output,
            controller_instance=control,
            advance_interval=bridge,
            sampled_bus=bridge.sampled_voltage,
            interval_observations=observations,
            diagnostic_fields=POLICY_FIELDS if arm == "alignment_guard" else (),
        )
    rec.update(
        case=key,
        arm=arm,
        angle_deg=angle,
        signed_load_nm=load,
        thermal=thermal,
        initial_c=initial,
        ablation=ablation,
        edges_path=edge_path.relative_to(output).as_posix(),
        edges_sha256=sha(edge_path),
        bridge_config=bridge.config,
        bridge_summary=bridge.summary(),
        tracking=tracking(rows, rec["status"]),
    )
    return rows, rec


BASE_SIGNALS = ("speed_rad_s", "id_a", "iq_a", "torque_nm", "i_a_a")
THERMAL_SIGNALS = (
    *BASE_SIGNALS,
    "bus_v",
    "controller_bus_v",
    "winding_c",
    "case_c",
    "resistance_ohm",
    "copper_j",
    "cooling_j",
    "source_j",
    "bridge_j",
)


def run(table_path, upstream, output, substeps=1):
    if substeps not in (1, 2):
        raise ValueError("one or two integration substeps per switching dwell required")
    table, core, tuned = prepare(table_path, output)
    anchor = json.loads(ANCHOR.read_bytes())
    frozen = {(r["case"], r["arm"]): r for r in anchor["runs"]}
    references = []
    contrasts = []
    runs = []
    pairs = {}
    configurations = set()
    with tempfile.TemporaryDirectory(prefix="stiff-", dir=output) as temp:
        for case in CASES:
            key = case[0]
            for arm in ARMS:
                original, ref = stiff_reference(
                    table, core, tuned, upstream, case, arm, frozen[key, arm], Path(temp)
                )
                references.append(ref)
                for thermal, initial in STARTS:
                    rows, rec = coupled_run(
                        table, core, tuned, upstream, case, arm, thermal, initial, substeps, output
                    )
                    configurations.add(
                        (
                            rec["controller_config"]["upstream_commit"],
                            rec["controller_config"]["source_tree_sha256"],
                        )
                    )
                    rec["relative_to_v53_stiff_hot"] = compare(original, rows, BASE_SIGNALS)
                    runs.append(rec)
                    pairs[key, arm, thermal] = rows
                contrasts.append(
                    dict(
                        case=key,
                        arm=arm,
                        hot_minus_cold=compare(
                            pairs[key, arm, "cold"], pairs[key, arm, "hot"], THERMAL_SIGNALS
                        ),
                    )
                )
    for case in CASES:
        key = case[0]
        n = min(len(pairs[key, arm, thermal]) - 1 for arm in ARMS for thermal, _ in STARTS)
        for r in runs:
            if r["case"] == key:
                r["common_case_steps"] = n
                r["common_case_ms"] = n * TS * 1000
                r["common_case_metrics"] = metrics(pairs[key, r["arm"], r["thermal"]][: n + 1])
    case = next(c for c in CASES if c[0] == "blind_positive")
    ablations = []
    for name in ABLATIONS:
        base = pairs["blind_positive", "alignment_guard", "hot"]
        rows, rec = coupled_run(
            table,
            core,
            tuned,
            upstream,
            case,
            "alignment_guard",
            "hot",
            65.0,
            substeps,
            output,
            name,
        )
        rec["relative_to_fully_coupled"] = compare(base, rows, THERMAL_SIGNALS)
        ablations.append(rec)
    if len(configurations) != 1:
        raise ValueError("all controllers must use the same verified upstream code")
    commit, tree = configurations.pop()
    result = dict(
        schema="oeal.p9.startup-multiphysics.v1",
        source_doi="10.1109/ECCE50734.2022.9947858",
        upstream_commit=commit,
        upstream_python_tree_sha256=tree,
        field_table_sha256=TABLE_SHA,
        v53_anchor_sha256=sha(ANCHOR),
        v53_report_sha256=anchor["switching_report_sha256"],
        sample_period_s=TS,
        horizon_ms=END * 1000,
        ramp_end_ms=RAMP * 1000,
        load_step_ms=LOAD_TIME * 1000,
        integration_substeps=substeps,
        actuation_delay_ticks=1,
        sampled_trip_a=TRIP,
        pwm_bits=12,
        initial_source_v=BUS,
        controller_resistance_ohm=R,
        ambient_c=25.0,
        v53_fixed_reference=dict(
            bus_v=BUS,
            resistance_ohm=R,
            temperature_equivalent_c=65.0,
            integration_substeps=1,
            runs=references,
        ),
        runs=runs,
        thermal_comparisons=contrasts,
        ablations=ablations,
    )
    (output / "report.json").write_text(json.dumps(result, allow_nan=False, indent=2) + "\n")
    return result


def sensor_refinement(table_path, upstream, primary, refined, output):
    """Recheck the unresolved fixed-reading intervention, at unchanged controller cadence."""
    # Independent engineering tolerances frozen before generation of the primary data.
    limits = dict(
        speed_rad_s=0.02, id_a=0.01, iq_a=0.01, torque_nm=0.01, bus_v=0.005, winding_c=0.002
    )
    rows_by_step = {}
    runs = []
    configs = []
    for n, folder in ((1, primary), (2, refined)):
        report = json.loads((folder / "report.json").read_bytes())
        if report["field_table_sha256"] != TABLE_SHA or report["integration_substeps"] != n:
            raise ValueError("wrong primary or refined field data")
        (r,) = [r for r in report["ablations"] if r["ablation"] == "fixed_bus_reading"]
        if (r["case"], r["arm"], r["initial_c"]) != ("blind_positive", "alignment_guard", 65.0):
            raise ValueError("unexpected fixed-sensor ablation protocol")
        configs.append((r["bridge_config"], r["controller_config"]))
        trace = folder / r["trace_path"]
        if sha(trace) != r["trace_sha256"]:
            raise ValueError("fixed-reading trace hash mismatch")
        with trace.open() as f:
            rows_by_step[n] = [
                {k: float(v) for k, v in row.items() if v != ""}
                for row in csv.DictReader(f, delimiter="\t")
            ]
        runs.append(
            dict(
                substeps=n,
                status=r["status"],
                stop_ms=r["stop_ms"],
                trace_sha256=r["trace_sha256"],
                reference_report_sha256=sha(folder / "report.json"),
            )
        )
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        scratch = Path(tmp)
        table, core, tuned = prepare(table_path, scratch)
        case = next(c for c in CASES if c[0] == "blind_positive")
        for n in (4, 8):
            folder = scratch / str(n)
            folder.mkdir()
            rows, record = coupled_run(
                table,
                core,
                tuned,
                upstream,
                case,
                "alignment_guard",
                "hot",
                65.0,
                n,
                folder,
                "fixed_bus_reading",
            )
            rows_by_step[n] = rows
            configs.append((record["bridge_config"], record["controller_config"]))
            name = f"step{n}.tsv"
            (folder / record["trace_path"]).replace(output / name)
            runs.append(
                dict(
                    substeps=n,
                    status=record["status"],
                    stop_ms=record["stop_ms"],
                    trace_path=name,
                    trace_sha256=record["trace_sha256"],
                    edge_sha256=record["edges_sha256"],
                    bridge_summary=record["bridge_summary"],
                )
            )
    if any(c != configs[0] for c in configs[1:]):
        raise ValueError("controller or bridge changed between step refinements")
    transitions = []
    for index, n in enumerate((1, 2, 4)):
        pair = compare(rows_by_step[n], rows_by_step[n * 2], limits)
        observed = pair["second_minus_first"]
        failures = [key for key, limit in limits.items() if observed[key]["peak_abs"] > limit]
        transitions.append(
            dict(
                coarse=n,
                fine=2 * n,
                common_steps=pair["common_steps"],
                common_ms=pair["common_ms"],
                deltas=observed,
                failed_limits=failures,
                identical_terminal_event=(runs[index]["status"], runs[index]["stop_ms"])
                == (runs[index + 1]["status"], runs[index + 1]["stop_ms"]),
                signal_limits_satisfied=not failures,
            )
        )
    output_record = dict(
        schema="oeal.p9.fixed-reading-resolution.v1",
        purpose=(
            "Supplementary post hoc numerical sensitivity of fixed sensing "
            "at blind-positive hot startup"
        ),
        sample_s=TS,
        limits=limits,
        runs=runs,
        transitions=transitions,
    )
    (output / "report.json").write_text(json.dumps(output_record, allow_nan=False, indent=2) + "\n")
    return output_record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("table", "upstream", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--substeps", type=int, choices=(1, 2), default=1)
    parser.add_argument("--ablation-refinement", action="store_true")
    parser.add_argument("--primary", type=Path)
    parser.add_argument("--refined", type=Path)
    args = parser.parse_args()
    if args.ablation_refinement:
        if not args.primary or not args.refined:
            parser.error("--ablation-refinement needs --primary and --refined")
        sensor_refinement(args.table, args.upstream, args.primary, args.refined, args.output)
    else:
        if args.primary or args.refined:
            parser.error("--primary and --refined apply to --ablation-refinement")
        run(args.table, args.upstream, args.output, args.substeps)
