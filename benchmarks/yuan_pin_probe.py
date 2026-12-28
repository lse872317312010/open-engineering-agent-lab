"""Yuan PIN, scope-limited alternatives for an unspecified back-calculation block."""

import argparse
import cmath
import math
from dataclasses import asdict
from pathlib import Path

import numpy as np

from benchmarks import yuan_rotating as y
from benchmarks.paper_replay_evidence import (
    PAPER,
    archive_stream,
    equation,
    publish,
    replay,
    reviewed,
)
from oeal.algorithm_model import compile_model
from oeal.foc import average_svpwm
from oeal.transforms import inverse_park, park

TEXT = PAPER / "yuan_pin_probe.md"
SHA = "c5e443d70e30ce967a1ee054e35c9f5a78364f459f402e15cb63dc9e4a4540bb"
T, K, F, B, SIG = y.T, y.K, y.F, y.BETA, y.SIGMA
MODES = ("pre", "post", "junction", "integral", "pin", "integral_post", "pin_post")
LIMITS = {"clear": 180/math.sqrt(3), "short": 79., "held": 76.2}
START, RELEASE, TICKS = 10, 110, 360


def source():
    return reviewed(TEXT, f"Yuan {y.DOI}, accepted manuscript Figs. 3,7 and (16),(19)", SHA)


def equilibrium(w):
    if w not in (-500., 500.):
        raise ValueError("two prescribed electrical speeds only")
    case = y.Case(y.R, y.L, w/math.tau, T, 1, 0)
    g, b, h = case.substep()
    emf = 1j*w*y.PSI
    i = 1j
    u = cmath.exp(1j*w*T)*(y.L*(1-g)*i+h*emf)/b
    m = u*cmath.exp(-2j*w*T)-emf
    return case, i, u, m, (1+SIG)*m+F*i


def gains(w, mode):
    if mode not in MODES:
        raise ValueError("unknown probe")
    ki, kn = y.residues(w)
    return (ki/K if mode.startswith(("integral", "pin")) else 0j,
            kn/K if mode.startswith("pin") else 0j, int(mode.endswith("post")),
            SIG if mode == "junction" else 0.)


def specification(src, w, mode):
    _, _, _, m0, i0 = equilibrium(w)
    gi, gn, post, side = gains(w, mode)
    spec = y.specification(src, w)
    spec.update(id=f"yuan-probe-{int(w)}-{mode}", source_sha256=SHA, assumptions=[
        "Accepted (16) residue realization, Fig. 7 delay tap. State at 1 A equilibrium.",
        f"Diagnostic only, mode={mode}. Unknown anti-windup, limiter geometry and timing.",
        "Limiter read at issue after preview. One state commit. No direct feedthrough.",
    ])
    params, states = spec["parameters"], spec["states"]
    for key, val in (("gir", gi.real), ("gii", gi.imag), ("gnr", gn.real), ("gni", gn.imag),
                     ("post", post), ("side", side)):
        params[key] = dict(value=val, unit="1")
    eqs = spec["equations"]
    for j, (axis, cross, sign, inv) in enumerate((("d", "q", "-", "+"), ("q", "d", "+", "-"))):
        for name, v in (("int", i0), ("u1", m0)):
            states["old_"+name+axis]["initial"] = (v.real, v.imag)[j]
        del spec["inputs"]["du"+axis]
        spec["inputs"]["sat"+axis] = "V"
        for v in eqs:
            if v["name"] == "prior"+axis:
                v["expr"] = "old_u1"+axis
            if v["name"] == "u1"+axis:
                v["expr"] = v["expr"].replace("int"+axis, "junction"+axis)
        states["old_r"+axis] = dict(unit="V", initial=0.)
        spec["updates"]["old_r"+axis] = "r"+axis
        eqs.append(equation(src, "Junction", "junction"+axis,
                            f"int{axis}-side*old_r{axis}", "V"))
        eqs.append(equation(src, "Residual", "r"+axis,
                            f"cs*(sat{axis}-u{axis}){inv}sn*(sat{cross}-u{cross})", "V"))
        for label in ("i", "n"):
            eqs.append(equation(src, "Feedback", "new"+label+axis,
                                f"{label}1{axis}+g{label}r*r{axis}{sign}g{label}i*r{cross}", "V"))
            spec["updates"][f"old_{label}1{axis}"] = "new"+label+axis
        eqs.append(equation(src, "Memory", "stored"+axis, f"u1{axis}+post*r{axis}", "V"))
        spec["updates"]["old_u1"+axis] = "stored"+axis
    return spec


def phasor(env, name):
    return complex(env[name+"d"], env[name+"q"])


def issue(model, state, ref, measured, angle, bus):
    # Two pure evaluations with identical prior. Commit only the second result.
    sample = dict(refd=ref.real, refq=ref.imag, id=measured.real, iq=measured.imag,
                  satd=0., satq=0.)
    preview = model.step(sample, state)
    raw = phasor(preview["outputs"], "u_")
    ab = inverse_park(raw.real, raw.imag, angle)
    limited = average_svpwm(*ab, bus)[:2]
    sat = complex(*park(*limited, angle)) if limited != ab else raw
    sample.update(satd=sat.real, satq=sat.imag)
    committed = model.step(sample, state)
    if committed["outputs"] != preview["outputs"]:
        raise ValueError("noncausal feedback path")
    return sample, committed, raw, sat, limited


def infer(w, samples, raw):
    """Infer only identifiable combinations. Never read simulation state or expected gains."""
    _, _, _, last, nominal_i = equilibrium(w)
    ki, kn = y.residues(w)
    rot = cmath.exp(2j*w*T)
    nominal_n = accum = lag = prev = 0j
    matrix, rhs = [], []
    for point, voltage in zip(samples, raw, strict=True):
        i = phasor(point, "i")
        err = phasor(point, "ref")-i
        now = voltage/rot-1j*w*y.PSI
        rhs.append(now-(K*err+nominal_i+nominal_n-F*i-SIG*last))
        matrix.append([accum, lag, -prev])
        prev = (phasor(point, "sat")-voltage)/rot
        accum += prev
        lag = prev-B*lag
        nominal_i += ki*err
        nominal_n = kn*err-B*nominal_n
        last = now
    mat = np.array(matrix)
    first = np.flatnonzero(np.abs(mat[:, 2]) > 1e-9)
    early = None
    if len(first) and first[0]+3 <= len(mat):
        k = int(first[0])
        local = mat[k:k+3]
        solution = np.linalg.solve(local, rhs[k:k+3])
        predicted = B*(1+B)*mat[k, 2]**3
        early = dict(start=k, stop=k+3, determinant_abs=float(abs(predicted)),
                     determinant_relative_error=float(abs(np.linalg.det(local)/predicted-1)),
                     condition=float(np.linalg.cond(local)),
                     fit_re_im=[[v.real, v.imag] for v in solution])
    fit, _, rank, sv = np.linalg.lstsq(mat, rhs, rcond=1e-10)
    full = np.column_stack((mat[:, :2], SIG*mat[:, 2], mat[:, 2]))
    sf = np.linalg.svd(full, compute_uv=False)
    return dict(rank=int(rank), singular=sv.tolist(), early=early,
                four_column_rank=int(sum(sf > 1e-10*sf[0])),
                fit_re_im=[[v.real, v.imag] for v in fit] if rank == 3 else None,
                max_fit_residual_v=float(np.max(np.abs(mat@fit-rhs))),
                status="conditional_effective_gains" if rank == 3 else "blocked_rank")

def internal_growth(w, mode, limit, rows):
    """Bounded-input projection, evaluated numerically. No test on the author system."""
    gi, gn, post, side = gains(w, mode)
    ki, kn = y.residues(w)
    matrix = np.diag([1., -B, 0., 0.])+np.outer([-gi, -gn, 1-post, -1.], [1., 1., -SIG, -side])
    values, left = np.linalg.eig(matrix.T)
    dominant = int(np.argmax(abs(values)))
    radius = float(abs(values[dominant]))
    stats = dict(radius=radius, first_crossing=None,
                 eig_re_im=[[v.real, v.imag] for v in values])
    if radius <= 1+1e-10:
        return stats
    vec = left[:, dominant]
    volts = limit+abs(w*y.PSI)
    current = max(1., volts/y.R)
    delta = 3+current
    offset = K*delta+F*current
    bounds = np.array([abs(ki)*delta+abs(gi)*(volts+offset),
                       abs(kn)*delta+abs(gn)*(volts+offset),
                       (1-post)*offset+post*volts, volts+offset])
    threshold = float(abs(vec)@bounds/(radius-1))
    # State at k: I[k],N[k],stored U1[k-1],residual[k-1].
    x = np.column_stack([rows[1:, 17]+1j*rows[1:, 18], rows[1:, 19]+1j*rows[1:, 20],
                         rows[:-1, 15]+1j*rows[:-1, 16], rows[:-1, 11]+1j*rows[:-1, 12]])
    projected = np.abs(x@vec)
    hits = np.flatnonzero(projected > threshold)
    defect = np.max(np.abs(x[1:]-x[:-1]@matrix.T)/bounds, axis=1)
    upto = int(hits[0]) if len(hits) else len(defect)
    stats.update(first_crossing=upto+1 if len(hits) else None, threshold_V=threshold,
                 at_crossing_V=float(projected[upto]) if len(hits) else None,
                 current_bound_A=current, max_forcing_fraction_through_hit=float(max(
                     defect[:upto], default=0.)), vector_re_im=[[v.real, v.imag] for v in vec],
                 max_projection_V=float(max(projected)))
    return stats


def simulate(model, w, mode, level, ticks=TICKS):
    case, initial, previous, memory, base = equilibrium(w)
    if level not in LIMITS or ticks <= RELEASE:
        raise ValueError("invalid limit or horizon")
    limit = LIMITS[level]
    if limit < abs(previous):
        raise ValueError("initial point clipped")
    bus = limit*math.sqrt(3)
    held = inverse_park(previous.real, previous.imag, -w*T)
    currents = np.array([initial.real, initial.imag])
    state = model.initial_state
    samples, rows, reference, commands, eps = [], [], [], [], []
    # Independent controller via (16) and an explicit impulse response of each discrepancy.
    g, b, h = case.substep()
    gi, gn, post, side = gains(w, mode)
    kernel = gi+gn*(-B)**np.arange(ticks)
    kernel[0] -= side
    gamma = 1-y.R*T/y.L-1j*w*T
    rot = cmath.exp(2j*w*T)
    emf = 1j*w*y.PSI
    truth, delayed = initial, previous
    v1 = v2 = e1 = e2 = 0j
    for k in range(ticks):
        t = k*T
        angle = w*t
        i = complex(*currents)
        ref = 3j if START <= k < RELEASE else 1j
        point, result, raw, sat, pending = issue(model, state, ref, i, angle, bus)
        state, sig = result["state"], result["signals"]
        samples.append(point)
        commands.append(raw)
        actual_r = phasor(sig, "r")
        store = phasor(state, "old_u1")
        applied = complex(*park(*held, angle))
        currents = y.advance_electrical(case, y.MOTOR, currents, t, *held, 16)

        err = ref-truth
        v = K*(err+(SIG-gamma)*e1+(y.XI-SIG*gamma)*e2)+(1-B)*v1+B*v2
        output = base+v+np.dot(kernel[:k], eps[::-1])-F*truth-SIG*memory
        command = rot*(output+emf)
        bounded = command*min(1., limit/abs(command)) if command else 0j
        residual = (bounded-command)/rot
        eps.append(residual)
        memory = output+post*residual
        truth = g*truth+(b*cmath.exp(-1j*w*T)*delayed-h*emf)/y.L
        delayed = bounded
        e1, e2, v1, v2 = err, e1, v, v1
        native_err = abs(complex(*currents)-truth)
        formula_err = max(abs(raw-command), abs(sat-bounded), abs(store-memory),
                          abs(actual_r-residual))
        reference.append([k, command.real, command.imag, bounded.real, bounded.imag,
                          memory.real, memory.imag, truth.real, truth.imag, native_err, formula_err,
                          formula_err/max(1., abs(command))])
        rows.append([t, angle, ref.real, ref.imag, i.real, i.imag, raw.real, raw.imag, sat.real,
                     sat.imag, int(raw != sat), actual_r.real, actual_r.imag, sig["u1d"],
                     sig["u1q"], store.real, store.imag, sig["intd"], sig["intq"],
                     sig["inertiad"], sig["inertiaq"], sig["junctiond"], sig["junctionq"],
                     *held, applied.real, applied.imag, *currents, truth.real, truth.imag])
        held = pending
    inferred = infer(w, samples, commands)
    fit = inferred["early"]["fit_re_im"] if inferred["early"] else None
    gain_error = None
    if fit:
        gain_error = max(abs(complex(*v)-g) for v, g in zip(
            fit, (gi, gn, SIG*post+side), strict=True))
    a = np.array(rows)
    z = np.array(reference)

    def norm(i):
        return np.linalg.norm(a[:, i:i+2], axis=1)

    error = np.linalg.norm(a[RELEASE:, 4:6]-a[RELEASE:, 2:4], axis=1)
    outside = np.flatnonzero(error > .04)
    recovery = int(outside[-1]+1) if len(outside) else 0
    count = int(sum(a[:, 10]))
    growth = internal_growth(w, mode, limit, a)
    summary = dict(
        mode=mode, voltage_case=level, w_rad_s=w, limit_v=limit, bus_v=bus, ticks=ticks,
        clipped=count, clipped_after_release=int(sum(a[RELEASE:, 10])),
        max_raw_v=float(max(norm(6))), max_sat_v=float(max(norm(8))),
        peak_i_A=float(max(norm(4))), peak_I_state_V=float(max(norm(17))),
        pre_release_iq_A=float(a[RELEASE-1, 5]), release_error_last_A=float(error[-1]),
        release_settling_ticks=recovery if recovery < len(error) else None,
        max_current_error_A=float(max(z[:, 9])), max_voltage_error_V=float(max(z[:, 10])),
        max_voltage_relative_to_raw=float(max(z[:, 11])), growth=growth,
        fit=inferred, effective_gain_error=gain_error,
        status=("failed_internal_growth" if growth["first_crossing"] else
                "blocked_saturation_hypothesis" if count else "conditional_unsaturated"),
    )
    return samples, a, reference, summary


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    src = source()
    runs, streams, contrast = {}, {}, {}
    for w in (500., -500.):
        for level in LIMITS if w > 0 else ("clear",):
            group = {}
            for mode in MODES:
                spec = specification(src, w, mode)
                model = compile_model(spec, src)
                data, array, reference, summary = simulate(model, w, mode, level)
                tag = f"w{int(w)}_{level}_{mode}"
                receipt, columns, rows = replay(root/tag, TEXT, src, spec, data)
                np.savetxt(root/tag/"independent.csv", reference, delimiter=",", comments="",
                           header="k,raw_d,raw_q,sat_d,sat_q,mem_d,mem_q,next_d,next_q,"
                           "err_i_A,err_V,err_V_per_max_1_raw")
                for key, n in (("output.u_d", 6), ("output.u_q", 7),
                               ("state_after.old_u1d", 15), ("state_after.old_u1q", 16)):
                    if any(r[columns.index(key)] != a[n]
                           for r, a in zip(rows, array, strict=True)):
                        raise ValueError("closed-loop data and replay differ")
                runs[tag] = summary | dict(receipt=receipt)
                streams[tag] = archive_stream(
                    root, tag, "time_s theta_rad ref_d_a ref_q_a id_a iq_a raw_d_v raw_q_v "
                    "sat_d_v sat_q_v voltage_limited res_d_v res_q_v u1_d_v u1_q_v "
                    "stored_d_v stored_q_v I_d_v I_q_v N_d_v N_q_v junction_d_v junction_q_v "
                    "held_alpha_v held_beta_v applied_d_v applied_q_v next_d_a next_q_a "
                    "exact_d_a exact_q_a", array,
                    "Issue k, apply k-1 via stationary hold. U1, stored and residual before "
                    "rotation. I,N before write. Independent transfer and convolution.",
                )
                group[mode] = array

            def gap(a, b, col, _g=group):
                return float(max(np.linalg.norm(_g[a][:, col:col+2]-_g[b][:, col:col+2], axis=1)))

            contrast[f"w{int(w)}_{level}"] = dict(
                post_vs_junction_a=gap("post", "junction", 4),
                post_vs_junction_raw_v=gap("post", "junction", 6),
                post_vs_junction_sat_v=gap("post", "junction", 8),
                post_vs_junction_memory_v=gap("post", "junction", 15),
                pre_vs_post_a=gap("pre", "post", 4),
                pre_vs_pin_post_a=gap("pre", "pin_post", 4),
                all_vs_pre_a=max(gap("pre", m, 4) for m in MODES),
            )
    checks = dict(
        currents=all(x["max_current_error_A"] < y.TOL_A for x in runs.values()),
        bounded_sat=all(x["max_sat_v"] <= x["limit_v"]+1e-9 for x in runs.values()),
        nominal_voltages=all(x["max_voltage_error_V"] < y.TOL_V for x in runs.values()
                             if x["status"] != "failed_internal_growth"),
        relative_to_raw=all(x["max_voltage_relative_to_raw"] < 1e-6 for x in runs.values()),
        rank_zero_clear=all(x["fit"]["rank"] == x["clipped"] == 0 for x in runs.values()
                            if x["voltage_case"] == "clear"),
        effective_gains=all(x["effective_gain_error"] is not None and
                             x["effective_gain_error"] < 1e-7 and
                             x["fit"]["early"]["determinant_relative_error"] < 1e-8
                             and x["fit"]["four_column_rank"] < 4
                             for x in runs.values() if x["voltage_case"] != "clear"),
        indistinguishable=all(v["post_vs_junction_raw_v"] < y.TOL_V and
                              v["post_vs_junction_a"] < y.TOL_A and
                              (v["all_vs_pre_a"] < y.TOL_A if k.endswith("clear")
                               else v["post_vs_junction_memory_v"] > 1.)
                              for k, v in contrast.items()),
        failure_retained=all(runs[f"w500_{level}_integral"]["status"] ==
                             "failed_internal_growth" for level in ("short", "held")),
    )
    settings = dict(
        motor=asdict(y.MOTOR), T_s=T, prescribed_electrical_rad_s=[500., -500.],
        beta=B, sigma=SIG, F_ohm=F, K_ohm=K, tick_count=TICKS,
        iq_A=[1., 3., 1.], step_ticks=[START, RELEASE], release_band_A=.04,
        recovery="ticks from release to last observed exit plus one, null if censored",
        issue_delay_ticks=1, stationary_hold=True, subdivisions=16, limits_V=LIMITS,
        saturation="circular average SVPWM, post U includes emf and Q. Synthetic DC buses.",
        contrast=contrast, prior="exact stationary-hold equilibrium for id=0,iq=1 A",
        nominal_tol_A=y.TOL_A, nominal_tol_V=y.TOL_V, growth_tol_relative_to_raw=1e-6,
        fit="complex samples. Full rank of the first three rows after a residual identifies "
            "gI,gN,sigma*m+d only. No unconstrained interpretation of large-signal extrapolation.",
    )
    return publish(root, __file__, y.DOI, runs, streams, settings, [
        "Figs. 3 and 7 constrain junctions but omit the anti-windup block transfer and timing.",
        "No IEEE typeset PDF, firmware, actual limiter, or stored-state records verified.",
        "Eq. (16) residues are independent. Eq. (18) units and (19) notation unresolved.",
        "Internal growth rejects a synthetic hypothesis only. No implementation admission.",
    ], checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    raise SystemExit(run(parser.parse_args().output))
