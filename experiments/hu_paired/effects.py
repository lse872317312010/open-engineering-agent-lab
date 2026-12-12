"""Derive the integral-response comparison only from registered matched rows."""

from dataclasses import replace

from paired import REG, Cell, check, followup, sha

# isort: split
from verify_pairs import METRICS, effect


def matched(base, g, c):
    rows = base["cases"] + g["cases"] + c["cases"]
    by = {r["key"]: r for r in rows}
    check(len(rows) == len(by) == 192, "missing or duplicate response study")

    def arm(cell):
        return [by[replace(cell, n=n).key] for n in (1, 2)]

    links = []
    for x in followup():
        if x.n == 1 or x.alpha_i != 200:
            continue
        original = (
            replace(x, alpha_i=100)
            if x.start == "C"
            else Cell(3, "pi", x.inner, x.direction, x.start, x.seed, x.n)
        )
        a, b = arm(original), arm(x)
        for left, right in zip(a, b, strict=True):
            for key in (
                "inner",
                "outer",
                "packets",
                "start",
                "direction",
                "seed",
                "n",
                "tune_rad_s",
            ):
                check(left[key] == right[key], "unmatched " + key)
            check(left.get("alpha_i", 100) == 100 and right["alpha_i"] == 200, "wrong gain")
        links.append(
            dict(
                axis="alpha_i",
                a=a[1]["key"],
                b=b[1]["key"],
                baseline_pass=all(r["passed"] for r in a),
                variant_pass=all(r["passed"] for r in b),
                metrics={k: effect([r[k] for r in a], [r[k] for r in b]) for k in METRICS},
            )
        )
    check(len(links) == 24, "expected 24 response pairs")
    return dict(comparisons=links, passed=all(r["variant_pass"] for r in links))


def verify_base(path):
    check(sha(path) == REG["baseline_sha256"], "initial study changed after registration")
