"""Reconstruct each slice, the sensor pipeline, speed commands and mechanical verdicts."""

import math
from functools import partial

import numpy as np
from design import (
    CFG,
    CONTRACT,
    DESIGN,
    FIRST,
    GATE,
    LONG,
    PERIOD,
    SPEC,
    START,
    STRIDE,
    WINDOW,
    check,
    extension,
    fixture,
    inertia,
    offsets,
    policy_case,
    primary,
    read,
    score_windows,
    sha,
    stem,
    steps,
)
from screen import screen

# isort: split
from audit import MapCheck, Reference, audit_physics, close, map_values, words, worst
from common import same_report
from inspect_speed import measurements


def field(table, theta, dq, *, shifts):
    # Independent B-spline per slice, returning the flux vector to the central frame.
    check(worst(dq.real) <= 0.6 + 1e-12 and worst(dq.imag) <= 1.5 + 1e-12, "central field domain")
    result = np.zeros((len(dq), 6))
    for deg in shifts:
        rot = np.exp(4j * math.radians(deg))
        values = map_values(table, theta + math.radians(deg), dq / rot)
        flux = rot * (values[:, 0] + 1j * values[:, 1])
        values[:, 0], values[:, 1] = flux.real, flux.imag
        result += values
    return result / len(shifts)


def inputs(z, key):
    s = fixture(key)
    count = steps(key)
    noise = np.zeros((count, 4), dtype=np.int64)
    load = np.full(count, s["load_nm"])
    source = z
    if key == "holdout":
        noise = np.random.default_rng(s["noise_seed"]).integers(-1, 2, size=(count, 4))
        noise[0] = 0
        ms = np.arange(count) * PERIOD * 1000
        load[(ms >= s["pulse_start_ms"]) & (ms < s["pulse_end_ms"])] += s["pulse_nm"]
        # The last endpoint of the previous carrier's first half supplies sample k.
        indices = np.flatnonzero(np.diff(z["edge_half"]) == 1)[::2][: count - 1]
        change = dict(
            edge_ia_a=2 * SPEC["current_range_a"] / 2 ** SPEC["adc_bits"],
            edge_ib_a=2 * SPEC["current_range_a"] / 2 ** SPEC["adc_bits"],
            edge_vdc_v=SPEC["bus_fullscale_v"] / 2 ** SPEC["adc_bits"],
            edge_theta_rad=math.tau / 2 ** SPEC["encoder_bits"],
        )
        source = dict(z)
        for i, (col, scale) in enumerate(change.items()):
            source[col] = z[col].copy()
            source[col][indices] += noise[1:, i] * scale
    for i, col in enumerate(["a", "b", "bus", "encoder"]):
        close(z["noise_" + col], noise[:, i], 0, "noise " + col)
    close(z["load_nm"], load, 1e-14, "signed load")
    return source, load


def command(setup, policy, seen, table, nominal):
    alpha = SPEC["alpha_rad_s"]
    k = SPEC["J_kg_m2"] * alpha
    kt = 1.5 * CFG["pole_pairs"] * CFG["flux_wb"]
    ticks = np.arange(len(seen["theta_rad"]))
    goal = setup["initial_rad_s"] + setup["increment_rad_s"] * (ticks >= SPEC["step_tick"])
    # Only the nominal geometry is known to the controller, including in the holdout.
    theta = seen["theta_rad"][::STRIDE]
    ff = np.zeros(len(theta))
    if policy == "feedforward":
        ff = -field(table, theta, np.zeros(len(theta), dtype=complex), shifts=nominal)[:, 3]
    integral = k * setup["initial_rad_s"]
    ref = []
    for j, w in enumerate(seen["speed_rad_s"][::STRIDE]):
        err = goal[j * STRIDE] - w
        requested = integral + k * (err - w) + ff[j]
        torque = np.clip(requested, -kt * CFG["reference_limit_a"], kt * CFG["reference_limit_a"])
        ref.append(torque / kt)
        integral += alpha * WINDOW * (k * err + torque - requested)
    return goal, np.repeat(ref, STRIDE), np.repeat(ff, STRIDE)


def mechanics(z, setup, table, shifts, j, load):
    theta = np.r_[math.radians(setup["angle_deg"]), z["edge_theta_rad"]]
    w = np.r_[setup["initial_rad_s"], z["edge_speed_rad_s"]]
    t0 = field(table, theta[:1], np.zeros(1, complex), shifts=shifts)[0, 3]
    torque = np.r_[t0, z["edge_torque_nm"]]
    force = (torque[1:] + torque[:-1]) / 2 - load[z["edge_half"] // 2] - 1e-5 * (w[1:] + w[:-1]) / 2
    work = np.cumsum(force * np.diff(theta))
    residual = worst(work - 0.5 * j * (w[1:] ** 2 - w[0] ** 2))
    check(residual <= 1e-7, "shaft work")
    travel = np.degrees(theta[0] - theta[1:])
    hit = np.flatnonzero((travel >= 15) | (w[1:] >= 0))
    event = ("reversal" if w[1 + hit[0]] >= 0 else "pitch") if len(hit) else "timeout"
    edge_ends = np.r_[np.flatnonzero(np.diff(z["edge_half"] // 2)), len(travel) - 1]
    return dict(
        work_residual_j=residual,
        travel_deg=float(travel[-1]),
        event=event,
        event_ms=float(z["edge_end_s"][hit[0]] * 1000) if len(hit) else None,
        monotone=bool(np.all(w < 0)),
        late_deg=float(travel[-1] - travel[edge_ends[START]]),
    )


def audit(z, trial, table):
    key, count, mass, policy, _ = trial
    s = fixture(key)
    case = policy_case(trial)
    actual = offsets(count) * s.get("spacing_scale", 1)
    j = inertia(mass)
    sensor, load = inputs(z, key)
    physical = audit_physics(
        z,
        case,
        table,
        s,
        field_reference=partial(field, shifts=actual),
        inertia=j,
        load_by_tick=load,
    )
    hz = CFG["pole_pairs"] * s["initial_rad_s"] / math.tau
    ref = Reference(CFG, hz, 1, "hu_dual", 0.0)
    seen = measurements(sensor, s, s["profile"], table.zero, ref)
    for col, a in seen.items():
        close(z["seen_" + col], a, 3e-10, "sensor " + col)
    goal, iq, ff = command(s, policy, seen, table, offsets(count))
    close(z["reference_rad_s"], goal, 1e-13, "speed step")
    close(z["feedforward_nm"], ff, 3e-12, "nominal cogging command")
    words({**z, **seen}, ref, case, table.zero, setup=s, speed_command=iq)
    motion = mechanics(z, s, table, actual, j, load)
    speed = np.r_[z["speed_rad_s"][1:], z["edge_speed_rad_s"][-1]]
    error = speed - goal
    peak, rms, idx = score_windows(error[START:])
    ends = error[START:FIRST]
    peak41 = worst(ends)
    rms41 = float(np.sqrt(np.mean(ends**2)))
    edge_tick = z["edge_half"] // 2
    phase41 = worst(np.vstack([z["edge_i" + p + "_a"][edge_tick < FIRST] for p in "abc"]))
    speed_pass = rms41 <= GATE["rms_max_rad_s"] and peak41 <= GATE["peak_max_rad_s"]
    joint = bool(speed_pass and phase41 < CFG["phase_peak_review_a"])
    long_pass = None
    if len(error) == LONG:
        long_pass = bool(
            joint
            and motion["monotone"]
            and motion["late_deg"] >= 90
            and physical["phase_review_pass"]
            and peak <= GATE["peak_max_rad_s"]
            and rms <= GATE["rms_max_rad_s"]
        )
    return dict(
        **physical,
        **motion,
        peak_phase_41_a=phase41,
        speed_pass=bool(speed_pass),
        joint_pass=joint,
        extended_pass=long_pass,
        speed_rms_rad_s=rms41,
        speed_peak_rad_s=peak41,
        worst_rms_rad_s=rms,
        worst_peak_rad_s=peak,
        worst_window_start_ms=(idx + START + 1) * PERIOD * 1000,
        windows=len(error) - FIRST + 1,
    )


def review(folder, trials, files, table):
    cases = []
    check(len(files) == len(trials), "unexpected manifest length")
    for t in trials:
        key, count, mass, mode, n = t
        trace = stem(t) + ".npz"
        check(trace in files and sha(folder / trace) == files[trace], "missing or changed " + trace)
        with np.load(folder / trace, allow_pickle=False) as z:
            result = audit(dict(z), t, table)
        cases.append(
            dict(
                key=key,
                packets=count,
                mass_kg=mass,
                inertia_kg_m2=inertia(mass),
                policy=mode,
                refinement=n,
                trace=trace,
                sha256=files[trace],
                **result,
            )
        )
    return cases


def select(cases, grid):
    valid = {r["key"] for r in grid["shortlist"] if r["extended"] == "open"}
    choices = []
    for i in range(0, len(cases), 2):
        rows = cases[i : i + 2]
        c = rows[0]
        if c["key"] in valid and all(
            r["joint_pass"] and r["monotone"] and r["event"] == "pitch" for r in rows
        ):
            choices.append(
                dict(
                    key=c["key"],
                    packets=c["packets"],
                    mass_kg=c["mass_kg"],
                    policy=c["policy"],
                    rms=max(r["speed_rms_rad_s"] for r in rows),
                )
            )
    return min(
        choices,
        key=lambda r: (r["mass_kg"], r["packets"], r["rms"], r["policy"] != "pi"),
        default=None,
    )


def inspect_primary(folder, sources):
    grid = screen(sources)
    same_report(grid, read(folder / "screen.json"))
    data = read(folder / "primary.json")
    check(data["contract"] == sha(CONTRACT), "experiment contract")
    table = MapCheck(sources / "plant.json.gz", CFG)
    cases = review(folder, list(primary(grid)), data["files"], table)
    return dict(cases=cases, chosen=select(cases, grid))


def inspect_all(folder, sources):
    result = inspect_primary(folder, sources)
    selection = read(folder / "selection.json")
    same_report(result, selection)
    extra = read(folder / "extended.json")
    check(extra["selection"] == sha(folder / "selection.json"), "selection changed")
    chosen = result["chosen"]
    long = review(
        folder, list(extension(chosen)), extra["files"], MapCheck(sources / "plant.json.gz", CFG)
    )
    for r in long:
        if r["key"] != "nominal":
            continue
        parent = folder / (
            chosen["key"] + "-" + chosen["policy"] + "-n" + str(r["refinement"]) + ".npz"
        )
        with (
            np.load(parent, allow_pickle=False) as before,
            np.load(folder / r["trace"], allow_pickle=False) as after,
        ):
            for k in before.files:
                check(np.array_equal(after[k][: len(before[k])], before[k]), "nominal prefix " + k)
    return dict(
        schema=DESIGN["schema"],
        evidence_level=DESIGN["evidence_level"],
        contract=sha(CONTRACT),
        screen=sha(folder / "screen.json"),
        chosen=chosen,
        cases=result["cases"] + long,
    )
