"""Positive decimal intervals for Tables 1 and 2. Include both endpoints at ties."""

import csv
import re
from fractions import Fraction as Q


def interval(s, truncation=False):
    """Keep the last printed zero. Truncation is a separate sensitivity check."""
    if not isinstance(s, str) or not re.fullmatch(r"[0-9]+\.[0-9]+", s) or Q(s) <= 0:
        raise ValueError("expected a positive decimal printed as a string")
    ulp = Q(1, 10**len(s.split(".")[1]))
    return (Q(s), Q(s)+ulp) if truncation else (Q(s)-ulp/2, Q(s)+ulp/2)


def row_intervals(denominator, pairs, truncation=False):
    """Project the feasible set onto the shared denominator, then recover a witness."""
    low, high = interval(denominator, truncation)
    lo, hi = low, high
    rows = []
    for numerator, percentage in pairs:
        a, b = interval(numerator, truncation)
        p, q = interval(percentage, truncation)
        # Positive endpoints. Some n in [a,b] has 100*n/d in [p,q] iff
        # 100*a/q <= d <= 100*b/p. Both Table 1 percentages must share d.
        lo, hi = max(lo, 100*a/q), min(hi, 100*b/p)
        rows.append((a, b, p, q, 100*a/high, 100*b/low))
    if not rows:
        raise ValueError("missing percentage")
    # A witness is for feasibility only. Never substitute it for a paper input.
    d = (lo+hi)/2 if lo <= hi else None
    witnesses = []
    for a, b, p, q, _, _ in rows:
        if d is not None:
            n = (max(a, p*d/100)+min(b, q*d/100))/2
            if not a <= n <= b or not p*d <= 100*n <= q*d:
                raise ArithmeticError("reconstructed witness failed")
            witnesses.append([str(n), str(d), str(100*n/d)])
    return rows, lo, hi, witnesses


def check_tables(data, paper, output):
    if [s for _, s, *_ in data["table1"]] != ["w1", "w2", "ms", "me"]*3 or (
            [i for i, *_ in data["table1"]] != [1]*4+[2]*4+[3]*4):
        raise ValueError("Table 1 rows")
    if [s for s, *_ in data["table2"]] != ["w1", "w2", "ms", "ml"]:
        raise ValueError("Table 2 rows")
    case = paper["test1"]
    for i, (_, single, multi, _) in enumerate(data["table2"]):
        for name, value in [("single", single), ("multi", multi)]:
            if Q(value) != Q(str(case[f"table2_{name}_mae_pu"][i])):
                raise ValueError("Table 2 differs from first transcription")
        if interval(single)[1]-Q(single) != Q(str(case["table2_single_half_ulp_pu"][i])):
            raise ValueError("Table 2 precision")
    if interval(multi)[1]-Q(multi) != Q(str(case["table2_multi_ml_half_ulp_pu"])):
        raise ValueError("Table 2 multi precision")
    rows = [(1, i, s, d, [(x, p), (y, q)]) for i, s, x, y, d, p, q in data["table1"]]
    rows += [(2, 1, s, y, [(x, p)]) for s, x, y, p in data["table2"]]
    fields = ["truncation", "table", "test", "state", "numerator_index", "num_low_pu",
              "num_high_pu", "printed_low_pct", "printed_high_pct", "possible_low_pct",
              "possible_high_pct", "joint_den_low_pu", "joint_den_high_pu", "row_feasible"]
    records, summary, witnesses = [], {}, {}
    for truncation, rule in enumerate(("nearest", "truncation")):
        failed, count, witnesses[rule] = [], 0, {}
        for table, i, state, d, pairs in rows:
            values, lo, hi, ws = row_intervals(d, pairs, bool(truncation))
            key = f"{table}/{i}/{state}"
            witnesses[rule][key] = {"denominator": [str(lo), str(hi)], "witnesses": ws}
            if hi < lo:
                failed.append(key)
            index = ("w1", "w2", "ms", "me", "ml").index(state)
            for j, r in enumerate(values):
                count += 1
                records.append([truncation, table, i, index, j, *map(float, (*r, lo, hi)),
                                int(hi >= lo)])
        summary[rule] = {"percentage_count": count, "joint_row_count": len(rows),
                         "infeasible_table_test_state": failed}
    with (output/"table_ratios.csv").open("x", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(fields)
        writer.writerows(records)
    _, x, y, p = data["table2"][1]
    possible_max = 100*interval(x)[1]/interval(y)[0]
    printed_min = interval(p)[0]
    summary["omega2_table2_nearest"] = {
        "possible_max_pct": float(possible_max), "printed_min_pct": float(printed_min),
        "exact_gap_pp": str(printed_min-possible_max),
    }
    return summary, witnesses
