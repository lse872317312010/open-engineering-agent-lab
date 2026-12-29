"""Additional bounded A/B tests. Consume immutable R2 samples without rerunning R2."""

import cmath
import csv
import math
import re
from dataclasses import replace

import numpy as np

from benchmarks import ab_hd as hd
from benchmarks import ab_hw as hw
from benchmarks import ab_lj as lj
from benchmarks import fang_timing_limits as f
from benchmarks import jiang_inverse_binding as j
from benchmarks import lan_adc as adc
from benchmarks import wang_rst_binding as w
from benchmarks.reproduce_hu_fscd import Case, advance_electrical
from oeal.algorithm_model import compile_model
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.foc import average_svpwm, decoupling_voltage
from oeal.models import PMSMState
from oeal.paper_source import ingest_source
from oeal.transforms import inverse_park


def data(folder, name):
    if not re.fullmatch(r"[A-Za-z0-9_-]+(?:\.[0-9]+)?", name):
        raise ValueError("unsafe CSV key")
    with (folder / (name + ".csv")).open(encoding="utf8", newline="") as stream:
        return list(csv.DictReader(stream, strict=True))


def fang(folder):
    # Small signal [i, predicted i, disturbance, prior command] about the same rotating hold.
    a = cmath.exp(complex(-f.RS / f.L, -f.W) * f.H)
    b = -math.expm1(-f.RS / f.L * f.H) / f.RS * cmath.exp(-2j * f.W * f.H)
    c = 1 - 1j * f.W * f.H
    p = np.array([c - f.B1, f.B1, -f.G, f.G])
    disturbance = np.array([-f.B2, f.B2, 1.0, 0.0])
    matrix = np.array([[a, 0, 0, b], p, disturbance, disturbance - c / f.G * p])
    state = np.array([0.0, 0.0, 0.0, 1 / f.G])
    pos, neg = (data(folder, "mfcc_" + s) for s in ("1", "-1"))
    start = next(k for k, r in enumerate(pos) if float(r["ref_q_a"]) != 0.0)
    step = [(float(r["iq_a"]) - float(s["iq_a"])) / 0.2 for r, s in zip(pos, neg, strict=True)]
    rows = []
    for delay in range(1, 513):
        k = start + delay
        sample = step[k] - step[k - 1]
        rows.append(
            dict(
                delay=delay,
                impulse=state[0].real,
                native=sample,
                abs_error=abs(state[0].real - sample),
            )
        )
        state = matrix @ state
    # Block-geometric tail for every frequency. Sum row 1-norm over a full block,
    # then contract the remaining state by ||M**128||_infinity at each boundary.
    block = 128
    norm = float(np.linalg.norm(np.linalg.matrix_power(matrix, block), np.inf))
    if norm >= 1:
        raise ValueError("no tail contraction")
    gain = math.fsum(
        np.linalg.norm(np.linalg.matrix_power(matrix, k)[0, :], 1) for k in range(block)
    )
    tail = float(gain * np.linalg.norm(state, np.inf) / (1 - norm))
    h = [r["impulse"] for r in rows]
    lower = 2 * abs(h[1]) - math.fsum(map(abs, h)) - tail
    threshold = (abs(math.fsum(h)) + tail) / math.sqrt(2)
    return dict(
        traces=dict(impulse=rows),
        metrics=dict(
            lower=float(lower),
            threshold=threshold,
            tail=tail,
            block_norm=norm,
            max_impulse_error=float(max(r["abs_error"] for r in rows)),
        ),
        method="用 R2 的正负阶跃交叉核对四状态脉冲响应。主项减其余绝对和及块范数尾界。",
        pending="仅限未饱和、发令角、前次指令反馈模型。浮点代数界，无法建立 −3 dB 等带宽基线。",
    )


def yuan(folder):
    traces, metrics = {}, {}
    for speed in (500, -500):
        for tag in ("short", "clear"):
            key = f"{speed}_{tag}"
            runs = [data(folder, key + "_" + mode) for mode in ("post", "junction")]
            rows = []
            # The readout in either implementation could be early or late by one tick.
            for k in range(1, len(runs[0]) - 1):
                row = dict(k=k)
                for port in ("stored", "raw", "sat"):
                    left, right = [
                        [
                            complex(float(r[port + "_d_v"]), float(r[port + "_q_v"]))
                            for r in run[k - 1 : k + 2]
                        ]
                        for run in runs
                    ]
                    row[port + "_min_v"] = min(abs(a - b) for a in left for b in right)
                rows.append(row)
            # Exploratory event-based readout requires the external clip flags only.
            flags = [int(float(r["voltage_limited"])) for r in runs[0]]
            event = next((k for k in range(1, len(flags) - 1) if all(flags[k - 1 : k + 2])), None)
            if speed == 500 and tag == "short":
                frozen = max(rows, key=lambda r: r["stored_min_v"])["k"]
            traces[key] = rows
            metrics[key] = dict(
                **rows[frozen - 1],
                noise_radius_v=rows[frozen - 1]["stored_min_v"] / 2,
                first_clipped_triplet=rows[event - 1] if event else None,
            )
    return dict(
        traces=traces,
        metrics=metrics,
        method="只用正转限幅选存储状态观测拍，冻结后检查反转及未限幅对照。"
        "两种实现各允许 ±1 拍。另以连续三拍限幅中点作探索性事后诊断。",
        pending="需要该内部端口的实际读数。外部电压及电流仍无法识别两种反馈位置。",
    )


def wang(folder):
    traces, metrics, boundary = {}, {}, []
    source = ingest_source(w.SOURCE, citation=w.DOI, source_kind="transcription")
    for hz in (50, 200):
        model = compile_model(w.specification(source, hz, 2), source)
        case = Case(w.RS, w.L, hz, w.H, 1, 1)
        for mode in ("PI", "RST2"):
            key = f"{hz}Hz_{mode}"
            old = data(folder, f"{hz}Hz_400V_{mode}_L1.0")
            v = [abs(complex(float(r["u1_d_v"]), float(r["u1_q_v"]))) for r in old]
            _, b, c, *_ = w.coefficients(hz, 2)
            minimum = math.sqrt(3) * max(abs(c / b), *v)
            for tag, delta in (("below", -0.01), ("above", 0.01)):
                m, rows = hw._trial(case, w.MOTOR, mode, minimum + delta, 1.0, 1000.0, model)
                m.update(
                    critical_bus_v=minimum,
                    peak_tick=v.index(max(v)),
                    equilibrium_bus_v=math.sqrt(3) * abs(c / b),
                )
                metrics[key + "_" + tag] = m
                if rows:
                    traces[key + "_" + tag] = rows
                boundary.append(
                    dict(
                        hz=hz,
                        mode=mode,
                        tag=tag,
                        bus_v=minimum + delta,
                        accepted_ticks=m["accepted_ticks"],
                        status=m["status"],
                    )
                )
    traces["boundary"] = boundary
    return dict(
        traces=traces,
        metrics=metrics,
        method="从 R2 未限幅电压求线性调制最低母线，在边界上下各 0.01 V 重新闭环。",
        pending="边界只对规定轨迹及固定转速成立，实机母线和抗饱和策略未知。",
    )


def lan(folder):
    rows = []
    for index in (1, 2):
        _, _, u1, u2 = adc.motor(index)
        for width in (1, 2):
            for lead in (-750, 750):
                key = f"m{index}_{width * 100}us_{lead}"
                raw = data(folder, key)
                blocks = np.array([float(x["fir_q_a"] or "nan") for x in raw]).reshape(6, -1)
                for wait in (0, 1, 2):
                    # The FIR is causal. Delay the readout and shift both window edges.
                    valid = blocks[:, 2 + wait : blocks.shape[1] - 2 + wait]
                    peaks = valid.max(axis=1)
                    gap = float(peaks[3:].mean() - peaks[:3].mean())
                    if not math.isfinite(gap) or gap <= 0:
                        raise ValueError("invalid FIR contrast")
                    estimate = (u2 - u1) * adc.T * width / gap
                    delta = (estimate - adc.REPORTED[index]) * 1e6
                    rows.append(
                        dict(
                            case=key,
                            wait_ticks=wait,
                            wait_s=wait * adc.T,
                            gap_a=gap,
                            estimate_uh=estimate * 1e6,
                            delta_uh=delta,
                            in_rounding=int(abs(delta) <= adc.ROUND * 1e6),
                        )
                    )
    return dict(
        traces=dict(windows=rows),
        metrics=dict(
            best_abs_delta_uh=min(abs(r["delta_uh"]) for r in rows),
            hits=sum(r["in_rounding"] for r in rows),
            changed=[
                sum(rows[k + j]["gap_a"] != rows[k]["gap_a"] for k in range(0, len(rows), 3))
                for j in (1, 2)
            ],
        ),
        method="沿用 R2 双分流 ADC 与因果 FIR，峰值窗口整体平移 0、1、2 拍并延迟读取。",
        pending="采样相位、滤波位置、真实电压与作者 ADC 数据仍缺。超额定脉冲只供仿真。",
    )


def huo(folder):
    # A different question from the R2 midpoint witness: robustness to a load-edge skew.
    nominal = float(data(folder, "pi_loads")[0]["applied_v"])
    rows = []
    for ratio in (0.9, 1.0, 1.1):
        motor = replace(hd.M, d_inductance_h=ratio * hd.L, q_inductance_h=ratio * hd.L)
        for skew_ns in (-1000, -250, -50, 50, 250, 1000):
            first = hd.H + skew_ns * 1e-9
            second = hd.T - first
            for corrected in (False, True):
                decay = math.exp(-hd.R * second / motor.d_inductance_h)
                # Exact second magnitude for the *known* load edge and L, offline only.
                ratio_v = (1 - math.exp(-hd.R * first / motor.d_inductance_h)) * decay / (1 - decay)
                u = nominal + 4.0
                v = nominal - 4.0 * (ratio_v if corrected else math.exp(-0.01))
                if max(abs(u), abs(v)) >= hd.LIMIT:
                    raise ValueError("outside voltage disk")
                x = hd.hold(hd.hold(0j, 1j * u, first, motor), 1j * v, second, motor)
                base = hd.exact(0j, 1j * nominal, hd.T, motor)
                exact = hd.exact(hd.exact(0j, 1j * u, first, motor), 1j * v, second, motor)
                rows.append(
                    dict(
                        L_ratio=ratio,
                        skew_ns=skew_ns,
                        known_edge=int(corrected),
                        first_s=first,
                        second_s=second,
                        u_v=u,
                        v_v=v,
                        delta_a=(x - base).imag,
                        error_a=abs(x - exact),
                    )
                )
    return dict(
        traces=dict(skew=rows),
        metrics=dict(
            max_abs_delta_a=[
                max(abs(r["delta_a"]) for r in rows if r["known_edge"] == i) for i in (0, 1)
            ],
            max_exact_a=max(r["error_a"] for r in rows),
        ),
        method="合成 20 kHz 首拍装载偏移 ±50/250/1000 ns，L ±10%。对照已知边沿和电感的离线逆解。",
        pending="不向控制器提供中点真值。未知边沿不可预补偿，作者 PI、真实装载时序和带宽待核。",
    )


def delayed(motor, rpm, mode):
    """One-sample stationary queue. Predict only with the nominal model and held reference."""
    omega = rpm * math.tau * j.POLE / 60
    case = Case(j.R, j.LD, omega / math.tau, j.H, 1, 1)
    model, exact = lj._flow(j.MOTOR, omega), lj._flow(motor, omega)
    bus = 400.0
    limit = bus / math.sqrt(3)
    pi = CurrentPIParameters(j.LD * 1000, j.R * 1000, j.LQ * 1000, j.R * 1000, limit, 15.0, 1000.0)
    state = CurrentPIState()
    x, z, old = np.zeros(2), np.zeros(2), np.zeros(2)
    rows = []
    for k in range(80):
        t = k * j.H
        ref = np.array([0.0, (0.0, 8.0, -8.0, 2.0)[k // 20]])
        load = complex(*old) * cmath.exp(-1j * omega * t)
        projected = mode in ("angle", "predict")
        if mode == "pi":
            fd, fq = decoupling_voltage(j.MOTOR, PMSMState(*x, omega / j.POLE, omega * t / j.POLE))
            out = current_control_step(
                pi,
                state,
                reference_d_a=ref[0],
                reference_q_a=ref[1],
                measured_d_a=x[0],
                measured_q_a=x[1],
                period_s=j.H,
                feedforward_d_v=fd,
                feedforward_q_v=fq,
            )
            u = np.array([out.vd_v, out.vq_v])
            state, clip = out.next_state, out.voltage_limited
        else:
            pred = model @ np.r_[x, load.real, load.imag, 1.0] if mode == "predict" else x
            raw, u = lj._constrained(model[:, 2:4], ref - model[:, :2] @ pred - model[:, 4], limit)
            clip = np.linalg.norm(raw) > limit
        theta = omega * (t + j.H * projected)
        issued = np.array(average_svpwm(*inverse_park(*u, theta), bus)[:2])
        z = exact @ np.r_[z, load.real, load.imag, 1.0]
        y = advance_electrical(case, motor, x, t, *old, 32)
        rows.append(
            dict(
                k=k,
                ref_q=ref[1],
                id=x[0],
                iq=x[1],
                issue_angle=theta,
                issue_a=issued[0],
                issue_b=issued[1],
                held_a=old[0],
                held_b=old[1],
                next_d=y[0],
                next_q=y[1],
                error_a=np.linalg.norm(y - ref),
                replay_a=np.linalg.norm(y - z),
                clipped=int(clip),
            )
        )
        x, old = y, issued
    # Two objectives. End of current tick vs current r, and end of next tick vs r[k].
    mse = math.fsum(r["error_a"] ** 2 for r in rows) / len(rows)
    mse2 = math.fsum(
        b["next_d"] ** 2 + (b["next_q"] - a["ref_q"]) ** 2
        for a, b in zip(rows[:-1], rows[1:], strict=True)
    ) / (len(rows) - 1)
    return rows, dict(
        rms_next_a=math.sqrt(mse),
        rms_two_tick_a=math.sqrt(mse2),
        clips=sum(r["clipped"] for r in rows),
        peak_a=max(math.hypot(r["next_d"], r["next_q"]) for r in rows),
        max_replay_a=float(max(r["replay_a"] for r in rows)),
    )


def jiang(folder):
    metrics, traces = {}, {}
    mismatch = replace(
        j.MOTOR,
        stator_resistance_ohm=j.R * 1.1,
        d_inductance_h=j.LD * 0.95,
        q_inductance_h=j.LQ * 1.05,
    )
    for tag, motor in (("nominal", j.MOTOR), ("mismatch", mismatch)):
        for rpm in (-370, 370):
            prefix = f"{tag}_{rpm}rpm_"
            for mode in ("disk", "angle", "predict", "pi"):
                key = prefix + mode
                old = data(folder, prefix + ("pi" if mode == "pi" else "disk"))
                traces[key], metrics[key] = delayed(motor, rpm, mode)
                metrics[key]["r2_immediate_a"] = math.sqrt(
                    math.fsum(float(r["error_a"]) ** 2 for r in old) / len(old)
                )
    return dict(
        metrics=metrics,
        traces=traces,
        method="400 V 合成母线，±370 rpm。一拍定子保持延迟。电压圆反解、"
        "仅角度补偿、再加标称电流预测、固定 PI。无下一拍参考预览。",
        pending="实机调制和论文时刻待核。预测为工程对照，误差分别按 k+1 和 k+2 对 r[k] 统计。",
    )
