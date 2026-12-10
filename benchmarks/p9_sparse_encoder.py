"""Causal shaft estimators for sparse incremental information from an absolute encoder."""

import math

from p9_target_loop import TS

from oeal.transforms import clarke


class ShaftCode:
    """Only an integer mechanical angle code crosses the simulated sensor port."""

    def __init__(self, bits=14):
        self.codes = 1 << bits
        self.scale = math.tau / self.codes

    def __call__(self, mechanical_angle):
        return (round(mechanical_angle / self.scale) % self.codes) * self.scale, 0.0


class FluxEncoder:
    """Reconstruct speed using applied PWM history, the DC measurement, currents and a flux map."""

    def __init__(self, commissioning, *, bits=14, resistance=0.3, bandwidth=1600.0, flux_gain=1.0):
        self.map = commissioning
        self.flux_gain = flux_gain
        self.lsb = math.tau / (1 << bits)
        self.codes = 1 << bits
        self.resistance = resistance
        self.alpha = 1 - math.exp(-TS * bandwidth)
        self.pending = self.applied = (0.5, 0.5, 0.5)
        self.angle = 0.0
        self.speed = 0.0
        self.current = None
        self.bus = None
        self.code = None
        self.raw_speed = 0.0
        self.u_magnitude = 0.0
        self.flux_slope = 0.0

    def flux(self, current, angle):
        a, b, _ = clarke(*self.map.sample(current, angle).flux_abc_wb)
        return self.flux_gain * complex(a, b)

    def record_duty(self, duty):
        self.applied, self.pending = self.pending, tuple(round(4096 * x) / 4096 for x in duty)

    def step(self, code_angle, phase_currents, bus, *, measured_duty=None):
        code = round(code_angle / self.lsb) % self.codes
        currents = clarke(*phase_currents)[:2]
        if self.current is None:
            self.angle = code_angle
        else:
            a = self.angle
            da = 1e-5
            slope = (self.flux(currents, a + da) - self.flux(currents, a - da)) / (2 * da)
            delta_i_flux = self.flux(currents, a) - self.flux(self.current, a)
            mean_i = (complex(*currents) + complex(*self.current)) / 2
            duty = self.applied if measured_duty is None else measured_duty
            v = complex(*clarke(*duty)[:2]) * (bus + self.bus) / 2
            delta_flux = (v - self.resistance * mean_i) * TS - delta_i_flux
            if abs(slope) < 1e-5:
                raise ValueError("commissioned angle/flux slope too small for speed reconstruction")
            self.u_magnitude = abs(v)
            self.flux_slope = abs(slope)
            self.raw_speed = (slope.conjugate() * delta_flux).real / (abs(slope) ** 2 * TS)
            self.speed += self.alpha * (self.raw_speed - self.speed)
            a += self.raw_speed * TS
            delta = (code - self.code + self.codes // 2) % self.codes - self.codes // 2
            relative = math.remainder(a - code_angle, math.tau)
            if delta:
                relative = -math.copysign(0.5 * self.lsb, delta) + 0.5 * self.speed * TS
            self.angle = code_angle + max(-self.lsb / 2, min(self.lsb / 2, relative))
        self.current, self.bus, self.code = currents, bus, code
        return self.angle, self.speed


FLUX_FIELDS = (
    "code_angle_rad",
    "raw_flux_speed_rad_s",
    "flux_slope_wb_per_rad",
    "reconstructed_u_v",
)


class FluxFeedback:
    def __init__(self, inner, observer, adc_bits=None):
        self.inner, self.estimator = inner, observer
        self.adc_bits = adc_bits
        self.config = {
            **inner.config,
            "sensor": "14-bit code, measured currents/bus, delayed issued duty",
            "speed_estimator": "calibrated_stationary_flux_difference",
        }
        self.diagnostics = {}

    def step(
        self, *, i_abc_a, dc_bus_v, speed_ref_rad_s, encoder_position_rad, encoder_speed_rad_s
    ):
        if self.adc_bits is not None:
            levels = 1 << self.adc_bits
            i_abc_a = tuple(
                max(-levels // 2, min(levels // 2 - 1, round(i * levels / 4))) * 4 / levels
                for i in i_abc_a
            )
            dc_bus_v = max(0, min(levels - 1, round(dc_bus_v * levels / 20))) * 20 / levels
        angle, speed = self.estimator.step(encoder_position_rad, i_abc_a, dc_bus_v)
        duty = self.inner.step(
            i_abc_a=i_abc_a,
            dc_bus_v=dc_bus_v,
            speed_ref_rad_s=speed_ref_rad_s,
            encoder_position_rad=angle,
            encoder_speed_rad_s=speed,
        )
        self.estimator.record_duty(duty)
        self.diagnostics = {
            **self.inner.diagnostics,
            "code_angle_rad": encoder_position_rad,
            "raw_flux_speed_rad_s": self.estimator.raw_speed,
            "flux_slope_wb_per_rad": self.estimator.flux_slope,
            "reconstructed_u_v": self.estimator.u_magnitude,
        }
        return duty
