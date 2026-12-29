"""Frozen matched torque loops, first on the benchmark, then on the published stand model."""

from itertools import product
from math import ceil, factorial, tau

import numpy as np

from benchmarks import track_f_synthetic as b
from experiments.track_f.audit import bound_inputs
from experiments.track_f.followup import legacy_mpc as ref
from experiments.track_f.wrobel.model import Mechanics
from experiments.track_f.wrobel.reference import mechanical
from oeal.studies import signal_unit

CASES = {"nominal": (.1, .05), "stress": (.2, .15), "rejection": (.3, .2)}
N = 240
# Rigid-pair pole placement at 6 rad/s, damping ratio .8 (shaft mode 27.08 rad/s).
KP, KI = 2*.8*6*(b.T1+b.T2), 6**2*(b.T1+b.T2)
PAIRS = list(product(b.MOVES, repeat=2))


def _post(label, plant, load, rig):
    w1, w2, shaft, _ = (rig.from_si if rig else b.from_native)(plant, load)
    return {f"{label}_w1_pu": w1, f"{label}_w2_pu": w2, f"{label}_shaft_pu": shaft,
            f"{label}_motor_rad_s": plant[1], f"{label}_load_rad_s": plant[3],
            f"{label}_twist_rad": plant[0]-plant[2],
            f"{label}_shaft_nm": shaft*(rig.torque if rig else 1.),
            f"{label}_speed_margin_pu": .8-max(abs(w1), abs(w2)),
            f"{label}_shaft_margin_pu": .6-abs(shaft)}


def _scores(rows, name):
    def vector(key):
        return np.array([r[name+"_"+key+"_pu"] for r in rows])

    speed, shaft = vector("speed_margin"), vector("shaft_margin")
    error = vector("w2")-np.array([r["target_pu"] for r in rows])
    return dict(load_speed_mae_pu=float(abs(error).mean()),
                peak_shaft_pu=float(abs(vector("shaft")).max()),
                speed_margin_pu=float(speed.min()), shaft_margin_pu=float(shaft.min()),
                speed_violations=int(sum(speed < 0)), shaft_violations=int(sum(shaft < 0)),
                drive_at_limit=int(sum(abs(vector("applied")) == 1)),
                drive_total_variation_pu=float(abs(np.diff(vector("applied"), prepend=0.)).sum()))


def _trial(case, delay, rig):
    amplitude, disturbance = list(CASES.values())[case]
    speed_base = rig.speed if rig else 1.
    pi, mpc = (b.as_native(np.zeros(4)) for _ in range(2))
    banks = np.array([[0., 0., m, m] for m in (-.3, 0., .3)])
    costs, gain = np.full(3, .01), b.observation_gain()
    phi, bd = b.transition()
    moves = np.array(PAIRS)
    integral = pi_pending = mpc_pending = 0.
    rows, terminal = [], {}
    for k in range(N):
        target = 0. if k < 8 else amplitude if k < 140 else -amplitude/2
        load = 0. if k < 80 else disturbance if k < 170 else -disturbance/2
        estimate = np.average(banks, weights=1/costs, axis=0)
        # No preview of the true load. First propagate over the already queued command.
        start = b.predict(estimate, [mpc_pending])[0] if delay else estimate
        choice = b.select_move(start, target)
        # Recover all forecast margins separately from the benchmark's selected pair.
        first = phi @ start + moves[:, :1]*bd
        second_step = first @ phi.T + moves[:, 1:]*bd
        paths = np.stack((first, second_step, second_step @ phi.T + moves[:, 1:]*bd), axis=1)
        speed = .8-abs(paths[:, :, :2]).max(axis=(1, 2))
        shaft = .6-abs(paths[:, :, 2]).max(axis=1)
        if delay:
            speed = np.minimum(speed, .8-max(abs(start[:2])))
            shaft = np.minimum(shaft, .6-abs(start[2]))
        feasible = np.minimum(speed, shaft) >= 0
        if not feasible.any():
            # The previous row remains a real transition. No command or state at k+1.
            rows[-1]["rejected_at_next_tick"] = 1
            terminal = {"rejection": dict(tick=k, time_s=k*b.H, feasible_pairs=0,
                        best_margin_pu=float(np.minimum(speed, shaft).max()),
                        estimate_pu=estimate.tolist(), target_pu=target, load_pu=load,
                        unserved_queue_pu=[pi_pending, mpc_pending] if delay else [])}
            break
        cost, command, second = choice
        j = PAIRS.index((command, second))
        error = target-pi[1]/speed_base
        raw = KP*error+integral
        request = min(b.MOVES, key=lambda m: abs(raw-m))
        updated = integral if abs(raw) > 1 and raw*error > 0 else integral+KI*b.H*error
        a, u = (pi_pending, mpc_pending) if delay else (request, command)
        innovation = mpc[1]/speed_base-banks[:, 0]
        costs = .97*costs+.03*abs(innovation)+1e-9
        banks += b.H*(banks @ b.A.T+u*b.B+innovation[:, None]*gain)
        if rig:
            # Same two held torques for all ten RK4 substeps. No extra sensor samples.
            for _ in range(10):
                pi = rig.advance(pi, a, load, b.H/10)
                mpc = rig.advance(mpc, u, load, b.H/10)
        else:
            pi, mpc = b.native_advance(pi, a, load), b.native_advance(mpc, u, load)
        rows.append(dict(
            stand=int(rig is not None), case=case, delay=delay, tick=k,
            time_s=k*b.H, next_time_s=(k+1)*b.H,
            target_pu=target, load_pu=load, pi_i_old_pu=integral, pi_raw_pu=raw,
            pi_i_next_pu=updated, pi_command_pu=request, mpc_command_pu=command,
            mpc_second_pu=second, pi_applied_pu=a, mpc_applied_pu=u,
            mpc_est_w1_pu=estimate[0], mpc_est_w2_pu=estimate[1],
            mpc_est_shaft_pu=estimate[2], mpc_est_load_pu=estimate[3],
            mpc_feasible_pairs=int(sum(feasible)), mpc_cost=cost,
            mpc_pred_speed_margin_pu=speed[j], mpc_pred_shaft_margin_pu=shaft[j],
            **_post("pi", pi, load, rig), **_post("mpc", mpc, load, rig), rejected_at_next_tick=0,
        ))
        integral, pi_pending, mpc_pending = updated, request, command
    return rows, dict(matched_ticks=len(rows), complete=len(rows) == N,
                      pi=_scores(rows, "pi"), mpc=_scores(rows, "mpc"), **terminal)


def run():
    rows, metrics = [], {}
    table = bound_inputs("wrobel")[2]["stand"]
    plant = Mechanics(table)
    for rig, (case, name), delay in product((None, plant), enumerate(CASES), (0, 1)):
        tag = "stand_" if rig else ""
        batch, metrics[f"{tag}{name}_d{delay}"] = _trial(case, delay, rig)
        rows.extend(batch)
    protocol = (
        "同一轴的两份独立副本，初态与队列为零。每拍仅测各自电机转速。"
        "先用名义合成轴，再换第 6 节和表 3 的台架参数轴。PI、预测器和观测器保持名义整定。"
        "控制周期均为 5 ms。台架参数轴每拍 10 个 0.5 ms 原生 RK4 子步，无额外测量。"
        "每组时钟归零。目标与负载先从零阶跃到给定幅值，再反向减半。"
        "PI 按当前误差和旧积分取最近五级转矩，中点取较小值，饱和且误差向外时停积分。"
        "MPC 按旧代价的倒数归一化融合，负载估计恒定，无预知。"
        "有延迟时先传播并检查在途命令，再对 u、v、v 的三步预测计分及检查约束。"
        "延迟为 0 或 1 拍，观测器同步使用实际施加量。命令在 k 计算，"
        "原生仿真状态和负载转速绝对误差取 k+1，使用该拍目标。"
        "两者均按相同端点限值计越限，无安全滤波或连续时间保证。"
        "工况由试探选取。MPC 无解时两者同停，前一行仅标明下一拍拒绝，不执行替代指令。"
        "部分区间不参与全时段排名。未模拟电流环。"
    )
    params = dict(cases_ref_load_pu={k: list(v) for k, v in CASES.items()},
                  case_order=list(CASES), delay_ticks=[0, 1], tick_s=b.H, scheduled_ticks=N,
                  target_ticks=[8, 140], load_ticks=[80, 170], reversal_factor=-.5,
                  T1_T2_Tc_s=[b.T1, b.T2, b.TC], torque_levels_pu=list(b.MOVES),
                  torque_base_nm=1., speed_base_rad_s=1., ratio=b.PLANT.ratio,
                  inertias_kg_m2=[b.Rotor().inertia_kg_m2, b.PLANT.load_inertia_kg_m2],
                  shaft_stiffness_nm_per_rad=b.PLANT.stiffness_nm_per_rad,
                  shaft_damping_nms=b.PLANT.damping_nms,
                  speed_limit_pu=.8, shaft_limit_pu=.6, pi_kp=KP, pi_ki_per_s=KI,
                  pi_rigid_wn_rad_s=6., pi_rigid_damping_ratio=.8,
                  mpc_horizons=[3, 2], mpc_weights_w1_w2_shaft_drive=[3., 6., .5, .03],
                  observer_a_p=[.8, 35.], bank_torque_seeds_pu=[-.3, 0., .3],
                  cost_initial_forgetting_additive=[.01, .97, 1e-9],
                  state_order=["w1", "w2", "shaft", "load"], queue_order=["pi", "mpc"])
    params["stand_plant"] = table | dict(speed_base_rad_s=plant.speed, torque_base_nm=plant.torque,
                                         shaft_stiffness_nm_per_rad=plant.joint.stiffness_nm_per_rad,
                                         plant_substeps=10)
    units = {k: "pu" if k.endswith("_pu") else signal_unit(k)
             if k.endswith(("_s", "_nm", "_rad")) else "1" for k in rows[0]}
    return rows, dict(units=units, protocol=protocol, parameters=params, metrics=metrics)


def _reference(x, target, queue):
    """Independently rank all 25 paths via the frozen oscillator identity."""
    u, v = ref.PAIRS.T
    prefix = [] if queue is None else [np.tile(ref._mechanical(x, queue), (len(u), 1))]
    first = ref._mechanical(prefix[0] if prefix else x, u)
    second = ref._mechanical(first, v)
    last = ref._mechanical(second, v)
    margins = np.abs([*prefix, first, second, last])
    speed = .8-margins[:, :, :2].max(axis=(0, 2))
    shaft = .6-margins[:, :, 2].max(axis=0)
    ok = np.flatnonzero((speed >= 0) & (shaft >= 0))
    cost = .03*(u**2+2*v**2)
    for y in (first, second, last):
        cost += 3*(y[:, 0]-target)**2+6*(y[:, 1]-target)**2+.5*y[:, 2]**2
    if len(ok):
        j = min(ok, key=lambda i: (cost[i], u[i], v[i]))
        return u[j], v[j], len(ok), cost[j], speed[j], shaft[j]
    return None


def verify(rows):
    """Rebuild both controllers from the raw transitions, without the native selector or RK4."""
    if not rows or len(rows[0]) != 43 or any(r.keys() != rows[0].keys() for r in rows):
        raise ValueError("drive inventory")
    peak = local = global_gap = 0.
    cursor = stopped = 0
    table = bound_inputs("wrobel")[2]["stand"]
    nominal = dict(t1_s=.25, t2_s=.30, tc_s=.01)

    def check(actual, expected, tol=2e-11):
        nonlocal peak
        gap = float(np.max(abs(np.subtract(actual, expected))))
        if not gap <= tol:
            raise ValueError("matched drive signal or decision mismatch")
        peak = max(peak, gap)

    for stand, (case, (amplitude, disturbance)), delay in product(
        (0, 1), enumerate(CASES.values()), (0, 1)
    ):
        physical, n = (table, 10) if stand else (nominal, 1)
        t1, t2, tc = (physical[k] for k in ("t1_s", "t2_s", "tc_s"))
        omega = tau*table["speed_rpm"]/60 if stand else 1.
        torque = table["j_kg_m2"]*omega/t1 if stand else 1.
        # Fourth-order stability polynomial on [w1,w2,shaft,load,drive]. Compare the
        # realized n-substep map separately from truncation against the exact oscillator.
        z = .005/n*np.array([[0, 0, -1/t1, 0, 1/t1], [0, 0, 1/t2, -1/t2, 0],
                            [1/tc, -1/tc, 0, 0, 0], [0]*5, [0]*5])
        rk = sum(np.linalg.matrix_power(z, m)/factorial(m) for m in range(5))
        polynomial = np.linalg.matrix_power(rk, n)[:3]
        bank = np.array([[0, 0, -.3, -.3], [0., 0., 0., 0.], [0., 0., .3, .3]])
        costs = np.full(3, .01)
        actual, exact = np.zeros((2, 4)), np.zeros((2, 4))
        integral, queue = 0., [0., 0.]
        targets = np.repeat([0., amplitude, -.5*amplitude], [8, 132, 100])
        loads = np.repeat([0., disturbance, -.5*disturbance], [80, 90, 70])
        for k, (target, load) in enumerate(zip(targets, loads, strict=True)):
            x = ref._weights(costs) @ bank
            choice = _reference(x, target, queue[1] if delay else None)
            if k:
                check(rows[cursor-1]["rejected_at_next_tick"], int(choice is None), 0.)
            if choice is None:
                stopped += 1
                break
            if cursor >= len(rows):
                raise ValueError("truncated drive")
            row = rows[cursor]
            cursor += 1
            check([row[c] for c in ("stand", "case", "delay", "tick", "time_s", "next_time_s",
                                    "target_pu", "load_pu")],
                  [stand, case, delay, k, k*.005, (k+1)*.005, target, load], 0.)
            check([row[f"mpc_est_{c}_pu"] for c in ref.FIELDS], x)
            check([row[c] for c in ("mpc_command_pu", "mpc_second_pu",
                                    "mpc_feasible_pairs")], choice[:3], 0.)
            check([row[c] for c in ("mpc_cost", "mpc_pred_speed_margin_pu",
                                    "mpc_pred_shaft_margin_pu")], choice[3:])
            err = target-actual[0, 0]
            raw = 5.28*err+integral
            request = min(1., max(-1., .5*ceil(2*raw-.5)))
            update = integral
            if not ((raw > 1 and err > 0) or (raw < -1 and err < 0)):
                update += .099*err
            check([row[c] for c in ("pi_i_old_pu", "pi_raw_pu", "pi_i_next_pu")],
                  [integral, raw, update])
            check(row["pi_command_pu"], request, 0.)
            commands = [request, choice[0]]
            applied = queue if delay else commands
            check([row["pi_applied_pu"], row["mpc_applied_pu"]], applied, 0.)
            costs = .97*costs+.03*abs(actual[1, 0]-bank[:, 0])+1e-9
            bank = ref._bank(bank, applied[1], actual[1, 0])
            integral, queue = update, commands
            for i, name in enumerate(("pi", "mpc")):
                actual[i, 3] = exact[i, 3] = load
                y = np.array([row[f"{name}_{c}_pu"] for c in ref.FIELDS[:3]])
                check(y, polynomial @ [*actual[i], applied[i]])
                check([row[name+"_"+s] for s in ("motor_rad_s", "load_rad_s",
                                                  "twist_rad", "shaft_nm")],
                      [omega*y[0], omega*y[1], omega*tc*y[2], torque*y[2]])
                held = mechanical(physical, actual[i], applied[i], .005)
                exact[i] = mechanical(physical, exact[i], applied[i], .005)
                check([row[f"{name}_speed_margin_pu"], row[f"{name}_shaft_margin_pu"]],
                      [.8-max(abs(y[:2])), .6-abs(y[2])])
                local = max(local, float(max(abs(held[:3]-y))))
                global_gap = max(global_gap, float(max(abs(exact[i, :3]-y))))
                actual[i, :3] = y
        else:
            check(rows[cursor-1]["rejected_at_next_tick"], 0, 0.)
    if cursor != len(rows) or stopped != 6 or local > 5e-7 or global_gap > 5e-5:
        raise ValueError("drive coverage or analytic shaft mismatch")
    return dict(matched_ticks=cursor, stopped_pairs=stopped, peak_signal_residual=peak,
                max_local_shaft_state_pu=local, max_accumulated_shaft_state_pu=global_gap)
