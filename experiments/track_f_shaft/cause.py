"""One-tick signed torque contrasts on the frozen delayed transfer, including refusal."""

from itertools import product
from math import factorial

import numpy as np

from benchmarks import track_f_synthetic as b
from experiments.track_f.audit import bound_inputs
from experiments.track_f.wrobel.reference import mechanical
from experiments.track_f_engineering import drive

STATE = ("w1", "w2", "shaft", "load")
CELLS = [f"{u}_{m}_{x}_pu" for u, m, x in product(
    ("queued", "immediate"), ("nominal", "stand"), ("estimate", "truth"))]
POST = [f"native_{s}_pu" for s in STATE[:3]]
PARTS = [f"state_from_{s}_pu" for s in STATE]
MASK = ["issued_pu", *POST, *CELLS[4:], "timing_pu", "integration_pu", "fixed_queued_pu",
        "fixed_no_delay_pu", "fixed_history_pu"]
COLUMNS = ["tick", "time_s", "forecast_time_s", "completed",
           *(f"{role}_{s}_pu" for role in ("pre", "est") for s in STATE),
           "queue_pu", "issued_pu", *POST, *CELLS, "state_pu", *PARTS,
           "model_pu", "interaction_pu",
           "timing_pu", "integration_pu", "fixed_queued_pu", "fixed_no_delay_pu",
           "fixed_history_pu"]


def run(rows, rejection):
    """Do not rescore moves. Only the applied torque, state or prediction map is exchanged."""
    if len(rows) != 18 or rejection["tick"] != 18 or rejection["feasible_pairs"] != 0:
        raise ValueError("expected the frozen delayed stand stress prefix")
    nominal = dict(t1_s=b.T1, t2_s=b.T2, tc_s=b.TC)
    stand = bound_inputs("wrobel")[2]["stand"]
    true = delayed = instant = np.zeros(4)
    out = []
    for k, raw in enumerate([*rows, None]):
        if raw is None:
            estimate = rejection["estimate_pu"]
            queue, issued = rejection["unserved_queue_pu"][1], 0.
            post = np.zeros(3)
        else:
            r = {key: float(v) for key, v in raw.items()}
            if (any(r[t] != 1 for t in ("stand", "case", "delay")) or r["tick"] != k
                    or r["next_time_s"] != (k+1)*b.H or r["rejected_at_next_tick"] != (k == 17)):
                raise ValueError("wrong stand transfer or epoch")
            estimate = [r[f"mpc_est_{s}_pu"] for s in STATE]
            queue, issued = r["mpc_applied_pu"], r["mpc_command_pu"]
            post = [r[f"mpc_{s}_pu"] for s in STATE[:3]]
        event = rejection if raw is None else r
        if (event["time_s"] != k*b.H or event["load_pu"] != 0.
                or event["target_pu"] != (.2 if k >= 8 else 0.)):
            raise ValueError("changed trajectory")
        # Signed shaft at exactly k+1, not the minimum margin of any multi-step path.
        torques = [mechanical(m, x, u, b.H)[2] for u, m, x in product(
            (queue, issued) if raw is not None else (queue,), (nominal, stand), (estimate, true))]
        ne, nt, se, st = torques[:4]
        parts = [mechanical(nominal, v, 0., b.H)[2] for v in np.diag(np.subtract(true, estimate))]
        extra = [0.]*5
        if raw is None:
            torques.extend([0.]*4)
        else:
            delayed = mechanical(stand, delayed, queue, b.H)
            instant = mechanical(stand, instant, issued, b.H)
            timing = st-torques[7]
            extra = [timing, post[2]-st, delayed[2], instant[2], delayed[2]-instant[2]-timing]
        values = [k, k*b.H, (k+1)*b.H, int(raw is not None), *true, *estimate, queue, issued,
                  *post, *torques, nt-ne, *parts, se-ne, st-nt-se+ne, *extra]
        out.append(dict(zip(COLUMNS, map(float, values), strict=True)))
        true = [*post, 0.]
    labels = (*CELLS[:4], "fixed_no_delay_pu", "native_shaft_pu")
    crossings = {s: [i for i, r in enumerate(out[:-1]) if abs(r[s]) > .6] for s in labels}
    return out, dict(
        units={c: "pu" if c.endswith("_pu") else "s" if c.endswith("_s") else "1" for c in COLUMNS},
        masked_if_incomplete=MASK, metrics={"over_limit_ticks": crossings},
        protocol="行 k 以决策前真值或旧估计、名义或台架模型，预测 k+1 有符号轴矩。"
                 "queued 使用在途量，immediate 假设同拍施加原指令，均不重选。"
                 "在途四格按列序为 A、B、C、D，状态项 B−A，模型项 C−A，交互项 D−B−C+A。"
                 "state_from 列按标称映射把 B−A 拆成四个状态坐标的有符号贡献。"
                 "积分差是原生端点减 D。局部时序项是 D 减同状态同模型立即施加的结果，"
                 "单列，不与前三项重复相加。fixed 为从零起按同一已发指令序列的解析回放，"
                 "历史项等于有延迟减无延迟再扣局部时序项。"
                 "completed=0 时仅保留在途条件预测，掩码列零为占位，未执行在途量。")


def verify(rows):
    """Check all eight contrasts via independent matrix maps and replay the observer and queue."""
    from scipy.linalg import expm

    if (len(rows) != 19 or any(list(r) != COLUMNS for r in rows)
            or not np.isfinite([list(r.values()) for r in rows]).all()):
        raise ValueError("counterfactual inventory")

    def matrix(t1, t2, tc):
        return .005*np.array([[0, 0, -1/t1, 0, 1/t1], [0, 0, 1/t2, -1/t2, 0],
                             [1/tc, -1/tc, 0, 0, 0], [0]*5, [0]*5])

    z = matrix(.203, .203, .0026)
    nominal, stand = expm(matrix(.25, .3, .01)), expm(z)
    rk = np.linalg.matrix_power(sum(np.linalg.matrix_power(z/10, j)/factorial(j)
                                    for j in range(5)), 10)
    x = delayed = instant = np.zeros(4)
    bank = np.array([[0., 0., v, v] for v in (-.3, 0., .3)])
    costs, queue, peak = np.full(3, .01), 0., 0.

    def close(actual, expected):
        nonlocal peak
        gap = float(np.max(np.abs(np.subtract(actual, expected))))
        if gap > 2e-11:
            raise ValueError("counterfactual mismatch")
        peak = max(peak, gap)

    for k, r in enumerate(rows):
        complete = k < 18
        if ([r[c] for c in COLUMNS[:4]] != [k, k*.005, (k+1)*.005, int(complete)]
                or r["queue_pu"] != queue or (not complete and any(r[c] for c in MASK))):
            raise ValueError("counterfactual clock, queue or refusal mask")
        est = drive.ref._weights(costs) @ bank
        close([r[c] for c in COLUMNS[4:12]], [*x, *est])
        chosen = drive._reference(est, .2 if k >= 8 else 0., queue)
        if (chosen is not None) != complete or (complete and r["issued_pu"] != chosen[0]):
            raise ValueError("changed controller choice")
        ne, nt, se, st = (r[h] for h in CELLS[:4])
        for i, h in enumerate(CELLS[:8 if complete else 4]):
            model = stand if i % 4 >= 2 else nominal
            close(r[h], model[2] @ [*(x if i % 2 else est), queue if i < 4 else chosen[0]])
        close([r["state_pu"], r["model_pu"], r["interaction_pu"]],
              [nt-ne, se-ne, (st-se)-(nt-ne)])
        close([r[c] for c in PARTS], nominal[2, :4]*(x-est))
        close(sum(r[c] for c in PARTS), nt-ne)
        if not complete:
            break
        immediate = chosen[0]
        history = stand[2, :4] @ (delayed-instant)
        delayed = (stand @ [*delayed, queue])[:4]
        instant = (stand @ [*instant, immediate])[:4]
        timing = stand[2, 4]*(queue-immediate)
        close([r["timing_pu"], r["fixed_queued_pu"], r["fixed_no_delay_pu"],
               r["fixed_history_pu"]], [timing, delayed[2], instant[2], history])
        costs = .97*costs+.03*abs(x[0]-bank[:, 0])+1e-9
        bank = drive.ref._bank(bank, queue, x[0])
        x = (rk @ [*x, queue])[:4]
        close([r[c] for c in POST], x[:3])
        close(r["integration_pu"], x[2]-st)
        queue = immediate
    return {"peak_reference_pu": peak, "peak_integration_pu":
            max(abs(r["integration_pu"]) for r in rows[:-1])}
