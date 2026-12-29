"""Ideal pulse-count diagnostic on the three delayed zero-load recovery cases."""

from fractions import Fraction
from itertools import product
from math import floor, sqrt, tau

import numpy as np

from experiments.track_f_shaft import interval

P, RPM, H, T, TC = 36000, 1450, 0.005, 0.203, 0.0026
STEP = 60 / (P * RPM * H)
SWING = sqrt(TC / (2 * T))


def _angles(plant, seeds):
    si = np.zeros(4)
    for k in range(15):
        if k >= 10:
            yield float(si[0])
        if k < 14:
            for _ in range(10):
                si = plant.advance(si, seeds[k]["queued_pu"], 0.0, H / 10)


def _forward(stand, applied, mean):
    # Integral of w1 = integral of rigid mean + Tc * shaft change / 2.
    f, b = stand.model
    f, b = f[:3, :3], b[:3]
    c = [0.5, 0.5, 0.0] + (f[2] - [0.0, 0.0, 1.0]) * TC / (2 * H)
    d = H / (4 * T) + TC * b[2] / (2 * H)
    x, offset = np.zeros(3), []
    for u in applied:
        offset.append(c @ x + d * u)
        x = f @ x + b * u
    lift = f @ f @ f @ np.linalg.inv(np.stack([c, c @ f, c @ f @ f]))
    return lift, x - lift @ offset, stand.estimate(mean, applied[1:])[:3]


def _backward(g, applied, mean):
    from scipy.linalg import expm

    # Integrate w1/H backwards from the right endpoint to recover each mean.
    aug = np.zeros((5, 5))
    aug[:4, :4], aug[4, 0] = g, 1 / 0.005
    z = expm(-0.005 * aug)

    def fit(c, d):
        f, p = np.eye(3), np.zeros(3)
        obs, offset = [], []
        for u in reversed(applied):
            obs.append(c @ f)
            offset.append(c @ p + d * u)
            f, p = z[:3, :3] @ f, z[:3, :3] @ p + z[:3, 3] * u
        return np.linalg.solve(obs[::-1], np.eye(3)), np.array(offset[::-1])

    point, b = fit(np.array([1.0, 0.0, 0.0]), 0.0)
    lift, d = fit(-z[4, :3], -z[4, 3])
    return lift, -lift @ d, point @ (mean - b)


def _errors(x):
    a, b, s = x
    return np.hypot(s, (a - b) / (2 * SWING)), abs(a + b) / 2


def _slack(x, word, hold):
    peak = np.zeros(3)
    for u in word:
        x, p = hold(x, u)
        peak = np.maximum(peak, p)
    r, m = _errors(x)
    return 0.6 - max(peak[2], r), 0.8 - max(peak[0], peak[1], m + SWING * r), 0.3 - r


def _word(n, code):
    return [0.5 * (int(code) // 5**j % 5) - 1 for j in reversed(range(int(n)))]


def _rows(traces, theta, fit, solve, hold, *, audit=False):
    # One shared phase for all branches and all samples. Left endpoints are
    # included. Use exact rational floors of the binary64 projected counts.
    counts = np.asarray(theta) * P / tau
    cuts = sorted({0.0, 1.0, *map(float, (-counts) % 1)})
    for r in traces["shaft_sensing"]:
        k, m = int(r["start_tick"]), int(r["mode"])
        seeds = traces["shaft_seed"][k - 3 : k + 1]
        motor = [s["w1_pu"] for s in seeds[1:]]
        applied = [s["queued_pu"] for s in seeds[:3]]
        truth = np.array([seeds[-1][n] for n in ("w1_pu", "w2_pu", "shaft_pu")])
        fixed = _word(r["holds"], r["best_code"])
        angles = theta[k - 13 : k - 9]
        samples = counts[k - 13 : k - 9]
        mean = np.diff(samples) * STEP
        lift, offset, naive = fit(applied, mean)
        center = lift @ mean + offset
        gr, gm = np.max([_errors(lift @ v) for v in product((-1, 1), repeat=3)], axis=0)
        for lo, hi in zip(cuts[:-1], cuts[1:], strict=True):
            if audit:
                ticks = np.floor(samples + (lo + hi) / 2).astype(int)
            else:
                ticks = [floor(Fraction(float(t)) + Fraction(lo)) for t in samples]
            pulses = np.diff(ticks)
            state = lift @ (pulses * STEP) + offset
            radial, avg = _errors(state - truth)
            shaft, speed, terminal = _slack(state, fixed, hold)
            budget = min((min(shaft, terminal) - 1e-10) / gr, (speed - 1e-10) / (gm + SWING * gr))
            n, code = solve(state, fixed[:m])
            safe = half = 0.0
            if n >= 0:
                s, v, half = _slack(truth, _word(n, code), hold)
                safe = min(s, v)
            yield dict(
                start_tick=k,
                time_s=k * H,
                mode=m,
                phase_lo=lo,
                phase_hi=hi,
                **dict(
                    zip(
                        ("theta_km3_rad", "theta_km2_rad", "theta_km1_rad", "theta_k_rad"),
                        angles,
                        strict=True,
                    )
                ),
                pulses_km3=int(pulses[0]),
                pulses_km2=int(pulses[1]),
                pulses_km1=int(pulses[2]),
                window_delta_pu=float(max(abs(mean - motor))),
                naive_r_pu=float(_errors(naive - truth)[0]),
                mean_r_pu=float(_errors(center - truth)[0]),
                quant_added_r_pu=float(_errors(state - center)[0]),
                encoder_r_pu=float(radial),
                encoder_e_pu=float(avg),
                encoder_w1_pu=float(state[0]),
                encoder_w2_pu=float(state[1]),
                encoder_shaft_pu=float(state[2]),
                fixed_slack_pu=float(min(shaft, speed, terminal)),
                fixed_noise_pu=float(max(0.0, budget)),
                one_count_ok=int(budget >= STEP),
                selected_holds=n,
                selected_code=code,
                true_safe_slack_pu=float(safe),
                true_half_slack_pu=float(half),
            )


def run(traces, plant, stand, search):
    def hold(x, u):
        at, times = interval._hold(x, u, 0.0)
        return at(H), np.max(np.abs([at(t) for t in times]), axis=0)

    def choose(x, fixed):
        return next(((r["holds"], r["best_code"]) for r in search(x, fixed) if r["half"]), (-1, -1))

    theta = list(_angles(plant, traces["shaft_seed"]))
    return list(_rows(traces, theta, lambda d, y: _forward(stand, d, y), choose, hold))


def _cover(rows):
    """All three branches must use the same complete partition of recorded angles."""
    angles, segments = {}, {}
    for r in rows:
        k = r["start_tick"]
        for i, c in enumerate(("theta_km3_rad", "theta_km2_rad", "theta_km1_rad", "theta_k_rad")):
            if angles.setdefault(k-3+i, r[c]) != r[c]:
                raise ValueError("inconsistent encoder angles")
        segments.setdefault((k, r["mode"]), []).append((r["phase_lo"], r["phase_hi"]))
    cuts = sorted({0., 1., *((-v*P/tau) % 1 for v in angles.values())})
    cells = list(zip(cuts[:-1], cuts[1:], strict=True))
    if (set(angles) != set(range(10, 15))
            or segments != {k: cells for k in ((13, 1), (13, 2), (14, 1))}):
        raise ValueError("encoder phase partition gap, overlap or mismatch")


def verify(traces, g, phi, reference, exact_hold, check):
    _cover(traces["shaft_encoder"])
    # Angle from rigid displacement and shaft twist. RK4 is exact on the
    # constant-acceleration rigid subsystem within each hold.
    mean = 0.0
    theta = []
    for k, r in enumerate(traces["shaft_seed"][:15]):
        if k >= 10:
            theta.append((mean + 0.0026 * r["shaft_pu"] / 2) * tau * 1450 / 60)
        mean += H * ((r["w1_pu"] + r["w2_pu"]) / 2 + H * r["queued_pu"] / (4 * 0.203))

    def choose(x, fixed):
        for n in range(9):
            ref = reference(x, fixed, n, phi)
            if ref["half"]:
                return n, int(ref["best_code"])
            if not ref["safe"]:
                break
        return -1, -1

    rows = _rows(
        traces,
        theta,
        lambda d, y: _backward(g, d, y),
        choose,
        lambda x, u: exact_hold(g, phi, x, u),
        audit=True,
    )
    for actual, want in zip(traces["shaft_encoder"], rows, strict=True):
        check(actual, **want)
        # Independently require a constant floor over the full logged half-open cell.
        # Use the stored native angles here, since tiny integration differences move cuts.
        values = [
            actual[c] * P / tau
            for c in ("theta_km3_rad", "theta_km2_rad", "theta_km1_rad", "theta_k_rad")
        ]
        lo, hi = actual["phase_lo"], actual["phase_hi"]
        if not 0 <= lo < hi <= 1 or any(lo < (-v) % 1 < hi for v in values):
            raise ValueError("encoder phase straddles a count boundary")


def summary(rows):
    def counts(r):
        valid = r["selected_holds"] >= 0
        safe = valid and r["true_safe_slack_pu"] >= 0
        return np.array([valid, safe, safe and r["true_half_slack_pu"] >= 0], dtype=int)

    names = ("selected", "safe", "half")
    branches = {}
    for k, i, label in ((13, 1, "k13_queued"), (13, 2, "k13_retain"), (14, 1, "k14_queued")):
        widths = sum(
            (r["phase_hi"] - r["phase_lo"]) * counts(r)
            for r in rows
            if (r["start_tick"], r["mode"]) == (k, i)
        )
        branches[label] = {n + "_width": float(v) for n, v in zip(names, widths, strict=True)}
    return dict(
        intervals=len(rows) // 3,
        rows=len(rows),
        branches=branches,
        max_naive_r_pu=max(r["naive_r_pu"] for r in rows),
        max_mean_r_pu=max(r["mean_r_pu"] for r in rows),
        max_encoder_r_pu=max(r["encoder_r_pu"] for r in rows),
        one_count_ok=int(sum(r["one_count_ok"] for r in rows)),
        **dict(zip(names, map(int, sum(map(counts, rows))), strict=True)),
    )
