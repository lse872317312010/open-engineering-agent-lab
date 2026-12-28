"""Liu (2024), doi:10.3390/en17122974, averaged native FOC binding.

See examples/paper/track_e_liu.md for source, units, assumptions and exclusions.
"""

import argparse
import cmath
import hashlib
import json
import math
import struct
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from pathlib import Path

from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.foc import _advance_stationary, average_svpwm, decoupling_voltage
from oeal.model_view import _node, _param
from oeal.models import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.studies import stream
from oeal.transforms import inverse_park

DOI = "10.3390/en17122974"
URL = "https://www.mdpi.com/1996-1073/17/12/2974"
NOM = MotorParameters(1.5, .05, .05, .314, 2, .003, .0009)  # Table 2
ALPHA = 1.5 * NOM.pole_pairs * NOM.flux_linkage_wb / NOM.inertia_kg_m2
BETA = NOM.viscous_friction_nms / NOM.inertia_kg_m2
HZ, VDC, BW = 200_000, 300., math.tau * 500.
DT = 1 / HZ
KP, KI = NOM.d_inductance_h * BW, NOM.stator_resistance_ohm * BW
# A finite no-op reference bound for the native PI. Reject any current clipping.
PI = CurrentPIParameters(KP, KI, KP, KI, VDC / math.sqrt(3), sys.float_info.max, KI/KP)
L, B = 400., (25., 15., 2.3, 1.1)
OBS = {"cta": None, "standard": (100., 0., 300., 0.), "modified": (100., 30., 300., 50.)}
MULTIPLIERS = ((1.5, .9, 2.), (3., 1.1, 6.))
# Tables 4–7, columns are (absolute peak deg, settling s), in OBS order.
TABLES = (
    ((12.13, 1.66), (11.39, 1.08), (9.81, .78)),
    ((6.85, 1.35), (6.44, .88), (5.71, .65)),
    ((7.03, 1.34), (6.60, .87), (5.83, .65)),
    ((3.96, 1.06), (3.72, .69), (3.38, .53)),
)
SIGNALS = {
    "schedule": "time_s load_nm ref_rad ref_rad_s ref_rad_s2",
    "motor": "id_a iq_a speed_rad_s angle_rad rho_rad_s2",
    "cta": "position_error_rad speed_error_rad_s z_rad_s2 iq_ref_a",
    "observer": "speed_hat_rad_s rho_hat_rad_s2",
    "pi": "integral_d_v integral_q_v vd_v vq_v voltage_limited",
    "hold": "alpha_v beta_v",
}
OWNERS = {name: node for node, names in SIGNALS.items() for name in names.split()}
PACK = struct.Struct(f"<{len(OWNERS)}d").pack


def reference(case, tick, literal_period=False):
    """Section 4. Right-continuous analytic reference, with mechanical derivatives."""
    t = tick / HZ
    if case <= 2:
        w = math.tau/5
        theta = math.tau * math.sin(w*t)
        return theta, math.tau*w*math.cos(w*t), -w*w*theta
    spacing = 5*HZ//2 if literal_period else 5*HZ
    theta = speed = accel = 0.
    for n in range(1, tick//spacing+1):
        dt = (tick - n*spacing)/HZ
        a, b = math.exp(-5*dt), math.exp(-6*dt)
        amp = math.tau if n % 2 else -math.tau
        theta += amp*(1 - 6*a + 5*b)
        speed += 30*amp*(a-b)
        accel += 30*amp*(6*b-5*a)
    return theta, speed, accel


def _sign(x):
    return (x > 0) - (x < 0)


def control(state, ref, memory, law, fig2=False):
    """Evaluate Eqs. 5, 8, 11, 12 from the old state. Return iq* and memory rates."""
    if law not in OBS:
        raise ValueError("unknown Liu controller")
    z, h, r = memory
    w = state.mechanical_speed_rad_s
    e, v = ref[0] - state.mechanical_angle_rad, ref[1] - w
    se, sv = _sign(e), _sign(v)
    cta = L**(2/3)*B[0]*se*abs(e)**(1/3) + math.sqrt(L)*B[1]*sv*math.sqrt(abs(v)) + z
    dz = L*(B[2]*se + B[3]*sv)
    iq = (cta + ref[2] + BETA*w - (r if OBS[law] else 0.))/ALPHA
    if law == "cta":
        return iq, (dz, 0., 0.)
    a1, a2, a3, a4 = OBS[law]
    d = w - h
    dh = ALPHA*(iq if fig2 else state.iq_a) - BETA*w + r + a1*_sign(d)*math.sqrt(abs(d)) + a2*d
    return iq, (dz, dh, a3*_sign(d) + a4*d)


def _checks():
    # Independent numerical witnesses, before using the source settings in a run.
    state = PMSMState(1.5, -1., 4., -.5)
    rhs = state_derivative(state, PMSMInput(3., -2., 3.), NOM)
    rhs_err = [float(x) - y for x, y in zip(rhs.as_array(), (7., -72.24, -1315.2, 4.),
                                           strict=True)]
    locked = _advance_stationary(NOM, PMSMState(.75), 3., 0., 0., DT)
    rl_err = locked.id_a - (2 - 1.25*math.exp(-30*DT))
    jump = (state_derivative(state, PMSMInput(3., -2., -3.), NOM).mechanical_speed_rad_s
            - rhs.mechanical_speed_rad_s)
    if not (all(abs(x) < 1e-10 for x in rhs_err) and abs(rl_err) < 1e-13
            and abs(jump-2000.) < 1e-10):
        raise ValueError("Eq. 1 motor reference mismatch")
    args = (PMSMState(0., -3., 5.), (.125, 1., 3.), (-2., 9., 7.), "modified")
    iq, rates = control(*args)
    _, diagram = control(*args, fig2=True)
    delta = diagram[1] - rates[1]
    if not (abs(iq-.23600128709785484) < 1e-12 and
            all(abs(x-y) < 1e-10 for x, y in zip(rates, (480., -1256.5, -500.), strict=True))
            and abs(delta-314*(iq+3)) < 1e-10):
        raise ValueError("Eq. 8/11/12 reference mismatch")
    _, a2, _, a4 = OBS["modified"]
    if not (a4 < 2*a2**2 and abs(2*rates[0]-960.) < 1e-10):
        raise ValueError("source conflict witness changed")
    return dict(rhs_error_SI=rhs_err, rl_error_a=rl_err, load_reversal_rad_s2=jump, iq_cmd_a=iq,
                rates_SI=list(rates), fig2_minus_eq8_dh_rad_s2=delta,
                eq10_a4=a4, eq10_strict_lower_bound=2*a2**2,
                eq13_at_zero_disturbance_error_rate_rad_s3={
                    "substitution": rates[0], "printed": -rates[0]})


def _targets(law, fig2):
    edges = {"ref_rad": ["cta"], "ref_rad_s": ["cta"], "ref_rad_s2": ["cta"],
             "speed_rad_s": ["cta", "pi"], "angle_rad": ["cta", "hold"],
             "iq_a": ["pi"], "id_a": ["pi"], "iq_ref_a": ["pi"],
             "vd_v": ["hold"], "vq_v": ["hold"], "alpha_v": ["motor"],
             "beta_v": ["motor"], "load_nm": ["motor"]}
    if law != "cta":
        edges["speed_rad_s"].append("observer")
        edges["iq_ref_a" if fig2 else "iq_a"].append("observer")
        edges["rho_hat_rad_s2"] = ["cta"]
    return edges


def _run(job):
    case, law, fig2, literal, extended = job
    m_j, m_flux, m_b = MULTIPLIERS[(case-1) % 2]
    motor = replace(NOM, inertia_kg_m2=NOM.inertia_kg_m2*m_j,
                    flux_linkage_wb=NOM.flux_linkage_wb*m_flux,
                    viscous_friction_nms=NOM.viscous_friction_nms*m_b)
    j, b = motor.inertia_kg_m2, motor.viscous_friction_nms
    kt = 1.5 * motor.pole_pairs * motor.flux_linkage_wb
    event, end, before, after = (8*HZ, 10*HZ, 0., 3.) if case <= 2 else (13*HZ, 19*HZ, 3., .5)
    first, stop = (0, end) if extended else (event-20, event+220)
    state, pi, memory = PMSMState(), CurrentPIState(), (0., 0., 0.)
    if not extended:
        # Local event probe only. Equilibrate to the pre-event reference acceleration.
        theta, w, accel = reference(case, first, literal)
        iq = (j*accel + b*w + before)/kt
        state = PMSMState(0., iq, w, theta)
        rho = accel - ALPHA*iq + BETA*w
        memory = (-rho, 0., 0.) if law == "cta" else (0., w, rho)
        pi = CurrentPIState(0., NOM.stator_resistance_ohm*iq +
                            NOM.pole_pairs*w*(motor.flux_linkage_wb-NOM.flux_linkage_wb))
    rows, digest = {}, hashlib.sha256()
    peak, over, recovered = None, None, None
    max_rot = max_i = max_iq_ref = 0.
    sat = high = 0
    band = math.radians(.1)
    for k in range(first, stop):
        load = before if k < event else after
        ref = reference(case, k, literal)
        w, theta = state.mechanical_speed_rad_s, state.mechanical_angle_rad
        e, v = ref[0]-theta, ref[1]-w
        iq, rates = control(state, ref, memory, law, fig2)
        fd, fq = decoupling_voltage(NOM, state)
        cmd = current_control_step(
            PI, pi, reference_d_a=0., reference_q_a=iq, measured_d_a=state.id_a,
            measured_q_a=state.iq_a, period_s=DT, feedforward_d_v=fd, feedforward_q_v=fq,
        )
        angle = motor.pole_pairs * theta
        a, c, _ = average_svpwm(*inverse_park(cmd.vd_v, cmd.vq_v, angle), VDC)
        rot = abs(complex(a, c) - complex(cmd.vd_v, cmd.vq_v)*cmath.exp(1j*angle))
        if cmd.current_reference_limited or not rot < 1e-10:
            raise ValueError(f"current clipping or hold mismatch at {k}")
        max_rot = max(max_rot, rot)
        sat += cmd.voltage_limited
        current = math.hypot(state.id_a, state.iq_a)
        max_i, max_iq_ref = max(max_i, current), max(max_iq_ref, abs(iq))
        high += current > 4.
        rho = (kt/j - ALPHA)*state.iq_a - (b/j - BETA)*w - load/j
        row = (k/HZ, load, *ref, state.id_a, state.iq_a, w, theta, rho, e, v, memory[0], iq,
               memory[1], memory[2], pi.integral_d_v, pi.integral_q_v, cmd.vd_v, cmd.vq_v,
               float(cmd.voltage_limited), a, c)
        digest.update(PACK(*row))
        if not extended or k % 4000 == 0 or -20 <= k-event < 220 or k == stop-1:
            rows[k] = row
        if k >= event:
            if peak is None or abs(e) > peak[0]:
                peak = abs(e), k, row
            if abs(e) > band:
                over, recovered = (k, row), None
            elif over and recovered is None:
                recovered = k, row
        state = _advance_stationary(motor, state, a, c, load, DT)
        memory = tuple(x + DT*dx for x, dx in zip(memory, rates, strict=True))
        pi = cmd.next_state
    for pair in (peak[1:], over, recovered):
        if pair:
            rows[pair[0]] = pair[1]
    trace = stream(OWNERS, [rows[k] for k in sorted(rows)], "solver_samples")
    published_peak, published_settle = TABLES[case-1][list(OBS).index(law)]
    peak_deg = math.degrees(peak[0])
    settle = None
    if extended:
        settle = (recovered[0]-event)/HZ if recovered else (None if over else 0.)
    if not all(math.isfinite(x) for x in (*memory, *state.as_array(), peak_deg)):
        raise ValueError("nonfinite endpoint")
    return dict(
        trace=trace, case=case, controller=law, motor=asdict(motor),
        targets=_targets(law, fig2),
        observer_iq=("bypass (inactive zero estimate columns)" if law == "cta" else
                     "Fig 2 command" if fig2 else "Eq 8 measured"),
        reference=("sine" if case <= 2 else "5 s period" if literal else "5 s edge spacing"),
        load_step_s=event/HZ, start_s=first/HZ, stop_exclusive_s=stop/HZ, ticks=stop-first,
        full_samples_f64le_sha256=digest.hexdigest(), max_rotation_error_v=max_rot,
        peak_current_a=max_i, peak_abs_q_ref_a=max_iq_ref, above_nominal_current_ticks=high,
        voltage_limited_ticks=sat, post_event_peak_deg=peak_deg, peak_time_s=peak[1]/HZ,
        settling_s=settle, published_table=case+3, published_peak_deg=published_peak,
        published_settling_s=published_settle,
        peak_diff_deg=peak_deg-published_peak if extended else None,
        settling_diff_s=settle-published_settle if settle is not None else None,
    )


def probe(*, extended=False):
    """Exercise the four load changes. Extended mode runs all prior history."""
    checks = _checks()
    jobs = [(case, law, fig2, False, extended)
            for case in range(1, 5) for law in OBS
            for fig2 in ([False] if law == "cta" else [False, True])]
    jobs += [(case, "modified", False, True, extended) for case in (3, 4)]
    names = [f"t{case}_{law}" + ("_fig2" if fig2 else "_period5" if literal else "")
             for case, law, fig2, literal, _ in jobs]
    if extended:
        with ProcessPoolExecutor(max_workers=3) as pool:
            runs = dict(zip(names, pool.map(_run, jobs), strict=True))
    else:
        runs = dict(zip(names, map(_run, jobs), strict=True))
    return dict(
        doi=DOI, url=URL,
        title="Disturbance-Observer-Based Second-Order Sliding-Mode Position Control for "
              "Permanent-Magnet Synchronous Motors: A Continuous Twisting Algorithm-Based Approach",
        scope=("Averaged FOC, full history to figure ends" if extended else
               "Averaged FOC, local 1.2 ms windows initialized near each load event"),
        settings=dict(
            nominal_motor=asdict(NOM), L=L, b=list(B),
            observer_a={k: list(v) if v else None for k, v in OBS.items()},
            control_period_s=DT, integration_step_s=DT, paper_switching_hz=10_000,
            bandwidth_hz=500., vdc_v=VDC, kp_v_per_a=KP, ki_v_per_as=KI,
            tracking_rate_per_s=KI/KP, nominal_current_a=4., current_cap="disabled",
            initial="all zero" if extended else "local pre-event balance (see source notes)",
            metrics=("all post-step ticks, absolute peak and first permanent return to ±0.1 deg"
                     if extended else "absolute peak over 220 post-step ticks only"),
            trace="20 ms grid plus event, extrema and settling witnesses" if extended else
                  "all ticks from 100 us before to 1100 us after (exclusive)",
            sample_digest="all ticks in column order, little-endian IEEE 754 binary64",
        ),
        checks=checks, runs=runs, owners=OWNERS,
        nodes=[
            _node("schedule", None, "References and loads", "§4, Figs. 3–6, Eq. 14",
                  "sinusoid or second-order filtered steps", [_param("Ts", DT, "s")], []),
            _node("motor", None, "Rigid PMSM", "oeal.foc._advance_stationary",
                  "Eqs. 1–4, opposing load", [], []),
            _node("cta", None, "CTA", "Eqs. 5, 11–12", "signed roots and integral", [], []),
            _node("observer", None, "STA, if enabled", "Eq. 8 vs Fig. 2",
                  "speed and disturbance estimate", [], []),
            _node("pi", None, "Decoupled dq PI", "oeal.current_control.current_control_step",
                  "nominal feedforward, voltage back-calculation", [], []),
            _node("hold", None, "Average SVPWM", "oeal.foc.average_svpwm",
                  "stationary alpha/beta hold", [_param("Vdc", VDC, "V")], []),
        ],
        targets=_targets("modified", False),
        limitations=[
            "Averaged SVPWM with direct speed, nominal decoupling and explicit outer updates. "
            "No carrier switching, sensor model or author samples.",
            "Eq. 8 and Fig. 2 differ on observer current. The _fig2 branch uses iq_ref.",
            "Fig. 5–6 spacing differs from the stated period. _period5 uses a 50% duty input.",
            "Eq. 13 derivative sign conflicts with substitution. Table 3 fails Eq. 10. "
            "Load steps violate bounded disturbance rate. No convergence or ranking claim.",
            "Initialization and back-calculation are replay choices. CTA-only observer columns "
            "are inactive zeros. Local probes do not measure settling.",
        ],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extended", type=Path, required=True)
    output = parser.parse_args().extended
    result = probe(extended=True)
    with output.open("x", encoding="utf-8") as f:
        json.dump(result, f, allow_nan=False, separators=(",", ":"), ensure_ascii=False)
        f.write("\n")
