"""Apply the frozen speed and 20-bit control configuration to two unused mechanical sectors."""

import argparse
import json
from pathlib import Path

from p9_hold_experiment import study_runs
from p9_hold_plan import path_evidence
from p9_hold_verify import audit
from p9_target_verify import field_reader
from p9_tracking_plan import digest, torque_curves

SPEC = Path(__file__).with_name("assets") / "p9-hold-transfer.json"


def run(table, upstream, plan, output, workers=3):
    spec = json.loads(SPEC.read_bytes())
    selected = json.loads(plan.read_bytes())["selected_speed_rad_s"]
    if selected != spec["frozen_speed_rad_s"]:
        raise ValueError("the transfer block requires the frozen speed selection")
    output.mkdir(parents=True, exist_ok=True)
    zero, field = field_reader(table)
    curves, _ = torque_curves(field)
    screens = []
    for case in spec["cases"]:
        # All four predeclared trials are executed, regardless of their individual screen scores.
        metrics, _ = path_evidence(case, selected, field, zero, curves)
        screens.append({"case": case["key"], **metrics})
    primary, refined = output / "primary", output / "refined"
    for i, group in enumerate((primary, refined), 1):
        study_runs(table, upstream, group, plan, i, workers, transfer=spec)
    verification = audit(table, plan, primary, refined, transfer=spec)
    (output / "verification.json").write_text(
        json.dumps(verification, allow_nan=False, indent=2) + "\n"
    )
    report = dict(
        schema="oeal.p9.hold-transfer-report.v1",
        spec=spec,
        spec_sha256=digest(SPEC),
        plan_sha256=digest(plan),
        screens=screens,
        verification_sha256=digest(output / "verification.json"),
    )
    (output / "report.json").write_text(json.dumps(report, allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for k in ("table", "upstream", "plan", "output"):
        cli.add_argument("--" + k, type=Path, required=True)
    args = cli.parse_args()
    run(args.table, args.upstream, args.plan, args.output)
