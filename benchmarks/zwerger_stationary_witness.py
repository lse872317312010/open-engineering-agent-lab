"""Stationary consistency A/B: Zwerger et al. doi:10.1016/j.isatra.2024.12.037."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from oeal.models import MotorParameters, PMSMInput, PMSMState, state_derivative

T = 1e-4
LAMBDA = -100.0
V = 1.0
THETA = np.array([1e-6, -1e-5, -0.0002])
P0 = np.diag([0.02, 1e-8])
Q = np.diag([0.01, 1e-8])
H = np.array([[1.0, 0.0]])
ACT = MotorParameters(0.5, 0.005, 0.005, 0.03, 5, 0.002)
STATE = PMSMState(2.0, 0.0, 0.0, 0.0)
COLUMNS = "k,prior_i,prior_L,posterior_i,posterior_L,Pii_A2,PLL_H2"


def transition(x, listing: bool):
    """Equation (43) versus Listing 1 line 33–35; independent Jacobians."""
    i, inductance = x
    if not np.isfinite(x).all() or inductance <= 0:
        raise ValueError("inductance must remain finite and positive")
    di = LAMBDA * i + V / inductance
    i1 = i + T * di
    g = 3 * THETA[0] * i*i + 2 * THETA[1] * i + THETA[2]
    gp = 6 * THETA[0] * i + 2 * THETA[1]
    rate = i1 if listing else di
    jac = np.array([
        [1 + T * LAMBDA, -T * V / inductance**2],
        [
            T * (gp * rate + g * (1 + T * LAMBDA if listing else LAMBDA)),
            1 - T * g * (T if listing else 1) * V / inductance**2,
        ],
    ])
    return np.array([i1, inductance + T * g * rate]), jac


def simulate(listing: bool):
    """Synthetic initial exact equilibrium and 1000 noiseless measurements."""
    slope = state_derivative(STATE, PMSMInput(V, 0), ACT)
    if slope.id_a != 0 or slope.iq_a != 0:
        raise ValueError("stationary witness requires exactly zero plant slope")
    x = np.array([2.0, 0.005])
    p = P0.copy()
    rows = []
    for k in range(1000):
        xp, j = transition(x, listing)
        pp = j @ p @ j.T + Q
        gain = pp @ H.T / (H @ pp @ H.T + 0.01)
        x = xp + gain @ (np.array([2.0]) - H @ xp)
        p = (np.eye(2) - gain @ H) @ pp
        rows.append([k, *xp, *x, p[0, 0], p[1, 1]])
        if x[1] <= 0:
            break
    a = np.asarray(rows)
    return a, {
        "first_prior_L_H": float(a[0, 2]),
        "last_posterior_L_H": float(a[-1, 4]),
        "steps": len(a),
        "last_current_A": float(a[-1, 3]),
        "max_abs_L_error_H": float(np.max(abs(a[:, 4] - 0.005))),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    summary = {
        "doi": "10.1016/j.isatra.2024.12.037",
        "source": "Equations 43–44 and 60–65; Listing 1 lines 33–35",
        "synthetic": True,
        "results": {},
    }
    for listing in (False, True):
        name = "listing" if listing else "body"
        a, outcome = simulate(listing)
        summary["results"][name] = outcome
        np.savetxt(args.output / f"zwerger_{name}.csv", a, delimiter=",",
                   comments="", header=COLUMNS)
    result = json.dumps(summary, indent=2)
    (args.output / "zwerger_results.json").write_text(result + "\n", encoding="utf-8")
    print(result)


if __name__ == "__main__":
    main()
