"""Xiang: source DFT, synthetic network and independent sensorless feedback drive."""

import argparse
import cmath
import math
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from benchmarks.paper_replay_evidence import (
    PAPER,
    archive_stream,
    equation,
    publish,
    replay,
    reviewed,
)
from benchmarks.reproduce_hu_fscd import Case, advance_electrical
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.foc import FOCConfig, average_svpwm
from oeal.models import MotorParameters
from oeal.multiphysics import InverterParameters, ThermalParameters, inverter_voltage
from oeal.transforms import clarke, inverse_clarke, inverse_park

TEXT = PAPER / "cd_xiang.md"
SHA = "6821d65bdf751db50f3debca0257ebc49671ba911fa2aef51d7d1f41cac67507"
DOI = "10.3390/electronics15122722"
FS, FH, N, WARM = 10000, 200, 20000, 1000
T = 1 / FS
MOTOR = MotorParameters(2.0, 0.0012, 0.0012, 1.2, 4, 2.8e-6)
CTRL = FOCConfig(vdc_v=360.0, control_period_s=T)
THERM = ThermalParameters(switching_hz=FS)
INV = InverterParameters(deadtime_s=0.1e-6, device_drop_v=0.08, sign_smoothing_a=0.1)
PI = CurrentPIParameters(0.45, 750.0, 0.45, 750.0, CTRL.vdc_v / math.sqrt(3), 5.0, 375.0)
COLUMNS = (
    "time_s theta_rad estimate_rad speed_rad_s error_rad id_a iq_a meas_d_a meas_q_a "
    "ref_d_v ref_q_v command_alpha_v command_beta_v applied_alpha_v applied_beta_v "
    "end_d_a end_q_a exact_d_a exact_q_a next_projected_a emf_alpha_v emf_beta_v "
    "dt_a_s dt_b_s dt_c_s voltage_limited latch_s scheduled_d_v scheduled_q_v "
    "start_alpha_v start_beta_v finish_alpha_v finish_beta_v"
)


def predict(weights, x):
    return (
        np.tanh(np.asarray(x)[..., None] * weights[:5] + weights[5:10]) @ weights[10:15]
        + weights[-1]
    )


def lock(current):
    """Static voltage measurement constructed from the native phase-domain drop."""
    v = MOTOR.stator_resistance_ohm * current
    terminal = inverter_voltage(0.0, [current, 0.0, 0.0], v, 0.0, MOTOR, CTRL, THERM, INV)[0]
    # Apply exactly the missing voltage at the same fixed current.
    request = 2 * v - terminal
    check = inverter_voltage(0.0, [current, 0.0, 0.0], request, 0.0, MOTOR, CTRL, THERM, INV)[0]
    if abs(check - v) > 1e-11:
        raise ValueError("invalid locked equilibrium")
    return request


def train():
    train_x = np.geomspace(0.01, 5.0, 20)
    test_x = np.geomspace(0.02, 4.7, 20)
    if min(abs(train_x[:, None] - test_x).ravel()) < 1e-8:
        raise ValueError("holdout collision")
    voltage = np.array([lock(x) for x in train_x])
    resistance = np.mean(np.diff(voltage[-6:]) / np.diff(train_x[-6:]))
    y = voltage - resistance * train_x
    weights = np.random.default_rng(129).normal(0.0, 0.4, 16)
    m = np.zeros_like(weights)
    v = np.zeros_like(weights)
    for k in range(1, 4001):
        h = np.tanh(train_x[:, None] * weights[:5] + weights[5:10])
        e = 2 * (predict(weights, train_x) - y) / len(y)
        delta = e[:, None] * weights[10:15] * (1 - h * h)
        grad = np.r_[train_x @ delta, delta.sum(axis=0), e @ h, e.sum()]
        m, v = 0.9 * m + 0.1 * grad, 0.999 * v + 0.001 * grad**2
        weights -= 0.01 * (m / (1 - 0.9**k)) / (np.sqrt(v / (1 - 0.999**k)) + 1e-8)
    rows = []
    for group, xs in enumerate((train_x, test_x)):
        for x in xs:
            u = lock(x)
            rows.append([len(rows), group, x, u, u - resistance * x, float(predict(weights, x))])
    holdout = np.array(rows[20:])
    pole = CTRL.vdc_v * INV.deadtime_s * FS + INV.device_drop_v
    u0 = -pole * np.mean(np.tanh(np.array([1.0, -0.5, -0.5]) / INV.sign_smoothing_a))
    return (
        weights,
        rows,
        dict(
            seed=129,
            weights=weights.tolist(),
            adam_iterations=4000,
            activation="1-5-1 tanh then linear",
            R_ohm=resistance,
            Udead_v=float(y[-6:].mean()),
            train_mse_v2=float(np.mean((predict(weights, train_x) - y) ** 2)),
            holdout_max_v=float(max(abs(holdout[:, 4] - holdout[:, 5]))),
            zero_sequence_at_theta0_1A_v=float(u0),
            phase_transfer_error_v=float(
                max(abs(predict(weights, test_x) - pole * np.tanh(test_x / INV.sign_smoothing_a)))
            ),
        ),
    )


def approximation(src, weights):
    """Fully scalar model, bounded forward arithmetic only."""
    params = dict(
        T=dict(unit="s", value=T),
        Vbus=dict(unit="V", value=CTRL.vdc_v),
        zero=dict(unit="V", value=float(predict(weights, 0.0))),
        bias=dict(unit="V", value=float(weights[-1])),
    )
    eqs = []
    for j in range(5):
        for group, unit, offset in (("w", "1/A", 0), ("b", "1", 5), ("v", "V", 10)):
            params[group + str(j)] = dict(unit=unit, value=float(weights[j + offset]))
        eqs.append(equation(src, "Hidden Eq23", f"z{j}", f"(w{j}*current+b{j})/64", "1"))
        expr = "19"
        for odd in reversed(range(1, 19, 2)):
            expr = f"{odd}+z{j}**2/({expr})"
        eqs.append(equation(src, "Approximation", f"h{j}0", f"z{j}/({expr})", "1"))
        for r in range(6):
            t = f"h{j}{r}"
            eqs.append(equation(src, "Approximation", f"h{j}{r + 1}", f"2*{t}/(1+{t}**2)", "1"))
    expr = "bias+" + "+".join(f"v{j}*h{j}6" for j in range(5))
    eqs.append(equation(src, "Output Eq24", "out", expr, "V"))
    eqs.append(equation(src, "Voltage Eq25", "deltat", "T*sign*(out-zero)/Vbus", "s"))
    return dict(
        schema="oeal.algorithm-spec/1",
        id="xiang-synthetic-calibration",
        source_sha256=SHA,
        period_s=T,
        states={},
        updates={},
        inputs=dict(current="A", sign="1"),
        parameters=params,
        equations=eqs,
        outputs=dict(out="out", deltat="deltat"),
        assumptions=[
            "Synthetic weights, |i| <= 5 A. Arithmetic approximation only.",
            "Rows are independent calibration/phase samples, no elapsed clock.",
        ],
    )


def calibration(root, src, weights, train_rows, z):
    # Prefix of actual feedback trajectory, then full-domain grid and both static partitions.
    curr = (z[:WARM, 7] + 1j * z[:WARM, 8]) * np.exp(1j * z[:WARM, 2])
    phases = [inverse_clarke(v.real, v.imag) for v in curr]
    amps = np.r_[np.ravel(phases), np.linspace(-5, 5, 2001), np.array(train_rows)[:, 2]]
    if max(abs(amps)) > 5.0 or np.max(abs(5 * weights[:5]) + abs(weights[5:10])) > 32.0:
        raise ValueError("outside calibrated tanh test")
    inputs = [dict(current=float(abs(x)), sign=int(np.sign(x))) for x in amps]
    proposal = approximation(src, weights)
    receipt, cols, rows = replay(root / "phase", TEXT, src, proposal, inputs)
    reference = predict(weights, abs(amps))
    dt = np.sign(amps) * (reference - predict(weights, 0.0)) * T / CTRL.vdc_v
    actual = np.array(rows)[:, [cols.index("output." + s) for s in ("out", "deltat")]]
    np.savetxt(
        root / "phase" / "independent.csv",
        np.c_[amps, reference, dt],
        delimiter=",",
        comments="",
        header="phase_a,numpy_tanh_v,delta_s",
    )
    return dict(
        phase=dict(
            receipt=receipt,
            max_error_v=float(max(abs(reference - actual[:, 0]))),
            max_error_s=float(max(abs(dt - actual[:, 1]))),
            closed_loop_max_s=float(max(abs(dt[: 3 * WARM] - z[:WARM, 22:25].ravel()))),
            rows="First 1000 observer_net ticks × abc, 2001 grid, train, test.",
        )
    )


def recover(weights, amps):
    """Independent phase mapping assuming identical odd phase drops and no common-mode term."""
    mult = (-1.0) ** np.arange(16)
    factors = 2.0 ** (-np.arange(16))
    return (
        np.sign(amps)
        * 1.5
        * ((predict(weights, abs(amps)[..., None] * factors) - predict(weights, 0.0)) @ mult)
    )


def adc(i, quantize):
    if not quantize:
        return i
    phase = np.array(inverse_clarke(i.real, i.imag))
    codes = np.rint(phase * (2048 / 6))
    if min(codes) < -2048 or max(codes) > 2047:
        raise ValueError("ADC clipped")
    return complex(*clarke(*(codes * (6 / 2048)))[:2])


def drive(
    weights,
    feedback,
    compensate,
    hot=False,
    ticks=N + WARM,
    observer=(2.0, 0.0012),
    refresh=False,
    phase_law=False,
    quantize=False,
    delay=False,
    align=False,
    late=False,
):
    """Independent back-EMF observer. Only the plant and encoder control know true angle."""
    if not 2 <= ticks <= N + 2 * WARM or (compensate and weights is None):
        raise ValueError("invalid clock or network")
    r0, ell = observer
    motor = replace(MOTOR, stator_resistance_ohm=2.204) if hot else MOTOR
    case = Case(motor.stator_resistance_ohm, 0.0012, 20.0, T, 1, 0)
    w = case.w
    x = np.zeros(2)
    theta = 0.0
    speed = base = math.tau * 20
    a = math.exp(-T / 0.0025)
    lowpass = math.exp(-T * math.tau * 50)
    state = CurrentPIState()
    filtered = 0j
    emf = (
        1j
        * base
        * MOTOR.flux_linkage_wb
        * cmath.exp(-0.5j * base * T)
        * (1 - a)
        / (1 - a * cmath.exp(-1j * base * T))
    )
    rows = []
    previous = last = 1j * base * MOTOR.flux_linkage_wb * cmath.exp(-0.5j * base * T)
    peak = err = 0.0
    for k in range(ticks):
        if refresh and k == WARM * (1 + late):
            # A prior 1000-sample DFT updates only the independent observer once.
            prefix = np.array(rows[-WARM:])
            fit = identify(prefix[:, 27], prefix[:, 7], prefix[:, 19])["zoh"]
            if fit is None or not (0.5 < fit[0] < 4 and 0.0006 < fit[1] < 0.0024):
                raise ValueError("observer refresh outside declared guard")
            r0, ell = fit
        t = k * T
        rotor = w * t
        stationary = adc(complex(*inverse_park(*x, rotor)), quantize)
        angle = theta if feedback else rotor
        est = stationary * cmath.exp(-1j * angle)
        filtered = lowpass * filtered + (1 - lowpass) * est
        # Nominal fundamental advance for the voltage feedforward only.
        H0 = (1 - a) / (1 - a * cmath.exp(-1j * speed * T))
        lead = cmath.exp(1j * speed * T)
        ff = emf * lead / H0
        loc = ff * cmath.exp(-1j * angle)
        result = current_control_step(
            PI,
            state,
            reference_d_a=0.0,
            reference_q_a=0.02,
            measured_d_a=filtered.real,
            measured_q_a=filtered.imag,
            period_s=T,
            feedforward_d_v=loc.real,
            feedforward_q_v=loc.imag,
        )
        state = result.next_state
        u = complex(result.vd_v + 5 * math.sin(math.tau * FH * t + 0.31), result.vq_v)
        alpha = u * cmath.exp(1j * angle)
        phase = np.array(inverse_clarke(stationary.real, stationary.imag))
        dv = np.zeros(3)
        if compensate:
            if max(abs(phase)) > 5.0:
                raise ValueError("outside synthetic FFNN support")
            dv = (
                recover(weights, phase)
                if phase_law
                else np.sign(phase) * (predict(weights, abs(phase)) - predict(weights, 0.0))
            )
        command = alpha + complex(*clarke(*dv)[:2])
        ua, ub, _ = average_svpwm(command.real, command.imag, CTRL.vdc_v)
        clipped = result.voltage_limited or abs(command - complex(ua, ub)) > 1e-10
        fraction = 0.2 if delay else 0.0
        scheduled = fraction * last + (1 - fraction) * alpha
        held = scheduled * cmath.exp(-1j * angle)
        spans = (
            [(1.0, complex(ua, ub))]
            if not delay
            else [(fraction, previous), (1 - fraction, complex(ua, ub))]
        )
        elapsed = 0.0
        end = x.copy()
        exact = complex(*end)
        parts = []
        applied = 0j
        for span, voltage in spans:
            sub = replace(case, ts=T * span)
            g, b, f = sub.substep()
            actual_angle = w * (t + elapsed)
            vd, vq, _ = inverter_voltage(
                t + elapsed,
                [*end, actual_angle / 4],
                voltage.real,
                voltage.imag,
                motor,
                CTRL,
                THERM,
                INV,
            )
            uv = complex(vd, vq) * cmath.exp(1j * actual_angle)
            parts.append(uv)
            applied += uv * span
            end = advance_electrical(sub, motor, end, t + elapsed, uv.real, uv.imag, 4)
            exact = g * exact + (b * complex(vd, vq) - f * 1j * w * motor.flux_linkage_wb) / 0.0012
            elapsed += span * T
            err = max(err, abs(complex(*end) - exact))
            peak = max(peak, abs(complex(*end)))
        previous, last = complex(ua, ub), alpha
        measured_next = adc(complex(*end) * cmath.exp(1j * w * (t + T)), quantize)
        projected = measured_next * cmath.exp(-1j * angle)
        rows.append(
            [
                t,
                rotor,
                angle,
                speed,
                cmath.phase(cmath.exp(1j * (angle - rotor))),
                *x,
                est.real,
                est.imag,
                u.real,
                u.imag,
                ua,
                ub,
                applied.real,
                applied.imag,
                *end,
                exact.real,
                exact.imag,
                projected.real,
                emf.real,
                emf.imag,
                *(dv * T / CTRL.vdc_v),
                int(clipped),
                t + fraction * T,
                held.real,
                held.imag,
                parts[0].real,
                parts[0].imag,
                parts[-1].real,
                parts[-1].imag,
            ]
        )
        # Available only after the new current sample. No true angle or terminal voltage input.
        e = (
            scheduled
            - r0 * (stationary + measured_next) / 2
            - ell * (measured_next - stationary) / T
        )
        emf = a * emf + (1 - a) * e
        # Remove the half-step and discrete IIR phase in the optional PLL experiment.
        obs = emf * cmath.exp(0.5j * speed * T) / H0 if align else emf
        phase_error = cmath.phase(-1j * obs * cmath.exp(-1j * (theta + speed * T)))
        speed += T * 75**2 * phase_error
        theta += T * (speed + 150 * phase_error)
        x = end
    z = np.array(rows)
    return z, dict(
        encoder=not feedback,
        compensated=compensate,
        hot=hot,
        observer_R_L=list(observer),
        refresh=refresh,
        phase_aligned=align,
        refresh_tick=WARM * (1 + late) if refresh else None,
        post_R_L=[r0, ell],
        peak_a=peak,
        native_error_a=err,
        peak_phase_error_rad=float(max(abs(z[-N:, 4]))),
        mean_phase_error_rad=float(np.mean(z[-N:, 4])),
        limited=int(z[:, 25].sum()),
        adc=quantize,
        delay_s=20e-6 if delay else 0.0,
        phase_law=phase_law,
        late_peak_rad=float(max(abs(z[min(ticks - 1, 2 * WARM) :, 4]))),
        late_rms_rad=float(np.sqrt(np.mean(z[min(ticks - 1, 2 * WARM) :, 4] ** 2))),
        max_abs_dt_s=float(np.max(abs(z[:, 22:25]))),
    )


def identify(voltage, current, projected=None):
    n = len(current)
    k = FH * n // FS
    if len(voltage) != n or not 1 <= k < n // 2:
        raise ValueError("incomplete bin")
    wave = np.exp((-2j * math.pi * k / n) * np.arange(n))
    u, i = np.array([voltage, current]) @ wave / n
    if abs(i) < 1e-6:
        raise ValueError("unexcited current bin")
    independent = np.fft.rfft(np.array([voltage, current]))[:, k] / n

    def decode(z):
        return [float(z.real), float(z.imag / (math.tau * FH))]

    printed = None
    if min(abs(u.real), abs(i.real)) > 1e-12:
        p = math.atan(-u.imag / u.real) - math.atan(-i.imag / i.real)
        printed = decode(abs(u / i) * cmath.exp(1j * p))
    z = u / i
    held = None
    if projected is not None and abs(z.imag) > 1e-8:
        ratio = (np.asarray(projected) @ wave / n) / i
        b = ratio.imag / z.imag
        a = ratio.real - b * z.real
        if 0 < a < 1 and b > 0:
            r = (1 - a) / b
            held = [float(r), float(-r * T / math.log(a))]
    return dict(
        n=n,
        bin=k,
        cycles=n * FH / FS,
        physical=decode(z),
        positive_sine=decode(z.conjugate()),
        one_arg=printed,
        atan2=decode(abs(z) * cmath.exp(1j * (cmath.phase(u) - cmath.phase(i)))),
        zoh=held,
        fft_max_error=float(max(abs(independent - [u, i]))),
        negative_bin=[u.real, u.imag, i.real, i.imag],
    )


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    src = reviewed(TEXT, f"Xiang {DOI}, §§3–5 Eqs17–25", SHA)
    weights, train_rows, network = train()
    amps = np.array(train_rows[20:])[:, 2]
    target = (CTRL.vdc_v * INV.deadtime_s * FS + INV.device_drop_v) * np.tanh(
        amps / INV.sign_smoothing_a
    )
    odd = predict(weights, amps) - predict(weights, 0.0)
    solved = recover(weights, amps)
    network.update(
        odd_direct_max_v=float(max(abs(odd - target))),
        recovered_phase_max_v=float(max(abs(solved - target))),
    )
    streams = {
        "network": archive_stream(
            root,
            "network",
            "duty_index enabled current_a requested_v target_v prediction_v",
            train_rows,
            "Positive static equilibria. enabled=1 marks holdout. Index is not time.",
        ),
        "transfer": archive_stream(
            root,
            "transfer",
            "duty_index current_a phase_v direct_v recovered_v",
            np.c_[np.arange(len(amps)), amps, target, odd, solved].tolist(),
            "Synthetic phase transfer on disjoint holdout. Reference from native drop law.",
        ),
    }
    cases = {}
    for name, feedback, comp, hot, update, phase, adc_on, delay in (
        ("encoder", False, False, False, False, False, False, False),
        ("observer", True, False, False, False, False, False, False),
        ("observer_net", True, True, False, False, False, False, False),
        ("recovered", True, True, False, False, True, False, False),
        ("hot", True, True, True, False, True, False, False),
        ("updated", True, True, True, True, True, False, False),
        ("adc", True, True, True, True, True, True, False),
        ("timed", True, True, True, True, True, True, True),
        ("aligned", True, True, True, True, True, True, True),
        ("settled", True, True, True, True, True, True, True),
    ):
        z, case = drive(
            weights,
            feedback,
            comp,
            hot,
            refresh=update,
            phase_law=phase,
            quantize=adc_on,
            delay=delay,
            align=name in ("aligned", "settled"),
            late=name == "settled",
            ticks=N + (2 if name == "settled" else 1) * WARM,
        )
        streams[name] = archive_stream(
            root,
            name,
            COLUMNS,
            z.tolist(),
            "Start ADC and pre-limit voltage. At latch the new command applies. Terminal is "
            "the dwell mean, next current projected onto estimated starting d axis. "
            "exact is from cascaded stationary holds. Controller uses only sampled current.",
        )
        v = z[-N:]
        terminal = ((v[:, 13] + 1j * v[:, 14]) * np.exp(-1j * v[:, 2])).real
        case["base"] = identify(v[:, 9], v[:, 7], v[:, 19])
        case["scheduled"] = identify(v[:, 27], v[:, 7], v[:, 19])
        case["terminal"] = identify(terminal, v[:, 7], v[:, 19])
        case["eq6"] = identify(v[:, 9] + v[:, 3] * MOTOR.q_inductance_h * v[:, 8], v[:, 7])
        case["prefix"] = identify(z[:WARM, 27], z[:WARM, 7], z[:WARM, 19])
        if name == "settled":
            window = z[WARM : 2 * WARM]
            case["second"] = identify(window[:, 27], window[:, 7], window[:, 19])
        cases[name] = case
        if name == "observer_net":
            runs = calibration(root, src, weights, train_rows, z)
    run = runs["phase"]
    checks = dict(
        generated=run["max_error_v"] < 1e-12
        and run["max_error_s"] < 1e-16
        and run["closed_loop_max_s"] < 1e-16,
        fft=all(m["base"]["fft_max_error"] < 1e-9 for m in cases.values()),
        observer=all(
            v["limited"] == 0
            and v["native_error_a"] < 1e-6
            and v["peak_phase_error_rad"] < 0.5
            and v["max_abs_dt_s"] < T
            and v["peak_a"] < 5
            for v in cases.values()
        ),
        closed_update=cases["updated"]["post_R_L"] == cases["hot"]["prefix"]["zoh"]
        and cases["updated"]["post_R_L"] != cases["hot"]["post_R_L"],
        phase_test=cases["timed"]["late_rms_rad"] > 0.2 and cases["aligned"]["late_rms_rad"] < 0.05,
        late_test=cases["settled"]["post_R_L"] == cases["settled"]["second"]["zoh"],
        terminal_hold=abs(cases["encoder"]["terminal"]["zoh"][0] - 2.0) < 1e-6,
        transfer_gap=network["holdout_max_v"] < 0.05
        and network["odd_direct_max_v"] > 0.1
        and network["recovered_phase_max_v"] < 0.03,
        shifted=abs(
            cases["timed"]["base"]["physical"][1] - cases["timed"]["scheduled"]["physical"][1]
        )
        > 1e-6,
    )
    return publish(
        root,
        __file__,
        DOI,
        runs,
        streams,
        dict(
            motor=asdict(MOTOR),
            hot_R_ohm=2.204,
            bus_v=CTRL.vdc_v,
            pi=asdict(PI),
            fs_hz=FS,
            inverter=asdict(INV),
            injection_hz=FH,
            amplitude_v=5.0,
            phase_rad=0.31,
            warm=WARM,
            n=N,
            rpm=300,
            rk4_parts=4,
            network=network,
            cases=cases,
            columns="R,L in ohm,H. physical uses Eq11 and Eq8. positive_sine uses Eq13 and atan2. "
            "one_arg uses Eq13 and Eq14. zoh separate stationary-hold inverse, approximate for "
            "mixed holds. eq6 adds signed coupling. scheduled weights references by dwell.",
            clocks="20k after 1000 startup ticks. PLL gains 150, 5625, lag 2.5 ms. Initial "
            "phase 0, known speed start 20 Hz electrical. LPF 50 Hz, q*=.02 A. Feedback "
            "from measured alpha-beta. ADC 12 bit ±6 A nearest. Timed case 20 us latch delay, "
            "preload previous midpoint EMF. Prefix update or second 1000 ticks for settled. "
            "Late from tick 2000. PLL phase option divides by H0*exp(-j*speed*T/2).",
            synthetic="Odd extension after zero subtraction. FFNN train .01–5 A, test .02–4.7 A. "
            "Recovered phase law by 16-term dyadic sum. Extrapolation below training range.",
        ),
        [
            "No original weights, raw currents, ADC timing or SMO gains. No author metric claim.",
            "Phase law assumes identical odd errors for each leg. Independent observer needs "
            "initial speed and flux. Fixed speed is prescribed, no mechanical estimator test.",
            "Earlier DFT-only and Table 2 findings are outside this feedback benchmark.",
        ],
        checks,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    raise SystemExit(run(parser.parse_args().output))
