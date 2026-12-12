"""Independent checks of the native records, using the previous Python audit."""

import hashlib
import math
from dataclasses import asdict, replace
from functools import partial

import numpy as np
from paired import CFG, PLAN, START, TICKS, Response, cells, check, offsets

# isort: split
from audit import Reference, audit_physics, close, words, worst
from audit_design import command, field, mechanics
from design import score_windows
from inspect_speed import measurements


class ControllerCheck(Reference):
    def issued(self, x, target):
        # No extra previous-error state in the PI realization.
        return super().issued(x[[0, 1, 3]] if self.mode == "pi" else x, target)


def bandwidth(direction, tune):
    hz = direction * 36 / math.tau
    check(math.isfinite(tune) and tune > 0, "positive finite PI gain")
    pi, hu = [ControllerCheck(CFG, hz, 1, mode, tune).bandwidth() for mode in ("pi", "hu_dual")]
    check(abs(pi / hu - 1) <= 0.001, "unmatched current bandwidth")
    return dict(pi_hz=pi, hu_hz=hu, tune_rad_s=tune)


def sensor_input(z, c):
    k = np.arange(TICKS)
    noise = np.random.default_rng(c.seed).integers(-1, 2, size=(TICKS, 4))
    noise[0] = 0
    actual = dict(z)
    indices = np.flatnonzero(np.diff(z["edge_half"]) == 1)[::2][:-1]
    check(len(indices) == TICKS - 1, "apertures")
    for i, (col, key, step) in enumerate(
        [
            ("a", "ia_a", 4 / 4096),
            ("b", "ib_a", 4 / 4096),
            ("bus", "vdc_v", 16 / 4096),
            ("encoder", "theta_rad", math.tau / 262144),
        ]
    ):
        close(z["noise_" + col], noise[:, i], 0, "sensor seed " + col)
        f = "edge_" + key
        actual[f] = z[f].copy()
        actual[f][indices] += noise[1:, i] * step
    ms = k // 20
    load = c.direction * np.select(
        [(ms >= 61) & (ms < 86), (ms >= 361) & (ms < 386)], [0.045, -0.015], default=0.030
    )
    close(z["load_nm"], load, 1e-14, "reversing load")
    return actual, load


def response_command(c, speed):
    # Independent positional PI with explicit tracking anti-windup.
    check(c.outer == "pi" and c.packets == 3 and c.alpha_i in (100, 200), "disturbance design")
    gain = 0.002 * 100
    kp = 0.002 * (100 + c.alpha_i)
    kt = 1.5 * 4 * CFG["flux_wb"]
    goal = c.direction * (9.0 + (np.arange(TICKS) >= 20))
    integral = c.direction * 0.002 * c.alpha_i * 9
    ref = []
    for i, w in enumerate(speed[::20]):
        desired = goal[20 * i]
        raw = integral + gain * desired - kp * w
        torque = np.clip(raw, -0.88 * kt, 0.88 * kt)
        ref.append(torque / kt)
        integral += 0.001 * c.alpha_i * (gain * (desired - w) + torque - raw)
    return goal, np.repeat(ref, 20), np.zeros(TICKS)


def inputs(c, z, table, tune):
    s = c.setup
    ref = ControllerCheck(CFG, 4 * s["initial_rad_s"] / math.tau, 1, c.inner, tune)
    captured, load = sensor_input(z, c)
    seen = measurements(captured, s, "predict", table.zero, ref)
    for k, v in seen.items():
        close(z["seen_" + k], v, 3e-10, "sensor " + k)
    # Keep the independent unwrap check above. Over a full turn, subtracting
    # large cumulative floating angles loses digits. Count whole encoder lines
    # for the 20-sample speed difference before converting once to radians.
    code = z["encoder"].astype(np.int64)
    jumps = np.diff(code)
    lines = np.cumsum(np.r_[0, jumps - 262144 * np.rint(jumps / 262144).astype(np.int64)])
    aperture = np.maximum(np.arange(TICKS) - 0.5, 0) * 50e-6
    speed = np.full(TICKS, s["initial_rad_s"], dtype=float)
    speed[20:] = (lines[20:] - lines[:-20]) * math.tau / (262144 * (aperture[20:] - aperture[:-20]))
    close(speed, seen["speed_rad_s"], 3e-10, "encoder unwrap")
    seen["speed_rad_s"] = speed
    if isinstance(c, Response):
        goal, iq, ff = response_command(c, speed)
    else:
        goal, iq, ff = command(s, c.outer, seen, table, offsets(c.packets))
    close(z["reference_rad_s"], goal, 1e-13, "speed reference")
    close(z["feedforward_nm"], ff, 3e-12, "speed FF")
    words({**z, **seen}, ref, c.case, table.zero, setup=s, speed_command=iq)
    return load


def ends(z):
    return np.r_[np.flatnonzero(np.diff(z["edge_half"] // 2)), len(z["edge_half"]) - 1]


def gate(speed, goal, phase):
    err = speed[START:] - goal[START:]
    peak, rms, first = score_windows(err)
    return dict(
        worst_rms_rad_s=rms,
        worst_peak_rad_s=peak,
        worst_start_tick=int(START + first),
        peak_tick=START + int(np.argmax(abs(err))),
        peak_phase_a=phase,
        speed_pass=bool(rms <= 0.12 and peak <= 0.20),
        phase_review_pass=bool(phase < 0.95),
    )


def trace(z):
    # Lossless PWM words plus true physical tick endpoints, not controller estimates.
    ix = ends(z)
    check(len(ix) == TICKS, "incomplete trace")
    first = np.r_[0, ix[:-1] + 1]
    current = np.maximum.reduce([abs(z["edge_i" + p + "_a"]) for p in "abc"])
    record = {k: z[k].astype("<u2") for k in ("u1a", "u1b", "u1c", "u2a", "u2b", "u2c")}
    record.update(
        speed=z["edge_speed_rad_s"][ix],
        phase=np.maximum.reduceat(current, first),
        id=z["edge_id_a"][ix],
        iq=z["edge_iq_a"][ix],
        ref=z["ref_q_a"][::20],
        bus=z["edge_vdc_v"][ix],
        torque=z["edge_torque_nm"][ix],
        theta=z["edge_theta_rad"][ix],
        ff=z["feedforward_nm"][::20],
        winding=z["edge_tw_c"][ix],
    )
    return record


def score(c, record):
    for k, v in record.items():
        check(
            v.shape == ((681,) if k in ("ff", "ref") else (TICKS,)) and np.isfinite(v).all(),
            "bad record " + k,
        )
    goal = np.full(TICKS, c.direction * 10.0)
    goal[:20] = c.direction * 9.0
    q = record["iq"] - np.repeat(record["ref"], 20)
    metrics = gate(record["speed"], goal, float(max(record["phase"])))
    error = record["speed"][START:] - goal[START:]
    # Independently enumerate all windows from physical endpoints.
    windows = np.lib.stride_tricks.sliding_window_view(error, 200)
    max_rms = float(np.sqrt(np.max(np.mean(windows**2, axis=1))))
    check(
        windows.shape == (12801, 200) and abs(max_rms - metrics["worst_rms_rad_s"]) < 1e-12,
        "sliding windows",
    )
    return dict(
        **metrics,
        current_rms_a=float(np.sqrt(np.mean((record["id"] ** 2 + q**2)[START:]))),
        late_deg=float(c.direction * math.degrees(record["theta"][-1] - record["theta"][START])),
        windows=len(windows),
        min_bus_end_v=float(min(record["bus"])),
        peak_phase_tick=int(np.argmax(record["phase"])),
    )


def audit(c, z, table, tune):
    bw = bandwidth(c.direction, tune)
    load = inputs(c, z, table, tune)
    physics = audit_physics(
        z,
        c.case,
        table,
        c.setup,
        field_reference=partial(field, shifts=c.shifts),
        load_by_tick=load,
    )
    work = mechanics(z, c.setup, table, c.shifts, 0.002, load)["work_residual_j"]
    record = trace(z)
    metrics = score(c, record)
    check(metrics["peak_phase_a"] == physics["peak_phase_a"], "phase evidence")
    ok = bool(np.all(z["edge_speed_rad_s"] * c.direction > 0))
    passed = bool(
        ok and metrics["late_deg"] >= 360 and metrics["speed_pass"] and metrics["phase_review_pass"]
    )
    return {
        "key": c.key,
        **asdict(c),
        **bw,
        **physics,
        **metrics,
        "work_residual_j": work,
        "monotone": ok,
        "passed": passed,
    }, record


def anchor(c, z, baseline):
    count = c.anchor

    def signals(r):
        idx = ends(r)[:count]
        speed = r["edge_speed_rad_s"][idx]
        phase = max(worst(r["edge_i" + p + "_a"][: idx[-1] + 1]) for p in "abc")
        return speed, gate(speed, r["reference_rad_s"][:count], phase)

    w, new = signals(z)
    old_w, old = signals(baseline)
    dw = worst(w - old_w)
    di = abs(new["peak_phase_a"] - old["peak_phase_a"])
    same = all(old[k] == new[k] for k in ("speed_pass", "phase_review_pass"))
    diffs = np.flatnonzero(
        np.logical_or.reduce(
            [z[k][:count] != baseline[k] for k in ("adc_a", "adc_b", "adc_bus", "encoder")]
        )
    )
    return dict(
        key=c.key,
        ticks=count,
        reference=old,
        accelerated=new,
        max_speed_delta_rad_s=dw,
        peak_delta_a=di,
        first_code_difference=int(diffs[0]) if len(diffs) else None,
        passed=bool(same and dw <= 0.01 and di <= 0.03),
    )


def raw_hashes(z):
    return {
        k: [a.dtype.str, len(a), hashlib.sha256(a.tobytes()).hexdigest()]
        for k, a in sorted(z.items())
    }


METRICS = ("worst_rms_rad_s", "current_rms_a", "copper_energy_j", "peak_phase_a")


def effect(a, b):
    diff = [b[i] - a[i] for i in range(2)]
    spread = abs(a[0] - a[1]) + abs(b[0] - b[1])
    resolved = diff[0] * diff[1] > 0 and min(map(abs, diff)) > spread + 1e-10
    direction = ("lower" if diff[1] < 0 else "higher") if resolved else "uncertain"
    return dict(deltas=diff, spread=spread, direction=direction)


def compare(rows):
    by = {r["key"]: r for r in rows}
    matrix = cells()
    check(
        len(by) == len(rows) == len(matrix) and set(by) == {c.key for c in matrix},
        "missing/duplicate pairs",
    )

    def pair(c):
        return [by[replace(c, n=n).key] for n in (1, 2)]

    result = []
    for c in matrix:
        for axis in ("packets", "outer", "inner"):
            base, variant = PLAN["axes"][axis]
            if c.n != 2 or getattr(c, axis) != base:
                continue
            a, b = pair(c), pair(replace(c, **{axis: variant}))
            metrics = {k: effect([r[k] for r in a], [r[k] for r in b]) for k in METRICS}
            result.append(
                dict(
                    axis=axis,
                    a=a[1]["key"],
                    b=b[1]["key"],
                    baseline_pass=all(r["passed"] for r in a),
                    variant_pass=all(r["passed"] for r in b),
                    metrics=metrics,
                )
            )
    check(len(result) == 96, "pair count")
    return result
