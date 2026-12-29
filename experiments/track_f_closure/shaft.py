"""Finite-word coast entry for Wróbel's undamped stand under the OEAL stress prefix."""

from itertools import product
from math import cos, factorial, floor, isfinite, pi, sin, sqrt, tau

import numpy as np

from benchmarks.track_f_synthetic import MOVES, H
from experiments.track_f.audit import bound_inputs
from experiments.track_f.wrobel.model import Mechanics
from experiments.track_f_engineering import drive
from experiments.track_f_shaft import control, interval
from oeal.studies import signal_unit

from . import encoder

ROOTS = (13, 14, 15, 18)
MODES = ("immediate", "queued", "retain")
N, STOP = 8, 80
T, TC = 0.203, 0.0026
F = sqrt(2 / (T * TC))
LIMIT, HALF, EPS = 0.6, 0.3, 1e-10
LEVELS = np.array(MOVES)
STATE = ("w1_pu", "w2_pu", "shaft_pu")


def _seed(raw, outcome):
    stop = outcome["rejection"]
    if (stop["tick"], len(raw), stop["load_pu"]) != (18, 18, 0.0) or any(r["load_pu"] for r in raw):
        raise ValueError("expected the zero-load delayed stress prefix")
    x = [0.0, 0.0, 0.0]
    for k, r in enumerate([*raw, None]):
        q = stop["unserved_queue_pu"][1] if r is None else r["mpc_applied_pu"]
        yield dict(
            tick=k,
            time_s=k * H,
            queued_pu=float(q),
            accepted=int(r is not None),
            issued_pu=0.0 if r is None else float(r["mpc_command_pu"]),
            **dict(zip(STATE, map(float, x), strict=True)),
        )
        if r is not None:
            x = [r["mpc_" + s] for s in STATE]


def _search(x, locked):
    """All words, preserving full prefixes even for the sampled-only comparison."""
    z = np.array([complex(x[2], (x[1] - x[0]) / (TC * F))])
    rho = complex(cos(H * F), sin(H * F))
    sampled = peak = abs(z.real)
    code = np.array([0])
    # The motor term (1-rho)*u/2 adds at most sin(F H/2) per full or partial
    # hold. Thus both speeds are bounded even on paths failing the shaft test.
    swing = abs(z[0]) + N * sin(F * H / 2)
    speed = abs(x[0] + x[1]) / 2 + N * H / (2 * T) + TC * F * swing / 2
    if speed >= 0.8 or not 0 < H * F < pi / 2 or any(u not in MOVES for u in locked):
        raise ValueError("speed or single-extremum reduction unavailable")
    for h in range(N + 1):
        if h:
            actions = np.array(locked[h - 1 : h]) if h <= len(locked) else LEVELS
            code = np.repeat(code, len(actions)) * 5 + np.tile(
                np.searchsorted(LEVELS, actions), len(z)
            )
            center = np.tile(actions / 2, len(z))
            old = np.repeat(z, len(actions))
            z = (old - center) * rho + center
            # d(shaft)/dt = -F Im(z). A sign change picks the only interior
            # extremum, with sign about the center fixed by the left endpoint.
            extreme = center + np.copysign(abs(old - center), old.real - center)
            interior = np.where(old.imag * z.imag < 0, abs(extreme), 0.0)
            sampled = np.maximum(np.repeat(sampled, len(actions)), abs(z.real))
            peak = np.maximum(np.repeat(peak, len(actions)), np.maximum(interior, abs(z.real)))
        radius = abs(z)
        safe = peak < LIMIT
        ready = safe & (h >= len(locked))
        if (
            np.any(abs(peak - LIMIT) < EPS)
            or np.any(abs(sampled - LIMIT) < EPS)
            or np.any(ready & (np.minimum(abs(radius - LIMIT), abs(radius - HALF)) < EPS))
        ):
            raise ValueError("unresolved boundary in finite-word search")
        j = np.argmin(np.where(safe, radius, np.inf))
        hidden = np.flatnonzero((sampled < LIMIT) & ~safe)
        yield dict(
            holds=h,
            words=len(z),
            sampled=int(np.count_nonzero(sampled < LIMIT)),
            safe=int(np.count_nonzero(safe)),
            neutral=int(np.count_nonzero(ready & (radius < LIMIT))),
            half=int(np.count_nonzero(ready & (radius < HALF))),
            min_peak_pu=float(peak.min()),
            hidden_code=int(code[hidden[0]]) if len(hidden) else -1,
            hidden_peak_pu=float(peak[hidden[0]]) if len(hidden) else 0.0,
            best_code=int(code[j]) if safe[j] else -1,
            best_radius_pu=float(radius[j]) if safe[j] else 0.0,
        )
        if not safe.any():
            return


def _native(plant, x, k, mode, winner):
    h = winner["holds"]
    word = [MOVES[winner["best_code"] // 5**j % 5] for j in reversed(range(h))]
    seq = word + [0.0] * (STOP - k - h + 1)
    si = plant.to_si([*x, 0.0])
    for j, u in enumerate(seq[:-1]):
        # The first delayed hold is immutable. Issue zero on the final recovery
        # hold so the next pending input is already neutral at the terminal state.
        issued = seq[j + int(mode != 0)]
        for _ in range(10):
            si = plant.advance(si, u, 0.0, H / 10)
        y = plant.from_si(si, 0.0)[:3]
        at, times = interval._hold(x, u, 0.0)
        peak = np.max(np.abs([at(t) for t in times]), axis=0)
        x = at(H)
        yield dict(
            start_tick=k,
            mode=mode,
            tick=k + j,
            time_s=(k + j) * H,
            next_time_s=(k + j + 1) * H,
            coasting=int(j >= h),
            applied_pu=u,
            issued_pu=issued,
            load_pu=0.0,
            **dict(zip(STATE, map(float, y), strict=True)),
            motor_rad_s=float(si[1]),
            load_rad_s=float(si[3]),
            twist_rad=float(si[0] - si[2]),
            shaft_nm=float(y[2] * plant.torque),
            coast_radius_pu=float(np.hypot(y[2], (y[0] - y[1]) / (TC * F))),
            peak_shaft_pu=float(peak[2]),
            peak_speed_pu=float(max(peak[:2])),
        )


def _sensing(k, mode, seeds, stand, old, fixed, winner, word):
    y = [seeds[i]["w1_pu"] for i in (k - 2, k - 1, k)]
    inputs = [seeds[i]["queued_pu"] for i in (k - 2, k - 1)]
    causal = stand.estimate(y, inputs)[:3]
    choice = next((r for r in _search(causal, fixed) if r["half"]), None)
    # Convex functions of bounded reading errors attain maxima at a corner.
    corners = stand.lift @ np.array(list(product((-1.0, 1.0), repeat=3))).T

    def error(delta):
        a, b, s = delta
        return float(np.max(np.hypot(s, (a - b) / (TC * F)))), float(np.max(abs(a + b) / 2))

    gr, gm = error(corners)
    x = causal
    shaft = speed = 0.0
    for u in word:
        at, times = interval._hold(x, u, 0.0)
        a, b, s = np.max(abs(np.array([at(t) for t in times])), axis=0)
        shaft, speed = max(shaft, s), max(speed, a, b)
        x = at(H)
    radius, mean = error(x)
    ms, mr = LIMIT - shaft, HALF - radius
    mv = 0.8 - max(speed, mean + TC * F * radius / 2)
    budget = min((min(ms, mr) - EPS) / gr, (mv - EPS) / (gm + TC * F * gr / 2))
    # True-state errors are retrospective. The budget only uses motor readings.
    truth = np.array([seeds[k][s] for s in STATE])
    key = (k, mode, winner["holds"], winner["best_code"])
    errors = (error(old[:3] - truth), error(causal - truth))
    return _sense_row(
        key,
        (y, inputs),
        (old, causal),
        errors,
        (gr, gm),
        (ms, mr, mv),
        max(0.0, floor(budget * 1e9) / 1e9),
        choice,
    )


def _sense_row(key, history, states, errors, gains, slack, budget, choice):
    # Shared numeric field layout.
    k, mode, h, code = key
    y, inputs = history
    old, causal = states
    legacy_error, causal_error = errors
    gr, gm = gains
    shaft, terminal, speed = slack
    selected = (choice["holds"], int(choice["best_code"])) if choice else (-1, -1)
    return dict(
        start_tick=k,
        time_s=k * H,
        mode=mode,
        holds=h,
        best_code=code,
        motor_km2_pu=y[0],
        motor_km1_pu=y[1],
        motor_k_pu=y[2],
        applied_km2_pu=inputs[0],
        applied_km1_pu=inputs[1],
        **{"legacy_" + s: float(v) for s, v in zip((*STATE, "load_pu"), old, strict=True)},
        **{"causal_" + s: float(v) for s, v in zip(STATE, causal, strict=True)},
        legacy_r_pu=legacy_error[0],
        legacy_e_pu=legacy_error[1],
        causal_r_pu=causal_error[0],
        causal_e_pu=causal_error[1],
        radial_gain=gr,
        mean_gain=gm,
        shaft_slack_pu=float(shaft),
        terminal_slack_pu=float(terminal),
        speed_slack_pu=float(speed),
        noise_bound_pu=budget,
        causal_holds=selected[0],
        causal_code=selected[1],
        same_word=int(selected == (h, code)),
    )


def run():
    table = bound_inputs("wrobel")[2]["stand"]
    plant, stand = Mechanics(table), control.Stand(table)
    raw, outcome = drive._trial(1, 1, plant)
    seeds = list(_seed(raw, outcome))
    reach, native, sensing = [], [], []
    for k in ROOTS:
        start = seeds[k]
        x = [start[s] for s in STATE]
        for mode in range(2 + start["accepted"]):
            locked = [start["queued_pu"], start["issued_pu"]][:mode]
            rows = [
                dict(start_tick=k, mode=mode, end_s=(k + r["holds"]) * H, **r)
                for r in _search(x, locked)
            ]
            reach.extend(rows)
            winner = next((r for r in rows if r["half"]), None)
            if winner:
                branch = list(_native(plant, x, k, mode, winner))
                native.extend(branch)
                if mode:
                    old = np.array([raw[k]["mpc_est_" + s] for s in (*STATE, "load_pu")])
                    word = [r["applied_pu"] for r in branch[: winner["holds"]]]
                    sensing.append(_sensing(k, mode, seeds, stand, old, locked, winner, word))
    traces = dict(shaft_seed=seeds, shaft_reach=reach, shaft_native=native, shaft_sensing=sensing)
    traces["shaft_encoder"] = encoder.run(traces, plant, stand, _search)
    return traces, _describe(traces)


def _describe(traces):
    profile, _, evidence = bound_inputs("wrobel")
    reach, native = traces["shaft_reach"], traces["shaft_native"]
    branches = {}
    for k in ROOTS:
        for i, name in enumerate(MODES):
            rows = [r for r in reach if (r["start_tick"], r["mode"]) == (k, i)]
            if not rows:
                continue
            branches[f"k{k}_{name}"] = {
                field + "_holds": next((int(r["holds"]) for r in rows if r[field]), -1)
                for field in ("neutral", "half")
            }
            branches[f"k{k}_{name}"]["empty_holds"] = next(
                (int(r["holds"]) for r in rows if not r["safe"]), -1
            )
    metrics = dict(
        branches=branches,
        encoder=encoder.summary(traces["shaft_encoder"]),
        sensing_cases=len(traces["shaft_sensing"]),
        same_words=sum(r["same_word"] for r in traces["shaft_sensing"]),
        min_noise_bound_pu=min(r["noise_bound_pu"] for r in traces["shaft_sensing"]),
        native_holds=len(native),
        recovered=sum(v["half_holds"] >= 0 for v in branches.values()),
        peak_shaft_pu=max(r["peak_shaft_pu"] for r in native),
        peak_speed_pu=max(r["peak_speed_pu"] for r in native),
    )
    parameters = dict(
        stand=evidence["stand"],
        tick_s=H,
        substeps=10,
        levels_pu=list(MOVES),
        mode_order=list(MODES),
        roots=list(ROOTS),
        window_holds=N,
        stop_before_tick=STOP,
        load_pu=0.0,
        speed_limit_pu=0.8,
        shaft_limit_pu=LIMIT,
        half_pu=HALF,
        numeric_guard_pu=EPS,
        sensing_source="experiments/track_f_shaft/control.py:Stand.estimate",
        encoder_counts_per_rev=encoder.P,
        one_count_pu=encoder.STEP,
    )

    def unit(c):
        if c.endswith(("_s", "_nm", "_rad")):
            return signal_unit(c)
        return "pu" if c.endswith("_pu") else "1"

    return dict(
        doi=evidence["doi"],
        scope="双惯量台架参数下，零负载时能否安全进入零驱动转矩保持状态。",
        sources=dict(
            notes="experiments/track_f/wrobel/source.md",
            equation="Eq. (1), §6, Table 3",
            source_sha256=profile["source_sha256"],
            input_sha256=profile["input_sha256"],
            stress="experiments/track_f_engineering/drive.py, stand_stress_d1",
            limits="benchmarks/track_f_synthetic.py, select_move",
            encoder="Energies 18 (2025) 6113 §6, 36,000 pulses. Table 3, 1450 rpm.",
        ),
        parameters=parameters,
        metrics=metrics,
        units={s: {c: unit(c) for c in data[0]} for s, data in traces.items()},
        protocol="种子取原仿真决策前状态。拒绝拍的 issued_pu=0 仅占位。"
        "三种模式分别为立即施加、先执行在途量 q、依次执行 q 和原指令。"
        "每层 h 含固定前缀，余下各拍独立选五级指令，最多八拍。"
        "从初态起检查，sampled 仅计端点合格数，safe 计全程合格数，后者为零就停止。"
        "neutral 和 half 要求已完成固定前缀、下一拍起驱动转矩恒零，"
        "且轴矩余振振幅 R 分别不超过 0.6、0.3 pu。"
        "ω²=2/(T Tc)，R²=s²+T(w1−w2)²/(2 Tc)。零负载、零驱动时 R 和平均转速 m 守恒，"
        "转速绝对值上界为 |m|+Tc ω R/2。每拍内 R 和 |m| 增量至多为 sin(ωH/2) 和 H/(2T)。"
        "min_peak_pu 为该层最低全程轴矩绝对峰值。best_code 为全程合格且 R 最小的序列，"
        "hidden_code 为首条仅端点合格的序列。编码按五级升序取 0 至 4，五进制高位先行，"
        "左补零至 h 位。编码 −1 表示缺失，对应峰值或振幅以零占位。拍数 −1 表示未观察到。"
        "原生仿真只执行最早达到 half 的最小 R 序列，再以零转矩保持到第 80 拍前。"
        "第 k 拍施加，k+1 读取状态。延迟模式指令下一拍生效，末条零指令未执行。"
        "coast_radius_pu 按 RK4 端点计算，拍内峰值从分支初态连续解析复算。"
        "测速仅检查延迟且达到 half 的分支。用 k−2 至 k 的三次电机转速和过去两次施加量"
        "反演当前状态。causal_code 为以反演状态独立重选的指令编码。"
        "保持原序列时，误差 z=Δs+i(Δw2−Δw1)/(Tc ω) 只旋转，平均速度误差也守恒。"
        "r=|z|、e=|Δm| 仅为事后真值诊断。三次读数各误差不超过 δ 时，"
        "单位误差立方体八个顶点给出 r≤radial_gain·δ、e≤mean_gain·δ。"
        "用反演中心计算原序列全程轴矩、终端余振及含滑行的速度余量。三者各扣 1e−10 pu，"
        "前两项除以径向增益，末项除以平均增益加 Tc ω/2 倍径向增益，"
        "取最小后向下截到 1e−9 pu 得 noise_bound_pu。"
        "编码器以零初态的原生电机角 θ 计算 floor(36000 θ/(2π)+φ)，"
        "共用相位取左闭右开区间，pulses 为相邻计数差，宽度不代表概率。"
        "window_delta 是区间平均与右端速度最大差。naive_r、mean_r、encoder_r "
        "分别为平均错作端点、均值校正、校正且量化的径向误差，"
        "quant_added_r 只计量化影响。fixed_slack 为量化估计下原序列最小余量，"
        "fixed_noise 用平均测量矩阵计算逐读数充分界，不足一个计数不等于实际越限。"
        "selected 为量化反演重选，八拍内无解记 −1，真值余量以零占位。"
        "有解才用真状态解析检查重选序列和滑行的工程约束及附加余振目标。",
        limitations=[
            "转速 ±0.8、轴矩 ±0.6 pu 均取 OEAL 合成基准。半限值是附加工程目标。",
            "每转 36000 计数和 5 ms 差分窗是理想化假设。未推定台架倍频、测速方法或时钟。",
            "假定真状态已知、无噪声、无阻尼且负载恒零。未跨越第 80 拍负载阶跃。",
            "数值穷举限于给定历史、固定前缀、五级转矩与保持周期。"
            "初态越限只排除从该刻起全程合格，未判断此后能否重返安全区。",
            "论文提供双惯量方程和台架参数。未恢复作者控制器，未作硬件验证。",
            "三点反演是零负载工程参考。测速界针对精确模型和已知输入下的固定序列，"
            "不保证加噪后选词不变，不涵盖模型或积分误差，未作传感器验收。",
        ],
    )


def _reference(x, locked, h, phi):
    # Directly enumerate words by their free base-5 suffix. Recompute from the
    # initial state at each depth. The phase gives interior shaft extrema.
    fixed = locked[:h]
    n = 5 ** (h - len(fixed))
    words = np.arange(n)
    y = np.tile(x, (n, 1))
    sample = peak = abs(y[:, 2])
    max_speed = abs(y[:, :2]).max(axis=1)
    base = 0
    for j in range(h):
        if j < len(fixed):
            u = fixed[j]
            base = 5 * base + MOVES.index(u)
        else:
            u = LEVELS[(words // 5 ** (h - 1 - j)) % 5]
        a = y[:, 2] - u / 2
        b = (y[:, 0] - y[:, 1]) * sqrt(T / (2 * TC))
        t = np.arctan2(b, a) % pi
        inner = np.where(t < H * F, abs(u / 2 + a * np.cos(t) + b * np.sin(t)), 0.0)
        y = y @ phi[:, :3].T + np.expand_dims(u, -1) * phi[:, 3]
        max_speed = np.maximum(max_speed, abs(y[:, :2]).max(axis=1))
        sample = np.maximum(sample, abs(y[:, 2]))
        peak = np.maximum(peak, np.maximum(inner, abs(y[:, 2])))
    radius = np.sqrt(y[:, 2] ** 2 + T / (2 * TC) * (y[:, 0] - y[:, 1]) ** 2)
    sampled = (sample <= 0.6) & (max_speed <= 0.8)
    hidden = np.flatnonzero(sampled & (peak > 0.6))
    feasible = np.flatnonzero((peak <= 0.6) & (max_speed <= 0.8))
    terminal = feasible if h >= len(locked) else np.array([], dtype=int)
    coast_speed = abs(y[terminal, :2].mean(axis=1)) + sqrt(TC / (2 * T)) * radius[terminal]
    valid = radius[terminal][coast_speed <= 0.8]
    winner = feasible[np.argmin(radius[feasible])] if len(feasible) else None
    return dict(
        words=n,
        sampled=np.count_nonzero(sampled),
        safe=len(feasible),
        neutral=np.count_nonzero(valid <= 0.6),
        half=np.count_nonzero(valid <= 0.3),
        min_peak_pu=peak.min(),
        hidden_code=base * n + hidden[0] if len(hidden) else -1,
        hidden_peak_pu=peak[hidden[0]] if len(hidden) else 0.0,
        best_code=-1 if winner is None else base * n + winner,
        best_radius_pu=0.0 if winner is None else radius[winner],
    )


def verify(traces, report):
    """Check the old decision clock, each constrained layer and every accepted native branch."""
    from scipy.linalg import expm

    if set(traces) != {
        "shaft_seed",
        "shaft_reach",
        "shaft_native",
        "shaft_sensing",
        "shaft_encoder",
    }:
        raise ValueError("wrong shaft inventory")
    err = drift = 0.0
    words = 0

    def check(record, **values):
        nonlocal err
        if list(record) != list(values):
            raise ValueError("wrong shaft columns")
        for name, want in values.items():
            gap = float(abs(record[name] - want))
            tol = 2e-11 if name.endswith(("_pu", "_nm", "_rad", "_rad_s", "_gain")) else 0.0
            if name in ("phase_lo", "phase_hi"):
                tol = 2e-11
            if name in ("queued_pu", "issued_pu", "applied_pu", "load_pu", "noise_bound_pu"):
                tol = 0.0
            if not isfinite(gap) or gap > tol:
                raise ValueError("shaft mismatch: " + name)
            err = max(err, gap)

    # Augmented Eq. (1) with constant command, zero load. Check RK4 through
    # the polynomial of the generator, independent of the SI joint integrator.
    g = np.array(
        [
            [0.0, 0.0, -1 / 0.203, 1 / 0.203],
            [0.0, 0.0, 1 / 0.203, 0.0],
            [1 / 0.0026, -1 / 0.0026, 0.0, 0.0],
            [0.0] * 4,
        ]
    )
    phi = expm(0.005 * g)[:3]
    rk = np.linalg.matrix_power(
        sum(np.linalg.matrix_power(0.0005 * g, i) / factorial(i) for i in range(5)), 10
    )[:3]
    seeds = traces["shaft_seed"]
    legacy = []
    bank = np.array([[0.0, 0.0, m, m] for m in (-0.3, 0.0, 0.3)])
    costs = np.full(3, 0.01)
    x, q = np.zeros(3), 0.0
    for k, seed in zip(range(19), seeds, strict=True):
        legacy.append(drive.ref._weights(costs) @ bank)
        chosen = drive._reference(legacy[-1], 0.0 if k < 8 else 0.2, q)
        if (chosen is None) != (k == 18):
            raise ValueError("wrong legacy stop")
        check(
            seed,
            tick=k,
            time_s=k * 0.005,
            queued_pu=q,
            accepted=int(k < 18),
            issued_pu=0.0 if chosen is None else chosen[0],
            **dict(zip(STATE, x, strict=True)),
        )
        if chosen is not None:
            costs = 0.97 * costs + 0.03 * abs(x[0] - bank[:, 0]) + 1e-9
            bank = drive.ref._bank(bank, q, x[0])
            x, q = rk @ [*x, q], chosen[0]

    omega = tau * 1450 / 60
    layers = iter(traces["shaft_reach"])
    actual = iter(traces["shaft_native"])
    readings = iter(traces["shaft_sensing"])
    for k in (13, 14, 15, 18):
        seed = seeds[k]
        x = [seed[c] for c in STATE]
        if max(map(abs, x[:2])) + 8 * 0.005 * 1.6 / 0.203 >= 0.8:
            raise ValueError("speed cap needs a separate test")
        for mode in range(2 if k == 18 else 3):
            fixed = [seed["queued_pu"], seed["issued_pu"]][:mode]
            winner = None
            for h in range(9):
                ref = _reference(x, fixed, h, phi)
                check(
                    next(layers, {}), start_tick=k, mode=mode, end_s=(k + h) * 0.005, holds=h, **ref
                )
                words += ref["words"]
                if ref["half"] and winner is None:
                    winner = h, int(ref["best_code"])
                if not ref["safe"]:
                    break
            if winner is None:
                continue
            h, code = winner
            plan = [0.0] * (81 - k)
            for i in range(h - 1, -1, -1):
                code, digit = divmod(code, 5)
                plan[i] = 0.5 * digit - 1
            if plan[:mode] != fixed or code:
                raise ValueError("recovery violates committed commands")
            if mode:
                expected = _audit_sensing(k, mode, seeds, legacy[k], plan[:h], winner[1], g, phi)
                check(next(readings, {}), **expected)
            y = exact = np.array(x)
            for j in range(80 - k):
                u = plan[j]
                y = rk @ [*y, u]
                end, peak = _exact_hold(g, phi, exact, u)
                drift = max(drift, float(max(abs(y - end))))
                if (
                    max(peak[:2]) >= 0.8
                    or peak[2] >= 0.6
                    or (
                        j + 1 >= h
                        and max(np.hypot(s, (a - b) / (TC * F)) for a, b, s in (y, end)) >= 0.3
                    )
                ):
                    raise ValueError("unsafe branch or coast")
                check(
                    next(actual, {}),
                    start_tick=k,
                    mode=mode,
                    tick=k + j,
                    time_s=(k + j) * 0.005,
                    next_time_s=(k + j + 1) * 0.005,
                    coasting=int(j >= h),
                    applied_pu=u,
                    issued_pu=plan[j] if not mode else plan[j + 1],
                    load_pu=0.0,
                    **dict(zip(STATE, y, strict=True)),
                    motor_rad_s=y[0] * omega,
                    load_rad_s=y[1] * omega,
                    twist_rad=0.0026 * omega * y[2],
                    shaft_nm=y[2] * 0.0044 * omega / 0.203,
                    coast_radius_pu=np.hypot(y[2], (y[0] - y[1]) * sqrt(0.203 / (2 * 0.0026))),
                    peak_shaft_pu=peak[2],
                    peak_speed_pu=max(peak[:2]),
                )
                exact = end
    encoder.verify(traces, g, phi, _reference, _exact_hold, check)
    if (
        next(actual, None) is not None
        or next(layers, None) is not None
        or next(readings, None) is not None
        or drift > 1e-6
        or report != _describe(traces)
    ):
        raise ValueError("shaft replay coverage, drift or report")
    return dict(words_by_depth=words, max_field_error=err, max_native_vs_exact_pu=drift)


def _exact_hold(g, phi, exact, u):
    from scipy.linalg import expm

    # Speeds are stationary at shaft = u or 0. For the shaft itself,
    # the derivative vanishes at angle atan2(B,A) modulo pi.
    a, b = exact[2] - u / 2, (exact[0] - exact[1]) / (TC * F)
    phase = np.arctan2(b, a)
    angles = [phase % pi]
    amp = np.hypot(a, b)
    if amp and abs(u / 2) <= amp:
        for value in (-u / 2, u / 2):
            d = np.arccos(value / amp)
            angles.extend(((phase - d) % tau, (phase + d) % tau))
    vec = [*exact, u]
    end = phi @ vec
    points = [expm(g * (angle / F))[:3] @ vec for angle in angles if 0 < angle < F * H]
    return end, np.max(abs(np.array([exact, end, *points])), axis=0)


def _audit_sensing(k, mode, seeds, old, word, code, g, phi):
    # Back-propagate the present state twice, independently of Stand.lift.
    y = [r["w1_pu"] for r in seeds[k - 2 : k + 1]]
    u, v = [r["issued_pu"] for r in seeds[k - 3 : k - 1]]
    rev = np.linalg.inv(phi[:, :3])
    c = rev @ phi[:, 3]
    obs = np.vstack([(rev @ rev)[0], rev[0], [1.0, 0.0, 0.0]])
    causal = np.linalg.solve(obs, y + np.array([c[0] * u + (rev @ c)[0] * v, c[0] * v, 0.0]))

    def errors(x):
        a, b, s = x
        return sqrt(s * s + 0.203 / (2 * 0.0026) * (a - b) ** 2), abs(a + b) / 2

    # Four antipodal vertex pairs, and the exact scalar row-sum gain.
    gr = max(errors(np.linalg.solve(obs, [1, a, b]))[0] for a, b in product((-1, 1), repeat=2))
    gm = np.linalg.norm(np.linalg.solve(obs.T, [0.5, 0.5, 0.0]), ord=1)
    choice = None
    for n in range(9):
        ref = _reference(causal, word[:mode], n, phi)
        if ref["half"]:
            choice = dict(holds=n, best_code=ref["best_code"])
            break
    x = causal
    peaks = np.zeros(3)
    for action in word:
        x, peak = _exact_hold(g, phi, x, action)
        peaks = np.maximum(peaks, peak)
    radius, mean = errors(x)
    swing = sqrt(0.0026 / (2 * 0.203))
    shaft, terminal = 0.6 - peaks[2], 0.3 - radius
    speed = 0.8 - max(*peaks[:2], mean + swing * radius)
    slack = np.array([shaft, terminal, speed]) - 1e-10
    gain = np.array([gr, gr, gm + swing * gr])
    delta = np.floor(np.min(slack / gain) * 1e9) / 1e9
    if delta <= 0 or np.any(delta * gain > slack):
        raise ValueError("nonpositive or unsupported sensing budget")
    truth = np.array([seeds[k][s] for s in STATE])
    key = (k, mode, len(word), code)
    residuals = (errors(old[:3] - truth), errors(causal - truth))
    return _sense_row(
        key,
        (y, [u, v]),
        (old, causal),
        residuals,
        (gr, gm),
        (shaft, terminal, speed),
        delta,
        choice,
    )
