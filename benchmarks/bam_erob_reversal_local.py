# ruff: noqa: E501
"""BAM local-reset replay on actual measured reversal windows; retrospective only."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from benchmarks import bam_erob_momentum_holdout as holdout
from benchmarks import frontier_bam_erob as source

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/frontier_bam_erob.py": "5b6bab83f225c92962903c2b8fab3b25b0c51c4ba3c541e98e0337700866f567",
    "benchmarks/bam_erob_momentum_holdout.py": "5065da7606727bdb8e5930afe95a21250eb84b896a1b94948f59581763bbfc22",
    "src/oeal/algorithm_model.py": "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
MIN = 0.1
STABLE = 10
MARGIN = 50
GAP = 100
DT = source.DT
BRANCHES = (
    ("M1_measured", 1, "measured"),
    ("M6_measured", 6, "measured"),
    ("M6_wrong_demand", 6, "demand"),
    ("M6_zero_friction", 6, "zero"),
    ("M6_literal_quadratic", 6, "literal"),
)


@dataclass(frozen=True)
class Window:
    log: int
    group: str
    start: int
    stop: int  # inclusive sample
    old_sign: int
    crossing: int | None
    control_for: int | None = None


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def sign(x):
    return (x > 0) - (x < 0)


def threshold_sign(v):
    if not np.isfinite(v).all():
        raise ValueError("nonfinite speed")
    return np.where(v >= MIN, 1, np.where(v <= -MIN, -1, 0))


def stable_runs(v):
    s = threshold_sign(v)
    result = []
    start = 0
    for j in range(1, len(s) + 1):
        if j == len(s) or s[j] != s[start]:
            if s[start] != 0 and j - start >= STABLE:
                result.append((start, j, int(s[start])))
            start = j
    return result


def events(log_number, group, block):
    if (
        block.ndim != 2
        or block.shape[1] != 7
        or len(block) < 2 * MARGIN + STABLE
        or not np.isfinite(block).all()
    ):
        raise ValueError("invalid finite source block")
    if not np.all(np.isin(block[:, 5], [0, 1])):
        raise ValueError("invalid source enable flag")
    s = threshold_sign(block[:, 1])
    runs = stable_runs(block[:, 1])
    selected = []
    count = Counter()
    last = -1
    for (a0, b0, s0), (a1, _b1, s1) in zip(runs[:-1], runs[1:], strict=True):
        if s1 == s0:
            count["same_sign_stable_neighbor"] += 1
            continue
        if a1 - b0 > GAP:
            count["long_between_runs"] += 1
            continue
        if b0 < MARGIN or a1 + MARGIN >= len(s):
            count["boundary_margin"] += 1
            continue
        lo, hi = b0 - MARGIN, a1 + MARGIN
        if lo <= last:
            count["overlap_with_accepted"] += 1
            continue
        if not np.all(block[lo : hi + 1, 5] == 1):
            count["disabled"] += 1
            continue
        if a0 > lo or s[lo] != s0 or not np.all(s[lo:b0] == s0):
            count["ambiguous_pre_event_old_sign"] += 1
            continue
        w = Window(log_number, group, lo, hi, s0, a1)
        if first_opposite(block[lo : hi + 1, 1], s0) != a1 - lo:
            count["ambiguous_crossing"] += 1
            continue
        selected.append(w)
        last = hi
    count["accepted"] = len(selected)
    return selected, count


def first_opposite(v, old_sign):
    if old_sign not in (-1, 1):
        raise ValueError("explicit old direction required")
    for a, _b, s in stable_runs(v):
        if s == -old_sign:
            return a
    return None


def final_direction(v, old_sign):
    if len(v) < STABLE:
        return "unsettled"
    s = threshold_sign(v[-STABLE:])
    if np.all(s == -old_sign):
        return "opposite_stable"
    if np.all(s == old_sign):
        return "old_stable"
    return "unsettled"


def match_controls(log_number, block, windows):
    s = threshold_sign(block[:, 1])
    occupied = np.zeros(len(s), dtype=bool)
    for w in windows:
        if w.log != log_number or np.any(occupied[w.start : w.stop + 1]):
            raise ValueError("event window identity/overlap differs")
        occupied[w.start : w.stop + 1] = True
    out = []
    gaps = []
    for index, w in enumerate(windows):
        length = w.stop - w.start + 1
        valid = (s == w.old_sign) & (block[:, 5] == 1) & ~occupied
        bad = np.concatenate(([0], np.cumsum(~valid, dtype=int)))
        starts = np.flatnonzero((bad[length:] - bad[:-length]) == 0)
        # Exact same log, duration, old direction and enable; no overlap with
        # any measured reversal window or earlier matched control.
        original = block[w.start, 1]
        tolerance = max(MIN, 0.20 * abs(original))
        starts = [int(i) for i in starts if abs(block[i, 1] - original) <= tolerance]
        if not starts:
            continue
        start = min(starts, key=lambda i: (abs(block[i, 1] - original), abs(i - w.start), i))
        stop = start + length - 1
        if (
            np.any(occupied[start : stop + 1])
            or first_opposite(block[start : stop + 1, 1], w.old_sign) is not None
        ):
            raise RuntimeError("matched non-reversal support differs")
        occupied[start : stop + 1] = True
        out.append(Window(log_number, w.group, start, stop, w.old_sign, None, index))
        gaps.append(abs(float(block[start, 1] - original)))
    return out, gaps


def budget_reference(p, m, tm, te, v, literal=False):
    # Scalar independent translation of the same source friction-budget branch.
    s = math.exp(-((abs(v) / p["dtheta_stribeck"]) ** p["alpha"])) if m == 6 else 0.0
    f = p["friction_base"] + p["friction_viscous"] * abs(v)
    if m == 1:
        return f
    if m != 6:
        raise ValueError("reviewed M1/M6 only")
    f += s * p["friction_stribeck"]
    f += abs(p["load_friction_motor"] * tm - p["load_friction_external"] * te)
    f += s * abs(p["load_friction_motor_stribeck"] * tm - p["load_friction_external_stribeck"] * te)
    if literal or sign(tm) != sign(te):
        if abs(tm) > abs(te):
            f += s * p["load_friction_external_quad"] * te * te
        elif abs(tm) < abs(te):
            f += s * p["load_friction_motor_quad"] * tm * tm
    return f


def step(q, v, u, mass, p, m, mode, compiler=None):
    if (
        m not in (1, 6)
        or mode not in ("measured", "demand", "zero", "literal")
        or not all(math.isfinite(x) for x in (q, v, u, mass))
    ):
        raise ValueError("invalid reviewed event state/mode")
    J = (mass + 1.3 / 3) * 0.5**2 + p["armature"]
    if J <= 0:
        raise ValueError("nonpositive inertia")
    kt = p["kt"]
    tm_raw = kt * u
    # Paper-era defaults, not actual recovered bus voltage/resistance.
    lo = -kt * 48 / source.R_DEFAULT - kt * kt * v / source.R_DEFAULT
    hi = kt * 48 / source.R_DEFAULT - kt * kt * v / source.R_DEFAULT
    tm = min(max(tm_raw, lo), hi)
    te = -(mass + 1.3 / 2) * 9.80665 * 0.5 * math.sin(q)
    literal = mode == "literal"
    f = (
        0.0
        if mode == "zero"
        else float(source.friction_budget(p, m, tm, te, v, literal_quadratic=literal))
    )
    fref = 0.0 if mode == "zero" else budget_reference(p, m, tm, te, v, literal)
    if f < 0 or abs(f - fref) > 1e-9:
        raise RuntimeError("independent friction budget disagrees")
    stop = J * v / DT + tm + te
    tf = -sign(stop) * min(abs(stop), f)
    tfref = min(max(-stop, -fref), fref)
    acc = (tm + te + tf) / J
    vn = v + acc * DT
    qn = q + vn * DT + 0.5 * acc * DT * DT
    freen = v + (tm + te) * DT / J
    vnref = freen + tfref * DT / J
    qref = q + v * DT + 1.5 * ((tm + te + tfref) / J) * DT * DT
    independent = max(abs(vn - vnref), abs(qn - qref), abs(tf - tfref))
    if independent > 1e-9 or abs(vn) - abs(freen) > 1e-9:
        raise RuntimeError("independent stopping torque or kinematics differs")
    compiler_speed = compiler_position = compiler_acceleration = 0.0
    if compiler is not None:
        out = compiler.step(dict(tm=tm, te=te, tf=tf, j=J, q=q, v=v), compiler.initial_state)[
            "outputs"
        ]
        compiler_speed = abs(out["vn"] - vn)
        compiler_position = abs(out["qc"] - qn)
        compiler_acceleration = abs(out["acc"] - acc)
        if max(compiler_speed, compiler_position, compiler_acceleration) > 1e-9:
            raise RuntimeError("existing OEAL kinematics compiler differs")
    return (
        qn,
        vn,
        dict(
            budget_error_Nm=abs(f - fref),
            stop_torque_error_Nm=abs(tf - tfref),
            scalar_speed_error_rad_s=abs(vn - vnref),
            scalar_position_error_rad=abs(qn - qref),
            compiler_speed_error_rad_s=compiler_speed,
            compiler_position_error_rad=compiler_position,
            compiler_acceleration_error_rad_s2=compiler_acceleration,
            voltage_limited=tm != tm_raw,
            instantaneous_positive_friction_power=tf * v > 0,
            free_speed_excess_rad_s=max(0.0, abs(vn) - abs(freen)),
        ),
    )


def replay(block, w, mass, p, m, mode, compiler):
    data = block[w.start : w.stop + 1]
    if not np.all(data[:, 5] == 1) or int(threshold_sign(data[:1, 1])[0]) != w.old_sign:
        raise ValueError("event replay enable or starting direction differs")
    q, v = map(float, data[0, :2])
    predicted_q = [q]
    predicted_v = [v]
    stats = Counter()
    err = Counter()
    stopped = None
    for k in range(len(data) - 1):
        # ZOH interpolated author feedback current at source logged index k.
        # Deliberately wrong demand-as-current in its negative comparator.
        u = float(data[k, 4 if mode == "demand" else 3])
        probe = k % 8 == 0 or k == len(data) - 2
        q, v, n = step(q, v, u, mass, p, m, mode, compiler if probe else None)
        stats["ticks"] += 1
        stats["compiler_probes"] += int(probe)
        stats["voltage_limited"] += int(n["voltage_limited"])
        stats["positive_friction_power"] += int(n["instantaneous_positive_friction_power"])
        for key in (
            "budget_error_Nm",
            "stop_torque_error_Nm",
            "scalar_speed_error_rad_s",
            "scalar_position_error_rad",
            "compiler_speed_error_rad_s",
            "compiler_position_error_rad",
            "compiler_acceleration_error_rad_s2",
            "free_speed_excess_rad_s",
        ):
            err[key] = max(err[key], n[key])
        if not math.isfinite(q) or not math.isfinite(v) or abs(v) >= 100:
            stopped = "source_velocity_bound"
            break
        predicted_q.append(q)
        predicted_v.append(v)
    if stopped:
        return dict(status=stopped, stats=dict(stats), errors=dict(err))
    v = np.asarray(predicted_v)
    q = np.asarray(predicted_q)
    observed = first_opposite(data[:, 1], w.old_sign)
    predicted = first_opposite(v, w.old_sign)
    if observed != (None if w.crossing is None else w.crossing - w.start):
        raise RuntimeError("measured crossing support changed")
    # Initial conditions exactly measured, so exclude the trivial zero-error first sample.
    qe = np.abs(q[1:] - data[1:, 0])
    ve = np.abs(v[1:] - data[1:, 1])
    delay_ms = None if observed is None or predicted is None else (predicted - observed)
    return dict(
        status="complete",
        stats=dict(stats),
        errors=dict(err),
        predicted_crossing=predicted is not None,
        end_direction=final_direction(v, w.old_sign),
        measured_end_direction=final_direction(data[:, 1], w.old_sign),
        delay_ms=delay_ms,
        error_count=len(qe),
        angle_sum=float(np.sum(qe)),
        speed_sum=float(np.sum(ve)),
    )


def summarize(rows, control=False):
    complete = [r for r in rows if r["status"] == "complete"]
    status = Counter(r["status"] for r in rows)
    stats = Counter()
    errors = Counter()
    for r in rows:
        stats.update(r["stats"])
        for key, v in r["errors"].items():
            errors[key] = max(errors[key], v)
    count = sum(r["error_count"] for r in complete)
    out = dict(
        attempted=len(rows),
        completed=len(complete),
        status=dict(sorted(status.items())),
        stats=dict(stats),
        max_independent_errors=dict(errors),
        error_samples=count,
        sample_weighted_angle_MAE_rad=math.fsum(r["angle_sum"] for r in complete) / count
        if count
        else None,
        sample_weighted_speed_MAE_rad_s=math.fsum(r["speed_sum"] for r in complete) / count
        if count
        else None,
        equal_window_angle_MAE_rad=math.fsum(r["angle_sum"] / r["error_count"] for r in complete)
        / len(complete)
        if complete
        else None,
        equal_window_speed_MAE_rad_s=math.fsum(r["speed_sum"] / r["error_count"] for r in complete)
        / len(complete)
        if complete
        else None,
        final_direction=dict(sorted(Counter(r["end_direction"] for r in complete).items())),
        measured_final_direction=dict(
            sorted(Counter(r["measured_end_direction"] for r in complete).items())
        ),
    )
    hits = sum(r["predicted_crossing"] for r in complete)
    if control:
        out.update(
            false_opposite_stable_event=hits,
            not_false_event=len(complete) - hits,
            false_event_fraction=hits / len(complete) if complete else None,
        )
        return out
    delays = [r["delay_ms"] for r in complete if r["delay_ms"] is not None]
    out.update(
        predicted_opposite_stable_event=hits,
        missing_opposite_stable_event=len(complete) - hits,
        delay_comparable=len(delays),
        timely_within_10ms=sum(abs(v) <= 10 for v in delays),
        delay_early_count=sum(v < 0 for v in delays),
        delay_late_count=sum(v > 0 for v in delays),
        delay_mean_ms=math.fsum(delays) / len(delays) if delays else None,
        delay_MAE_ms=math.fsum(abs(v) for v in delays) / len(delays) if delays else None,
        delay_min_ms=min(delays) if delays else None,
        delay_max_ms=max(delays) if delays else None,
    )
    return out


def paired_comparison(a, b, control=False):
    if len(a) != len(b):
        raise ValueError("paired window membership differs")
    pairs = [(x, y) for x, y in zip(a, b, strict=True) if x["status"] == y["status"] == "complete"]
    common_hit = [
        (x["delay_ms"], y["delay_ms"])
        for x, y in pairs
        if x["delay_ms"] is not None and y["delay_ms"] is not None
    ]

    def improvement(key):
        values = [(x[key] / x["error_count"], y[key] / y["error_count"]) for x, y in pairs]
        return dict(
            b_lower=sum(v < u for u, v in values),
            b_higher=sum(v > u for u, v in values),
            equal=sum(u == v for u, v in values),
            a_MAE=math.fsum(u for u, _ in values) / len(values) if values else None,
            b_MAE=math.fsum(v for _, v in values) / len(values) if values else None,
        )

    out = dict(
        common_completed=len(pairs),
        angle_MAE_rad=improvement("angle_sum"),
        speed_MAE_rad_s=improvement("speed_sum"),
    )
    if not control:
        out.update(
            common_hits=len(common_hit),
            only_a_hit=sum(
                x["predicted_crossing"] and not y["predicted_crossing"] for x, y in pairs
            ),
            only_b_hit=sum(
                y["predicted_crossing"] and not x["predicted_crossing"] for x, y in pairs
            ),
            neither_hit=sum(
                not x["predicted_crossing"] and not y["predicted_crossing"] for x, y in pairs
            ),
            a_common_hit_delay_MAE_ms=math.fsum(abs(x) for x, _ in common_hit) / len(common_hit)
            if common_hit
            else None,
            b_common_hit_delay_MAE_ms=math.fsum(abs(y) for _, y in common_hit) / len(common_hit)
            if common_hit
            else None,
            b_lower_abs_delay=sum(abs(y) < abs(x) for x, y in common_hit),
            b_higher_abs_delay=sum(abs(y) > abs(x) for x, y in common_hit),
            equal_abs_delay=sum(abs(y) == abs(x) for x, y in common_hit),
        )
    return out


def run(root):
    for name, digest in PINS.items():
        p = ROOT / name
        if p.resolve() != p or sha(p.read_bytes()) != digest:
            raise ValueError("reviewed BAM native/compiler dependency differs")
    raw = source.source_bytes(Path(root).absolute())
    logs = source.parse_logs(raw["erob80_100.tgz"])
    groups = holdout.split(logs)
    group_for = {r[0]: key for key, rows in groups.items() for r in rows}
    inventory = {key: Counter() for key in groups}
    logs_with_events = Counter()
    selected = []
    controls = []
    matches = []
    event_count = 0
    for j, (name, _mass, _kp, _tr, block) in enumerate(logs):
        group = group_for[name]
        windows, counts = events(j, group, block)
        inventory[group].update(counts)
        logs_with_events[group] += int(bool(windows))
        if group == "train":
            continue
        selected.extend(windows)
        control, gaps = match_controls(j, block, windows)
        controls.extend(control)
        matches.extend(gaps)
        event_count += int(bool(windows))
    total = sum((c for c in inventory.values()), Counter())
    held = sum((c for k, c in inventory.items() if k != "train"), Counter())
    if (total["accepted"], total["disabled"], held["accepted"], held["disabled"], event_count) != (
        180,
        19,
        66,
        5,
        8,
    ):
        raise ValueError("reviewed all/held reversal inventory differs")
    if total["ambiguous_crossing"] or total["ambiguous_pre_event_old_sign"]:
        raise ValueError("ambiguous measured reversal anchor; no admission")

    # Exact source and event identity without disclosing filenames, timestamps or raw arrays.
    def identity(ws):
        return sha(
            json.dumps([w.__dict__ for w in ws], sort_keys=True, separators=(",", ":")).encode()
        )

    params = source.parameters(raw)
    compiler = source.compile_kinematics()
    results = {}
    per_window = {}
    for label, m, mode in BRANCHES:
        per_kind = {}
        per_window[label] = {}
        for kind, windows in (("reversal", selected), ("matched_control", controls)):
            rows = []
            for w in windows:
                _, mass, _, _, data = logs[w.log]
                rows.append((w.group, replay(data, w, mass, params[m - 1], m, mode, compiler)))
            per_window[label][kind] = [r for _, r in rows]
            per_kind[kind] = summarize(per_window[label][kind], kind == "matched_control")
            per_kind[kind]["by_heldout_group"] = {
                g: summarize([r for key, r in rows if key == g], kind == "matched_control")
                for g in ("mass_only", "gain_only", "both")
            }
        results[label] = per_kind
    comparisons = {}
    for a, b in (
        ("M1_measured", "M6_measured"),
        ("M6_measured", "M6_wrong_demand"),
        ("M6_measured", "M6_literal_quadratic"),
        ("M6_measured", "M6_zero_friction"),
    ):
        comparisons[f"{a}_vs_{b}"] = {
            k: paired_comparison(per_window[a][k], per_window[b][k], k == "matched_control")
            for k in ("reversal", "matched_control")
        }
    return dict(
        schema="oeal-bam-reversal-local-reset/1",
        doi=source.DOI,
        author_commit=source.COMMIT,
        manuscript_sha256=source.PINS["manuscript.pdf"][1],
        measured_archive_sha256=source.PINS["erob80_100.tgz"][1],
        author_M1_sha256=source.PINS["m1.json"][1],
        author_M6_sha256=source.PINS["m6.json"][1],
        source_kind="author arXiv v1 manuscript, not VOR",
        source_data_rights="separate archive license unconfirmed; private operator-local research only",
        code_sha256=sha(Path(__file__).read_bytes()),
        core_sha256=PINS,
        source_logs=60,
        source_samples=360060,
        source_period_s=DT,
        source_split_logs={k: len(v) for k, v in groups.items()},
        all_log_inventory=dict(total),
        all_log_event_logs=sum(logs_with_events.values()),
        group_inventory={k: dict(v) for k, v in inventory.items()},
        group_event_logs=dict(logs_with_events),
        heldout_inventory=dict(held),
        heldout_event_logs=event_count,
        thresholds=dict(
            speed_abs_rad_s=MIN,
            min_consecutive_samples=STABLE,
            max_inter_run_gap_samples=GAP,
            pre_post_margin_samples=MARGIN,
            timely_ms=10,
        ),
        matched_control_policy="greedy per log chronological, exact length/old direction/enable; disjoint from every event and other controls; nearest initial speed within max(.1rad/s,20% of event anchor), then nearest time, then earliest",
        matched_control_windows=len(controls),
        unmatched_event_windows=len(selected) - len(controls),
        matched_control_anchor_abs_speed_gap_max_rad_s=max(matches) if matches else None,
        matched_control_anchor_abs_speed_gap_mean_rad_s=math.fsum(matches) / len(matches)
        if matches
        else None,
        event_selection_sha256=identity(selected),
        control_selection_sha256=identity(controls),
        replay_policy="local reset actual initial q/v only; retrospective author-interpolated measured-current feedback held at logged k, no actual acquisition epoch reconstructed; demand-as-current explicitly wrong negative; 48V/R2 source code defaults, actual bus/resistance unknown; code new-velocity position epoch; fixed author parameter files no fit",
        metrics_policy="stable opposite threshold run >=10 consecutive samples; crossing time at first qualifying sample on nominal 1ms grid; misses and stopped retained, terminal old/opposite/unsettled reported; local MAE excludes initial reset sample; delay stats conditional on hit; controls false opposite stable event count; no deployment prediction",
        results=results,
        paired_common_support_comparisons=comparisons,
        author_original_fit_membership_known=False,
        actual_torque_measured=False,
        scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-root", required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--out", type=Path)
    g.add_argument("--verify-only", type=Path)
    a = p.parse_args()
    raw = (
        json.dumps(run(a.source_root), sort_keys=True, indent=2, allow_nan=False) + "\n"
    ).encode()
    if a.out:
        with a.out.open("xb") as f:
            f.write(raw)
    elif a.verify_only.read_bytes() != raw:
        raise SystemExit("reviewed aggregate differs")


if __name__ == "__main__":
    main()
