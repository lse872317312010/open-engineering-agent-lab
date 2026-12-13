"""Reconstruct signals and engineering decisions from the registered SPICE samples."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import partition
from acquisition import PIN, PLAN, ROOT, check, sha, write_json
from archive import PINS, capture
from bias import diagnose
from characteristics import evaluate
from fixture import LADDER, STEPS, cases
from measure import ALL_TIMES, READOUT, analyze, compare

VERSION = "oeal.hu.fet.review.v1"
SOURCE_FILES = ("measure.py", "characteristics.py", "archive.py", "bias.py", "fet_study.py")


def decisions(landmarks, cells):
    gates = {"backend": True}
    for group in ("static", "dynamic", "timing"):
        selected = [r for r in landmarks["checks"] if r["group"] == group]
        gates[group] = bool(selected) and all(r["passed"] for r in selected)
    gates["direct_agreement"] = landmarks["threshold"]["passed"]
    gates["grid"] = len(cells) == 48 and all(r["grid_ok"] for r in cells)
    gates["independent_commutation"] = False
    # No partial score or explanatory diagnostic can override a missing prerequisite.
    return dict(
        gates=gates, applicable=all(gates.values()), blockers=[k for k, v in gates.items() if not v]
    )


def summary(cells):
    waves = [row[resolution] for row in cells for resolution in ("coarse", "fine")]
    second = [v["second"] for v in waves]
    startup = [v["startup"] for v in waves]
    valid_times = [abs(v) for row in cells for v in row["delta_ns"].values() if v is not None]
    return dict(
        cells=len(cells),
        traces=len(waves),
        rows=sum(w["rows"] for w in waves),
        passed=sum(r["grid_ok"] for r in cells),
        failures=dict(Counter(n for r in cells for n in r["reasons"])),
        max_abs_dt_ns=max(valid_times, default=None),
        max_abs_excess_delta_nj=max(abs(r["delta_excess_nj"]) for r in cells),
        max_kcl_a=max(w["kcl_a"] for w in waves),
        max_command_error_v=max(w["command_error_v"] for w in waves),
        max_area_nj=max(s["area_error_nj"] for s in second),
        max_balance_nj=max(s["max_abs_residual_nj"] for s in second),
        max_boundary_v=max(s["boundary_v"] for s in second),
        startup_waves_missing=sum(bool(s["missing"]) for s in startup),
        second_waves_missing=sum(bool(s["missing"]) for s in second),
        second_waves_recross=sum(s["recrossings"] > 0 for s in second),
        window_warning_cells=sum(
            any(row[k]["second"]["window_warning"] for k in ("coarse", "fine")) for row in cells
        ),
        negative_excess=sum(s["excess_nj"] < 0 for s in second),
        negative_times=sum(s[k] is not None and s[k] < 0 for s in second for k in ALL_TIMES),
    )


def build(base):
    inputs = capture(base)
    results = []
    for c in cases():
        trials = [analyze(c, ps, inputs["r0"][f"{c['key']}_{ps}ps"]) for ps in STEPS]
        results.append(compare(c, *trials))
    (anchor,) = [r for r in results if r["cell"]["anchor"]]
    marks = evaluate(inputs["anchors"], anchor)
    bias = diagnose(inputs["sweep"], marks["threshold"]["direct_v"])
    parts = partition.explain(inputs["partition"], marks["threshold"])
    count = {k: sum(map(len, g.values())) for k, g in inputs.items()}
    result = dict(
        schema=VERSION,
        plan_sha256=PIN,
        readout_sha256=READOUT,
        archives=PINS,
        scripts={s: sha((ROOT / s).read_bytes()) for s in SOURCE_FILES},
        settings=LADDER[0],
        source=PLAN["source"],
        anchor=anchor["cell"]["key"],
        rows=count,
        landmarks=marks,
        partition=parts,
        sweep=bias,
        decision=decisions(marks, results),
        summary=summary(results),
        cases=results,
    )
    return result


def export_csv(path, report):
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = None
        for row in report["cases"]:
            for resolution in ("coarse", "fine"):
                sample = row[resolution]
                for section in ("startup", "second"):
                    state = sample[section]
                    flat = dict(
                        **row["cell"],
                        ps=sample["ps"],
                        cycle=state["index"] + 1,
                        grid_ok=row["grid_ok"],
                        flags="|".join(row["reasons"]),
                        kcl_a=sample["kcl_a"],
                        command_error_v=sample["command_error_v"],
                        actual_a=state["windows"]["on"]["drain_a"],
                        **{k: state[k] for k in ALL_TIMES},
                        **{
                            k: state[k]
                            for k in (
                                "boundary_v",
                                "off_drift_v",
                                "off_gap_v",
                                "window_pp_v",
                                "window_warning",
                                "excess_nj",
                                "steady_nj",
                                "recrossings",
                                "area_error_nj",
                                "max_abs_residual_nj",
                            )
                        },
                        missing="|".join(state["missing"]),
                        p6_scale_nj=row["p6_scale_nj"],
                    )
                    for edge in ("turn_on", "turn_off", "cycle"):
                        flat.update({edge + "_" + k: v for k, v in state[edge].items()})
                    if writer is None:
                        writer = csv.DictWriter(stream, flat.keys(), lineterminator="\n")
                        writer.writeheader()
                    writer.writerow(flat)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=ROOT / "evidence")
    cli.add_argument("--out", type=Path)
    cli.add_argument("--csv", type=Path)
    cli.add_argument("--expect", type=Path)
    cli.add_argument("--require-applicable", action="store_true")
    args = cli.parse_args()
    report = build(args.base)
    if args.out:
        write_json(args.out, report)
    if args.csv:
        export_csv(args.csv, report)
    if args.expect:
        check(
            json.dumps(json.loads(args.expect.read_bytes()), sort_keys=True, allow_nan=False)
            == json.dumps(report, sort_keys=True, allow_nan=False),
            "review differs from current reconstruction",
        )
    print(json.dumps({k: report[k] for k in ("rows", "summary", "decision")}, indent=2))
    if args.require_applicable and not report["decision"]["applicable"]:
        raise SystemExit(2)
