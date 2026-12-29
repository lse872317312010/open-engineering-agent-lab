"""Wang VFS. Matched regulation, complete leg budgets, pulse width and boundary audit."""

import argparse
import cmath
import math
from dataclasses import asdict
from itertools import product
from pathlib import Path

import numpy as np

from benchmarks import cd3_common as a
from benchmarks import cd_wang as v
from benchmarks.paper_replay_evidence import archive_stream, replay, reviewed
from oeal.algorithm_model import compile_model
from oeal.current_control import CurrentPIParameters, CurrentPIState, radial_limit
from oeal.foc import average_svpwm

P = v.w
B = a.Bench(v.T, P.BUS, 4.0, 19.3, P.L)
MODES = (
    "pi",
    "standard",
    "printed",
    "band_on",
    "complement",
    "guarded",
    "balanced",
    "standard_limited",
    "balanced_limited",
)
WIDTH = 1e-6
RPM = (5000, 9200)


def vec(z):
    return np.array([z.real, z.imag])


def plan(halves):
    """Only for two precomputed candidate halves which start and end at 000."""
    if len(halves) != 2 or any(abs(sum(x[0] for x in half) - v.T) > 1e-14 for half in halves):
        raise ValueError("incomplete carrier")
    stamps = [[], [], []]
    t = 0.0
    last = (0, 0, 0)
    for half in halves:
        for dt, bits in half:
            if dt <= 0 or len(bits) != 3 or not set(bits) <= {0, 1}:
                raise ValueError("invalid switching segment")
            for j in range(3):
                if bits[j] != last[j]:
                    stamps[j].append(t)
            t += dt
            last = bits
    return halves[0][0][1] == last == (0, 0, 0) and all(
        len(s) == 2 and s[1] - s[0] >= WIDTH and min(s[0], t - s[1]) >= WIDTH / 2 for s in stamps
    )


def inputs(duty):
    i, j, k = P.phase_order(duty)
    return dict(H=float(duty[i]), M=float(duty[j]), L=float(duty[k]))


def drive(root, key, streams, src, model, rpm, scene, mode):
    if rpm not in RPM or mode not in MODES:
        raise ValueError("unknown VFS trial")
    label = mode
    mode = mode.removesuffix("_limited")
    speed = math.tau * rpm * P.P / 60
    phase = speed * v.T
    rot = cmath.exp(1j * phase)
    s = a.challenge(B, scene)
    _, ref, noise, cap, pulse = s
    if label != mode:
        # At least WIDTH/2 at both sides of every conventional pulse seam.
        cap[:] = np.minimum(cap, B.bus_v / math.sqrt(3) * (1 - (WIDTH + 1e-10) / v.T))
    pi = CurrentPIParameters(
        P.L * 1400, P.R * 1400, P.L * 1400, P.R * 1400, B.bus_v / math.sqrt(3), B.ref_a, 1400.0
    )
    state = CurrentPIState()
    pending = cmath.exp(1j * v.PHASE) * P.PSI * (rot - 1) / v.T
    x = 0j
    seq, rows, events, checks, extra = [], [], [], [], []
    last = None
    active = mode
    advance = mode not in ("printed", "band_on")
    peak = 0.0
    cuts = 0
    for k in range(a.N):
        theta = v.PHASE + k * phase
        z = cmath.exp(1j * theta)
        latch = vec(pending / z)
        limited = np.array(radial_limit(*(latch + pulse[k]), cap[k]))
        held = complex(*limited) * z
        _, _, duty = average_svpwm(held.real, held.imag, P.BUS)
        xd = vec(x / z)
        adc = xd + noise[k]
        if mode == "pi":
            ff = speed * np.array([-P.L * adc[1], P.PSI + P.L * adc[0]])
            issued, state, cut = a.pi_step(pi, state, ref[k], adc, v.T, ff)
            cuts += int(cut)
            pending = complex(*issued) * z * cmath.exp(1.5j * phase)
            direct = pending
            y = {}
            active = "standard"
        else:
            target = complex(*ref[k]) * z * (rot**2 if advance else 1.0)
            current = complex(*adc) * z
            d0 = z * (rot - 1)
            d1 = d0 * (rot if advance else 1.0)
            sample = inputs(duty)
            for name, value in (
                ("i", current),
                ("u", held),
                ("ref", target),
                ("d0", d0),
                ("d1", d1),
            ):
                sample[name + "a"] = float(value.real)
                sample[name + "b"] = float(value.imag)
            seq.append(sample)
            y = model.step(sample, model.initial_state)["outputs"]
            pending = complex(y["nexta"], y["nextb"])
            predicted = current + (v.T * (held - P.R * current) - P.PSI * d0) / P.L
            direct = P.R * predicted + (P.L * (target - predicted) + P.PSI * d1) / v.T
            if mode == "printed":
                active = "complement"
            if mode in ("guarded", "balanced") and k % 2 == 0:
                # The cap and disturbance are constant over this carrier. No next ADC.
                pre = vec(pending / (z * rot)) + pulse[k]
                next_v = complex(*radial_limit(*pre, cap[k])) * z * rot
                following = average_svpwm(next_v.real, next_v.imag, P.BUS)[2]
                use = P.phase_order(duty)[0] == P.phase_order(following)[0]
                if mode == "balanced":
                    other = model.step(sample | inputs(following), model.initial_state)["outputs"]
                    use = use and plan(
                        [
                            v.gates(duty, y, "complement", False),
                            v.gates(following, other, "complement", True),
                        ]
                    )
                active = "complement" if use else "standard"
        segments = v.gates(duty, y, active, bool(k % 2))
        average = P.average(segments)
        end, block, edges, err, wave, worst, last = v.switched(x, segments, rpm, theta, last)
        peak = max(peak, worst)
        events.extend([[k * v.T + e[0], *e[1:]] for e in block])
        exact = complex(*block[-1][-2:]) / (z * rot)
        mean_end = P.ideal_hold(x, average, theta, speed, v.T)
        rms = math.sqrt(
            sum(
                (i - P.ideal_hold(x, average, theta, speed, j * v.T / 40).real) ** 2
                for j, i in enumerate(wave)
            )
            / 40
        )
        extra.append(
            [
                k * v.T,
                *duty,
                *edges,
                int(active == "standard"),
                abs(held - average),
                abs(end - mean_end),
                rms,
            ]
        )
        checks.append([k * v.T, direct.real, direct.imag, abs(pending - direct), err, *edges])
        stop = peak > B.stop_a
        rows.append(
            a.trial(
                k,
                B,
                s,
                P.MOTOR,
                speed,
                xd,
                vec(pending / z),
                latch,
                limited,
                vec(average / z),
                vec(end / (z * rot)),
                vec(exact),
                stop,
            )
        )
        if stop:
            break
        x = end
    streams[key + "_edges"] = archive_stream(
        root,
        key + "_edges",
        v.SEGMENTS,
        events,
        "Stationary instantaneous voltages. resolved_transition counts entry changes by leg. "
        "End currents compare native RK4 with exact switched flow.",
    )
    streams[key + "_pwm"] = archive_stream(
        root,
        key + "_pwm",
        "time_s duty_a duty_b duty_c duty_edges_a duty_edges_b duty_edges_c predictor_fallback "
        "mean_gap_v endpoint_gap_a phase_rms_a",
        extra,
        "Per half carrier. duty_edges_* are leg counts. Flag means standard comparator. "
        "Last two compare same initial state against own mean hold, 40 phase-A samples.",
    )
    result = a.score(root, streams, key, B, scene, rows, "norm_stop" if stop else "complete")
    edge = v.edge_diagnostics(events, len(rows)) if len(rows) > 1 else None
    result.update(
        mode=label,
        rpm=rpm,
        peak_substep_a=peak,
        edges=edge,
        internal_caps=cuts,
        conventional_ticks=int(sum(r[7] for r in extra)),
        mean_gap_v=max(x[8] for x in extra),
        max_endpoint_gap_a=max(x[9] for x in extra),
    )
    if not stop:
        result["phase_rms_a"] = float(np.sqrt(np.mean(np.square(np.array(extra)[:, 10]))))
    if mode == "pi":
        return result, None
    name = "model_" + key
    receipt, _, _ = replay(root / name, v.TEXT, src, v.spec(src), seq)
    np.savetxt(
        root / name / "independent.csv",
        checks,
        comments="",
        delimiter=",",
        header="t_s,next_alpha_v,next_beta_v,command_error_v,flow_error_a,edge_a,edge_b,edge_c",
    )
    return result, dict(
        receipt=receipt,
        mode=label,
        max_command_error_v=max(x[3] for x in checks),
        max_edge_error_a=max(x[4] for x in checks),
    )


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    src = reviewed(v.TEXT, P.DOI, v.SHA)
    model = compile_model(v.spec(src), src)
    runs, cases, streams = {}, {}, {}
    for rpm, scene, mode in product(RPM, a.SCENES, MODES):
        key = f"{mode}_{rpm}_{scene}"
        cases[key], record = drive(root, key, streams, src, model, rpm, scene, mode)
        if record:
            runs["model_" + key] = record
    valid = [z for z in cases.values() if z["status"] == "complete"]
    balanced = [z for z in valid if z["mode"] == "balanced"]
    limited = [z for z in cases.values() if z["mode"].endswith("_limited")]
    checks = dict(
        limited_width=all(
            z["status"] == "complete"
            and z["edges"]["not_two_per_leg"] == 0
            and z["edges"]["complete_leg_dwells_lt_1us"] == 0
            for z in limited
        ),
        fallback_negative=any(z["edges"]["complete_leg_dwells_lt_1us"] > 0 for z in balanced),
        command=all(
            r["max_command_error_v"] < 1e-8 and r["max_edge_error_a"] < 1e-7 for r in runs.values()
        ),
        means=all(c["mean_gap_v"] < 1e-8 for c in cases.values() if c["mode"] != "band_on"),
        ambiguous=any(c["mode"] == "band_on" and c["mean_gap_v"] > 10 for c in cases.values()),
        total_vs_leg=any(
            z["mode"] == "guarded"
            and z["edges"]["histogram"] == {"6": a.N // 2}
            and z["edges"]["not_two_per_leg"] > 0
            for z in valid
        ),
        balanced=any(z["conventional_ticks"] < a.N for z in balanced)
        and all(z["edges"]["not_two_per_leg"] == 0 for z in balanced),
    )
    return a.finish(
        root,
        __file__,
        P.DOI,
        B,
        runs,
        streams,
        cases,
        dict(
            source="WEVJ 14(3) 64 HTML Eqs12,13,22,23 and Fig7.",
            motor=asdict(P.MOTOR),
            initial_rad=v.PHASE,
            delay_samples=1,
            pulse_test_s=WIDTH,
            timing="5kHz upper gates. PI uses 1400/s, midpoint of next stationary word. "
            "issued in dq at k. Limiter and pulse at actuation, held for both halves "
            "in local dq. Current reference, ADC and exact speed available at k only.",
            headroom="Both _limited variants alone reserve (1us + .1ns)/T of nominal "
            "voltage radius, guaranteeing conventional half-seam margins in ideal continuous time.",
            variants="printed and band_on use k angles, all other deadbeat runs use k+2 target. "
            "standard is conventional PWM. guarded protects total edge count. balanced tests two "
            "changes per leg, one microsecond internal dwells and half-width outer margins before "
            "selecting complementary VFS. Conventional fallback has no pulse-width guarantee.",
        ),
        [
            "The complementary interpretation, guards and PI are independent. No original PWM log.",
            "Continuous ideal gates, no dead time. Total edge count is not a switching frequency "
            "guarantee per leg. All completed narrow pulses remain in the reported diagnostics.",
        ],
        checks,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    raise SystemExit(run(p.parse_args().output))
