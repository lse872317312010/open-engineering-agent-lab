"""Command-line interface designed for scripts and tool-using agents."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from oeal import __version__
from oeal.experiments import run_experiment
from oeal.foc_io import run_foc
from oeal.ir import validate_document
from oeal.joint_io import run_joint_file
from oeal.models import MotorParameters, PMSMInput, PMSMState, simulate


def run_simulation(config_path: Path, output_dir: Path) -> tuple[Path, Path]:
    config_text = config_path.read_text(encoding="utf-8")
    config: dict[str, Any] = json.loads(config_text)
    model = MotorParameters(**config["model"])
    command = PMSMInput(**config["input"])
    sim_config = config["simulation"]
    initial_state = PMSMState(**sim_config.get("initial_state", {}))
    trace = simulate(
        model,
        command,
        duration_s=float(sim_config["duration_s"]),
        step_s=float(sim_config["step_s"]),
        initial_state=initial_state,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    trace_path = output_dir / "trace.csv"
    summary_path = output_dir / "summary.json"
    with trace_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "time_s",
                "id_a",
                "iq_a",
                "mechanical_speed_rad_s",
                "mechanical_angle_rad",
                "electromagnetic_torque_nm",
            ]
        )
        for time_s, state, torque in zip(
            trace.times_s, trace.states, trace.torque_nm, strict=True
        ):
            writer.writerow([time_s, *state, torque])

    final = PMSMState.from_array(trace.states[-1])
    summary = {
        "run_metadata": {
            "oeal_version": __version__,
            "config_sha256": hashlib.sha256(config_text.encode("utf-8")).hexdigest(),
            "integrator": "fixed_step_rk4",
        },
        "model": asdict(model),
        "input": asdict(command),
        "simulation": {
            "duration_s": float(trace.times_s[-1]),
            "nominal_step_s": float(sim_config["step_s"]),
            "sample_count": int(trace.times_s.size),
        },
        "final_state": asdict(final),
        "metrics": {
            "peak_abs_id_a": float(abs(trace.states[:, 0]).max()),
            "peak_abs_iq_a": float(abs(trace.states[:, 1]).max()),
            "peak_abs_torque_nm": float(abs(trace.torque_nm).max()),
        },
    }
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return trace_path, summary_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="oeal", description="Engineering simulation tools")
    commands = parser.add_subparsers(dest="command", required=True)
    simulation = commands.add_parser("simulate", help="run a JSON-defined PMSM simulation")
    simulation.add_argument("config", type=Path, help="path to a simulation JSON file")
    simulation.add_argument(
        "--output",
        type=Path,
        required=True,
        help="directory for CSV and JSON outputs",
    )
    foc = commands.add_parser("simulate-foc", help="run sampled FOC from JSON")
    foc.add_argument("config", type=Path)
    foc.add_argument("--output", type=Path, required=True)
    experiment = commands.add_parser("run-experiment", help="run a validated IR experiment")
    experiment.add_argument("config", type=Path)
    experiment.add_argument("--output", type=Path, required=True)
    experiment.add_argument("--assets-root", type=Path, default=None)
    experiment.add_argument("--csv-dir", type=Path, default=None)
    commands.add_parser("list-models", help="list registered IR 0.2 models and capabilities")
    validation = commands.add_parser("validate-spec", help="validate an IR document")
    validation.add_argument("config", type=Path)
    joint = commands.add_parser("simulate-joint", help="run a P6 coupled joint study")
    joint.add_argument("config", type=Path)
    joint.add_argument("--output", type=Path, required=True)
    discover = commands.add_parser("paper-discover", help="queue DOI metadata for review")
    mode = discover.add_mutually_exclusive_group(required=True)
    mode.add_argument("--offline", type=Path, nargs="+", help="recorded batches or queues")
    mode.add_argument(
        "--crossref", action="append", metavar="QUERY", help="public search (repeat up to 8 times)"
    )
    discover.add_argument("--limit", type=int, help="live rows per query (1-100, default 20)")
    discover.add_argument("--output", type=Path, required=True)
    paper = commands.add_parser("paper-ingest", help="extract local paper text with source hashes")
    paper.add_argument("paper", type=Path)
    identity = paper.add_mutually_exclusive_group(required=True)
    identity.add_argument("--citation")
    identity.add_argument(
        "--candidate", nargs=2, metavar=("QUEUE", "DOI"),
        help="attach metadata you matched to this local file. No identity or rights verification",
    )
    paper.add_argument(
        "--match-source", type=Path, metavar="MANIFEST",
        help="require --candidate to match a prior local paper-source/1 and its DOI",
    )
    paper.add_argument("--source-kind", choices=("paper", "transcription"), default="paper")
    paper.add_argument("--output", type=Path, required=True)
    generated = commands.add_parser("generate-algorithm", help="compile source-bound equations")
    generated.add_argument("spec", type=Path)
    generated.add_argument("--source", type=Path, required=True)
    generated.add_argument("--paper", type=Path, required=True)
    generated.add_argument("--output", type=Path, required=True)
    replay = commands.add_parser("run-algorithm", help="run generated sampled equations")
    replay.add_argument("model", type=Path)
    replay.add_argument("--source", type=Path, required=True)
    replay.add_argument("--paper", type=Path, required=True)
    replay.add_argument("--sequence", type=Path, required=True)
    replay.add_argument("--output", type=Path, required=True)
    confirmation = commands.add_parser("confirm-algorithm", help="run reviewed model checks")
    confirmation.add_argument("model", type=Path)
    confirmation.add_argument("--source", type=Path, required=True)
    confirmation.add_argument("--paper", type=Path, required=True)
    confirmation.add_argument(
        "--profile", choices=("fang-mfcc-fixed-recurrence", "hinkkanen-syrm-eq24"), required=True
    )
    confirmation.add_argument("--output", type=Path, required=True)
    confirmation.add_argument("--ledger-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    if args.command == "confirm-algorithm":
        from oeal.paper_confirmation import confirm_file

        path = confirm_file(
            args.model, args.source, args.paper, args.output, args.profile,
            ledger_dir=args.ledger_dir,
        )
        print(f"scoped confirmation: {path}")
        return 0
    if args.command == "paper-discover":
        from oeal.paper_metadata import search_crossref
        from oeal.paper_queue import load_batches, write_queue

        if args.offline:
            if args.limit is not None:
                parser.error("--limit requires --crossref")
            batches = load_batches(args.offline)
        else:
            limit = args.limit if args.limit is not None else 20
            if args.output.exists():
                raise FileExistsError(args.output)
            batches = search_crossref(args.crossref, limit)
        queue = write_queue(args.output, batches)
        failures = sum(entry["status"] == "error" for entry in queue["provenance"])
        skipped = sum(entry["status"] == "skipped" for entry in queue["provenance"])
        print(
            f"queue: {args.output} ({len(queue['candidates'])} candidates, "
            f"{queue['rejected_count']} rejected records, {failures} failed, {skipped} skipped)"
        )
        return int(failures + skipped > 0)
    if args.command == "paper-ingest":
        from oeal.paper_pipeline import write_manifest
        from oeal.paper_source import ingest_source

        if args.candidate:
            from oeal.paper_queue import ingest_candidate

            source = ingest_candidate(
                args.paper, *args.candidate, kind=args.source_kind, match=args.match_source
            )
        else:
            if args.match_source is not None:
                parser.error("--match-source requires --candidate")
            source = ingest_source(args.paper, citation=args.citation, source_kind=args.source_kind)
        write_manifest(args.output, source)
        if args.candidate:
            match = "matched" if args.match_source else "not supplied"
            print(
                f"metadata_only (operator selection). Prior manifest {match}. "
                "Publication identity and reuse rights unverified."
            )
        print(f"source: {args.output}")
        return 0
    if args.command == "generate-algorithm":
        from oeal.paper_pipeline import generate_file

        print(f"generated model: {generate_file(args.spec, args.source, args.paper, args.output)}")
        return 0
    if args.command == "run-algorithm":
        from oeal.paper_pipeline import run_file

        trace, receipt = run_file(args.model, args.source, args.paper, args.sequence, args.output)
        print(f"trace: {trace}")
        print(f"receipt: {receipt}")
        return 0

    if args.command == "list-models":
        from oeal.studies import catalog

        print(json.dumps(catalog(), indent=2, ensure_ascii=False))
        return 0
    if args.command == "simulate":
        trace_path, summary_path = run_simulation(args.config, args.output)
        print(f"trace: {trace_path}")
        print(f"summary: {summary_path}")
        return 0
    if args.command == "simulate-foc":
        trace_path, summary_path = run_foc(args.config, args.output)
        print(f"trace: {trace_path}")
        print(f"summary: {summary_path}")
        return 0
    if args.command == "validate-spec":
        validate_document(json.loads(args.config.read_text(encoding="utf-8")))
        print("valid")
        return 0
    if args.command == "run-experiment":
        result = run_experiment(
            json.loads(args.config.read_text(encoding="utf-8")), args.assets_root
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
        if args.csv_dir is not None:
            if result["version"] != "0.2":
                raise ValueError("shared CSV stream export requires IR 0.2")
            from oeal.studies import export_streams

            export_streams(result, args.csv_dir)
        return 0
    if args.command == "simulate-joint":
        trace_path, summary_path = run_joint_file(args.config, args.output)
        print(f"trace: {trace_path}")
        print(f"summary: {summary_path}")
        return 0
    return 2

