"""One-second native plant → generated observer bank → horizon feasibility probe."""

import json
from pathlib import Path

import numpy as np

from experiments.track_f.wrobel.model import (
    FIELDS,
    Mechanics,
    _csv,
    as_state,
    specification,
    vector,
)
from experiments.track_f.wrobel.reference import ackermann, mechanical
from oeal.algorithm_model import compile_model
from oeal.paper_pipeline import _write_json, generate_algorithm


def drives(data, raw, paper):
    """Nearest rendered column at the old tick, saturated to the published input box."""
    case = paper["test1"]
    chart = data["chart"]
    width, height = chart["width_px"], chart["height_px"]
    count = round(1/paper["period_s"])
    indexes = (2*np.arange(count)*width+count)//(2*count)
    middle = chart["top_px"][3]+height//2
    for k, test in enumerate(raw["tests"]):
        first, last = raw["drive_endpoints_px"][k]
        samples = np.array([first, *[r[-2:] for r in test], last])
        if (samples.shape != (width+1, 2) or np.any(samples[:, 0] > samples[:, 1])
                or samples.min() < middle-height//2-2 or samples.max() > middle+height//2+2):
            raise ValueError("drive pixel endpoints")
        center = (middle-samples.mean(axis=1))*6/height
        limit = case["torque_bounds_tests_1_to_3_pu"][k][0]
        yield indexes, center[indexes], np.clip(center[indexes], -limit, limit)


def _interval(center, change, limits, radius):
    """All m with |center[i]+m change[i]|<=limits[i] simultaneously, |m|<=radius."""
    low, high = -radius, radius
    for x, d, limit in zip(center, change, limits, strict=True):
        if d == 0:
            if abs(x) > limit:
                return None
            continue
        a, b = (-limit-x)/d, (limit-x)/d
        low = max(low, min(a, b))
        high = min(high, max(a, b))
        if low > high:
            return None
    return low, high


def constraints(test, rows, case, states, commands, transition, response, h):
    """Fixed, recorded commands only. Same m must work for every step in each window."""
    bound = case["torque_bounds_tests_1_to_3_pu"][test-1][1]
    limits = [case["speed_bound_pu"]]*2+[bound]
    bank = case["bank_initial_pairs_pu"]
    if bank != [-3, 0, 3]:
        raise ValueError("bank layout")
    count = len(commands)-case["N"]+1
    passed = np.zeros((2, 3), dtype=int)
    for k in range(count):
        x = states[k].copy()  # actual, first, classic, last
        samples = []
        for i in range(case["N"]+1):
            samples.append(x[:, :3])
            if i < case["N"]:
                x = x@transition.T + response*commands[k+min(i, case["Nc"]-1)]
        y = np.hstack(samples)
        for terminal in (0, 1):
            n = case["N"]+terminal
            z = y[:, :3*n]
            diff = (z[3]-z[1])/(bank[-1]-bank[0])
            allowed = limits*n
            interval = _interval(z[2], diff, allowed, bank[-1])
            feasible = bool(interval is not None)
            # Empty ranges use the reversed pair [+3,-3] and an explicit false flag.
            lo, hi = interval if feasible else (bank[-1], bank[0])
            margins = np.min(allowed-np.abs(z), axis=1)
            if (margins[2] >= 0) != (feasible and lo <= 0 <= hi):
                raise ArithmeticError("zero-pair feasibility and direct classic test disagree")
            if feasible:
                check = z[2]+((lo+hi)/2)*diff
                if np.any(abs(check) > np.array(allowed)+1e-11):
                    raise ArithmeticError("feasibility witness failed")
            flags = (margins[0] >= 0, margins[2] >= 0, feasible)
            passed[terminal] += flags
            rows.append([test, k, k*h, terminal, *margins, lo, hi, *map(int, flags)])
    return {"windows": count, "passes_without_terminal": passed[0].tolist(),
            "passes_with_terminal": passed[1].tolist()}


def native_loop(output: Path, data, paper, source):
    raw = json.loads(Path(__file__).with_name("fig4.json").read_text())
    case, h, stand = paper["test1"], paper["period_s"], paper["stand"]
    spec = specification(source, stand, case, h)
    compiled = compile_model(spec, source)
    _write_json(output/"observer.json", generate_algorithm(spec, source))
    plant = Mechanics(stand)
    a, gain, closed = ackermann(stand, case)
    transition = np.eye(4)+h*a
    response = np.array([h/stand["t1_s"], 0., 0., 0.])
    jump = data["rules"]["nominal_first_change_tick"]
    y = np.array(case["initial_pu"])
    after = case["fig4_reading"]["post_load_pu"]
    bank = np.array([[0., 0., u, u] for u in case["bank_initial_pairs_pu"]])
    rows, windows, outcomes = [], [], []
    peaks = np.zeros(3)
    for test, (col, center, commands) in enumerate(drives(data, raw, paper), 1):
        generated = [as_state(x) for x in bank]
        oracle = bank.copy()
        stale = bank[1].copy()
        si, analytic = plant.to_si(y), y.copy()
        states, errors = [], []
        torque_limit, shaft_limit = case["torque_bounds_tests_1_to_3_pu"][test-1]
        for k, me in enumerate(commands):
            load = y[-1] if k < jump else after
            pu = plant.from_si(si, load)
            analytic[-1] = load
            estimated = np.stack([vector(s) for s in generated])
            peaks = np.maximum(peaks, [
                max(abs(pu-analytic)), np.max(abs(estimated-oracle)),
                max(abs((estimated[0]+estimated[-1])/2-estimated[1])),
            ])
            states.append(np.vstack((pu, estimated)))
            errors.append([pu[3]-estimated[1, 3], pu[3]-stale[3]])
            rows.append([test, k, k*h, col[k], center[k], me, torque_limit, shaft_limit,
                         *si, *pu, *analytic[:3], *estimated.flat, stale[3],
                         int(abs(pu[2]) > shaft_limit),
                         int(max(abs(pu[:2])) > case["speed_bound_pu"])])
            measured = {"me": float(me), "wm": float(pu[0])}
            generated = [compiled.step(measured, s)["state"] for s in generated]
            oracle = oracle+h*(oracle@closed.T+gain*pu[0])+response*me
            # Negative control: hold the first observed input only for the missing k=-1.
            stale = stale+h*(closed@stale+gain*pu[0])+response*commands[max(0, k-1)]
            si = plant.advance(si, me, load, h)
            analytic = mechanical(stand, analytic, me, h)
        terminal = plant.from_si(si, after)
        peaks[0] = max(peaks[0], max(abs(terminal-analytic)))
        peaks[1] = max(peaks[1], np.max(abs(np.stack([vector(s) for s in generated])-oracle)))
        x = np.array(states)
        active = np.array(errors)
        outcomes.append({
            "test": test, "clipped_ticks": int(np.count_nonzero(center != commands)),
            "actual_shaft_outside_ticks": int(np.sum(abs(x[:, 0, 2]) > shaft_limit)),
            "actual_speed_outside_ticks": int(np.sum(
                np.max(abs(x[:, 0, :2]), axis=1) > case["speed_bound_pu"])),
            "terminal_pu": terminal.tolist(),
            "same_then_stale_command_load_mae": np.mean(abs(active), axis=0).tolist(),
            "peak_stale_minus_same_pu": float(max(abs(active[:, 0]-active[:, 1]))),
            **constraints(test, windows, case, x, commands, transition, response, h),
        })
    units = {
        "test": "1", "tick": "1", "time_s": "s", "figure_x": "px",
        "drive_center_pu": "pu", "me_pu": "pu", "drive_limit_pu": "pu", "shaft_limit_pu": "pu",
        "theta1_rad": "rad", "omega1_rad_s": "rad/s", "theta2_rad": "rad", "omega2_rad_s": "rad/s",
    }
    units.update({s+"_pu": "pu" for s in FIELDS})
    units.update({"analytic_"+s+"_pu": "pu" for s in FIELDS[:3]})
    units.update({role+"_"+s+"_pu": "pu" for role in ("low", "single", "high") for s in FIELDS})
    units.update(stale_ml_pu="pu", shaft_outside="1", speed_outside="1")
    _csv(output/"native.csv", list(units), rows)
    _csv(output/"constraint_windows.csv",
         ["test", "tick", "time_s", "terminal_included", "actual_margin", "low_margin",
          "single_margin", "high_margin", "m_min", "m_max", "actual_ok", "single_ok",
          "some_m_ok"], windows)
    return units, {"cases": outcomes, "native_max_vs_analytic_pu": float(peaks[0]),
                   "compiled_max_vs_dual_pu": float(peaks[1]),
                   "bank_center_residual_pu": float(peaks[2])}
