"""Quarantined EKF offers: scaled conditioning versus single-hold physical consistency."""

import argparse
import math
from dataclasses import asdict, replace
from itertools import product
from pathlib import Path

import numpy as np

from benchmarks import cd3_zwerger as z
from benchmarks import cd_dq
from benchmarks.paper_replay_evidence import archive_stream, publish, replay, reviewed
from oeal.algorithm_model import compile_model
from oeal.current_control import CurrentPIParameters, CurrentPIState, radial_limit

m, a, B = z.m, z.a, z.B
CASES = (
    ("body", 575, "stress"),
    ("source", 125, "clean"),
    ("restricted", 575, "clean"),
    ("body", 475, "stress"),
    ("cross", 125, "noise"),
    ("source", 200, "clean"),
)
POLICIES = ("lag", "cond", "physical", "linked")
LIMIT, TOL = 10.0, 1e-7


def condition(f, ell):
    """2-norm of the dimensionless transition times the norm of its inverse."""
    f = np.asarray(f, float)
    if f.shape != (2, 2) or not np.isfinite(f).all() or not 0 < ell < math.inf:
        raise ValueError("invalid scale or Jacobian")
    d = np.array([350.0, ell])
    return float(np.linalg.cond((f * d) / d[:, None]))


def excess(g, r):
    """Maximum signed face excess (A) of a 2D zonotope. Zero matrix uses axis checks."""
    g, r = np.asarray(g, float), np.asarray(r, float)
    if (
        g.ndim != 2
        or g.shape[0] != 2
        or r.shape != (2,)
        or not g.size
        or not np.isfinite(g).all()
        or not np.isfinite(r).all()
    ):
        raise ValueError("invalid uncertainty set")
    if not g.any():
        return float(max(abs(r)))
    if np.linalg.matrix_rank(g) != 2:
        raise ValueError("full dimension required")
    n = g[:, g.any(axis=0)].T[:, ::-1] * [-1, 1]
    n /= np.linalg.norm(n, axis=1)[:, None]
    return float(max(abs(n @ r) - abs(n @ g).sum(axis=1)))


def admissible(pair):
    return len(pair) == 2 and 0 < pair[0] < pair[1] <= 0.002


def plant(pair):
    return replace(m.MOTOR, d_inductance_h=pair[0], q_inductance_h=pair[1])


def witness(pair, w, y, y1, v, eps, delta=0.0):
    """Hold consistency using only measured endpoints and terminal V. Component bounds A,V."""
    if (
        not admissible(pair)
        or not np.isfinite([w, eps, delta]).all()
        or min(eps, delta) < 0
        or np.shape([y, y1, v]) != (3, 2)
    ):
        raise ValueError("outside proxy domain")
    flow = cd_dq.matrix(plant(pair), w, m.T)
    g = np.c_[eps * np.eye(2), -eps * flow[:, :2], delta * flow[:, 2:4]]
    return excess(g, y1 - flow @ np.r_[y, v, 1.0])


def propagate(matrix, residual, radius, previous=None):
    """Intersect the image of a convex ADC-error polygon with the next component box."""
    if previous is None:
        previous = radius * np.array([[-1.0, -1.0], [1.0, -1.0], [1.0, 1.0], [-1.0, 1.0]])
    poly = previous @ matrix.T + residual
    for axis in (0, 1):
        for side in (-1, 1):
            if not len(poly):
                return poly
            clipped = []
            p = poly[-1]
            for q in poly:
                a, b = side * p[axis] - radius, side * q[axis] - radius
                if (a > 0) != (b > 0):
                    clipped.append(p + a / (a - b) * (q - p))
                if b <= 0:
                    clipped.append(q)
                p = q
            poly = np.asarray(clipped).reshape(-1, 2)
    return poly


def drive(root, streams, src, kind, w, scene, release, policy):
    key = f"{kind}_{w}_{scene}_{release}_{policy}"
    mode, tuned, fit, specs = z.filters(src, kind)
    models = [compile_model(spec, src) for spec in specs]
    states = [model.initial_state for model in models]
    oracle = [(np.array([s["i"], s["L"]]), np.diag([s["p"], s["r"]])) for s in states]
    s = a.challenge(B, scene)
    _, ref, noise, cap, pulse = s
    eps = 0.0 if scene == "clean" else 0.002 * B.ref_a
    lam = -600.0 if tuned else m.LAM
    gains = (0.144, 86.4, 0.441, 264.6) if tuned else (0.195, 21.0, 0.47, 51.0)
    pi = CurrentPIParameters(*gains, B.bus_v / math.sqrt(3), B.ref_a, 700.0)
    state = CurrentPIState()
    seq, hist = [[], []], [[], []]
    x, used = np.array(z.START), np.array(m.INIT)
    rows, gate, violations = [], [], []
    status = "complete"
    polygon = None
    for k in range(a.N):
        y = x + noise[k]
        # No endpoint, truth, or new estimate in this command.
        ff = a.flux_voltage([0.03, *used, 0.08], y, w) + lam * used * y
        cmd, state, _ = a.pi_step(pi, state, ref[k], y, m.T, ff)
        v = np.array(radial_limit(*(cmd + pulse[k]), cap[k]))
        truth = z.inductance(x[1])
        motor = plant(truth)
        end = cd_dq.advance(motor, w, x, v, m.T, 6)
        exact = cd_dq.matrix(motor, w, m.T) @ np.r_[x, v, 1.0]
        y1 = end + noise[k + 1]
        if max(np.linalg.norm(end), np.linalg.norm(y1)) > B.stop_a:
            violations.append("current_stop")
        if min(y1[1], end[1]) < 0:
            violations.append("proxy_stop")
        pair = np.array([states[0]["L"], states[1]["L"] if k >= 120 else m.INIT[1]])
        valid = admissible(pair)
        score = witness(pair, w, y, y1, v, eps) if valid else 0.0
        loose = witness(pair, w, y, y1, v, eps, 1.0) if valid else 0.0
        cond = []
        if not violations:
            for j in range(2):
                sample = dict(
                    v=float(v[j] - ff[j]), meas=float(y1[j]), q0=float(y[1]), q1=float(y1[1])
                )
                seq[j].append(sample)
                out = models[j].step(sample, states[j])
                st = states[j] = out["state"]
                est, cov, jac = m.reference(j, mode, sample, *oracle[j], tuned, fit)
                oracle[j] = est, cov
                pred = np.array([[st["p"], st["s"]], [st["s"], st["r"]]])
                f = np.array([out["signals"][c] for c in ("f", "j", "u", "z")]).reshape(2, 2)
                cond.append(condition(f, m.INIT[j]))
                hist[j].append(
                    [
                        k * m.T,
                        *est,
                        *cov.ravel(),
                        *jac.ravel(),
                        cond[j],
                        abs(st["i"] - est[0]),
                        abs(st["L"] - est[1]),
                        np.linalg.norm(pred - cov) / max(np.linalg.norm(cov), 1e-12),
                        np.max(abs(f - jac) / np.maximum(1.0, abs(jac))),
                    ]
                )
                if np.linalg.eigvalsh(pred)[0] <= 0:
                    violations.append("covariance_stop")
            if not admissible([st["L"] for st in states]):
                violations.append("estimate_stop")
            if not 0 <= states[1]["i"] <= 350 or (
                mode != "cross" and not -350 <= states[0]["i"] <= 0
            ):
                violations.append("polynomial_stop")
        if violations:
            status = violations[0]
        ready = k >= release and k + 1 < a.N and not violations
        bad = bool(cond) and max(cond if k >= 120 else cond[:1]) > LIMIT
        permit = (
            ready
            and valid
            and {"lag": True, "cond": not bad, "physical": score <= TOL, "linked": score <= TOL}[
                policy
            ]
        )
        if policy == "linked" and permit:
            flow = cd_dq.matrix(plant(pair), w, m.T)
            residual = y1 - flow @ np.r_[y, v, 1.0]
            polygon = propagate(flow[:, :2], residual, eps + TOL, polygon)
            permit = bool(len(polygon))
        if not permit:
            polygon = None
        # Truth metrics only audit this decision, they are never control inputs.
        reality = witness(truth, w, y, y1, v, eps)
        gate.append(
            [
                k * m.T,
                *(truth * 1000),
                *(used * 1000),
                *(pair * 1000),
                *ff,
                *(v - ff),
                *y1,
                score,
                loose,
                reality,
                int(valid),
                int(ready),
                int(bad),
                int(permit),
            ]
        )
        rows.append(a.trial(k, B, s, motor, w, x, cmd, cmd, v, v, end, exact, bool(violations)))
        if violations:
            break
        used = pair if permit else np.array(m.INIT)
        x = end

    record = a.score(root, streams, key, B, scene, rows, status)
    streams[key + "_test"] = archive_stream(
        root,
        key + "_test",
        "time_s actual_d_v actual_q_v used_d_v used_q_v offer_d_v offer_q_v ff_d_v ff_q_v "
        "virtual_d_v virtual_q_v next_adc_d_a next_adc_q_a excess_a loose_a truth_excess_a "
        "contacts enabled predictor_fallback resolved_transition",
        gate,
        "L times 1000 A/s. Test offer from k on k to k+1. Excess for known and ±1 V "
        "terminal (zero placeholders on invalid L). Flags: valid L, ready, condition >10, "
        "offer accepted for k+1. Truth never feeds test.",
    )
    r = np.array(gate)
    good, ready, bad, go = r[:, -4:].astype(bool).T
    eligible = good & ready
    ok = r[:, 13] <= TOL
    far = (abs(r[:, 5:7] / r[:, 1:3] - 1) > 0.2).any(axis=1)
    record.update(
        kind=kind,
        pi=asdict(pi),
        lambda_per_s=lam,
        policy=policy,
        release=[release, 120],
        violations=violations,
        epsilon_a=eps,
        truth_max_a=float(max(r[:, 15])),
        ready=int(ready.sum()),
        mixed=int((~good & ready).sum()),
        applied=int(go.sum()),
        far_applied=int((go & far).sum()),
        disconnected=int((eligible & ok & ~go).sum()) if policy == "linked" else 0,
        ill=int((eligible & bad).sum()),
        physical=int((eligible & ok).sum()),
        calm_conflict=int((eligible & ~bad & ~ok).sum()),
        far_fit=int((eligible & ok & far).sum()),
        loose_fit=int((eligible & (r[:, 14] <= TOL)).sum()),
    )
    runs = {}
    for j, ax in enumerate("dq"):
        name = "ekf_" + key + "_" + ax
        rec, _, _ = replay(root / name, m.TEXT, src, specs[j], seq[j])
        np.savetxt(
            root / name / "independent.csv",
            hist[j],
            delimiter=",",
            comments="",
            header="time_s,i_a,L_h,p00,p01,p10,p11,F00,F01,F10,F11,condition,"
            "di_a,dL_h,relP,scaled_dF",
        )
        values = np.array(hist[j])
        runs[name] = dict(
            receipt=rec,
            max_condition=float(max(values[:, 11])),
            reference_i_L_P_F=np.max(values[:, -4:], axis=0).tolist(),
        )
    return key, record, runs


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    src = reviewed(m.TEXT, m.DOI, m.SHA)
    streams, cases, runs = {}, {}, {}
    # Keep the complete exploratory speed scan, including the two matched speeds above.
    jobs = list(product(CASES, (60, 120), POLICIES))
    jobs += [(("source", w, "clean"), 60, "lag") for w in range(50, 251, 25) if w not in (125, 200)]
    for case, release, policy in jobs:
        key, record, new = drive(root, streams, src, *case, release, policy)
        cases[key] = record
        runs.update(new)
    vals = cases.values()
    checks = dict(
        flow=all(c["max_flow_error_a"] < TOL and c["truth_max_a"] <= TOL for c in vals),
        eligibility=all(c["loose_fit"] >= c["physical"] for c in vals),
        retained=all(("rms_a" in c) == (not c["violations"]) for c in vals),
        mix=any(c["mixed"] for c in vals),
        quarantine=all(
            c["applied"]
            == (
                c["physical"] - c["disconnected"]
                if c["policy"] in ("physical", "linked")
                else c["ready"] - c["mixed"] - (c["ill"] if c["policy"] == "cond" else 0)
            )
            for c in vals
        ),
        cond_miss=any(c["calm_conflict"] for c in vals),
        weak=any(c["far_fit"] for c in vals),
        shared=any(c["disconnected"] for c in vals),
        independent=all(max(d["reference_i_L_P_F"]) < 1e-6 for d in runs.values()),
    )
    return publish(
        root,
        __file__,
        m.DOI,
        runs,
        streams,
        dict(
            base="49dafac73faeb7696aafa45c1ff489c4a3182b41",
            layers=[
                "reduced EKF and independent rejection tests",
                "limited native electrical simulation only",
                "paper metrics unverified",
                "hardware unverified",
            ],
            source="ISA Trans 158 (2025) pp455–459,464–465 Eqs9,13–18,33–50,61–69.",
            bench=asdict(B),
            motor_nominal=asdict(m.MOTOR),
            initial_a=z.START,
            initial_h=m.INIT,
            holdout=z.TEST,
            markers=m.PLOTS,
            stages=a.STAGES,
            ticks=a.WIDTH,
            condition_limit=LIMIT,
            blocks=CASES,
            probe="Source lag split, 50..250 step 25 rad/s. 200 selected as a mixed-L witness.",
            margin_a=TOL,
            linked="Carry feasible ADC errors through accepted holds. Reset on any rejection. "
            "Component bound epsilon+margin. No continuity claim across resets.",
            cases=cases,
            challenge="cd3_common.challenge, seed 72903. Stress cap [96,112), pulse [132,148).",
            rejection="At k+1 use pair proposed at k only after completed hold. Else INIT. "
            "Stop on invalid posterior, covariance, proxy or current. No state repair.",
        ),
        [
            "Synthetic left-held L proxy. Unknown true map, coefficients and switching epochs.",
            "Independent guard experiment, not author controller or evidence of stability.",
        ],
        checks,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    raise SystemExit(run(p.parse_args().output))
