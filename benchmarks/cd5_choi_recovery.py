"""Scoped Choi bandwidth recovery experiment, not the original author trial.

Use an exact source-bound controller candidate, actual and matched PMSM,
and explicit synthetic voltage sag, hold delay and engineering guard.
"""

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np
from scipy.linalg import expm

from benchmarks import cd_choi as c
from benchmarks import cd_dq
from benchmarks.paper_replay_evidence import reviewed
from oeal.algorithm_model import compile_model
from oeal.current_control import radial_limit

P = c.c
T = c.T
H = 5000.0
SRC = reviewed(c.TEXT, c.DOI, c.SHA)
MODES = ["source_candidate", "cap", "clip_gated", "cap_clip_gated", "fixed_W0"]
SCENES = {
    "clean1450": (1450, 20.0, 15.0),
    "sag1450": (1450, 20.0, 10.0),
    "clean2250": (2250, 8.0, 15.0),
    "sag2250": (2250, 8.0, 12.5),
    "zero_speed_long_sag": (0, 20.0, 0.5),
}
# Warm 80ms, sag 100ms, post-release100ms, source actual 100us period.
ON, OFF, N = 800, 1800, 2800


def exact(m, w):
    R = m.stator_resistance_ohm
    Ld = m.d_inductance_h
    Lq = m.q_inductance_h
    psi = m.flux_linkage_wb
    A = np.array(
        [
            [-R / Ld, w * Lq / Ld, 1 / Ld, 0, 0],
            [-w * Ld / Lq, -R / Lq, 0, 1 / Lq, -w * psi / Lq],
            [0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0],
        ]
    )
    return expm(T * A)


def req_steady(m, w, q):
    return float(
        np.linalg.norm(
            [-w * m.q_inductance_h * q, m.stator_resistance_ohm * q + w * m.flux_linkage_wb]
        )
    )


def limit(a, bus):
    cap = bus / math.sqrt(3)
    mag = np.linalg.norm(a)
    return a / max(1, mag / cap)


def W_update(W, e, clip, mode, exact_tuner=False):
    if mode == "fixed_W0":
        return P.W0
    power = e @ e
    if mode in ("clip_gated", "cap_clip_gated") and clip:
        power = 0.0
    if exact_tuner:
        fac = math.exp(-T * P.G * P.RHO)
        Wn = P.W0 + (W - P.W0) * fac + (1 - fac) * power / P.RHO
    else:
        Wn = W + T * P.G * (power + P.RHO * (P.W0 - W))
    if mode in ("cap", "cap_clip_gated"):
        Wn = min(Wn, H)
    return Wn


def run(scene, mode, delay, plant, exact_tuner=False):
    rpm, q, sag = SCENES[scene]
    w = math.tau * P.ACT.pole_pairs * rpm / 60
    m = P.ACT if plant == "actual" else c.MATCHED
    E = exact(m, w)
    ir = compile_model(c.spec(SRC, 1, False), SRC)
    x = np.zeros(2)
    z = np.zeros(2)
    W = P.W0
    queue = np.zeros(2)
    xi = x.copy()
    zi = z.copy()
    Wi = W
    qi = queue.copy()
    rows = []
    max_native = 0.0
    max_ind = 0.0
    max_ir = 0.0
    for k in range(N):
        bus = sag if ON <= k < OFF else 15.0
        r = np.array([0.0, q])
        e = r - x
        coupling = P.nominal_coupling(x, w)
        force = (P.R0 - P.ELL * P.L0) * x - coupling
        cmd = P.L0 * W * e + force - z
        latched = queue if delay else cmd
        applied = np.array(radial_limit(*latched, bus / math.sqrt(3)))
        clip = np.linalg.norm(applied - latched) > 1e-10
        state = dict(W=float(W), zd=float(z[0]), zq=float(z[1]))
        ir_step = ir.step(
            dict(
                id=float(x[0]),
                iq=float(x[1]),
                omega=w,
                ref=q,
                vd=float(applied[0]),
                vq=float(applied[1]),
            ),
            state,
        )
        ir_cmd = np.array([ir_step["outputs"]["ud"], ir_step["outputs"]["uq"]])
        zn = z + T * P.ELL * (force - applied - z)
        Wu = W_update(W, e, clip, "source_candidate")
        max_ir = max(
            max_ir,
            float(
                max(
                    np.max(abs(ir_cmd - cmd)),
                    np.max(abs(np.array([ir_step["state"]["zd"], ir_step["state"]["zq"]]) - zn)),
                    abs(ir_step["state"]["W"] - Wu),
                )
            ),
        )
        Wn = W_update(W, e, clip, mode, exact_tuner)
        xn = cd_dq.advance(m, w, x, applied, T, 8)
        xo = (E @ np.r_[x, applied, 1.0])[:2]
        max_native = max(max_native, float(np.linalg.norm(xn - xo)))
        # Fully independent trajectory, algebra and own clipping, no reset to OEAL.
        ei = r - xi
        Fi = (P.R0 - P.ELL * P.L0) * xi + w * np.array([-P.L0[1] * xi[1], P.L0[0] * xi[0] + P.PSI0])
        ci = P.L0 * Wi * ei + Fi - zi
        li = qi if delay else ci
        vi = limit(li, bus)
        clipi = np.linalg.norm(vi - li) > 1e-10
        xi = (E @ np.r_[xi, vi, 1.0])[:2]
        zi = (1 - T * P.ELL) * zi + T * P.ELL * (Fi - vi)
        Wi = W_update(Wi, ei, clipi, mode, exact_tuner)
        qi = ci
        max_ind = max(max_ind, float(np.linalg.norm(xn - xi)))
        stop = np.linalg.norm(xn) > 30
        rows.append(
            dict(
                scene=scene,
                mode=mode,
                plant=plant,
                delay=delay,
                exact_tuner=int(exact_tuner),
                epoch=k,
                t=k * T,
                bus=bus,
                ref_q=q,
                id=x[0],
                iq=x[1],
                W=W,
                next_W=Wn,
                zd=z[0],
                zq=z[1],
                request_d=cmd[0],
                request_q=cmd[1],
                applied_d=applied[0],
                applied_q=applied[1],
                clip=int(clip),
                next_id=xn[0],
                next_iq=xn[1],
                exact_id=xi[0],
                exact_iq=xi[1],
                err_norm=np.linalg.norm(e),
                stop=int(stop),
            )
        )
        x, z, W, queue = xn, zn, Wn, cmd
        if stop:
            break
    a = rows
    post = [v for v in a if v["epoch"] >= OFF]
    during = [v for v in a if ON <= v["epoch"] < OFF]
    # settling criterion: full future 10ms within 0.5A; a later stop is not a success.
    settle = None
    if not a[-1]["stop"]:
        for j in range(len(post) - 99):
            if max(v["err_norm"] for v in post[j : j + 100]) <= 0.5:
                settle = post[j]["epoch"] - OFF
                break
    result = dict(
        scene=scene,
        mode=mode,
        plant=plant,
        delay=delay,
        exact_tuner=exact_tuner,
        fixed_speed_rpm=rpm,
        ref_q_a=q,
        steady_voltage_need_v=req_steady(m, w, q),
        normal_cap_v=15 / math.sqrt(3),
        sag_cap_v=sag / math.sqrt(3),
        status="norm_stop" if a[-1]["stop"] else "complete",
        ticks=len(a),
        peak_W_rad_s=max(v["next_W"] for v in a),
        maximum_current_a=max(math.hypot(v["next_id"], v["next_iq"]) for v in a),
        W_at_release=next((v["W"] for v in post), None),
        sag_clip_fraction=sum(v["clip"] for v in during) / len(during) if during else None,
        post_clip_fraction=sum(v["clip"] for v in post) / len(post) if post else None,
        post100ms_rms_a=float(np.sqrt(np.mean([v["err_norm"] ** 2 for v in post])))
        if len(post) == N - OFF and not a[-1]["stop"]
        else None,
        recovered_10ms_within_0p5A_s=T * settle if settle is not None else None,
        max_native_one_step_a=max_native,
        max_full_independent_a=max_ind,
        max_compiled_original_error=max_ir,
    )
    return result, rows


def cases():
    jobs = []
    for scene in SCENES:
        for mode in MODES:
            jobs.append((scene, mode, 1, "actual"))
    for scene in ("zero_speed_long_sag", "sag1450"):
        for mode in ("source_candidate", "cap", "cap_clip_gated"):
            jobs.extend([(scene, mode, 0, "actual"), (scene, mode, 1, "matched")])
    jobs.extend(
        [
            ("zero_speed_long_sag", "source_candidate", 1, "actual", True),
            ("sag1450", "source_candidate", 1, "actual", True),
        ]
    )
    return jobs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new evidence directory")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    args.output.mkdir(parents=True, exist_ok=False)
    results = []
    traces = []
    for case in cases():
        receipt, rows = run(*case)
        results.append(receipt)
        traces.extend(rows)
        print(receipt["scene"], receipt["mode"], receipt["status"], flush=True)
    # Local generated evidence, not original paper data.
    (args.output / "results.json").write_text(json.dumps(results, indent=2, allow_nan=False))
    with (args.output / "trace.csv").open("w") as file:
        writer = csv.DictWriter(file, fieldnames=list(traces[0]))
        writer.writeheader()
        writer.writerows(traces)


if __name__ == "__main__":
    main()
