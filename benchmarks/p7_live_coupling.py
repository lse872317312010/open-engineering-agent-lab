"""Implicit field/circuit/mechanics interface for the open PMSM benchmark."""

from dataclasses import dataclass

import numpy as np
from p7_live_xfemm import FieldSample
from scipy.optimize import root

from oeal.transforms import clarke


@dataclass(frozen=True)
class MotorState:
    current_ab_a: np.ndarray
    theta_rad: float
    speed_rad_s: float
    field: FieldSample

    @property
    def flux_ab_wb(self):
        return np.asarray(clarke(*self.field.flux_abc_wb)[:2])


@dataclass(frozen=True)
class CoupledStep:
    state: MotorState
    flux_residual_wb: float
    speed_residual_rad_s: float


def advance(state, dwell_s, voltage_ab, resistance, load, inertia, damping, tangent, field,
            *, flux_tolerance, speed_tolerance, pole_pairs=1, voltage_from_current=None):
    """Solve Faraday's law and rotor momentum with a live field response at each iterate."""
    old_flux = state.flux_ab_wb
    old_speed = state.speed_rad_s
    half = dwell_s / 2
    old_current = state.current_ab_a
    induced = pole_pairs * old_speed * np.array([-old_flux[1], old_flux[0]])
    jacobian_i = tangent + half * resistance * np.eye(2)
    induction_scale = np.linalg.norm(tangent, ord=2)
    jacobian = np.zeros((3, 3))
    jacobian[:2, :2] = jacobian_i / induction_scale
    jacobian[2, 2] = 1 + half * damping / inertia
    guess_i = old_current + np.linalg.solve(
        jacobian_i, dwell_s * (voltage_ab - resistance * old_current - induced))
    old_accel = (state.field.torque_nm - load - damping * old_speed) / inertia
    guess = np.r_[guess_i, old_speed + dwell_s * old_accel]

    cached = None
    trial = None

    def residual(z):
        nonlocal cached, trial
        if cached is None or not np.array_equal(cached, z):
            theta = state.theta_rad + half * (old_speed + z[2])
            trial = MotorState(z[:2].copy(), theta, z[2], field(z[:2], theta))
            cached = z.copy()
        applied = voltage_ab if voltage_from_current is None else voltage_from_current(z[:2])
        flux_error = trial.flux_ab_wb - old_flux - dwell_s * (
            applied - .5 * resistance * (old_current + z[:2]))
        speed_error = z[2] - old_speed - half / inertia * (
            state.field.torque_nm + trial.field.torque_nm - 2 * load
            - damping * (old_speed + z[2]))
        return np.r_[flux_error / induction_scale, speed_error]

    solved = root(residual, guess, jac=lambda _: jacobian, method="hybr",
                  options={"xtol": 1e-8, "maxfev": 24})
    error = residual(solved.x)
    flux_error = float(np.linalg.norm(error[:2], ord=np.inf) * induction_scale)
    speed_error = float(abs(error[2]))
    if not (flux_error <= flux_tolerance and speed_error <= speed_tolerance):
        raise RuntimeError(
            f"field/circuit coupling failed: {flux_error:.3g} Wb, "
            f"{speed_error:.3g} rad/s ({solved.message})"
        )
    return CoupledStep(trial, flux_error, speed_error)
