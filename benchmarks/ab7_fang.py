"""Fang Figs. 9–13. Calibrate a single effective speed, then freeze it."""

import cmath
import math
from statistics import median

import numpy as np

from benchmarks import ab4_fang as old
from benchmarks import ab7_bounds
from benchmarks.ab4_verify import require
from benchmarks.reproduce_hu_fscd import Case, advance_electrical
from oeal.algorithm_model import compile_model
from oeal.foc import average_svpwm

M = old.PLANT
R, L, PSI = M.stator_resistance_ohm, M.d_inductance_h, M.flux_linkage_wb
T = old.f.H
G = T / L
BUS = old.CONTROL.vdc_v
STEP = 0.2
FIT, UNCERTAINTY = 0.0447, 0.008
# Fig. 11(a), blue trace before the edge only. The other readings are held out.
DEN = (2 - R * G) * G * 9 * PSI
OMEGA = FIT / DEN
CASES = {
    # name: (observer, Lc/Lm, Rc/Rm, psi_c/psi_m)
    "f9_dpcc": ("dpcc", 1, 1, 1),
    "f9_p1": ("p1", 1, 1, 1),
    "f10_dpcc": ("dpcc", 1, 10, 1),
    "f11_dpcc": ("dpcc", 1, 1, 10),
    "f12_dpcc_half": ("dpcc", 0.5, 1, 1),
    "f12_p1_half": ("p1", 0.5, 1, 1),
    "f12_dpcc_double": ("dpcc", 2, 1, 1),
    "f13a": ("p3", 2, 1, 1),
    "f13b": ("p1", 2, 1, 1),
    "f13c": ("p3", 2.5, 1, 1),
    "f13d": ("p1", 2.5, 1, 1),
}


def binding(name, ratio):
    f = old.fang
    source = f.ingest_source(
        f.PAPER / "fang_mfcc.md",
        citation="Fang & Chen 2024, Eqs. 12–13 and Table 2",
        source_kind="transcription",
    )
    spec = f.read_json(f.PAPER / "fang_mfcc.json")
    b1, b2 = old.GAINS[name]
    spec["id"] = "ab7-fang-" + name
    spec["assumptions"] = [
        "Speed proxy from Fig. 11(a), held fixed, 10 kHz, unsaturated previous issued word",
        f"Table 2 {name}, controller L ratio {ratio}, equilibrium preload",
    ]
    knobs = dict(g=G / ratio, wt=OMEGA * T, b1r=b1.real, b1i=b1.imag, b2r=b2.real, b2i=b2.imag)
    for key, value in knobs.items():
        spec["parameters"][key]["value"] = value
    return compile_model(spec, source)


def flow():
    """Exact ZOH including the extra rotation between issue and load."""
    a = cmath.exp(complex(-R * G, -OMEGA * T))
    b = -math.expm1(-R * G) / R * cmath.exp(-2j * OMEGA * T)
    d = -1j * OMEGA * PSI * (1 - a) / (R + 1j * OMEGA * L)
    return a, b, d


def linear(label, gl, gr, gp):
    a, b, d = flow()
    g = G / gl
    c = 1 - 1j * OMEGA * T
    if label == "dpcc":
        ac = c - R * gr * g
        # The first two rows update the actual and predicted currents.
        p = np.array([ac, 0, 0, g])
        f = np.zeros(4)
        e = -1j * OMEGA * PSI * gp * g
    else:
        ac = c
        b1, b2 = old.GAINS[label]
        p = np.array([c - b1, b1, -g, g])
        f = np.array([-b2, b2, 1.0, 0.0])
        e = 0j
    mat = np.array([[a, 0, 0, b], p, f, f - ac / g * p])
    return mat, np.array([d, e, 0.0, -(1 + ac) * e / g])


def issue(model, state, i, ref, old_word, ratios):
    if model is not None:
        step = model.step(
            dict(i_d=i.real, i_q=i.imag, r_d=0.0, r_q=ref, v_d=old_word.real, v_q=old_word.imag),
            state,
        )
        raw = complex(step["outputs"]["u_d"], step["outputs"]["u_q"])
        return raw, step["state"]
    gl, gr, gp = ratios
    z = R * gr + 1j * OMEGA * L * gl
    e = 1j * OMEGA * gp * PSI
    pred = i + T / (L * gl) * (old_word - z * i - e)
    u = (1j * ref - pred) * (L * gl) / T + z * pred + e
    return u, dict(pd=pred.real, pq=pred.imag, fd=0.0, fq=0.0)


def trial(key):
    label, gl, gr, gp = CASES[key]
    model = None if label == "dpcc" else binding(label, gl)
    mat, offset = linear(label, gl, gr, gp)
    oracle = np.linalg.solve(np.eye(4) - mat, offset)
    case = Case(R, L, OMEGA / math.tau, T, 1, 1)
    prior = complex(oracle[3])
    held = prior * cmath.exp(-1j * OMEGA * T)
    i, pred, bias = map(complex, oracle[:3])
    state = dict(pd=pred.real, pq=pred.imag, fd=bias.real, fq=bias.imag)
    edge, end = (10, 50) if key.startswith("f13") else (5, 20)
    rows = []
    for k in range(end + 1):
        ref = STEP if k >= edge else 0.0
        theta = k * OMEGA * T
        raw, new = issue(model, state, i, ref, prior, (gl, gr, gp))
        voltage = raw * cmath.exp(1j * theta)
        stage = complex(*average_svpwm(voltage.real, voltage.imag, BUS)[:2])
        require(abs(stage - voltage) < 1e-11, "Fang requires no clip")
        endpoint = complex(
            *advance_electrical(case, M, np.array([i.real, i.imag]), k * T, held.real, held.imag, 8)
        )
        oracle = mat @ oracle + offset
        oracle[3] += 1j * ref * gl / G
        current_gap = max(abs(endpoint - oracle[0]), abs(complex(new["pd"], new["pq"]) - oracle[1]))
        gap_v = max(abs(raw - oracle[3]), abs(complex(new["fd"], new["fq"]) - oracle[2]))
        require(current_gap < 1e-9 and gap_v < 1e-7, "Fang independent recurrence")
        rows.append(
            dict(
                k=k,
                n=k - edge,
                time_s=k * T,
                load_from=k - 1,
                theta_rad=theta,
                ref_q_a=ref,
                d_a=i.real,
                q_a=i.imag,
                pred_d_a=state["pd"],
                pred_q_a=state["pq"],
                bias_d_v=state["fd"],
                bias_q_v=state["fq"],
                prior_d_v=prior.real,
                prior_q_v=prior.imag,
                held_alpha_v=held.real,
                held_beta_v=held.imag,
                raw_d_v=raw.real,
                raw_q_v=raw.imag,
                stage_alpha_v=stage.real,
                stage_beta_v=stage.imag,
                next_d_a=endpoint.real,
                next_q_a=endpoint.imag,
                exact_d_a=oracle[0].real,
                exact_q_a=oracle[0].imag,
                gap_a=float(current_gap),
                gap_v=float(gap_v),
            )
        )
        i, state, prior, held = endpoint, new, raw, stage
    tail = rows[-10:]
    return dict(
        mode=label,
        ratio_l=gl,
        ratio_r=gr,
        ratio_psi=gp,
        step_epoch=edge,
        spec=None if model is None else model.description["spec_sha256"],
        radius=float(max(abs(np.linalg.eigvals(mat)))),
        pre_a=rows[0]["q_a"],
        pre_pred_a=rows[0]["pred_q_a"],
        first_a=rows[edge + 2]["q_a"],
        last_a=rows[-1]["q_a"],
        last_pred_a=rows[-1]["pred_q_a"],
        tail_max_a=max(abs(r["q_a"] - STEP) for r in tail),
        min_bus_v=math.sqrt(3) * max(abs(complex(r["raw_d_v"], r["raw_q_v"])) for r in rows),
        gap_a=max(r["gap_a"] for r in rows),
        gap_v=max(r["gap_v"] for r in rows),
    ), rows


def run():
    cert, data = ab7_bounds.certificate()
    traces, cases = dict(envelope=data), {}
    for key in CASES:
        cases[key], traces[key] = trial(key)
    for row, bound in zip(traces["f13c"][10:], data, strict=True):
        require(row["n"] == bound["n"], "certificate alignment")
        err = abs(complex(row["d_a"], row["q_a"] - STEP))
        require(err <= bound["current_error_bound_a"] + 1e-11, "step outside envelope")

    def plateau(name, first, field):
        return median(r[field] for r in traces[name][first:19])

    f11 = cases["f11_dpcc"]
    held_out = {
        "f9_dpcc": (plateau("f9_dpcc", 9, "q_a"), 0.2031),
        "f9_p1": (plateau("f9_p1", 9, "q_a"), 0.1994),
        "f11_pre_pred": (f11["pre_pred_a"], 0.0229),
        "f11_post": (plateau("f11_dpcc", 9, "q_a"), 0.2424),
        "f11_post_pred": (plateau("f11_dpcc", 9, "pred_q_a"), 0.2205),
        "f10_post": (plateau("f10_dpcc", 8, "q_a"), 0.215),
        "f10_post_pred": (plateau("f10_dpcc", 8, "pred_q_a"), 0.2041),
    }
    return dict(
        step_a=STEP,
        period_s=T,
        bus_v=BUS,
        speed_rad_s=OMEGA,
        fit_pre_a=FIT,
        fit_read_a=UNCERTAINTY,
        fit_interval_rad_s=[(FIT - UNCERTAINTY) / DEN, (FIT + UNCERTAINTY) / DEN],
        check={
            key: dict(native_a=v, figure_a=f, delta_a=v - f, within=abs(v - f) <= UNCERTAINTY)
            for key, (v, f) in held_out.items()
        },
        aliases={"f10_p1": "f9_p1", "f11_p1": "f9_p1"},
        cases=cases,
        certificate=cert,
        table2=ab7_bounds.table_check(),
        f13c_reading=dict(q_min_a=-0.1754, q_max_a=0.5709, pixel_allowance_a=0.045),
    ), traces
