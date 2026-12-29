"""Post-hoc sign test using printed measurements only. No model call or score."""

import csv
from fractions import Fraction
from itertools import pairwise

FIELD = {
    "thermal": ("pm_c", "yoke_c", "tooth_c", "winding_c", "ambient_c", "coolant_c"),
    "sheng": ("pm", "stator_yoke", "stator_tooth", "stator_winding", "ambient", "coolant"),
}


def _micro(value):
    x = Fraction(str(value))*10**6
    if x.denominator != 1:
        raise ValueError("temperature outside printed precision")
    return int(x)


def minimum_check(key, data, output):
    """Reset from each displayed row and ask if an exact one-step match is possible."""
    fields = FIELD[key]
    index = data["columns"][0]
    rows = [dict(zip(data["columns"], row, strict=True)) for row in data["rows"]]
    observed = []
    for a, b in pairwise(rows):
        if b[index] != a[index]+1 or a["profile_id"] != b["profile_id"]:
            continue
        z = [_micro(a[k]) for k in fields]
        i = min(range(4), key=z.__getitem__)
        margin = min(z[:i]+z[i+1:])-z[i]
        nxt = _micro(b[fields[i]])
        # At most 5 microkelvin on either side if rounded to the coarsest
        # displayed Celsius increment (1e-5). No bound on instrument noise.
        eligible = margin >= 10
        gap = max(z[i]-nxt-10, 0) if eligible else 0
        observed.append([a["profile_id"], a[index], b[index], i, z[i], nxt, margin,
                         int(eligible), z[i]-nxt, gap])
    with (output/"minimum.csv").open("x", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["profile", "row", "next_row", "state_index", "old_microdegc",
                         "next_microdegc", "margin_uk", "eligible", "drop_uk", "gap_bound_uk"])
        writer.writerows(observed)
    return {
        "scope": "Conditional one-step measured-state reset, common temperature scale, "
                 "nonnegative physical coefficients and heat sources. Display rounding only. "
                 "No measured trajectory inference or sensor uncertainty estimate.",
        "state_order": list(fields[:4]), "adjacent_pairs": len(observed),
        "eligible_coldest_pairs": sum(row[-3] for row in observed),
        "cooling_pairs_beyond_display_rounding": sum(row[-1] > 0 for row in observed),
        "max_display_drop_k": max([0] + [r[-2] for r in observed if r[-3]])/1e6,
        "max_conditional_gap_lower_k": max((row[-1] for row in observed), default=0)/1e6,
    }
