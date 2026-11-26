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
    def __init__(self, envelope, target, limit, gain):
        self.envelope = envelope
        self.target = target
        self.limit = limit
        self.gain = gain
        self.nodes = mean_nodes(envelope)
        self.reset()

    def reset(self):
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
        return self.q, sample, events
