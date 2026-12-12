"""Couple two pre-issued Hu compare registers to motulator, P9 and the moving FE map."""

import argparse
import math
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import partial
from pathlib import Path

import numpy as np
from common import (
    BIAS,
    BIAS_CONTRACT,
    CFG,
    HERE,
    REGISTER,
    SCENARIOS,
    cases,
    check,
    filename,
    read,
    sha,
    write,
)
from run import Loop, Word, calibrate, upstream
from simulate import expose_table, use_field

TICK = (
    "t_s",
    "ref_q_a",
    "id_a",
    "iq_a",
    "theta_rad",
    "speed_rad_s",
    "bus_v",
    "memory_d_v",
    "memory_q_v",
    "u1d_v",
    "u1q_v",
    "u2d_v",
    "u2q_v",
    "reason",
    "horizon",
    "u1a",
    "u1b",
    "u1c",
    "u2a",
    "u2b",
    "u2c",
)
HALF = (
    "half_t_s",
    "word_tick",
    "word_slot",
    "compare_a",
    "compare_b",
    "compare_c",
    "applied_alpha_v",
    "applied_beta_v",
)
EDGE = (
    "end_s",
    "half",
    "cmd",
    "blank",
    "rails",
    "ia_a",
    "ib_a",
    "ic_a",
    "valpha_v",
    "vbeta_v",
    "vdc_v",
    "bridge_a",
    "source_a",
    "sink_a",
    "tw_c",
    "tc_c",
    "r_ohm",
    "copper_w",
    "theta_rad",
    "speed_rad_s",
    "id_a",
    "iq_a",
    "flux_alpha_wb",
    "flux_beta_wb",
    "torque_nm",
    "br_t",
    "bt_t",
)
INTS = {
    "reason",
    "horizon",
    "word_tick",
    "word_slot",
    "u1a",
    "u1b",
    "u1c",
    "u2a",
    "u2b",
    "u2c",
    "compare_a",
    "compare_b",
    "compare_c",
    "half",
    "cmd",
    "blank",
    "rails",
}


def prepare(sources):
    use_field(sources / "p9-source", CFG)
    for name, digest in read(HERE / "inputs.json").items():
        check(sha(sources / name) == digest, f"input differs: {name}")
    sys.path.insert(0, str(sources / "carrier"))
    return upstream(sources / "hu-source", CFG)


class DwellLog:
    def writerow(self, row):
        self.row = row


def mask(bits):
    return int(bits[0]) * 4 + int(bits[1]) * 2 + int(bits[2])


def compare(loop, word, angle):
    alpha, beta = loop.hu.inverse_park(word.real, word.imag, angle)
    duty = loop.hu.average_svpwm(alpha, beta, loop.bus)[2]
    return np.rint(np.asarray(duty) * CFG["counter_levels"]).astype(int)


def put(rows, names, prefix=""):
    return {
        prefix + key: np.asarray(col, dtype="<i4" if key in INTS else "<f8")
        for key, col in zip(names, zip(*rows, strict=True), strict=True)
    }


class VoltageBias:
    """Observe the last tick from sampled current and compare registers available to firmware."""

    def __init__(self, loop):
        self.loop = loop
        self.g = loop.g
        self.b = loop.h / loop.nominal.inductance
        self.weight = -math.expm1(-CFG["period_s"] / BIAS["time_constant_s"])
        self.value = 0j
        self.prediction = None

    def observe(self, current):
        if self.prediction is not None:
            residual = (self.prediction - current) / (self.b * (1 + self.g))
            updated = self.value + self.weight * (residual - self.value)
            self.value = updated * min(1.0, BIAS["bias_limit_v"] / abs(updated)) if updated else 0j
        returner = self.loop.returner
        returner.eq = self.loop.limited(self.loop.eq + self.value)
        returner.offset = -returner.eq * np.cumsum(returner.gains)[returner.lengths - 1]
        return self.value

    def predict(self, current, previous, first, frame, lead):
        from oeal.transforms import clarke, park

        i = current
        for counts, angle in ((previous, frame), (first, frame + lead)):
            phase = self.loop.bus * counts / CFG["counter_levels"]
            ab = clarke(*phase)[:2]
            applied = complex(*park(*ab, angle))
            i = self.g * i + self.b * (applied - self.loop.eq)
        self.prediction = i


def simulate(
    case,
    *,
    sources,
    table_path,
    output,
    feedback=None,
    trace_name=None,
    adapt_table=None,
    field_solver=None,
    load_by_tick=None,
):
    scenario, target, mode, refine, dead = case
    hu = prepare(sources)
    from motulator.common.model._pwm import CarrierComparison
    from p7_bridge import pole_voltages
    from p9_coupled_bridge import CoupledBridge
    from p9_target_loop import MODEL_ZERO, CyclePlant, MotorState, current_tangent

    from oeal.transforms import park

    setup = SCENARIOS[scenario] if feedback is None else feedback.setup
    freq = setup["initial_rad_s"] * CFG["pole_pairs"] / (2 * math.pi)
    nominal, tune, _ = calibrate(hu, CFG, freq)
    adaptive = mode == BIAS["candidate"]
    loop = Loop(hu, CFG, nominal, 1, "hu_return_edge" if adaptive else mode, tune)
    if feedback is not None:
        feedback.configure(loop.g, loop.h / loop.nominal.inductance, loop.eq)
    observer = VoltageBias(loop) if adaptive else None
    bias_history = []
    if adaptive:
        loop.tracking_beta = 0.0
    table = CyclePlant(table_path, MODEL_ZERO)
    if adapt_table is not None:
        table = adapt_table(table)
    theta = math.radians(setup["angle_deg"])
    zero = np.zeros(2)
    state = MotorState(zero, theta, setup["initial_rad_s"], table.sample(zero, theta))
    tangent = current_tangent(table, state)
    log = DwellLog()
    carrier = CarrierComparison(t_d=dead, delay=0, N=CFG["counter_levels"])
    bridge = CoupledBridge(
        carrier, log, setup["winding_c"], regen_sink=True, field_solver=field_solver
    )
    pending = Word(loop.eq, loop.eq)
    previous = compare(loop, pending.sent, table.zero + 4 * theta)
    memory = error = 0j
    clipped, reason = False, 0
    ticks, halves, edges = [], [], []
    h = CFG["period_s"] / 2
    levels = CFG["counter_levels"]
    poles = {"on_resistance_ohm": 0.0, "diode_drop_v": 0.0}
    release = CFG["pre_ticks"] + CFG["pulse_ticks"]
    steps = release + CFG["recovery_ticks"] if feedback is None else feedback.steps
    if load_by_tick is not None:
        check(len(load_by_tick) == steps and np.isfinite(load_by_tick).all(), "load history")
    for k in range(steps):
        load = setup["load_nm"] if load_by_tick is None else load_by_tick[k]
        frame = table.zero + 4 * state.theta_rad
        physical = complex(*park(*state.current_ab_a, frame))
        bus = bridge.sampled_voltage()
        i, speed, loop.bus = physical, state.speed_rad_s, bus
        if feedback is not None:
            i, frame, speed, loop.bus = feedback.sample(k, state, bus, table.zero)
        loop.pi = replace(loop.pi, voltage_limit_v=loop.bus / math.sqrt(3))
        if hasattr(loop, "returner"):
            loop.returner.limit = loop.pi.voltage_limit_v
        if observer is not None:
            bias_history.append(observer.observe(i))
        ref = target if CFG["pre_ticks"] <= k < release else 0.0
        if feedback is not None and feedback.speed:
            ref = feedback.command(k, speed)
        u1, u2, mem, err, clipped, reason, horizon = loop.issue(
            i, memory, error, 1j * ref, pending, k >= release, clipped, reason
        )
        lead = 4 * speed * h
        c1, c2 = compare(loop, u1.sent, frame + lead), compare(loop, u2.sent, frame + 2 * lead)
        if observer is not None:
            observer.predict(i, previous, c1, frame, lead)
        ticks.append(
            (
                k * 2 * h,
                ref,
                physical.real,
                physical.imag,
                state.theta_rad,
                state.speed_rad_s,
                bus,
                memory.real,
                memory.imag,
                u1.request.real,
                u1.request.imag,
                u2.request.real,
                u2.request.imag,
                reason,
                horizon,
                *c1,
                *c2,
            )
        )
        for slot, (counts, origin, word) in enumerate(((previous, k - 1, 2), (c1, k, 1))):
            j = 2 * k + slot
            duty = counts / levels
            durations, gates = carrier(h, duty)
            elapsed = 0.0
            volt_seconds = np.zeros(2)
            for duration, (upper, blank) in zip(durations, gates, strict=True):
                # Restore the desired command during blanking (upper is zero on both rails).
                mid = (elapsed + duration / 2) / h
                cmd = (mid >= 1 - duty if slot == 0 else mid < duty).astype(int)
                check(np.array_equal(upper, cmd * (1 - blank)), "ideal and physical gate disagree")
                dt = duration / refine
                for m in range(refine):
                    start = j * h + elapsed + m * dt
                    rails = tuple(
                        map(int, pole_voltages(cmd, blank, state.field.current_abc_a, 1, poles))
                    )
                    state, _, _, v = bridge.advance(
                        table, state, k, start, dt, rails, load, tangent
                    )
                    volt_seconds += dt * v
                    row = log.row
                    dq = park(*state.current_ab_a, table.zero + 4 * state.theta_rad)
                    edges.append(
                        (
                            row[2],
                            j,
                            mask(cmd),
                            mask(blank),
                            mask(rails),
                            *row[4:9],
                            row[11],
                            row[12],
                            row[13],
                            row[-5],
                            row[16],
                            row[19],
                            row[20],
                            row[21],
                            state.theta_rad,
                            state.speed_rad_s,
                            *dq,
                            *state.flux_ab_wb,
                            state.field.torque_nm,
                            *state.field.gap_b_t,
                        )
                    )
                elapsed += duration
            halves.append((j * h, origin, word, *counts, *(volt_seconds / h)))
            if feedback is not None and slot == 0:
                feedback.capture_half(k, state, bridge.sampled_voltage(), c1)
        previous, pending, memory, error = c2, u2, mem, err
    out = output / (trace_name or filename(case))
    extra = {}
    if observer is not None:
        bias = np.asarray(bias_history)
        extra = {"bias_d_v": bias.real, "bias_q_v": bias.imag}
    if feedback is not None:
        extra.update(feedback.channels())
    np.savez_compressed(
        out, **put(ticks, TICK), **put(halves, HALF), **put(edges, EDGE, "edge_"), **extra
    )
    return out.name, sha(out)


def run(sources, output, jobs=1):
    check(not output.exists(), "choose a fresh output directory")
    output.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        folder = Path(tmp) / "results"
        folder.mkdir()
        table = Path(tmp) / "plant.json"
        expose_table(sources / "plant.json.gz", table, CFG)
        solve = partial(simulate, sources=sources.resolve(), table_path=table, output=folder)
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            manifest = {}
            for name, digest in pool.map(solve, cases()):
                manifest[name] = digest
                print(name, flush=True)
        write(
            folder / "manifest.json",
            {"contract": sha(REGISTER), "bias_contract": sha(BIAS_CONTRACT), "files": manifest},
        )
        folder.rename(output)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--sources", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--jobs", type=int, default=1)
    a = cli.parse_args()
    run(a.sources, a.output, a.jobs)
