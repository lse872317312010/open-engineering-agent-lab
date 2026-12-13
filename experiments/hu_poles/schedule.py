"""Sensitivity of an incremental state map to an observed finite latch sequence."""

import cmath
import math

import numpy as np
from scipy.linalg import svdvals


def stationary_hold(word, hz, h):
    """Advance dq axes while keeping the stationary voltage word unchanged."""
    return cmath.exp(-2j * math.pi * hz * h) * word


def sampled_step(loop, state, old, late):
    # Reuse the producer's command, limiter and both physical holds. Both
    # perturbations use the same bias even when a deadline changes that bias.
    i, memory, error, w, y = state
    u1, u2, mem, err = loop.command(y if old else i, memory, error, 0j)
    voltage = loop.eq + w
    pending = type(u1)(voltage, voltage)
    half, _, _ = loop.hold(i, pending, 0)
    if late:
        retained = stationary_hold(voltage, loop.actual.electrical_hz, loop.actual.h)
        u1 = type(u1)(retained, retained)
    end, _, _ = loop.hold(half, u1, loop.actual.h)
    return np.array([end, mem, err, u2.sent - loop.eq, half], dtype=complex)


def measured_map(loop, old, late):
    jac = np.empty((10, 10))
    for j in range(10):
        delta = np.zeros(5, dtype=complex)
        delta.view(float)[j] = 1e-4
        plus = sampled_step(loop, delta, old, late)
        minus = sampled_step(loop, -delta, old, late)
        jac[:, j] = ((plus - minus) / 2e-4).view(float)
    return jac


def reference_map(ref, hz, old, late):
    """Use the separate exponential reference and its small-signal issue rows."""
    i, _, _, w, y = np.eye(5, dtype=complex)
    selected = np.eye(5, dtype=complex)[:4].copy()
    if old:
        selected[0] = y
    g, b = ref.g, ref.b
    half = g * i + b * w
    if late:
        angle = -math.pi * hz * ref.ts
        u = (math.cos(angle) + 1j * math.sin(angle)) * w
    else:
        u = ref.v1 @ selected
    return np.array(
        [g * half + b * u, ref.next_mem @ selected, -selected[0], ref.v2 @ selected, half]
    )


def validate(initial, on, late, missed, horizons):
    if not horizons or list(horizons) != sorted(set(horizons)) or min(horizons) < 1:
        raise ValueError("strictly increasing positive horizons required")
    if max(horizons) != len(missed) or missed[0] or np.any((missed != 0) & (missed != 1)):
        raise ValueError("wrong latch history")
    if initial.shape != on.shape or on.shape != late.shape or on.shape[0] != on.shape[1]:
        raise ValueError("incompatible maps")


def product_by_steps(initial, on, late, missed, horizons):
    """Individual real Jacobians in chronological order, Frobenius rescaling."""
    validate(initial, on, late, missed, horizons)
    prod = initial.copy()
    exponent = 0.0
    result = []
    start = 1
    for end in horizons:
        for k in range(start, end):
            prod = (late if missed[k] else on) @ prod
            if k % 32 == 0:
                size = np.linalg.norm(prod)
                if not (0 < size < np.inf):
                    raise ValueError("invalid real product scale")
                prod /= size
                exponent += math.log10(size)
        result.append(exponent + math.log10(svdvals(prod)[0]))
        start = end
    return result


def product_by_runs(initial, on, late, missed, horizons):
    """Run-length compression, complex coordinates, max-entry rescaling."""
    validate(initial, on, late, missed, horizons)
    stops = np.flatnonzero(missed[1:] != missed[:-1]) + 1
    stops = sorted(set(stops.tolist()).union(horizons))
    prod = initial.copy()
    exponent = 0.0
    result = []
    powers = {}
    start = 1
    for stop in stops:
        while start < stop:
            count = min(stop - start, 16)
            hit = bool(missed[start])
            key = (hit, count)
            if key not in powers:
                powers[key] = np.linalg.matrix_power(late if hit else on, count)
            prod = powers[key] @ prod
            size = np.max(abs(prod))
            if not (0 < size < np.inf):
                raise ValueError("invalid complex product scale")
            prod /= size
            exponent += math.log10(size)
            start += count
        if stop in horizons:
            result.append(exponent + math.log10(np.linalg.svd(prod, compute_uv=False)[0]))
    return result
