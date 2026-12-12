"""Sensor boundary and multirate speed-to-current adapter for the existing Hu loop."""

import math
from collections import deque

import numpy as np
from protocol import CFG, KT, PERIOD, SPEC, STRIDE, WINDOW


def quantize(value, step, low, high):
    return max(low, min(high, round(value / step)))


def encoder_speed(previous, current, elapsed, count):
    delta = (current - previous + count // 2) % count - count // 2
    return delta * math.tau / (count * elapsed)


class Feedback:
    def __init__(self, fixture, task, profile, *, setup=None):
        self.setup = SPEC["fixtures"][fixture] if setup is None else setup
        self.profile = profile
        self.speed = task == "speed"
        self.steps = (
            SPEC["speed_ticks"]
            if self.speed
            else sum(CFG[k] for k in ("pre_ticks", "pulse_ticks", "recovery_ticks"))
        )
        self.count = 1 << SPEC["encoder_bits"]
        self.codes = 1 << SPEC["adc_bits"]
        self.window = deque(maxlen=STRIDE + 1)
        self.records = []
        self.raw_codes = []
        self.previous_half = None
        self.q_ref = 0.0
        self.w_ref = self.setup["initial_rad_s"]
        if self.speed:
            from motulator.drive.control._common import SpeedController

            self.pi = SpeedController(
                SPEC["J_kg_m2"], SPEC["alpha_rad_s"], tau_M_max=KT * CFG["reference_limit_a"]
            )
            self.pi.u_i = self.pi.k_t * self.w_ref

    def command(self, k, speed):
        if k % STRIDE == 0:
            if k == SPEC["step_tick"]:
                self.w_ref += self.setup["increment_rad_s"]
            torque = self.pi.compute_output(self.w_ref, speed)
            self.pi.update(WINDOW, torque)
            self.q_ref = torque / KT
        return self.q_ref

    def configure(self, g, b, equilibrium):
        self.g, self.b, self.equilibrium = g, b, equilibrium

    def capture_half(self, k, state, bus, first):
        if self.profile in ("lag", "predict"):
            self.previous_half = ((k + 0.5) * PERIOD, state, bus, first)

    def sample(self, k, state, bus, zero):
        from oeal.transforms import clarke, park

        instant = k * PERIOD
        if self.previous_half is not None:
            instant, state, bus, first = self.previous_half
        angle, speed = state.theta_rad, state.speed_rad_s
        current = state.current_ab_a
        if self.profile != "ideal":
            half = self.codes // 2
            lsb = SPEC["current_range_a"] / half
            v_step = SPEC["bus_fullscale_v"] / self.codes
            a, b = [quantize(x, lsb, -half, half - 1) for x in state.field.current_abc_a[:2]]
            v = quantize(bus, v_step, 0, self.codes - 1)
            count = round(angle * self.count / math.tau) % self.count
            self.raw_codes.append((a, b, v, count))
            current = clarke(a * lsb, b * lsb, -(a + b) * lsb)[:2]
            bus = v * v_step
            angle = count * math.tau / self.count
            self.window.append((instant, count))
            speed = self.setup["initial_rad_s"]
            if len(self.window) > STRIDE:
                start, before = self.window[0]
                speed = encoder_speed(before, count, instant - start, self.count)
        frame = zero + CFG["pole_pairs"] * angle
        measured = complex(*park(*current, frame))
        if self.profile == "predict" and self.previous_half is not None:
            # U1 of tick k-1 occupies the half between the old sample and tick k.
            # Do not use the future U2 latch, actual rail states or integrated voltage.
            phase = bus * first / CFG["counter_levels"]
            voltage = complex(*park(*clarke(*phase)[:2], frame))
            measured = self.g * measured + self.b * (voltage - self.equilibrium)
            angle += speed * PERIOD / 2
            frame = zero + CFG["pole_pairs"] * angle
        self.records.append((instant, measured.real, measured.imag, angle, speed, bus))
        return measured, frame, speed, bus

    def channels(self):
        names = (
            "sample_s",
            "seen_id_a",
            "seen_iq_a",
            "seen_theta_rad",
            "seen_speed_rad_s",
            "seen_bus_v",
        )
        channels = dict(zip(names, np.asarray(self.records).T, strict=True))
        if self.raw_codes:
            names = ("adc_a", "adc_b", "adc_bus", "encoder")
            channels.update(zip(names, np.asarray(self.raw_codes, dtype="<i4").T, strict=True))
        return channels
