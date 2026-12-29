"""Independent SI replay of Hinkkanen et al., DOI 10.1109/TIA.2015.2495288, Figs. 4–5.

Integrate stator flux in stationary coordinates. Only the sample endpoints use
rotor currents. No compiled equations, generated parameters or primary plant.
"""

import math

import numpy as np
from scipy.integrate import solve_ivp

_PERIOD = 1 / 2000
_SPEED = math.tau * 200
_RESISTANCE = 0.55
_LD = 45.6e-3
_LQ = 6.84e-3
_I = np.eye(2)


def _rotation(angle):
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[c, -s], [s, c]])


def _sample(lq_ratio):
    """Excite two initial-current and two held-voltage basis vectors in parallel."""
    inductance = np.diag([_LD, _LQ * lq_ratio])
    reluctance = np.diag(1 / inductance.diagonal())
    zero = np.zeros_like(_I)
    initial = np.hstack((inductance, zero))
    voltage = np.hstack((zero, _I))

    def derivative(time, flux):
        axes = _rotation(_SPEED * time)
        current = axes @ reluctance @ axes.T @ flux.reshape(2, 4)
        return (voltage - _RESISTANCE * current).ravel()

    solution = solve_ivp(
        derivative, (0, _PERIOD), initial.ravel(), method="DOP853", rtol=1e-12, atol=1e-15
    )
    if not solution.success:
        raise RuntimeError(solution.message)
    endpoint = reluctance @ _rotation(-_SPEED * _PERIOD) @ solution.y[:, -1].reshape(2, 4)
    return endpoint[:, :2], endpoint[:, 2:]


def _gains(design):
    if design == 4:
        f, g = _sample(1.0)
    elif design == 2:
        # Eqs. 19–21 with Psi = I, including stationary hold compensation.
        angle = _SPEED * _PERIOD / 2
        f = _I + _PERIOD * np.array(
            [
                [-_RESISTANCE / _LD, _SPEED * _LQ / _LD],
                [-_SPEED * _LD / _LQ, -_RESISTANCE / _LQ],
            ]
        )
        g = _PERIOD * np.diag([1 / _LD, 1 / _LQ]) @ _rotation(-angle)
        g *= angle / math.sin(angle)
    else:
        raise ValueError("expected Design 2 or 4")

    # Substitute Eq. 33 into Eq. 30 and collect powers of F before solving.
    beta = math.exp(-math.tau * 100 * _PERIOD)
    blocks = np.hstack(
        (
            _I,
            _I - beta * f,
            _I + (1 - beta) * f + f @ f,
            (_I + f) @ g,
        )
    )
    return np.hsplit(np.linalg.solve(g, (1 - beta) * blocks), 4)


def reference(design: int, lq_ratio: float, *, rounded_pu=None) -> dict:
    """Return 321 samples in A, A, V and accumulated A (before each update)."""
    if not math.isfinite(lq_ratio) or lq_ratio <= 0:
        raise ValueError("expected a finite positive actual/estimated Lq ratio")
    if rounded_pu is None:
        kt, ki, k1, k2 = _gains(design)
    else:
        if lq_ratio != 1 or design not in (2, 4):
            raise ValueError("table is for nominal conditions only")
        impedance = 370 / (math.sqrt(3) * 15.5)
        scale = np.array([impedance] * 3 + [1.0])[:, None, None]
        kt, ki, k1, k2 = np.asarray(rounded_pu) * scale
    f, g = _sample(lq_ratio)
    target = np.zeros((321, 2))
    target[40:, 0] = 0.15
    target[80:160, 1] = 0.3
    target[160:240, 1] = -0.3
    target *= math.sqrt(2) * 15.5
    current = np.zeros_like(target)
    integral = np.zeros_like(target)
    command = np.zeros_like(target)
    applied = np.zeros(2)
    for k, request in enumerate(target):
        command[k] = kt @ request + ki @ integral[k] - k1 @ current[k] - k2 @ applied
        if k + 1 < len(target):
            current[k + 1] = f @ current[k] + g @ applied
            integral[k + 1] = integral[k] + request - current[k]
            applied = command[k]
    return {"reference": target, "current": current, "command": command, "integral": integral}
