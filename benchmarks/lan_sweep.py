"""Lan conditional pulse observations, open-loop sweep and native PI replay. No new profile."""

import argparse
import csv
import math
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from benchmarks import lan_lq_pulse
from benchmarks.paper_replay_evidence import (
    PAPER,
    archive_stream,
    equation,
    publish,
    replay,
    reviewed,
)
from benchmarks.reproduce_hu_fscd import Case, advance_electrical, crossing
from oeal.algorithm_model import compile_model
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.foc import FOCConfig, average_svpwm, simulate_foc
from oeal.foc_io import COLUMNS
from oeal.models import MotorParameters
from oeal.paper_source import read_json

DOI = "10.3390/en18164306"
TEXT = PAPER / "lan_sweep.md"
SHA = "dfc7e806fe26000c19d103fa396d7939d77a7429cb5c770b6f388b7b15b7c0b0"
QTEXT = PAPER / "lan_lq_pulse.md"
QSHA = "0ae78c99b8e4cc229c00b241b474581d5c15aaae1e68a7801af7b065203f23a4"
T, VDC = .0001, 48.
MOTORS = {
    1: MotorParameters(.063, .00013, .00013, .05, 5, .000164),
    2: MotorParameters(.232, .00031, .00031, .05, 4, .000362),
}
# Table 1, §2.3. Placeholder flux has zero effect on the locked electrical response.
LEVELS = {1: ((.8, 1.1), (5.6, 7.8)), 2: ((1.2, 1.8), (8., 9.6))}
LOW = (1, 5, 10, 20, 50, 75, 100, 150, 200, 300, 400, 500)
HIGH = tuple(range(1100, 3001, 100))
FREQ = np.array(LOW + HIGH)
AMP = .002 * np.minimum(1., FREQ/1000.)
PHASE = math.pi * np.arange(len(FREQ))**2 / len(FREQ)
NATIVE_TOL, FRF_RTOL = 2e-7, 2e-6
DELTA_MIN = .01  # synthetic minimum evidence in A, not an ADC specification


def source():
    return reviewed(TEXT, f"Lan {DOI}, journal HTML §§2–4", SHA)


def q_source():
    return reviewed(QTEXT, f"Lan {DOI}, Eq. (3) legacy pulse fixture", QSHA)


def specification(src):
    terms = [
        ("Phase", "tau", "tangent/omega", "s"),
        ("Magnitude", "radj", "(omega**2*ls**2+rs**2)/(omega*delay*gain*"
         "(omega**2*ls*tau+rs))", "V/A"),
        ("Inductance", "ladj", "radj*tau", "V*s/A"),
    ]
    return dict(
        schema="oeal.algorithm-spec/1", id="lan-eq16", source_sha256=SHA, period_s=T,
        assumptions=["One row per frequency, not a controller clock. Forward gain, gamma=1.",
                     "Host unwraps angles and validates the complete low band and signs."],
        inputs=dict(omega="1/s", tangent="1", rs="V/A", ls="V*s/A", delay="s", gain="1"),
        parameters={}, states={}, equations=[equation(src, *term) for term in terms],
        outputs=dict(resistance="radj", inductance="ladj"), updates={},
    )


def gains_spec(src):
    return dict(
        schema="oeal.algorithm-spec/1", id="lan-eq20", source_sha256=SHA, period_s=T,
        assumptions=["Inputs are positive SI values from fixed scenarios and full-grid means."],
        inputs=dict(r="V/A", l0="V*s/A", delay="s", gamma="1"), states={}, parameters={},
        equations=[equation(src, "Gains", "kp", "gamma*l0/delay", "V/A"),
                   equation(src, "Gains", "ki", "r/l0", "1/s"),
                   equation(src, "Gains", "parallel", "kp*ki", "V/(A*s)")],
        outputs=dict(prop="kp", series="ki", integral="parallel"), updates={},
    )


def timed_voltages(index, width):
    if width not in (1, 2):
        raise ValueError("unsupported pulse length")
    ud, uq = LEVELS[index]
    voltage = np.zeros((9600, 2))
    starts = []
    for j, t0 in enumerate((1000, 3000)):
        voltage[t0:t0+2000, 0] = ud[j]
        for offset in (0, 500, 1000):
            start = t0+offset
            starts.append(start)
            voltage[start:start+width, 1] = uq[j]
            voltage[start+2*width:start+3*width, 1] = -uq[j]
    for j, hz in enumerate((200, 100)):
        start = 5000+j*2300
        voltage[start:start+2300, 0] = .9*np.sin(math.tau*hz*T*np.arange(2300))
    return voltage, starts


def pulse_train(index, width):
    motor = MOTORS[index]
    r, inductance = motor.stator_resistance_ohm, motor.d_inductance_h
    case = Case(r, inductance, 0., T, 1, 0)
    voltage, starts = timed_voltages(index, width)
    current = np.zeros((len(voltage)+1, 2))
    exact = np.zeros(2)
    a = math.exp(-r*T/inductance)
    rows, error = [], 0.
    for k, u in enumerate(voltage):
        ab = average_svpwm(*u, VDC)[:2]
        if ab != tuple(u):
            raise ValueError("pulse outside voltage domain")
        current[k+1] = advance_electrical(case, motor, current[k], k*T, *ab, 4)
        exact = a*exact + (1-a)*u/r
        error = max(error, float(np.max(np.abs(current[k+1]-exact))))
        rows.append([k*T, *u, *current[k], *current[k+1], *exact])
    d_currents = [float(np.mean(current[k-200:k, 0])) for k in (3000, 5000)]
    ud, uq = LEVELS[index]
    rhat = (ud[1]-ud[0]) / (d_currents[1]-d_currents[0])
    harmonics = []
    for k, hz in ((5300, 200), (7600, 100)):
        tone = np.exp(-1j * math.tau * hz * T * np.arange(2000))
        harmonics.append(float(abs(current[k:k+2000, 0] @ tone) / 1000))
    j1, j2 = np.square(harmonics)
    radicand = (j2-j1)/(j1*(math.tau*200)**2-j2*(math.tau*100)**2)
    if radicand <= 0:
        raise ValueError("invalid d-axis dual-tone radicand")
    q = current[:, 1]
    peaks = [float(q[k+width]) for k in starts]
    early = [float(q[k+width-1]) for k in starts]
    troughs = [float(q[k+3*width]) for k in starts]
    readings = dict(endpoint=peaks, early_one_tick=early,
                    two_tap=[(a+b)/2 for a, b in zip(peaks, early, strict=True)],
                    peak_to_peak=[a-b for a, b in zip(peaks, troughs, strict=True)])
    cases = []
    for name, values in readings.items():
        item = dict(u1=uq[0], u2=uq[1], h=width*T, i1=sum(values[:3])/3, i2=sum(values[3:])/3)
        cases.append(dict(observer=name, sample=item, readings_a=values))
    return rows, cases, dict(
        motor=index, h_s=width*T, starts_s=[k*T for k in starts], native_max_error_a=error,
        dc_a=d_currents, amplitude_200_100_a=harmonics, R_ohm=rhat, Ld_H=rhat*math.sqrt(radicand),
        max_current_a=float(np.max(np.linalg.norm(current, axis=1))),
        rated_current_a=(7.07, 6.54)[index-1], pulse_cases=cases,
    )


def alternating(index):
    """Independent contrast, deliberately violating the gaps and finite count in Fig. 3."""
    motor = MOTORS[index]
    r, inductance = motor.stator_resistance_ohm, motor.q_inductance_h
    case = Case(r, inductance, 0., 2*T, 1, 0)
    readings, traces = [], []
    for voltage in LEVELS[index][1]:
        x = np.zeros(2)
        rows = []
        for k in range(400):
            u = voltage if k % 2 == 0 else -voltage
            prev = float(x[1])
            x = advance_electrical(case, motor, x, k*2*T, 0., u, 8)
            rows.append([k*2*T, u, prev, float(x[1])])
        readings.append(rows[-2][-1]-rows[-1][-1])
        traces.append(rows)
    u1, u2 = LEVELS[index][1]
    return dict(u1=u1, u2=u2, h=2*T, i1=readings[0], i2=readings[1]), traces


def q_guard(row):
    if not all(math.isfinite(v) for v in row.values()) or min(row["u1"], row["h"]) <= 0:
        raise ValueError("invalid pulse data")
    if row["u2"] <= row["u1"] or row["i2"] - row["i1"] < DELTA_MIN:
        raise ValueError("invalid or unresolved pulse difference")


def measure(root, streams):
    qsrc = q_source()
    spec = read_json(PAPER / "lan_lq_pulse.json")
    negative = lan_lq_pulse.verify(spec, qsrc)
    pulse, valid, rejected = {}, [], []
    for index in MOTORS:
        for width in (1, 2):
            tag = f"motor{index}_{width*100}us"
            rows, cases, pulse[tag] = pulse_train(index, width)
            streams[tag] = archive_stream(
                root, tag, "time_s vd_v vq_v id_a iq_a next_d_a next_q_a exact_d_a exact_q_a",
                rows, "Before and after each 100 us locked-shaft hold. Final two columns are "
                "independent RL endpoints. Input and state are in synchronous dq.",
            )
            if width == 2:
                row, traces = alternating(index)
                cases.append(dict(observer="alternating_steady", sample=row))
                for j, trace in enumerate(traces):
                    name = f"alternate_m{index}_level{j+1}"
                    streams[name] = archive_stream(
                        root, name, "time_s vq_v iq_a next_q_a", trace,
                        "200 us alternating holds without gaps. Independent contrast only.",
                    )
            for case in cases:
                case["motor"] = index
                try:
                    q_guard(case["sample"])
                except ValueError as exc:
                    case["status"] = str(exc)
                    rejected.append([tag, case["observer"]])
                    continue
                case["tick"] = len(valid)
                valid.append(case)
    receipt, cols, raw = replay(root/"q_pulse", QTEXT, qsrc, spec, [v["sample"] for v in valid])
    for case, row in zip(valid, raw, strict=True):
        s = case["sample"]
        estimator = row[cols.index("output.Lq_est")]
        case["Lq_H"] = estimator
        motor = MOTORS[case["motor"]]
        r, lq = motor.stator_resistance_ohm, motor.q_inductance_h
        case["bias_pct"] = (estimator/lq-1)*100
        z = r*s["h"]/lq
        if case["observer"] in ("endpoint", "alternating_steady"):
            den = 2*math.tanh(z/2) if case["observer"] == "alternating_steady" else -math.expm1(-z)
            case["ideal_limit_H"] = lq*z/den
    return dict(receipt=receipt, fixtures=pulse, missing_adc=rejected,
                unguarded_reversed_output_H=negative, guard_min_delta_a=DELTA_MIN)


def frequency_response(motor, kp, parallel, hz):
    """Independent sampled RL and PI. Half-tick old, half-tick new voltage."""
    a = math.exp(-motor.stator_resistance_ohm*T/(2*motor.d_inductance_h))
    b = (1-a) / motor.stator_resistance_ohm
    z = np.exp(1j * math.tau * np.asarray(hz)*T)
    return (kp+parallel*T*z/(z-1)) * b * (1+a/z) / (z-a*a)


def excitation(kind):
    times = T*np.arange(10000)
    if kind == "chirp":
        wave = .001*np.cos(math.tau*(times+3199*times**2/2))
    elif kind == "multisine":
        wave = np.cos(math.tau*np.outer(times, FREQ)+PHASE) @ AMP
    else:
        raise ValueError("unsupported excitation")
    wave -= np.mean(wave)
    return np.concatenate((wave[-1000:], wave))


def sweep(motor, rs, ls, delay, kind="chirp"):
    """Drive the native plant open loop from the disconnected d-axis PI, Fig. 11."""
    refs = excitation(kind)
    kp, parallel = ls/delay, rs/delay
    pi = CurrentPIParameters(kp, parallel, kp, parallel, VDC/math.sqrt(3), 6., 1000.)
    case = Case(motor.stator_resistance_ohm, motor.d_inductance_h, 0., T, 2, 1)
    state, current, prior = CurrentPIState(), np.zeros(2), 0.
    rows = []
    for tick, ref in enumerate(refs):
        t = tick*T
        command = current_control_step(
            pi, state, reference_d_a=ref, reference_q_a=0., measured_d_a=0., measured_q_a=0.,
            period_s=T,
        )
        voltage = command.vd_v
        if command.voltage_limited or command.current_reference_limited:
            raise ValueError("nonlinear open-loop sweep")
        if average_svpwm(voltage, 0., VDC)[:2] != (voltage, 0.):
            raise ValueError("outside modulation range")
        mid = advance_electrical(case, motor, current, t, prior, 0., 4)
        after = advance_electrical(case, motor, mid, t+T/2, voltage, 0., 4)
        rows.append([t, ref, current[0], prior, voltage, state.integral_d_v,
                     command.next_state.integral_d_v, mid[0], after[0]])
        state, prior, current = command.next_state, voltage, after
    bins = np.fft.rfft(np.asarray(rows)[1000:, 1:3], axis=0)[FREQ]
    if np.any(np.abs(bins[:, 0]) < 1e-6):
        raise ValueError("missing probe excitation")
    transfer = bins[:, 1]/bins[:, 0]
    analytic = frequency_response(motor, kp, parallel, FREQ)
    phase = np.unwrap(np.angle(transfer))
    high = len(LOW)
    omega = math.tau*FREQ[high:]
    # Unconstrained intercept, radians vs rad/s. Do not fit degrees against Hz.
    slope = np.linalg.lstsq(np.column_stack((omega, np.ones(len(omega)))),
                            phase[high:], rcond=None)[0][0]
    return rows, transfer, phase, analytic, float(-slope)


def correction_input(hz, rs, ls, delay, mag, phase):
    if hz not in LOW or not all(math.isfinite(x) for x in (rs, ls, delay, mag, phase)):
        raise ValueError("invalid sweep row")
    omega = math.tau * hz
    angle = math.atan2(omega*ls, rs) - phase - math.pi/2 - omega*delay
    if min(rs, ls, delay, mag) <= 0 or not 0 < angle < math.pi/2:
        raise ValueError("unphysical inversion branch")
    return dict(omega=omega, rs=rs, ls=ls, delay=delay, gain=float(mag),
                tangent=math.tan(angle))


def adjust(root, name, src, spec, rs, ls, delay, frf, angles, exact):
    if len(frf) != len(FREQ) or len(angles) != len(FREQ):
        raise ValueError("incomplete sweep")
    seq = [correction_input(hz, rs, ls, delay, abs(frf[j]), angles[j])
           for j, hz in enumerate(LOW)]
    receipt, cols, rows = replay(root/name, TEXT, src, spec, seq)
    values = np.array([[row[cols.index("output."+field)] for field in
                        ("resistance", "inductance")] for row in rows])
    if not np.all(np.isfinite(values)) or not np.all(values > 0):
        raise ValueError("nonphysical point correction")
    # Eq. (9) exact complex inversion vs Eq. (16)'s real-part approximation.
    omega = math.tau*FREQ
    z = (rs+1j*omega*ls)*np.exp(-1j*omega*delay)/(1j*omega*delay*frf)
    exact_rl = np.column_stack((z.real, z.imag/omega))
    ref = []
    for j, s in enumerate(seq):
        w = s["omega"]
        target = (rs*rs+(w*ls)**2)/(w*delay*abs(frf[j]))
        ref.append(np.linalg.solve([[rs, w*w*ls], [-z[j].imag, w*z[j].real]], [target, 0.]))
    with (root/name/"independent.csv").open("x", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(("hz G_real G_imag G_ref_real G_ref_imag phase_rad "
                         "inverse_real inverse_imag eq9_R_ohm eq9_L_H "
                         "eq16_R_ohm eq16_L_H solve_R_ohm solve_L_H").split())
        for j, hz in enumerate(FREQ):
            row = [hz, frf[j].real, frf[j].imag, exact[j].real, exact[j].imag, angles[j],
                   (1/frf[j]).real, (1/frf[j]).imag, *exact_rl[j]]
            writer.writerow(row+([*values[j], *ref[j]] if j < len(LOW) else [""]*4))
    # Eq. (19), same frequencies, no filtering or post-hoc rejection.
    r, inductance = np.mean(values, axis=0)
    return dict(
        receipt=receipt, input_R_ohm=rs, input_L_H=ls, delay_s=delay, R_final_ohm=float(r),
        L_final_H=float(inductance), eq9_complex_mean=exact_rl[:len(LOW)].mean(axis=0).tolist(),
        max_solve_relative_error=float(np.max(np.abs(values/np.array(ref)-1))),
        max_approximation_effect=float(np.max(np.abs(values/exact_rl[:len(LOW)]-1))),
    )


def closed(motor, p, kp, series, parallel):
    """OEAL FOC with a native fractional delay. Pure d excitation keeps the rotor at rest."""
    bw = p["gamma"]/p["delay"]
    if max(abs(kp-p["l0"]*bw), abs(series-p["r"]/p["l0"]), abs(parallel-p["r"]*bw)) > 1e-10:
        raise ValueError("series/parallel PI conversion error")
    nominal = replace(motor, stator_resistance_ohm=p["r"], d_inductance_h=p["l0"],
                      q_inductance_h=p["l0"])
    config = FOCConfig(duration_s=.03, step_time_s=.001, id_reference_a=.1, iq_reference_a=0.,
                       control_period_s=T, integration_step_s=T/8, delay_samples=0, vdc_v=VDC,
                       current_limit_a=6., tracking_rate_per_s=1000., bandwidth_per_s=bw)
    rows = simulate_foc(motor, config, controller_motor=nominal, actuation_delay_s=T/2).samples
    if np.any(rows[:, 12]) or np.any(rows[:, 2:5]):
        raise ValueError("outside stationary linear domain")
    a = math.exp(-motor.stator_resistance_ohm*T/(2*motor.d_inductance_h))
    b = (1-a)/motor.stator_resistance_ohm
    x = prior = integral = max_i = max_u = 0.
    traces = []
    for k, row in enumerate(rows[:-1]):
        error = row[10]-x
        prev = integral
        integral += parallel*T*error
        cmd = kp*error+integral
        x = a*a*x + b*(a*prior+cmd)
        max_i = max(max_i, abs(rows[k+1, 1]-x))
        max_u = max(max_u, abs(row[5]-prior))
        traces.append([row[0], prev, integral, prior, cmd, x, rows[k+1, 1]])
        prior = cmd
    # Exact sampled loop, not the continuous pure-delay model in (21).
    z = np.poly1d([1., 0.])
    poly = z*(z-1)*(z-a*a) + b*(z+a)*(kp*(z-1)+parallel*T*z)
    radius = float(np.max(np.abs(np.roots(poly))))
    if radius >= 1:
        raise ValueError("unstable synthetic discrete loop")
    hz = np.fft.rfftfreq(20000, T)[1:]
    loop = frequency_response(motor, kp, parallel, hz)
    response = loop/(1+loop)
    # The sampled derivative of a unit step is the impulse response (zero initial state).
    impulse = np.diff(rows[10:, 1]/.1, prepend=0.)
    observed = np.fft.rfft(impulse, 20000)[1:]
    return rows, traces, dict(
        gains=p, kp=kp, ki_series=series, ki_parallel=parallel, config=asdict(config),
        radius=radius, max_reference_error_a=float(max_i), max_reference_error_v=float(max_u),
        step_fft_error=float(np.max(np.abs(observed-response))),
        crossover_hz=crossing(hz, loop, 1.)[0], bandwidth_hz=crossing(hz, response, 2**-.5)[0],
        observed_bandwidth_hz=crossing(hz, observed, 2**-.5)[0],
        peak_a=float(rows[:, 1].max()), last_a=float(rows[-1, 1]),
    )


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    src = source()
    spec = specification(src)
    compile_model(spec, src)
    streams = {}
    runs = {"q_pulse": measure(root, streams)}
    targets = [("case1", 1, .063*1.08, .00013*.94), ("case2", 1, .063*.98, .00013*1.04)]
    for index in MOTORS:
        data = runs["q_pulse"]["fixtures"][f"motor{index}_200us"]
        targets.append((f"measured_m{index}", index, data["R_ohm"], data["Ld_H"]))
    gain_rows, labels = [], []
    for name, index, rs, ls in targets:
        motor = MOTORS[index]
        delay = T
        errors = []
        for stage in ("pilot", "calibrated"):
            rows, transfer, angles, analytic, measured = sweep(motor, rs, ls, delay)
            errors.append(float(np.max(np.abs(transfer/analytic-1))))
            key = f"{name}_{stage}"
            streams[key] = archive_stream(
                root, key, "time_s ref_d_a id_a applied_first_v applied_second_v "
                "integral_before_v integral_after_v mid_d_a next_d_a", rows,
                "Open d-loop. 1000 burn-in ticks then 10000 DFT samples. Half-tick delayed "
                "PI voltage. First half old hold, second half new hold.",
            )
            if stage == "pilot":
                delay = measured
        control_rows, other, _, _, other_delay = sweep(motor, rs, ls, delay, "multisine")
        key = name+"_multisine"
        streams[key] = archive_stream(
            root, key, "time_s ref_d_a id_a applied_first_v applied_second_v "
            "integral_before_v integral_after_v mid_d_a next_d_a", control_rows,
            "Coherent multisine contrast with the calibrated chirp at the same 32 DFT bins.",
        )
        report = adjust(root, name, src, spec, rs, ls, delay, transfer, angles, analytic)
        report.update(multisine_delay_s=other_delay,
                      multisine_gain_difference=float(np.max(np.abs(transfer/other-1))))
        report.update(motor=index, repeated_delay_s=measured, max_frf_error=max(errors),
                      reciprocal_delay_s=-measured)
        runs[name] = report
        for stage, r, l0 in (("before", rs, ls),
                             ("after", report["R_final_ohm"], report["L_final_H"])):
            for gamma in ((.35, .5, .65) if stage == "after" else (.5,)):
                gain_rows.append(dict(r=r, l0=l0, delay=delay, gamma=gamma))
                labels.append((f"{name}_{stage}_{int(100*gamma)}", index))
    receipt, cols, raw = replay(root/"gains", TEXT, src, gains_spec(src), gain_rows)
    loops = {}
    for j, (row, p, (label, index)) in enumerate(zip(raw, gain_rows, labels, strict=True)):
        gains = [row[cols.index("output."+field)] for field in ("prop", "series", "integral")]
        rows, reference, metrics = closed(MOTORS[index], p, *gains)
        loops[label] = metrics | {"gain_tick": j, "motor": index}
        streams[label] = archive_stream(
            root, label, " ".join(COLUMNS), rows.tolist(),
            "OEAL simulate_foc sampled d-axis step, holds delayed 50 us. Last row is an "
            "endpoint, with no additional control update. Modulation is never clipped.",
        )
        streams[label+"_exact"] = archive_stream(
            root, label+"_exact", "time_s old_integral_v new_integral_v prior_v issued_v "
            "reference_next_a native_next_a", reference,
            "Independent sampled RL observer with its own command and PI state. Next at k+1.",
        )
    runs["gains"] = dict(receipt=receipt, closed_loops=loops)
    fixtures = runs["q_pulse"]["fixtures"]
    tests = dict(
        native_pulses=all(v["native_max_error_a"] < NATIVE_TOL for v in fixtures.values()),
        unresolved_early=len(runs["q_pulse"]["missing_adc"]) == 2,
        independent_pulse_limits=all(
            abs(c["Lq_H"]-c["ideal_limit_H"]) < 1e-10
            for v in fixtures.values() for c in v["pulse_cases"] if "ideal_limit_H" in c),
        open_loop=all(runs[t[0]]["max_frf_error"] < FRF_RTOL and
                      runs[t[0]]["multisine_gain_difference"] < FRF_RTOL for t in targets),
        phase_and_inversion=all(
            runs[t[0]]["max_solve_relative_error"] < 1e-9 and
            abs(runs[t[0]]["repeated_delay_s"]-runs[t[0]]["delay_s"]) < 1e-10
            and runs[t[0]]["reciprocal_delay_s"] < 0 for t in targets),
        closed=all(r["max_reference_error_a"] < NATIVE_TOL and
                   r["max_reference_error_v"] < NATIVE_TOL and r["step_fft_error"] < FRF_RTOL
                   and r["radius"] < 1 for r in loops.values()),
    )
    settings = dict(
        motors={str(k): asdict(v) for k, v in MOTORS.items()}, T_s=T, vdc_v=VDC,
        synthetic_flux_wb=.05, voltage_levels_dq_v={str(k): v for k, v in LEVELS.items()},
        pulse_plan="d DC 0.1–0.3 and 0.3–0.5 s. Three q pairs per level, 50 ms apart, "
                   "+U/zero/-U each h. ADC boundary, ideal sample or declared alternatives.",
        dc_average_s=.02, d_sines_hz=[200, 100], d_sines_v=.9, tone_duration_s=.23,
        tone_discard_s=.03, half_tick_delay_s=T/2, pilot_delay_s=T, low_hz=LOW, high_hz=HIGH,
        probe_amplitudes_a=AMP.tolist(), probe_phases_rad=PHASE.tolist(), pulse_substeps=4,
        sweep_half_substeps=4, alternating_substeps=8, sweep_integral_initial_v=0.,
        sweep_current_limit_a=6., tracking_rate_per_s=1000., probe_gamma=1.,
        probe="1 s periodic 1–3200 Hz linear chirp, 0.001 A at zero phase, mean removed. "
              "First DFT sample at t=0.1 s after replay of its last 0.1 s. No smoothing.",
        comparison="mean-removed cosine sum on the same 32 bins",
        native_tolerance=NATIVE_TOL, frf_tolerance=FRF_RTOL,
    )
    return publish(root, __file__, DOI, runs, streams, settings, [
        "No raw author samples or exact ADC, peak, inter-pair and filter definitions.",
        "Ideal DC injection can exceed Table 1 current rating. Simulation only, no hardware use.",
        "Probe tones, discretization, half-tick delay, sine amplitude and step are synthetic.",
        "Fig. 11 shows inverse orientation. Forward Eq. (9) is used in Eq. (16).",
        "No reproduction of measured bandwidth or production study admission.",
    ], tests)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    raise SystemExit(run(parser.parse_args().output))
