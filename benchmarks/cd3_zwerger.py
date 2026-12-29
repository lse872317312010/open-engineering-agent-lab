"""Zwerger. Blind figure markers and a separately interpolated current-dependent test plant."""

import argparse
import math
from dataclasses import asdict, replace
from itertools import product
from pathlib import Path

import numpy as np

from benchmarks import cd3_common as a
from benchmarks import cd_dq
from benchmarks import cd_zwerger as m
from benchmarks.paper_replay_evidence import archive_stream, replay, reviewed
from oeal.algorithm_model import compile_model
from oeal.current_control import CurrentPIParameters, CurrentPIState, radial_limit

B = a.Bench(m.T, 300.0, 250 / math.sqrt(1 - 0.35**2), 350.0, 0.000735, -0.35)
TEST = (2, 5)
MODES = (
    "fixed",
    "polynomial",
    "body",
    "listing",
    "cross",
    "restricted",
    "source",
    "joint_body",
    "joint_restricted",
    "joint_source",
)
SPEEDS = (125.0, 575.0)
START = (-4.0, 10.0)


def markers(fig):
    top, bottom, hi, lo, red, _ = m.PLOTS[fig]
    x = np.arange(8) * 50.0 - (350 if fig == 4 else 0)
    scale = 0.001 * (lo - hi) / (bottom - top)
    return x, hi * 0.001 + scale * (np.array(red) - top), abs(scale)


def calibrate(fig, restricted, omit=TEST):
    x, y, px = markers(fig)
    mask = ~np.isin(np.arange(8), omit)
    powers = np.array([3, 2, 0] if restricted else [3, 2, 1, 0])
    v = np.power.outer(x / 350, powers)
    if len(set(omit)) != len(omit) or mask.sum() != len(x) - len(omit) or mask.sum() < len(powers):
        raise ValueError("invalid marker selection")
    q, r = np.linalg.qr(v[mask])
    beta = np.linalg.solve(r, q.T @ y[mask])
    influence = v[~mask] @ np.linalg.solve(r, q.T)
    pred = influence @ y[mask]
    svd = np.linalg.lstsq(v[mask], y[mask], rcond=None)[0]
    theta = np.zeros(4)
    theta[3 - powers] = beta / 350.0**powers
    diff = pred - y[~mask]
    allowance = 2 * px * (1 + abs(influence).sum(axis=1))
    return theta, dict(
        x_a=x[~mask].tolist(),
        prediction_h=pred.tolist(),
        marker_h=y[~mask].tolist(),
        error_h=diff.tolist(),
        allowance_h=allowance.tolist(),
        worst_excess_px=float(max((abs(diff) - allowance) / px)),
        qr_vs_svd_h=float(max(abs(v @ svd - v @ beta))),
        theta_h=theta.tolist(),
    )


def filters(src, kind):
    mode = kind if kind in ("body", "listing") else "cross"
    restrict = kind == "restricted"
    tuned = kind != "source"
    specs = []
    fit = []
    for j, fig in enumerate((5 if mode == "cross" else 4, 7)):
        theta, _ = calibrate(fig, restrict)
        spec = m.specification(src, j, mode, False, tuned, "restricted" if restrict else "full")
        spec["id"] += "-omit25"
        spec["states"]["i"]["initial"] = START[j]
        for p, value in zip("abc", theta[:3], strict=True):
            spec["parameters"][p]["value"] = float(value)
        spec["assumptions"].append("Six red markers. Withhold zero-based 2 and 5. Known i(0).")
        specs.append(spec)
        fit.append(theta)
    return mode, tuned, np.array(fit), specs


def inductance(iq):
    if not 0 <= iq <= 350:
        raise ValueError("outside true proxy")
    return np.array([np.interp(iq, *markers(f)[:2]) for f in (5, 7)])


def drive(root, key, streams, src, kind, w, scene):
    if kind not in MODES or w not in SPEEDS:
        raise ValueError("unknown marker experiment")
    label = kind
    kind = kind.removeprefix("joint_")
    release_d = 60 if label == kind else 120
    online = kind not in ("fixed", "polynomial")
    mode, tuned, fit, specs = filters(src, kind)
    models = [compile_model(spec, src) for spec in specs]
    states = [model.initial_state for model in models]
    oracle = [(np.array([s["i"], s["L"]]), np.diag([s["p"], s["r"]])) for s in states]
    s = a.challenge(B, scene)
    _, ref, noise, cap, pulse = s
    lam = -600.0 if tuned else m.LAM
    gains = (0.144, 86.4, 0.441, 264.6) if tuned else (0.195, 21.0, 0.47, 51.0)
    pi = CurrentPIParameters(*gains, B.bus_v / math.sqrt(3), B.ref_a, 700.0)
    integ = CurrentPIState()
    x = np.array(START)
    hist, seq = [[], []], [[], []]
    rows, host = [], []
    status = "complete"
    violations = []
    cuts = 0
    for k in range(a.N):
        y = x + noise[k]
        ld, lq = used = [
            st["L"] if online and k >= epoch else m.INIT[j]
            for j, (st, epoch) in enumerate(zip(states, (release_d, 120), strict=True))
        ]
        if kind == "polynomial":
            ld, lq = used = [np.polyval(p, y[1]) for p in fit]
        if not 0 < ld < lq <= 0.002:
            raise ValueError("mixed L outside domain")
        ff = a.flux_voltage([0.03, ld, lq, 0.08], y, w) + lam * np.array(used) * y
        cmd, integ, cut = a.pi_step(pi, integ, ref[k], y, m.T, ff)
        cuts += int(cut)
        v = np.array(radial_limit(*(cmd + pulse[k]), cap[k]))
        virtual = v - ff
        truth = inductance(x[1])
        motor = replace(m.MOTOR, d_inductance_h=truth[0], q_inductance_h=truth[1])
        end = cd_dq.advance(motor, w, x, v, m.T, 6)
        exact = cd_dq.matrix(motor, w, m.T) @ np.r_[x, v, 1.0]
        y1 = end + noise[k + 1]
        if max(np.linalg.norm(end), np.linalg.norm(y1)) > B.stop_a:
            status = "current_stop"
        elif min(y1[1], end[1]) < 0:
            status = "proxy_stop"
        if online and status == "complete":
            for j in range(2):
                obs = dict(v=float(virtual[j]), meas=float(y1[j]), q0=float(y[1]), q1=float(y1[1]))
                seq[j].append(obs)
                out = models[j].step(obs, states[j])
                z = states[j] = out["state"]
                est, cov, jac = m.reference(j, mode, obs, *oracle[j], tuned, fit)
                oracle[j] = (est, cov)
                p = np.array([[z["p"], z["s"]], [z["s"], z["r"]]])
                mat = np.array([out["signals"][t] for t in ("f", "j", "u", "z")]).reshape(2, 2)
                ev = np.linalg.eigvalsh(p)[0]
                hist[j].append(
                    [
                        k * m.T,
                        *est,
                        *cov.ravel(),
                        *jac.ravel(),
                        ev,
                        abs(z["i"] - est[0]),
                        abs(z["L"] - est[1]),
                        np.linalg.norm(p - cov) / max(1e-12, np.linalg.norm(cov)),
                        np.max(abs(mat - jac)),
                    ]
                )
                if ev <= 0:
                    violations.append("covariance_stop")
            if not 0 < states[0]["L"] < states[1]["L"] <= 0.002:
                violations.append("estimate_stop")
            if not 0 <= states[1]["i"] <= 350 or (
                mode != "cross" and not -350 <= states[0]["i"] <= 0
            ):
                violations.append("polynomial_stop")
            if release_d <= k + 1 < 120 and not 0 < states[0]["L"] < m.INIT[1]:
                violations.append("mixed_stop")
            if violations:
                status = violations[0]
        elif status != "complete":
            violations.append(status)
        host.append([k * m.T, *truth, *used, *ff, *virtual, *y1])
        rows.append(a.trial(k, B, s, motor, w, x, cmd, cmd, v, v, end, exact, status != "complete"))
        if status != "complete":
            break
        x = end
    result = a.score(root, streams, key, B, scene, rows, status)
    result.update(
        violations=violations,
        mode=label,
        release_at=[release_d, 120] if online else None,
        internal_caps=cuts,
        lambda_per_s=lam,
        pi=asdict(pi),
    )
    # studies has no H unit. Convert L to the corresponding voltage for 1000 A/s.
    values = np.array(host)
    if status == "complete":
        post = values[120:, 1:3] - values[120:, 3:5]
        result["rms_used_h"] = np.sqrt(np.mean(post**2, axis=0)).tolist()
    values[:, 1:5] *= 1000.0
    streams[key + "_L"] = archive_stream(
        root,
        key + "_L",
        "time_s actual_d_v actual_q_v used_d_v used_q_v ff_d_v ff_q_v virtual_d_v virtual_q_v "
        "next_adc_d_a next_adc_q_a",
        values.tolist(),
        "actual and used = L times 1000 A/s. Diagnostic volts, no added excitation. "
        "Virtual voltage uses effective plant input. ADC at (k+1)T for next state only.",
    )
    runs = {}
    if online:
        for j, axis in enumerate("dq"):
            name = "ekf_" + key + "_" + axis
            rec, _, _ = replay(root / name, m.TEXT, src, specs[j], seq[j])
            np.savetxt(
                root / name / "independent.csv",
                hist[j],
                delimiter=",",
                comments="",
                header="time_s,next_i_a,next_L_h,p00,p01,p10,p11,F00,F01,F10,F11,"
                "min_eig,i_error_a,L_error_h,rel_P_error,J_error",
            )
            vals = np.array(hist[j])
            runs[name] = dict(
                receipt=rec,
                min_ev=float(min(vals[:, -5])),
                independent_i_L_P_J=np.max(vals[:, -4:], axis=0).tolist(),
            )
    return result, runs


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    src = reviewed(m.TEXT, m.DOI, m.SHA)
    cases, streams, runs, audit = {}, {}, {}, {}
    for fig, restricted in product((4, 5, 7), (False, True)):
        label = f"fig{fig}_" + ("restricted" if restricted else "full")
        _, score = calibrate(fig, restricted)
        score["leave_one_out"] = [calibrate(fig, restricted, (k,))[1] for k in range(8)]
        audit[label] = score
    for speed, scene, kind in product(SPEEDS, a.SCENES, MODES):
        key = f"{kind}_{int(speed)}_{scene}"
        cases[key], new = drive(root, key, streams, src, kind, speed, scene)
        runs.update(new)
    prefix = {}
    for key in cases:
        if key.startswith("joint_"):
            left, right = [
                np.loadtxt(root / streams[name]["csv"], delimiter=",", skiprows=1, ndmin=2)
                for name in (key, key[6:])
            ]
            n = min(len(left), len(right), 60)
            prefix[key] = dict(
                ticks=n, max_error=float(np.max(abs(left[:n, :-1] - right[:n, :-1])))
            )
    checks = dict(
        causal_prefix=all(p["max_error"] < 1e-10 for p in prefix.values()),
        stops=all((z["status"] == "complete") == (not z["violations"]) for z in cases.values()),
        independent=all(max(r["independent_i_L_P_J"]) < 1e-6 for r in runs.values()),
        qr=all(z["qr_vs_svd_h"] < 1e-12 for z in audit.values()),
        marker_miss=any(z["worst_excess_px"] > 0 for z in audit.values()),
        releases=all(
            cases[f"joint_{branch}_{speed}_{scene}"]["ticks"] >= 60
            or cases[f"joint_{branch}_{speed}_{scene}"]["ticks"]
            == cases[f"{branch}_{speed}_{scene}"]["ticks"]
            for branch, speed, scene in product(
                ("restricted", "body", "source"), (125, 575), a.SCENES
            )
        ),
        transfer=all(
            cases[k + "_125_clean"]["status"] == "complete"
            for k in ("fixed", "polynomial", "cross")
        ),
    )
    return a.finish(
        root,
        __file__,
        m.DOI,
        B,
        runs,
        streams,
        cases,
        dict(
            source="ISA Trans 158 (2025) pp455–459,464–465 Figs4,5,7 Eqs9,13–18,33–50,61–69.",
            motor_nominal=asdict(m.MOTOR),
            joint_prefix=prefix,
            markers=m.PLOTS,
            calibration=audit,
            holdout=list(TEST),
            initial_a=START,
            proxy="Withhold red markers 2 and 5 per figure before fitting. All eight red centers "
            "enter the piecewise linear proxy plant (Figs5,7, q input, left held). Synthetic only.",
            timing="Known start, old L used at k. Activate d at 60, q at 120. Fixed holds INIT. "
            "Joint enables both at 120. Polynomial is cubic lookup on q. "
            "Cross and restricted use q increments. "
            "Body and listing d use Fig4. Source branch reverts lambda, Q, P0 and PI together. "
            "Others use prior independent tuning. Reference fixed in current, no MTPA outer loop.",
        ),
        [
            "Trial ±2 px per red center and exact x. Markers are independent readings of a figure, "
            "not lab records. Endpoint extrapolation is diagnostic only.",
            "Synthetic decoupling and timing. No author coefficients, switching epochs, "
            "measured trajectory or Typhoon data. No HIL or scientific validation.",
        ],
        checks,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    raise SystemExit(run(p.parse_args().output))
