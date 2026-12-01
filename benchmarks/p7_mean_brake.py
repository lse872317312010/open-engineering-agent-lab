"""Causal, positive-motion period-mean torque controller for the characterized SPMSM."""

import math

import numpy as np
from p7_cycle_envelope import AXIS


def mean_nodes(envelope):
    values = np.mean([envelope.nodes(i / 2)[0][:, 0] for i in range(180)], axis=0)
    if not np.all(np.diff(values) > 0):
        raise ValueError("mean torque must increase with iq on this machine")
    return values


class PeriodMeanBrake:
    def __init__(
        self, envelope, target, limit, gain, ripple_amplitude=0.0, ramp_s=0.0, sector_bias_nm=None
    ):
        if sector_bias_nm is not None and (
            len(sector_bias_nm) != 6 or not all(math.isfinite(v) for v in sector_bias_nm)
        ):
            raise ValueError("expected six finite sector corrections")
        self.sector_bias_nm = sector_bias_nm
        self.envelope = envelope
        self.target = target
        self.limit = limit
        self.gain = gain
        if type(ripple_amplitude) not in (int, float) or not 0 <= ripple_amplitude <= 1:
            raise ValueError("ripple amplitude must be between 0 and 1 A")
        if not math.isfinite(ramp_s) or ramp_s < 0:
            raise ValueError("brake ramp duration must be finite and nonnegative")
        self.ramp_s = ramp_s
        self.ripple_amplitude = ripple_amplitude
        self.harmonic = np.zeros(2)
        if ripple_amplitude:
            angles = np.arange(180) / 2
            phase = np.deg2rad(24 * angles)
            cogging = np.asarray([envelope.nodes(a)[0][1, 0] for a in angles])
            coefficients = 2 * np.array([np.cos(phase), np.sin(phase)]) @ cogging / len(angles)
            norm = np.linalg.norm(coefficients)
            if norm >= 1e-9:
                self.harmonic = coefficients / norm
        self.nodes = mean_nodes(envelope)
        self.reset()

    def reset(self):
        self.engaged_at = None
        self.q = float(np.clip(np.interp(self.target, self.nodes, AXIS), -self.limit, self.limit))
        self.previous = None
        self.start = None
        self.integral = 0.0

    def command(self, time, angle, measured_q):
        sample = float(self.envelope.sample(angle, float(np.clip(measured_q, -1, 1)))[0][0])
        events = []
        if self.previous is None or angle < self.previous[1]:
            self.start = time if angle % 15 == 0 else None
            self.integral = 0.0
        else:
            t0, a0, y0 = self.previous
            if time <= t0:
                raise ValueError("mean torque clock must advance")
            left_t, left_y = t0, y0
            for sector in range(math.floor(a0 / 15) + 1, math.floor(angle / 15) + 1):
                alpha = (15 * sector - a0) / (angle - a0)
                cross_t = t0 + alpha * (time - t0)
                cross_y = y0 + alpha * (sample - y0)
                if self.start is not None:
                    self.integral += (left_y + cross_y) * (cross_t - left_t) / 2
                    mean = self.integral / (cross_t - self.start)
                    if self.sector_bias_nm is not None:
                        mean -= self.sector_bias_nm[sector % 6]
                    k = int(self.q >= 0)
                    slope = self.nodes[k + 1] - self.nodes[k]
                    self.q = float(
                        np.clip(
                            self.q + self.gain * (self.target - mean) / slope,
                            -self.limit,
                            self.limit,
                        )
                    )
                    events.append((sector * 15, cross_t, mean, self.q))
                self.start, self.integral = cross_t, 0.0
                left_t, left_y = cross_t, cross_y
            if self.start is not None:
                self.integral += (left_y + sample) * (time - left_t) / 2
        self.previous = time, angle, sample
        command = self.q
        if self.ripple_amplitude:
            phase = math.radians(24 * (angle % 15))
            shape = self.harmonic[0] * math.cos(phase) + self.harmonic[1] * math.sin(phase)
            command -= min(self.ripple_amplitude, self.limit - abs(self.q)) * shape
            self.injection = command - self.q
        if self.ramp_s:
            if self.engaged_at is None:
                self.engaged_at = time
            command *= min(1.0, max(0.0, (time - self.engaged_at) / self.ramp_s))
        return command, sample, events
