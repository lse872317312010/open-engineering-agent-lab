"""Yuan accepted manuscript: Eq. (16) realization, Eq. (19) timing and limiter witnesses."""

import argparse
import cmath
import csv
import math
from dataclasses import asdict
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
from oeal.algorithm_model import compile_model
from oeal.foc import average_svpwm
from oeal.models import MotorParameters
from oeal.transforms import inverse_park, park

TEXT = PAPER / "yuan_rotating.md"
SHA = "4cd25a8ba573f1198ba4e1732ee251dc487d79f75a3d7ae0300cf3fd999a5ca1"
DOI = "10.1109/TIE.2025.3567673"
R, L, PSI, T, BETA, SIGMA = .6, .0018, .15, .0001, .64, .95
MOTOR = MotorParameters(R, L, L, PSI, 4, 1.)
K = BETA * L / T
F = K
XI = F * T / L
SPEEDS = (-500., 0., 500.)
NOMINAL_BUS = 180.
STRESS_BUS = (500 * PSI + .3) * math.sqrt(3)
TOL_A, TOL_V = 2e-7, 2e-6


def source():
    return reviewed(TEXT, f"Yuan {DOI}, PolyU accepted manuscript pp. 3, 5–8", SHA)


def residues(w):
    gamma = 1 - R*T/L - 1j*w*T
    return (K*((1+SIGMA)*(1-gamma)+XI)/(1+BETA),
            K*((SIGMA-BETA)*(BETA+gamma)-XI)/(1+BETA))


def specification(src, w):
    if w not in SPEEDS:
        raise ValueError("outside fixed-speed profile")
    ki, kn = residues(w)
    params = {key: dict(value=value, unit=unit) for key, value, unit in (
        ("kp", K, "V/A"), ("f", F, "V/A"), ("kir", ki.real, "V/A"),
        ("kii", ki.imag, "V/A"), ("knr", kn.real, "V/A"), ("kni", kn.imag, "V/A"),
        ("sigma", SIGMA, "1"), ("beta", BETA, "1"), ("emf", w*PSI, "V"),
        ("cs", math.cos(2*w*T), "1"), ("sn", math.sin(2*w*T), "1"),
        ("omega", w, "1/s"), ("period_s", T, "s"),
    )}
    inputs, states, equations, updates = {}, {}, [], {}
    for axis, cross, sign in (("d", "q", "-"), ("q", "d", "+")):
        inputs.update({f"ref{axis}": "A", f"i{axis}": "A", f"du{axis}": "V"})
        for name in ("i1", "n1", "int", "inertia", "u1"):
            states[f"old_{name}{axis}"] = dict(initial=0., unit="V")
            updates[f"old_{name}{axis}"] = name + axis
        terms = [
            ("Error", "err", f"ref{axis}-i{axis}", "A"),
            ("Proportional", "p", f"kp*err{axis}", "V"),
            ("Integral residue", "i1", f"kir*err{axis}{sign}kii*err{cross}", "V"),
            ("Inertia residue", "n1", f"knr*err{axis}{sign}kni*err{cross}", "V"),
            ("Accumulate", "int", f"old_i1{axis}+old_int{axis}", "V"),
            ("Accumulate", "inertia", f"old_n1{axis}-beta*old_inertia{axis}", "V"),
            ("Storage", "prior", f"old_u1{axis}+du{axis}", "V"),
            ("Compensated", "u1", f"p{axis}+int{axis}+inertia{axis}-f*i{axis}"
             f"-sigma*prior{axis}", "V"),
        ]
        for anchor, name, expr, unit in terms:
            equations.append(equation(src, anchor, name + axis, expr, unit))
    equations.extend([
        equation(src, "Voltage", "ud", "cs*u1d-sn*(u1q+emf)", "V"),
        equation(src, "Voltage", "uq", "sn*u1d+cs*(u1q+emf)", "V"),
    ])
    return dict(
        schema="oeal.algorithm-spec/1", id=f"yuan-pin-w{int(w)}", source_sha256=SHA,
        period_s=T, assumptions=[
            "Independent residues of (16), unrotated U1 memory, common (19) rotation.",
            "dU=0 except for an explicit diagnostic storage counterexample. No anti-windup.",
        ], inputs=inputs, parameters=params, states=states, equations=equations,
        outputs={"u_d": "ud", "u_q": "uq", "u1_d": "u1d", "u1_q": "u1q"}, updates=updates,
    )


def sample(ref, i, du=0j):
    return dict(refd=ref.real, refq=ref.imag, id=i.real, iq=i.imag, dud=du.real, duq=du.imag)


def reference(k):
    return .1j if 10 <= k < 120 else (.035-.05j if 120 <= k < 210 else 0j)


def reduced_witness(model, w, ticks, null=False):
    """Eq. (5) with exact final rotation and matched EMF vs Eq. (16)'s reduced transfer."""
    gamma = 1 - R*T/L - 1j*w*T
    delta = T/L * cmath.exp(-2j*w*T)
    x = prev = expected = ref1 = 0j
    state = model.initial_state
    results = []
    for k in range(ticks):
        r = 0j if null else reference(k)
        out = model.step(sample(r, x), state)
        state = out["state"]
        u = complex(out["outputs"]["u_d"], out["outputs"]["u_q"])
        results.append([x.real, x.imag, expected.real, expected.imag, abs(x-expected)])
        x, prev = gamma*x+delta*prev, u-cmath.exp(2j*w*T)*1j*w*PSI
        expected, ref1 = (1-BETA)*expected + BETA*ref1, r
    return results


def radius(w):
    case = Case(R, L, w / math.tau, T, 1, 0)
    g, b, _ = case.substep()
    ki, kn = residues(w)
    # Homogeneous matrix of [i, I, N, stored U1] with no active limit and issue-time Park.
    matrix = [[g, 0, 0, b*cmath.exp(1j*w*T)/L],
              [-ki, 1, 0, 0], [-kn, 0, -BETA, 0], [-K-F, 1, 1, -SIGMA]]
    return float(max(abs(np.linalg.eigvals(matrix))))


def simulate(model, w, bus, storage, ticks=300, null=False):
    if storage not in ("pre", "post") or w not in SPEEDS:
        raise ValueError("outside storage experiment")
    if bus != NOMINAL_BUS and (w != 500. or bus != STRESS_BUS):
        raise ValueError("outside voltage experiment")
    case = Case(R, L, w/math.tau, T, 1, 0)
    g, b, integral = case.substep()
    gamma = 1 - R*T/L - 1j*w*T
    rotation = cmath.exp(2j*w*T)
    emf = 1j*w*PSI
    limit = bus/math.sqrt(3)
    # k=-1 issued a rotated feedforward command. Applied stationary voltage starts at k=0.
    previous = rotation * emf
    held = inverse_park(previous.real, previous.imag, -w*T)
    state, currents, du = model.initial_state, np.zeros(2), 0j
    # Independent full closed loop: direct second-order transfer, exact ZOH, analytic clipping.
    e1 = e2 = v1 = v2 = exact = memory = 0j
    delayed = previous
    inputs, rows, references = [], [], []
    count = 0
    inverse_error = max_delta_e = 0.
    max_i = max_u = peak = angle_error = memory_gap = 0.
    for k in range(ticks):
        t, ref = k*T, 0j if null else reference(k)
        theta = w*t
        i = complex(*currents)
        inputs.append(sample(ref, i, du))
        result = model.step(inputs[-1], state)
        out = result["outputs"]
        raw = complex(out["u_d"], out["u_q"])
        u1 = complex(out["u1_d"], out["u1_q"])
        ab = inverse_park(raw.real, raw.imag, theta)
        pending = average_svpwm(*ab, bus)[:2]
        clipped = pending != ab
        count += int(clipped)
        post = complex(*park(*pending, theta)) if clipped else raw
        delta = (post-raw) / rotation
        stored = u1 if storage == "pre" else u1+delta
        # [4], (42)–(45) motivates only a static inversion here. Hold PIN memory fixed.
        de = delta / K
        equivalent = ref-i+de
        fixed = result["signals"]
        offset = complex(fixed["intd"]+fixed["inertiad"], fixed["intq"]+fixed["inertiaq"])
        offset -= F*i+SIGMA*complex(fixed["priord"], fixed["priorq"])
        reconstructed = rotation*(K*equivalent+offset+emf)
        inverse_error = max(inverse_error, abs(reconstructed-post))
        max_delta_e = max(max_delta_e, abs(de))
        applied = complex(*park(*held, theta))
        angle_error = max(angle_error, abs(applied-previous*cmath.exp(-1j*w*T)))
        memory_gap = max(memory_gap, abs(delta))
        peak = max(peak, abs(raw))
        currents = advance_electrical(case, MOTOR, currents, t, *held, 16)
        # Direct-form (16) controller reference does not consume the native states or voltage.
        err = ref-exact
        v = (K*(err+(SIGMA-gamma)*e1+(XI-SIGMA*gamma)*e2)+(1-BETA)*v1+BETA*v2)
        cmd = v-F*exact-SIGMA*memory
        command = rotation*(cmd+emf)
        sat = command if abs(command) <= limit else command * limit/abs(command)
        memory = cmd if storage == "pre" or sat == command else sat/rotation-emf
        exact = g*exact+(b*delayed*cmath.exp(-1j*w*T)-integral*emf)/L
        delayed = sat
        e2, e1, v2, v1 = e1, err, v1, v
        i_error = abs(complex(*currents)-exact)
        u_error = max(abs(raw-command), abs(post-sat), abs(stored-memory))
        max_i, max_u = max(max_i, i_error), max(max_u, u_error)
        rows.append([t, theta, ref.real, ref.imag, i.real, i.imag, previous.real, previous.imag,
                     *held, applied.real, applied.imag, raw.real, raw.imag, post.real, post.imag,
                     int(clipped), u1.real, u1.imag, stored.real, stored.imag, *currents,
                     exact.real, exact.imag, de.real, de.imag])
        references.append([k, command.real, command.imag, sat.real, sat.imag,
                           memory.real, memory.imag, i_error, u_error])
        previous, held, state = post, pending, result["state"]
        du = delta if storage == "post" else 0j
    return inputs, rows, references, dict(
        omega_rad_s=w, vdc_v=bus, storage=storage, limiter_ticks=count, max_command_v=peak,
        limit_v=limit, max_pre_post_storage_gap_v=memory_gap,
        max_static_inverse_error_v=inverse_error, max_equivalent_error_delta_a=max_delta_e,
        max_loop_error_a=max_i, max_loop_error_v=max_u, max_hold_angle_error_v=angle_error,
        unsaturated_spectral_radius=radius(w), antiwindup="blocked_unknown_integral_feedback",
        domain="blocked_saturation_diagnostic" if count else "conditional_no_clipping",
    )


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    src = source()
    runs, streams, gaps = {}, {}, {}
    fixtures = [(s, NOMINAL_BUS) for s in SPEEDS] + [(500., STRESS_BUS)]
    for w, bus in fixtures:
        spec = specification(src, w)
        model = compile_model(spec, src)
        trajectories = []
        tag = f"w{int(w)}" + ("_stress" if bus == STRESS_BUS else "")
        for storage, null in (("pre", True), ("pre", False), ("post", False)):
            if null and bus != NOMINAL_BUS:
                continue
            name = f"{tag}_null" if null else f"{tag}_{storage}"
            reduced = reduced_witness(model, w, 300, null)
            inputs, rows, refs, result = simulate(model, w, bus, storage, null=null)
            receipt, columns, raw = replay(root/name, TEXT, src, spec, inputs)
            for row, replay_row in zip(rows, raw, strict=True):
                for j, col in enumerate(("output.u_d", "output.u_q")):
                    if row[12+j] != replay_row[columns.index(col)]:
                        raise ValueError("replay differs from the command applied by the binding")
            with (root/name/"independent.csv").open("x", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(("k ref_raw_d_v ref_raw_q_v ref_sat_d_v ref_sat_q_v "
                                 "ref_store_d_v ref_store_q_v error_a error_v eq5_d_a eq5_q_a "
                                 "eq16_d_a eq16_q_a reduction_error_a").split())
                writer.writerows(a+b for a, b in zip(refs, reduced, strict=True))
            streams[name] = archive_stream(
                root, name, "time_s theta_rad ref_d_a ref_q_a id_a iq_a prior_d_v prior_q_v "
                "alpha_v beta_v applied_d_v applied_q_v raw_d_v raw_q_v post_d_v post_q_v "
                "voltage_limited u1_d_v u1_q_v stored_d_v stored_q_v next_d_a next_q_a "
                "exact_next_d_a exact_next_q_a inverse_delta_d_a inverse_delta_q_a", rows,
                "Sample k. Prior issued at k-1. Actual stationary hold applied at k. "
                "Raw and post-limit commands issued at k for k+1. Stored U1 is before EMF "
                "and rotation. Next and exact_next are at k+1. Inverse_delta is the static "
                "change in error at k that would recover the clipped output. Never fed back.",
            )
            result.update(receipt=receipt, zero_reference=null,
                          reduced_error_a=max(row[-1] for row in reduced),
                          native_vs_eq5_a=max(math.hypot(row[4]-a[0], row[5]-a[1])
                                              for row, a in zip(rows, reduced, strict=True)))
            runs[name] = result
            if null:
                baseline = np.array(rows)[:, 4:6]
            else:
                trajectories.append(np.array(rows))
                if bus == NOMINAL_BUS:
                    deviation = trajectories[-1][:, 4:6] - baseline - np.array(reduced)[:, :2]
                    result["increment_vs_eq5_a"] = float(np.max(np.linalg.norm(deviation, axis=1)))
        diff = trajectories[0]-trajectories[1]
        gaps[tag] = dict(
            current_a=float(np.max(np.hypot(diff[:, 21], diff[:, 22]))),
            raw_command_v=float(np.max(np.hypot(diff[:, 12], diff[:, 13]))),
            stored_v=float(np.max(np.hypot(diff[:, 19], diff[:, 20]))),
        )
    tests = dict(
        references=all(r["max_loop_error_a"] < TOL_A and r["max_loop_error_v"] < TOL_V
                       and r["max_hold_angle_error_v"] < 1e-10 for r in runs.values()),
        static_inverse=all(r["max_static_inverse_error_v"] < 1e-10 for r in runs.values()),
        reduction=all(r["reduced_error_a"] < 1e-11 for r in runs.values()),
        linear_domain=all(r["limiter_ticks"] == 0 and r["max_command_v"] < r["limit_v"]
                          and r["unsaturated_spectral_radius"] < 1
                          for r in runs.values() if r["vdc_v"] == NOMINAL_BUS),
        inactive_equivalence=all(max(v.values()) == 0 for k, v in gaps.items()
                                 if not k.endswith("_stress")),
        storage_counterexample=gaps["w500_stress"]["current_a"] > 1e-4 and all(
            runs[f"w500_stress_{s}"]["limiter_ticks"] > 0 for s in ("pre", "post")),
    )
    settings = dict(
        motor=asdict(MOTOR), beta=BETA, sigma=SIGMA, feedback_ohm=F, T_s=T, ticks=300,
        prescribed_speed=True, native_steps=16, delay_ticks=1, t0_previous="rotated emf at -T",
        command="issue-time inverse Park; stationary hold from k+1; limit=Vdc/sqrt(3)",
        steps_dq_a=[[0, 0., 0.], [10, 0., .1], [120, .035, -.05], [210, 0., 0.]],
        gaps=gaps, native_tol_a=TOL_A, native_tol_v=TOL_V,
        eq18_dimensional_diagnostic="sigma*(beta+1)/T has 1/s, expected V/A",
        eq18_naive_SI_minus_derived_N_gain=BETA*SIGMA*(1-L)/T,
    )
    return publish(root, __file__, DOI, runs, streams, settings, [
        "IEEE version of record and supplement not independently obtained.",
        "Eq. (18) units and (19) A/B symbols unresolved. PIN residues derived from Eq. (16).",
        "No identified back-calculation gain or exact limiter memory. Saturation diagnostic only.",
        "Prescribed speed, ideal inverter, synthetic small signal. No production admission.",
    ], tests)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    raise SystemExit(run(parser.parse_args().output))
