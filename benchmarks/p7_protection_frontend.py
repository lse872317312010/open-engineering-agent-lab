"""Protection ADC with a phase-shifted clock and a continuous first-order input filter."""

import math


class ProtectionFrontend:
    def __init__(self, source_v, period_s, phase_us, filter_us, esr_ohm):
        if not all(math.isfinite(v) for v in (period_s, phase_us, filter_us, esr_ohm)):
            raise ValueError("clock, filter and ESR must be finite")
        if not (0 <= phase_us * 1e-6 < period_s and filter_us >= 0 and esr_ohm >= 0):
            raise ValueError(
                "phase must fit the sample period; filter time and ESR are nonnegative"
            )
        self.phase = phase_us * 1e-6
        self.period = period_s
        self.tau = filter_us * 1e-6
        self.esr = esr_ohm
        self.cap_v = self.terminal = self.filtered = source_v
        self.heat = 0.0
        self.adc = []

    def pieces(self, now, duration, chopper):
        """Split at the next ADC aperture, retaining the left-limit reading at PWM edges."""
        stop = now + duration
        while True:
            n = len(self.adc)
            sample = self.phase + n * self.period
            if abs(now - sample) <= 1e-13:
                read = self.filtered + chopper.offset_v
                self.adc.append([sample, self.terminal, self.filtered, read])
                chopper.sample(n, self.terminal, filtered_v=self.filtered)
                sample += self.period
            if sample < now:
                raise ValueError("missed protection clock edge")
            if sample >= stop - 1e-13:
                yield stop - now
                return
            yield sample - now
            now = sample

    def advance(self, dt, cap_a, capacitance):
        start = self.cap_v + self.esr * cap_a
        self.cap_v += dt * cap_a / capacitance
        self.terminal = self.cap_v + self.esr * cap_a
        if self.tau:
            x = dt / self.tau
            gain = -math.expm1(-x)
            ramp = x * (0.5 - x / 6) if x < 1e-5 else 1 - gain / x
            self.filtered += gain * (start - self.filtered) + ramp * (self.terminal - start)
        else:
            self.filtered = self.terminal
        self.heat += dt * self.esr * cap_a**2
        return dict(
            cap_v=self.cap_v,
            bus_start_v=start,
            cap_a=cap_a,
            filtered_v=self.filtered,
            esr_j=self.heat,
        )

    def config(self):
        return dict(
            phase_us=self.phase * 1e6,
            filter_us=self.tau * 1e6,
            esr_ohm=self.esr,
            sample_period_s=self.period,
            samples=self.adc,
        )
