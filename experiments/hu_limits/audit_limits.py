"""Independent replay of the measured-angle controller, bridge and mechanical work tests."""

import math
import tempfile
from pathlib import Path

import numpy as np
from envelope import continuation, launch, load_map
from limits_config import (
    CFG,
    CONDITIONS,
    CONTRACT,
    FIX,
    PLAN,
    SPEC,
    STRIDE,
    WINDOW,
    case,
    check,
    read,
    sha,
    stem,
    trials,
)
from speed_window import WINDOW_CONTRACT, window_checks

# isort: split
from audit import MapCheck, Reference, audit_physics, close, words, worst
from inspect_speed import measurements, score_speed


def command(setup, policy, seen, table):
    """Rebuild PI from sensor history and independently interpolated table values."""
    alpha = SPEC["alpha_rad_s"]
    gain = SPEC["J_kg_m2"] * alpha
    kt = 1.5 * CFG["pole_pairs"] * CFG["flux_wb"]
    limit = kt * CFG["reference_limit_a"]
    ticks = np.arange(SPEC["speed_ticks"])
    goal = setup["initial_rad_s"] + setup["increment_rad_s"] * (ticks >= SPEC["step_tick"])
    integral = gain * setup["initial_rad_s"]
    refs, feed = [], []
    angles = np.rad2deg(seen["theta_rad"][::STRIDE]) % 90
    # audit_field.MapCheck uses a B-spline collocation reference, separate
    # from the producer's one-dimensional periodic CubicSpline.
    unloaded = table.spline(angles)[:, 1, 1, 3]
    for j, k in enumerate(range(0, len(goal), STRIDE)):
        w = seen["speed_rad_s"][k]
        extra = -unloaded[j] if policy == "feedforward" else 0.0
        request = integral + gain * (goal[k] - 2 * w) + extra
        applied = min(limit, max(-limit, request))
        integral += alpha * WINDOW * (gain * (goal[k] - w) + applied - request)
        refs.append(applied / kt)
        feed.append(extra)
    return goal, np.repeat(refs, STRIDE), np.repeat(feed, STRIDE)


def shaft(z, setup, table):
    """Direct line integral including friction and load, across reversals as well."""
    angle = np.r_[math.radians(setup["angle_deg"]), z["edge_theta_rad"]]
    w = np.r_[setup["initial_rad_s"], z["edge_speed_rad_s"]]
    first = table.spline(setup["angle_deg"] % 90)[1, 1, 3]
    force = np.r_[first, z["edge_torque_nm"]] - setup["load_nm"] - 1e-5 * w
    work = np.cumsum(0.5 * (force[:-1] + force[1:]) * np.diff(angle))
    error = worst(work - 0.5 * SPEC["J_kg_m2"] * (w[1:] ** 2 - w[0] ** 2))
    check(error <= 1e-7, "mechanical work balance")
    direction = math.copysign(1, setup["increment_rad_s"])
    travel = direction * np.rad2deg(angle[1:] - angle[0])
    record = dict(mechanical_residual_j=error, travel_deg=float(travel[-1]))
    if setup["initial_rad_s"] == 0:
        return dict(**record, event="short_stroke", event_s=None, event_deg=None)
    crossing = np.flatnonzero((travel >= 15) | (w[1:] * direction <= 0))
    idx = int(crossing[0]) if len(crossing) else len(travel) - 1
    event = ("pitch" if travel[idx] >= 15 else "reversal") if len(crossing) else "timeout"
    return dict(
        **record, event=event, event_s=float(z["edge_end_s"][idx]), event_deg=float(travel[idx])
    )


def audit_one(z, trial, table):
    name, policy, _ = trial
    setup = FIX[name]
    raw_case = case(trial)
    physical = audit_physics(z, raw_case, table, setup)
    hz = CFG["pole_pairs"] * setup["initial_rad_s"] / math.tau
    ref = Reference(CFG, hz, 1, "hu_dual", 0.0)
    observed = measurements(z, setup, setup["profile"], table.zero, ref)
    for key, value in observed.items():
        close(z["seen_" + key], value, 3e-10, "measured " + key)
    target, iq, extra = command(setup, policy, observed, table)
    close(z["reference_rad_s"], target, 1e-13, "speed reference")
    close(z["feedforward_nm"], extra, 3e-12, "feedforward command")
    words({**z, **observed}, ref, raw_case, table.zero, setup=setup, speed_command=iq)
    metrics = score_speed(z, target, physical["phase_review_pass"])
    request = np.maximum(np.hypot(z["u1d_v"], z["u1q_v"]), np.hypot(z["u2d_v"], z["u2q_v"]))
    over = request > observed["bus_v"] / math.sqrt(3) + 1e-10
    clamped = np.abs(iq[::STRIDE]) >= CFG["reference_limit_a"] - 1e-10
    return dict(
        **physical,
        **metrics,
        **shaft(z, setup, table),
        voltage_clip_ticks=int(over.sum()),
        iq_limit_updates=int(clamped.sum()),
        peak_feedforward_nm=worst(extra),
    )


def repeat_stop(trial, sources, digest):
    from limits import worker
    from simulate import expose_table

    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp)
        table = local / "plant.json"
        expose_table(sources / "plant.json.gz", table, CFG)
        name, raw = worker(trial, sources=sources, table=table, output=local)
        check(name == stem(trial) + ".json" and raw == digest, "spurious domain stop")


def inspect(folder, sources):
    manifest = read(folder / "manifest.json")
    check(
        manifest["contract"] == sha(CONDITIONS) and manifest["base"] == sha(CONTRACT),
        "contract mismatch",
    )
    files = manifest["files"]
    check(len(files) == len(list(trials())), "wrong case count")
    table = MapCheck(sources / "plant.json.gz", CFG)
    maps = load_map(sources)
    evidence = dict(
        schema=PLAN["schema"],
        evidence_level=PLAN["evidence_level"],
        contract=sha(CONDITIONS),
        window_contract=sha(WINDOW_CONTRACT),
        cases=[],
        pairs=[],
        prefix={},
    )
    for trial in trials():
        name, policy, n = trial
        key = stem(trial)
        stopped = key + ".json" in files
        trace = key + (".json" if stopped else ".npz")
        path = folder / trace
        check(trace in files and sha(path) == files[trace], "missing or changed " + trace)
        row = dict(fixture=name, policy=policy, refinement=n, trace=trace, sha256=files[trace])
        if stopped:
            repeat_stop(trial, sources, files[trace])
            row.update(status="domain_stop", joint_pass=False, detail=read(path))
        else:
            with np.load(path, allow_pickle=False) as npz:
                z = dict(npz)
            row.update(status="complete", **audit_one(z, trial, table))
            if name == "reverse" and n == 2:
                evidence["prefix"][policy] = continuation(maps, z)
        if n == 2:
            coarse = evidence["cases"][-1]
            evidence["pairs"].append(
                dict(
                    fixture=name,
                    policy=policy,
                    both_pass=row["joint_pass"] and coarse["joint_pass"],
                    consistent=row["joint_pass"] == coarse["joint_pass"],
                )
            )
        evidence["cases"].append(row)
    evidence["launch"] = {name: launch(maps, name) for name in PLAN["launches"]}
    evidence["window"] = window_checks(maps)
    return evidence
