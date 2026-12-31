"""OEAL synthetic PWM event-timing A/B. See docs/fcl-edge-timing-contract.md."""

import argparse
import cmath
import csv
import hashlib
import json
import math
import platform
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.foc import average_svpwm, decoupling_voltage
from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.transforms import clarke, inverse_park, park

HALF = 1000
TICK_S = 5e-9
READY = 240
GUARD = 20
BUS = 48.0
STEP = 60
COUNT = 800
MOTOR = MotorParameters(0.3, 0.0008, 0.0008, 0.003, 10, 0.002)
PI = CurrentPIParameters(6, 2250, 6, 2250, BUS / math.sqrt(3), 8, 2000)
ANGLE = 0.37
CASES = ((0, 1), (0, 5), (7000, 1), (-7000, -1))
Compare = tuple[int, int, int]


@dataclass(frozen=True)
class HalfPlan:
    active: Compare
    shadow: Compare
    active_epoch: int
    shadow_epoch: int
    reason: str


def elapsed(compare: int, rising: bool) -> int:
    return compare if rising else HALF - compare


def admit_edge(old: int, new: int, ready: int) -> bool:
    return old == new or min(old, new) >= ready + GUARD


def decide(
    old: Compare,
    proposal: Compare,
    *,
    epoch: int,
    old_epoch: int,
    adc_epoch: int,
    angle_epoch: int,
    rising: bool,
    ready: int,
    guarded: bool,
) -> HalfPlan:
    hold = HalfPlan(old, old, old_epoch, old_epoch, "stale")
    if adc_epoch != epoch or angle_epoch != epoch:
        return hold
    if len(proposal) != 3 or any(
        type(c) is not int or not GUARD <= c <= HALF - GUARD for c in proposal
    ):
        return HalfPlan(old, old, old_epoch, old_epoch, "compare_range")
    if type(ready) is not int or not 0 <= ready < HALF:
        return HalfPlan(old, old, old_epoch, old_epoch, "deadline")
    if proposal == old:
        return HalfPlan(old, proposal, old_epoch, epoch, "unchanged")
    if not guarded:
        return HalfPlan(old, proposal, old_epoch, epoch, "shadow")
    if not all(
        admit_edge(elapsed(a, rising), elapsed(b, rising), ready)
        for a, b in zip(old, proposal, strict=True)
    ):
        return HalfPlan(old, proposal, old_epoch, epoch, "deferred_guard")
    return HalfPlan(proposal, proposal, epoch, epoch, "immediate")


def naive_edge(old: int, new: int, ready: int) -> int | None:
    # Event for an equality comparator without a guard, write before count match.
    if old < ready:
        return old
    return new if new >= ready else None


def high_ticks(edge: int | None, rising: bool) -> int:
    if edge is None:
        return 0 if rising else HALF
    return HALF - edge if rising else edge


def pole_vus(ticks: int) -> float:
    return ticks * (BUS * TICK_S * 1e6)


def compare_for(vd: float, vq: float, angle: float) -> Compare:
    _, _, (a, b, c) = average_svpwm(*inverse_park(vd, vq, angle), BUS)
    return round(HALF * (1 - a)), round(HALF * (1 - b)), round(HALF * (1 - c))


def segments(compare: Compare, rising: bool):
    edges = tuple(elapsed(c, rising) for c in compare)
    points = sorted({0, HALF, *edges})
    for begin, end in zip(points[:-1], points[1:], strict=True):
        pole = tuple(BUS * (int(begin >= e) if rising else int(begin < e)) for e in edges)
        alpha, beta, _ = clarke(*pole)
        yield begin, end, complex(alpha, beta)


def stationary_step(i: complex, u: complex, theta: float, omega: float, dt: float) -> complex:
    """Exact fixed-speed, isotropic SPMSM propagation for one stationary hold."""
    r, inductance = MOTOR.stator_resistance_ohm, MOTOR.d_inductance_h
    k = r / inductance
    decay = math.exp(-k * dt)
    emf = 1j * omega * MOTOR.flux_linkage_wb * cmath.exp(1j * theta)
    rotation_integral = (cmath.exp(1j * omega * dt) - decay) / (k + 1j * omega)
    return decay * i - math.expm1(-k * dt) / r * u - emf / inductance * rotation_integral


def dq_oracle_step(i: complex, u: complex, theta: float, omega: float, dt: float) -> complex:
    """Independent rotating-frame integration using OEAL plant derivatives."""
    n = max(1, math.ceil(dt / 2.5e-7))
    h = dt / n

    def derivative(y: complex, t: float) -> complex:
        vd, vq = park(u.real, u.imag, theta + omega * t)
        di = state_derivative(
            PMSMState(y.real, y.imag, omega / MOTOR.pole_pairs), PMSMInput(vd, vq), MOTOR,
        )
        return complex(di.id_a, di.iq_a)

    for j in range(n):
        t = j * h
        k1 = derivative(i, t)
        k2 = derivative(i + h / 2 * k1, t + h / 2)
        k3 = derivative(i + h / 2 * k2, t + h / 2)
        k4 = derivative(i + h * k3, t + h)
        i += h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
    return i


def trace(rpm: int, step: int, guarded: bool):
    omega = rpm * (2 * math.pi / 60) * MOTOR.pole_pairs
    shadow = previous_active = compare_for(0, omega * MOTOR.flux_linkage_wb, ANGLE)
    shadow_epoch = -1
    i_ab = i_dq_oracle = 0j
    pi_state = CurrentPIState()
    for k in range(COUNT):
        start = k * HALF
        rising = k % 2 == 0
        theta = ANGLE + omega * start * TICK_S
        id_a, iq_a = park(i_ab.real, i_ab.imag, theta)
        dev = abs(i_dq_oracle - complex(id_a, iq_a))
        state = PMSMState(id_a, iq_a, omega / MOTOR.pole_pairs)
        ff_d, ff_q = decoupling_voltage(MOTOR, state)
        ref = step if k >= STEP else 0
        out = current_control_step(
            PI, pi_state, reference_d_a=0, reference_q_a=ref,
            measured_d_a=id_a, measured_q_a=iq_a, period_s=HALF * TICK_S,
            feedforward_d_v=ff_d, feedforward_q_v=ff_q,
        )
        pi_state = out.next_state
        proposal = compare_for(out.vd_v, out.vq_v, theta)
        plan = decide(
            shadow, proposal, epoch=k, old_epoch=shadow_epoch, adc_epoch=k, angle_epoch=k,
            rising=rising, ready=READY, guarded=guarded,
        )
        # Record the two commit stages separately. Attribute effect of the final
        # active word against its predecessor at that stage, not against a word
        # from before a distinct boundary commit.
        immediate = plan.reason == "immediate"
        comparison = shadow if immediate else previous_active
        active_edges = tuple(elapsed(c, rising) for c in plan.active)
        previous_edges = tuple(elapsed(c, rising) for c in comparison)
        changed = [(a, b) for a, b in zip(previous_edges, active_edges, strict=True) if a != b]
        active_commit = (start + (READY if immediate else 0)) if changed else None
        pole = tuple(pole_vus(high_ticks(e, rising)) for e in active_edges)
        planned_pole = tuple(pole_vus(high_ticks(elapsed(c, rising), rising)) for c in proposal)
        row = {
            "sample_epoch": k, "direction": "up" if rising else "down",
            "sample_tick": start, "ready_tick": start + READY,
            "active_command_epoch": plan.active_epoch, "shadow_next_epoch": plan.shadow_epoch,
            "boundary_compare_commit_tick": start if shadow != previous_active else None,
            "immediate_compare_commit_tick": start + READY if immediate else None,
            "active_compare_commit_tick": active_commit,
            "first_level_difference_tick": start + min(min(a, b) for a, b in changed)
            if changed else None,
            "first_revised_edge_tick": start + min(b for _, b in changed) if changed else None,
            "reason": plan.reason, "requested_compare": proposal, "active_compare": plan.active,
            "boundary_compare": shadow, "comparison_compare": comparison,
            "edge_ticks": tuple(start + e for e in active_edges),
            "planned_pole_vus": planned_pole, "applied_pole_vus": pole,
            "applied_line_vus": (pole[0] - pole[1], pole[1] - pole[2], pole[2] - pole[0]),
            "id_a": id_a, "iq_a": iq_a, "iq_reference_a": ref,
            "voltage_limited": out.voltage_limited, "oracle_error_a": dev,
        }
        for begin, end, u in segments(plan.active, rising):
            event_angle = theta + omega * begin * TICK_S
            dt = (end - begin) * TICK_S
            i_ab = stationary_step(i_ab, u, event_angle, omega, dt)
            i_dq_oracle = dq_oracle_step(i_dq_oracle, u, event_angle, omega, dt)
        # Also close out the final endpoint, which is never used by the controller.
        end_theta = theta + omega * HALF * TICK_S
        end_dq = complex(*park(i_ab.real, i_ab.imag, end_theta))
        row["oracle_error_a"] = max(dev, abs(i_dq_oracle - end_dq))
        yield row
        previous_active, shadow, shadow_epoch = plan.active, plan.shadow, plan.shadow_epoch


def metrics(rows: list[dict]) -> dict:
    post = rows[STEP:]
    first = next((r for r in post if r["active_command_epoch"] == STEP
                  and r["first_revised_edge_tick"] is not None), None)
    return {
        "poststep_iq_sample_rmse_a": math.sqrt(
            sum((r["iq_a"] - r["iq_reference_a"]) ** 2 for r in post) / len(post)
        ),
        "poststep_id_sample_rms_a": math.sqrt(sum(r["id_a"] ** 2 for r in post) / len(post)),
        "step_sample_to_first_revised_edge_us": None if first is None else (
            (first["first_revised_edge_tick"] - rows[STEP]["sample_tick"]) * TICK_S * 1e6
        ),
        "reason_counts": dict(sorted(Counter(r["reason"] for r in rows).items())),
        "voltage_limit_hits": sum(r["voltage_limited"] for r in rows),
        "max_oracle_error_a": max(r["oracle_error_a"] for r in rows),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    path = parser.parse_args().output
    path.mkdir(parents=True, exist_ok=True)
    summary = {
        "evidence": "synthetic ideal-switch event simulation",
        "python": platform.python_version(),
        "clock": {"tick_s": TICK_S, "half_ticks": HALF, "ready_ticks": READY, "guard": GUARD},
        "bus_v": BUS, "sample_step_epoch": STEP, "sample_count": COUNT,
        "initial_electrical_angle_rad": ANGLE, "motor": vars(MOTOR), "PI": vars(PI),
        "negative_control": {
            "old_elapsed_tick": 600, "new_elapsed_tick": 160,
            "up_pole_vus": {
                "naive": pole_vus(high_ticks(naive_edge(600, 160, READY), True)),
                "preserved": pole_vus(high_ticks(600, True)),
                "infeasible": pole_vus(high_ticks(160, True)),
            },
            "down_pole_vus": {
                "naive": pole_vus(high_ticks(naive_edge(600, 160, READY), False)),
                "preserved": pole_vus(high_ticks(600, False)),
                "infeasible": pole_vus(high_ticks(160, False)),
            },
        },
        "runs": {},
    }
    for rpm, step in CASES:
        for guarded in (False, True):
            key = f"{rpm:+d}rpm_{step:+d}a_{'guarded' if guarded else 'shadow'}"
            rows = list(trace(rpm, step, guarded))
            csv_path = path / f"{key}.csv"
            with csv_path.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
            summary["runs"][key] = {
                **metrics(rows), "trace_file": csv_path.name,
                "trace_sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
            }
    (path / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
