"""Matched encoder speed/current controllers with or without a commissioned torque map."""

import json
import math

import numpy as np
from p4_native_pi import f32
from p9_target_loop import BW, LD, LQ, MODEL_ZERO, PM, TABLE_SHA, TS, B, J, P, R, sha
from scipy.interpolate import CubicSpline

from oeal.foc import average_svpwm
from oeal.transforms import clarke, inverse_park, park

IQ_MAX = 0.50
ALPHA_S = 250.0
KT = 1.5 * P * PM
ENCODER_FIELDS = (
    "encoder_angle_rad",
    "encoder_speed_rad_s",
    "encoder_id_meas_a",
    "encoder_iq_meas_a",
    "speed_error_rad_s",
    "reference_accel_rad_s2",
    "torque_ff_nm",
    "speed_integrator_nm",
    "torque_request_nm",
    "commissioned_zero_torque_nm",
    "min_available_torque_nm",
    "max_available_torque_nm",
    "torque_limited",
    "iq_reference_a",
    "vd_command_v",
    "vq_command_v",
)


class TorqueMap:
    """Only the 273 offline torque measurements at id=0 enter the controller."""

    def __init__(self, samples):
        if samples.shape != (91, 3) or not np.all(np.isfinite(samples)):
            raise ValueError("expected 91 angles with three finite torque measurements")
        samples = samples.copy()
        samples[0] = samples[-1] = (samples[0] + samples[-1]) / 2
        self.curve = CubicSpline(np.arange(91), samples, axis=0, bc_type="periodic")

    @classmethod
    def from_file(cls, path):
        if sha(path) != TABLE_SHA:
            raise ValueError("commissioning requires the verified SPMSM_001 field table")
        data = json.loads(path.read_bytes())
        selected = {
            (p["angle_deg"], p["iq_a"]): p["values"][3] for p in data["points"] if p["id_a"] == 0
        }
        if len(selected) != 273:
            raise ValueError("incomplete zero-d-axis commissioning table")
        return cls(
            np.asarray([[selected[angle, iq] for iq in (-1.5, 0, 1.5)] for angle in range(91)])
        )

    def bounds(self, theta):
        low, zero, high = self.curve(math.degrees(theta) % 90.0)
        if not low < zero < high:
            raise ValueError("nonmonotone commissioned torque-current response")
        return (
            float(zero + (low - zero) * IQ_MAX / 1.5),
            float(zero),
            float(zero + (high - zero) * IQ_MAX / 1.5),
        )


class EncoderTracking:
    def __init__(self, core, tuned, commissioned=None):
        self.core = core
        self.kpd, self.kpq = BW * tuned[0], BW * tuned[1]
        self.map = commissioned
        self.integrator = 0.0
        self.current_state = [0.0, 0.0]
        self.previous_ref = 0.0
        self.diagnostics = {}
        self.config = dict(
            sensor="ideal_mechanical_encoder_position_and_speed",
            torque_map=commissioned is not None,
            torque_map_sha256=TABLE_SHA if commissioned is not None else None,
            torque_map_static_rows=273 if commissioned is not None else 0,
            iq_limit_a=IQ_MAX,
            speed_alpha_rad_s=ALPHA_S,
            kp_speed_nm_per_rad_s=2 * J * ALPHA_S,
            ki_speed_nm_per_rad=J * ALPHA_S**2,
            inner="oeal_pi_step_f32",
            current_kp_d_v_per_a=float(self.kpd),
            current_kp_q_v_per_a=float(self.kpq),
            current_ki_v_per_as=BW * R,
            control_period_s=TS,
            torque_constant_nm_per_a=KT,
            angle_offset_electrical_rad=MODEL_ZERO,
            load_port=False,
            torque_ff="J*(ref[k]-ref[k-1])/Ts + B*ref[k]",
        )

    def step(
        self, *, i_abc_a, dc_bus_v, speed_ref_rad_s, encoder_position_rad, encoder_speed_rad_s
    ):
        theta, omega = encoder_position_rad, encoder_speed_rad_s
        if dc_bus_v <= 0 or not all(
            math.isfinite(x) for x in (dc_bus_v, speed_ref_rad_s, theta, omega)
        ):
            raise ValueError("finite encoder and reference measurements and positive bus required")
        frame = MODEL_ZERO + P * theta
        d, q = park(*clarke(*i_abc_a)[:2], frame)
        low, zero, high = self.map.bounds(theta) if self.map else (-KT * IQ_MAX, 0.0, KT * IQ_MAX)
        accel = (speed_ref_rad_s - self.previous_ref) / TS
        self.previous_ref = speed_ref_rad_s
        ff = J * accel + B * speed_ref_rad_s
        error = speed_ref_rad_s - omega
        increment = TS * J * ALPHA_S**2 * error
        torque = ff + 2 * J * ALPHA_S * error + self.integrator + increment
        if (
            low <= torque <= high
            or (torque > high and increment < 0)
            or (torque < low and increment > 0)
        ):
            self.integrator += increment
        limited = min(high, max(low, torque))
        iq = IQ_MAX * (limited - zero) / ((high - zero) if limited >= zero else (zero - low))
        vd, vq, duty = self.current_command(d, q, iq, omega, frame, dc_bus_v)
        self.diagnostics = dict(
            encoder_angle_rad=theta,
            encoder_speed_rad_s=omega,
            encoder_id_meas_a=d,
            encoder_iq_meas_a=q,
            speed_error_rad_s=error,
            reference_accel_rad_s2=accel,
            torque_ff_nm=ff,
            speed_integrator_nm=self.integrator,
            torque_request_nm=torque,
            commissioned_zero_torque_nm=zero,
            min_available_torque_nm=low,
            max_available_torque_nm=high,
            torque_limited=int(limited != torque),
            iq_reference_a=iq,
            vd_command_v=vd,
            vq_command_v=vq,
        )
        return duty

    def current_command(self, d, q, iq, omega, frame, dc_bus_v):
        params = f32([self.kpd, BW * R, self.kpq, BW * R, dc_bus_v / math.sqrt(3), IQ_MAX, BW])
        inputs = f32([0.0, iq, d, q, TS, -P * omega * LQ * q, P * omega * (PM + LD * d)])
        status, result = self.core.step(params, self.current_state, inputs)
        if status:
            raise RuntimeError(f"native float32 dq PI rejected tracking sample: {status}")
        self.current_state = result[-2:]
        vd, vq = result[:2]
        return vd, vq, average_svpwm(*inverse_park(vd, vq, frame), dc_bus_v)[2]
