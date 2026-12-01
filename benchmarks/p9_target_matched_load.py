"""Isolate the effect of a +0.019 N m load change at the nominal start angle."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

from p9_target_loop import CONTROLLERS, LOAD_TIME, TS, metrics, prepare, sha, trial

NOMINAL_LOAD, MATCHED_LOAD = 0.042, 0.061
CHECK_TIMES_S = (LOAD_TIME + TS, 0.015)


def load_trace(path):
    with path.open() as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def sample_delta(a, b):
    fields = ("speed_rad_s", "id_a", "iq_a", "torque_nm")
    change = {}
    for k in fields:
        change[k] = float(b[k]) - float(a[k])
    change["peak_phase_a"] = max(abs(float(b["i_" + p + "_a"])) for p in "abc") - max(
        abs(float(a["i_" + p + "_a"])) for p in "abc"
    )
    return change


def compare(nominal, matched):
    until = round(LOAD_TIME / TS)
    if min(len(nominal), len(matched)) <= until + 1:
        raise ValueError("load response needs an accepted post-load endpoint")
    if nominal[: until + 1] != matched[: until + 1]:
        raise ValueError("nominal and changed-load traces differ before load onset")
    if float(nominal[until + 1]["load_nm"]) != NOMINAL_LOAD or (
        float(matched[until + 1]["load_nm"]) != MATCHED_LOAD
    ):
        raise ValueError("incorrect matched-pair load transition")
    n = min(len(nominal), len(matched)) - 1
    at = {}
    for t in CHECK_TIMES_S:
        ix = round(t / TS)
        if ix <= n:
            at[f"{t * 1000:.2f}"] = sample_delta(nominal[ix], matched[ix])
    return dict(
        identical_unloaded_rows=until + 1,
        identical_through_ms=until * TS * 1000,
        common_steps=n,
        common_ms=n * TS * 1000,
        matched_minus_nominal_at_ms=at,
    )


def score_cutoff(rows, steps):
    return metrics([{k: float(v) for k, v in row.items() if v != ""} for row in rows[: steps + 1]])


def run(table_path, upstream, primary, output):
    source = json.loads((primary / "report.json").read_text())
    if source["schema"] != "oeal.p9.target-loop.v1" or source["integration_substeps"] != 1:
        raise ValueError("supply the primary one-substep target-loop results")
    (ref,) = [c for c in source["cases"] if c["key"] == "nominal"]
    if (ref["angle_deg"], ref["load_nm"], ref["direction"]) != (0.0, NOMINAL_LOAD, 1):
        raise ValueError("nominal reference has unexpected initial angle, load, or direction")
    table, core, tuned = prepare(table_path, output)
    changes = {}
    for key in CONTROLLERS:
        nominal = ref["controllers"][key]
        npath = primary / nominal["trace_path"]
        if sha(npath) != nominal["trace_sha256"]:
            raise ValueError("nominal reference trace SHA mismatch")
        _, record = trial(
            table, upstream, core, tuned, "matched", 0.0, MATCHED_LOAD, 1, key, 1, output
        )
        if nominal["controller_config"] != record["controller_config"]:
            raise ValueError("matched comparison requires identical controller configuration")
        original, matched = load_trace(npath), load_trace(output / record["trace_path"])
        stats = compare(original, matched)
        n = stats["common_steps"]

        # Includes the TSV header and the common zero-time row as well as 150 intervals.
        n_lines = stats["identical_unloaded_rows"] + 1
        n_bytes = b"".join(npath.read_bytes().splitlines(keepends=True)[:n_lines])
        m_bytes = b"".join(
            (output / record["trace_path"]).read_bytes().splitlines(keepends=True)[:n_lines]
        )
        if n_bytes != m_bytes:
            raise ValueError("pre-load trace bytes differ")
        stats.update(
            identical_prefix_sha256=hashlib.sha256(n_bytes).hexdigest(),
            nominal_common_metrics=score_cutoff(original, n),
            matched_common_metrics=score_cutoff(matched, n),
            nominal_stop_ms=nominal["stop_ms"],
            matched_stop_ms=record["stop_ms"],
            nominal_status=nominal["status"],
            matched_status=record["status"],
            nominal_trace_sha256=nominal["trace_sha256"],
            matched_trace_path=record["trace_path"],
            matched_trace_sha256=record["trace_sha256"],
            matched_event=record["event"],
        )
        changes[key] = stats
    report = dict(
        schema="oeal.p9.matched-load.v1",
        design="post_hoc_single_factor",
        prescribed_input_change="positive load magnitude",
        angle_deg=0.0,
        nominal_load_nm=NOMINAL_LOAD,
        matched_load_nm=MATCHED_LOAD,
        load_step_ms=LOAD_TIME * 1000,
        primary_report_sha256=sha(primary / "report.json"),
        controllers=changes,
    )
    (output / "matched.json").write_text(json.dumps(report, allow_nan=False, indent=2) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("table", "upstream", "primary", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    run(args.table, args.upstream, args.primary, args.output)
