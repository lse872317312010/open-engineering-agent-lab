"""Zhao indexed-source observer algebra, encoder epoch and detector gate.

No author gain inference, source waveform recovery or closed-loop replay.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from oeal.transforms import park

ROOT = Path(__file__).resolve().parents[1]
SOURCE = {
    "doi": "10.3390/machines14091041",
    "url": "https://www.mdpi.com/2075-1702/14/9/1041",
    "edition": "publisher indexed VOR HTML, CC BY; exact PDF not read in this gate",
    "references": ["Eq2/3", "Eq4-10", "Section4.1", "Table2", "Section4.2/Table3"],
    "derived_typed_equations": {
        "Eq2": "e = omega_e * psi * (-sin(theta), cos(theta))",
        "Eq7": "delta = norm(error_i)-sigma*kappa; kappa=Kp*delta+Ki*integral(delta)",
        "Eq9": "lag = atan(L*omega_e/(R+kappa/a)); rotate e_hat by +lag",
        "Eq10": "phase_error = -Park(e_hat, theta_hat).d/(norm(e_hat)+epsilon_E)",
    },
    "p": 5,
    "Rs_ohm": .128,
    "Ls_H": .000153,
    "flux_Wb": .0166,
    "sample_s": .0001,
    "epsilon_E_V": .1,
    "encoder_bits": 13,
    "encoder_delay_samples": 1,
    "speed_range_rpm": [600, 1500],
    "acceleration_rpm_per_s": 1000,
    "deceleration_rpm_per_s": -650,
    "steady_speed_rpm": 1000,
    "steady_reported_error_rms_deg": [3.61, 2.14, 1.10],
    "steady_reported_error_pp_deg": [10.86, 7.82, 4.73],
    "asmo_gains_available": False,
    "pll_gains_available": False,
    "observer_discrete_epoch_available": False,
    "raw_encoder_observer_records_available": False,
}
PINS = {
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "benchmarks/frontier_zhao_voltage.py": (
        "d3267f6dc25474feb779db51a94fd05e444cb4bc428c1c25afacd11ecb2bbf66"
    ),
    "benchmarks/zhao_hold_source_display.py": (
        "71ce48db02f1f264b198f2c3b097784bfe66a7faf3494467b9c11fbd0f1f8930"
    ),
}
P, TS = SOURCE["p"], SOURCE["sample_s"]
R, L = SOURCE["Rs_ohm"], SOURCE["Ls_H"]
PSI, EPS = SOURCE["flux_Wb"], SOURCE["epsilon_E_V"]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def verify():
    for rel, digest in PINS.items():
        p = ROOT / rel
        if p.resolve() != p or sha(p.read_bytes()) != digest:
            raise ValueError("reviewed Zhao dependency differs")
    if Path(park.__code__.co_filename).resolve() != ROOT / "src/oeal/transforms.py":
        raise ValueError("unexpected transform origin")


def wrap(x):
    if not math.isfinite(x):
        raise ValueError("nonfinite angle")
    y = math.remainder(x, math.tau)
    return math.pi if y == -math.pi else y


def angle_increment(rpm_end, ramp, dt):
    """End-speed minus ramp*dt/2 mean speed over a prior interval."""
    if not all(math.isfinite(v) for v in (rpm_end, ramp, dt)) or dt <= 0:
        raise ValueError("invalid encoder timing")
    return P * math.tau / 60 * (rpm_end - ramp * dt / 2) * dt


def encoder_ramp(start, end, slope):
    duration = (end - start) / slope
    if duration <= 0:
        raise ValueError("incompatible ramp")
    n = math.floor(duration / TS)
    rem = duration - n * TS
    a = P * math.tau / 60
    previous_truth = 0.0
    reference_error = wrap_error = 0.0
    offsets = []
    for k in range(1, n + 1):
        t = k * TS
        truth = a * (start * t + .5 * slope * t * t)
        exact = angle_increment(start + slope * t, slope, TS)
        reference_error = max(reference_error, abs(truth - previous_truth - exact))
        wrap_error = max(wrap_error, abs(wrap(wrap(truth) - wrap(previous_truth)) - exact))
        previous_truth = truth
        offsets.append(math.degrees(exact))
    return dict(start_rpm=start, end_rpm=end, slope_rpm_per_s=slope,
                duration_s=duration, complete_intervals=n,
                terminal_partial_interval_s=rem,
                stale_sample_bias_deg=[min(offsets), max(offsets)],
                bias_span_deg=max(offsets)-min(offsets),
                end_speed_instantaneous_full_sample_bias_deg=math.degrees(
                    angle_increment(end, slope, TS)),
                instantaneous_end_speed_approximation_error_deg=abs(
                    math.degrees(angle_increment(end, 0, TS)-angle_increment(end, slope, TS))),
                independent_integral_error_rad=reference_error,
                wrapped_difference_error_rad=wrap_error)


def phase_detector(speed, theta, delta):
    if not all(math.isfinite(v) for v in (speed, theta, delta)):
        raise ValueError("nonfinite phase detector input")
    w = speed * P * math.tau / 60
    ea, eb = -w * PSI * math.sin(theta), w * PSI * math.cos(theta)
    ed, _ = park(ea, eb, theta + delta)
    return -ed / (math.hypot(ea, eb) + EPS)


def detector_cases():
    rows = []
    for speed in (600, 1000, 1500, -600, 0):
        w = speed * P * math.tau / 60
        e = abs(w) * PSI
        scale = w * PSI / (e + EPS)
        max_parity = max(abs(phase_detector(speed, theta, delta) + scale*math.sin(delta))
                         for theta in (-math.pi, -.7, 0., .4, math.pi)
                         for delta in (-math.pi, -.4, -1e-5, 0., 1e-5, .4, math.pi))
        h = 1e-5
        slope0 = (phase_detector(speed,.4,h)-phase_detector(speed,.4,-h))/(2*h)
        slope_pi = (phase_detector(speed,.4,math.pi+h)
                    - phase_detector(speed,.4,math.pi-h))/(2*h)
        rows.append(dict(speed_rpm=speed, back_emf_V=e, signed_detector_scale=scale,
                         slope_true_angle=-scale, slope_antipodal=scale,
                         fd_slope_error=max(abs(slope0+scale), abs(slope_pi-scale)),
                         native_park_reference_max=max_parity,
                         conditional_positive_PI_linearization=(
                             "true-angle restoring, antipodal nonrestoring" if speed>0 else
                             "true-angle nonrestoring, antipodal restoring" if speed<0 else
                             "no phase excitation"),
                         source_speed_domain=(600<=speed<=1500)))
    return rows


def normalized_gain(alpha, q, previous):
    """Implicit Eq7 vs stale algebraic solve, frozen norm and integral only."""
    if not all(math.isfinite(x) for x in (alpha,q,previous)) or alpha < 0:
        raise ValueError("invalid normalized gain probe")
    implicit = (alpha + q) / (1 + alpha)
    stale = alpha + q - alpha*previous
    return implicit, stale


def gain_cases():
    rows = []
    for alpha in (.25,.99,1.,1.01,2.):
        q = .4  # hypothetical dimensionless integral offset, not author state
        implicit, _ = normalized_gain(alpha,q,0.)
        value = 0.
        error = 0.
        for j in range(1,11):
            _, value = normalized_gain(alpha,q,value)
            closed = implicit + (-alpha)**j*(0.-implicit)
            error = max(error,abs(value-closed))
        rows.append(dict(alpha_sigma_Kp=alpha, q_normalized_integral=q,
                         implicit_normalized_gain=implicit,
                         exact_equation_residual=abs(implicit-(alpha+q-alpha*implicit)),
                         stale_iteration10_gain=value, stale_iteration10_error=abs(value-implicit),
                         iteration_closed_form_max_error=error,
                         frozen_algebra_iteration_contracts=alpha<1))
    return rows


def lag_cases():
    rows = []
    for speed in (600,1000,1500):
        w = speed*P*math.tau/60
        for g_over_R in (.1,1.,10.):
            g = R*g_over_R
            z = complex(R+g,w*L)
            phi = math.atan2(w*L,R+g)
            response = g/z
            # Independent dot rotation, not dynamics of adaptive gain/PLL.
            c,s = math.cos(phi),math.sin(phi)
            corrected = complex(response.real*c-response.imag*s,
                                response.real*s+response.imag*c)
            rows.append(dict(speed_rpm=speed, hypothetical_kappa_over_a_over_R=g_over_R,
                             gainless_limit_lag_deg=math.degrees(math.atan2(w*L,R)),
                             lag_deg=math.degrees(phi),
                             compensated_amplitude_ratio=abs(response),
                             corrected_imaginary_residual=abs(corrected.imag),
                             corrected_real_amplitude_error=abs(corrected.real-g/abs(z))))
    return rows


def run():
    verify()
    encoder = [dict(speed_rpm=n, stale_sample_bias_deg=math.degrees(
        angle_increment(n,0.,TS))) for n in (600,1000,1500)]
    ramps = [encoder_ramp(600,1500,1000),encoder_ramp(1500,600,-650)]
    bias = encoder[1]["stale_sample_bias_deg"]
    comparisons = [
        dict(scheme=s, reported_corrected_rms_deg=r, reported_corrected_pp_deg=pp,
             hypothetical_stale_rms_interval_deg=[max(0.,abs(abs(bias)-r)-.005),
                                                 abs(bias)+r+.005],
             rms_bound_and_pp_invariance_require_no_wrap_jump=True)
        for s,r,pp in zip(("A","B","E"),SOURCE["steady_reported_error_rms_deg"],
                          SOURCE["steady_reported_error_pp_deg"],strict=True)]
    return dict(schema="oeal.zhao.observer-epoch/1",doi=SOURCE["doi"],
                source_transcription_sha256=sha(canonical(SOURCE)), source=SOURCE,
                runner_sha256=sha(Path(__file__).read_bytes()), dependencies=PINS,
                fixed_speed_encoder=encoder,ramps=ramps,
                ideal_encoder_electrical_lsb_deg=P*360/(2**SOURCE["encoder_bits"]),
                ideal_nearest_quantization_half_lsb_deg=P*180/(2**SOURCE["encoder_bits"]),
                steady_rms_conditional_bias_comparison=comparisons,
                detector=detector_cases(),normalized_gain=gain_cases(),frozen_linear_lag=lag_cases(),
                source_pdf_binary_verified=False, actual_asmo_pll_verified=False,
                native_physical_closed_loop=False, original_numerical_acceptance=False,
                independent_hardware_acceptance=False,
                scope=("Source positive-speed encoder timing algebra and native Park "
                       "phase detector; negative/zero speed hypothetical. Frozen norm/integral and "
                       "hypothetical "
                       "dimensionless gain/lag probes are not adaptive recursion or fitted gains. "
                       "No raw source records, full ASMO/PLL, controller or hardware claim."))


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.parse_args(argv)
    print(canonical(run()).decode(),end="")


if __name__ == "__main__":
    main()
