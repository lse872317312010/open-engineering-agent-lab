"""Independent raw-trace audit of PWM scheduling, bridge, motion, field and heat."""

import argparse
import math
from pathlib import Path

import numpy as np
from common import (
    BIAS,
    BIAS_CONTRACT,
    CFG,
    HOLDOUT,
    REGISTER,
    SCENARIOS,
    cases,
    check,
    filename,
    read,
    sha,
    write,
)

# isort: split
# common locates the frozen field and controller references.
from audit_field import MapCheck  # noqa: E402
from verify import Reference, clip, worst  # noqa: E402


def close(actual, expected, tolerance, label):
    a, b = np.asarray(actual), np.asarray(expected)
    check(a.shape == b.shape and worst(a - b) <= tolerance, label)


def abc(v):
    rot = np.exp(-2j * np.pi / 3)
    return np.array([v.real, (v * rot).real, (v * rot.conjugate()).real]).T


def encode(bits):
    return np.asarray(bits, dtype=int) @ np.array([4, 2, 1])


def unpack(words):
    return (words[:, None] >> [2, 1, 0]) & 1


def prev(x, initial):
    return np.r_[initial, x[:-1]]


def midpoint(x, initial):
    return (x + prev(x, initial)) / 2


def words(z, ref, case, zero, *, setup=None, speed_command=None):
    scenario, target, mode, _, _ = case
    ts = CFG["period_s"]
    release = CFG["pre_ticks"] + CFG["pulse_ticks"]
    total = release + CFG["recovery_ticks"] if speed_command is None else len(speed_command)
    k = np.arange(total)
    close(z["t_s"], k * ts, 1e-14, "control times")
    if speed_command is None:
        pulse = np.where((k >= CFG["pre_ticks"]) & (k < release), target, 0)
        close(z["ref_q_a"], pulse, 0, "pulse")
    else:
        close(z["ref_q_a"], speed_command, 3e-12, "outer speed command")
    frame = zero + 4 * z["theta_rad"]
    count = CFG["counter_levels"]

    def compare(v, phi, bus):
        phases = abc(clip(v, bus / math.sqrt(3)) * np.exp(1j * phi))
        return np.rint(count * (0.5 + (phases - (max(phases) + min(phases)) / 2) / bus))

    if setup is None:
        setup = SCENARIOS[scenario]
    prior = compare(ref.eq, zero + 4 * math.radians(setup["angle_deg"]), CFG["bus_v"])
    state = np.zeros(4, dtype=complex)
    pending = ref.eq
    trigger = 0
    limited = False
    adaptive = mode == BIAS["candidate"]
    bias = 0j
    prediction = None
    for j in k:
        bus = z["bus_v"][j]
        ref.limit = bus / math.sqrt(3)
        state[0] = complex(z["id_a"][j], z["iq_a"][j])
        if adaptive:
            if prediction is not None:
                estimate = (prediction - state[0]) / (ref.b * (1 + ref.g))
                decay = math.exp(-ts / BIAS["time_constant_s"])
                bias = clip(decay * bias + (1 - decay) * estimate, BIAS["bias_limit_v"])
            close(
                [bias], [complex(z["bias_d_v"][j], z["bias_q_v"][j])], 3e-8, "causal bias estimate"
            )
        goal = 1j * z["ref_q_a"][j]
        one, two, mem = ref.issued(state, goal)
        saturated = max(abs(one[0]), abs(two[0])) > ref.limit + 1e-10
        if goal:
            limited |= saturated
        elif j >= release and mode in ("hu_return_edge", BIAS["candidate"]) and not trigger:
            trigger = 1 if limited else 2 * int(saturated)
        horizon = 0
        if trigger:
            ref.nominal_return.limit = ref.limit
            ref.nominal_return.radii = ref.limit * np.cumsum(ref.nominal_return.norm)[::2]
            if adaptive:
                equilibrium = clip(ref.eq + bias, ref.limit)
                rr = ref.nominal_return
                rr.bias = np.array([equilibrium.real, equilibrium.imag])
                rr.bias_at = -np.cumsum(rr.maps @ rr.bias, axis=0)[::2]
            a, b, horizon, *_ = ref.nominal_return.allocate(state[0], clip(pending, ref.limit))
            one, two, mem = (a, a), (b, b), 0j
        close([trigger, horizon], [z["reason"][j], z["horizon"][j]], 0, "bounded return latch")
        close(
            [one[0], two[0], state[1]],
            [
                complex(z["u1d_v"][j], z["u1q_v"][j]),
                complex(z["u2d_v"][j], z["u2q_v"][j]),
                complex(z["memory_d_v"][j], z["memory_q_v"][j]),
            ],
            CFG["checks"]["command_v"],
            "controller words or memory",
        )
        lead = 4 * z["speed_rad_s"][j] * ts / 2
        first, second = [compare(u[1], frame[j] + n * lead, bus) for n, u in ((1, one), (2, two))]
        for token, expected in (("u1", first), ("u2", second)):
            close([z[token + p][j] for p in "abc"], expected, 0, "compare at issue")
        for half, expected in [(2 * j, prior), (2 * j + 1, first)]:
            close([z["compare_" + p][half] for p in "abc"], expected, 0, "compare at latch")
        if adaptive:
            phase_rot = np.exp(2j * np.pi * np.arange(3) / 3)
            v1 = 2 / 3 * bus * (prior @ phase_rot) / count * np.exp(-1j * frame[j])
            v2 = 2 / 3 * bus * (first @ phase_rot) / count * np.exp(-1j * (frame[j] + lead))
            prediction = ref.g**2 * state[0] + ref.b * (ref.g * (v1 - ref.eq) + v2 - ref.eq)
        prior, pending = second, two[1]
        state[1:] = mem, 0j if trigger else goal - state[0], two[1]
    j = np.arange(2 * total)
    close(z["half_t_s"], j * ts / 2, 1e-14, "half times")
    close(z["word_tick"], (j - 1) // 2, 0, "word owner")
    close(z["word_slot"], 2 - j % 2, 0, "word slot")


def gates(z, case):
    *_, n, dead = case
    h = CFG["period_s"] / 2
    levels = CFG["counter_levels"]
    counts = np.column_stack([z["compare_" + p] for p in "abc"])
    history = None
    ready = np.zeros(3)
    end, owner, command, blank = [], [], [], []
    for j, compare in enumerate(counts):
        positions = (levels - compare if j % 2 == 0 else compare) / levels
        cuts = sorted({0.0, h, *(h * positions[(positions > 0) & (positions < 1)])})
        for left, right in zip(cuts[:-1], cuts[1:], strict=True):
            middle = (left + right) / (2 * h)
            desired = middle >= positions if j % 2 == 0 else middle < positions
            t0, t1 = j * h + left, j * h + right
            if history is not None:
                ready[desired != history] = t0 + dead
            history = desired
            splits = sorted({t0, t1, *(ready[(ready > t0 + 1e-16) & (ready < t1 - 1e-16)])})
            for a, b in zip(splits[:-1], splits[1:], strict=True):
                for sub in range(n):
                    end.append(a + (b - a) * (sub + 1) / n)
                    owner.append(j)
                    command.append(encode(desired))
                    blank.append(encode((a + b) / 2 < ready))
    close(z["edge_end_s"], end, 2e-15, "carrier edges and subdivisions")
    for field, expect in [("half", owner), ("cmd", command), ("blank", blank)]:
        close(z["edge_" + field], expect, 0, "gate " + field)
    phases = np.column_stack([z["edge_i" + p + "_a"] for p in "abc"])
    before = np.vstack((np.zeros(3), phases[:-1]))
    cmd = unpack(z["edge_cmd"])
    rails = np.where(unpack(z["edge_blank"]), np.where(before != 0, before < 0, cmd), cmd)
    close(z["edge_rails"], encode(rails), 0, "diode direction")
    return phases, before, rails


def map_values(table, theta, dq):
    d, q = dq.real, dq.imag
    check(worst(d) <= 0.6 + 1e-12 and worst(q) <= 1.5 + 1e-12, "field domain")
    data = table.spline(np.degrees(theta) % 90)
    i, j = (d >= 0).astype(int), (q >= 0).astype(int)
    x, y = (d + 0.6) / 0.6 - i, (q + 1.5) / 1.5 - j
    return sum(
        (wx * wy)[:, None] * data[np.arange(len(d)), i + a, j + b]
        for a, wx in enumerate((1 - x, x))
        for b, wy in enumerate((1 - y, y))
    )


def audit_case(z, case, table, ref):
    setup = SCENARIOS[case[0]]
    words(z, ref, case, table.zero)
    physical = audit_physics(z, case, table, setup)
    return {**pulse_metrics(z, case), **physical}


def audit_physics(
    z, case, table, setup, *, field_reference=map_values, inertia=0.002, load_by_tick=None
):
    """Check the physical states independently of the controller's measurement model."""
    check(all(x.ndim == 1 and np.isfinite(x).all() for x in z.values()), "nonfinite trace")
    phase, before, rails = gates(z, case)

    def e(name):
        return z["edge_" + name]

    time = e("end_s")
    dt = time - prev(time, 0.0)
    check(dt.min() > 0, "physical time must advance")
    h = CFG["period_s"] / 2
    half = e("half")
    starts = np.r_[0, np.flatnonzero(np.diff(half)) + 1]
    theta0, w0 = math.radians(setup["angle_deg"]), setup["initial_rad_s"]
    theta, w = e("theta_rad"), e("speed_rad_s")
    dq = e("id_a") + 1j * e("iq_a")
    dq_all = np.r_[0j, dq]
    angle = np.r_[theta0, theta]
    mapped = field_reference(table, angle, dq_all)
    frame = table.zero + 4 * angle
    iab = dq_all * np.exp(1j * frame)
    close(phase, abc(iab[1:]), 2e-12, "Park/Clarke current")
    mapped_flux = (mapped[:, 0] + 1j * mapped[:, 1]) * np.exp(1j * frame)
    flux = np.r_[mapped_flux[0], e("flux_alpha_wb") + 1j * e("flux_beta_wb")]
    close(flux, mapped_flux, CFG["map_flux_tolerance_wb"], "field flux")
    close(e("torque_nm"), mapped[1:, 3], CFG["checks"]["field_torque_nm"], "field torque")
    close(np.c_[e("br_t"), e("bt_t")], mapped[1:, 4:], 2e-9, "field gap")
    voltage = e("valpha_v") + 1j * e("vbeta_v")
    vdc = e("vdc_v")
    vm = midpoint(vdc, CFG["bus_v"])
    rail_ab = 2 / 3 * (rails @ np.exp(2j * np.pi * np.arange(3) / 3))
    close(voltage, vm * rail_ab, 2e-10, "physical pole voltage")
    vw = np.add.reduceat(dt * voltage, starts) / h
    close(z["applied_alpha_v"] + 1j * z["applied_beta_v"], vw, 2e-10, "half volt-seconds")
    boundary = starts[::2]
    for key, values in [
        ("id_a", dq_all.real),
        ("iq_a", dq_all.imag),
        ("theta_rad", angle),
        ("speed_rad_s", np.r_[w0, w]),
        ("bus_v", np.r_[CFG["bus_v"], vdc]),
    ]:
        close(z[key], values[boundary], 2e-12, "sampled feedback " + key)
    r = e("r_ohm")
    faraday = worst(np.diff(flux) - dt * (voltage - r * (iab[:-1] + iab[1:]) / 2))
    check(faraday <= CFG["checks"]["flux_wb"], "Faraday balance")
    wm = midpoint(w, w0)
    close(theta - prev(theta, theta0), dt * wm, 2e-13, "angle integration")
    torque = (mapped[1:, 3] + mapped[:-1, 3]) / 2
    load = setup["load_nm"] if load_by_tick is None else load_by_tick[half // 2]
    momentum = worst(w - prev(w, w0) - dt * (torque - load - 1e-5 * wm) / inertia)
    check(momentum <= CFG["checks"]["speed_rad_s"], "rotor momentum")
    bridge = ((phase + before) / 2 * rails).sum(axis=1)
    close(e("bridge_a"), bridge, 3e-10, "bridge current")
    src, sink = np.maximum(0, 10.8 - vm), np.maximum(0, (vm - 12) / 2)
    close(e("source_a"), src, 2e-10, "source diode")
    close(e("sink_a"), sink, 2e-10, "sink diode")
    close(80e-6 * (vdc - prev(vdc, 10.8)), dt * (src - sink - bridge), 3e-14, "capacitor KCL")
    dc = worst(
        np.cumsum(dt * (10.8 * src - src**2 - vm * bridge - 12 * sink - 2 * sink**2))
        - 0.5 * 80e-6 * (vdc**2 - 10.8**2)
    )
    tw, tc = e("tw_c"), e("tc_c")
    tw0 = setup["winding_c"]
    tm, cm = midpoint(tw, tw0), midpoint(tc, 25.0)
    close(r, 0.3 * (1 + 0.00393 * (tm - 25)), 3e-12, "copper resistance law")
    copper = r * ((phase**2 + before**2) / 2).sum(axis=1)
    close(e("copper_w"), copper, 2e-10, "copper loss")
    transfer, cooling = (tm - cm) / 0.8, (cm - 25) / 2
    heat = max(
        worst(np.cumsum(dt * (copper - transfer)) - 60 * (tw - tw0)),
        worst(np.cumsum(dt * (transfer - cooling)) - 200 * (tc - 25)),
    )
    check(max(dc, heat) <= CFG["checks"]["energy_j"], "DC or thermal energy closure")
    return dict(
        peak_phase_a=worst(phase),
        phase_review_pass=worst(phase) < CFG["phase_peak_review_a"],
        peak_torque_nm=worst(e("torque_nm")),
        min_bus_v=float(min(10.8, vdc.min())),
        max_bus_v=float(max(10.8, vdc.max())),
        winding_change_k=float(tw[-1] - tw0),
        final_speed_rad_s=float(w[-1]),
        copper_energy_j=float(np.sum(copper * dt)),
        edge_count=len(time),
        faraday_wb=faraday,
        momentum_rad_s=momentum,
        dc_balance_j=dc,
        heat_balance_j=heat,
    )


def pulse_metrics(z, case):
    release = CFG["pre_ticks"] + CFG["pulse_ticks"]
    period = CFG["period_s"]
    release_t = release * period
    time = z["edge_end_s"]
    dq = z["edge_id_a"] + 1j * z["edge_iq_a"]
    ends = np.r_[np.flatnonzero(np.diff(z["edge_half"] // 2)), len(time) - 1]
    control = np.r_[0j, dq[ends]]
    band = CFG["recovery_band_a"]

    def settle(current, times):
        exceed = np.flatnonzero(abs(current) > band)
        first = exceed[-1] + 1 if len(exceed) else 0
        return float(times[first]) if first < len(times) else None

    rec = settle(control[release:], np.arange(len(control) - release) * period)
    start = ends[release - 1]
    en = settle(dq[start:], time[start:] - release_t)
    tail = float(np.mean(control[release - CFG["pulse_ticks"] // 4 + 1 : release + 1].imag))
    delivered = abs(tail / case[1] - 1) <= CFG["pulse_tail_relative"]
    recovered = rec is not None and rec <= CFG["recovery_deadline_s"]
    return dict(
        tail_q_a=tail,
        recovery_s=rec,
        edge_recovery_s=en,
        pulse_pass=bool(delivered),
        recovery_pass=recovered,
        joint_pass=bool(delivered and recovered),
        ripple_late_a=worst(dq[time >= release_t + 0.002]),
    )


def audit(folder, sources):
    from run import calibrate, upstream

    hu = upstream(sources / "hu-source", CFG)
    table = MapCheck(sources / "plant.json.gz", CFG)
    manifest = read(folder / "manifest.json")
    check(
        manifest["bias_contract"] == sha(BIAS_CONTRACT)
        and manifest["contract"] == sha(REGISTER)
        and set(manifest["files"]) == {filename(c) for c in cases()},
        "incomplete trial matrix",
    )
    refs, rates = {}, {}
    for name, p in SCENARIOS.items():
        hz = p["initial_rad_s"] * 4 / (2 * math.pi)
        _, rate, bw = calibrate(hu, CFG, hz)
        rates[name] = dict(frequency_hz=hz, pi_rate=rate, q_bandwidth_hz=bw)
        for m in CFG["modes"]:
            refs[name, m] = Reference(CFG, hz, 1, m, rate)
        independent = Reference(CFG, hz, 1, "hu_return_edge", rate)
        independent.back_calculation = 0.0
        refs[name, BIAS["candidate"]] = independent
        check(
            abs(
                Reference(CFG, hz, 1, "pi", rate).bandwidth() / refs[name, "hu_dual"].bandwidth()
                - 1
            )
            < 1e-4,
            "independent nominal bandwidth match",
        )
    report, tracks = [], {}
    for case in cases():
        scenario, target, mode, n, dead = case
        path = folder / filename(case)
        digest = sha(path)
        check(digest == manifest["files"][path.name], "trace checksum")
        with np.load(path, allow_pickle=False) as arch:
            z = dict(arch)
        stats = audit_case(z, case, table, refs[scenario, mode])
        record = dict(
            group=(
                "holdout"
                if scenario == HOLDOUT["name"]
                else "observer_replay"
                if mode == BIAS["candidate"]
                else "registered"
            ),
            trace=path.name,
            sha256=digest,
            scenario=scenario,
            target_a=target,
            controller=mode,
            refinement=n,
            deadtime_ns=round(dead * 1e9),
            **stats,
        )
        report.append(record)
        tracks[case] = (record, z["id_a"] + 1j * z["iq_a"], z["speed_rad_s"])
    pairs, refinement = [], []
    for case, (r, i, w) in tracks.items():
        scenario, target, mode, n, dead = case
        if mode in ("hu_return_edge", BIAS["candidate"]):
            baseline = tracks[scenario, target, "hu_dual", n, dead][0]
            if mode == BIAS["candidate"]:
                cut = CFG["pre_ticks"] + CFG["pulse_ticks"] + 1
                close(
                    i[:cut],
                    tracks[scenario, target, "hu_dual", n, dead][1][:cut],
                    2e-11,
                    "candidate must reproduce the original Hu pulse",
                )
            a, b = baseline["recovery_s"], r["recovery_s"]
            gain = round((a - b) * 1e6, 8) if a is not None and b is not None else None
            pairs.append(
                dict(
                    scenario=scenario,
                    target_a=target,
                    refinement=n,
                    deadtime_ns=round(dead * 1e9),
                    controller=mode,
                    advantage_us=gain,
                    baseline_tail_a=baseline["tail_q_a"],
                    candidate_tail_a=r["tail_q_a"],
                )
            )
        if n == 2 and dead:
            coarse, ci, cw = tracks[scenario, target, mode, 1, dead]
            refinement.append(
                dict(
                    trace=r["trace"],
                    max_sample_current_delta_a=worst(i - ci),
                    max_sample_speed_delta_rad_s=worst(w - cw),
                    same_joint_gate=coarse["joint_pass"] == r["joint_pass"],
                )
            )
    return dict(
        schema="oeal.hu.loaded-drive.report.v1",
        contract_sha256=sha(REGISTER),
        bias_contract_sha256=sha(BIAS_CONTRACT),
        tuning=rates,
        cases=report,
        pairs=pairs,
        refinement=refinement,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("--sources", type=Path, required=True)
    a = parser.parse_args()
    write(a.results / "report.json", audit(a.results, a.sources))
