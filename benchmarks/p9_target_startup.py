"""Probe current limiting and open-loop alignment on the registered target FE experiment."""

import argparse
import hashlib
import json
from pathlib import Path

from p9_target_controller import candidate
from p9_target_loop import (
    BUS,
    CASES,
    END,
    IREF,
    LD,
    LOAD_TIME,
    LQ,
    PM,
    RAMP,
    TABLE_SHA,
    TRIP,
    TS,
    P,
    R,
    metrics,
    prepare,
    trial,
)

CASES_STARTUP = (*CASES, ("blind_positive", 4.65, 0.053, 1), ("blind_negative", -4.65, -0.053, -1))
ARMS = ("native_foc", "target_gain", "guard_only", "alignment_only", "alignment_guard")
TREATMENTS = {
    "guard_only": ("direct", True),
    "alignment_only": ("align", False),
    "alignment_guard": ("align", True),
}
POLICY_FIELDS = (
    "guard_active",
    "guard_limit_a",
    "predicted_pending_current_a",
    "predicted_raw_current_a",
    "predicted_issued_current_a",
    "guard_infeasible",
    "startup_blend",
    "align_iref_a",
    "v_vhz_alpha_v",
    "v_vhz_beta_v",
    "v_candidate_alpha_v",
    "v_candidate_beta_v",
    "v_issued_alpha_v",
    "v_issued_beta_v",
    "disturbance_alpha_v",
    "disturbance_beta_v",
    "internal_speed_ref_rad_s",
)
ORIGINAL = Path(__file__).with_name("p9-startup-v52-traces.json")
TAIL_S, SPEED_TOLERANCE = 0.005, 0.2


def tracking(rows, status):
    last = rows[-1]
    error = last["speed_rad_s"] - last["speed_ref_rad_s"]
    complete = status == "completed" and len(rows) - 1 == round(END / TS)
    window = rows[-round(TAIL_S / TS) :] if complete else []
    peak = max((abs(r["speed_rad_s"] - r["speed_ref_rad_s"]) for r in window), default=None)
    return dict(
        status=("within_band" if peak <= SPEED_TOLERANCE else "outside_band")
        if complete
        else "censored",
        tail_samples=len(window),
        tail_peak_error_rad_s=peak,
        terminal_signed_error_rad_s=error,
    )


def policy_metrics(rows, extra, event):
    steps = rows[1:]
    if not extra:
        return dict(
            guard_active_ticks=0,
            guard_executed_ticks=0,
            guard_infeasible_ticks=0,
            guard_active_fraction=0.0,
            alignment_ticks=0,
            blend_ticks=0,
            completed_steps=len(steps),
            pending_at_stop=False,
        )

    def active(r):
        return bool(r["guard_active"])

    def infeasible(r):
        return bool(r["guard_infeasible"])

    count = sum(map(active, steps))
    # Row k+1 records the command sampled at k; interval k executes command from k-1.
    # In a failed field solve the unfinished interval is excluded from this accounting.
    return dict(
        guard_active_ticks=count,
        guard_executed_ticks=sum(map(active, steps[:-1])),
        guard_infeasible_ticks=sum(map(infeasible, steps)),
        guard_active_fraction=count / len(steps) if steps else None,
        alignment_ticks=sum(r["startup_blend"] == 0.0 for r in steps),
        blend_ticks=sum(0.0 < r["startup_blend"] < 1.0 for r in steps),
        completed_steps=len(steps),
        pending_at_stop=active(steps[-1]) if steps else False,
        rejected_interval_guard_active=bool(event["controller_diagnostics"]["guard_active"])
        if event is not None and "controller_diagnostics" in event
        else None,
    )


def build(arm, upstream):
    args = dict(
        ts_s=TS, resistance_ohm=R, ld_h=LD, lq_h=LQ, pm_wb=PM, pole_pairs=P, current_limit_a=IREF
    )
    if arm == "native_foc":
        return None
    if arm == "target_gain":
        return candidate(upstream, **args, gain_policy="target_formula")
    from p9_startup_guard import guarded_candidate

    startup, guard = TREATMENTS[arm]
    return guarded_candidate(upstream, **args, startup=startup, guard_enabled=guard)


def run(table_path, upstream, output, substeps=1):
    if substeps not in (1, 2):
        raise ValueError("use one or two fixed plant substeps per sample")
    old = json.loads(ORIGINAL.read_text())
    original = old["reports"][str(substeps)]
    table, core, tuned = prepare(table_path, output)
    cases = []
    for key, angle, load, sign in CASES_STARTUP:
        traces, records = {}, {}
        for arm in ARMS:
            policy = build(arm, upstream)
            extra = POLICY_FIELDS if arm in TREATMENTS else ()
            rows, record = trial(
                table,
                upstream,
                core,
                tuned,
                key,
                angle,
                load,
                sign,
                arm,
                substeps,
                output,
                controller_instance=policy,
                diagnostic_fields=extra,
            )
            traces[arm] = rows
            record["tracking"] = tracking(rows, record["status"])
            record["policy_metrics"] = policy_metrics(rows, extra, record["event"])
            before = original["traces"].get(key, {}).get(arm)
            if before:
                record["v52_trace"] = dict(
                    sha256=before, byte_identical=before == record["trace_sha256"]
                )
            records[arm] = record
        common = min(r["completed_steps"] for r in records.values())
        for arm, r in records.items():
            r["common_metrics"] = metrics(traces[arm][: common + 1])
        cases.append(
            dict(
                key=key,
                angle_deg=angle,
                load_nm=load,
                direction=sign,
                blind=key.startswith("blind_"),
                common_steps=common,
                common_ms=common * TS * 1000,
                controllers=records,
            )
        )
    groups = {}
    for arm in ARMS:
        groups[arm] = {}
        for group, selected in (("original", cases[:3]), ("new_blind", cases[3:])):
            rec = [c["controllers"][arm] for c in selected]
            groups[arm][group] = dict(
                total=len(rec),
                completed=sum(r["status"] == "completed" for r in rec),
                tracking_within_band=sum(r["tracking"]["status"] == "within_band" for r in rec),
            )
    checks = [
        r["v52_trace"]["byte_identical"]
        for c in cases
        for r in c["controllers"].values()
        if "v52_trace" in r
    ]
    report = dict(
        schema="oeal.p9.target-startup.v1",
        cases=cases,
        counts=groups,
        prior_release_commit=old["prior_commit"],
        v52_reference_sha256=original["v52_report_sha256"],
        legacy_identical=sum(checks),
        legacy_compared=len(checks),
        source_doi="10.1109/ECCE50734.2022.9947858",
        cycle_table_sha256=TABLE_SHA,
        horizon_ms=END * 1000,
        sample_s=TS,
        integration_substeps=substeps,
        ramp_end_ms=1000 * RAMP,
        load_step_ms=1000 * LOAD_TIME,
        absolute_clock=True,
        phase_trip_a=TRIP,
        current_reference_limit_a=IREF,
        stiff_dc_bus_v=BUS,
        dose_angle_deg=[c[1] for c in CASES_STARTUP],
        tracking_tail_ms=TAIL_S * 1000,
        tracking_band_rad_s=SPEED_TOLERANCE,
        legacy_trace_manifest_sha256=hashlib.sha256(ORIGINAL.read_bytes()).hexdigest(),
    )
    (output / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("table", "upstream", "output"):
        parser.add_argument("--" + key, required=True, type=Path)
    parser.add_argument("--substeps", default=1, type=int, choices=(1, 2))
    args = parser.parse_args()
    run(args.table, args.upstream, args.output, args.substeps)
