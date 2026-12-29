"""Fixed-speed dq holds for the bounded C/D benchmarks. No adapter or registration."""

from functools import lru_cache

import numpy as np
from scipy.linalg import expm

from oeal.models import PMSMInput, PMSMState, state_derivative
from oeal.multiphysics import rk4


@lru_cache(maxsize=256)
def matrix(motor, omega, dt):
    """Independent exact augmented flow in [id, iq, ud, uq, 1]."""
    r, d, q = motor.stator_resistance_ohm, motor.d_inductance_h, motor.q_inductance_h
    a = np.zeros((5, 5))
    a[0] = [-r / d, omega * q / d, 1 / d, 0.0, 0.0]
    a[1] = [-omega * d / q, -r / q, 0.0, 1 / q, -omega * motor.flux_linkage_wb / q]
    m = expm(dt * a)[:2]
    m.flags.writeable = False
    return m


def advance(motor, omega, x, u, dt, parts=1):
    """Canonical OEAL electrical projection. Mechanical speed supplied externally."""
    wm = omega / motor.pole_pairs
    command = PMSMInput(*u)

    def slope(t, i):
        z = state_derivative(PMSMState(*i, wm, wm * t), command, motor)
        return np.array([z.id_a, z.iq_a])

    if parts < 1 or dt <= 0 or not np.isfinite([dt, omega]).all():
        raise ValueError("invalid hold")
    for j in range(parts):
        x = rk4(slope, j * dt / parts, x, dt / parts)
    return x
