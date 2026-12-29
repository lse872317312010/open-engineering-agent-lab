"""Zwerger/Mercorelli conditional physical observability and EKF evidence.

Identical terminal-input histories separate measurement-only noise from
actual electrical excitation. No author HIL or hardware data.
"""

import argparse
import csv
import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy.linalg import expm
from scipy.optimize import least_squares

from benchmarks import cd_dq
from benchmarks import cd_zwerger as m
from benchmarks.paper_replay_evidence import reviewed
from oeal.algorithm_model import compile_model

T = m.T
N = 1000
I0 = np.array([-40.0, 80.0])
PRIOR_A = np.array(m.INIT)
PRIOR_B = np.array([0.15e-3, 0.95e-3])
LA = np.array([0.24e-3, 0.735e-3])
LB = np.array([0.18e-3, 0.55e-3])
SRC = reviewed(m.TEXT, m.DOI, m.SHA)
R = m.MOTOR.stator_resistance_ohm
PSI = m.MOTOR.flux_linkage_wb
Q = 1e-4  # only scaling marker, not process covariance


def motor(L):
    return replace(m.MOTOR, d_inductance_h=float(L[0]), q_inductance_h=float(L[1]))


def exact_flow(L, w):
    ld, lq = L
    A = np.array(
        [
            [-R / ld, w * lq / ld, 1 / ld, 0, 0],
            [-w * ld / lq, -R / lq, 0, 1 / lq, -w * PSI / lq],
            [0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0],
        ]
    )
    return expm(T * A)[:2]


def base_voltage(w):
    return R * I0 + w * np.array([-LA[1] * I0[1], LA[0] * I0[0] + PSI])


def sequence(kind, w):
    rng = np.random.default_rng(2310)
    u = np.tile(base_voltage(w), (N, 1))
    noise = np.repeat(rng.choice([-1, 1], (N // 5, 2)), 5, axis=0)
    if kind in ("dither_d", "dither_both"):
        u += 0.20 * noise * np.array([1.0, 1.0 if kind == "dither_both" else 0.0])
    return u


def independent(L, w, u, x0=I0):
    F = exact_flow(L, w)
    i = np.array(x0)
    out = [i.copy()]
    for v in u:
        i = F @ np.r_[i, v, 1.0]
        out.append(i.copy())
    return np.array(out)


def fixture(L, w, u):
    mot = motor(L)
    i = I0.copy()
    out = [i.copy()]
    for v in u:
        i = cd_dq.advance(mot, w, i, v, T, 6)
        out.append(i.copy())
    y = np.array(out)
    exact = independent(L, w, u)
    return y, float(np.max(np.linalg.norm(y - exact, axis=1)))


def physical_observability(L, w, u):
    # normalized initial states plus two static inductances, common units across all experiments.
    scale = np.array([350.0, 350.0, 0.24e-3, 0.735e-3])
    q = np.r_[I0, L] / scale

    def fun(z):
        raw = z * scale
        return independent(raw[2:], w, u, raw[:2]).ravel() / 350.0

    eps = 1e-4
    J = np.column_stack([(fun(q + eps * d) - fun(q - eps * d)) / (2 * eps) for d in np.eye(4)])
    J2 = np.column_stack([(fun(q + eps / 2 * d) - fun(q - eps / 2 * d)) / eps for d in np.eye(4)])
    sv = np.linalg.svd(J2, compute_uv=False)
    sj = np.linalg.svd(J2[:, 2:], compute_uv=False)
    rank = int(sum(sv > max(sv) * 1e-8))
    p_rank = int(
        sum(sj > max(sv) * 1e-8)
    )  # physical parameter directions comparable to initial-current columns
    return dict(
        all_singular_values=sv.tolist(),
        parameter_singular_values=sj.tolist(),
        rank=rank,
        parameter_rank=p_rank,
        finite_difference_max_disagreement=float(np.max(abs(J - J2))),
    )


def physical_fit(L, w, u, meas):
    # Known initial current and applied terminal voltage, unknown constants Ld/Lq.
    def residual(z):
        return (independent(np.array(z) * 1e-3, w, u) - meas).ravel()

    a = least_squares(
        residual,
        PRIOR_A * 1000,
        bounds=([0.09, 0.09], [1.2, 1.2]),
        xtol=1e-10,
        ftol=1e-10,
        gtol=1e-10,
    )
    b = least_squares(
        residual,
        PRIOR_B * 1000,
        bounds=([0.09, 0.09], [1.2, 1.2]),
        xtol=1e-10,
        ftol=1e-10,
        gtol=1e-10,
    )
    return dict(
        fit_a_H=(a.x * 1e-3).tolist(),
        fit_b_H=(b.x * 1e-3).tolist(),
        rms_a=float(np.sqrt(np.mean(a.fun**2))),
        rms_b=float(np.sqrt(np.mean(b.fun**2))),
        true_rms=float(np.sqrt(np.mean(residual(np.array(L) * 1000) ** 2))),
        candidate_A_rms=float(np.sqrt(np.mean(residual(LA * 1000) ** 2))),
        candidate_B_rms=float(np.sqrt(np.mean(residual(LB * 1000) ** 2))),
    )


def local_obsv(F, ell):
    # conditional frozen virtual-voltage Jacobian, normalized input/state and output
    D = np.diag([350.0, ell])
    f = np.linalg.solve(D, F @ D)
    h = np.array([1.0, 0.0])
    o = []
    for _ in range(20):
        o.append(h.copy())
        h = h @ f
    return np.linalg.svd(np.array(o), compute_uv=False)


def ekf(fixture_key, L, w, u, y, meas, mode, tuned, adaptive, initial):
    lam = -600.0 if tuned else m.LAM
    models = []
    states = []
    oracle = []
    for j in range(2):
        spec = m.specification(SRC, j, mode, False, tuned, "synthetic")
        spec["states"]["i"]["initial"] = float(I0[j])
        spec["states"]["L"]["initial"] = float(initial[j])
        model = compile_model(spec, SRC)
        s = model.initial_state
        models.append(model)
        states.append(s)
        oracle.append((np.array([s["i"], s["L"]]), np.diag([s["p"], s["r"]])))
    rows = []
    flags = []
    mx = 0.0
    covdiff = 0.0
    Fdiff = 0.0
    for k in range(N):
        active = np.array([s["L"] for s in states]) if adaptive else initial
        if not 0 < active[0] < active[1] < 0.002:
            flags.append("active_domain")
            break
        # Source feedback cancellation interpreted with explicit active estimate.
        ff = (R + lam * active) * y[k] + w * np.array(
            [-active[1] * y[k, 1], active[0] * y[k, 0] + PSI]
        )
        virtual = u[k] - ff
        rr = [
            fixture_key,
            mode,
            int(tuned),
            int(adaptive),
            float(initial[0]),
            float(initial[1]),
            k,
            *y[k],
            *meas[k + 1],
            *u[k],
            *virtual,
        ]
        scores = []
        post = []
        sig = []
        for j in range(2):
            sample = dict(
                v=float(virtual[j]),
                meas=float(meas[k + 1, j]),
                q0=float(meas[k, 1]),
                q1=float(meas[k + 1, 1]),
            )
            result = models[j].step(sample, states[j])
            st = result["state"]
            states[j] = st
            xe, pe, jac = m.reference(j, mode, sample, *oracle[j], tuned)
            oracle[j] = (xe, pe)
            p = np.array([[st["p"], st["s"]], [st["s"], st["r"]]])
            F = np.array([result["signals"][v] for v in ("f", "j", "u", "z")]).reshape(2, 2)
            s = local_obsv(F, float(initial[j]))
            scores.append(s.tolist())
            mx = max(mx, abs(xe[0] - st["i"]), abs(xe[1] - st["L"]))
            covdiff = max(covdiff, float(np.linalg.norm(p - pe) / max(1e-20, np.linalg.norm(pe))))
            Fdiff = max(Fdiff, float(np.max(abs(F - jac) / np.maximum(1.0, abs(jac)))))
            post.extend([st["i"], st["L"]])
            sig.append(math.sqrt(max(0.0, st["r"])))
            if np.linalg.eigvalsh(p).min() <= 0:
                flags.append("covariance")
        rr.extend([*post, *sig, *scores[0], *scores[1]])
        valid = 0 < states[0]["L"] < states[1]["L"] < 0.002
        if not valid:
            flags.append("posterior_domain")
        rr.append(int(bool(flags)))
        rows.append(rr)
        if flags:
            break
    return dict(
        fixture=fixture_key,
        mode=mode,
        tuned=tuned,
        adaptive=adaptive,
        prior=initial.tolist(),
        status=flags[0] if flags else "complete",
        steps=len(rows),
        last_L_H=[states[0]["L"], states[1]["L"]],
        last_sigma_L_H=[math.sqrt(max(0.0, s["r"])) for s in states],
        last_error_L_H=(np.array([s["L"] for s in states]) - L).tolist(),
        last_local_frozen_gramian_singular=scores,
        max_ref_i_L=mx,
        max_cov_rel=covdiff,
        max_jac_rel=Fdiff,
    ), rows


# Four physical terminal inputs; same voltage record for both candidate plants.
specs = [
    ("steady", 0.0, "steady"),
    ("dither_d", 0.0, "dither_d"),
    ("dither_both", 0.0, "dither_both"),
    ("rotating_steady_A_voltage", 125.0, "steady"),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new evidence directory")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    output = args.output
    output.mkdir(parents=True, exist_ok=False)
    results = []
    alltrace = []
    plantrows = []
    phys = []
    for tag, w, kind in specs:
        u = sequence(kind, w)
        a, errA = fixture(LA, w, u)
        b, errB = fixture(LB, w, u)
        sep = float(np.max(np.linalg.norm(a - b, axis=1)))
        for plant, L, y, err in [("A", LA, a, errA), ("B", LB, b, errB)]:
            key = f"{tag}_{plant}"
            ob = physical_observability(L, w, u)
            rng = np.random.default_rng(179)
            noise = rng.normal(0, 0.1, size=y.shape)
            noise[0] = 0.0
            for k in range(N):
                plantrows.append([key, k, *y[k], *y[k + 1], *u[k], *noise[k + 1]])
            for label, meas in [("clean", y), ("measurement_only_noise", y + noise)]:
                f = physical_fit(L, w, u, meas)
                phys.append(
                    dict(
                        fixture=key,
                        noise=label,
                        voltage_kind=kind,
                        speed=w,
                        actual_L_H=L.tolist(),
                        max_native_independent_a=err,
                        max_actual_current_a=float(np.max(np.linalg.norm(y, axis=1))),
                        A_B_trajectory_separation_a=sep,
                        **ob,
                        **f,
                    )
                )
                # Both plants and noise variants for steady and two-axis excitation.
                # d-only and rotating checks retain geometry/physical fit and source body only.
                variants = [("body", True, True, PRIOR_A), ("body", True, False, PRIOR_A)]
                if tag in ("steady", "dither_both"):
                    variants += [
                        ("listing", True, True, PRIOR_A),
                        ("cross", True, True, PRIOR_A),
                        ("body", False, True, PRIOR_A),
                        ("body", True, True, PRIOR_B),
                    ]
                for mode, tuned, adaptive, initial in variants:
                    kk = f"{key}/{label}"
                    result, rows = ekf(kk, L, w, u, y, meas, mode, tuned, adaptive, initial)
                    results.append(result)
                    alltrace.extend(rows)
                    print(
                        kk,
                        mode,
                        tuned,
                        adaptive,
                        initial.tolist(),
                        result["status"],
                        result["last_L_H"],
                        result["last_sigma_L_H"],
                        flush=True,
                    )
    out = output
    (out / "results.json").write_text(
        json.dumps(dict(physical=phys, ekf=results), indent=2, allow_nan=False)
    )
    with (out / "plant.csv").open("w") as f:
        wr = csv.writer(f)
        wr.writerow(
            [
                "fixture",
                "period",
                "id",
                "iq",
                "id_next",
                "iq_next",
                "ud",
                "uq",
                "nd_next",
                "nq_next",
            ]
        )
        wr.writerows(plantrows)
    with (out / "ekf.csv").open("w") as f:
        wr = csv.writer(f)
        wr.writerow(
            [
                "fixture",
                "mode",
                "tuned",
                "adaptive",
                "init_Ld",
                "init_Lq",
                "period",
                "id",
                "iq",
                "meas_id_next",
                "meas_iq_next",
                "ud",
                "uq",
                "vd",
                "vq",
                "post_id",
                "post_Ld",
                "post_iq",
                "post_Lq",
                "sigma_Ld",
                "sigma_Lq",
                "obs_d_s1",
                "obs_d_s2",
                "obs_q_s1",
                "obs_q_s2",
                "stop",
            ]
        )
        wr.writerows(alltrace)


if __name__ == "__main__":
    main()
