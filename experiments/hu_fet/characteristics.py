"""External manufacturer landmarks. Typical comparison budgets and limits stay separate."""

import numpy as np
from acquisition import PLAN, check
from measure import DEVICE_TIMES, GATES, STEPS, crossings, energy, validate_grid

ANCHORS = PLAN["anchors"]


def match(group, key, value, ps=None):
    pair = ANCHORS[group][key]
    if group == "timing":
        typ, high = pair, None
    else:
        typ, high = pair
    low = ANCHORS["static"]["threshold_min_v"] if key == "threshold_v" else None
    margin = GATES[
        {
            "static": "static_typ_relative",
            "dynamic": "charge_cap_typ_relative",
            "timing": "timing_typ_relative",
        }[group]
    ]
    check(value is None or np.isfinite(value), "non-finite characteristic")
    error = None if value is None else float(value / typ - 1)
    typical = error is not None and abs(error) <= margin
    limits = None
    if high is not None or low is not None:
        limits = bool(
            value is not None and (low is None or value >= low) and (high is None or value <= high)
        )
    return dict(
        group=group,
        key=key,
        ps=ps,
        value=value,
        typ=typ,
        low=low,
        high=high,
        error=error,
        budget=margin,
        typical=typical,
        limits=limits,
        passed=typical and limits is not False,
    )


def static(data):
    out = []
    for key, vg in (("r3_mohm", 3), ("r45_mohm", 4.5), ("r8_mohm", 8), ("vsd_v", 0)):
        a = data[key]
        check(a.shape == (401, 3), "DC sweep length")
        i, vd, gate = a.T
        check(
            np.max(abs(i - np.linspace(0, 4 if vg else -4, 401))) < 1e-9
            and np.max(abs(gate - vg)) < 1e-6,
            "DC test bias",
        )
        check(abs(vd[0]) <= 1e-6, "DC origin offset exceeds 1 microvolt")
        check(np.all(np.diff(vd) * (1 if vg else -1) > 0), "DC sweep direction")
        value = 1e3 * vd[-1] / i[-1] if vg else -vd[-1]
        check(value > 0, "wrong DC polarity")
        out.append(match("static", key, float(value)))
    a = data["threshold_v"]
    check(a.shape == (4001, 4), "threshold sweep length")
    v, i, vd, vg = a.T
    check(
        np.max(abs(v - np.linspace(0, 2, 4001))) < 1e-9
        and np.max(abs(v - vd)) < 1e-8
        and np.max(abs(v - vg)) < 1e-8,
        "D and G must be tied",
    )
    hits = crossings(v, i, ANCHORS["static"]["threshold_a"], 1, v[0], v[-1])
    check(len(hits) == 1, "ambiguous threshold")
    threshold = hits[0]
    direct = data["threshold_check"]
    check(direct.shape == (1, 2) and np.isfinite(direct).all(), "direct threshold point")
    out.append(match("static", "threshold_v", threshold))
    return out, dict(
        direct_v=float(direct[0, 1]),
        delta_v=threshold - float(direct[0, 1]),
        budget_v=5e-4,
        passed=bool(abs(direct[0, 1] - threshold) <= 5e-4),
    )


def admittance(data):
    pair = []
    omega = 2 * np.pi * ANCHORS["dynamic"]["frequency_hz"]
    for key, excite in (("drain_ac", [1, 0, 0, 0]), ("gate_ac", [0, 0, 1, 0])):
        a = data[key]
        check(
            a.shape == (1, 9) and a[0, 0] == 1e6 and np.max(abs(a[0, 5:] - excite)) < 1e-9,
            "AC port or frequency",
        )
        # ngspice reports current into each ideal test source, real then imaginary.
        pair.append(-a[0, [2, 4]] * 1e12 / omega)
    (coss, gd), (dg, ciss) = pair
    check(min(coss, ciss, -gd, -dg) > 0, "AC current sign")
    rows = [
        match("dynamic", key, float(v))
        for key, v in (("ciss_pf", ciss), ("coss_pf", coss), ("crss_pf", -gd))
    ]
    return rows, dict(reverse_pf=float(-dg), offdiag_delta_pf=float(dg - gd))


def charges(data, ps):
    t, vd, vg, i_d, _ = data[f"qoss_{ps}"].T
    t = t * 1e9
    validate_grid(t, ps, 1020)
    check(
        np.max(abs(vg)) < 1e-7 and np.max(abs(vd - np.interp(t, [10, 1010], [0, 13.5]))) < 1e-6,
        "Qoss ramp or gate bias",
    )
    qoss = energy(t, -i_d, 10, 1010)
    t, vd, vg, current = data[f"qg_{ps}"].T
    t = t * 1e9
    validate_grid(t, ps, 3000)
    check(
        np.max(abs(current + vg / 1e9 - np.interp(t, [10, 11], [0, 1e-3]))) < 1e-9,
        "gate current injection",
    )
    hits = crossings(t, vg, 4.5, 1, 10, 3000)
    check(len(hits) == 1, "ambiguous gate charge")
    stop = hits[0]
    qg = energy(t, current, 10, stop)
    start_v, finish_v = np.interp([10, stop], t, vd)
    start_gate = float(np.interp(10, t, vg))
    end_i = min(4.0, (15.0 - finish_v) / 1e-3)
    check(abs(start_v - 15) <= 0.01 and end_i >= 3.99, "gate charge operating condition")
    check(qg > 0 and qoss > 0, "charge polarity")
    rows = [match("dynamic", "qg_nc", qg, ps), match("dynamic", "qoss_nc", qoss, ps)]
    return rows, dict(
        ps=ps,
        initial_gate_v=start_gate,
        drain_start_v=float(start_v),
        drain_stop_v=float(finish_v),
        final_load_a=float(end_i),
        crossing_ns=stop,
    )


def evaluate(data, anchor):
    rows, threshold = static(data)
    caps, cross = admittance(data)
    rows += caps
    qc = []
    on = []
    for ps, case in zip(STEPS, ("coarse", "fine"), strict=True):
        charge, conditions = charges(data, ps)
        rows += charge
        qc.append(conditions)
        trial = anchor[case]["second"]
        rows.extend(match("timing", key, trial[key], ps) for key in DEVICE_TIMES)
        on.append(
            dict(
                ps=ps,
                actual_a=trial["windows"]["on"]["drain_a"],
                pin_v=trial["windows"]["on"]["gate_v"],
            )
        )
    return dict(checks=rows, threshold=threshold, reverse=cross, charge=qc, on_state=on)
