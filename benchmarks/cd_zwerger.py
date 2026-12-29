"""Two reduced EKFs inside a bounded synthetic IPMSM torque/current experiment."""

import argparse
import math
from dataclasses import asdict, replace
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
from oeal.algorithm_model import compile_model
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.models import MotorParameters, PMSMState, electromagnetic_torque

DOI = "10.1016/j.isatra.2024.12.037"
TEXT = PAPER / "cd_zwerger.md"
SHA = "344592934a83bc8d918226efe6926348c2953889bee620f3bbeeb40c5e303727"
T, N, LAM = 1e-4, 1200, -100.0
MOTOR = MotorParameters(0.03, 0.24e-3, 0.735e-3, 0.08, 4, 0.002)
THETA = (
    np.array([[0.006, -0.065, 0.0, 0.24], [0.036, -0.322, -0.014, 0.735]])
    * 1e-3
    / 350.0 ** np.arange(3, -1, -1)
)
Q = np.diag([1e-2, 1e-8])
TUNED_Q = np.diag([1e-2, 1e-14])
RV = 1e-2
INIT = (0.27e-3, 0.68e-3)
H = "(V*s/A)"
COLS = (
    "time_s target_nm torque_nm ref_d_a ref_q_a id_a iq_a meas_d_a meas_q_a "
    "cancel_d_v cancel_q_v request_d_v request_q_v applied_d_v applied_q_v "
    "virtual_d_v virtual_q_v end_d_a end_q_a exact_d_a exact_q_a voltage_limited tripped"
)


# Screenspace observations from the 1191 px institutional PDF rendering.
# (top and bottom y, upper and lower mH, red centers, blue ordinates).
PLOTS = {
    4: (
        142,
        412,
        0.244,
        0.234,
        [142, 169, 169, 197, 250, 250, 385, 385],
        [149, 154, 172, 201, 239, 287, 341, 399],
    ),
    5: (
        142,
        396,
        0.26,
        0.16,
        [182, 185, 203, 155, 256, 304, 345, 345],
        [194, 168, 175, 209, 252, 299, 334, 353],
    ),
    7: (
        557,
        811,
        0.75,
        0.4,
        [572, 572, 594, 637, 666, 709, 746, 790],
        [569, 576, 597, 628, 667, 709, 751, 787],
    ),
}


def curve(number, restricted=False):
    """Vertical sensitivity with fixed published current abscissas."""
    t, b, high, low, red, blue = PLOTS[number]
    x = np.arange(0.0, 351.0, 50.0) - (350.0 if number == 4 else 0.0)
    y = high + (np.array(red) - t) * (low - high) / (b - t)
    powers = [3, 2, 0] if restricted else [3, 2, 1, 0]
    design = np.power.outer(x / 350, powers)
    q, r = np.linalg.qr(design)
    transform = np.linalg.solve(r, q.T)
    beta = transform @ y
    influence = design @ transform
    px = influence @ red
    residual = abs(px - blue)
    allowance = 5 + 2 * abs(influence).sum(axis=1)
    full = np.zeros(4)
    full[[3 - p for p in powers]] = beta * 1e-3 / 350 ** np.array(powers, dtype=float)
    check = np.linalg.lstsq(design, y, rcond=None)[0]
    return full, dict(
        knots_a=x.tolist(),
        observations=PLOTS[number],
        restricted=restricted,
        coefficients_h=full.tolist(),
        fit_pixels=px.tolist(),
        max_gap_px=max(residual),
        allowance=allowance.tolist(),
        worst_excess_px=max(residual - allowance),
        fit_svd_disparity_mh=float(max(abs(beta - check))),
        rms_mh=float(np.sqrt(np.mean((design @ beta - y) ** 2))),
    )


def polynomial_pair(mode, family):
    if family == "synthetic":
        return THETA, THETA
    if family not in ("full", "restricted"):
        raise ValueError("unknown curve family")
    fit = np.array([curve(k, family == "restricted")[0] for k in (5 if mode == "cross" else 4, 7)])
    plant = np.array([curve(k)[0] for k in (5, 7)])
    return fit, plant


def mtpa(torque, ld, lq):
    sal = lq - ld
    if not 0 < ld < lq or torque < 0:
        raise ValueError("MTPA outside IPMSM domain")
    lo, hi = 0.0, 350.0
    w = torque / (1.5 * MOTOR.pole_pairs)
    for _ in range(50):
        m = (lo + hi) / 2
        if m * (MOTOR.flux_linkage_wb + sal * m) ** 3 < sal * w * w:
            lo = m
        else:
            hi = m
    target = np.array([-hi, w / (MOTOR.flux_linkage_wb + sal * hi)])
    if np.linalg.norm(target) > 350:
        raise ValueError("MTPA outside current domain")
    return target


def specification(src, ax, mode, large, tuned, family="synthetic"):
    lam, noise = (-600.0, TUNED_Q) if tuned else (LAM, Q)
    if mode not in ("body", "listing", "cross") or ax not in (0, 1):
        raise ValueError("invalid axis or branch")
    a, b, c, _ = polynomial_pair(mode, family)[0][ax]
    prms = {
        k: dict(unit=u, value=float(v))
        for k, u, v in (
            ("a", H + "/A**3", a),
            ("b", H + "/A**2", b),
            ("c", H + "/A", c),
            ("lam", "1/s", lam),
            ("T", "s", T),
            ("num", "1/s", 1.0),
            ("Ri", "A**2", RV),
            ("Qi", "A**2", Q[0, 0]),
            ("Ql", H + "**2", noise[1, 1]),
        )
    }
    updates = {k: "next" + k for k in ("i", "L", "p", "s", "r")}
    states = {
        k: dict(unit=u, initial=v)
        for k, u, v in (
            ("i", "A", 0.0),
            ("L", H, INIT[ax]),
            ("p", "A**2", 10.0 if large else 0.02),
            ("s", H + "*A", 0.0),
            ("r", H + "**2", 10.0 if large else (1e-10 if tuned else 1e-8)),
        )
    }
    eqs = []

    def add(name, expr, unit, label):
        eqs.append(equation(src, label, name, expr, unit))

    add("rate", "lam*i+v/L", "A/s", "Current")
    add("ip", "i+T*rate", "A", "Current")
    add("f", "1+T*lam", "1", "Jacobian")
    add("j", "-T*v/L**2", "A/" + H, "Jacobian")
    if mode == "cross" and ax == 0:
        add("Lp", "L+a*(q1**3-q0**3)+b*(q1**2-q0**2)+c*(q1-q0)", H, "Cross")
        add("u", "0*c", H + "/A", "Cross")
        add("z", "1", "1", "Cross")
    else:
        add("g", "3*a*i**2+2*b*i+c", H + "/A", "Polynomial")
        add("gp", "6*a*i+2*b", H + "/A**2", "Polynomial")
        if mode == "listing":
            add("Lp", "L+T*g*ip*num", H, "Listing")
            add("u", "T*(gp*ip+g*f)*num", H + "/A", "Listing")
            add("z", "1+T*g*j*num", "1", "Listing")
        else:
            add("Lp", "L+T*g*rate", H, "Inductance")
            add("u", "T*(gp*rate+g*lam)", H + "/A", "Jacobian")
            add("z", "1+g*j", "1", "Jacobian")
    add("pp", "f**2*p+2*f*j*s+j**2*r+Qi", "A**2", "Prior")
    add("ss", "f*u*p+(f*z+j*u)*s+j*z*r", H + "*A", "Prior")
    add("rr", "u**2*p+2*u*z*s+z**2*r+Ql", H + "**2", "Prior")
    add("ki", "pp/(pp+Ri)", "1", "Gain")
    add("kl", "ss/(pp+Ri)", H + "/A", "Gain")
    add("nexti", "ip+ki*(meas-ip)", "A", "Gain")
    add("nextL", "Lp+kl*(meas-ip)", H, "Gain")
    add("nextp", "(1-ki)*pp", "A**2", "Covariance")
    add("nexts", "(1-ki)*ss", H + "*A", "Covariance")
    add("nextr", "rr-kl*ss", H + "**2", "Covariance")
    return dict(
        schema="oeal.algorithm-spec/1",
        id=f"zwerger-{mode}-{ax}-{int(large)}-{int(tuned)}-{family}",
        source_sha256=SHA,
        period_s=T,
        inputs=dict(meas="A", v="V", q0="A", q1="A"),
        parameters=prms,
        states=states,
        equations=eqs,
        updates=updates,
        outputs=dict(nexti="nexti", nextL="nextL", ip="ip", Lp="Lp"),
        assumptions=[
            f"Reduced filters and synthetic gains. Curve family {family}.",
            "Input v during k, measured current at k+1. Cross uses endpoint q.",
            "Listing rate interpreted numerically. Covariances in SI order.",
        ],
    )


def reference(ax, mode, sample, x, p, tuned, theta=THETA):
    """Independent matrix EKF. Complex step treats external q samples as constants."""
    a, b, c, _ = theta[ax]
    lam, noise = (-600.0, TUNED_Q) if tuned else (LAM, Q)

    def dynamics(w):
        i, ell = w
        slope = lam * i + sample["v"] / ell
        next_i = (1 + T * lam) * i + T * sample["v"] / ell
        change = (c + i * (2 * b + 3 * a * i)) * (next_i if mode == "listing" else slope) * T
        if mode == "cross" and ax == 0:
            change = np.diff(np.polyval(theta[0], [sample["q0"], sample["q1"]]))[0]
        return np.array([next_i, ell + change])

    j = np.array([dynamics(x + 1e-20j * col).imag / 1e-20 for col in np.eye(2)]).T
    pred = dynamics(x)
    cov = j @ p @ j.T + noise
    gain = cov[:, 0] / (cov[0, 0] + RV)
    m = np.eye(2) - np.outer(gain, [1.0, 0.0])
    return (pred + gain * (sample["meas"] - pred[0]), m @ cov @ m.T + RV * np.outer(gain, gain), j)


def fit_pair(src, mode, large, tuned, family):
    proposals = [specification(src, j, mode, large, tuned, family) for j in range(2)]
    models = [compile_model(spec, src) for spec in proposals]
    return proposals, models


def simulate(
    src,
    mode,
    *,
    large=False,
    noise=0.0,
    bus=300.0,
    extra=False,
    activating=True,
    residual=True,
    ticks=N,
    speed=450.0,
    tuned=False,
    family="synthetic",
    high=False,
):
    if (
        speed not in (0.0, 25.0, 75.0, 150.0, 250.0, 450.0)
        or bus not in (300.0, 84.0)
        or noise not in (0.0, 0.015)
        or not 1 <= ticks <= N
    ):
        raise ValueError("unknown mismatch fixture")
    lam = -600.0 if tuned else LAM
    fit, truth = polynomial_pair(mode, family)
    proposals, models = fit_pair(src, mode, large, tuned, family)
    states = [m.initial_state for m in models]
    ref = [(np.array([0.0, s["L"]]), np.diag([s["p"], s["r"]])) for s in states]
    gains = (0.144, 86.4, 0.441, 264.6) if tuned else (0.195, 21.0, 0.47, 51.0)
    pi = CurrentPIParameters(*gains, bus / math.sqrt(3), 350.0, 700.0)
    rng = np.random.default_rng(719)
    x = np.zeros(2)
    y = x.copy()
    last = y.copy()
    integ = CurrentPIState()
    sequences = [[], []]
    trace, hist = [], [[], []]
    errors = np.zeros(5)
    ended = None
    min_ev = math.inf
    for k in range(ticks):
        active = [activating and k >= threshold for threshold in (60, 120)]
        ld, lq = [
            s["L"] if enabled else l0 for s, l0, enabled in zip(states, INIT, active, strict=True)
        ]
        demand = 20.0 if k < 250 else (65.0 if k < 780 else 35.0)
        if high:
            demand = 20.0 if k < 250 else (85.0 if k < 780 else 155.0)
        if not 0 < ld < lq:
            trace[-1][-1] = 1
            ended = "mixed_release_stop"
            break
        try:
            target = mtpa(demand, ld, lq)
        except ValueError:
            if not trace:
                raise
            trace[-1][-1] = 1
            ended = "reference_stop"
            break
        # R and ψ held known, initial Ld/Lq mismatched to hidden curved maps.
        base = (MOTOR.stator_resistance_ohm + lam * np.array([ld, lq])) * y
        base += speed * np.array([-lq * y[1], ld * y[0] + MOTOR.flux_linkage_wb])
        if extra:
            base[1] += MOTOR.stator_resistance_ohm * y[1] + lq * (y[1] - last[1]) / T
        ctrl = current_control_step(
            pi,
            integ,
            reference_d_a=target[0],
            reference_q_a=target[1],
            measured_d_a=y[0],
            measured_q_a=y[1],
            period_s=T,
            feedforward_d_v=base[0],
            feedforward_q_v=base[1],
        )
        trial = np.array([integ.integral_d_v, integ.integral_q_v])
        trial += (np.array(gains[::2]) + T * np.array(gains[1::2])) * (target - y)
        request = base + trial
        volts = np.array([ctrl.vd_v, ctrl.vq_v])
        virtual = volts - base if residual else trial
        true = [np.polyval(theta, x[1]) for theta in truth]
        motor = replace(MOTOR, d_inductance_h=true[0], q_inductance_h=true[1])
        torque = electromagnetic_torque(PMSMState(*x), motor)
        end = cd_dq.advance(motor, speed, x, volts, T, 6)
        exact = cd_dq.matrix(motor, speed, T) @ np.r_[x, volts, 1.0]
        next_y = end + noise * rng.standard_normal(2)
        errors[0] = max(errors[0], max(abs(exact - end)))
        for j in range(2):
            sample = dict(
                v=float(virtual[j]), meas=float(next_y[j]), q0=float(y[1]), q1=float(next_y[1])
            )
            sequences[j].append(sample)
            result = models[j].step(sample, states[j])
            s = states[j] = result["state"]
            est, cov, jac = reference(j, mode, sample, *ref[j], tuned, fit)
            ref[j] = (est, cov)
            terms = result["signals"]
            difference = max(
                abs(jac - np.array([[terms["f"], terms["j"]], [terms["u"], terms["z"]]])).ravel()
            )
            p = np.array([[s["p"], s["s"]], [s["s"], s["r"]]])
            min_ev = min(min_ev, float(np.linalg.eigvalsh(p)[0]))
            errors[1:] = np.maximum(
                errors[1:],
                [
                    abs(s["i"] - est[0]),
                    abs(s["L"] - est[1]),
                    np.linalg.norm(p - cov) / max(1e-12, np.linalg.norm(cov)),
                    difference,
                ],
            )
            hist[j].append(
                [
                    k,
                    k * T,
                    true[j],
                    (ld, lq)[j],
                    s["i"],
                    s["L"],
                    *est,
                    *cov.ravel(),
                    *jac.ravel(),
                    int(active[j]),
                    np.polyval(truth[j], end[1]),
                ]
            )
        if max(np.linalg.norm(end), np.linalg.norm(next_y)) > 350:
            ended = "current_stop"
        elif not 0 < states[0]["L"] < states[1]["L"] <= 0.002 or min_ev <= 0:
            ended = "estimate_stop"
        elif family != "synthetic" and (
            not 0 <= end[1] <= 350
            or not 0 <= states[1]["i"] <= 350
            or (mode != "cross" and not -350 <= states[0]["i"] <= 0)
        ):
            ended = "polynomial_stop"
        trace.append(
            [
                k * T,
                demand,
                torque,
                *target,
                *x,
                *y,
                *base,
                *request,
                *volts,
                *virtual,
                *end,
                *exact,
                int(ctrl.voltage_limited),
                int(bool(ended)),
            ]
        )
        if ended:
            break
        last, y, x, integ = y, next_y, end, ctrl.next_state
    a = np.array(trace)
    info = dict(
        mode=mode,
        curve_family=family,
        high_torque=high,
        actual_theta=truth.tolist(),
        estimation_theta=fit.tolist(),
        speed_rad_s=speed,
        tuned=tuned,
        lambda_per_s=lam,
        steps=len(a),
        status=ended or "complete",
        large_P=large,
        noise_std_a=noise,
        bus_v=bus,
        extra_eq34=extra,
        adaptive=activating,
        use_limited_virtual=residual,
        controller=asdict(pi),
        limited=int(a[:, -2].sum()),
        max_expm_a=errors[0],
        independent_i_a=errors[1],
        independent_L_h=errors[2],
        independent_relative_P=errors[3],
        complex_step_J=errors[4],
        min_eigenvalue=min_ev,
        last_L_h=[s["L"] for s in states],
        max_i_a=float(np.max(np.linalg.norm(a[:, 17:19], axis=1))),
        min_bus_margin_v=float(np.min(bus / math.sqrt(3) - np.linalg.norm(a[:, 13:15], axis=1))),
    )
    if not ended and ticks == N:
        info["settled_by_step"] = [
            dict(
                start=i,
                stop=j,
                mean_torque_nm=float(np.mean(a[i:j, 2])),
                rms_tracking_nm=float(np.sqrt(np.mean((a[i:j, 1] - a[i:j, 2]) ** 2))),
            )
            for i, j in ((180, 250), (680, 780), (1100, 1200))
        ]
        info["torque_rms_nm"] = float(np.sqrt(np.mean((a[120:, 1] - a[120:, 2]) ** 2)))
        info["rms_L_h"] = [
            float(np.sqrt(np.mean((b[120:, -1] - b[120:, 5]) ** 2))) for b in map(np.array, hist)
        ]
    return proposals, sequences, a, hist, info


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    src = reviewed(TEXT, f"Zwerger {DOI}, Eqs17–18,33–46,60–69, Listing 1", SHA)
    streams, runs, cases = {}, {}, {}
    fixtures = [
        ("body", {}),
        ("listing", {}),
        ("cross", {}),
        ("listing", dict(large=True)),
        ("body", dict(extra=True, tuned=True)),
        ("body", dict(bus=84.0, tuned=True)),
        ("body", dict(bus=84.0, residual=False, tuned=True)),
        ("body", dict(noise=0.015, tuned=True)),
        ("body", dict(activating=False, tuned=True)),
    ]
    fixtures += [
        (m, dict(tuned=True, speed=s)) for s in (150.0, 450.0) for m in ("body", "listing", "cross")
    ]
    audit = {
        f"fig{n}_{k}": curve(n, k == "restricted")[1] for n in PLOTS for k in ("full", "restricted")
    }
    fixtures += [
        (m, dict(tuned=True, speed=150.0, family=f, high=True))
        for f in ("full", "restricted")
        for m in ("body", "listing", "cross")
    ]
    for k, (mode, opts) in enumerate(fixtures):
        tag = f"{mode}_{k}"
        proposals, sequences, a, hist, info = simulate(src, mode, **opts)
        cases[tag] = info
        streams[tag] = archive_stream(
            root,
            tag,
            COLS,
            a.tolist(),
            "At start, MTPA uses previously released estimates. Apply limited dq hold. "
            "Both filters then receive k+1 measured currents. tripped ends the trial.",
        )
        for j in (0, 1):
            name = tag + "_" + "dq"[j]
            receipt, cols, values = replay(root / name, TEXT, src, proposals[j], sequences[j])
            out = np.array(values)[:, [cols.index(f"output.next{key}") for key in ("i", "L")]]
            if not np.array_equal(out, np.array(hist[j])[:, 4:6]):
                raise ValueError("posterior replay differs from live controller")
            np.savetxt(
                root / name / "independent.csv",
                hist[j],
                delimiter=",",
                comments="",
                header="k,t_s,plant_H,active_H,post_A,post_H,ref_A,ref_H,p00,p01,p10,p11,"
                "j00,j01,j10,j11,released,plant_next_H",
            )
            runs[name] = dict(receipt=receipt, axis="dq"[j], case=tag)
    checks = dict(
        digitization=all(float(audit[f"fig{q}_full"]["worst_excess_px"]) < 0 for q in PLOTS)
        and all(float(audit[f"fig{q}_restricted"]["worst_excess_px"]) > 10 for q in (4, 5))
        and all(a["fit_svd_disparity_mh"] < 1e-10 for a in audit.values()),
        plot_drives=all(
            v["status"] == "complete" and v["max_i_a"] <= 350
            for v in cases.values()
            if v["high_torque"]
        )
        and sum(v["high_torque"] for v in cases.values()) == 6,
        known_failures=all(
            cases[key]["status"] == "estimate_stop"
            for key in ("body_0", "listing_1", "listing_3", "body_4")
        ),
        physical=all(
            c["max_expm_a"] < 1e-5 and c["min_bus_margin_v"] > -1e-9 for c in cases.values()
        ),
        lower_speed=all(
            cases[k]["status"] == "complete" for k in ("body_9", "listing_10", "cross_11")
        ),
        distinct=abs(cases["body_9"]["last_L_h"][0] - cases["listing_10"]["last_L_h"][0]) > 1e-6,
        constrained=cases["body_5"]["limited"] > 0 and cases["body_6"]["status"] == "estimate_stop",
        joseph=all(
            c["independent_i_a"] < 1e-4
            and c["independent_L_h"] < 1e-7
            and c["independent_relative_P"] < 1e-5
            and c["complex_step_J"] < 1e-4
            for c in cases.values()
        ),
    )
    return publish(
        root,
        __file__,
        DOI,
        runs,
        streams,
        dict(
            plant=asdict(MOTOR),
            plot_audit=audit,
            plot_method="Synthetic and visually estimated families. See cd_zwerger.md. "
            "Manual pixel ordinates top/bottom, upper/lower mH, red and blue. "
            "No original table or machine measurements. High torque steps 20/85/155 Nm.",
            theta_H=THETA.tolist(),
            period_s=T,
            steps=N,
            substeps=6,
            L0_H=INIT,
            measurement_variance=RV,
            base_Q=Q.tolist(),
            tuned_Q=TUNED_Q.tolist(),
            P0="Base diag(.02,1e−8), large listing 10 I, tuned diag(.02,1e−10).",
            design="Tuned is a distinct synthetic design after exploratory failures. λ=−600, "
            "PI Kp=600 Lzero, Ki=600 Kp and smaller L variance. Base λ=−100. "
            "Eqs17–18 inspired synthetic cubic maps, domain ±350 A. No fitted author grid.",
            schedule="Start at zero. 20,65,35 Nm at ticks 0,250,780. Release d at 60, q at 120. "
            "Feedback and EKF use the same endpoint noise, seed 719. "
            "Fail if Ld≤0, Lq≤Ld, Lq>2mH, nonpositive covariance, over 350 A or "
            "infeasible release. Plot cases stop on leaving plotted polynomial domains. "
            "RMS L compares posterior against the plant at k+1. Terminal step retained.",
            cases=cases,
            dq_binding=digest(cd_dq.__file__),
        ),
        [
            "Source Eq17 and Eq43 use different coordinates. Listing 1 uses next current.",
            "No author HIL map, release epochs, load profile, PI gains or excitation samples.",
            "Graph readings are estimates, with assumed pixel uncertainty and fixed x nodes.",
            "Completed finite loops can still have poor torque or inductance tracking.",
        ],
        checks,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    raise SystemExit(run(parser.parse_args().output))
