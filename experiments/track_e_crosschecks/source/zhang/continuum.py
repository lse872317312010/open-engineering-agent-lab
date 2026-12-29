"""Cross-check exact-integer analytic enclosures against shaft coordinates."""
import hashlib
import math
from fractions import Fraction

import numpy as np
from bounds import CASES, Q, check_cover, cover, require

from benchmarks.track_e import zhang as paper


def midpoint(key, cell):
    """Independent numerical spot check, one interior point per enclosure.

    Uses the first release's (wm, wl, Ts, z, thetaL, [Tm], ref, TL) oracle.
    It calls neither the Taylor enclosure nor any of its matrix routines.
    """
    tag, name = key.split("_")
    jm, rp, rf = paper.RIG[tag]
    ipf = name == "ipf"
    jl, ks = .00013, 2.33
    a = sum(map(int, cell["a_Q"]))/(2*Q)
    g = paper.design(jl/jm, a, math.sqrt(ks/jl), jm, ipf)
    b0, b1 = map(int, cell["b_Q"])
    require(b0/Q-1e-14 <= g["zeta2"] <= b1/Q+1e-14
            and CASES[key][:2] == (round(jm*1e6), round(1000*(rf if ipf else rp))),
            "design or table disagreement")
    dt = 1/(128*g["radius_rad_s"])
    trans, residual = paper._oracle(jm, jl, ks, g["kp_nms_per_rad"], g["ki_nm_per_rad"],
                                    g["td_s"], dt)
    init = np.zeros(len(trans))
    init[-2] = 1.
    result = {}
    for idx, channel in enumerate(("motor", "load")):
        upper, lower = cell[channel]["upper"], cell[channel]["lower"]
        w = np.linalg.matrix_power(trans, lower["time_128"]) @ init
        observed_lower = float(abs(1-w[idx]))
        require(observed_lower > .05 and observed_lower+1e-9 >= int(lower["abs_min_Q"])/Q,
                "outside-time witness mismatch")
        w = np.linalg.matrix_power(trans, upper["start_128"]) @ init
        jump = np.linalg.matrix_power(trans, 8)
        points = np.empty(1025)
        # Includes every strip endpoint, every enclosure center, the seam
        # at +32 and another entire strip subject to the tail estimate.
        for j in range(len(points)):
            points[j] = 1-w[idx]
            w = jump @ w
        peaks = [float(abs(y).max()) for y in (points[:513], points[512:])]
        require(peaks[0] <= int(upper["covered_bound_Q"])/Q+1e-9
                and peaks[1] <= int(upper["later_bound_Q"])/Q+1e-9
                and max(peaks) < .05, "uniform-time witness mismatch")
        result[channel] = dict(lower_witness_error=observed_lower, peak_errors=peaks,
                               first_peak_index=int(np.argmax(abs(points[:513]))),
                               errors_f64le_sha256=hashlib.sha256(
                                   points.astype("<f8").tobytes()).hexdigest())
    return dict(zeta1=a, zeta2=g["zeta2"], tick_s=dt, scaled_transfer_residual=residual, **result)


def common_scale(continuous):
    # One factor multiplying both times e.g. a common change of Ks with
    # gains recomputed from the changed Ks. Strictly a necessary interval.
    factors = {}
    for tag in paper.RIG:
        ip = continuous[tag+"_ip"]
        ipf = continuous[tag+"_ipf"]
        results = {}
        for name in ("motor", "load", "both", "any"):
            bounds = []
            for entry in (ip, ipf):
                times = entry["ideal_settling_ms_open_closed"]
                lo, hi = times[name] if name != "any" else (
                    min(v[0] for v in times.values()), max(v[1] for v in times.values()))
                target = 2*entry["table7_reference_ms"]
                bounds.append((Fraction(target-1, 2*hi), Fraction(target+1, 2*lo)))
            ip_lo, ip_hi = bounds[0]
            ipf_lo, ipf_hi = bounds[1]
            results[name] = dict(ip_closed_open=list(map(str, bounds[0])),
                                 ipf_closed_open=list(map(str, bounds[1])),
                                 disjoint=max(ip_lo, ipf_lo) >= min(ip_hi, ipf_hi))
        require(results["both"]["disjoint"] and (tag != "100" or results["any"]["disjoint"]),
                "scale separation changed")
        factors[tag] = results
    return factors


def enclosure(old=None):
    document = {}
    summaries = {}
    for key in CASES:
        cells = cover(key) if old is None else old["families"][key]["certificates"]
        row = check_cover(key, cells, recompute=old is not None)
        cross = [midpoint(key, cell) for cell in cells]
        row["max_scaled_transfer_residual"] = max(x["scaled_transfer_residual"] for x in cross)
        summaries[key] = row
        document[key] = dict(certificates=cells, cross_check=cross)
    return dict(
        Q=str(Q), summary=summaries, families=document, common_scale=common_scale(summaries),
        domain="Nominal exact decimals in Table 6, Ks=2.33, JL/Jm unrounded, zero state, "
               "uninterrupted step with ideal torque. Equal-radius design in Eqs. 13–16, "
               "27–36, a,b in [0,1], a>=b by symmetry. No measured hardware timing.",
        convention="The times satisfy lower_ms < t_settle <= upper_ms. The printed targets "
                   "have a separate ±0.5 ms allowance only for the common scale test. "
                   "An overlapping necessary interval is inconclusive.",
        arithmetic="Integer matrix inclusions with analytic tail estimates, separate numerical "
                   "shaft-coordinate checks at all damping cell midpoints. Only the selected "
                   "algebraic implications in ZhangSampling.lean are formally checked.")
