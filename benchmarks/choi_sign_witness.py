"""Source-parameter sign A/B for Choi et al. doi:10.1038/s41598-024-77701-2.

Not an author-confirmed correction or original hardware waveform reproduction.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

from oeal.current_control import radial_limit
from oeal.models import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.multiphysics import rk4

TS = 1e-4
N = 1200
ACT = MotorParameters(0.0315, 0.126e-3, 0.34e-3, 0.0109, 3, 0.000341, 0.001)
R0 = 0.7 * ACT.stator_resistance_ohm
L0 = np.array([0.8 * ACT.d_inductance_h, 0.5 * ACT.q_inductance_h])
PSI0 = 0.7 * ACT.flux_linkage_wb
W0 = 2 * math.pi * 30
G = 1e4
RHO = 50 / G
ELL = 1885.0
V = 15 / math.sqrt(3)
COLUMNS = (
    "k,t_s,id,iq,id_ref,iq_ref,bandwidth_rad_s,dh_d,dh_q,d_d,d_q,"
    "ud_req,uq_req,ud_applied,uq_applied,resid_d,resid_q"
)


def nominal_coupling(current, electrical_speed):
    """Equation (9) resolves the nominal flux in the equation (10) vector."""
    return electrical_speed * np.array([
        L0[1] * current[1], -L0[0] * current[0] - PSI0,
    ])


def simulate(rpm: float, sign: int, subdivisions: int = 8):
    """One declared fixed-speed, averaged dq hold case; no switched PWM."""
    if not math.isfinite(rpm):
        raise ValueError("speed must be finite")
    if sign not in (-1, 1) or subdivisions not in (8, 16):
        raise ValueError("select one feedback sign and 8 or 16 subdivisions")
    wm = rpm * 2 * math.pi / 60
    we = ACT.pole_pairs * wm
    i = np.zeros(2)
    z = np.zeros(2)
    bandwidth = W0
    rows = []
    crossed_limit = False

    def rhs(at, x, command):
        ds = state_derivative(PMSMState(*x, wm, wm * at), PMSMInput(*command), ACT)
        return np.array([ds.id_a, ds.iq_a])

    for k in range(N):
        t = k * TS
        ref = np.array([0.0, 2.0 if 200 <= k < 800 else 0.0])
        e = ref - i
        dh = z + ELL * L0 * i  # algebraic relation inferred from Lemma 1
        c = nominal_coupling(i, we)
        requested = sign * L0 * bandwidth * e + R0 * i - c - dh
        u = np.array(radial_limit(*requested, V))
        # Use the limited command, not the pre-limit request, in Eq. (13).
        zdot = -ELL * z - ELL**2 * L0 * i + ELL * (R0 * i - c - u)
        wdot = G * (e @ e + RHO * (W0 - bandwidth))
        slope = rhs(t, i, u)
        d = L0 * slope + R0 * i - c - u
        # Independent continuous identity, evaluated at the same frozen state.
        residual = zdot + ELL * L0 * slope - ELL * (d - dh)
        rows.append([k, t, *i, *ref, bandwidth, *dh, *d, *requested, *u, *residual])
        for j in range(subdivisions):
            i = rk4(lambda at, x, command=u: rhs(at, x, command), t + j * TS / subdivisions,
                    i, TS / subdivisions)
        z += TS * zdot
        bandwidth += TS * wdot
        # Rated-current stop is a witness boundary, not a real protection loop.
        crossed_limit = bool(np.linalg.norm(i) > 30)
        if crossed_limit:
            break

    a = np.asarray(rows)
    window = a[650:800, 3] if len(a) >= 800 else []
    result = {
        "complete": len(a) == N and not crossed_limit,
        "ticks": len(a),
        "rated_current_exceeded_stop": crossed_limit,
        "q_steady_rms_A": (
            float(np.sqrt(np.mean((window - 2)**2))) if len(window) else None
        ),
        "peak_bandwidth_rad_s": float(np.max(a[:, 6])),
        "max_DOB_identity_residual_V_s": float(np.max(np.abs(a[:, 15:17]))),
        "terminal_current_A": float(np.linalg.norm(i)),
        "terminal_time_s": len(a) * TS,
        "max_current_recorded_A": float(np.max(np.linalg.norm(a[:, 2:4], axis=1))),
        "limited_ticks": int(
            np.sum(np.linalg.norm(a[:, 11:13] - a[:, 13:15], axis=1) > 1e-9)
        ),
    }
    return a, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    summary = {
        "doi": "10.1038/s41598-024-77701-2",
        "source": "Experimental results; equations 10–16 and 22",
        "candidate_not_author_confirmed": True,
        "model": "Pinned OEAL PMSM, RK4, limited averaged dq voltage, fixed speed",
        "cases": {},
    }
    for rpm in (500, 1000, 2000):
        for sign in (-1, 1):
            tag = "literal_negative" if sign < 0 else "proof_positive"
            name = f"choi_{rpm}_{tag}"
            a, outcome = simulate(rpm, sign, 8)
            b, _ = simulate(rpm, sign, 16)
            k = min(len(a), len(b))
            outcome["refinement_max_abs_A"] = float(np.max(np.abs(a[:k, 2:4] - b[:k, 2:4])))
            summary["cases"][name] = outcome
            np.savetxt(args.output / f"{name}.csv", a, delimiter=",",
                       comments="", header=COLUMNS)
    result = json.dumps(summary, indent=2)
    (args.output / "choi_results.json").write_text(result + "\n", encoding="utf-8")
    print(result)


if __name__ == "__main__":
    main()
