"""Convert an offline slotted torque-table target to a sampled q-axis reference."""

import math

import numpy as np


class ReverseTorqueReference:
    """Invert the monotone, nonpositive-current slice inside its measured angle range."""

    def __init__(self, config, current_limit):
        self.angles = np.asarray(config["mechanical_angles_deg"], dtype=float)
        self.currents = np.asarray(config["iq_axis_a"], dtype=float)
        self.torques = np.asarray(config["upper_torque_nm"], dtype=float)
        self.target_nm = float(config["target_torque_nm"])
        if not math.isfinite(self.target_nm) or self.target_nm >= 0:
            raise ValueError("the reverse torque target must be finite and strictly negative")
        for axis in (self.angles, self.currents):
            if (axis.ndim != 1 or axis.size < 2 or not np.isfinite(axis).all()
                    or np.any(np.diff(axis) <= 0)):
                raise ValueError("torque-table axes must be finite and strictly increasing")
        if self.currents[0] != -current_limit or self.currents[-1] != 0:
            raise ValueError("torque-table q axis must cover the configured negative current limit")
        if (self.torques.shape != (self.angles.size, self.currents.size)
                or not np.isfinite(self.torques).all()
                or np.any(np.diff(self.torques, axis=1) <= 0)):
            raise ValueError("every torque-table row must strictly increase with q current")

    def select(self, angle_deg):
        if not self.angles[0] <= angle_deg <= self.angles[-1]:
            return None
        stroke = np.array([np.interp(angle_deg, self.angles, column) for column in self.torques.T])
        iq_a = float(np.interp(self.target_nm, stroke, self.currents))
        estimated_nm = float(np.interp(iq_a, self.currents, stroke))
        status = "within_map"
        if self.target_nm < stroke[0]:
            status = "negative_limit"
        elif self.target_nm > stroke[-1]:
            status = "zero_limit"
        return iq_a, estimated_nm, status
