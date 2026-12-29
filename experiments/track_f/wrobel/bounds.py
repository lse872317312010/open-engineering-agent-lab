"""Post-hoc Table 2 check. Integer powers certify two scalar bounds, not plant outputs."""

import csv
from fractions import Fraction as Q
from math import lcm


def rational(x):
    return Q(str(x))


def transition(data):
    """Clear the denominators of I + h(A−KC) using the printed decimals exactly."""
    t1, t2, tc = (rational(data["stand"][k]) for k in ("t1_s", "t2_s", "tc_s"))
    a, p, h = rational(data["test1"]["a"]), data["test1"]["p_per_s"], rational(data["period_s"])
    k2 = 4*a*p*t1*(tc*t2*p**2-1)/t2
    k3 = (1+t1/t2-t1*tc*(4*a*a+2)*p*p)/tc
    A = (
        (1-4*a*p*h, 0, -h/t1, 0),
        (-h*k2, 1, h/t2, -h/t2),
        (h*(1/tc-k3), -h/tc, 1, 0),
        (h*t1*t2*tc*p**4, 0, 0, 1),
    )
    d = lcm(*(x.denominator for row in A for x in row))
    return [[int(x*d) for x in row] for row in A], d


def _powers(M, d, n, scale):
    """Outward-rounded magnitudes of the load row of (M/d)^k on two basis vectors."""
    # The final row of the identity. Dot with (0,0,1,1) and (0,0,0,1).
    row, den = [0, 0, 0, 1], 1
    columns = list(zip(*M, strict=True))

    def interval(numerator):
        floor, rem = divmod(scale*abs(numerator), den)
        return floor, floor+int(rem != 0)

    for _ in range(n):
        yield (*interval(row[2]+row[3]), *interval(row[3]))
        row = [sum(x*y for x, y in zip(row, col, strict=True)) for col in columns]
        den *= d


def _value(x):
    return {"numerator": x.numerator, "denominator": x.denominator, "pu": float(x)}


def certificate(data, output, raw_ml):
    """No weighting exponent, learning rate, forgetting factor or reset is estimated."""
    case, h = data["test1"], rational(data["period_s"])
    graph = case["fig4_reading"]
    n, boundary = rational(graph["duration_s"])/h, rational(graph["jump_s"])/h
    if n.denominator != 1 or boundary.denominator != 1 or not 0 < boundary < n:
        raise ValueError("nonintegral sample boundary")
    n, boundary = int(n), int(boundary)
    initial = list(map(rational, case["initial_pu"]))
    if initial[0] or initial[1] or initial[2] != initial[3]:
        raise ValueError("bound needs equal initial torque pair and zero speeds")
    offsets = [initial[3]-rational(x) for x in case["bank_initial_pairs_pu"]]
    classic = offsets[case["classic_index"]]
    radius = max(map(abs, offsets))
    distance = max(abs(x-classic) for x in offsets)
    jump = abs(rational(graph["post_load_pu"])-initial[3])
    scale = 10**12
    M, d = transition(data)
    powers = list(_powers(M, d, n, scale))
    with (output/"convex_bounds.csv").open("x", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["tick", "abs_initial_lo", "abs_initial_hi", "abs_step_lo", "abs_step_hi"])
        writer.writerows([k, *values] for k, values in enumerate(powers))
    # Eq. (26) includes N ticks. All omitted absolute errors are nonnegative.
    pre = sum(x[1] for x in powers[:boundary])
    post = sum(x[1] for x in powers[boundary:])
    response = sum(x[2] for x in powers[:n-boundary])
    den = n*scale
    minimum = (jump*response-radius*post)/den
    reduction = (abs(classic)*pre+distance*post)/den
    target_low = (rational(case["table2_single_mae_pu"][3])
                  - rational(case["table2_single_half_ulp_pu"][3]))
    target_high = (rational(case["table2_multi_mae_pu"][3])
                   + rational(case["table2_multi_ml_half_ulp_pu"]))
    max_jump = (target_high*den+radius*post)/response
    # Cross-check the arbitrary-precision witness against the independent generated bank.
    mismatch = 0.
    if len(raw_ml) != n:
        raise ValueError("load error length")
    for k, errors in enumerate(raw_ml):
        lo, hi = errors.min(), errors.max()
        envelope = max(0., lo, -hi)
        shared = jump*powers[k-boundary][2] if k >= boundary else 0
        lower = max(Q(0), shared-radius*powers[k][1])/scale
        spread = distance*powers[k][1]/scale
        mismatch = max(mismatch, float(lower)-envelope,
                       max(abs(errors-errors[case["classic_index"]]))-float(spread))
    return {
        "scope": "Conditional exact bounds under matched simultaneous Euler, ideal sensing, "
                 "fixed three observers, no resets and nonnegative normalized weights. "
                 "The reduction bound allows arbitrary common load changes from tick 1000.",
        "matrix_numerators": M, "matrix_denominator": d, "outward_rounding_scale": scale,
        "sample_count": n, "jump_tick": boundary,
        "lower_two_layer_ml_mae": _value(minimum),
        "upper_printed_two_layer_ml_mae": _value(target_high),
        "step_incompatible": minimum > target_high,
        "necessary_upper_abs_single_jump": _value(max_jump),
        "upper_ml_mae_reduction_any_common_tail": _value(reduction),
        "lower_printed_ml_mae_reduction": _value(target_low-target_high),
        "joint_comparison_incompatible": reduction < target_low-target_high,
        "floating_bank_max_violation_pu": float(mismatch),
    }
