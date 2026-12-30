"""Fixed-speed, balanced SPMSM behind a series RL and shunt C. Li et al., Eqs 1–3.

The native motor sees capacitor voltage. Mechanical speed is imposed. The last
three integration channels accumulate input, copper and shaft work in joules.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from oeal.models.pmsm import (
    MotorParameters,
    PMSMInput,
    PMSMState,
    electromagnetic_torque,
    state_derivative,
)
from oeal.multiphysics import rk4
from oeal.transforms import park


def _voltage(u):
    v = np.asarray(u, dtype=float)
    if v.shape != (2,) or not np.isfinite(v).all():
        raise ValueError("expected a finite inverter d,q voltage pair")
    return float(v[0]), float(v[1])


@dataclass(frozen=True)
class LCState:
    """Amplitude-invariant, instantaneous dq. Speed and angle belong to the rotor."""

    machine: PMSMState = PMSMState()
    iid_a: float = 0.0
    iiq_a: float = 0.0
    ufd_v: float = 0.0
    ufq_v: float = 0.0

    def __post_init__(self):
        if (
            not isinstance(self.machine, PMSMState)
            or not np.isfinite(self.machine.as_array()).all()
            or not np.isfinite(self.electrical()).all()
        ):
            raise ValueError("invalid machine or filter state")

    def electrical(self):
        return np.array(
            [self.iid_a, self.iiq_a, self.ufd_v, self.ufq_v, self.machine.id_a, self.machine.iq_a],
            dtype=float,
        )


@dataclass(frozen=True)
class HeldInterval:
    end: LCState
    input_j: float
    copper_j: float
    shaft_j: float
    balance_j: float
    peak_inverter_a: float
    peak_capacitor_v: float
    peak_motor_a: float


@dataclass(frozen=True)
class LCPlant:
    """Passive filter and OEAL surface machine. No inverter or controller state."""

    motor: MotorParameters
    lf_h: float
    rf_ohm: float
    cf_f: float

    def __post_init__(self):
        if (
            not isinstance(self.motor, MotorParameters)
            or self.motor.d_inductance_h != self.motor.q_inductance_h
        ):
            raise ValueError("requires equal d and q inductances")
        if not all(math.isfinite(x) and x > 0 for x in (self.lf_h, self.cf_f)):
            raise ValueError("Lf and Cf must be finite and positive")
        if not math.isfinite(self.rf_ohm) or self.rf_ohm < 0:
            raise ValueError("Rf must be finite and nonnegative")

    def energy(self, state: LCState):
        a, b, c, d, i, j = state.electrical()
        return float(
            0.75
            * (
                self.lf_h * (a * a + b * b)
                + self.cf_f * (c * c + d * d)
                + self.motor.d_inductance_h * (i * i + j * j)
            )
        )

    def _rhs(self, x, rotor, u):
        a, b, c, d, i, j = x[:6]
        w = self.motor.pole_pairs * rotor.mechanical_speed_rad_s
        m = PMSMState(i, j, rotor.mechanical_speed_rad_s, rotor.mechanical_angle_rad)
        dx = state_derivative(m, PMSMInput(c, d), self.motor)
        return np.array(
            [
                (u[0] - self.rf_ohm * a - c) / self.lf_h + w * b,
                (u[1] - self.rf_ohm * b - d) / self.lf_h - w * a,
                (a - i) / self.cf_f + w * d,
                (b - j) / self.cf_f - w * c,
                dx.id_a,
                dx.iq_a,
                1.5 * (u[0] * a + u[1] * b),
                1.5
                * (
                    self.rf_ohm * (a * a + b * b)
                    + self.motor.stator_resistance_ohm * (i * i + j * j)
                ),
                electromagnetic_torque(m, self.motor) * m.mechanical_speed_rad_s,
            ]
        )

    def rates(self, state: LCState, inverter_v):
        """Electrical derivatives in state order, followed by input/copper/shaft W."""
        result = self._rhs(state.electrical(), state.machine, _voltage(inverter_v))
        if not np.all(np.isfinite(result)):
            raise ValueError("nonfinite electrical rate or power")
        return result

    def advance(self, state: LCState, inverter_v, period_s, *, substeps=16, stationary=False):
        """Hold the starting dq word in dq or in stationary axes for one interval.

        Peaks include initial and substep endpoints only. The mechanical port
        extracts electromagnetic shaft work at the imposed speed.
        """
        if (
            not math.isfinite(period_s)
            or period_s <= 0
            or type(substeps) is not int
            or not 1 <= substeps <= 4096
            or type(stationary) is not bool
        ):
            raise ValueError("invalid period, substeps or hold frame")
        dt = period_s / substeps
        m = state.machine
        w = self.motor.pole_pairs * m.mechanical_speed_rad_s
        natural = math.sqrt((1 / self.lf_h + 1 / self.motor.d_inductance_h) / self.cf_f)
        damping = max(
            self.rf_ohm / self.lf_h, self.motor.stator_resistance_ohm / self.motor.d_inductance_h
        )
        if dt == 0 or dt * (abs(w) + natural + damping) > 0.25:
            raise ValueError("refine substeps for this electrical time scale")
        u = _voltage(inverter_v)

        def flow(t, x):
            return self._rhs(x, m, park(*u, w * t) if stationary else u)

        x = np.r_[state.electrical(), np.zeros(3)]
        peaks = np.hypot(x[:6:2], x[1:6:2])
        for k in range(substeps):
            x = rk4(flow, k * dt, x, dt)
            peaks = np.maximum(peaks, np.hypot(x[:6:2], x[1:6:2]))
        rotor = PMSMState(
            float(x[4]),
            float(x[5]),
            m.mechanical_speed_rad_s,
            m.mechanical_angle_rad + period_s * m.mechanical_speed_rad_s,
        )
        end = LCState(rotor, *map(float, x[:4]))
        residual = self.energy(end) - self.energy(state) - x[6] + x[7] + x[8]
        if not math.isfinite(residual):
            raise ValueError("invalid energy residual")
        return HeldInterval(end, *map(float, x[6:]), float(residual), *map(float, peaks))
