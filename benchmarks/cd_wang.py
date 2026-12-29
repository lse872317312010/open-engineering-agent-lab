"""Wang VFS: delayed deadbeat control and a continuous train of switched half-holds."""

import argparse
import cmath
import math
from collections import Counter
from dataclasses import asdict
from pathlib import Path

import numpy as np

from benchmarks import wang_pwm_split as w
from benchmarks.paper_replay_evidence import (
    PAPER,
    archive_stream,
    digest,
    equation,
    publish,
    replay,
    reviewed,
)
from oeal.algorithm_model import compile_model
from oeal.foc import average_svpwm

TEXT = PAPER / "cd_wang.md"
SHA = "a1ca8d6b6c66b96efb5bcc80431b198f139d6ab41f884cc5d970005c726eb64f"
T, N, PHASE = w.PERIOD / 2, 600, 0.37
MODES = ("standard", "band_on", "band_off", "complement", "guarded")
COLUMNS = (
    "time_s angle_rad id_a iq_a target_q_a latched_alpha_v latched_beta_v "
    "mean_alpha_v mean_beta_v request_alpha_v request_beta_v duty_a duty_b duty_c "
    "mean_error_v voltage_limited predictor_fallback end_d_a end_q_a tripped"
)
SEGMENTS = (
    "time_s duration_s qa qb qc resolved_transition alpha_v beta_v "
    "end_alpha_a end_beta_a ref_alpha_a ref_beta_a"
)


def spec(src):
    inputs = {"H": "1", "M": "1", "L": "1"}
    eqs = []
    for ax in ("a", "b"):
        inputs.update(
            {"i" + ax: "A", "u" + ax: "V", "ref" + ax: "A", "d0" + ax: "1", "d1" + ax: "1"}
        )
        eqs.extend(
            [
                equation(
                    src,
                    "Controller Eq12",
                    "p" + ax,
                    f"(1-R*T/Ls)*i{ax}+(T*u{ax}-psi*d0{ax})/Ls",
                    "A",
                ),
                equation(
                    src,
                    "Controller Eq13",
                    "next" + ax,
                    f"Ls/T*(ref{ax}-p{ax})+R*p{ax}+psi*d1{ax}/T",
                    "V",
                ),
            ]
        )
    for name, expr in (("ch", "1-L"), ("cm", "1-M"), ("cl", "1-H")):
        eqs.append(equation(src, "Complement convention", name, expr, "1"))
    for p, (a, b, c) in (("d", ("H", "M", "L")), ("c", ("ch", "cm", "cl"))):
        for key, val, anchor in (
            ("mid", f"{b}+1-{a}", "Gate Eq22"),
            ("low", f"{c}+1-{a}", "Gate Eq22"),
            ("gap", f"{p}mid-{p}low", "Gate Eq23"),
            ("hi", f"1-{p}gap/2", "Gate Eq23"),
            ("lo", f"{p}mid-{p}gap/2", "Gate Eq23"),
        ):
            eqs.append(equation(src, anchor, p + key, val, "1"))
    for key, val in (("h", "1-clow"), ("lo", "1-chi"), ("hi", "1-clo")):
        eqs.append(equation(src, "Physical interpretation", key, val, "1"))
    return dict(
        schema="oeal.algorithm-spec/1",
        id="wang-vfs-fifo",
        source_sha256=SHA,
        period_s=T,
        inputs=inputs,
        states={},
        updates={},
        equations=eqs,
        parameters={
            k: dict(unit=u, value=x)
            for k, u, x in (
                ("R", "V/A", w.R),
                ("Ls", "V*s/A", w.L),
                ("psi", "V*s", w.PSI),
                ("T", "s", T),
            )
        },
        outputs={e["name"]: e["name"] for e in eqs},
        assumptions=[
            "Host binds reference and both EMF intervals. Eqs12–13 delay T.",
            "Eq22 and 23 run under direct and complementary duty conventions.",
        ],
    )


def gates(duty, y, mode, rising):
    if mode in ("standard", "complement"):
        return w.half_wave(duty, y, "conventional" if mode == "standard" else "candidate", rising)
    if mode not in ("band_on", "band_off"):
        raise ValueError("no gate interpretation")
    segments = w.half_wave(
        duty, dict(lower=y["dlo"], upper=y["dhi"], Lp=y["dlow"]), "printed_literal", rising
    )
    if mode == "band_off":
        j = w.phase_order(duty)[1]
        segments = [
            (dt, tuple(q ^ (axis == j) for axis, q in enumerate(bits))) for dt, bits in segments
        ]
    return segments


def switched(i, segments, rpm, angle, last):
    """Actual OEAL RK4 at all edge substeps against exact stationary solution."""
    omega = rpm * w.P * math.tau / 60
    trace = w.trajectory(segments, rpm, angle, i=i)
    sample = []
    rows = []
    t = err = 0.0
    edges = np.zeros(3, dtype=int)
    exact = i
    for j, (dt, g) in enumerate(segments):
        v = w.voltage(g)
        count = np.array([int(a != b) for a, b in zip(g, last or g, strict=True)])
        edges += count
        x = complex(*trace[j * 16][1:])
        # Equally spaced phase samples re-integrated from native edge initial states.
        while len(sample) < 40 and len(sample) * T / 40 < t + dt:
            h = len(sample) * T / 40 - t
            sample.append(w.ideal_hold(x, v, angle + omega * t, omega, h).real)
        exact = w.ideal_hold(exact, v, angle + omega * t, omega, dt)
        end = complex(*trace[(j + 1) * 16][1:])
        err = max(err, abs(end - exact))
        rows.append(
            [
                t,
                dt,
                *g,
                int(count.sum()),
                v.real,
                v.imag,
                end.real,
                end.imag,
                exact.real,
                exact.imag,
            ]
        )
        t += dt
        last = g
    if len(sample) != 40 or abs(t - T) > 1e-14:
        raise ValueError("carrier partition lost time")
    return end, rows, edges, err, sample, max(math.hypot(*r[1:]) for r in trace), last


def edge_diagnostics(events, n):
    """Count upper leg changes on entry. Discard incomplete pulses at both ends."""
    counts = np.zeros((n // 2, 3), int)
    stamps = [[], [], []]
    last = None
    for row in events:
        time = row[0]
        # Stabilize bin assignment at exactly integer boundaries only.
        j = math.floor(time / (2 * T) + 1e-12)
        bits = row[2:5]
        changes = [int(x != y) for x, y in zip(bits, last or bits, strict=True)]
        if sum(changes) != row[5]:
            raise ValueError("edge-count disagreement")
        for k, change in enumerate(changes):
            if change:
                stamps[k].append(time)
                if j < len(counts):
                    counts[j, k] += 1
        last = bits
    widths = [z for times in stamps for z in np.diff(times)]
    return dict(
        carriers=len(counts),
        per_leg_peak=counts.max(axis=0).tolist(),
        not_two_per_leg=int(np.any(counts != 2, axis=1).sum()),
        min_complete_leg_dwell_s=float(min(widths)) if widths else None,
        complete_leg_dwells_lt_1us=sum(int(z < 1e-6) for z in widths),
        histogram={str(int(k)): v for k, v in Counter(counts.sum(axis=1)).items()},
    )


def harmonics(samples, rpm):
    """Coherent phase-A harmonic ratio. Include broadband residual separately."""
    x = np.asarray(samples[300 * 40 :])
    n = len(x) * T / 40 * rpm * w.P / 60
    k = round(n)
    if k < 1 or abs(n - k) > 1e-8:
        raise ValueError("noncoherent window")
    mag = 2 * abs(np.fft.rfft(x) / len(x))
    if mag[k] < 1e-8:
        raise ValueError("no resolvable fundamental")
    return dict(
        cycles=k,
        fundamental_peak_a=float(mag[k]),
        harmonic_2_40_ratio=float(np.linalg.norm(mag[2 * k : 41 * k : k]) / mag[k]),
        broadband_ac_residual_ratio=float(np.linalg.norm(np.delete(mag[1:-1], k - 1)) / mag[k]),
    )


def simulate(model, rpm, mode, advance, ticks=N, field=0.0):
    if (
        field not in (0.0, -13.0)
        or rpm not in (8000, 13000)
        or mode not in MODES
        or ticks % 2
        or not 2 <= ticks <= N
    ):
        raise ValueError("outside VFS fixture")
    speed = rpm * w.P * math.tau / 60
    rot = cmath.exp(1j * speed * T)
    seed = cmath.exp(1j * PHASE) * (w.R * field + (w.PSI + w.L * field) * (rot - 1) / T)
    va, vb, _ = average_svpwm(seed.real, seed.imag, w.BUS)
    held = complex(va, vb)
    i, last = field * cmath.exp(1j * PHASE), None
    inputs, rows, events, samples, counts, audit = [], [], [], [], [], []
    err = peak = pulse = 0.0
    alternate = False
    for k in range(ticks):
        angle = PHASE + speed * k * T
        z = cmath.exp(1j * angle)
        _, _, duty = average_svpwm(held.real, held.imag, w.BUS)
        order = w.phase_order(duty)
        ref = 0.0 if k < 100 else (2.0 if k < 250 else 4.0)
        target = complex(field, ref) * z * (rot**2 if advance else 1.0)
        delta = z * (rot - 1)
        future = delta * (rot if advance else 1.0)
        u = dict(
            H=duty[order[0]],
            M=duty[order[1]],
            L=duty[order[2]],
            ia=i.real,
            ib=i.imag,
            ua=held.real,
            ub=held.imag,
            refa=target.real,
            refb=target.imag,
            d0a=delta.real,
            d0b=delta.imag,
            d1a=future.real,
            d1b=future.imag,
        )
        y = model.step(u, model.initial_state)["outputs"]
        request = complex(y["nexta"], y["nextb"])
        a, b, pending = average_svpwm(request.real, request.imag, w.BUS)
        clipped = abs(complex(a, b) - request) > 1e-9
        if mode == "guarded" and k % 2 == 0:
            alternate = order[0] != w.phase_order(pending)[0]
        actual = ("standard" if alternate else "complement") if mode == "guarded" else mode
        seg = gates(duty, y, actual, bool(k % 2))
        mean = w.average(seg)
        # Independent arithmetic: flux balance over two consecutive held intervals.
        pred = i + (held - w.R * i) * T / w.L - delta * w.PSI / w.L
        direct = (w.L * (target - pred) + w.R * pred * T + w.PSI * future) / T
        end, block, edges, diff, wave, max_i, last = switched(i, seg, rpm, angle, last)
        err = max(err, diff)
        peak = max(peak, max_i)
        pulse = max(pulse, abs(mean - held))
        inputs.append(u)
        audit.append([k, direct.real, direct.imag, abs(direct - request), diff, *edges])
        samples.extend(wave)
        events.extend([[k * T + e[0], *e[1:]] for e in block])
        if k % 2 == 0:
            counts.append(0)
        counts[-1] += int(edges.sum())
        x0, x1 = i / z, end / (z * rot)
        rows.append(
            [
                k * T,
                angle,
                x0.real,
                x0.imag,
                ref,
                held.real,
                held.imag,
                mean.real,
                mean.imag,
                request.real,
                request.imag,
                *duty,
                abs(mean - held),
                int(clipped),
                int(alternate),
                x1.real,
                x1.imag,
                int(max_i > 19.3),
            ]
        )
        if max_i > 19.3:
            break
        i, held = end, complex(a, b)
    complete = len(rows) == ticks and not rows[-1][-1]
    count = Counter(counts[: len(rows) // 2])
    result = dict(
        rpm=rpm,
        id_ref_a=field,
        preload_v=abs(seed),
        mode=mode,
        advance=advance,
        ticks=len(rows),
        peak_a=peak,
        status="complete" if complete else "norm_stop",
        plant_error_a=err,
        mean_error_v=pulse,
        request_error_v=max(a[3] for a in audit),
        edge_hist={str(x): count[x] for x in sorted(count)},
        total_edges=sum(counts),
        edge_by_leg=np.array(audit)[:, -3:].sum(axis=0).astype(int).tolist(),
        fallback_halves=sum(x[16] for x in rows),
        limited=sum(x[15] for x in rows),
    )
    result["per_leg"] = edge_diagnostics(events, len(rows))
    if result["per_leg"]["histogram"] != result["edge_hist"]:
        raise ValueError("time bins and half pair counts disagree")
    if complete and ticks == N:
        result.update(harmonics(samples, rpm))
        result["steady_rms_dq_a"] = float(
            np.sqrt(np.mean([(x[2] - field) ** 2 + (x[3] - 4) ** 2 for x in rows[300:]]))
        )
    return inputs, rows, events, audit, samples, result


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    src = reviewed(TEXT, f"Wang {w.DOI} §§3–4, Fig.7 and Eqs12,13,22,23", SHA)
    proposal = spec(src)
    model = compile_model(proposal, src)
    runs, streams = {}, {}
    for speed, field in ((8000, 0.0), (13000, 0.0), (13000, -13.0)):
        for advance in (False, True):
            for mode in MODES:
                key = f"r{speed}_{'fw' if field else 'zero'}_{'future' if advance else 'k'}_{mode}"
                inputs, rows, events, audit, samples, run = simulate(
                    model, speed, mode, advance, N, field
                )
                run["receipt"], _, _ = replay(root / key, TEXT, src, proposal, inputs)
                np.savetxt(
                    root / key / "independent.csv",
                    audit,
                    delimiter=",",
                    comments="",
                    header="k,v_alpha,v_beta,request_error_v,plant_error_a,e_a,e_b,e_c",
                )
                runs[key] = run
                streams[key] = archive_stream(
                    root,
                    key,
                    COLUMNS,
                    rows,
                    "Half start. Request applies next half after radial limit. Endpoints after T. "
                    "Stop at first half containing a sampled over-current.",
                )
                streams[key + "_edges"] = archive_stream(
                    root,
                    key + "_edges",
                    SEGMENTS,
                    events,
                    "Gate dwell starting at time. resolved_transition counts changed upper legs "
                    "on entry including carrier boundaries. End currents after duration.",
                )
                streams[key + "_phase"] = archive_stream(
                    root,
                    key + "_phase",
                    "time_s ia_a",
                    [[j * T / 40, x] for j, x in enumerate(samples)],
                    "Uniform samples reconstructed analytically from native RK4 edge states.",
                )
    good = [r for r in runs.values() if r["status"] == "complete"]
    settings = dict(
        motor=asdict(w.MOTOR),
        bus_v=w.BUS,
        carrier_s=2 * T,
        sampling_s=T,
        initial_angle_rad=PHASE,
        ticks=N,
        stop_a=19.3,
        rk4_steps_per_dwell=16,
        timing="Command k latches at k+1. 1→0→1 carrier. k and future reference hypotheses. "
        "id=0 or separate −13 A field weakening. Initial i=id. Preload from Eq12 at iq=0. "
        "iq target 0/2/4 A at ticks 0/100/250. 540 V is an assumed DC bus.",
        measurement="Histograms count complete carriers only. Sum all actual edges, with initial "
        "state free and no forced reset. Harmonics 2–40 of phase A at 400 kHz, ticks 300:600. "
        "Broadband excludes DC, fundamental and Nyquist. No THD comparison to author data.",
        guard="Select conventional for both halves at a predicted highest-leg rank change. "
        "No unknown future sample used. band_off instead complements only the middle comparator.",
        pulse_audit="Per-leg widths between observed changes, excluding open first and last. "
        "1 µs threshold is a sensitivity test. Simultaneous transitions count each leg.",
        original_binding="benchmarks/wang_pwm_split.py",
        original_sha256=digest(w.__file__),
    )
    checks = dict(
        native=all(
            r["plant_error_a"] < 1e-7 and r["request_error_v"] < 1e-8 for r in runs.values()
        ),
        means=all(r["mean_error_v"] < 1e-9 for r in runs.values() if r["mode"] != "band_on"),
        bad_band=all(r["mean_error_v"] > 10 for r in runs.values() if r["mode"] == "band_on"),
        rank_crossing=any("8" in r["edge_hist"] for r in good if r["mode"] == "complement"),
        guarded=all(
            r["edge_hist"] == {"6": N // 2}
            and r["total_edges"] == 3 * N
            and r["fallback_halves"] > 0
            for r in good
            if r["mode"] == "guarded"
        ),
        per_leg=all(r["per_leg"]["not_two_per_leg"] == 0 for r in good if r["mode"] == "standard")
        and all(r["per_leg"]["not_two_per_leg"] > 0 for r in good if r["mode"] == "guarded"),
        high_speed_block=all(
            r["status"] == "norm_stop"
            for r in runs.values()
            if r["rpm"] == 13000 and not r["id_ref_a"]
        ),
        complete=all(
            runs[k]["status"] == "complete"
            for k in (
                "r8000_zero_future_guarded",
                "r13000_fw_future_guarded",
                "r8000_zero_k_standard",
                "r13000_fw_future_standard",
            )
        ),
    )
    return publish(
        root,
        __file__,
        w.DOI,
        runs,
        streams,
        settings,
        [
            "Duty convention and exact angle/EMF epochs are hypotheses. Guard is independent.",
            "Real bus, field weakening, edge timing, sampling and spectral window unknown.",
            "A six-edge candidate is not evidence of lower distortion or of author implementation.",
        ],
        checks,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    raise SystemExit(run(parser.parse_args().output))
