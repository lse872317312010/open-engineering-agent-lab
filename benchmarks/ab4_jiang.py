"""Jiang Fig. 16, sampled fixed-speed inner loop under controller-only mismatch."""

import cmath
import math
from dataclasses import replace

import numpy as np

from benchmarks import ab_lj as lj
from benchmarks import jiang_inverse_binding as j
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.foc import average_svpwm, decoupling_voltage
from oeal.models import PMSMState

# R and both L scale together. q* is an input read from the plot, d and q are held out.
# R,L factor, PM factor, q* estimate, measured d and q estimates, all currents in A.
PANELS = {
    "a": (0.8, 1.0, 13.3, 2.0, 11.9),
    "b": (1.0, 0.8, 16.4, -2.0, 12.0),
    "c": (1.2, 1.0, 12.1, -1.8, 12.0),
    "d": (1.0, 1.2, 8.1, 1.7, 12.3),
}
OMEGA = math.tau * 370 * j.POLE / 60
TURN = cmath.exp(1j * OMEGA * j.H)
BUS, PRE, COUNT = 400.0, 100, 2000
LIMIT = BUS / math.sqrt(3)


def controller(panel):
    rl, pm, *_ = PANELS[panel]
    motor = replace(
        j.MOTOR,
        stator_resistance_ohm=j.R * rl,
        d_inductance_h=j.LD * rl,
        q_inductance_h=j.LQ * rl,
        flux_linkage_wb=j.PSI * pm,
    )
    source = j.ingest_source(j.SOURCE, citation=j.DOI, source_kind="transcription")
    spec = j.specification(source)
    for name in ("R", "Ld", "Lq"):
        spec["parameters"][name]["value"] *= rl
    return motor, j.compile_model(spec, source)


def inverse(motor, model, mode, i, loaded, ref):
    """Eqs. 9–12. Synchronize the predicted current and reverse-rotate the target."""
    emf = motor.flux_linkage_wb * (TURN - 1) / j.H
    r = motor.stator_resistance_ohm
    v = loaded - r * i - emf
    pred = (i + j.H * complex(v.real / motor.d_inductance_h, v.imag / motor.q_inductance_h)) / TURN
    target = ref * TURN
    args = dict(
        id=pred.real, iq=pred.imag, td=target.real, tq=target.imag, ed=emf.real, eq=emf.imag
    )
    out = model.step(args, model.initial_state)["outputs"]
    raw = complex(out["ud"], out["uq"])
    if mode == "printed":
        raw += 1j * r * (pred.real - pred.imag)
    elif mode != "corrected":
        raise ValueError("unknown Jiang inverse")
    return raw, pred


def fixed_point(motor, flow, mode, ref):
    """Independent stationary solution of the native hold and controller equations."""
    D = np.array([[TURN.real, -TURN.imag], [TURN.imag, TURN.real]])
    B = np.diag([motor.d_inductance_h, motor.q_inductance_h]) / j.H
    identity = np.eye(2)
    R = motor.stator_resistance_ohm * identity
    C = R if mode == "corrected" else R @ np.array([[1, 0], [1, 0]])
    emf = motor.flux_linkage_wb * (D - identity)[:, 0] / j.H
    W = (C - B) @ D.T @ np.linalg.inv(B)
    mat = np.block([[identity - flow[:, :2], -flow[:, 2:4]], [-W @ (B - R), identity - W]])
    rhs = np.r_[flow[:, 4], B @ D @ [ref.real, ref.imag] + (identity - W) @ emf]
    i_d, i_q, v_d, v_q = np.linalg.solve(mat, rhs)
    return complex(i_d, i_q), complex(v_d, v_q)


def trial(panel, mode):
    motor, model = controller(panel)
    _, _, q, d_obs, q_obs = PANELS[panel]
    ref = 1j * q
    flow = lj._flow(j.MOTOR, OMEGA)
    case = j.Case(j.R, j.LD, OMEGA / math.tau, j.H, 1, 1)
    pi = CurrentPIParameters(j.LD * 1000, j.R * 1000, j.LQ * 1000, j.R * 1000, LIMIT, 20.0, 1000.0)
    state = CurrentPIState()
    x, z = np.zeros(2), np.zeros(2)
    old = complex(*np.linalg.solve(flow[:, 2:4], -flow[:, 4]))
    rows = []
    for k in range(PRE + COUNT):
        i = complex(*x)
        angle = OMEGA * k * j.H
        loaded = old * cmath.exp(-1j * angle)
        if mode == "pi":
            fd, fq = decoupling_voltage(motor, PMSMState(*x, OMEGA / j.POLE, angle / j.POLE))
            result = current_control_step(
                pi,
                state,
                reference_d_a=0.0,
                reference_q_a=q,
                measured_d_a=i.real,
                measured_q_a=i.imag,
                period_s=j.H,
                feedforward_d_v=fd,
                feedforward_q_v=fq,
            )
            state = result.next_state
            u = complex(result.vd_v, result.vq_v)
            clipped = result.voltage_limited
            pred = None
        else:
            raw, pred = inverse(motor, model, mode, i, loaded, ref)
            clipped = abs(raw) > LIMIT
            u = raw * min(1.0, LIMIT / max(abs(raw), 1e-12))
        cmd = u * cmath.exp(1j * OMEGA * (k + 1) * j.H)
        stage = complex(*average_svpwm(cmd.real, cmd.imag, BUS)[:2])
        x = j.advance_electrical(case, j.MOTOR, x, k * j.H, old.real, old.imag, 16)
        z = flow @ np.r_[z, loaded.real, loaded.imag, 1.0]
        rows.append(
            dict(
                k=k,
                held_issue=k - 1,
                q_ref_a=q,
                d_a=i.real,
                q_a=i.imag,
                held_alpha_v=old.real,
                held_beta_v=old.imag,
                staged_alpha_v=stage.real,
                staged_beta_v=stage.imag,
                prediction_d_a="" if pred is None else pred.real,
                prediction_q_a="" if pred is None else pred.imag,
                next_d_a=x[0],
                next_q_a=x[1],
                clipped=int(clipped),
                gap_a=np.linalg.norm(x - z),
            )
        )
        old = stage
    window = rows[PRE:]
    mean = complex(math.fsum(r["d_a"] for r in window), math.fsum(r["q_a"] for r in window)) / COUNT
    m = dict(
        panel=panel,
        mode=mode,
        q_ref_a=q,
        chart_d_a=d_obs,
        chart_q_a=q_obs,
        mean_d_a=mean.real,
        mean_q_a=mean.imag,
        delta_d_a=mean.real - d_obs,
        delta_q_a=mean.imag - q_obs,
        peak_a=max(math.hypot(r["next_d_a"], r["next_q_a"]) for r in rows),
        clips=sum(r["clipped"] for r in rows),
        steady_clips=sum(r["clipped"] for r in window),
        exact_gap_a=max(r["gap_a"] for r in rows),
    )
    if mode != "pi":
        equilibrium, v = fixed_point(motor, flow, mode, ref)
        shift, _ = fixed_point(motor, flow, mode, ref + 0.3j)
        m.update(
            fixed_gap_a=abs(mean - equilibrium),
            fixed_headroom_v=LIMIT - abs(v),
            one_pixel_ref_sensitivity_a=abs(shift - equilibrium),
            mean_prediction_error_a=math.fsum(
                math.hypot(r["prediction_d_a"] - r["next_d_a"], r["prediction_q_a"] - r["next_q_a"])
                for r in window
            )
            / COUNT,
        )
    return m, rows


def run():
    metrics, traces = {}, {}
    for panel in PANELS:
        for mode in ("corrected", "printed", "pi"):
            name = panel + "_" + mode
            metrics[name], traces[name] = trial(panel, mode)
    return metrics, traces
