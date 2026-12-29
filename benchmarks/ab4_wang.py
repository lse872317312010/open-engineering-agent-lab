"""Wang, pp. 573–575. Fig. 8 saturation feedback around the original RST IR."""

import cmath
import math

import numpy as np

from benchmarks import wang_rst_binding as w
from oeal.foc import average_svpwm

BUSES = {50: (55, 75, 360), 200: (210, 235, 360)}
PRE, LENGTH = 10, 80
STEPS = (6j, 12j, 6j, 0j)


def matched():
    """Solve Eqs. 19 and 14 at 1/sqrt(2), with q = K |b|."""
    p = w.P
    angle = math.acos((1 + p * p - (1 - p) ** 2 * 2 ** (1 / 3)) / (2 * p))
    z = cmath.exp(1j * angle)
    d = z * (z - 1)
    q = d.real + math.sqrt(d.real**2 + abs(d) ** 2)
    if not 0 < q < 1:
        raise ValueError("unstable matched PI")
    return angle / (math.tau * w.H), q


def inverse(hz, design):
    s = w.ingest_source(w.SOURCE, citation=w.DOI, source_kind="transcription")
    return w.compile_model(w.specification(s, hz, design), s)


def trial(hz, design, bus, mode):
    if (mode == "pi") != (design == 0) or mode not in ("pi", "fig8", "raw"):
        raise ValueError("invalid Wang branch")
    a, b, c, t, S, R, T = w.coefficients(hz, design or 1)
    N = (S[1] + t, S[2], S[3])
    omega = math.tau * hz
    ff = -c / b
    limit = bus / math.sqrt(3)
    if abs(ff) >= limit:
        raise ValueError("unreachable initial equilibrium")
    bandwidth, q = matched()
    model = inverse(hz, design) if design else None
    state = model.initial_state if model else None
    plant = w.Case(w.RS, w.L, hz, w.H, 1, 0)
    old_i = old_r = old_v = z = 0j
    delayed = ff * cmath.exp(-1j * omega * w.H)
    old_total = ff
    history = [0j] * 3
    residuals = [0j] * 3
    x = np.zeros(2)
    rows = []
    for k in range(PRE + len(STEPS) * LENGTH):
        ref = 0j if k < PRE else STEPS[(k - PRE) // LENGTH]
        i = complex(*x)
        if model:
            signals = dict(rd=ref.real, rq=ref.imag, id=i.real, iq=i.imag)
            step = model.step(signals, state)
            out = step["outputs"]
            # S v = T r - R i - N (v_s - v), N[0]=0. Retain raw v in the IR.
            v = complex(out["cmdd"], out["cmdq"]) - complex(np.dot(N, residuals))
            state = step["state"] | dict(u1d=v.real, u1q=v.imag)
            # Independently evaluate Fig. 8 in D,N coordinates.
            direct = (
                T[0] * ref + T[1] * old_r - R[0] * i - R[1] * old_i + t * old_v - np.dot(N, history)
            )
        else:
            # Eq. 13. The storage of the saturated residual is our PI convention.
            v = history[0] + q / b * (ref - i - a * (old_r - old_i))
            direct = old_v + residuals[0] + q / b * (ref - i - a * (old_r - old_i))
        total = v + ff
        limited = complex(*w.radial_limit(total.real, total.imag, limit))
        requested = limited * cmath.exp(1j * omega * k * w.H)
        alpha, beta, _ = average_svpwm(requested.real, requested.imag, bus)
        staged = complex(alpha, beta)
        vs = staged * cmath.exp(-1j * omega * k * w.H) - ff
        recalled = v if mode == "raw" else vs
        x = w.advance_electrical(plant, w.MOTOR, x, k * w.H, delayed.real, delayed.imag, 16)
        z = a * z + b * old_total + c
        rows.append(
            dict(
                k=k,
                ref_q_a=ref.imag,
                d_a=i.real,
                q_a=i.imag,
                raw_d_v=v.real,
                raw_q_v=v.imag,
                ff_d_v=ff.real,
                ff_q_v=ff.imag,
                vs_d_v=vs.real,
                vs_q_v=vs.imag,
                recalled_d_v=recalled.real,
                recalled_q_v=recalled.imag,
                staged_alpha_v=alpha,
                staged_beta_v=beta,
                held_alpha_v=delayed.real,
                held_beta_v=delayed.imag,
                applied_issue=k - 1,
                clipped=int(abs(total) > limit),
                next_d_a=x[0],
                next_q_a=x[1],
                exact_gap_a=abs(complex(*x) - z),
                realization_gap_v=abs(v - direct),
                error_a=abs(i - ref),
                demand_v=abs(total),
            )
        )
        history = [recalled, *history[:2]]
        residuals = [recalled - v, *residuals[:2]]
        old_r, old_i, old_v, old_total, delayed = ref, i, v, limited, staged
    release = rows[PRE + 2 * LENGTH : PRE + 3 * LENGTH]
    last_bad = max((j for j, r in enumerate(release) if r["error_a"] > 0.12), default=-1)
    metrics = dict(
        hz=hz,
        design=design,
        bus_v=bus,
        mode=mode,
        linear_bandwidth_hz=bandwidth,
        pi_gain_v_per_a=q / abs(b) if not design else None,
        steady_12a_required_bus_v=math.sqrt(3) * abs(((1 - a) * 12j - c) / b),
        clips=sum(r["clipped"] for r in rows),
        peak_demand_v=max(r["demand_v"] for r in rows),
        plateau_error_a=rows[PRE + 2 * LENGTH - 1]["error_a"],
        release_ticks=last_bad + 1 if last_bad < LENGTH - 1 else None,
        release_iae_ams=1000 * w.H * math.fsum(r["error_a"] for r in release),
        max_exact_gap_a=max(r["exact_gap_a"] for r in rows),
        max_realization_gap_v=max(r["realization_gap_v"] for r in rows),
    )
    return metrics, rows


def run():
    metrics, traces = {}, {}
    for hz, buses in BUSES.items():
        for bus in buses:
            for design, mode in [(0, "pi"), (1, "fig8"), (1, "raw"), (2, "fig8"), (2, "raw")]:
                name = f"f{hz}_v{bus}_d{design}_{mode}"
                metrics[name], traces[name] = trial(hz, design, bus, mode)
    return metrics, traces
