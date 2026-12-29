"""Independent reference in dimensionless coordinates, no OEAL model calls."""

import math

import numpy as np


def ackermann(stand, scenario):
    """Dual Ackermann gain from the target polynomial, without q1..q4."""
    t1, t2, tc = (stand[key] for key in ("t1_s", "t2_s", "tc_s"))
    a, p = scenario["a"], scenario["p_per_s"]
    matrix = np.array([
        [0, 0, -1/t1, 0], [0, 0, 1/t2, -1/t2],
        [1/tc, -1/tc, 0, 0], [0, 0, 0, 0],
    ])
    observability = np.stack([np.linalg.matrix_power(matrix, i)[0] for i in range(4)])
    quadratic = matrix @ matrix + 2*a*p*matrix + p**2*np.eye(4)
    gain = quadratic @ quadratic @ np.linalg.solve(observability, np.eye(4)[-1])
    closed = matrix.copy()
    closed[:, 0] -= gain
    return matrix, gain, closed


def impulse_states(closed, h, initial, count, boundary, jump):
    """Powers acting on each initial condition plus the independent load impulse."""
    transition = np.eye(4) + h*closed
    powers = np.stack([np.linalg.matrix_power(transition, k) for k in range(count+1)])
    states = powers @ initial.T
    if boundary is not None:
        states[boundary:] += jump*powers[:count+1-boundary, :, 3, None]
    return states.transpose(0, 2, 1)


def mechanical(stand, state, command, time):
    """Constant forcing. A rigid-body momentum mode plus a relative oscillator."""
    t1, t2, tc = (stand[key] for key in ("t1_s", "t2_s", "tc_s"))
    w1, w2, ms, ml = state
    freq = math.sqrt((1/t1 + 1/t2)/tc)
    mean = (t1*w1 + t2*w2 + (command-ml)*time)/(t1+t2)
    center = (t2*command + t1*ml)/(t1+t2)
    sin, cos = math.sin(freq*time), math.cos(freq*time)
    diff = (w1-w2)*cos - freq*tc*(ms-center)*sin
    torque = center + (ms-center)*cos + (w1-w2)*sin/(freq*tc)
    return np.array([mean+t2*diff/(t1+t2), mean-t1*diff/(t1+t2), torque, ml])
