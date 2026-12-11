"""Run the 1-DOF Hu and bandwidth-matched PI release experiment with a pinned producer."""

import argparse
import importlib.util
import math
import sys
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from fixture import CONTRACT, PROTOCOLS, check, groups, key, read, sha, write

ROOT = Path(__file__).resolve().parents[2]
COLUMNS = (
    "t_s",
    "tick",
    "word_tick",
    "word_slot",
    "iq_ref_a",
    "id_a",
    "iq_a",
    "end_id_a",
    "end_iq_a",
    "request_d_v",
    "request_q_v",
    "word_d_v",
    "word_q_v",
    "applied_d_v",
    "applied_q_v",
    "duty_a",
    "duty_b",
    "duty_c",
    "memory_d_v",
    "memory_q_v",
)


def upstream(directory, cfg):
    path = directory / "benchmarks/reproduce_hu_fscd.py"
    check(sha(path) == cfg["hu_source_sha256"], "unexpected Hu producer source")
    sys.path.insert(0, str(ROOT / "src"))
    spec = importlib.util.spec_from_file_location("oeal_frozen_hu", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    check(module.K == cfg["paper_gain"] and module.DOI == cfg["doi"], "paper contract mismatch")
    return module


@dataclass(frozen=True)
class Word:
    request: complex
    sent: complex


class NominalReturn:
    """Earliest exact-zero sample for independent circular words and one frozen half-slot."""

    def __init__(self, nominal, equilibrium, limit, max_ticks):
        self.eq, self.limit = equilibrium, limit
        self.g, h, _ = nominal.substep()
        self.b = h / nominal.inductance
        self.lengths = np.arange(1, 2 * max_ticks, 2)
        powers = self.g ** np.arange(2 * max_ticks)
        self.gains = self.b * powers
        self.total = np.cumsum(abs(self.gains))[self.lengths - 1]
        self.free = powers[self.lengths]
        self.offset = -equilibrium * np.cumsum(self.gains)[self.lengths - 1]

    def words(self, current, pending):
        half = self.g * current + self.b * (pending - self.eq)
        centers = self.free * half + self.offset
        feasible = np.flatnonzero(abs(centers) <= self.limit * self.total)
        idx = int(feasible[0]) if len(feasible) else len(self.lengths) - 1
        n = int(self.lengths[idx])
        amplitude = -centers[idx] / self.total[idx]
        if abs(amplitude) > self.limit:
            amplitude *= self.limit / abs(amplitude)
        first = amplitude * self.gains[n - 1].conjugate() / abs(self.gains[n - 1])
        second = (
            self.eq
            if n == 1
            else amplitude * self.gains[n - 2].conjugate() / abs(self.gains[n - 2])
        )
        return Word(first, first), Word(second, second), idx + 1


class Loop:
    def __init__(self, hu, cfg, nominal, scale, controller, tune):
        self.hu, self.mode, self.nominal = hu, controller, nominal
        self.actual = replace(nominal, inductance=nominal.inductance * scale)
        self.g, self.h, emf = self.actual.substep()
        self.bus = cfg["bus_v"]
        self.emf_integral = emf * 1j * nominal.w * cfg["flux_wb"]
        self.eq = self.emf_integral / self.h
        check(abs(self.eq) < self.bus / math.sqrt(3), "infeasible zero-current equilibrium")
        self.ng, p1, p2, self.parts = hu.paper_parts(nominal, True)
        self.hu_gain = nominal.ts * hu.K * nominal.inductance / hu.paper_normalizer(p1, p2)
        kp, ki = nominal.inductance * tune, nominal.resistance * tune
        self.tracking_beta = -math.expm1(-tune * nominal.ts)
        self.pi = hu.CurrentPIParameters(
            kp, ki, kp, ki, self.bus / math.sqrt(3), cfg["reference_limit_a"], tune
        )

        if controller in ("hu_return", "hu_return_edge"):
            self.returner = NominalReturn(
                nominal, self.eq, self.pi.voltage_limit_v, cfg["max_horizon_ticks"]
            )

    def limited(self, voltage):
        return complex(*self.hu.average_svpwm(voltage.real, voltage.imag, self.bus)[:2])

    def command(self, current, memory, previous_error, ref):
        error = ref - current
        if self.mode == "pi":
            p = self.pi
            feed = self.eq + 1j * self.nominal.w * self.nominal.inductance * current
            u = self.hu.current_control_step(
                p,
                self.hu.CurrentPIState(memory.real, memory.imag),
                reference_d_a=ref.real,
                reference_q_a=ref.imag,
                measured_d_a=current.real,
                measured_q_a=current.imag,
                period_s=self.nominal.ts,
                feedforward_d_v=feed.real,
                feedforward_q_v=feed.imag,
            )
            check(not u.current_reference_limited, "fixture exceeded frozen reference limit")
            requested = memory + (p.kp_d_v_per_a + p.ki_d_v_per_as * self.nominal.ts) * error + feed
            word = Word(requested, complex(u.vd_v, u.vq_v))
            mem = complex(u.next_state.integral_d_v, u.next_state.integral_q_v)
            return word, word, mem, error
        # Scale the original v0 by Ts so the stored memory and perturbations have units of volts.
        a, b, c, d = self.parts
        mem = memory + self.hu_gain * (error - self.ng * previous_error)
        u1 = self.eq + (a * mem + b * memory) / self.nominal.ts
        u2 = self.eq + (c * mem + d * memory) / self.nominal.ts
        if self.mode in ("hu_tracking", "hu_return", "hu_return_edge"):
            # Both circular limits are known at issue time on this stiff bus. Only the next
            # memory changes. The two original commands keep their assigned latch times.
            g1, g2 = a / self.nominal.ts, c / self.nominal.ts
            applied1 = self.limited(u1)
            applied2 = self.limited(u2)
            residual = g1.conjugate() * (applied1 - u1) + g2.conjugate() * (applied2 - u2)
            mem += self.tracking_beta * residual / (abs(g1) ** 2 + abs(g2) ** 2)
        return Word(u1, u1), Word(u2, u2), mem, error

    def hold(self, current, word, t):
        theta = self.actual.w * t
        alpha, beta = self.hu.inverse_park(word.sent.real, word.sent.imag, theta)
        alpha, beta, duty = self.hu.average_svpwm(alpha, beta, self.bus)
        voltage = complex(*self.hu.park(alpha, beta, theta))
        after = self.g * current + (self.h * voltage - self.emf_integral) / self.actual.inductance
        return after, voltage, duty

    def local_step(self, x):
        """Physical tick about zero current. Input and output pending voltage are deviations."""
        if self.mode in ("hu_return", "hu_return_edge"):
            i, pending = x[0], self.eq + x[-1]
            u1, u2, _ = self.returner.words(i, self.limited(pending))
            half, _, _ = self.hold(i, Word(pending, pending), 0.0)
            end, _, _ = self.hold(half, u1, self.actual.h)
            return np.array([end, u2.sent - self.eq], dtype=complex)
        i, memory, pending = x[0], x[1], self.eq + x[-1]
        old_error = x[2] if self.mode != "pi" else 0j
        u1, u2, memory, error = self.command(i, memory, old_error, 0j)
        half, _, _ = self.hold(i, Word(pending, pending), 0.0)
        end, _, _ = self.hold(half, u1, self.actual.h)
        state = [end, memory]
        if self.mode != "pi":
            state.append(error)
        return np.array([*state, u2.sent - self.eq], dtype=complex)

    def jacobian(self):
        n = {"pi": 3, "hu_dual": 4, "hu_tracking": 4, "hu_return": 2, "hu_return_edge": 2}[
            self.mode
        ]
        result = np.empty((2 * n, 2 * n))
        for col in range(2 * n):
            delta = np.zeros(n, dtype=complex)
            delta[col // 2] = (1j if col % 2 else 1) * 1e-4
            diff = (self.local_step(delta) - self.local_step(-delta)) / 2e-4
            result[:, col] = diff.view(float)
        return result

    def issue(self, current, memory, old_error, ref, carry, released, limited_pulse, reason):
        """Issue both words before either can reach its latch."""
        u1, u2, mem, error = self.command(current, memory, old_error, ref)
        clipping = max(abs(u1.request), abs(u2.request)) > self.pi.voltage_limit_v + 1e-10
        if ref:
            limited_pulse |= clipping
        elif released and not reason and self.mode in ("hu_return", "hu_return_edge"):
            if limited_pulse:
                reason = 1
            elif self.mode == "hu_return_edge" and clipping:
                reason = 2
        horizon = 0
        if reason:
            u1, u2, horizon = self.returner.words(current, self.limited(carry.sent))
            mem = error = 0j
        return u1, u2, mem, error, limited_pulse, reason, horizon

    def pulse(self, cfg, target):
        current = memory = old_error = 0j
        carry = Word(self.eq, self.eq)
        release = cfg["pre_ticks"] + cfg["pulse_ticks"]
        rows = []
        limited_pulse = False
        reason = 0
        for tick in range(release + cfg["recovery_ticks"]):
            ref = 1j * target if cfg["pre_ticks"] <= tick < release else 0j
            u1, u2, mem, error, limited_pulse, reason, horizon = self.issue(
                current, memory, old_error, ref, carry, tick >= release, limited_pulse, reason
            )
            for half, (word, origin, slot) in enumerate(((carry, tick - 1, 2), (u1, tick, 1))):
                t = (tick * 2 + half) * self.actual.h
                end, applied, duty = self.hold(current, word, t)
                rows.append(
                    (
                        t,
                        tick,
                        origin,
                        slot,
                        ref.imag,
                        current.real,
                        current.imag,
                        end.real,
                        end.imag,
                        word.request.real,
                        word.request.imag,
                        word.sent.real,
                        word.sent.imag,
                        applied.real,
                        applied.imag,
                        *duty,
                        memory.real,
                        memory.imag,
                    )
                )
                if self.mode in ("hu_return", "hu_return_edge"):
                    rows[-1] += (int(bool(reason)), horizon)
                if self.mode == "hu_return_edge":
                    rows[-1] += (reason,)
                current = end
            carry, memory, old_error = u2, mem, error
        table = np.asarray(rows)
        types = {"tick": "<i4", "word_tick": "<i4", "word_slot": "|u1"}
        names = COLUMNS
        if self.mode in ("hu_return", "hu_return_edge"):
            names += ("return_active", "horizon_ticks")
            types.update(return_active="|u1", horizon_ticks="<i4")
        if self.mode == "hu_return_edge":
            names += ("trigger_reason",)
            types["trigger_reason"] = "|u1"
        return {name: table[:, i].astype(types.get(name, "<f8")) for i, name in enumerate(names)}


def calibrate(hu, cfg, hz):
    nominal = hu.Case(
        cfg["resistance_ohm"],
        cfg["nominal_inductance_h"],
        hz,
        cfg["period_s"],
        cfg["halves_per_tick"],
        cfg["delay_halves"],
    )
    f = hu.frequency_grid(nominal.ts)
    response = hu.closed_paper(hu.paper_loop(nominal, f, True))[:, 1, 1]
    bandwidth, _ = hu.crossing(f, response, 1 / math.sqrt(2))
    tune = hu.match_pi(nominal, bandwidth)
    return nominal, tune, bandwidth


def produce_matrix(out, hu, cfg0, stage):
    (out / "traces").mkdir(parents=True)
    trace_hashes, references, matrices, tuning = {}, {}, {}, {}
    protocol = PROTOCOLS[stage]
    for _, cfg in groups(cfg0, stage):
        for hz in cfg["electrical_hz"]:
            nominal, tune, bandwidth = calibrate(hu, cfg, hz)
            tuning[str(hz)] = {"pi_tune_rad_s": tune, "hu_q_bandwidth_hz": bandwidth}
            for scale in cfg["inductance_scale"] + cfg["pole_stress_scales"]:
                for mode in cfg["controllers"]:
                    loop = Loop(hu, cfg, nominal, scale, mode, tune)
                    name = key(hz, scale, mode)
                    matrices[name] = loop.jacobian().tolist()
                    if scale in cfg["pole_stress_scales"]:
                        continue
                    if stage == "baseline":
                        anchor, limited = hu.simulate(nominal, loop.actual, mode, tune, exact=True)
                        check(limited == 0, "upstream small-signal anchor unexpectedly clipped")
                        references[name] = anchor[:, :4]
                    for target in cfg["pulse_q_a"]:
                        filename = "traces/" + key(hz, scale, mode, target) + ".npz"
                        np.savez_compressed(out / filename, **loop.pulse(cfg, target))
                        trace_hashes[filename] = sha(out / filename)
    if references:
        np.savez_compressed(out / "small-signal-reference.npz", **references)
        trace_hashes["small-signal-reference.npz"] = sha(out / "small-signal-reference.npz")
    write(out / "tick-jacobians.json", matrices)
    trace_hashes["tick-jacobians.json"] = sha(out / "tick-jacobians.json")
    write(
        out / "manifest.json",
        {
            "schema": read(protocol)["schema"],
            "evidence_level": cfg0["evidence_level"],
            "contract_sha256": sha(protocol),
            "hu_source_commit": cfg0["hu_source_commit"],
            "tuning": tuning,
            "files": trace_hashes,
        },
    )


def run(directory, hu_source):
    directory = directory.resolve()
    check(not directory.exists(), "choose a new output directory")
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory.parent) as temp:
        out = Path(temp) / "result"
        out.mkdir()
        cfg = read(CONTRACT)
        hu = upstream(hu_source.resolve(), cfg)
        for stage in PROTOCOLS:
            produce_matrix(out if stage == "baseline" else out / stage, hu, cfg, stage)
        out.rename(directory)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--hu-source", type=Path, default=ROOT / "hu-source")
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    run(args.output, args.hu_source)
    print(f"Produced frozen control/voltage traces and internal-state Jacobians in {args.output}")
