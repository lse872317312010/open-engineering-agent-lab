"""Zhu review only. Rank, finite voltage-resolution bounds and independent transfer."""

import argparse
from dataclasses import asdict
from itertools import product
from pathlib import Path

import numpy as np

from benchmarks import cd3_common as a
from benchmarks import cd_zhu as z
from benchmarks.paper_replay_evidence import archive_stream, reviewed

B = a.Bench(0.0001, 24.0, 6.5, 10.0, 0.0007, -0.22)
EPS, MAX_R = 0.004, 0.01
TEST = ((0.8, 0.6), (0.8, -0.6), (-0.8, 0.6), (-0.8, -0.6), (0.28, 0.96), (-0.28, -0.96))
DESIGNS = {
    "alias": ((5.0,), True, 4),
    "singular": ((5.0,), True, 5),
    "near": ((5.0, 5.10), True, 5),
    "spread": ((2.0, 5.0), True, 5),
    "terminal": ((2.0, 5.0), False, 4),
}


def design(label):
    if label not in DESIGNS:
        raise ValueError("unknown training design")
    amps, requested, n = DESIGNS[label]
    rows, x, y = [], [], []
    for amp, d, w in product(amps, z.DIRECTIONS, (200.0, 600.0)):
        i, v, u, m = z.operating(amp, d, w)
        err = (EPS if amp == amps[0] else -EPS) * np.array(d)
        observed = (u if requested else v) + err
        x.extend(m[:, :n] * z.SCALE[:n])
        y.extend(observed)
        rows.append([len(rows), w, *i, *v, *u, *err, *observed])
    return np.array(x), np.array(y), rows


def reliability(x, nuisance_included):
    """Worst absolute R error over a box of voltage errors. Assumes exact regressors."""
    if np.linalg.matrix_rank(x, tol=np.linalg.norm(x, ord=2) * 1e-10) < x.shape[1]:
        return dict(status="reject_rank", r_bound_ohm=None)
    if not nuisance_included:
        return dict(status="reject_wrong_port", r_bound_ohm=None)
    gain = np.linalg.pinv(x, rcond=1e-10)[0] * z.SCALE[0]
    bound = float(np.linalg.norm(gain, ord=1) * EPS)
    return dict(
        status="conditional" if bound <= MAX_R else "reject_resolution",
        r_bound_ohm=bound,
        maximizer_v=(EPS * np.sign(gain)).tolist(),
    )


def validate(qr, rls, requested):
    rows = []
    for amp, d, w in product((1.5, 3.5, 6.5, 9.0), TEST, (-400.0, 400.0, 900.0)):
        i, v, u, m = z.operating(amp, d, w)
        truth = u if requested else v
        qr_v = m[:, : len(qr)] @ qr
        rls_v = m[:, : len(rls)] @ rls
        rows.append(
            [
                len(rows),
                w,
                *i,
                *truth,
                *qr_v,
                *rls_v,
                np.linalg.norm(qr_v - truth),
                np.linalg.norm(rls_v - truth),
            ]
        )
    return rows


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    src = reviewed(z.TEXT, z.DOI, z.SHA)
    runs, streams, cases = {}, {}, {}
    pool = {"prior": [0.16, 0.00055, 0.00063, 0.012]}
    for key, (amps, requested, n) in DESIGNS.items():
        x, y, rows = design(key)
        streams["train_" + key] = archive_stream(
            root,
            "train_" + key,
            "duty_index omega_rad_s id_a iq_a terminal_d_v terminal_q_v request_d_v request_q_v "
            "error_d_v error_q_v observed_d_v observed_q_v",
            rows,
            "Steady observations. First column observation index only. Exact current and speed.",
        )
        rec = z.estimate(root, key, src, x, y)
        qr = z.qr_fit(x, y)
        rec.update(
            amplitudes_a=list(amps),
            requested=requested,
            parameters=n,
            qr=qr,
            gate=reliability(x, not requested or n == 5),
        )
        runs[key] = rec
        if qr["estimate"] is None:
            continue
        fit = qr["estimate"]
        vals = validate(fit, rec["rls_final"], requested)
        streams["hold_" + key] = archive_stream(
            root,
            "hold_" + key,
            "duty_index omega_rad_s id_a iq_a truth_d_v truth_q_v qr_d_v qr_q_v rls_d_v rls_q_v "
            "qr_error_v rls_error_v",
            vals,
            "Independent equilibrium points, new speed, direction and amplitude. No refit.",
        )
        rec.update(holdout_max_v=np.max(np.array(vals)[:, -2:], axis=0).tolist())
        if rec["gate"]["status"] == "conditional":
            pool[key + "_qr"] = fit
            pool[key + "_rls"] = rec["rls_final"]
    pool["spread_motor_only"] = pool["spread_qr"][:4]
    pool["terminal_known_drop"] = [*pool["terminal_qr"], z.DROP]
    spacing = 2 * EPS * np.mean(np.linalg.norm(z.DIRECTIONS, ord=1, axis=1)) / MAX_R
    x, y, _ = design("spread")
    runs["printed"] = z.estimate(root, "printed", src, x, y, right=True)
    for speed in (-400.0, 900.0):
        for scene in a.SCENES:
            for label, params in pool.items():
                key = f"{label}_{int(speed)}_{scene}"
                cases[key] = a.frozen(
                    root,
                    streams,
                    key,
                    B,
                    scene,
                    z.MOTOR,
                    speed,
                    (0.65, 260.0, 0.91, 260.0, 1300.0),
                    params,
                    drop=z.DROP,
                )
    gate = {key: runs[key]["gate"]["status"] for key in DESIGNS}
    checks = dict(
        spacing=all(
            abs(
                runs[k]["gate"]["r_bound_ohm"] * (max(DESIGNS[k][0]) - min(DESIGNS[k][0]))
                - MAX_R * spacing
            )
            < 1e-12
            for k in ("near", "spread")
        ),
        identification=gate
        == dict(
            alias="reject_wrong_port",
            singular="reject_rank",
            near="reject_resolution",
            spread="conditional",
            terminal="conditional",
        ),
        resolution=runs["near"]["qr"]["training_max_v"] < 1e-10
        and runs["near"]["holdout_max_v"][0] > 0.25
        and runs["spread"]["holdout_max_v"][0] < 0.02,
        coverage=all(
            abs(runs[k]["qr"]["estimate"][0] - 0.2) <= runs[k]["gate"]["r_bound_ohm"] + 1e-12
            for k in ("near", "spread", "terminal")
        ),
        left=all(
            max(runs[k]["max_scaled_state_error"], runs[k]["max_P_relative"]) < 1e-6
            for k in DESIGNS
        ),
        right=runs["printed"]["max_skew"] > 1.0,
        transfer=all(x["status"] == "complete" for x in cases.values()),
    )
    return a.finish(
        root,
        __file__,
        z.DOI,
        B,
        runs,
        streams,
        cases,
        dict(
            source="IEEE Access 9 (2021), §III.C Eq14 and Appendix A p59077. Review only.",
            motor=asdict(z.MOTOR),
            scales=z.SCALE.tolist(),
            P0=z.P0,
            rank_rtol=1e-10,
            spacing_for_this_design_a=spacing,
            voltage_bound_v=EPS,
            qr_R_budget_ohm=MAX_R,
            drop_v=z.DROP,
            trial="Adverse radial ±4 mV at training amplitudes. Max bound uses independent "
            "component errors in ±4 mV and exact regressors, QR only. No RLS prior guarantee. "
            "At transfer, physical drop is .4 V along the current reference for all runs. "
            "Terminal excludes the drop. Five-term estimates compensate. "
            "spread_motor_only removes compensation, terminal_known_drop adds known .4V. "
            "The QR screen selects designs for comparison only.",
            applicability="No single review controller or author experiment.",
        ),
        [
            "Review mechanism only. Radial test input, no dead-time or device claim.",
            "Voltages, amplitudes and regressors are synthetic. Errors in the design matrix "
            "are outside the conditional bound. A.5 multiplication order preserved separately.",
        ],
        checks,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    raise SystemExit(run(p.parse_args().output))
