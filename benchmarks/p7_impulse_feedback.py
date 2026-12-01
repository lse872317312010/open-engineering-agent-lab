"""Causal shaft-impulse feedback from sampled encoder angle and scheduled load."""

import math
from collections import deque


class ImpulseFeedback:
    """Use a five-interval speed estimate and bound the extra q-axis current."""

    speed_ticks = 5

    def __init__(self, case):
        self.ts = case["sample_period_s"]
        self.inertia = case["rotor_inertia_kg_m2"]
        self.drag = case["viscous_damping_nm_per_rad_s"]
        self.gain = case["impulse_gain_a_per_nms"]
        self.enable_s = case.get("impulse_enable_ms", 0.0) / 1000
        self.load_scale = case.get("impulse_load_scale", 1.0)
        if not all(
            math.isfinite(v) and v >= 0 for v in (self.gain, self.load_scale, self.enable_s)
        ):
            raise ValueError("impulse gain and load estimate scale must be finite and nonnegative")
        self.limit = case["reference_current_limit_a"]
        self.trim_limit_a = case.get("impulse_trim_limit_a", 0.20)
        if (
            not math.isfinite(self.trim_limit_a)
            or self.trim_limit_a < 0
            or ("impulse_trim_limit_a" in case and self.trim_limit_a > self.limit)
        ):
            raise ValueError("impulse trim limit must be within the reference current limit")
        self.ramp = case.get("brake_ramp_ms", 0) / 1000
        self.angles = deque(maxlen=self.speed_ticks + 1)
        self.start = None
        self.last_load = 0.0

    def sample(self, tick, angle, load, target, base):
        self.angles.append(angle)
        span = len(self.angles) - 1
        speed = (angle - self.angles[0]) / (span * self.ts) if span else 0.0
        status = None
        command = base
        if target is None or not span:
            self.start = None
        else:
            if self.start is None:
                self.start = tick
                self.angle0 = angle
                self.speed0 = speed
                self.load_impulse = 0.0
            else:
                self.load_impulse += self.last_load * self.ts
            elapsed = (tick - self.start) * self.ts
            estimate = (
                self.inertia * (speed - self.speed0)
                + self.load_impulse
                + self.drag * (angle - self.angle0)
            )
            request = target * elapsed
            raw = self.gain * (request - estimate)
            bounded = min(self.trim_limit_a, max(-self.trim_limit_a, raw))
            ramp = min(1.0, elapsed / self.ramp) if self.ramp else 1.0
            trim = bounded * ramp if elapsed >= self.enable_s else 0.0
            command = min(self.limit, max(-self.limit, base + trim))
            status = dict(
                tick=tick,
                time_s=tick * self.ts,
                speed_read_rad_s=speed,
                impulse_est_nms=estimate,
                impulse_ref_nms=request,
                base_a=base,
                trim_requested_a=raw,
                trim_applied_a=command - base,
                command_a=command,
            )
        self.last_load = self.load_scale * load
        return command, status
