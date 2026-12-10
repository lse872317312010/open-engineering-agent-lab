"""Resolve complementary-gate turn-on delays and time-stamp the three motor terminal poles."""

import json
import math
from functools import partial
from pathlib import Path

import numpy as np
from p7_bridge import pole_voltages
from p9_coupled_bridge import SINK_EDGE_COLUMNS, CoupledBridge
from p9_startup_switching import dwells
from p9_target_loop import TS, field_step

PROTOCOL = Path(__file__).with_name("assets") / "p9-resistance-protocol.json"
SPEC = json.loads(PROTOCOL.read_bytes())
POLES = {"on_resistance_ohm": 0.0, "diode_drop_v": 0.0}


def bits(values):
    a, b, c = values
    return 4 * int(a) + 2 * int(b) + int(c)


class ComplementaryGates:
    """Keep the previous leg command and outstanding non-overlap time across carrier periods."""

    def __init__(self, blank_s):
        if not 0 <= blank_s < TS / 2:
            raise ValueError("invalid blanking time")
        self.blank_s = blank_s
        self.command = None
        self.ready = [-math.inf] * 3

    def intervals(self, spans, t):
        for command, duration in spans:
            end = t + duration
            if self.command is not None:
                for i in range(3):
                    if command[i] != self.command[i]:
                        self.ready[i] = t + self.blank_s
            self.command = command
            boundaries = sorted({t, end, *(e for e in self.ready if t + 1e-15 < e < end - 1e-15)})
            for lo, hi in zip(boundaries[:-1], boundaries[1:], strict=True):
                blank = tuple((lo + hi) / 2 < e for e in self.ready)
                yield lo, hi, command, blank
            t = end


class PoleCapture:
    """Three comparators and a common free-running timer, reporting completed PWM high times."""

    def __init__(self, timer_hz):
        ticks = round(TS * timer_hz)
        if ticks <= 0 or abs(ticks - TS * timer_hz) > 1e-9:
            raise ValueError("timer must resolve an integer number of clocks per control period")
        self.hz = timer_hz
        self.counter = self.latched_counter = 0
        self.period = ticks
        self.last = (0.5, 0.5, 0.5)
        self.counts = [0, 0, 0]

    def segment(self, start, end, rails):
        # Convert a shared edge once. Adjacent floating-point dwell endpoints can
        # straddle a half-clock by one ULP; a free-running timer has only one count.
        stop = round(end * self.hz)
        if end <= start or stop < self.counter or abs(start * self.hz - self.counter) > 0.50001:
            raise ValueError("terminal capture requires contiguous monotone intervals")
        length = stop - self.counter
        self.counter = stop
        for i, rail in enumerate(rails):
            self.counts[i] += rail * length

    def latch(self):
        if self.counter - self.latched_counter != self.period:
            raise ValueError("cannot latch an incomplete PWM period")
        self.latched_counter = self.counter
        self.last = tuple(n / self.period for n in self.counts)
        self.counts = [0, 0, 0]


class EdgeLog:
    """Store physical endpoints and three independent bit masks (request, blanking, pole)."""

    fields = (
        "tick",
        "end_s",
        "ia_a",
        "ib_a",
        "ic_a",
        "bus_mid_v",
        "bus_v",
        "winding_c",
        "copper_w",
    )

    def __init__(self):
        self.cols = [SINK_EDGE_COLUMNS.index(n) for n in self.fields]
        self.rows = []
        self.masks = (0, 0, 0)

    def writerow(self, row):
        self.rows.append((*self.masks, *(row[i] for i in self.cols)))

    def save(self, path):
        names = ("command_bits", "blank_bits", "pole_bits", *self.fields)
        cols = zip(*self.rows, strict=True)
        data = {
            k: np.asarray(
                v,
                dtype=np.uint8 if k.endswith("_bits") else np.int32 if k == "tick" else np.float64,
            )
            for k, v in zip(names, cols, strict=True)
        }
        np.savez_compressed(path, **data)


class DeadtimeBridge(CoupledBridge):
    def __init__(
        self, carrier, writer, temperature, deadtime_ns, *, locked=False, timer_hz=SPEC["timer_hz"]
    ):
        super().__init__(
            carrier,
            writer,
            temperature,
            regen_sink=True,
            field_solver=partial(field_step, locked_rotor=True) if locked else field_step,
        )
        self.gate_driver = ComplementaryGates(deadtime_ns * 1e-9)
        self.capture = PoleCapture(timer_hz)
        self.zero_cross_blank_phases = 0
        self.blank_phase_steps = 0
        self.config.update(deadtime_ns=deadtime_ns, pole_timer_hz=timer_hz, locked_shaft=locked)

    def __call__(self, table, state, t, applied, load, tangent, substeps):
        if substeps not in (1, 2, 4) or abs(t - self.last_time) > 1e-12:
            raise ValueError("inconsistent dead-time bridge clock")
        spans, realized = dwells(self.carrier, applied)
        self.max_duty_error = max(self.max_duty_error, float(np.max(abs(realized - applied))))
        flux_error = speed_error = 0.0
        volt_seconds = np.zeros(2)
        tick = round(t / TS)
        for start, end, command, blank in self.gate_driver.intervals(spans, t):
            dt = (end - start) / substeps
            for n in range(substeps):
                lo = start + n * dt
                before = state.field.current_abc_a
                # P7 diode polarity. At exactly zero current, use the commanded rail.
                rails = (
                    tuple(map(int, pole_voltages(command, blank, before, 1.0, POLES)))
                    if any(blank)
                    else command
                )
                self.writer.masks = (bits(command), bits(blank), bits(rails))
                state, fr, wr, volts = self.advance(
                    table, state, tick, lo, dt, rails, load, tangent
                )
                self.capture.segment(lo, lo + dt, rails)
                self.blank_phase_steps += sum(blank)
                if any(blank):
                    self.zero_cross_blank_phases += sum(
                        on and a * b < 0
                        for on, a, b in zip(blank, before, state.field.current_abc_a, strict=True)
                    )
                flux_error = max(fr, flux_error)
                speed_error = max(wr, speed_error)
                volt_seconds += dt * volts
        self.capture.latch()
        return state, flux_error, speed_error, volt_seconds / TS


def measurements(phases, bus):
    levels = 1 << SPEC["adc_bits"]
    amp = 2 * SPEC["phase_adc_peak_a"] / levels
    volt = SPEC["dc_adc_fullscale_v"] / levels
    i = tuple(max(-levels // 2, min(levels // 2 - 1, round(v / amp))) * amp for v in phases)
    return i, max(0, min(levels - 1, round(bus / volt))) * volt
