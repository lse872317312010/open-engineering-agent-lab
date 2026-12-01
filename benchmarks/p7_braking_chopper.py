"""Sampled hysteretic brake resistor with a latched, delayed turn-on command."""

import math


class BrakingChopper:
    def __init__(self, on_v, off_v, ohm, delay_ticks, offset_v=0):
        if not (math.isfinite(on_v) and 0 < off_v < on_v and math.isfinite(ohm) and ohm > 0):
            raise ValueError("require finite positive resistance and 0 < release < trip voltage")
        if not isinstance(delay_ticks, int) or delay_ticks < 0:
            raise ValueError("turn-on delay must be a nonnegative integer number of samples")
        self.on_v, self.off_v, self.ohm = on_v, off_v, ohm
        if not math.isfinite(offset_v):
            raise ValueError("overvoltage measurement offset must be finite")
        self.offset_v = offset_v
        self.delay_ticks = delay_ticks
        self.active = False
        self.due = None
        self.last_tick = -1
        self.events = []
        self.energy_j = 0.0

    def sample(self, tick, voltage, *, filtered_v=None):
        if self.last_tick == tick:
            return
        if tick != self.last_tick + 1:
            raise ValueError("discontinuous overvoltage protection clock")
        self.last_tick = tick
        measured = (voltage if filtered_v is None else filtered_v) + self.offset_v
        if self.active:
            if measured <= self.off_v:
                self.active = False
                self.events.append((tick, "off", voltage))
        else:
            if self.due is None and measured >= self.on_v:
                self.due = tick + self.delay_ticks
                self.events.append((tick, "detect", voltage))
            if self.due == tick:
                self.active = True
                self.due = None
                self.events.append((tick, "on", voltage))

    def config(self):
        return dict(
            offset_v=self.offset_v,
            on_v=self.on_v,
            off_v=self.off_v,
            ohm=self.ohm,
            delay_ticks=self.delay_ticks,
            events=self.events,
        )
