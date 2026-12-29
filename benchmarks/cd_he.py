"""He §§2–4. Applied half-holds, clock errors and a blind resistance change."""

import argparse
import cmath
import math
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from benchmarks import he_delta as d
from benchmarks import he_ffrls as he
from benchmarks.paper_replay_evidence import archive_stream, digest, publish, replay
from benchmarks.reproduce_hu_fscd import Case, advance_electrical
from oeal.algorithm_model import compile_model
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.foc import FOCConfig, average_svpwm
from oeal.multiphysics import InverterParameters, ThermalParameters, inverter_voltage
from oeal.transforms import clarke, inverse_clarke, inverse_park, park

T, H = he.T, he.H
ADC = 20e-6
SWITCH, PERIODS = 600, 2000
CTRL = FOCConfig(vdc_v=540.0, control_period_s=T, integration_step_s=H / 10, delay_samples=1)
PI = CurrentPIParameters(4.62, 560.0, 4.62, 560.0, CTRL.vdc_v / math.sqrt(3), 7.0, 700.0)
INV = InverterParameters(0.012, 207.0, 0.65e-6, 0.4, 0.05)
THERM = ThermalParameters(switching_hz=1 / T)
COLUMNS = (
    "time_s adc_ready_s end_s update_ready_s origin_s latch_s target_center_s angle_rad "
    "ia_a ib_a ic_a id_a iq_a gate_a enabled ref_d_a ref_q_a "
    "pending_alpha_v pending_beta_v latched_alpha_v latched_beta_v bus_v "
    "applied_alpha_v applied_beta_v applied_d_v applied_q_v end_d_a end_q_a exact_d_a exact_q_a "
    "zi_d_v zi_q_v next_zi_d_v next_zi_q_v"
)


def acquire(rpm, injection, periods=PERIODS):
    """Only measured currents and prior PI settings enter the command FIFO."""
    if rpm not in (-2000, 2000) or injection not in (0.0, 0.5) or not 1 <= periods <= PERIODS:
        raise ValueError("outside measured clock fixture")
    w = math.tau * rpm * he.P / 60
    x = np.array([0.0, 4.0])
    state = CurrentPIState()
    # A bumpless synthetic preload, issued at -T, based on the identification prior.
    r, ell, psi = he.PRIOR
    preload = r * 4j + 1j * w * (psi + ell * 4j)
    held = preload * cmath.exp(1j * w * H)
    raw, pairs = [], []
    peak = err = align = 0.0
    for k in range(periods):
        t = k * T
        target = complex(injection * math.sin(math.tau * 10 * t + 0.3), 4.0)
        feed = 1j * w * (psi + ell * complex(*x))
        control = current_control_step(
            PI,
            state,
            reference_d_a=target.real,
            reference_q_a=target.imag,
            measured_d_a=x[0],
            measured_q_a=x[1],
            period_s=T,
            feedforward_d_v=feed.real,
            feedforward_q_v=feed.imag,
        )
        if control.voltage_limited or control.current_reference_limited:
            raise ValueError("unexpected clipping")
        pending = complex(control.vd_v, control.vq_v) * cmath.exp(1j * w * (t + 1.5 * T))
        pair = []
        # The synthetic step enters only the plant and the independent scoring reference.
        motor = replace(he.MOTOR, stator_resistance_ohm=he.R * (1.2 if k >= SWITCH else 1.0))
        case = Case(motor.stator_resistance_ohm, he.L, rpm * he.P / 60, T, 2, 0)
        g, b, f = case.substep()
        for h in (0, 1):
            at = t + h * H
            angle = w * at
            abc = inverse_clarke(*inverse_park(*x, angle))
            i = complex(*park(*clarke(*abc)[:2], angle))
            ok, gate = he.gate(abc, abs(i), abs(w), H)
            a, b0, _ = average_svpwm(held.real, held.imag, CTRL.vdc_v)
            vd, vq, bus = inverter_voltage(at, [*x, angle / he.P], a, b0, motor, CTRL, THERM, INV)
            applied = complex(vd, vq)
            uv = inverse_park(vd, vq, angle)
            latched = complex(*park(a, b0, angle))
            if h == 0:
                start = latched
            align = max(align, abs(latched - start * cmath.exp(-1j * w * h * H)))
            x = advance_electrical(case, motor, x, at, *uv, 10)
            end = complex(*x)
            exact = g * i + (b * applied - f * 1j * w * he.PSI) / he.L
            peak = max(peak, abs(i), abs(end))
            err = max(err, abs(end - exact))
            pair.append((i, applied, end, abc, angle, ok))
            raw.append(
                [
                    at,
                    at + ADC,
                    at + H,
                    at + H + ADC,
                    t - T,
                    t,
                    t + H,
                    angle,
                    *abc,
                    i.real,
                    i.imag,
                    gate,
                    int(ok),
                    target.real,
                    target.imag,
                    pending.real,
                    pending.imag,
                    a,
                    b0,
                    bus,
                    *uv,
                    vd,
                    vq,
                    *x,
                    exact.real,
                    exact.imag,
                    state.integral_d_v,
                    state.integral_q_v,
                    control.next_state.integral_d_v,
                    control.next_state.integral_q_v,
                ]
            )
        held, state = pending, control.next_state
        pairs.append(pair)
    return pairs, raw, dict(max_zoh_error_a=err, peak_endpoint_a=peak, eq8_max_v=align)


def variants(pairs, raw, rpm=2000):
    """Keep current endpoints fixed except for the declared stale-ADC negative."""
    if rpm != 2000 or len(raw) != 2 * len(pairs) or not pairs:
        raise ValueError("unpaired samples")
    result = {key: [] for key in ("latch", "pending", "stale", "mid075")}
    previous = pairs[0][0]
    for k, pair in enumerate(pairs):
        for values in result.values():
            values.append([])
        for h, point in enumerate(pair):
            i, u, end, abc, theta, ok = point
            row = raw[2 * k + h]
            for name, pos in (("latch", 19), ("pending", 17)):
                v = complex(*row[pos : pos + 2]) * cmath.exp(-1j * theta)
                result[name][-1].append((i, v, end, abc, theta, ok))
            # Artificially project an additional 0.75T only at the midpoint.
            v = u * cmath.exp(-1j * h * 0.75 * math.tau * rpm * he.P * T / 60)
            result["mid075"][-1].append((i, v, end, abc, theta, ok))
            # One half-old start and end transformed with their actual old angles.
            old, _, _, phases, angle, gate = previous
            result["stale"][-1].append((old, u, i, phases, angle, gate))
            previous = point
    return result


def excitation(pairs, rpm, mode):
    """Prior-free spectra, no forgetting, only pair-accepted data."""
    if mode not in ("dual", "single_T", "first_h", "frozen", "stale"):
        raise ValueError("unknown regressors")
    w = math.tau * rpm * he.P / 60
    rows = []
    for pair in pairs:
        if not all(p[-1] for p in pair):
            continue
        for h, (i, u, *_) in enumerate(pair):
            if h and mode in ("first_h", "single_T"):
                continue
            dt = T if mode == "single_T" else H
            if mode == "single_T":
                # Time-average input for a single-sample information diagnostic only.
                u = (u + pair[1][1] * cmath.exp(1j * w * H)) / 2
            v = np.array([i * cmath.exp(-1j * w * dt), u, -1j * w]) * dt * he.SCALE
            rows.extend([v.real, v.imag])
    if not rows:
        raise ValueError("no accepted rows")
    a = np.array(rows)
    if mode == "frozen":
        a = np.tile(a[:2], (len(rows) // 2, 1))
    b = a / np.where(np.linalg.norm(a, axis=0) == 0, 1.0, np.linalg.norm(a, axis=0))
    s = np.linalg.svd(b, compute_uv=False)
    scaled = np.linalg.svd(a, compute_uv=False)
    # The information matrix is parameter-sized. A single accepted half or a
    # single full-period average supplies only two rows for three parameters.
    # Compact SVD omits the null direction of this wide design.
    if len(s) < a.shape[1]:
        s = np.pad(s, (0, a.shape[1] - len(s)))
        scaled = np.pad(scaled, (0, a.shape[1] - len(scaled)))
    return dict(
        rows=len(a),
        normalized_sv=s.tolist(),
        rank=int(sum(s > s[0] * he.RANK_RTOL)),
        min_normalized_gram=float(s[-1] ** 2),
        min_scaled_info=float(scaled[-1] ** 2),
        inverse_condition=float(s[-1] / s[0]) if s[0] else 0.0,
    )


def batch(pairs, rpm):
    """Independent affine fit i1=A*E*i+B*E*u+C, two free intercepts, no priors."""
    w = rpm * he.P * math.tau / 60
    if not w:
        raise ValueError("flux is unobservable at zero speed")
    e = cmath.exp(-1j * w * H)
    rows = []
    for pair in pairs:
        if all(p[-1] for p in pair):
            for i, u, end, *_ in pair:
                rows.extend(
                    [
                        [(e * i).real, (e * u).real, 1.0, 0.0, end.real],
                        [(e * i).imag, (e * u).imag, 0.0, 1.0, end.imag],
                    ]
                )
    if not rows:
        raise ValueError("no enabled pair")
    matrix = np.array(rows)
    sol, _, rank, s = np.linalg.lstsq(matrix[:, :4], matrix[:, 4], rcond=1e-10)
    a, b, c, f = sol
    result = dict(
        rank=int(rank),
        singular=s.tolist(),
        raw=sol.tolist(),
        rms_a=float(np.sqrt(np.mean((matrix[:, :4] @ sol - matrix[:, 4]) ** 2))),
    )
    if rank < 4 or not 0 < a < 1 or b <= 0:
        return result | dict(status="rank_or_domain_rejected")
    r = (1 - a) / b
    ell = -r * H / math.log(a)
    z = math.log(a) - 1j * w * H
    flux = complex(c, f) / (-1j * w * H / ell * np.expm1(z) / z)
    return result | dict(
        status="blind_batch", R_ohm=r, L_H=ell, psi_Wb=flux.real, imaginary_Wb=flux.imag
    )


def pwm_segments(duty, rising):
    """One half carrier. Each output is (start, end, phase bits, stationary voltage)."""
    if len(duty) != 3 or not all(0.0 < v < 1.0 for v in duty):
        raise ValueError("outside linear PWM fixture")
    cuts = sorted({0.0, 1.0, *map(float, duty)}, reverse=not rising)
    start = 0.0
    segments = []
    for a, b in zip(cuts[:-1], cuts[1:], strict=True):
        bits = tuple(int((a + b) / 2 < v) for v in duty)
        end = start + abs(a - b) * H
        segments.append((start, end, bits, CTRL.vdc_v * complex(*clarke(*bits)[:2])))
        start = end
    return segments


def effective(segments, sigma):
    """Known leg dwells weighted by an estimated decay, in stationary coordinates."""
    if not -500.0 <= sigma <= 0.0 or abs(segments[-1][1] - H) > 1e-15:
        raise ValueError("unknown decay or incomplete half")
    if not sigma:
        return sum((b - a) * u / H for a, b, _, u in segments)
    return sum(
        math.exp(sigma * (H - b)) * math.expm1(sigma * (b - a)) * u for a, b, _, u in segments
    ) / math.expm1(sigma * H)


# Independent sufficient condition. Neither set is an author-reported prior.
NARROW = (0.5, 0.9, 0.004, 0.0075, 0.11, 0.17)
BROAD = (0.1, 2.0, 0.001, 0.01, 0.07, 0.22)
ADC_EPS_A, ANGLE_EPS_RAD, PHASE_EPS_V = 0.01, 0.001, 1.0
MARGIN_A = 1e-6


def sign_margin(abc, angle, omega, segments, bounds=NARROW):
    """Lower bound on the signed phase current. Inputs are available at start + ADC.

    For sign s of the measured phase, differentiate L exp(R t/L) s i(t).
    Bound the sine by its midpoint minus the angular radius after signing.
    The resulting piecewise-linear lower bound reaches minima at dwell endpoints.
    Positive margin suffices only under the stated constant-parameter SPMSM model.
    """
    if bounds not in (NARROW, BROAD) or not segments or len(abc) != 3:
        raise ValueError("unknown prior or missing gate data")
    if not all(math.isfinite(a) for a in (*abc, angle, omega)) or omega <= 0:
        raise ValueError("expected finite samples and positive speed")
    r0, r1, l0, l1, p0, p1 = bounds
    lower = math.inf
    for j, sample in enumerate(abc):
        sign = math.copysign(1.0, sample)
        start = abs(sample) - ADC_EPS_A
        total = (l0 if start >= 0 else l1) * start
        lower = min(lower, total)
        previous = 0.0
        for a, b, bits, _ in segments:
            if (
                len(bits) != 3
                or any(x not in (0, 1) for x in bits)
                or a != previous
                or not a < b <= H + 1e-15
            ):
                raise ValueError("incomplete or invalid leg states")
            u = CTRL.vdc_v * (bits[j] - sum(bits) / 3)
            theta = angle + omega * (a + b) / 2 - math.tau * j / 3
            sine = sign * math.sin(theta) - omega * (b - a) / 2 - ANGLE_EPS_RAD
            vmin = sign * u - PHASE_EPS_V + omega * (p0 if sine >= 0 else p1) * sine
            total += (b - a) * math.exp(r0 * a / l1 if vmin >= 0 else r1 * b / l0) * vmin
            lower = min(lower, total)
            previous = b
        if abs(previous - H) > 1e-15:
            raise ValueError("missing final dwell")
    return lower / (l1 * math.exp(r1 * H / l0) if lower >= 0 else l0)


def switched(periods=PERIODS, *, guarded=False):
    """Causal experiment. Only the evaluator and motor see the actual stator resistance."""
    if not 1 <= periods <= PERIODS:
        raise ValueError("outside drive horizon")
    rpm = 2000
    w = math.tau * (rpm * he.P / 60)
    model = compile_model(d.specification(d.source(), d.PHYSICAL), d.source())
    estimate = model.initial_state
    x = np.array([0.0, 4.0])
    current_pi = CurrentPIState()
    prior = np.array(he.PRIOR)
    delayed = prior.copy()
    filtered = prior.copy()
    held = (4j * prior[0] + 1j * w * (prior[2] + prior[1] * 4j)) * cmath.exp(1j * w * H)
    mean_data, weighted, raw, edges, live = [], [], [], [], []
    accepted = updates = unexpected = original = narrowed = broad = 0
    peak = max_error = arithmetic_error = effective_error = mean_error = 0.0
    for k in range(periods):
        t = k * T
        target = complex(0.5 * math.sin(math.tau * 10 * t + 0.3), 4.0)
        draw = complex(*x)
        feed = delayed[0] * draw + 1j * w * (delayed[2] + delayed[1] * draw)
        step = current_control_step(
            PI,
            current_pi,
            reference_d_a=target.real,
            reference_q_a=target.imag,
            measured_d_a=draw.real,
            measured_q_a=draw.imag,
            period_s=T,
            feedforward_d_v=feed.real,
            feedforward_q_v=feed.imag,
        )
        if step.voltage_limited or step.current_reference_limited:
            raise ValueError("unexpected switching-drive limit")
        pending = complex(step.vd_v, step.vq_v) * cmath.exp(1j * w * (t + 1.5 * T))
        _, _, duty = average_svpwm(held.real, held.imag, CTRL.vdc_v)
        # Only the plant and oracle use these parameters.
        motor = replace(he.MOTOR, stator_resistance_ohm=he.R * (1.2 if k >= SWITCH else 1.0))
        case = Case(motor.stator_resistance_ohm, he.L, rpm * he.P / 60, T, 2, 0)
        g, b, f = case.substep()
        halves = []
        pwm = []
        oracle = []
        changed = []
        scores = []
        for h in (0, 1):
            at = t + h * H
            phase = cmath.exp(1j * w * at)
            i = complex(*x)
            abc = inverse_clarke((i * phase).real, (i * phase).imag)
            ok, _ = he.gate(abc, abs(i), w, H)
            segments = pwm_segments(duty, h)
            margin = sign_margin(abc, w * at, w, segments)
            wide = sign_margin(abc, w * at, w, segments, BROAD)
            scores.append((ok, margin, wide))
            if guarded:
                ok = ok and margin > MARGIN_A
            changed.append(False)
            for a, z, bits, uv in segments:
                hold = replace(case, ts=z - a, n=1)
                x = advance_electrical(hold, motor, x, at + a, uv.real, uv.imag, 6)
                peak = max(peak, abs(complex(*x)))
                end_stationary = complex(*x) * cmath.exp(1j * w * (at + z))
                finish = inverse_clarke(end_stationary.real, end_stationary.imag)
                changed[-1] |= any(m * n < 0 for m, n in zip(abc, finish, strict=True))
                edges.append([at + a, z - a, *bits, uv.real, uv.imag, *x])
            u = effective(segments, 0.0) / phase
            known = effective(segments, -motor.stator_resistance_ohm / he.L) / phase
            baseline = g * i - f * 1j * w * he.PSI / he.L
            end = complex(*x)
            mean_error = max(mean_error, abs(held / phase - u))
            arithmetic_error = max(arithmetic_error, abs(end - baseline - b * u / he.L))
            max_error = max(max_error, abs(end - baseline - b * known / he.L))
            halves.append((i, u, end, abc, w * at, ok))
            pwm.append(segments)
            oracle.append((known, baseline, b / he.L))
        original += int(all(ok for ok, _, _ in scores))
        narrowed += int(all(ok and m > MARGIN_A for ok, m, _ in scores))
        broad += int(all(ok and m > MARGIN_A for ok, _, m in scores))
        mean_data.append(halves)
        accepted += int(all(p[-1] for p in halves))
        samples = masked_schedule(halves, w)
        points = []
        for h, point in enumerate(samples):
            i, u, end, abc, angle, ok = halves[h]
            sigma = estimate["w0"]
            if not -500.0 < sigma < 0.0:
                sigma = -prior[0] / prior[1]
            v = effective(pwm[h], sigma) * cmath.exp(-1j * angle)
            known, baseline, sensitivity = oracle[h]
            effective_error = max(effective_error, abs(end - baseline - sensitivity * v))
            points.append((i, v, end, abc, angle, ok))
            point.update(ud=v.real, uq=v.imag)
            estimate = model.step(point, estimate)["state"]
            post = [estimate[f"w{j}"] for j in range(3)]
            live.append([2 * k + h, sigma, *delayed, *post])
            unexpected += int(changed[h] and point["valid"])
            at = t + h * H
            raw.append(
                [
                    at,
                    at + H + ADC,
                    t - T,
                    t,
                    t + H,
                    *abc,
                    i.real,
                    i.imag,
                    u.real,
                    u.imag,
                    v.real,
                    v.imag,
                    known.real,
                    known.imag,
                    end.real,
                    end.imag,
                    point["valid"],
                    int(changed[h]),
                    pending.real,
                    pending.imag,
                    feed.real,
                    feed.imag,
                    *scores[h][1:],
                ]
            )
        weighted.append(points)
        delayed = filtered.copy()
        # The command sampled at k+2 may use this pair, never the one sampled at k or k+1.
        s, y, c = post
        if samples[-1]["valid"] and accepted >= 200 and y > 0:
            prop = np.array([-s / y, 1 / y, c / y])
            if (
                0.1 < prop[0] < 2
                and 0.001 < prop[1] < 0.01
                and 0.07 < prop[2] < 0.22
                and excitation(weighted[-80:], rpm, "dual")["inverse_condition"] > 4e-4
            ):
                filtered += 0.01 * (prop - filtered)
                updates += 1
        held, current_pi = pending, step.next_state
    return (
        weighted,
        mean_data,
        raw,
        edges,
        live,
        dict(
            peak_edge_a=peak,
            oracle_max_a=max_error,
            arithmetic_max_a=arithmetic_error,
            effective_max_a=effective_error,
            mean_hold_max_v=mean_error,
            accepted_halves_with_dwell_sign_crossing=unexpected,
            feedback_updates=updates,
            guarded=guarded,
            eq13_pairs=original,
            bounded_pairs=narrowed,
            broad_pairs=broad,
            gate_bounds_R_L_psi=[list(NARROW), list(BROAD)],
            assumed_error_A_rad_V=[ADC_EPS_A, ANGLE_EPS_RAD, PHASE_EPS_V],
            margin_a=MARGIN_A,
            final_feedback_R_L_psi=filtered.tolist(),
            schedule="4 kHz, 1→0→1 ideal centered PWM. Six RK4 substeps per dwell. "
            "At half end +20us update using both start gates, decay from preceding posterior. "
            "Known-decay endpoint is oracle only. Control uses smoothed parameters from k-2 "
            "after 200 enabled periods and last 80 periods normalized s_min/s_max > 4e-4. "
            "Filter .01 per qualified update for R*i+jω(ψ+L*i) feedforward. Same fixed PI. "
            "Guard .1<R<2, .001<L<.01, .07<ψ<.22. Decay guard (-500,0)/s else prior.",
        ),
    )


def masked_schedule(pair, omega):
    """Keep the measured phase currents unchanged. Only suppress an entire pair."""
    rows = list(d.schedule([pair], omega, d.PHYSICAL))
    if not all(p[-1] for p in pair):
        for point in rows:
            point.update(valid=0, renew=0, r0lam=1.0, r1lam=1.0)
    return rows


def guarded_fit(root, key, points):
    """Bind an externally vetoed sequence to the unchanged He model and reference."""
    w = math.tau * (2000 * he.P / 60)
    inputs = [p for pair in points for p in masked_schedule(pair, w)]
    source = d.source()
    spec = d.specification(source, d.PHYSICAL)
    ref, failure, batch, sv = d.reference(inputs, d.PHYSICAL)
    if failure:
        raise ValueError(failure)
    receipt, columns, rows = replay(root / key, d.TEXT, source, spec, inputs)
    errors = np.zeros(4)
    accepted = skipped_changes = 0
    minimum = math.inf
    history = []
    for k, (point, row, both) in enumerate(zip(inputs, rows, ref, strict=True)):
        out = dict(zip(columns, row, strict=True))
        accepted += point["valid"]
        if not point["valid"]:
            skipped_changes += int(
                any(out["state_before." + s] != out["state_after." + s] for s in spec["states"])
            )
        line = [k, (k + 1) * H, point["valid"], point["renew"]]
        for j, (expected, cov, y, delta) in enumerate(both):
            prefix = f"equation.r{j}"
            x = np.array([out[prefix + "w" + str(a)] for a in range(3)])
            values = [out[prefix + "p" + idx] for idx in ("00", "01", "02", "11", "12", "22")]
            p = np.asarray(values)[[[0, 1, 2], [1, 3, 4], [2, 4, 5]]] / np.outer(he.SCALE, he.SCALE)
            minimum = min(minimum, float(np.linalg.eigvalsh(p)[0]))
            actual = out["equation.lag" + "dq"[j]]
            errors = np.maximum(
                errors,
                [
                    np.max(abs((x - expected) / he.SCALE)),
                    np.linalg.norm(p - cov) / max(1.0, np.linalg.norm(cov)),
                    abs(out[prefix + "y"] - y),
                    abs(actual - delta),
                ],
            )
            line.extend([actual, delta, *x, *expected])
        history.append(line)
    np.savetxt(
        root / key / "independent.csv",
        history,
        delimiter=",",
        comments="",
        header="half,end_s,valid,renew,delta_d,ref_delta_d,sd,bd,cd,ref_sd,ref_bd,"
        "ref_cd,delta_q,ref_delta_q,s,b,c,ref_s,ref_b,ref_c",
    )
    rank = int(sum(sv > he.RANK_RTOL * sv[0]))
    decoded = he.decode(x, "printed", w)
    return dict(
        receipt=receipt,
        rpm=2000,
        rule=asdict(d.PHYSICAL),
        options=dict(veto="Eq13 and both signed dwell bounds"),
        accepted_halves=accepted,
        skipped_halves=len(inputs) - accepted,
        state_changes_on_skip=skipped_changes,
        raw_x=x.tolist(),
        raw_psi_Wb=float(x[2] / x[1]) if x[1] else None,
        estimate=decoded if rank == 3 else None,
        status=decoded["status"] if rank == 3 else "rank_deficient",
        stopped_before=None,
        rank=rank,
        singular=sv.tolist(),
        max_scaled_w_error=float(errors[0]),
        relative_P_error=float(errors[1]),
        y_error_a=float(errors[2]),
        delta_error_a=float(errors[3]),
        min_scaled_eigenvalue=minimum,
        batch=batch.tolist(),
        batch_scaled_error=float(np.max(abs((x - batch) / he.SCALE))),
    )


def pwm_run(root, runs, streams, *, guarded=False):
    weighted, mean, raw, edges, live, summary = switched(guarded=guarded)
    prefix = "guarded_" if guarded else ""
    streams[prefix + "switched"] = archive_stream(
        root,
        prefix + "switched",
        "time_s update_ready_s origin_s latch_s center_s ia_a ib_a ic_a id_a iq_a "
        "mean_d_v mean_q_v estimated_d_v estimated_q_v oracle_d_v oracle_q_v end_d_a end_q_a "
        "enabled resolved_transition pending_alpha_v pending_beta_v feed_d_v feed_q_v "
        "sign_bound_a broad_bound_a",
        raw,
        "Half start to end. enabled is both gates. resolved_transition flags observed sign "
        "changes at dwell endpoints within a half. Known decay only scores voltage. "
        "Both sign bounds use measured initial abc and programmed dwells. Guarded run "
        "adds sign_bound_a > 1e-6 for each half to both Eq13 gates. broad_bound_a scores only.",
    )
    streams[prefix + "dwells"] = archive_stream(
        root,
        prefix + "dwells",
        "time_s duration_s qa qb qc alpha_v beta_v end_d_a end_q_a",
        edges,
        "Upper leg states held over duration_s with exact start time and native endpoint.",
    )
    schedules = (
        {"guarded_pwm": weighted}
        if guarded
        else {"estimated_pwm": weighted, "arithmetic_pwm": mean}
    )
    for key, points in schedules.items():
        result = (
            guarded_fit(root, key, points)
            if guarded
            else d.fit(root, key, d.source(), points, 2000, d.PHYSICAL)
        )
        history = np.loadtxt(root / key / "independent.csv", delimiter=",", skiprows=1)
        r = -history[:, 14] / history[:, 15]
        result.update(
            before_step_ohm=float(r[2 * SWITCH - 1]),
            final_ohm=float(r[-1]),
            final_bias_ohm=float(r[-1] - 0.768),
        )
        runs[key] = result
        if key != "arithmetic_pwm":
            summary["live_replay_max_scaled"] = float(
                np.max(abs((history[:, 14:17] - np.array(live)[:, -3:]) / he.SCALE))
            )
    path = root / (prefix + "feedback.csv")
    np.savetxt(
        path,
        live,
        delimiter=",",
        comments="",
        header="half,decay_per_s,used_R_ohm,used_L_h,used_psi_wb,post_s,post_b,post_c",
    )
    return summary | dict(file=path.name, sha256=digest(path))


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    runs, streams, cases = {}, {}, {}
    for name, rpm, amp in (
        ("drive", 2000, 0.5),
        ("no_injection", 2000, 0.0),
        ("reverse", -2000, 0.5),
    ):
        pairs, raw, info = acquire(rpm, amp)
        modes = ("dual", "single_T", "first_h", "frozen")
        info.update(
            rpm=rpm,
            injection_a=amp,
            pre=batch(pairs[:SWITCH], rpm),
            post=batch(pairs[SWITCH:], rpm),
            information={m: excitation(pairs, rpm, m) for m in modes},
            signed_sine_gate_allows_zero=bool(0 > math.sin(math.tau * rpm * he.P / 60 * H)),
            accepted_periods=sum(all(p[-1] for p in pair) for pair in pairs),
        )
        cases[name] = info
        streams[name] = archive_stream(
            root,
            name,
            COLUMNS,
            raw,
            "At each half start. Origin is the sample for the currently latched command. "
            "Pending latches next period. enabled is local |omega| gate. Both must pass. "
            "update_ready is the earliest end-ADC availability, not a DSP completion time.",
        )
        if name == "drive":
            other = variants(pairs, raw)
            info["information"]["stale"] = excitation(other["stale"], rpm, "stale")
            schedules = {
                f"{key}_{refresh}" if refresh != "half" else key: (
                    pairs,
                    replace(rule, refresh=refresh),
                )
                for key, rule in (("physical", d.PHYSICAL), ("printed", d.Rule()))
                for refresh in ("half", "pair", "row", "carry", "frozen")
            }
            for label, (pp, rule) in (
                schedules | {k: (v, d.PHYSICAL) for k, v in other.items()}
            ).items():
                result = d.fit(root, label, d.source(), pp, rpm, rule)
                history = np.loadtxt(root / label / "independent.csv", delimiter=",", skiprows=1)
                r_hat = -history[:, 14] / history[:, 15]
                bad = np.flatnonzero(abs(r_hat[2 * SWITCH :] - 0.768) > 0.05 * 0.768)
                good_from = int(bad[-1]) + 1 if len(bad) else 0
                result.update(
                    begins_final_five_percent_band_s=(
                        (good_from + 1) * H + ADC if good_from < len(r_hat) - 2 * SWITCH else None
                    ),
                    tail_200_period_rms_ohm=float(np.sqrt(np.mean((r_hat[-400:] - 0.768) ** 2))),
                    before_step_ohm=float(r_hat[2 * SWITCH - 1]),
                    final_ohm=float(r_hat[-1]),
                    max_post_step_abs_ohm=float(np.max(abs(r_hat[2 * SWITCH :] - 0.768))),
                    final_bias_ohm=float(r_hat[-1] - 0.768),
                )
                runs[label] = result

    switched_result = pwm_run(root, runs, streams)
    guarded_result = pwm_run(root, runs, streams, guarded=True)
    settings = dict(
        pwm=switched_result,
        pwm_guard=guarded_result,
        period_s=T,
        half_s=H,
        adc_delay_s=ADC,
        periods=PERIODS,
        resistance_step_tick=SWITCH,
        resistance_after_ohm=0.768,
        motor=asdict(he.MOTOR),
        pi=asdict(PI),
        prior_R_L_psi=list(he.PRIOR),
        P0=he.P0,
        scales=he.SCALE.tolist(),
        forgetting_per_accepted_pair=he.LAMBDA,
        inverter=asdict(INV),
        bus_v=CTRL.vdc_v,
        switching_hz=THERM.switching_hz,
        rk4_per_half=10,
        cases=cases,
        controller="Initial dq=(0,4) A. iq*=4 A and id*=amp*sin(2π10t+0.3). "
        "Fixed prior feedforward. PWM FIFO one T. Project to next center (+1.5T). "
        "OEAL inverter sampled at half start, then stationary ZOH. Independent R step.",
        timing="Equation (8) for ideal latched voltage. FFRLS updates at endpoint+ADC. "
        "Compare prior to period step using generated w, independent of external R. "
        "Pending is the unlatched command. Stale shifts both current endpoints one half "
        "back with the corresponding ADC gate and current-time voltage. "
        "mid075 adds a spurious midpoint angle shift.",
        refresh="Same drive, half, pair, scalar row, cached Δ or frozen coefficients. "
        "Time to final 5% band measured after the hidden R change, including conversion. "
        "No assertion of sustained convergence beyond the recorded horizon.",
        information="Unweighted SI regressor times scale, then unit-norm columns. No prior. "
        "single_T uses mean stationary voltage, for conditioning only. first_h drops midpoint. "
        "frozen repeats the first enabled two rows. Reverse gate uses absolute speed.",
        delta_binding_sha256=digest(d.__file__),
        ffrls_sha256=digest(he.__file__),
    )
    checks = dict(
        pwm=switched_result["oracle_max_a"] < 1e-7
        and switched_result["peak_edge_a"] < 7.2
        and switched_result["mean_hold_max_v"] < 1e-9
        and switched_result["feedback_updates"] > 0
        and switched_result["live_replay_max_scaled"] < 1e-9
        and switched_result["arithmetic_max_a"] > switched_result["effective_max_a"]
        and switched_result["accepted_halves_with_dwell_sign_crossing"] > 0,
        guard=all(
            z["eq13_pairs"] > z["bounded_pairs"] > 200 and z["broad_pairs"] == 0
            for z in (switched_result, guarded_result)
        )
        and guarded_result["accepted_halves_with_dwell_sign_crossing"] == 0
        and guarded_result["feedback_updates"] > 0
        and guarded_result["live_replay_max_scaled"] < 1e-9
        and guarded_result["oracle_max_a"] < 1e-7
        and guarded_result["peak_edge_a"] < 7.2
        and runs["guarded_pwm"]["rank"] == 3
        and runs["guarded_pwm"]["accepted_halves"] == 2 * guarded_result["bounded_pairs"],
        native=all(
            m["max_zoh_error_a"] < 1e-7 and m["peak_endpoint_a"] < 7.2 and m["eq8_max_v"] < 1e-9
            for m in cases.values()
        ),
        affine=all(
            abs(m[key]["R_ohm"] - expected) < 1e-6
            and abs(m[key]["L_H"] - he.L) < 1e-8
            and abs(m[key]["psi_Wb"] - he.PSI) < 1e-7
            for m in cases.values()
            for key, expected in (("pre", 0.64), ("post", 0.768))
        ),
        independent=all(
            max(
                r[k]
                for k in (
                    "max_scaled_w_error",
                    "relative_P_error",
                    "delta_error_a",
                    "y_error_a",
                    "batch_scaled_error",
                )
            )
            < he.FIT_TOL
            and r["min_scaled_eigenvalue"] > 0
            and r["state_changes_on_skip"] == 0
            and r["stopped_before"] is None
            for r in runs.values()
        ),
        rank=all(
            m["information"]["frozen"]["rank"] == 2 and m["information"]["dual"]["rank"] == 3
            for m in cases.values()
        ),
        physical=abs(runs["physical"]["final_bias_ohm"]) < 0.01
        and abs(runs["physical"]["before_step_ohm"] - 0.64) < 0.01,
        printed_negative=all(
            runs[v]["status"] == "rejected_flux_sign" for v in schedules if v.startswith("printed")
        ),
        refresh=all(
            abs(runs[k]["final_bias_ohm"]) < 0.01
            for k in ("physical", "physical_row", "physical_pair")
        )
        and abs(runs["physical_carry"]["final_bias_ohm"]) > 0.1
        and abs(runs["physical_frozen"]["final_bias_ohm"]) > 0.04,
        wrong_epochs=all(abs(runs[k]["final_bias_ohm"]) > 0.1 for k in other),
        reverse_threshold=cases["reverse"]["signed_sine_gate_allows_zero"],
    )
    return publish(
        root,
        __file__,
        he.DOI,
        runs,
        streams,
        settings,
        [
            "Journal §§2–4 and related patent use different notation. No firmware gate or ADC log.",
            "Use the simulated nonideal averaged inverter or a separate ideal switched drive. "
            "No Eq. (12) calibration or hardware measurements.",
            "Only the independent switched branch feeds estimates back. Timing, guards, "
            "PWM and feedforward adaptation are synthetic hypotheses.",
        ],
        checks,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    raise SystemExit(run(parser.parse_args().output))
