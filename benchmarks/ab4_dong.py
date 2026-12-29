"""Stress the aligned-axis direction rule on locked rotors. No timing claim."""

import cmath
import math
from dataclasses import dataclass, replace
from functools import cache

import numpy as np

from benchmarks import ab_hd as d
from benchmarks.ab3_dong import FULL
from oeal.models import PMSMInput, PMSMState, state_derivative

POLICIES = ("full", "direction", "certified", "cap", "box")
TICKS = 96
TIMER = 50
TOL = 1e-11


@dataclass(frozen=True)
class Case:
    angle_deg: int
    mismatch: bool
    table: bool = False

    @property
    def motor(self):
        if not self.table:
            return d.M
        return replace(
            d.M, stator_resistance_ohm=0.15, d_inductance_h=0.001625, q_inductance_h=0.001625
        )

    @property
    def cap(self):
        return 18.0 if self.table else 3.6

    @property
    def bus(self):
        return 300.0 if self.table else 48.0

    @property
    def vectors(self):
        scale = self.bus / d.BUS * cmath.exp(-1j * math.radians(self.angle_deg))
        return tuple(u * scale for u in d.VECTORS)


def scaled(m, r, inductance):
    return replace(
        m,
        stator_resistance_ohm=r * m.stator_resistance_ohm,
        d_inductance_h=inductance * m.d_inductance_h,
        q_inductance_h=inductance * m.d_inductance_h,
    )


def target(k, case):
    if case.table:
        # Slewed orbit with an independent speed and reversal.
        angle = math.tau * (k if k < 53 else 106 - k) / 39
        return 0.92 * case.cap * min(1.0, k / 9) * cmath.exp(1j * angle)
    q = (0.88, -0.72, 0.34, -0.90, 0.78, -0.43)[k // 16]
    return case.cap * complex(0.31 * math.sin(k * 0.19), q)


def shortlist(case, policy, previous, i, ref):
    if policy not in POLICIES:
        raise ValueError("unknown policy")
    if not previous or policy in ("full", "cap", "box"):
        return FULL, "start" if not previous else "full"
    local = ((previous - 2) % 6 + 1, previous, previous % 6 + 1)
    m = case.motor
    residual = ref - (1 - m.stator_resistance_ohm * d.T / m.d_inductance_h) * i
    h = 1 if residual.real > 0 else 4
    diag = (2 if h == 1 else 3) if residual.imag > 0 else (6 if h == 1 else 5)
    if h not in local or diag not in local:
        return FULL, "direction_gap"
    span = 2 * case.bus / 3 * d.T / m.d_inductance_h
    margin = min(abs(residual.real), abs(residual.imag), span / 2)
    if margin <= 1e-10:
        return FULL, "axis"
    delta = 2 * math.sqrt(2) * span * abs(math.sin(math.radians(case.angle_deg) / 2))
    if policy == "certified" and margin <= delta + 1e-10:
        return FULL, "rotation"
    return local, "local"


def primary(case, active, i, ref):
    state = PMSMState(i.real, i.imag, 0.0, 0.0)
    scores = []
    vectors = case.vectors
    for j in active:
        v = vectors[j]
        dx = state_derivative(state, PMSMInput(v.real, v.imag), case.motor)
        e = i + d.T * complex(dx.id_a, dx.iq_a) - ref
        scores.append((abs(e.real) + abs(e.imag), j))
    best = min(scores)[0]
    return min((p for p in scores if p[0] <= best + TOL), key=lambda p: p[1])


@cache
def coefficients(m):
    # Each monotone coefficient is enclosed independently for the full R,L box.
    def ab(motor, times):
        r, inductance = motor.stator_resistance_ohm, motor.d_inductance_h
        # Match the scalar reference during table construction. Vectorized exp
        # changes the final bits across NumPy releases even for the same timer.
        exponents = [-r * float(t) / inductance for t in times]
        a = np.array([math.exp(x) for x in exponents])
        b = np.array([-math.expm1(x) / r for x in exponents])
        return a, b

    def weights(times):
        a, b = ab(m, times)
        return (
            a,
            b,
            ab(scaled(m, 1.2, 0.8), times)[0],
            ab(scaled(m, 0.8, 1.2), times)[0],
            ab(scaled(m, 1.2, 1.2), times)[1],
            ab(scaled(m, 0.8, 0.8), times)[1],
        )

    tick = np.arange(TIMER + 1)
    return weights(tick * 1e-6), weights((TIMER - tick) * 1e-6)


def hold_grid(x, radius, voltage, weight, robust):
    a, b, amin, amax, bmin, bmax = weight
    result = a * x + b * voltage
    if not robust:
        return result, 0.0
    spread = amax * radius + np.maximum(a - amin, amax - a) * abs(x)
    spread = spread + np.maximum(b - bmin, bmax - b) * abs(voltage)
    return result, spread


def choose(case, first, i, ref, policy):
    # All three secondary vectors, equal-q included, on exactly the same timer.
    vectors = case.vectors
    seconds = (0, (first - 2) % 6 + 1, first % 6 + 1)
    va = vectors[first]
    vb = np.array([vectors[j] for j in seconds])[:, None]
    w1, w2 = coefficients(case.motor)
    mid, rad = hold_grid(i, 0.0, va, w1, policy == "box")
    end, rad2 = hold_grid(mid, rad, vb, w2, policy == "box")
    peak = np.maximum(np.maximum(abs(mid) + rad, abs(end) + rad2), abs(i))
    # Zero dwell followed by passive decay reaches its peak at entry, even in the box.
    peak[0, 0] = abs(i)
    ok = peak <= case.cap + TOL if policy in ("cap", "box") else np.ones_like(peak, bool)
    if not np.any(ok):
        # Model mismatch can already have pushed the initial sample outside.
        return 0, 0, abs(i), 0
    e = end - ref
    q = abs(e.imag)
    direct = abs(e.real)
    candidates = ok & (q <= np.min(q[ok]) + TOL)
    candidates &= direct <= np.min(direct[candidates]) + TOL
    j, us = np.unravel_index(np.argmax(candidates), candidates.shape)
    return seconds[j], int(us), float(peak[j, us]), int(ok.sum())


def word(first, second, us):
    """Compare physical voltage histories, ignoring zero-duration labels."""
    return tuple((v, n) for v, n in [(first, us), (second, TIMER - us)] if n)


def trial(case, policy):
    motor = scaled(case.motor, 1.2, 0.8) if case.mismatch else case.motor
    vectors = case.vectors
    i = z = 0j
    previous = 0
    rows = []
    for k in range(TICKS):
        ref = target(k, case)
        active, reason = shortlist(case, policy, previous, i, ref)
        score, first = primary(case, active, i, ref)
        second, us, bound, feasible = choose(case, first, i, ref, policy)
        # Same-state full decision is an instrument. Neither its choice nor true R,L feeds back.
        best, winner = primary(case, FULL, i, ref)
        other, ticks, _, _ = choose(case, winner, i, ref, "full")
        different = word(first, second, us) != word(winner, other, ticks)
        a, b = vectors[first], vectors[second]
        h, rem = us * 1e-6, (TIMER - us) * 1e-6
        mid = d.hold(i, a, h, motor)
        end = d.hold(mid, b, rem, motor)
        zm = d.exact(z, a, h, motor)
        z = d.exact(zm, b, rem, motor)
        audit = d.exact(
            d.exact(i, vectors[winner], ticks * 1e-6, motor),
            vectors[other],
            (TIMER - ticks) * 1e-6,
            motor,
        )
        peak = max(abs(i), abs(mid), abs(end))
        rows.append(
            dict(
                k=k,
                ref_d_a=ref.real,
                ref_q_a=ref.imag,
                before_d_a=i.real,
                before_q_a=i.imag,
                trigger=reason,
                active=" ".join(map(str, active)),
                slopes=len(active),
                first=first,
                second=second,
                us=us,
                admissible=feasible,
                predicted_bound_a=bound,
                audit_first=winner,
                audit_second=other,
                audit_us=ticks,
                primary_gap_a=score - best,
                changed=int(different),
                action_gap_a=abs(end - audit),
                mid_d_a=mid.real,
                mid_q_a=mid.imag,
                d_a=end.real,
                q_a=end.imag,
                peak_a=peak,
                excess_a=max(0.0, peak - case.cap),
                exact_gap_a=max(abs(mid - zm), abs(z - end)),
            )
        )
        i, previous = end, first
    return rows


def summary(case, rows, policy):
    def rms(axis):
        return math.sqrt(
            math.fsum((r[axis + "_a"] - r["ref_" + axis + "_a"]) ** 2 for r in rows) / len(rows)
        )

    return dict(
        angle_deg=case.angle_deg,
        mismatch=case.mismatch,
        cap_a=case.cap,
        bus_v=case.bus,
        d_rms_a=rms("d"),
        q_rms_a=rms("q"),
        peak_a=max(r["peak_a"] for r in rows),
        slope_calls=sum(r["slopes"] for r in rows),
        online_words=len(rows) * 3 * (TIMER + 1),
        audit_slope_calls=len(rows) * len(FULL),
        audit_words=len(rows) * 3 * (TIMER + 1),
        interval_updates=len(rows) * 4 * (TIMER + 1) if policy == "box" else 0,
        excluded=sum(r["primary_gap_a"] > TOL for r in rows),
        unavailable=sum(r["first"] != r["audit_first"] for r in rows),
        empty=sum(r["admissible"] == 0 for r in rows),
        changes=sum(r["changed"] for r in rows),
        endpoint_changes=sum(r["action_gap_a"] > 1e-7 for r in rows),
        breaches=sum(r["excess_a"] > 1e-8 for r in rows),
        hidden=sum(
            max(math.hypot(r[p + "d_a"], r[p + "q_a"]) for p in ("before_", ""))
            <= case.cap + 1e-8
            < r["peak_a"]
            for r in rows
        ),
        max_exact_gap_a=max(r["exact_gap_a"] for r in rows),
    )


def run():
    metrics, traces = {}, {}
    for angle, table in [(0, False), (15, False), (-15, True), (5, True)]:
        for mismatch in (False, True):
            case = Case(angle, mismatch, table)
            for policy in POLICIES:
                name = f"deg{angle}_m{int(mismatch)}_{policy}"
                rows = traces[name] = trial(case, policy)
                metrics[name] = summary(case, rows, policy)
    return metrics, traces
