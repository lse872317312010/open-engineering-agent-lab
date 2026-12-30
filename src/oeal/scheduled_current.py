"""Metrics for an interval reference schedule and measured current sample endpoints.

Distinct from B1 single-step/current_step_metrics. No solver, gate or profile admission.
"""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class CurrentReference:
    tick: int
    id_a: float
    iq_a: float


def _finite_real(value):
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def scheduled_current_metrics(samples, *, period_s, intervals, schedule):
    """Compute vector errors using left-endpoint samples at each held target.

    The final current at intervals*period is required, but is not assigned a
    new reference/control computation. A source case can evaluate that endpoint
    separately. The last 25 in-segment samples describe the tail, not settling time.
    """
    if (
        type(intervals) is not int
        or intervals < 1
        or not _finite_real(period_s)
        or period_s <= 0
        or len(samples) != intervals + 1
        or not isinstance(schedule, tuple)
        or not schedule
        or any(
            not isinstance(r, CurrentReference)
            or type(r.tick) is not int
            or not 0 <= r.tick < intervals
            or not all(_finite_real(x) for x in (r.id_a, r.iq_a))
            for r in schedule
        )
        or schedule[0].tick != 0
        or any(a.tick >= b.tick for a, b in zip(schedule[:-1], schedule[1:], strict=True))
    ):
        raise ValueError("invalid scheduled current clock or reference")
    for k, row in enumerate(samples):
        if len(row) != 3 or not all(_finite_real(x) for x in row) or row[0] != k * period_s:
            raise ValueError("scheduled current sample/endpoint clock mismatch")
    segments = []
    for idx, ref in enumerate(schedule):
        stop = schedule[idx + 1].tick if idx + 1 < len(schedule) else intervals
        errors = [
            math.hypot(row[1] - ref.id_a, row[2] - ref.iq_a) for row in samples[ref.tick : stop]
        ]
        tail = errors[-25:]
        sum_squares = sum(v * v for v in errors)
        tail_sum = sum(tail)
        if not math.isfinite(sum_squares) or not math.isfinite(tail_sum):
            raise ValueError("scheduled current error outside finite metric domain")
        segments.append(
            dict(
                start_tick=ref.tick,
                end_tick_exclusive=stop,
                reference_d_A=ref.id_a,
                reference_q_A=ref.iq_a,
                vector_rmse_A=math.sqrt(sum_squares / len(errors)),
                peak_vector_error_A=max(errors),
                tail_sample_count=len(tail),
                tail_mean_vector_error_A=tail_sum / len(tail),
            )
        )
    return segments
