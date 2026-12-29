"""Zhu review §III and App.A. Distinguish identifiability from voltage-port bias."""

import argparse
from dataclasses import asdict
from itertools import product
from pathlib import Path

import numpy as np

from benchmarks import cd_dq
from benchmarks.paper_replay_evidence import (
    PAPER,
    archive_stream,
    digest,
    equation,
    publish,
    replay,
    reviewed,
)
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.models import MotorParameters, PMSMInput, PMSMState, state_derivative

TEXT = PAPER / "cd_zhu.md"
SHA = "2deed2cd968c3f65021369e0ecc15e20a2bbfbb61ea3d1f4be09c0282441cd31"
DOI = "10.1109/ACCESS.2021.3072959"
MOTOR = MotorParameters(0.2, 0.0005, 0.0007, 0.014, 4, 0.002)
DIRECTIONS = ((0.0, 1.0), (0.0, -1.0), (0.6, 0.8), (-0.6, 0.8), (0.6, -0.8), (-0.6, -0.8))
SCALE = np.array([0.1, 0.001, 0.001, 0.01, 1.0])
DROP, DT, P0 = 0.4, 5e-6, 1e4


def operating(amp, unit, omega):
    i = amp * np.asarray(unit)
    d, q = i
    v = np.array([0.2 * d - omega * 0.0007 * q, 0.2 * q + omega * (0.0005 * d + 0.014)])
    slope = state_derivative(PMSMState(*i, omega / 4), PMSMInput(*v), MOTOR)
    if np.hypot(slope.id_a, slope.iq_a) > 1e-9:
        raise ValueError("non-equilibrium inputs")
    a = np.array([[d, 0.0, -omega * q, 0.0, unit[0]], [q, omega * d, 0.0, omega, unit[1]]])
    return i, v, v + DROP * np.array(unit), a


def training(amps, requested, n):
    if n not in (4, 5) or not set(amps).issubset({2.0, 5.0}) or not amps:
        raise ValueError("invalid training set")
    design, targets, raw = [], [], []
    for amp, unit, speed in product(amps, DIRECTIONS, (200.0, 600.0)):
        i, v, u, a = operating(amp, unit, speed)
        design.extend(a[:, :n] * SCALE[:n])
        targets.extend(u if requested else v)
        raw.append([len(raw), speed, *i, *v, *u])
    return np.array(design), np.array(targets), raw


def qr_fit(a, y):
    """No regularizer used for rank or holdout."""
    s = np.linalg.svd(a, compute_uv=False)
    rank = int(sum(s > 1e-10 * s[0]))
    out = dict(rank=rank, singular=s.tolist(), estimate=None)
    if rank != a.shape[1]:
        return out
    q, r = np.linalg.qr(a)
    x = np.linalg.solve(r, q.T @ y)
    independent = np.linalg.lstsq(a, y, rcond=1e-10)[0]
    return out | dict(
        estimate=(x * SCALE[: len(x)]).tolist(),
        training_max_v=float(max(abs(a @ x - y))),
        qr_svd_error=float(max(abs(x - independent))),
    )


def spec(src, n, right):
    idx = range(n)
    eqs, states, updates = [], {}, {}

    def add(name, expr, anchor="A.4 projection"):
        eqs.append(equation(src, anchor, name, expr, "1"))

    def reg(key, expr, anchor, init=0.0):
        states[key] = dict(initial=init, unit="1")
        add("new" + key, expr, anchor)
        updates[key] = "new" + key

    add("res", "y-(" + "+".join(f"x{i}*w{i}" for i in idx) + ")", "A.2 residual")
    add("den", "1+" + "+".join(f"x{i}*q{i}" for i in idx))
    for i in idx:
        add(f"q{i}", "+".join(f"p{i}{j}*x{j}" for j in idx))
        add(f"k{i}", f"q{i}/den")
        reg(f"w{i}", f"w{i}+k{i}*res", "A.3 estimate")
        label = "A.5 right" if right else "A.5 alternative"
        if right:
            add(f"z{i}", "+".join(f"p{i}{j}*k{j}" for j in idx), label)
        else:
            add(f"z{i}", "+".join(f"x{j}*p{j}{i}" for j in idx), label)
        for j in idx:
            diff = f"z{i}*x{j}" if right else f"k{i}*z{j}"
            reg(f"p{i}{j}", f"p{i}{j}-{diff}", label, P0 if i == j else 0.0)
    return dict(
        schema="oeal.algorithm-spec/1",
        id=f"zhu-rls-{n}-" + ("right" if right else "left"),
        source_sha256=SHA,
        period_s=1.0,
        inputs={f"x{i}": "1" for i in idx} | dict(y="1"),
        outputs={f"theta{i}": f"neww{i}" for i in idx},
        states=states,
        updates=updates,
        equations=eqs,
        parameters={},
        assumptions=[
            "One index per scalar observation. No physical sampling clock.",
            "Scaled columns, lambda=1. Right is printed, left independent.",
        ],
    )


def estimate(root, name, src, a, y, right=False):
    n = a.shape[1]
    # Restrict the literal branch to the first four rows. No indefinite covariance reuse.
    if right:
        a, y = a[:4], y[:4]
    inputs = [
        {f"x{j}": float(z) for j, z in enumerate(row)} | dict(y=float(v))
        for row, v in zip(a, y, strict=True)
    ]
    receipt, cols, rows = replay(root / name, TEXT, src, spec(src, n, right), inputs)
    history = []
    for k, row in enumerate(rows, 1):
        p = np.array(
            [[row[cols.index(f"state_after.p{i}{j}")] for j in range(n)] for i in range(n)]
        )
        x = np.array([row[cols.index(f"output.theta{i}")] for i in range(n)])
        q, r = np.linalg.qr(np.vstack([np.eye(n) / np.sqrt(P0), a[:k]]))
        independent = np.linalg.solve(r, q.T @ np.r_[np.zeros(n), y[:k]])
        inv_r = np.linalg.inv(r)
        cov = inv_r @ inv_r.T
        history.append(
            [
                k,
                max(abs(x - independent)),
                np.linalg.norm(p - cov) / np.linalg.norm(cov),
                np.linalg.norm(p - p.T),
                np.linalg.eigvalsh((p + p.T) * 0.5)[0],
                *independent,
            ]
        )
    np.savetxt(
        root / name / "independent.csv",
        history,
        delimiter=",",
        comments="",
        header="row,x_error,p_rel_error,asymmetry,min_sym_eig,"
        + ",".join(f"qr{i}" for i in range(n)),
    )
    z = np.array(history)
    return dict(
        receipt=receipt,
        right=right,
        max_scaled_state_error=float(max(z[:, 1])),
        max_P_relative=float(max(z[:, 2])),
        max_skew=float(max(z[:, 3])),
        min_sym_eigenvalue=float(min(z[:, 4])),
        rls_final=(x * SCALE[:n]).tolist(),
    )


def holdout(estimate, port, amp):
    """Constant direction hold over 1 ms. Terminal control gets known drop."""
    if port not in ("terminal", "requested") or len(estimate) not in (4, 5):
        raise ValueError("unidentified voltage interface")
    rows = []
    peak = mismatch = error = 0.0
    for speed, unit in product((-400.0, 400.0), DIRECTIONS):
        start, v, _, a = operating(amp, unit, speed)
        model = a[:, : len(estimate)] @ estimate
        # Terminal positive control uses an independently supplied known fixture drop.
        request = model + (DROP * np.array(unit) if port == "terminal" else 0.0)
        applied = request - DROP * np.array(unit)
        mismatch = max(mismatch, float(np.linalg.norm(applied - v)))
        x = initial = start.copy()
        for j in range(201):
            exact = cd_dq.matrix(MOTOR, speed, j * DT) @ np.r_[initial, applied, 1.0]
            error = max(error, float(np.linalg.norm(x - exact)))
            peak = max(peak, float(np.linalg.norm(x - start)))
            rows.append([len(rows), j * DT, speed, *start, *v, *request, *applied, *x, *exact])
            if j < 200:
                x = cd_dq.advance(MOTOR, speed, x, applied, DT)
    return rows, dict(
        voltage_error_v=mismatch, max_current_error_a=peak, max_analytic_error_a=error
    )


def monitor(estimate, port, amp):
    """Check if simple integral feedback can mask the same voltage-port bias."""
    if port not in ("terminal", "requested") or amp not in (2, 5, 10):
        raise ValueError("unknown integration fixture")
    h, w = 0.00005, 400.0
    unit = (0.0, 1.0)
    seed, v, _, a = operating(amp, unit, w)
    feed = a[:, : len(estimate)] @ estimate
    drop = DROP * np.array(unit)
    if port == "terminal":
        feed += drop
    ctrl = CurrentPIParameters(1.0, 400.0, 1.0, 400.0, 24 / np.sqrt(3), 12.0, 800.0)
    x = seed.copy()
    pi = CurrentPIState()
    rows = []
    for k in range(1000):
        c = current_control_step(
            ctrl,
            pi,
            reference_d_a=seed[0],
            reference_q_a=seed[1],
            measured_d_a=x[0],
            measured_q_a=x[1],
            period_s=h,
            feedforward_d_v=feed[0],
            feedforward_q_v=feed[1],
        )
        request = np.array([c.vd_v, c.vq_v])
        applied = request - drop
        if c.voltage_limited or c.current_reference_limited or x[1] <= 0:
            raise ValueError("masking check requires fixed q direction and headroom")
        exact = cd_dq.matrix(MOTOR, w, h) @ np.r_[x, applied, 1.0]
        end = cd_dq.advance(MOTOR, w, x, applied, h, 10)
        pi = c.next_state
        rows.append(
            [k * h, *x, *feed, pi.integral_d_v, pi.integral_q_v, *request, *applied, *end, *exact]
        )
        x = end
    z = np.array(rows)
    return rows, dict(
        estimate=estimate,
        hold_a=amp,
        max_current_error_a=float(max(np.linalg.norm(z[:, 11:13] - seed, axis=1))),
        terminal_error_a=float(np.linalg.norm(x - seed)),
        terminal_integral_v=z[-1, 5:7].tolist(),
        balance_error_v=float(np.linalg.norm(z[-1, 5:7] + feed - (v + drop))),
        exact_max_a=float(np.max(abs(z[:, 11:13] - z[:, 13:15]))),
    )


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    src = reviewed(TEXT, f"Zhu {DOI}, published edition §III, Appendix A", SHA)
    runs, streams, validation, feedback = {}, {}, {}, {}
    for name, amps, requested, n in (
        ("requested4", [5], True, 4),
        ("applied4", [5], False, 4),
        ("colliding5", [5], True, 5),
        ("two_rings5", [2, 5], True, 5),
    ):
        a, y, raw = training(amps, requested, n)
        streams[name] = archive_stream(
            root,
            name,
            "duty_index omega_rad_s id_a iq_a terminal_d_v terminal_q_v request_d_v request_q_v",
            raw,
            "Observation index only. Each row contributes d then q at equilibrium.",
        )
        result = qr_fit(a, y)
        runs[name] = estimate(root, name, src, a, y) | dict(qr=result)
        if name == "requested4":
            runs["right"] = estimate(root, "right", src, a, y, True)
        if result["estimate"] is None:
            continue
        for amp in (2, 5, 10):
            key = f"{name}_{amp}"
            trace, validation[key] = holdout(
                result["estimate"], "requested" if requested else "terminal", amp
            )
            streams[key] = archive_stream(
                root,
                key,
                "duty_index elapsed_s omega_rad_s seed_d_a seed_q_a exact_d_v exact_q_v "
                "requested_d_v requested_q_v applied_d_v applied_q_v id_a iq_a ref_d_a ref_q_a",
                trace,
                "Independent 201-point holds starting at truth, elapsed time resets. "
                "duty_index is a dimensionless row index. Reference is matrix exponential.",
            )
            closed, feedback[key] = monitor(
                result["estimate"], "requested" if requested else "terminal", amp
            )
            streams["pi_" + key] = archive_stream(
                root,
                "pi_" + key,
                "time_s id_a iq_a feed_d_v feed_q_v zi_d_v zi_q_v request_d_v request_q_v "
                "applied_d_v applied_q_v end_d_a end_q_a exact_d_a exact_q_a",
                closed,
                "Synthetic PI at fixed q hold. Integral after update, then a 50 us "
                "native dq hold and one-step matrix reference.",
            )
    right = runs["right"]
    checks = dict(
        literal_loss_of_symmetry=right["max_skew"] > 1 and right["min_sym_eigenvalue"] < 0,
        qr_reference=all(
            max(z["max_P_relative"], z["max_scaled_state_error"]) < 1e-8
            and z["min_sym_eigenvalue"] > 0
            for z in runs.values()
            if not z["right"]
        ),
        single_ring_alias=abs(runs["requested4"]["qr"]["estimate"][0] - 0.28) < 1e-12
        and runs["requested4"]["qr"]["training_max_v"] < 1e-12,
        rank_gate=runs["colliding5"]["qr"]["estimate"] is None
        and runs["colliding5"]["qr"]["rank"] == 4
        and runs["two_rings5"]["qr"]["rank"] == 5,
        positive_controls=all(
            v["max_current_error_a"] < 1e-10
            for k, v in validation.items()
            if not k.startswith("requested4")
        ),
        negative=all(
            abs(validation[f"requested4_{a}"]["voltage_error_v"] - v) < 1e-12
            for a, v in ((2, 0.24), (5, 0.0), (10, 0.4))
        )
        and validation["requested4_10"]["max_current_error_a"] > 0.59,
        feedback_mask=all(
            v["terminal_error_a"] < 1e-6 and v["balance_error_v"] < 1e-6 and v["exact_max_a"] < 1e-9
            for v in feedback.values()
        )
        and feedback["requested4_10"]["terminal_integral_v"][1] < -0.39,
        plant_reference=all(v["max_analytic_error_a"] < 1e-9 for v in validation.values()),
    )
    return publish(
        root,
        __file__,
        DOI,
        runs,
        streams,
        dict(
            type="review_example_only",
            single_controller="not_applicable",
            motor=asdict(MOTOR),
            fixed_directions=list(DIRECTIONS),
            train_speeds_rad_s=[200, 600],
            drop_v=DROP,
            scale=SCALE.tolist(),
            P0=P0,
            forgetting=1.0,
            rank_rtol=1e-10,
            holdout_dt_s=DT,
            holdout_steps=200,
            holdout_rad_s=[-400, 400],
            validation=validation,
            feedback=feedback,
            feedback_condition="Supplementary q-axis PI with equilibrium feedforward. "
            "Fixed drop [0,.4] V. 400 rad/s, 1000 ticks × 50 µs, 10 RK4 substeps. "
            "Each PI 1 V/A, 400 V/As, 800/s, bus 24 V, norm 12 A. Zero integrals.",
            comparison="Unregularized QR fits drive fixed-direction loss holds. The terminal fit "
            "receives the true drop separately. RLS has its own prior-augmented QR.",
            binding_dq=digest(cd_dq.__file__),
        ),
        [
            "Overview only. No single paper controller or single hardware benchmark applies.",
            "The fixed radial drop is a synthetic witness. Physical dead time was not simulated.",
            "Right versus left covariance multiplication differs. No author erratum assumed.",
        ],
        checks,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    raise SystemExit(run(parser.parse_args().output))
