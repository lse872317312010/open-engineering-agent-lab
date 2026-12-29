"""He. Paired noisy PWM acquisition and transfer to unseen speeds with frozen estimates."""

import argparse
import cmath
import math
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from benchmarks import cd3_common as a
from benchmarks import cd_he as h
from benchmarks.paper_replay_evidence import archive_stream, digest
from oeal.current_control import CurrentPIState
from oeal.foc import average_svpwm
from oeal.transforms import clarke, inverse_clarke, inverse_park, park

D, M = h.d, h.he
B = a.Bench(h.T, 540.0, 4.0, 7.2, M.L, -0.22)
W = math.tau * (2000 * M.P / 60)
PERIODS = 480
HALF = (
    "time_s ready_s angle_rad sensed_rad id_a iq_a ia_a ib_a ic_a adc_d_a adc_q_a "
    "end_d_a end_q_a next_adc_d_a next_adc_q_a cutoff_a margin_a enabled contacts tripped "
    "known_d_v known_q_v schedule_d_v schedule_q_v delta_alpha_v delta_beta_v "
    "latched_alpha_v latched_beta_v pending_alpha_v pending_beta_v ref_d_a ref_q_a"
)
EDGE = (
    "time_s duration_s qa qb qc applied_alpha_v applied_beta_v end_d_a end_q_a "
    "exact_d_a exact_q_a minimum_signed_a"
)


def capture(noisy, periods=PERIODS, seed=60311):
    if not 1 <= periods <= PERIODS:
        raise ValueError("outside training window")
    rng = np.random.Generator(np.random.PCG64(seed))
    eps = rng.uniform(-1, 1, (2 * periods + 1, 4)) * [0.01, 0.01, 0.01, 0.001] * int(noisy)
    delta = rng.uniform(-math.pi, math.pi, 2 * periods)
    case = h.Case(M.R, M.L, 2000 * M.P / 60, h.T, 2, 0)
    r, ell, psi = M.PRIOR
    x = np.array([0.0, 4.0])
    held = (4j * r + 1j * W * (psi + 4j * ell)) * cmath.exp(1j * W * h.H)
    pi = CurrentPIState()
    data, scheduled, halves, edges = [], [], [], []
    max_err = peak = 0.0

    def adc(n):
        theta = W * n * h.H
        abc = np.array(inverse_clarke(*inverse_park(*x, theta))) + eps[n, :3]
        observed = theta + eps[n, 3]
        return abc, complex(*park(*clarke(*abc)[:2], observed)), observed

    abc, y, theta = adc(0)
    for k in range(periods):
        t = k * h.T
        ref = [0.5 * math.sin(math.tau * 10 * t + 0.3), 4.0 + 0.48 * math.sin(math.tau * 77 * t)]
        ff = 1j * W * (psi + ell * y)
        command, pi, cut = a.pi_step(h.PI, pi, ref, [y.real, y.imag], h.T, [ff.real, ff.imag])
        if cut:
            raise ValueError("unexpected training clip")
        pending = complex(*command) * cmath.exp(1j * (theta + 1.5 * W * h.T))
        _, _, duty = average_svpwm(held.real, held.imag, B.bus_v)
        obs, other = [], []
        for half in (0, 1):
            n = 2 * k + half
            at = n * h.H
            ok, cutoff = M.gate(abc, abs(y), W, h.H)
            programmed = h.pwm_segments(duty, half)
            margin = h.sign_margin(abc, theta, W, programmed)
            error = int(noisy) * cmath.exp(1j * delta[n])
            start = x.copy()
            signs = np.copysign(1.0, abc)
            min_signed = min(signs * inverse_clarke(*inverse_park(*x, W * at)))
            for lo, hi, bits, v in programmed:
                u = v + error
                sub = replace(case, ts=hi - lo, n=1)
                g, b, f = sub.substep()
                exact = (
                    g * complex(*x)
                    + (b * u * cmath.exp(-1j * W * (at + lo)) - 1j * W * M.PSI * f) / M.L
                )
                x = h.advance_electrical(sub, M.MOTOR, x, at + lo, u.real, u.imag, 6)
                peak = max(peak, math.hypot(*x))
                if peak > B.stop_a:
                    raise ValueError("training overcurrent")
                max_err = max(max_err, abs(complex(*x) - exact))
                signed = min(signs * inverse_clarke(*inverse_park(*x, W * (at + hi))))
                min_signed = min(min_signed, signed)
                edges.append(
                    [at + lo, hi - lo, *bits, u.real, u.imag, *x, exact.real, exact.imag, signed]
                )
            new, y1, theta1 = adc(n + 1)
            base = h.effective(programmed, -r / ell) * cmath.exp(-1j * theta)
            actual = base + error * cmath.exp(-1j * theta)
            guard = bool(ok and margin > h.MARGIN_A)
            obs.append((y, actual, y1, abc, theta, guard))
            other.append((y, base, y1, abc, theta, guard))
            halves.append(
                [
                    at,
                    at + h.H + h.ADC,
                    W * at,
                    theta,
                    *start,
                    *abc,
                    y.real,
                    y.imag,
                    *x,
                    y1.real,
                    y1.imag,
                    cutoff,
                    margin,
                    int(ok),
                    int(guard),
                    int(min_signed <= 0),
                    actual.real,
                    actual.imag,
                    base.real,
                    base.imag,
                    error.real,
                    error.imag,
                    held.real,
                    held.imag,
                    pending.real,
                    pending.imag,
                    *ref,
                ]
            )
            abc, y, theta = new, y1, theta1
        data.append(obs)
        scheduled.append(other)
        held = pending
    z = np.array(halves)
    summary = dict(seed=seed, max_flow_error_a=max_err, peak_dwell_a=peak)
    for column, tag in ((17, "eq13"), (18, "guard")):
        accepted = z[:, column].reshape(-1, 2).all(axis=1)
        summary[tag] = dict(
            pairs=int(sum(accepted)), signed_endpoint_violations=int(sum(z[accepted.repeat(2), 19]))
        )
    return data, scheduled, halves, edges, summary


def parameters(record):
    if record.get("status") not in ("blind_batch", "conditional_numeric_estimate"):
        raise ValueError("no physical estimate")
    r, ell, p = (record[j] for j in ("R_ohm", "L_H", "psi_Wb"))
    if not all(
        lo < v < hi for v, lo, hi in zip((r, ell, p), h.NARROW[::2], h.NARROW[1::2], strict=True)
    ):
        raise ValueError("outside transfer priors")
    return [r, ell, ell, p]


def shadow(root, streams, key, estimates):
    """Evaluate every candidate on identical applied stationary words, never in control."""
    m = np.loadtxt(root / streams[key]["csv"], delimiter=",", skiprows=1)
    w = m[0, 1]
    start = m[:, 6] + 1j * m[:, 7]
    adc = m[:, 8] + 1j * m[:, 9]
    voltage = m[:, 19] + 1j * m[:, 20]
    end = m[:, 21] + 1j * m[:, 22]
    rot = np.exp(-1j * w * h.T)
    result = {}
    for name, (r, ell, _, psi) in estimates.items():
        decay = -r / ell
        z = decay - 1j * w
        emf = -1j * w * np.expm1(z * h.T) / z
        base = rot * np.expm1(decay * h.T) / decay * voltage / ell + emf * psi / ell
        pred = np.exp(z * h.T) * start + base
        real = np.exp(z * h.T) * adc + base
        columns = np.stack([rot * adc, rot * voltage, np.full(len(m), emf)], axis=1)
        design = np.vstack((columns.real, columns.imag))
        norm = np.linalg.norm(design, axis=0)
        sv = np.linalg.svd(design / np.where(norm == 0, 1.0, norm), compute_uv=False)
        result[name] = dict(
            endpoint_rms_a=float(np.sqrt(np.mean(abs(pred - end) ** 2))),
            adc_seed_rms_a=float(np.sqrt(np.mean(abs(real - end) ** 2))),
            frozen_decay_rank=int(sum(sv > M.RANK_RTOL * sv[0])),
            flux_sensitivity_a_per_wb=float(abs(emf / ell)),
            signature=sv.tolist(),
        )
        label = "shadow_" + key + "_" + name
        streams[label] = archive_stream(
            root,
            label,
            "time_s truth_d_a truth_q_a predicted_d_a predicted_q_a from_adc_d_a from_adc_q_a",
            np.c_[
                m[:, 0] + h.T, end.real, end.imag, pred.real, pred.imag, real.real, real.imag
            ].tolist(),
            "End of one stationary word on common prior PI history. No estimate feeds back. "
            "True vs ADC start, true end for scoring.",
        )
    return result


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    runs, streams, cases, training = {}, {}, {}, {}
    r, ell, p = M.PRIOR
    estimates = {"prior": [r, ell, ell, p]}
    for noisy, kind, seed in (
        (False, "ideal", 60311),
        (True, "perturbed", 60311),
        (True, "repeat_a", 60312),
        (True, "repeat_b", 60313),
    ):
        data, scheduled, raw, edges, info = capture(noisy, seed=seed)
        streams[kind] = archive_stream(
            root,
            kind,
            HALF,
            raw,
            "Shared ADC at n h, update at (n+1)h+20us. enabled Eq13, contacts adds margin. "
            "tripped means signed start or dwell endpoint violation, diagnostics only.",
        )
        streams[kind + "_edges"] = archive_stream(
            root,
            kind + "_edges",
            EDGE,
            edges,
            "Actual stationary word, dwell end dq. minimum signed relative to start ADC signs.",
        )
        # The same two starts determine both gates. Independent LS uses identical accepted rows.
        loose = [
            [(i, u, y, c, t, bool(raw[2 * k + j][17])) for j, (i, u, y, c, t, _) in enumerate(pair)]
            for k, pair in enumerate(data)
        ]
        info.update(
            batch=h.batch(data, 2000),
            spectrum=h.excitation(data, 2000, "dual"),
            loose_spectrum=h.excitation(loose, 2000, "dual"),
        )
        training[kind] = info
        key = kind + "_bounded"
        runs[key] = h.guarded_fit(root, key, data)
        if kind.startswith("repeat"):
            other = kind + "_command"
            runs[other] = h.guarded_fit(root, other, scheduled)
        if kind == "perturbed":
            runs["command_only"] = h.guarded_fit(root, "command_only", scheduled)
            for key, rule in (
                ("printed", D.Rule()),
                ("pair", D.Rule("pair")),
                ("frozen", D.Rule("frozen")),
                ("independent", D.PHYSICAL),
            ):
                runs[key] = D.fit(root, key, D.source(), data, 2000, rule)
            estimates.update(batch=parameters(info["batch"]))
            for key in ("perturbed_bounded", "command_only", "independent"):
                result = runs[key]
                if result["rank"] != 3 or not result["estimate"]:
                    raise ValueError("transfer requires identifiable data")
                try:
                    estimates[key] = parameters(result["estimate"])
                except ValueError as exc:
                    result["transfer"] = "rejected: " + str(exc)
                else:
                    result["transfer"] = "eligible_for_fixture"
    for rpm in (1250, -1500):
        w = math.tau * rpm * M.P / 60
        for scene in a.SCENES:
            for label, params in estimates.items():
                key = f"{label}_{rpm}_{scene}"
                cases[key] = a.frozen(
                    root,
                    streams,
                    key,
                    B,
                    scene,
                    M.MOTOR,
                    w,
                    (4.62, 560.0, 4.62, 560.0, 700.0),
                    params,
                    delay=True,
                )
    cases["prior_0_stress"] = a.frozen(
        root,
        streams,
        "prior_0_stress",
        B,
        "stress",
        M.MOTOR,
        0.0,
        (4.62, 560.0, 4.62, 560.0, 700.0),
        estimates["prior"],
        delay=True,
    )
    control = runs["command_only"]["estimate"]
    wrong = [control["R_ohm"], control["L_H"], control["L_H"], control["psi_Wb"]]
    tests = {
        key: shadow(root, streams, key, estimates | {"command_only": wrong})
        for key in ("prior_0_stress", "prior_1250_stress", "prior_-1500_stress")
    }
    v = training["perturbed"]
    checks = dict(
        zero_speed=all(
            m["frozen_decay_rank"] == (2 if key == "prior_0_stress" else 3)
            for key, items in tests.items()
            for m in items.values()
        ),
        port_refusal=runs["command_only"]["transfer"] == "rejected: outside transfer priors"
        and set(estimates) == {"prior", "batch", "perturbed_bounded", "independent"},
        signed_witness=v["eq13"]["signed_endpoint_violations"] > 0,
        guarded=all(
            m["guard"]["signed_endpoint_violations"] == 0
            and 0 < m["guard"]["pairs"] < m["eq13"]["pairs"]
            and m["max_flow_error_a"] < 1e-7
            for m in training.values()
        ),
        printed_negative=all(
            runs[k]["raw_psi_Wb"] < 0 and runs[k]["rank"] == 3
            for k in ("printed", "pair", "frozen")
        ),
        independent=all(
            x["state_changes_on_skip"] == 0
            and x["min_scaled_eigenvalue"] > 0
            and max(
                x[u]
                for u in (
                    "delta_error_a",
                    "max_scaled_w_error",
                    "relative_P_error",
                    "batch_scaled_error",
                    "y_error_a",
                )
            )
            < M.FIT_TOL
            for x in runs.values()
        ),
        transfer=all(x["status"] == "complete" for x in cases.values()),
    )
    return a.finish(
        root,
        __file__,
        M.DOI,
        B,
        runs,
        streams,
        cases,
        dict(
            source="Sensors 26,1072 PDF v2 pp4–6 Eqs5–9,13. CN120377745A [0073] separately.",
            motor=asdict(M.MOTOR),
            training=training,
            train_periods=PERIODS,
            train_rpm=2000,
            shadow=tests,
            bounds=list(h.NARROW),
            period_s=h.T,
            half_s=h.H,
            adc_s=h.ADC,
            command_lag=1,
            prior=list(M.PRIOR),
            pi=asdict(h.PI),
            weights_sigma_per_s=-r / ell,
            sampling="PCG64 60311, 60312,60313. ±.01 A per phase and ±.001 rad per epoch. "
            "Next draw per half gives angle of 1 V stationary disturbance. 6 RK4 steps per dwell.",
            schedule="Prior PI, id*=.5 sin(20πt+.3), iq*=4+.48 sin(154πt). Eq13 both starts. "
            "Known voltage includes injected offset, command_only omits it. Fixed prior PWM decay "
            "in both, distinct from dynamic Delta. Both-start gating available at h+20us. "
            "Blind affine LS and bounded FFRLS use the same accepted rows. No refit in transfer.",
            delta_binding=digest(D.__file__),
            ffrls_binding=digest(M.__file__),
        ),
        [
            "Author clock, sign convention, switching voltages and ADC data remain unknown.",
            "Physical Delta, signed guard and PI are independent. Endpoint tests are finite. "
            "Frozen midpoint hold transfer is not a switched online adaptive deployment.",
        ],
        checks,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    raise SystemExit(run(p.parse_args().output))
