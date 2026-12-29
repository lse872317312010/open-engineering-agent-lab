"""Frozen six-node identification under matched power, initial-state and RC shifts."""

from itertools import product
from math import fsum, sqrt

import numpy as np

from experiments.track_f_supplement.thermal import TA, B, H, S, identify, peak, profile, rollout
from oeal import refined_thermal as rc

# Synthetic SI challenges only. The two boundary temperatures start identically.
COLD, HOT = (TA,) * 6, (55, 45, TA, 65, 40, TA)
RATIOS = ((1, 1), (1.25, 1), (1, .75), (1.25, .75))
CASES = [(COLD, (1, 1)), *product((COLD, HOT), RATIOS)]
TRAIN = np.repeat(np.diag([18., 12, 24, 4, 12, 16]), 2, axis=0)
TRAIN[1::2] *= .5
TEST = np.repeat([
    [10, 4, 1, 2, 1, .5], [26, 5, 0, 6, 1, 0], [3, 8, 1, 0, 0, 1],
    [35, 16, 0, 10, 1, 0], [0] * 6, [20, 8, 2, 5, 2, 1],
    [30, 10, 1, 8, 2, 1], [3, 2, 0, 0, 0, 0],
], 6, axis=0)
TRAIN.flags.writeable = TEST.flags.writeable = False
MODES = ("measured", "blind")
PRED = [f"{op}_{mode}" for mode in MODES for op in ("tnn", "oltem", "known", "hold")]
UNITS = {
    "time_s": "s", "next_time_s": "s", "profile": "1",
    "capacity_ratio": "1", "conductance_ratio": "1",
    **{f"power_{n}_w": "W" for n in rc.NAMES},
    **{f"{k}_{n}_c": "degC" for k in ("start", "next") for n in rc.NAMES},
    **{f"{k}_{rc.NAMES[i]}_c": "degC" for k in PRED for i in S},
}


def _native(initial, c, g):
    # c C T' = P - g G (T - TA). Scale time and watts, including both ambient links.
    plant = rc.ThermalNetwork(H * g / c, TA)
    plant.temperatures = np.array(initial, dtype=float)
    return np.vstack([initial, *(plant.advance(p / g) for p in TEST)])


def _predictions(caps, lap, p, boundary, initial, c, g):
    for seed in (initial, np.full(4, TA)):
        for label in ("tnn", "oltem"):
            yield rollout(label, caps, lap, p, boundary, seed)
        # Known factors isolate Euler error from mismatch. No held-out fitting.
        yield rollout("oltem", c * caps, g * lap, p, boundary, seed)
        yield np.tile(seed, (len(p), 1))


def run():
    train = profile(COLD, TRAIN, 1)
    _, _, lap, caps, scale, cond = identify(train, TRAIN)
    if max(peak(caps - rc.CAPACITIES), peak(lap - rc.ThermalNetwork().conductance)) > 1e-8:
        raise ValueError("thermal training mismatch")
    rows, profiles, pooled = [], {}, []
    for i, (initial, (c, g)) in enumerate(CASES):
        p, z = (TEST, _native(initial, c, g)) if i else (TRAIN, train)
        y = list(_predictions(caps, lap, p, z[:-1, B], z[0, S], c, g))
        scores = {}
        if i:
            errors = np.array(y) - z[1:, S]
            pooled.append(errors)
            scores = {k: float(np.sqrt(np.mean(x*x))) for k, x in zip(PRED, errors, strict=True)}
        label = ("热启动" if initial == HOT else "冷启动") + f" C×{c} G×{g}"
        profiles[str(i)] = dict(label=label if i else "独立定标", initial_c=list(initial),
                                capacity_ratio=c, conductance_ratio=g, scored=bool(i),
                                steps=len(p), rmse_k=scores)
        clock = H*np.arange(len(p))
        values = np.column_stack((clock, clock + H, np.tile([i, c, g], (len(p), 1)),
                                  p, z[:-1], z[1:], *y))
        rows.extend(dict(zip(UNITS, map(float, r), strict=True)) for r in values)
    rmse = np.sqrt(np.mean(np.square(pooled), axis=(0, 2, 3)))
    return rows, dict(
        units=UNITS.copy(), profiles=profiles, metrics={
            **{k+"_rmse_k": float(r) for k, r in zip(PRED, rmse, strict=True)},
            "train_condition": cond, "holdout_intervals": len(TEST)*(len(CASES)-1),
        },
        protocol="合成六节点。组 0 单独识别并冻结，组 1–8 共用变功率输入。"
                 "每组从 0 s 起，0.5 s 保持功率。用 k 时刻实测壳体和散热器温度，"
                 "在 k+1 评分四个内部温度。测量初值或按 25 °C 盲启。"
                 "known 仅给定真实参数倍数，hold 保持初值。两种论文端口共用热平衡，"
                 "无作者权重，不能据此比较原模型优劣。",
        node_order=list(rc.NAMES), ambient_c=TA, train_power_max_w=scale.tolist(),
        capacities_j_per_k=caps.tolist(), conductance_w_per_k=lap.tolist(),
    )


def _modal(c, g):
    """Independent ZOH via grounded incidence and a symmetric thermal eigenproblem."""
    eye = np.eye(6)
    lap = sum(np.outer(eye[i]-eye[j], eye[i]-eye[j])/r for i, j, r in rc.LINKS)
    for i, r in rc.AMBIENT_LINKS:
        lap[i, i] += 1/r
    cap = c*rc.CAPACITIES
    w, u = np.linalg.eigh(g*lap/np.sqrt(np.outer(cap, cap)))
    v = u/np.sqrt(cap[:, None])
    a = (v*np.exp(-w*H)) @ v.T * cap
    b = (v*(-np.expm1(-w*H)/w)) @ v.T
    return a, b, lap


def verify(rows):
    """Decode numeric rows, recheck clocks, independent modal truth and SI recurrences."""
    if (len(rows) != len(TRAIN) + len(TEST)*(len(CASES)-1)
            or any(list(row) != list(UNITS) for row in rows)):
        raise ValueError("thermal inventory")
    values = np.array([list(r.values()) for r in rows], dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("thermal nonfinite")
    worst, errors = np.zeros(4), {k: [] for k in PRED}
    offset = 0
    for i, (initial, (c, g)) in enumerate(CASES):
        power = TEST if i else TRAIN
        v = values[offset:offset+len(power)]
        offset += len(v)
        p, start, end = v[:, 5:11], v[:, 11:17], v[:, 17:23]
        if not (np.array_equal(v[:, 0], np.arange(len(v))/2)
                and np.array_equal(v[:, 1], v[:, 0]+.5)
                and np.all(v[:, 2:5] == [i, c, g]) and np.array_equal(p, power)
                and np.array_equal(start[0], initial) and np.array_equal(start[1:], end[:-1])):
            raise ValueError("thermal split, schedule or initial state")
        a, b, lap = _modal(c, g)
        worst[0] = max(worst[0], peak((start-TA) @ a.T + p @ b.T + TA - end))
        if not i:
            # Invert unscaled training temperatures and watts independently.
            design = np.c_[start-TA, p]
            fit, _, rank, _ = np.linalg.lstsq(design, end-TA, rcond=None)
            if rank != 12:
                raise ValueError("thermal rank")
            worst[1:3] = peak(fit[:6].T-a), peak(fit[6:].T-b)
        for j, key in enumerate(PRED):
            pred = v[:, 23+4*j:27+4*j]
            seed = start[0, S] if key.endswith("measured") else np.full(4, TA)
            ref = np.tile(seed, (len(v), 1))
            if not key.startswith("hold"):
                # Propagate from the initial seed and the two observed boundaries only.
                cc, gg = (c, g) if key.startswith("known") else (1, 1)
                x = np.empty(6)
                x[S] = seed
                for step, q in enumerate(p):
                    x[B] = start[step, B]
                    x += .5*(q - gg*lap @ (x-TA))/(cc*rc.CAPACITIES)
                    ref[step] = x[S]
            worst[3] = max(worst[3], peak(ref-pred))
            if i:
                errors[key].extend((ref - end[:, S]).ravel())
    if not np.all(worst < [1e-10, 1e-8, 1e-8, 1e-8]):
        raise ValueError("thermal native truth, calibration or frozen rollout")
    return dict(modal_k=float(worst[0]), fit_transition=float(worst[1]),
                fit_power_k_per_w=float(worst[2]), rollout_k=float(worst[3]),
                **{k+"_rmse_k": sqrt(fsum(x*x for x in e)/len(e)) for k, e in errors.items()})
