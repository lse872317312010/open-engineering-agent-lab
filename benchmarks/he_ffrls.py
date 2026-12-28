"""He §2–3: scalar-row FFRLS and two explicitly distinct SPMSM regressions, offline only."""

import argparse
import cmath
import math
from dataclasses import asdict
from itertools import combinations_with_replacement
from pathlib import Path

import numpy as np

from benchmarks.he_zoh_binding import DOI, MOTOR, PSI, L, P, R, T
from benchmarks.paper_replay_evidence import (
    PAPER,
    archive_stream,
    equation,
    publish,
    replay,
    reviewed,
)
from benchmarks.reproduce_hu_fscd import Case, advance_electrical
from oeal.algorithm_model import compile_model
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.foc import average_svpwm
from oeal.transforms import clarke, inverse_clarke, inverse_park, park

TEXT = PAPER / "he_ffrls.md"
SOURCE_HASH = "d2a569df7e32722c7e08c3ff0e2b37c68af3898217e5a18802a9201777e46b84"
H = T / 2
PRIOR = (.8, .0066, .125)  # synthetic, fixed for Delta and initialization only
SCALE = np.array([100., 200., 20.])
P0 = 1000.
LAMBDA = .995
AXES = range(3)
PAIRS = list(combinations_with_replacement(AXES, 2))
UNITS = ("1/s", "A/(V*s)", "A")
VDC, TD, TON, TOFF, VCE, VD = 540., 2e-6, .4e-6, .2e-6, 1.4, 1.1
NATIVE_TOL = 2e-7
FIT_TOL = 1e-6
RANK_RTOL = 1e-10


def source():
    return reviewed(TEXT, f"He {DOI}, journal HTML §§2–4, FFRLS transcription", SOURCE_HASH)


def initial():
    r, l0, psi = PRIOR
    return np.array([-r / l0, 1 / l0, psi / l0])


def specification(src):
    """Unroll four synchronized scalar rows, including every covariance and old-state term."""
    inputs, states, equations = {}, {}, []

    def punit(i, j):
        return f"({UNITS[i]})*({UNITS[j]})/A**2"

    def pos(i, j):
        return str(min(i, j)) + str(max(i, j))

    for i in AXES:
        states[f"w{i}"] = dict(unit=UNITS[i], initial=float(initial()[i]))
    for i, j in PAIRS:
        variance = float(P0 * SCALE[i]**2 if i == j else 0)
        states[f"p{i}{j}"] = dict(unit=punit(i, j), initial=variance)
    prev = ""
    for row in range(4):
        key = f"r{row}"
        a = [key + f"a{i}" for i in AXES]
        inputs.update(dict(zip(a, ("s*A", "s*V", "1"), strict=True)))
        inputs[key + "y"], inputs[key + "lam"] = "A", "1"
        for i, j in PAIRS:
            ij = pos(i, j)
            equations.append(equation(src, "Inflate", key + "d" + ij,
                                      f"{prev}p{ij}/{key}lam", punit(i, j)))
        for i in AXES:
            expr = "+".join(f"{key}d{pos(i,j)}*{a[j]}" for j in AXES)
            equations.append(equation(src, "Project", f"{key}q{i}", expr, f"({UNITS[i]})/A"))
        den = "1+" + "+".join(f"{a[i]}*{key}q{i}" for i in AXES)
        equations.append(equation(src, "Project", key + "den", den, "1"))
        for i, j in PAIRS:
            ij = pos(i, j)
            expr = f"{key}d{ij}-{key}q{i}*{key}q{j}/{key}den"
            equations.append(equation(src, "Covariance", key + "p" + ij, expr, punit(i, j)))
        err = f"{key}y-" + "-".join(f"{a[i]}*{prev}w{i}" for i in AXES)
        equations.append(equation(src, "Innovation", key + "err", err, "A"))
        for i in AXES:
            gain = "+".join(f"{key}p{pos(i,j)}*{a[j]}" for j in AXES)
            expr = f"{prev}w{i}+({gain})*{key}err"
            equations.append(equation(src, "Estimate", f"{key}w{i}", expr, UNITS[i]))
        prev = key
    updates = {s: prev + s for s in states}
    return dict(
        schema="oeal.algorithm-spec/1", id="he-ffrls-four-rows", source_sha256=SOURCE_HASH,
        period_s=T, assumptions=[
            "Four scalar rows in d0,q0,d1,q1 order per completed PWM interval, prior covariance "
            "diagonal in scaled SI coordinates. Host validates forgetting and skips.",
            "Eq. (9) only. Regression timing, Delta prior, excitation and inverter are fixtures.",
        ], inputs=inputs, parameters={}, states=states, equations=equations,
        outputs={f"x{i}": updates[f"w{i}"] for i in AXES}, updates=updates,
    )


def gate(abc, magnitude, omega, sample_time=T):
    if not 0 <= omega * sample_time < math.pi / 2 or sample_time not in (T, H):
        raise ValueError("outside gate domain")
    threshold = magnitude * math.sin(omega * sample_time)
    return min(map(abs, abc)) > threshold, threshold


def compensation(abc, half):
    """Printed (12), cyclic phases. No value assigned at exactly zero current."""
    if half not in (0, 1) or len(abc) != 3 or not all(math.isfinite(x) and x for x in abc):
        raise ValueError("undefined polarity or half")
    signs = [1 if x > 0 else -1 for x in abc]
    gammas = [(-(TD + TON), TOFF)[half] if x > 0 else (-TOFF, TD + TON)[half] for x in abc]
    return tuple(
        VDC / (3 * T) * (3 * g - sum(gammas)) - (VCE + VD) / 6 * (3 * s - sum(signs))
        for s, g in zip(signs, gammas, strict=True)
    )


def acquire(rpm, distorted=False, periods=800, injection=.5, regulated=False):
    """Produce samples from the existing native electrical projection, never the estimator."""
    if rpm not in (0, 500, 2000):
        raise ValueError("outside acquisition domain")
    case = Case(R, L, rpm * P / 60, T, 2, 0)
    w = case.w
    g, b, emf = case.substep()
    gf, bf, ef = Case(R, L, case.electrical_hz, T, 1, 0).substep()
    load_current = 4 / (1.5 * P * PSI)

    def target(t):
        return complex(injection * math.sin(math.tau * 10 * t + .3), load_current)

    i0 = target(0.)
    x = np.array([i0.real, i0.imag])
    data, rows = [], []
    error = max_cmd = v_error = gap = 0.
    previous = None
    state = CurrentPIState()
    kp, ki = 700*PRIOR[1], 700*PRIOR[0]
    pi = CurrentPIParameters(kp, ki, kp, ki, VDC/math.sqrt(3), 7., 700.)
    count_half_gate = 0
    for k in range(periods):
        t = k * T
        old = state
        ref = target(t)
        if regulated:
            feed = 1j*w*(PRIOR[2]+PRIOR[1]*complex(*x))
            result = current_control_step(
                pi, state, reference_d_a=ref.real, reference_q_a=ref.imag,
                measured_d_a=x[0], measured_q_a=x[1], period_s=T,
                feedforward_d_v=feed.real, feedforward_q_v=feed.imag,
            )
            if result.voltage_limited or result.current_reference_limited:
                raise ValueError("outside regulated fixture")
            u0 = complex(result.vd_v, result.vq_v)
            state = result.next_state
        else:
            # Truth used only to synthesize this open-loop input.
            u0 = (L * (target(t + T) - gf * target(t)) + ef * 1j * w * PSI) / bf
        cmd = inverse_park(u0.real, u0.imag, w * t)
        if average_svpwm(*cmd, VDC)[:2] != cmd:
            raise ValueError("outside modulation domain")
        max_cmd = max(max_cmd, abs(u0))
        pair = []
        for half in range(2):
            at = t + half * H
            angle = w * at
            abc = inverse_clarke(*inverse_park(*x, angle))
            i = complex(*park(*clarke(*abc)[:2], angle))
            ok, threshold = gate(abc, abs(i), w)
            u = complex(*park(*cmd, angle))
            if abs(u - u0 * cmath.exp(-1j * w * half * H)) > 1e-10:
                raise ValueError("Eq. (8) voltage projection mismatch")
            v = (0., 0., 0.)
            if distorted:
                # Equivalent test stimulus directly in pole voltages before neutral subtraction.
                # Observer only receives current signs and the unmodified command.
                signs = np.sign(abc)
                edges = np.where(signs > 0, (-(TD+TON), TOFF)[half], (-TOFF, TD+TON)[half])
                pole = VDC * edges / T - (VCE + VD) * signs / 2
                v = tuple(pole - np.mean(pole))
                if ok:
                    v_error = max(v_error, max(abs(p-q) for p, q in
                                               zip(compensation(abc, half), v, strict=True)))
            ab = clarke(*v)[:2]
            held = (cmd[0] + ab[0], cmd[1] + ab[1])
            if average_svpwm(*held, VDC)[:2] != held:
                raise ValueError("distorted test outside voltage bound")
            x = advance_electrical(case, MOTOR, x, at, *held, 16)
            measured = complex(*x)
            actual = complex(*park(*held, angle))
            exact = g * i + (b * actual - emf * 1j * w * PSI) / L
            error = max(error, abs(exact - measured))
            pair.append((i, u, measured, abc, angle, ok))
            rows.append([at, angle, *abc, i.real, i.imag, threshold, int(ok), u.real, u.imag,
                         *v, *held, actual.real, actual.imag, *x, exact.real, exact.imag,
                         ref.real, ref.imag, old.integral_d_v, old.integral_q_v,
                         state.integral_d_v, state.integral_q_v])
            if half == 0 and previous is not None:
                # A T-long midpoint row would need the next command. Keeping the old command
                # for all of T here is a deliberately invalid alternative.
                mid, old_command = previous
                wrong = gf * mid + (bf * old_command - ef * 1j * w * PSI) / L
                gap = max(gap, abs(wrong - measured))
        previous = pair[1][:2]
        count_half_gate += int(all(gate(p[3], abs(p[0]), w, H)[0] for p in pair))
        data.append(pair)
    return data, rows, dict(native_max_error_a=error, max_u_v=max_cmd,
                            drive="prior_PI" if regulated else "synthesized_voltage",
                            gate_periods_if_Ts_half=count_half_gate,
                            phase_error_formula_max_v=float(v_error),
                            wrong_full_midpoint_hold_max_a=gap)


def printed_row(i, u, end, w):
    """Eqs. (5)–(7) including +e. Prior used in Delta is independent of simulated truth."""
    r, l0, psi = PRIOR
    s = -r / l0

    def integral(f):
        p = complex(s, -f)
        return (cmath.exp(p * H) - 1) / p

    x = cmath.exp(-1j * w * H) * i
    delta = ((integral(2*w)-H) * u + (integral(w)-H) * psi * 1j*w) / l0
    return np.array([H*x, H*u, H*1j*w, end - x - delta])


def observations(pair, w, method, compensated, anchor=None):
    if method not in ("printed", "independent", "anchored"):
        raise ValueError("unknown regression")
    if not all(x[-1] for x in pair):
        return None
    points = []
    for half, (i, u, end, abc, angle, _) in enumerate(pair):
        if compensated:
            u += complex(*park(*clarke(*compensation(abc, half))[:2], angle))
        if method == "printed":
            points.append(printed_row(i, u, end, w))
        else:
            e = cmath.exp(-1j * w * H)
            points.append(np.array([H*e*i, H*e*u, -1j*w*H, end - e*i]))
    a, b = points
    if method == "printed":
        return np.array([a.real, a.imag, b.real, b.imag])
    if method == "anchored":
        if anchor is None:
            raise ValueError("missing fixed real reference")
        return np.array([a.real-anchor, a.imag, b.real-anchor, b.imag])
    # Eliminate the constant, generally nonzero, real EMF. Fourth row carries no information.
    return np.array([(a-b).real, a.imag, np.zeros(4), b.imag])


def as_sample(block, forget_each=False):
    sample = {}
    for row in range(4):
        lam = LAMBDA if block is not None and (forget_each or row == 0) else 1.
        if not 0 < lam <= 1:
            raise ValueError("invalid forgetting factor")
        values = block[row] if block is not None else np.zeros(4)
        for suffix, x in zip(("a0", "a1", "a2", "y"), values, strict=True):
            sample[f"r{row}{suffix}"] = float(x)
        sample[f"r{row}lam"] = lam
    return sample


def decode(x, method, w):
    a, b, c = map(float, x)
    if b <= 0 or a >= 0 or (method != "printed" and 1 + H * a <= 0):
        return dict(status="rejected_parameter_domain", raw=list(map(float, x)))
    r = -a / b
    if method == "printed":
        l0, psi = 1 / b, c / b
    else:
        s = math.log1p(H * a) / H
        l0 = -r / s
        p = complex(s, -w)
        psi = c * l0 * H / ((cmath.exp(p * H)-1)/p).real
    return dict(R_ohm=r, L_H=l0, psi_Wb=psi,
                status="rejected_flux_sign" if psi <= 0 else "conditional_numeric_estimate")


def fit(root, name, src, spec, data, rpm, method, compensated=False, forget_each=False):
    w = math.tau * (rpm * P / 60)
    anchor = None
    if method == "anchored":
        valid = next((v for v in data if all(p[-1] for p in v)), None)
        if valid is None or compensated:
            raise ValueError("anchored variant requires a valid ideal start")
        i, u, end = valid[0][:3]
        e = cmath.exp(-1j * w * H)
        anchor = np.array([H*e*i, H*e*u, -1j*w*H, end - e*i]).real
    blocks = [observations(pair, w, method, compensated, anchor) for pair in data]
    inputs = [as_sample(block, forget_each) for block in blocks]
    receipt, columns, rows = replay(root / name, TEXT, src, spec, inputs)
    # Independent information-form reference for every posterior, plus a final batch SVD.
    info, rhs = np.eye(3) / P0, initial() / (P0 * SCALE)
    samples, logs, counts, history = [], [], [], []
    max_fit = max_cov = log_discount = 0.
    min_eig = math.inf
    skipped, accepted = 0, 0
    for k, (row, block) in enumerate(zip(rows, blocks, strict=True)):
        observed = dict(zip(columns, row, strict=True))
        if block is None:
            skipped += 1
            if any(observed["state_before."+s] != observed["state_after."+s]
                   for s in spec["states"]):
                raise ValueError("gated state changed")
        else:
            accepted += 1
            sv = np.linalg.svd(block[:, :3] * SCALE, compute_uv=False)
            counts.append(int(np.count_nonzero(sv > RANK_RTOL * sv[0])))
        for j in range(4):
            prefix = f"equation.r{j}"
            if block is not None:
                ar = block[j, :3] * SCALE
                y = block[j, 3]
                discount = LAMBDA if j == 0 or forget_each else 1.
                log_discount += math.log(discount)
                samples.append([*ar, y])
                logs.append(log_discount)
                info = info * discount + np.outer(ar, ar)
                rhs = rhs * discount + ar * y
            reference = np.linalg.solve(info, rhs)
            covariance = np.linalg.inv(info)
            x = np.array([observed[prefix+f"w{a}"] for a in AXES]) / SCALE
            p = np.array([[observed[prefix+f"p{min(a,b)}{max(a,b)}"] for b in AXES]
                          for a in AXES]) / np.outer(SCALE, SCALE)
            min_eig = min(min_eig, float(np.linalg.eigvalsh(p)[0]))
            max_fit = max(max_fit, float(np.linalg.norm(x-reference, np.inf)))
            max_cov = max(max_cov, float(np.linalg.norm(p-covariance) /
                                         max(1., np.linalg.norm(covariance))))
        history.append([k, (k+1)*T, int(block is not None), *x*SCALE, *reference*SCALE,
                        *[p[i, j]*SCALE[i]*SCALE[j] for i, j in PAIRS]])
    if not samples:
        raise ValueError("no accepted observations")
    matrix = np.array(samples)
    weighted = matrix * np.exp((log_discount - np.array(logs)) / 2)[:, None]
    prior = np.column_stack((np.eye(3), initial()/SCALE)) * math.sqrt(math.exp(log_discount)/P0)
    batch = np.vstack((prior, weighted))
    svd_est = np.linalg.lstsq(batch[:, :3], batch[:, 3], rcond=None)[0]
    max_fit = max(max_fit, float(np.linalg.norm(x - svd_est, np.inf)))
    singular = np.linalg.svd(weighted[:, :3], compute_uv=False)
    rank = int(sum(singular > RANK_RTOL * singular[0]))
    estimate = decode(x*SCALE, method, w) if rank == 3 else {"status": "blocked_unobservable"}
    unregularized = None
    if rank == 3:
        free = np.linalg.lstsq(weighted[:, :3], weighted[:, 3], rcond=RANK_RTOL)[0]
        unregularized = decode(free*SCALE, method, w)
    path = root / name / "independent.csv"
    np.savetxt(path, history, delimiter=",", comments="", header=(
        "k,end_s,accepted,w0,w1,w2,ref0,ref1,ref2,P00,P01,P02,P11,P12,P22"))
    return dict(
        receipt=receipt, rpm=rpm, method=method, compensated=compensated, forget_each=forget_each,
        accepted=accepted, skipped=skipped, full_rank_periods=counts.count(3), rank=rank,
        weighted_scaled_singular_values=singular.tolist(), normalized_max_error=max_fit,
        relative_covariance_max_error=max_cov, normalized_min_eigenvalue=min_eig,
        estimate=estimate, batch_svd=(svd_est * SCALE).tolist(), prior_free_wls=unregularized,
        scaled_condition_number=float(singular[0]/singular[-1]) if rank == 3 else None,
    )


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    src = source()
    spec = specification(src)
    compile_model(spec, src)
    runs, streams, physical = {}, {}, {}
    fixtures = ((500, False, False), (2000, False, False), (2000, True, False),
                (0, False, False), (500, True, True), (2000, True, True))
    for rpm, distorted, regulated in fixtures:
        tag = f"rpm{rpm}" + ("_distorted" if distorted else "") + ("_pi" if regulated else "")
        data, rows, physical[tag] = acquire(rpm, distorted, regulated=regulated)
        streams[tag] = archive_stream(
            root, tag, "time_s theta_rad ia_a ib_a ic_a id_a iq_a gate_a enabled "
            "cmd_d_v cmd_q_v error_a_v error_b_v error_c_v alpha_v beta_v applied_d_v "
            "applied_q_v next_d_a next_q_a exact_d_a exact_q_a target_d_a target_q_a "
            "old_d_v old_q_v new_d_v new_q_v", rows,
            "kT and kT+T/2 local dq, actual stationary hold. Next current at t+T/2. "
            "enabled is the local gate. Both gates are required for each FFRLS tick. "
            "Target and PI integrals are shared across the two halves. For synthesized "
            "voltage the integrals are inert zeros.",
        )
        choices = [("independent", distorted, False)]
        if not distorted and rpm:
            choices.extend([("printed", False, False), ("anchored", False, False)])
        if rpm == 2000 or regulated:
            choices.append(("independent", not distorted, False) if distorted else
                           ("independent", False, True))
        for method, comp, each in choices:
            name = f"{tag}_{method}" + ("_comp" if comp else "") + ("_per_row" if each else "")
            runs[name] = fit(root, name, src, spec, data, rpm, method, comp, each)
    checks = dict(
        physical=all(x["native_max_error_a"] < NATIVE_TOL for x in physical.values()),
        voltage_error=all(x["phase_error_formula_max_v"] < 1e-10 for x in physical.values()),
        information_and_batch=all(x["normalized_max_error"] < FIT_TOL and
                                  x["relative_covariance_max_error"] < FIT_TOL and
                                  x["normalized_min_eigenvalue"] > 0 for x in runs.values()),
        printed_negative_retained=all(runs[f"rpm{rpm}_printed"]["estimate"]["status"]
                                      == "rejected_flux_sign" for rpm in (500, 2000)),
        zero_speed_counterexample=runs["rpm0_independent"]["rank"] < 3,
        gated=all(x["accepted"] and x["skipped"] for x in runs.values() if x["rpm"]),
        crossing_counterexample=physical["rpm2000"]["wrong_full_midpoint_hold_max_a"] > .001,
    )
    settings = dict(
        motor=asdict(MOTOR), prescribed_speed=True, T_s=T, half_s=H, half_substeps=16,
        steps=800, d_amplitude_a=.5, d_frequency_hz=10, d_phase_rad=.3,
        iq_a=4/(1.5*P*PSI), prior_R_L_psi=PRIOR, scale=SCALE.tolist(), prior_scaled_diag=P0,
        forgetting=LAMBDA, gate_time_s=T, gate="strict all phases at start AND midpoint",
        synthetic_inverter=dict(bus_v=VDC, td_s=TD, ton_s=TON, toff_s=TOFF, vce_v=VCE, vd_v=VD),
        physical=physical, rank_rtol=RANK_RTOL, native_tol_a=NATIVE_TOL, fit_tol=FIT_TOL,
        regulated_cases="nominal prior only, Kp=700 L0, Ki=700 R0, tracking=700/s, "
                        "limit=7 A, prior dq feedforward, same cycle load, no speed loop",
        trace_time="CLI index k refers to interval k, posterior available at (k+1)T.",
    )
    return publish(root, __file__, DOI, runs, streams, settings, [
        "Eq. 4 vs 6-7 EMF sign, Eq. 5 projection and unknown Delta refresh rule.",
        "Dual-row window, gate clock, prior and forgetting schedule need implementation evidence.",
        "Synthetic averaged voltage error only. No author ADC, switch data or embedded timing.",
        "Independent regression is derived here. No full-paper or production study admission.",
    ], checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    raise SystemExit(run(parser.parse_args().output))
