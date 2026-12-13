"""Measure where the one-step derivative is applicable in the full nonlinear trace."""

import math

import numpy as np
from design import CFG, b, require
from reference import field
from spectral import coefficients


def intervals(mask):
    edges = np.flatnonzero(np.diff(np.r_[0, mask, 0].astype(int)))
    return [(int(i), int(j)) for i, j in edges.reshape((-1, 2))]


def check_map(t, z):
    if t.age_ns and not t.predicted:
        return None
    circle = CFG["bus_v"] / math.sqrt(3) - b.BUDGET["clip_epsilon_v"]
    eligible = (z["horizon"] == 1) & (z["trigger"] != 0) & (z["tick"] >= t.release)
    for name in ("pending", "u1", "u2"):
        eligible &= abs(field(z, name)) < circle
    runs = intervals(eligible)
    # k-2 and k-1 share their second word, which is the pending input
    # at k-1 and k. Evaluate two successive transitions to cancel the bias.
    k = np.flatnonzero(eligible[:-3] & eligible[1:-2] & eligible[2:-1]) + 2
    error = None
    if len(k):
        p = field(z, "pending")
        require(np.array_equal(p[k], p[k - 1]), "pending changed")
        c = coefficients(t.scale, t.age_ns)
        rot = np.exp(-2j * math.pi * t.hz * CFG["period_s"])
        n, a, d, x, y = (c[name] for name in ("n", "a", "d", "x", "y"))
        mat = rot * np.array([[a * a, -x * n * n], [a * d, -y * n * n]])
        state = np.stack((field(z, "i"), field(z, "seen")))
        residual = state[:, k + 1] - state[:, k] - mat @ (state[:, k] - state[:, k - 1])
        error = float(np.max(abs(residual)))
        require(error <= b.BUDGET["hold_current_a"], "conditional transition")
    lengths = [j - i for i, j in runs]
    return dict(
        interior=int(eligible.sum()),
        entries=len(runs),
        longest=max(lengths, default=0),
        terminal=lengths[-1] if eligible[-1] else 0,
        steps=len(k),
        max_error_a=error,
    )
