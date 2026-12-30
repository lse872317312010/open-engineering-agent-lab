"""Zmood/Holmes Table II: conditional switched three-wire RL fixture, not hardware."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks.classic_paper_components import load
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.foc import average_svpwm
from oeal.multiphysics import rk4
from oeal.transforms import clarke, inverse_clarke

SOURCE_SHA = "b3bd83b4040d0365fec30c6e0639ee3ff6f18f476f517ad80fe70dc6a874221d"
R, L, VDC, T = 0.5, 0.007, 580.0, 0.0002
W0 = 2 * math.pi * 50


def simulate(mode, kp, delay, frequency=50.0, switched=True, amplitude=6.0):
    """Balanced isolated-neutral load; centered PWM and start-of-period ADC hypotheses."""
    model = load("zmood")
    z = [dict(z1=0.0, z2=0.0) for _ in range(2)]
    oracle_z = [0j, 0j]
    params = CurrentPIParameters(kp, 100 * kp, kp, 100 * kp, VDC / math.sqrt(3), 100.0, 1 / T)
    pi, x, abc = CurrentPIState(), np.zeros(2), np.zeros(3)
    pending = (0.0, 0.0)
    t_history, a_history, weights, sample_history = [], [], [], []
    max_plant_error = max_control_error = max_neutral = max_dwell_error = 0.0
    count = clip_count = 0
    duration = 0.20
    for k in range(round(duration / T)):
        t = k * T
        theta = 2 * math.pi * frequency * t
        ref = np.array([amplitude * math.sin(theta), -amplitude * math.cos(theta)])
        e = ref - x
        if mode == "pi":
            out = current_control_step(
                params,
                pi,
                reference_d_a=ref[0],
                reference_q_a=ref[1],
                measured_d_a=x[0],
                measured_q_a=x[1],
                period_s=T,
            )
            cmd = (out.vd_v, out.vq_v)
            clip_count += int(out.voltage_limited)
            pi = out.next_state
        elif mode == "pr":
            outputs = []
            for axis in range(2):
                # Reuse the verified 50us held-error compiled component four times.
                # Old-state voltage at the first substep is scaled from 20 V/A,
                # preserving Table I's *conditional* Ki/Kp=100/s.
                for sub in range(4):
                    result = model.step({"e": float(e[axis])}, z[axis])
                    if sub == 0:
                        outputs.append(result["outputs"]["voltage"] * kp / 20)
                        oracle_voltage = kp * e[axis] + 200 * kp / W0 * oracle_z[axis].imag
                        if abs(outputs[-1] - oracle_voltage) > 1e-8:
                            raise AssertionError("compiled old-state voltage mismatch")
                    z[axis] = result["state"]
                exact = e[axis] + (oracle_z[axis] - e[axis]) * np.exp(-1j * W0 * T)
                max_control_error = max(
                    max_control_error, abs(complex(z[axis]["z1"], z[axis]["z2"]) - exact)
                )
                oracle_z[axis] = exact
            cmd = tuple(outputs)
            clip_count += int(math.hypot(*cmd) > VDC / math.sqrt(3))
        else:
            raise ValueError("unknown controller")
        applied = pending if delay else cmd
        pending = cmd
        alpha, beta, duties = average_svpwm(*applied, VDC)
        if k * T >= duration - 0.04 - 1e-10:
            sample_history.append([t, float(x[0]), float(ref[0])])
        if switched:
            edges = sorted(
                set([0.0, 1.0, *((1 - d) / 2 for d in duties), *((1 + d) / 2 for d in duties)])
            )
            segments = []
            for a, b in zip(edges, edges[1:], strict=False):
                mid = (a + b) / 2
                poles = VDC * np.asarray([float((1 - d) / 2 < mid < (1 + d) / 2) for d in duties])
                phase_v = poles - np.mean(poles)
                vab = np.asarray(clarke(*phase_v)[:2])
                segments.append((a, b, vab, phase_v))
        else:
            segments = [
                (0.0, 1.0, np.asarray([alpha, beta]), np.asarray(inverse_clarke(alpha, beta)))
            ]
        mean_voltage = sum((b - a) * v for a, b, v, _ in segments)
        max_dwell_error = max(max_dwell_error, float(np.max(np.abs(mean_voltage - [alpha, beta]))))
        for a, b, vab, phase_v in segments:
            # At most 20us per RK4 step; exact switch times are split first.
            n = max(1, math.ceil((b - a) * T / 20e-6))
            dt = (b - a) * T / n
            if dt <= 1e-16:
                continue
            for j in range(n):
                tm = t + a * T + j * dt
                if tm >= duration - 0.04 - 1e-10:
                    t_history.append(tm)
                    a_history.append(float(x[0]))
                    weights.append(dt)
                x = rk4(lambda _, i, v=vab: (v - R * i) / L, tm, x, dt)
                # Independent three-phase physical recurrence, no Clarke in plant.
                decay = math.exp(-R * dt / L)
                abc = decay * abc + (-math.expm1(-R * dt / L) / R) * phase_v
                max_plant_error = max(
                    max_plant_error, float(np.max(np.abs(abc - inverse_clarke(*x))))
                )
                max_neutral = max(max_neutral, abs(float(np.sum(abc))))
                count += 1
    # Nonuniform switch endpoint samples need interval weights for RMS; separately
    # use uniformly sampled 5 kHz records for fundamental phasor comparison.
    data = np.asarray(sample_history)
    ts = data[:, 0]
    basis = np.column_stack(
        [
            np.sin(2 * math.pi * frequency * ts),
            np.cos(2 * math.pi * frequency * ts),
            np.ones(len(ts)),
        ]
    )
    coeff = np.linalg.lstsq(basis, data[:, 1], rcond=None)[0]
    phasor = complex(coeff[0], coeff[1])
    lag_s = -math.atan2(phasor.imag, phasor.real) / (2 * math.pi * frequency)
    fundamental_error = abs(phasor - amplitude)
    # Peak-to-peak residual about the *fitted* fundamental, not measured ripple.
    ts2, ys = np.asarray(t_history), np.asarray(a_history)
    residual = ys - (
        coeff[0] * np.sin(2 * math.pi * frequency * ts2)
        + coeff[1] * np.cos(2 * math.pi * frequency * ts2)
        + coeff[2]
    )
    return dict(
        mode=mode,
        kp_v_per_a=kp,
        conditional_ki_v_per_as=100 * kp,
        delay_samples=delay,
        frequency_hz=frequency,
        switched=switched,
        amplitude_a=amplitude,
        rk4_steps=count,
        controller_ticks=round(duration / T),
        clipped_ticks=clip_count,
        phase_a_fundamental_amplitude_a=abs(phasor),
        phase_a_fundamental_lag_s=lag_s,
        fundamental_error_a=fundamental_error,
        residual_peak_to_peak_a=float(np.ptp(residual)),
        waveform_rms_error_a=float(
            np.sqrt(
                np.average(
                    (ys - amplitude * np.sin(2 * math.pi * frequency * ts2)) ** 2, weights=weights
                )
            )
        ),
        pwm_dwell_mean_error_v=max_dwell_error,
        peak_abs_phase_a=float(np.max(np.abs(ys))),
        native_abc_max_a=max_plant_error,
        pr_oracle_state_max_a=max_control_error,
        neutral_sum_max_a=max_neutral,
    )


def run(source_pdf):
    if hashlib.sha256(Path(source_pdf).read_bytes()).hexdigest() != SOURCE_SHA:
        raise ValueError("wrong source PDF")
    cases = [
        simulate(mode, kp, d) for mode in ("pi", "pr") for kp in (10.0, 20.0, 58.0) for d in (0, 1)
    ]
    cases += [
        simulate("pr", 10.0, 0, 55.0),
        simulate("pr", 10.0, 0, switched=False),
        simulate("pi", 10.0, 0, switched=False),
    ]
    return dict(
        source_sha256=SOURCE_SHA,
        doi="10.1109/TPEL.2003.810852",
        source_condition={
            "table_ii": {
                "r_ohm": R,
                "l_h": L,
                "vdc_v": VDC,
                "frequency_hz": 50,
                "switching_hz": 5000,
            },
            "fig16": "stationary PI RL experimentally nonzero steady-state error; "
            "about 6A peak visual reference; no raw data",
        },
        scope="source-parameter three-phase switched RL conditional comparison; "
        "Fig17 induction motor NOT modeled",
        cases=cases,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", required=True)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    Path(args.out).write_text(json.dumps(run(args.source_pdf), indent=2, sort_keys=True) + "\n")
