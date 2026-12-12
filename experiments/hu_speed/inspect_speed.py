"""Recover sampling, speed PI, commands and physical acceptance from raw endpoints.

The verifier uses discrete arrays rather than the producer's sensor, speed PI
or integration callbacks. Only the declared contract and parent references are shared.
"""

import math

import numpy as np
from protocol import (
    CFG,
    CONTRACT,
    FOLLOWUP,
    PERIOD,
    SPEC,
    STRIDE,
    WINDOW,
    check,
    motion_case,
    sha,
    stem,
    trials,
)

# isort: split
from audit import MapCheck, Reference, audit_physics, close, pulse_metrics, words, worst
from common import read


def measurements(z, setup, profile, zero, ref):
    time = z["t_s"]
    if profile == "ideal":
        close(z["sample_s"], time, 1e-15, "sample time")
        return {key: z[key] for key in ("id_a", "iq_a", "theta_rad", "speed_rad_s", "bus_v")}

    # Sample from the physical endpoint before the selected half-carrier starts.
    halves = z["edge_half"]
    aperture = np.maximum(0, 2 * np.arange(len(time)) - int(profile in ("lag", "predict")))
    slots = np.searchsorted(halves, aperture)
    times = np.r_[0.0, z["edge_end_s"]][slots]
    close(times, aperture * PERIOD / 2, 2e-14, "feedback aperture")
    close(z["sample_s"], times, 2e-14, "sensor latency")
    angle = np.r_[math.radians(setup["angle_deg"]), z["edge_theta_rad"]][slots]
    turn = 2 ** SPEC["encoder_bits"]
    enc = np.rint(angle * turn / (2 * np.pi)).astype(np.int64) % turn
    close(z["encoder"], enc, 0, "encoder counts")
    decoded = enc * (2 * np.pi / turn)
    speed = np.full(len(time), setup["initial_rad_s"], dtype=float)
    diff = np.diff(np.unwrap(decoded), prepend=decoded[0])
    span = np.cumsum(diff)
    speed[STRIDE:] = (span[STRIDE:] - span[:-STRIDE]) / (times[STRIDE:] - times[:-STRIDE])
    levels = 2 ** SPEC["adc_bits"]
    ia, ib = (np.r_[0.0, z["edge_i" + phase + "_a"]][slots] for phase in "ab")
    v = np.r_[CFG["bus_v"], z["edge_vdc_v"]][slots]
    scale = levels / (2 * SPEC["current_range_a"])
    a, b = np.clip(np.rint(np.array([ia, ib]) * scale), -levels // 2, levels // 2 - 1)
    u = np.clip(np.rint(v * levels / SPEC["bus_fullscale_v"]), 0, levels - 1)
    for key, expected in (("adc_a", a), ("adc_b", b), ("adc_bus", u)):
        close(z[key], expected, 0, key + " codes")
    ab = (a + 1j * (a + 2 * b) / math.sqrt(3)) / scale
    measured = ab * np.exp(-1j * (zero + CFG["pole_pairs"] * decoded))
    if profile == "predict":
        phases = np.exp(2j * np.pi * np.arange(3) / 3)
        counts = np.column_stack([z["u1" + p][:-1] for p in "abc"])
        bus = u[1:] * SPEC["bus_fullscale_v"] / levels
        vector = 2 / 3 * bus * (counts @ phases) / CFG["counter_levels"]
        voltage = vector * np.exp(-1j * (zero + CFG["pole_pairs"] * decoded[1:]))
        measured[1:] = ref.g * measured[1:] + ref.b * voltage + ref.d
        decoded[1:] += speed[1:] * (time[1:] - times[1:])
    return dict(
        id_a=measured.real,
        iq_a=measured.imag,
        theta_rad=decoded,
        speed_rad_s=speed,
        bus_v=u * SPEC["bus_fullscale_v"] / levels,
    )


def command_trace(setup, seen_speed):
    """Independent two-degree-of-freedom PI with the registered torque limiter."""
    alpha = SPEC["alpha_rad_s"]
    gain = SPEC["J_kg_m2"] * alpha
    kt = 1.5 * CFG["pole_pairs"] * CFG["flux_wb"]
    limit = kt * CFG["reference_limit_a"]
    setpoint = setup["initial_rad_s"] + setup["increment_rad_s"] * (
        np.arange(SPEC["speed_ticks"]) >= SPEC["step_tick"]
    )
    previous_integral = gain * setup["initial_rad_s"]
    refs = []
    for tick in range(0, len(setpoint), STRIDE):
        w = seen_speed[tick]
        request = previous_integral + gain * (setpoint[tick] - 2 * w)
        torque = min(limit, max(-limit, request))
        previous_integral += WINDOW * alpha * (gain * (setpoint[tick] - w) + torque - request)
        refs.append(torque / kt)
    return setpoint, np.repeat(refs, STRIDE)[: len(setpoint)]


def score_speed(z, targets, phase_ok):
    gate = SPEC["speed_score"]
    n = gate["tail_ticks"]
    speed = np.r_[z["speed_rad_s"][1:], z["edge_speed_rad_s"][-1]]
    error = (speed - targets)[-n:]
    peak = worst(error)
    rms = float(np.sqrt(np.mean(error**2)))
    iq = z["ref_q_a"][z["edge_half"] // 2]
    tracking = z["edge_id_a"] + 1j * (z["edge_iq_a"] - iq)
    tail = z["edge_half"] >= 2 * (len(targets) - n)
    speed_ok = rms <= gate["rms_max_rad_s"] and peak <= gate["peak_max_rad_s"]
    return dict(
        speed_rms_rad_s=rms,
        speed_peak_rad_s=peak,
        speed_pass=bool(speed_ok),
        joint_pass=bool(speed_ok and phase_ok),
        ripple_late_a=worst(tracking[tail]),
        speed_goal_rad_s=float(targets[-1]),
    )


def inspect_case(z, trial, table):
    name, task, profile, _ = trial
    setup = SPEC["fixtures"][name]
    case = motion_case(trial)
    total = (
        SPEC["speed_ticks"]
        if task == "speed"
        else sum(CFG[k] for k in ("pre_ticks", "pulse_ticks", "recovery_ticks"))
    )
    close(z["t_s"], PERIOD * np.arange(total), 1e-14, "control times")
    physical = audit_physics(z, case, table, setup)
    hz = CFG["pole_pairs"] * setup["initial_rad_s"] / (2 * math.pi)
    # Neither registered law uses PI tuning or back-calculation.
    ref = Reference(CFG, hz, 1, "hu_dual" if task == "speed" else "hu_return_edge", 0.0)
    observed = measurements(z, setup, profile, table.zero, ref)
    for key, expected in observed.items():
        close(z["seen_" + key], expected, 3e-10, "measured " + key)
    if task == "speed":
        goal, current = command_trace(setup, observed["speed_rad_s"])
        metrics = score_speed(z, goal, physical["phase_review_pass"])
    else:
        current = None
        metrics = pulse_metrics(z, case)
    words({**z, **observed}, ref, case, table.zero, setup=setup, speed_command=current)
    feedback_error = (observed["id_a"] - z["id_a"]) + 1j * (observed["iq_a"] - z["iq_a"])
    return {
        **physical,
        **metrics,
        "max_feedback_error_a": worst(feedback_error),
        "max_estimator_error_rad_s": worst(observed["speed_rad_s"] - z["speed_rad_s"]),
    }


def inspect(folder, sources):
    manifest = read(folder / "manifest.json")
    check(manifest["contract"] == sha(CONTRACT), "contract hash")
    check(manifest["followup"] == sha(FOLLOWUP), "diagnostics contract hash")
    files = manifest["files"]
    check(len(files) == len(list(trials())), "unexpected case count")
    table = MapCheck(sources / "plant.json.gz", CFG)
    rows, pairs, previous = [], [], {}
    for trial in trials():
        name, task, profile, n = trial
        key = stem(trial)
        trace = key + ".npz"
        stop = key + ".json"
        stopped = stop in files
        if stopped:
            trace = stop
        path = folder / trace
        check(trace in files and sha(path) == files[trace], "missing or changed " + trace)
        row = dict(
            fixture=name, task=task, profile=profile, refinement=n, trace=trace, sha256=files[trace]
        )
        if stopped:
            # A claimed solver-domain stop must recur at the same attempted state.
            import tempfile
            from pathlib import Path

            from simulate import expose_table
            from study import run_trial

            with tempfile.TemporaryDirectory() as tmp:
                local = Path(tmp)
                expose_table(sources / "plant.json.gz", local / "map.json", CFG)
                repeated, digest = run_trial(
                    trial, sources=sources, folder=local, table=local / "map.json"
                )
                check(repeated == trace and digest == files[trace], "false domain stop")
            row.update(status="domain_stop", joint_pass=False, detail=read(path))
        else:
            with np.load(path, allow_pickle=False) as raw:
                z = dict(raw)
            row.update(status="complete", **inspect_case(z, trial, table))
        if n == 1:
            previous = row
        else:
            pair = dict(
                trace=trace,
                consistent=previous["joint_pass"] == row["joint_pass"],
                both_pass=previous["joint_pass"] and row["joint_pass"],
            )
            if previous["status"] == row["status"] == "complete":
                with np.load(folder / previous["trace"], allow_pickle=False) as coarse:
                    pair["max_speed_delta_rad_s"] = worst(coarse["speed_rad_s"] - z["speed_rad_s"])
                    pair["max_iq_delta_a"] = worst(coarse["iq_a"] - z["iq_a"])
            pairs.append(pair)
        rows.append(row)
    return dict(
        schema=SPEC["schema"],
        evidence_level=SPEC["evidence_level"],
        contract_sha256=sha(CONTRACT),
        followup_sha256=sha(FOLLOWUP),
        cases=rows,
        refinement=pairs,
    )
