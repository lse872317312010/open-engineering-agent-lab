"""Synthetic fixed-voltage-envelope and guarded-edge replay building on #108."""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from benchmarks import fcl_edge_timing as timing

Compare = timing.Compare
Range = tuple[int, int]


def windows(half: int, ready: int, guard: int) -> dict[str, Range]:
    return {
        "fixed": (guard, half - guard),
        "all_new_up": (ready + guard, half - guard),
        "all_new_down": (guard, half - ready - guard),
        "same_words_both": (ready + guard, half - ready - guard),
    }


def offset_range(words: Compare, window: Range) -> Range | None:
    """Exactly fit all three words by translation without changing their differences."""
    lo, hi = window[0] - min(words), window[1] - max(words)
    return None if lo > hi else (lo, hi)


def limit(half: int, window: Range) -> dict:
    width = max(0, window[1] - window[0])
    return {
        "window": window, "width_ticks": width,
        "inscribed_voltage_v": timing.BUS * width / (math.sqrt(3) * half),
        "vertex_voltage_v": (2 / 3) * timing.BUS * width / half,
    }


def demand(rpm: int, amps: float) -> tuple[float, float, float]:
    omega = rpm * math.tau * timing.MOTOR.pole_pairs / 60
    vd = -omega * timing.MOTOR.q_inductance_h * amps
    vq = timing.MOTOR.stator_resistance_ohm * amps + omega * timing.MOTOR.flux_linkage_wb
    return omega, vd, vq


def voltage_phase_span(vd: float, vq: float, angle: float) -> float:
    # Independent continuous geometry (no compare quantization or scheduler).
    alpha = vd * math.cos(angle) - vq * math.sin(angle)
    beta = vd * math.sin(angle) + vq * math.cos(angle)
    edges = alpha, (-alpha + math.sqrt(3) * beta) / 2, (-alpha - math.sqrt(3) * beta) / 2
    return max(edges) - min(edges)


@dataclass(frozen=True)
class Route:
    plan: timing.HalfPlan
    reason: str
    attempted_shift: int | None = None


def schedule(
    old: Compare,
    new: Compare,
    *,
    rising: bool,
    mode: str,
    ready: int = timing.READY,
    fresh: bool = True,
) -> Route:
    if mode not in {"fixed", "centered", "relocated"}:
        raise ValueError(f"unknown scheduler: {mode}")
    args = dict(epoch=1, old_epoch=0, adc_epoch=int(fresh), angle_epoch=1,
                rising=rising, ready=ready)
    plan = timing.decide(old, new, guarded=(mode != "fixed"), **args)
    if mode != "relocated" or plan.reason != "deferred_guard":
        return Route(plan, plan.reason)
    window = windows(timing.HALF, ready, timing.GUARD)["all_new_up" if rising else "all_new_down"]
    bounds = offset_range(new, window)
    if bounds is None:
        return Route(plan, "fallback_voltage")
    shift = max(bounds[0], min(0, bounds[1]))
    shifted = (new[0] + shift, new[1] + shift, new[2] + shift)
    candidate = timing.decide(old, shifted, guarded=True, **args)
    if candidate.reason not in {"immediate", "unchanged"}:
        return Route(plan, "fallback_old_edge", shift)
    # Only the immediate half may be relocated; the fixed shadow target is unchanged.
    return Route(timing.HalfPlan(candidate.active, plan.shadow, candidate.active_epoch,
                                 plan.shadow_epoch, candidate.reason),
                 f"relocated_{candidate.reason}", shift)


def logical_lines(poles: tuple[int, ...]) -> tuple[int, int, int]:
    return poles[0] - poles[1], poles[1] - poles[2], poles[2] - poles[0]


def event_audit(active: Compare, old: Compare, rising: bool) -> dict:
    """Piecewise exact line ticks and activity moment versus holding the old word."""
    ae = tuple(timing.elapsed(c, rising) for c in active)
    oe = tuple(timing.elapsed(c, rising) for c in old)
    edges = sorted({0, timing.HALF, *ae, *oe})
    line_areas = [0, 0, 0]
    first = None
    weight = twice_moment = 0
    for begin, end in zip(edges[:-1], edges[1:], strict=True):
        if rising:
            a = logical_lines(tuple(int(begin >= tick) for tick in ae))
            b = logical_lines(tuple(int(begin >= tick) for tick in oe))
        else:
            a = logical_lines(tuple(int(begin < tick) for tick in ae))
            b = logical_lines(tuple(int(begin < tick) for tick in oe))
        width = end - begin
        for i, level in enumerate(a):
            line_areas[i] += level * width
        strength = sum(abs(x - y) for x, y in zip(a, b, strict=True))
        if strength:
            if first is None:
                first = begin
            weight += strength * width
            twice_moment += strength * width * (begin + end)
    return {
        "line_area_ticks": tuple(line_areas), "first_line_difference_tick": first,
        "activity_centroid_tick": None if not weight else twice_moment / (2 * weight),
        "first_pole_edge_tick": min(ae),
    }


def target_area(words: Compare) -> tuple[int, int, int]:
    return words[1] - words[0], words[2] - words[1], words[0] - words[2]


def dense_rows(count: int = 36_000):
    bounds = windows(timing.HALF, timing.READY, timing.GUARD)
    _, vd, vq = demand(7000, 0)
    _, vd_load, vq_load = demand(7000, 1)
    for i in range(count):
        theta = math.tau * i / count
        spans = voltage_phase_span(vd, vq, theta), voltage_phase_span(vd_load, vq_load, theta)
        row = {"index": i, "theta_rad": theta, "emf_span_v": spans[0], "one_a_span_v": spans[1]}
        for key, (lo, hi) in bounds.items():
            width_v = (hi - lo) * timing.BUS / timing.HALF
            row[f"emf_{key}"] = int(spans[0] <= width_v)
            row[f"one_a_{key}"] = int(spans[1] <= width_v)
        yield row


def replay_rows(count: int = 360):
    for rpm in (-7000, 7000):
        for amps in (0, math.copysign(1, rpm)):
            omega, vd, vq = demand(rpm, amps)
            for i in range(count):
                theta = math.tau * i / count
                old = timing.compare_for(vd, vq, theta - omega * timing.HALF * timing.TICK_S)
                new = timing.compare_for(vd, vq, theta)
                area = target_area(new)
                for rising in (True, False):
                    direction = "up" if rising else "down"
                    for mode in ("fixed", "centered", "relocated"):
                        route = schedule(old, new, rising=rising, mode=mode)
                        plan = route.plan
                        event = event_audit(plan.active, old, rising)
                        next_event = event_audit(plan.shadow, old, not rising)
                        yield {
                            "rpm": rpm, "iq_a": amps, "angle_index": i, "direction": direction,
                            "mode": mode, "reason": route.reason,
                            "old": old, "target": new, "active": plan.active,
                            "next_fixed": plan.shadow,
                            "attempted_shift": route.attempted_shift,
                            "same_half_admit": int(plan.reason == "immediate"),
                            "requested_line_ticks": area, **event,
                            "active_epoch": plan.active_epoch,
                            "next_fixed_epoch": plan.shadow_epoch,
                            "next_fixed_line_ticks": next_event["line_area_ticks"],
                            "next_fixed_first_line_absolute_tick": (
                                timing.HALF + next_event["first_line_difference_tick"]
                                if next_event["first_line_difference_tick"] is not None else None
                            ),
                        }


def summarize(dense: list[dict], replay: list[dict]) -> dict:
    sweeps = {
        f"{freq}_khz_{ready}_ticks": {
            key: limit(half, window) for key, window in windows(half, ready, timing.GUARD).items()
        }
        for freq, half in ((50, 2000), (100, 1000), (200, 500))
        for ready in (100, 240, 400)
    }
    quality = {}
    for mode in ("fixed", "centered", "relocated"):
        rows = [r for r in replay if r["mode"] == mode]
        by_demand = {
            label: dict(sorted(Counter(row["reason"] for row in rows if bool(row["iq_a"]) == b)
                               .items()))
            for label, b in (("back_emf", False), ("one_a", True))
        }
        quality[mode] = {
            "attempts": len(rows), "admitted": sum(r["same_half_admit"] for r in rows),
            "minimum_clearance_tick": min(r["first_pole_edge_tick"] for r in rows),
            "decisions_by_demand": by_demand,
        }
    fraction = {
        tag: {key: sum(row[f"{tag}_{key}"] for row in dense) / len(dense)
              for key in windows(timing.HALF, timing.READY, timing.GUARD)}
        for tag in ("emf", "one_a")
    }
    checks = {
        "dense_fixed_covers_emf": fraction["emf"]["fixed"] == 1.0,
        "dense_partial_single_window": 0 < fraction["emf"]["all_new_up"] < 1,
        "dense_strict_dual_inadequate": fraction["emf"]["same_words_both"] == 0,
        "immediate_preserves_line_area": all(
            r["line_area_ticks"] == r["requested_line_ticks"]
            for r in replay if r["same_half_admit"]
        ),
        "deferred_does_not_change_this_half": all(
            r["active"] == r["old"] for r in replay if not r["same_half_admit"]
        ),
        "next_legal_target_not_clipped": all(
            r["next_fixed"] == r["target"]
            and r["next_fixed_line_ticks"] == r["requested_line_ticks"]
            for r in replay if r["next_fixed_epoch"] == 1
        ),
    }
    return {
        "scope": "ideal uniform voltage geometry and independent counterfactual halves",
        "dense_angles": len(dense), "half_attempts": len(replay), "envelopes": sweeps,
        "angle_fractions": fraction, "scheduler": quality,
        "demand_magnitude_v": {name: math.hypot(*demand(7000, n)[1:])
                               for name, n in (("emf", 0), ("one_a", 1))},
        "checks": checks, "passed": all(checks.values()),
    }


def run(output: Path) -> dict:
    output.mkdir(parents=True, exist_ok=False)
    dense, replay = list(dense_rows()), list(replay_rows())
    for name, rows in (("dense", dense), ("half_replay", replay)):
        with (output / f"{name}.csv").open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    summary = summarize(dense, replay)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n",
                                         encoding="utf-8")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    result = run(parser.parse_args().output)
    print(json.dumps(result, indent=2, sort_keys=True))
    raise SystemExit(0 if result["passed"] else 1)
