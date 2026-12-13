"""Independent frozen pulse, recovery, reachability and free-mode diagnostics."""

import json
import math

import numpy as np
from binding import BASE, BUDGET, POLES, SPANS, TRACKING, independent, require
from reference import field
from scipy.linalg import eig


def score(t, z, length):
    release = t.release
    last = release + length
    at = np.r_[field(z, "i"), field(z, "end")[-1]]
    n = math.ceil(t.pulse_ticks * TRACKING["tail_fraction_of_pulse"])
    tail = float(at[release - n + 1 : release + 1].imag.mean())
    delivered = abs(tail / t.target_a - 1) <= TRACKING["signed_tail_relative_tolerance"]
    band = BASE["recovery_band_a"]
    deadline = round(BASE["recovery_deadline_s"] / BASE["period_s"])
    require(deadline <= length <= t.recovery_ticks, "invalid horizon")
    actual = abs(at[release : last + 1])
    bad = np.flatnonzero(actual > band)
    entry = int(bad[-1] + 1) if bad.size else 0
    settled = entry if entry <= length else None
    recovered = settled is not None and settled <= deadline
    halves = abs(field(z, "mid")[release + deadline : last])
    seen = abs(field(z, "seen")[release + deadline : last])
    return dict(
        ticks=length,
        tail_q_a=tail,
        delivery=delivered,
        settled_ticks=settled,
        recovered=recovered,
        joint=delivered and recovered,
        release_a=float(actual[0]),
        post_deadline_a=float(max(actual[deadline:])),
        midpoint_after_deadline_a=float(max(halves)),
        feedback_after_deadline_a=float(max(seen)),
        final_a=float(actual[-1]),
    )


def metrics(t, z):
    v = independent()
    w = v.Reference(BASE, t.hz, t.scale, "hu_dual", 1000.0)
    cfg = dict(BASE, max_horizon_ticks=SPANS["max_horizon_ticks"])
    witness = v.Reachability(cfg, t.hz, t.scale, w.eq)
    r = t.release
    i, seen, raw, v0 = (field(z, k) for k in ("i", "seen", "raw", "v0"))
    reachable = witness.witness(i[r], v0[r], BASE["recovery_band_a"])
    requests = np.column_stack((field(z, "pending"), field(z, "u1"))).ravel()
    applied = np.column_stack((v0, field(z, "v1"))).ravel()
    clipped = np.column_stack((z["clip0"], z["clip1"])).ravel()
    index = np.flatnonzero(clipped)
    single, dual = w.voltage_required(1j * t.target_a)
    return dict(
        short=score(t, z, BASE["recovery_ticks"]),
        extended=score(t, z, t.recovery_ticks)
        if t.recovery_ticks > BASE["recovery_ticks"]
        else None,
        witness=reachable,
        constant_tick_min_one_v=single,
        constant_tick_min_two_v=dual,
        limit_v=w.limit,
        pre_peak_a=float(max(abs(i[: BASE["pre_ticks"] + 1]))),
        origin_v=[float(v0[0].real), float(v0[0].imag)],
        true_eq_v=[float(w.eq.real), float(w.eq.imag)],
        feedback_error_a=float(max(abs(seen - i))),
        raw_error_a=float(max(abs(raw - i))),
        peak_a=float(max(abs(field(z, "end")).max(), abs(field(z, "mid")).max())),
        peak_request_v=float(max(abs(requests))),
        peak_applied_v=float(max(abs(applied))),
        clipped=int(index.size),
        first_clip=int(index[0]) if index.size else None,
        clipped_after_release=int(clipped[2 * r :].sum()),
        holds=int(len(clipped)),
    )


def linear_pair(t):
    """Translate the five-state ordering from #137 into the existing #117 reference."""
    require(not t.predicted and t.group == "long", "not a registered raw long case")
    v = independent()
    w = v.Reference(BASE, t.hz, t.scale, "hu_dual", 1000.0)
    duration = BASE["period_s"] - 2 * t.age_ns * 1e-9
    f, c, _ = v.plant(dict(BASE, period_s=duration), t.hz, t.scale)
    i, m, e, u, y = np.eye(5, dtype=complex)
    command = np.array([y, m, e, u])
    first = w.v1 @ command
    mid = w.g * i + w.b * u
    rows = [w.g * mid + w.b * first, w.next_mem @ command, -y, w.v2 @ command, f * mid + c * first]
    values, left = eig(np.array(rows), left=True, right=False)
    order = np.argsort(abs(values))[::-1]
    j = order[0]
    brackets = json.loads((POLES / "evidence/aperture/changes.json").read_bytes())
    (chosen,) = [
        b
        for b in brackets
        if b["scale"] == t.scale
        and b["gain"] == BASE["paper_gain"]
        and b["hz"] == t.hz
        and t.age_ns in b["age_ns"]
    ]
    k = chosen["age_ns"].index(t.age_ns)
    box = chosen["boxes"][k][0]
    value = values[j]
    for i, x in enumerate((value.real, value.imag, abs(value))):
        lo, hi = box[2 * i : 2 * i + 2]
        require(lo / 1e12 - BUDGET["pole_abs"] <= x <= hi / 1e12 + BUDGET["pole_abs"], "prior root")
    return (
        left[:, j],
        value,
        box,
        chosen["verdicts"][k],
        abs(value) - abs(values[order[1]]) > BUDGET["pole_abs"],
    )


def mode(t, z):
    vector, value, box, verdict, distinct = linear_pair(t)
    states = np.column_stack([field(z, k) for k in ("i", "mem", "err", "pending", "raw")])
    r = t.release
    amplitude = abs(np.diff(states[r:], axis=0) @ vector.conjugate())
    report = dict(
        age_ns=t.age_ns,
        box=box,
        verdict=verdict,
        rho=float(abs(value)),
        start=float(amplitude[0]),
        points=[],
    )
    if not distinct or amplitude[0] < BUDGET["modal_min_a_or_v"]:
        return dict(report, applicable=False, reason="unresolved_or_unexcited")
    trips = (z["clip0"] | z["clip1"])[r:]
    for n in (240, 4000, 20000, 39998):
        if trips[: n + 1].any():
            return dict(report, applicable=False, reason="clipped")
        ratio = float(amplitude[n] / amplitude[0])
        expected = float(abs(value) ** n)
        bounds = [(x / 1e12) ** n for x in box[-2:]]
        error = abs(ratio / expected - 1)
        require(error <= BUDGET["modal_ratio_rel"], "modal projection mismatch")
        drift = abs(math.log(ratio) / n - math.log(abs(value)))
        report["points"].append(
            dict(
                n=n, ratio=ratio, expected=expected, bounds=bounds, relative=error, log_error=drift
            )
        )
    require(drift <= BUDGET["modal_log_per_tick"], "long-horizon modal log mismatch")
    return dict(report, applicable=True, reason=None)
