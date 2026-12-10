"""Replay a registered motor-drive paper experiment from its DOI, source URL, or local PDF."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
CATALOG = ROOT / "p9-paper-catalog.json"
IM = "motulator-iemdc2023-fig13"
PMSM = "obs-vhz-ecce2022-fig4"
TARGET_KIT = (
    "https://oeal-engineering-workbench.lse87231731.chatgpt.site/assets/paper-target-loop.zip"
)
STARTUP_KIT = (
    "https://oeal-engineering-workbench.lse87231731.chatgpt.site/assets/paper-startup-control.zip"
)

COUPLING_KIT = (
    "https://oeal-engineering-workbench.lse87231731.chatgpt.site/assets/paper-drive-coupling.zip"
)

TRACKING_KIT = (
    "https://oeal-engineering-workbench.lse87231731.chatgpt.site/assets/paper-speed-tracking.zip"
)


HOLD_KIT = (
    "https://oeal-engineering-workbench.lse87231731.chatgpt.site/assets/paper-hold-envelope.zip"
)


PITCH_KIT = (
    "https://oeal-engineering-workbench.lse87231731.chatgpt.site/assets/paper-pitch-drive.zip"
)


RESISTANCE_KIT = PITCH_KIT.replace("pitch-drive", "resistance-deadtime")


def digest(path):
    with path.open("rb") as stream:
        hasher = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def identify(value, cases):
    value = value.strip()
    url = urlsplit(value)
    web = url.scheme in ("http", "https")
    fingerprint = digest(Path(value)) if not web and Path(value).is_file() else None
    for case in cases:
        doi = case["doi"]
        if value.casefold() == doi.casefold():
            return case, {"kind": "doi", "value": doi}
        if web and url.netloc.lower() in {"doi.org", "dx.doi.org"}:
            if url.path.lstrip("/").casefold() == doi.casefold():
                return case, {"kind": "doi_url", "value": f"https://doi.org/{doi}"}
        if value in case["urls"]:
            return case, {"kind": "source_url", "value": value}
        if fingerprint == case["pdf_sha256"]:
            return case, {"kind": "local_pdf", "sha256": fingerprint}
    supported = ", ".join(c["doi"] for c in cases)
    raise ValueError(f"Unregistered paper or PDF edition. Registered DOIs: {supported}.")


def experiment(case_id, upstream, result):
    base = ["--upstream", str(upstream), "--output", str(result)]
    if case_id == IM:
        recipe = ROOT / "p9-motulator-fig13.json"
        reference = ROOT / "assets" / "p9-fig13-reference.json"
        adapter = ROOT / "p9_motulator_fig13.py"
        commands = [[adapter, *base, "--recipe", recipe, "--reference", reference]]
        return commands, [recipe, reference, adapter]
    if case_id == PMSM:
        adapter = ROOT / "p9_pmsm_preflight.py"
        scorer = ROOT / "p9_score_fig4.py"
        reference = ROOT / "assets" / "p9-fig4-reference.json"
        commands = [
            [adapter, *base],
            [
                scorer,
                "--reference",
                reference,
                "--results",
                result,
                "--output",
                result / "figure4.json",
            ],
        ]
        return commands, [adapter, scorer, reference]
    raise ValueError(f"Unsupported experiment adapter: {case_id}")


def target_experiment(upstream, table, result):
    runner = ROOT / "p9_target_loop.py"
    verify = ROOT / "p9_target_verify.py"
    observer_audit = ROOT / "p9_observer_residual.py"
    matched_load = ROOT / "p9_target_matched_load.py"
    normal, refined = result / "result", result / "refined"
    args = [runner, "--table", table, "--upstream", upstream]
    commands = [
        [*args, "--output", normal],
        [*args, "--output", refined, "--substeps", "2"],
        [
            verify,
            "--table",
            table,
            "--results",
            normal,
            "--refined",
            refined,
            "--output",
            result / "verification.json",
        ],
    ]
    commands.append(
        [
            observer_audit,
            "--table",
            table,
            "--results",
            normal,
            "--output",
            result / "observer-diagnostics.json",
        ]
    )
    commands.append(
        [
            matched_load,
            "--table",
            table,
            "--upstream",
            upstream,
            "--primary",
            normal,
            "--output",
            result / "matched",
        ]
    )
    sources = [
        runner,
        verify,
        observer_audit,
        matched_load,
        ROOT / "p9_target_controller.py",
        ROOT / "p9_pmsm_preflight.py",
    ]
    return commands, sources


def startup_experiment(upstream, table, result):
    runner = ROOT / "p9_target_startup.py"
    verifier = ROOT / "p9_startup_verify.py"
    switching = ROOT / "p9_startup_switching.py"
    authority = ROOT / "p9_startup_authority.py"
    anchors = ROOT / "assets/p9-v52-startup-baselines.json"
    primary, refined = result / "primary", result / "refined"
    args = ["--table", table, "--upstream", upstream]
    commands = [
        [runner, *args, "--output", primary],
        [runner, *args, "--output", refined, "--substeps", "2"],
        [
            verifier,
            "--table",
            table,
            "--primary",
            primary,
            "--refined",
            refined,
            "--baseline-manifest",
            anchors,
            "--output",
            result / "verification.json",
        ],
        [switching, *args, "--primary", primary, "--output", result / "switching"],
        [authority, "--table", table, "--output", result / "authority.json"],
    ]
    # Retain the solver, signal conventions, independent metrics and actual kernel sources.
    sources = [runner, verifier, switching, authority, anchors, CATALOG]
    sources += [
        ROOT / "p9-startup-v52-traces.json",
        ROOT / "p9_v52_startup_baselines.py",
        *target_kernel_sources(),
    ]
    return commands, sources


def target_kernel_sources():
    sources = []
    sources.extend(
        ROOT / name
        for name in (
            "p9_run_paper.py",
            "p9_target_verify.py",
            "p9_startup_guard.py",
            "p9_target_controller.py",
            "p9_target_loop.py",
            "p9_pmsm_preflight.py",
            "p4_native_pi.py",
            "p7_cycle_plant.py",
            "p7_live_coupling.py",
            "p7_live_slotted.py",
            "p7_live_xfemm.py",
            "p7_local_field_table.py",
            "p7_slotless_model.py",
            "p7_femm_reference.py",
        )
    )
    sources.extend(
        ROOT.parent / name
        for name in (
            "firmware/oeal_current_pi_f32.c",
            "firmware/oeal_current_pi_f32.h",
            "src/oeal/__init__.py",
            "src/oeal/transforms.py",
            "src/oeal/current_control.py",
            "src/oeal/foc.py",
            "src/oeal/models/__init__.py",
            "src/oeal/models/pmsm.py",
        )
    )
    return sources


def multiphysics_experiment(upstream, table, result):
    runner = ROOT / "p9_startup_multiphysics.py"
    verify = ROOT / "p9_multiphysics_verify.py"
    primary, refined = result / "primary", result / "refined"
    args = ["--upstream", upstream, "--table", table]
    commands = [
        [runner, *args, "--output", primary],
        [runner, *args, "--substeps", "2", "--output", refined],
        [
            verify,
            "--table",
            table,
            "--primary",
            primary,
            "--refined",
            refined,
            "--output",
            result / "verification.json",
        ],
    ]
    comparison_args = [*args, "--primary", primary, "--refined", refined]
    sink = ROOT / "p9_regen_sink_trial.py"
    commands.extend(
        (
            [
                runner,
                "--ablation-refinement",
                *comparison_args,
                "--output",
                result / "sensor-refinement",
            ],
            [sink, *comparison_args, "--output", result / "regen-sink"],
        )
    )
    sources = [
        runner,
        verify,
        CATALOG,
        ROOT / "p9_target_startup.py",
        ROOT / "p9_startup_switching.py",
        sink,
        ROOT / "p9_coupled_bridge.py",
        ROOT.parent / "src/oeal/multiphysics.py",
        ROOT / "assets/p9-v53-switched-reference.json",
        *target_kernel_sources(),
    ]
    return commands, sources


def tracking_experiment(upstream, table, result):
    plan = ROOT / "p9_tracking_plan.py"
    run = ROOT / "p9_tracking_experiment.py"
    verify = ROOT / "p9_tracking_verify.py"
    continuation = ROOT / "p9_tracking_continuation.py"
    native_witness = ROOT / "p9_tracking_field_witness.py"
    plan_dir, primary, refined = result / "plan", result / "primary", result / "refined"
    args = ["--table", table, "--upstream", upstream, "--plan", plan_dir]
    paired = [*args, "--primary", primary, "--refined", refined]
    commands = [
        [plan, "--table", table, "--output", plan_dir],
        [run, *args, "--output", primary],
        [run, *args, "--substeps", "2", "--output", refined],
        [verify, *paired, "--output", result / "verification.json"],
        [continuation, *paired, "--output", result / "continuation"],
        [
            native_witness,
            "--table",
            table,
            "--plan",
            plan_dir,
            "--output",
            result / "field-witness",
        ],
    ]
    sources = [
        CATALOG,
        ROOT / "p9_startup_multiphysics.py",
        plan,
        run,
        verify,
        continuation,
        native_witness,
        ROOT / "assets/p9-tracking-field-witness.zip",
        ROOT / "p9_tracking_controller.py",
        ROOT / "assets/p9-tracking-protocol.json",
        ROOT / "p9_coupled_bridge.py",
        ROOT / "p9_target_startup.py",
        ROOT / "p9_startup_switching.py",
        ROOT.parent / "src/oeal/multiphysics.py",
        *target_kernel_sources(),
    ]
    return commands, sources


def hold_experiment(upstream, table, result):
    plan_dir = result / "plan"
    plan_file = plan_dir / "plan.json"
    primary, refined = result / "primary", result / "refined"
    plan = ROOT / "p9_hold_plan.py"
    run = ROOT / "p9_hold_experiment.py"
    verify = ROOT / "p9_hold_verify.py"
    field = ROOT / "p9_hold_field.py"
    transfer = ROOT / "p9_hold_transfer.py"
    shared = ["--table", table, "--plan", plan_file]
    commands = [
        [plan, "--table", table, "--output", plan_dir],
        [run, *shared, "--upstream", upstream, "--output", primary],
        [run, *shared, "--upstream", upstream, "--substeps", "2", "--output", refined],
        [
            verify,
            *shared,
            "--primary",
            primary,
            "--refined",
            refined,
            "--output",
            result / "verification.json",
        ],
    ]
    commands.append([field, "--primary", primary, "--output", result / "field.json"])
    commands.append([transfer, *shared, "--upstream", upstream, "--output", result / "transfer"])
    common = [
        "p9_tracking_field_witness.py",
        "assets/p9-tracking-field-witness.zip",
        "p9_tracking_plan.py",
        "p9_tracking_controller.py",
        "p9_tracking_experiment.py",
        "p9_tracking_continuation.py",
        "p9_tracking_verify.py",
        "assets/p9-tracking-protocol.json",
        "p9_startup_multiphysics.py",
        "p9_coupled_bridge.py",
        "p9_target_startup.py",
        "p9_startup_switching.py",
    ]
    sources = [
        CATALOG,
        plan,
        run,
        verify,
        field,
        transfer,
        ROOT / "assets/p9-hold-transfer.json",
        ROOT / "assets/p9-hold-field.zip",
        ROOT / "assets/p9-hold-protocol.json",
        *(ROOT / name for name in common),
        ROOT.parent / "src/oeal/multiphysics.py",
        *target_kernel_sources(),
    ]
    return commands, sources


def pitch_experiment(upstream, table, result):
    protocol = ROOT / "assets/p9-pitch-protocol.json"
    geometry = table.with_name("SPMSM_001.json")
    authority, runner, verify, native = (
        ROOT / name
        for name in (
            "p9_pitch_authority.py",
            "p9_pitch_experiment.py",
            "p9_pitch_verify.py",
            "p9_pitch_field.py",
        )
    )
    commands = [
        [
            authority,
            "--table",
            table,
            "--geometry",
            geometry,
            "--protocol",
            protocol,
            "--output",
            result / "authority",
        ],
        [runner, "--table", table, "--upstream", upstream, "--output", result],
        [verify, "--table", table, "--results", result],
        [native, "--primary", result / "primary", "--output", result / "field.json"],
    ]
    _, shared = hold_experiment(upstream, table, result)
    sources = [
        *shared,
        authority,
        runner,
        verify,
        native,
        protocol,
        ROOT / "p9_pitch_drive.py",
        ROOT / "p9_sparse_encoder.py",
        ROOT / "p9_pitch_custom.py",
        ROOT / "assets/p9-pitch-field.zip",
    ]
    return commands, sources


def resistance_experiment(upstream, table, result):
    runner = ROOT / "p9_resistance_experiment.py"
    verify = ROOT / "p9_resistance_verify.py"
    field = ROOT / "p9_resistance_field.py"
    convergence = ROOT / "p9_resistance_convergence.py"
    _, shared = pitch_experiment(upstream, table, result)
    sources = [
        *shared,
        convergence,
        runner,
        verify,
        field,
        *(
            ROOT / name
            for name in (
                "p7_bridge.py",
                "p9_deadtime_bridge.py",
                "p9_resistance_commission.py",
                "p9_resistance_waveform.py",
                "p9_resistance_custom.py",
                "assets/p9-resistance-protocol.json",
                "assets/p9-deadtime-compensation.json",
                "assets/p9-resistance-field.zip",
            )
        ),
    ]
    return [
        [runner, "--table", table, "--upstream", upstream, "--output", result],
        [verify, "--table", table, "--results", result],
        [convergence, "--table", table, "--upstream", upstream, "--output", result],
        [field, "--primary", result / "primary", "--output", result / "field.json"],
    ], sources


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paper", help="DOI, official source URL or path to the registered PDF")
    parser.add_argument("--output", required=True, type=Path, help="new result directory")
    parser.add_argument(
        "--upstream",
        type=Path,
        help="motulator source tree for the selected case (bundled with each download)",
    )
    parser.add_argument(
        "--load-sweep",
        action="store_true",
        help="also run 0.5x, 1x and 1.5x rated-load sensitivity cases",
    )
    transfer = parser.add_mutually_exclusive_group()
    transfer.add_argument(
        "--target-spmsm",
        action="store_true",
        help="run the Fig. 4 controller transfer on the SPMSM_001 field plant",
    )
    transfer.add_argument(
        "--target-startup",
        action="store_true",
        help="compare startup current limiting and alignment on the SPMSM_001 field plant",
    )
    transfer.add_argument(
        "--target-multiphysics",
        action="store_true",
        help="run the target field plant with a dynamic DC link, PWM bridge and winding heat flow",
    )
    transfer.add_argument(
        "--target-tracking",
        action="store_true",
        help="screen field torque headroom and score startup tracking on held-out positions",
    )
    transfer.add_argument(
        "--target-hold",
        action="store_true",
        help="screen 250 ms trajectories and test encoder resolution on the coupled drive",
    )
    transfer.add_argument(
        "--target-pitch",
        action="store_true",
        help="run full-pitch starting and 14-bit low-speed feedback on the switched motor",
    )
    transfer.add_argument(
        "--target-resistance",
        action="store_true",
        help="identify winding resistance, resolve gate dead time and score PWM compensation",
    )
    parser.add_argument(
        "--table", type=Path, help="target field-table override; default is inputs/cycle-plant.json"
    )
    args = parser.parse_args(argv)
    cases = json.loads(CATALOG.read_bytes())["cases"]
    try:
        case, origin = identify(args.paper, cases)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    case_id = case["id"]
    if args.load_sweep and case_id != IM:
        parser.error(
            "--load-sweep applies to Fig. 13; Fig. 4 runs its controller cases by default."
        )
    audited = (
        args.target_startup or args.target_multiphysics or args.target_tracking or args.target_hold
    )
    audited = audited or args.target_pitch or args.target_resistance
    target = args.target_spmsm or audited
    if target and case_id != PMSM:
        parser.error("The target SPMSM controller trial is registered for the ECCE 2022 DOI.")
    if args.table and not target:
        parser.error(
            "--table applies to --target-spmsm, --target-startup, "
            "--target-multiphysics, --target-tracking, --target-hold, --target-pitch "
            "or --target-resistance"
        )
    output = args.output.absolute()
    if output.exists() or output.is_symlink():
        parser.error(f"Choose a new output directory: {output}")
    kit_url = case["download"]
    if args.target_resistance:
        kit_url = RESISTANCE_KIT
    elif args.target_pitch:
        kit_url = PITCH_KIT
    elif args.target_hold:
        kit_url = HOLD_KIT
    elif args.target_tracking:
        kit_url = TRACKING_KIT
    elif args.target_multiphysics:
        kit_url = COUPLING_KIT
    elif target:
        kit_url = STARTUP_KIT if args.target_startup else TARGET_KIT
    kit_root = ROOT.parent if target else ROOT
    upstream = (args.upstream or kit_root / "upstream").resolve()
    table = (args.table or kit_root / "inputs/cycle-plant.json").resolve()
    if target and not table.is_file():
        parser.error(f"Missing target field table. Supply --table PATH or prepare {kit_url}")
    if not (upstream / "motulator").is_dir():
        parser.error(
            f"Supply --upstream PATH for motulator {case['upstream_version']} or unpack "
            f"the registered case kit: {kit_url}"
        )
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".p9-", dir=output.parent) as tmp:
        result = Path(tmp) / "results"
        if args.target_resistance:
            commands, inputs = resistance_experiment(upstream, table, result)
        elif args.target_pitch:
            commands, inputs = pitch_experiment(upstream, table, result)
        elif args.target_hold:
            commands, inputs = hold_experiment(upstream, table, result)
        elif args.target_tracking:
            commands, inputs = tracking_experiment(upstream, table, result)
        elif args.target_multiphysics:
            commands, inputs = multiphysics_experiment(upstream, table, result)
        elif args.target_startup:
            commands, inputs = startup_experiment(upstream, table, result)
        elif args.target_spmsm:
            commands, inputs = target_experiment(upstream, table, result)
        else:
            commands, inputs = experiment(case_id, upstream, result)
        for path in inputs:
            if not path.is_file():
                parser.error(f"Missing {path.name} for this case. Unpack {kit_url}")
        input_snapshot = {p: digest(p) for p in [*inputs, table]} if audited else {}
        if args.target_pitch or args.target_resistance:
            geometry = table.with_name("SPMSM_001.json")
            if not geometry.is_file():
                parser.error(f"Missing public geometry beside the field table: {geometry}")
            input_snapshot[geometry] = digest(geometry)
        env = {**os.environ, "MPLBACKEND": "Agg"}
        if target:
            env["PYTHONPATH"] = os.pathsep.join(
                str(p) for p in (kit_root / "src", env.get("PYTHONPATH")) if p
            )
        for command in commands:
            completed = subprocess.run([sys.executable, *command], env=env, check=False)
            if completed.returncode:
                return completed.returncode
        if args.load_sweep:
            from p9_fig13_load_sweep import run

            inputs.append(ROOT / "p9_fig13_load_sweep.py")
            run(
                ROOT / "p9-motulator-fig13.json",
                upstream,
                result / "pilot.json",
                result / "load-sweep",
            )
        files = {
            p.relative_to(result).as_posix(): digest(p)
            for p in sorted(result.rglob("*"))
            if p.is_file()
        }
        if not files:
            raise RuntimeError("Experiment adapter produced no result files")
        if audited:
            required = {"primary/report.json", "refined/report.json", "verification.json"}
            if args.target_startup:
                required.update(("switching/switching.json", "authority.json"))
            elif args.target_multiphysics:
                required.update(("sensor-refinement/report.json", "regen-sink/report.json"))
            elif args.target_resistance:
                required.update(("commissioning/report.json", "quarter/report.json", "field.json"))
            elif args.target_pitch:
                required.update(("authority/report.json", "field.json"))
            elif args.target_hold:
                required.update(
                    (
                        "plan/plan.json",
                        "field.json",
                        "transfer/report.json",
                        "transfer/verification.json",
                    )
                )
            else:
                required.update(
                    ("plan/plan.json", "continuation/report.json", "field-witness/report.json")
                )
            missing = sorted(required.difference(files))
            if missing:
                raise RuntimeError("Missing startup-stage evidence: " + ", ".join(missing))
            if any(digest(path) != original for path, original in input_snapshot.items()):
                raise RuntimeError("Startup source or input changed during this experiment")
        source_root = kit_root if audited else ROOT
        provenance = {
            "schema": "oeal.p9.paper-run.v1",
            "case_id": case_id,
            "paper": origin,
            "doi": case["doi"],
            "figure": case["figure"],
            "load_sweep": args.load_sweep,
            "catalog_sha256": digest(CATALOG),
            "inputs_sha256": {p.relative_to(source_root).as_posix(): digest(p) for p in inputs},
            "artifacts_sha256": files,
        }
        if target:
            field_hash = digest(table)
            experiment_id = "spmsm_target_loop"
            if audited:
                provenance["inputs_sha256"]["inputs/cycle-plant.json"] = field_hash
                primary = json.loads((result / "primary/report.json").read_text())
                if (
                    args.target_multiphysics
                    or args.target_tracking
                    or args.target_hold
                    or args.target_pitch
                    or args.target_resistance
                ):
                    experiment_id = "spmsm_target_multiphysics"
                    if args.target_pitch or args.target_resistance:
                        provenance["inputs_sha256"]["inputs/SPMSM_001.json"] = digest(geometry)
                        experiment_id = (
                            "spmsm_target_resistance"
                            if args.target_resistance
                            else "spmsm_target_pitch"
                        )
                    elif args.target_hold:
                        experiment_id = "spmsm_target_hold"
                    elif args.target_tracking:
                        experiment_id = "spmsm_target_tracking"
                    provenance["upstream_commit"] = primary["upstream_commit"]
                    provenance["upstream_python_tree_sha256"] = primary[
                        "upstream_python_tree_sha256"
                    ]
                else:
                    experiment_id = "spmsm_target_startup"
                    cfg = primary["cases"][0]["controllers"]["target_gain"]["controller_config"]
                    provenance["upstream_python_tree_sha256"] = cfg["source_tree_sha256"]
                    provenance["upstream_commit"] = cfg["upstream_commit"]
            provenance.update(experiment=experiment_id, field_table_sha256=field_hash)
            manifest = kit_root / "SHA256SUMS"
            if manifest.is_file():
                provenance["kit_manifest_sha256"] = digest(manifest)
        (result / "run.json").write_text(
            json.dumps(provenance, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        result.rename(output)
    label = f"Figure {case['figure']}"
    if target:
        label = "SPMSM_001 target startup" if args.target_startup else "SPMSM_001 target loop"
    if args.target_multiphysics:
        label = "SPMSM_001 coupled drive"
    if args.target_tracking:
        label = "SPMSM_001 speed tracking"
    if args.target_hold:
        label = "SPMSM_001 sustained speed tracking"
    if args.target_pitch:
        label = "SPMSM_001 pitch crossing and 14-bit speed feedback"
    if args.target_resistance:
        label = "SPMSM_001 resistance commissioning and inverter dead time"
    print(f"{label} evidence: {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
