"""Compare independent replays across supported numerical environments."""

import argparse
from pathlib import Path

from common import check, read


def compare(original, report):
    for p, r in zip(original["cases"], report["cases"], strict=True):
        check(
            p["trace"] == r["trace"] and p["joint_pass"] == r["joint_pass"],
            "changed case or joint gate: " + p["trace"],
        )
        check(
            (p["recovery_s"] is None) == (r["recovery_s"] is None),
            "changed censoring: " + p["trace"],
        )
        if p["recovery_s"] is not None:
            check(abs(r["recovery_s"] - p["recovery_s"]) <= 5e-5 + 1e-12, "recovery shift")
        for key in ("tail_q_a", "peak_phase_a", "ripple_late_a"):
            check(abs(p[key] - r[key]) < 0.008, key + " differs in " + p["trace"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("original", type=Path)
    p.add_argument("replay", type=Path)
    a = p.parse_args()
    compare(read(a.original), read(a.replay))
