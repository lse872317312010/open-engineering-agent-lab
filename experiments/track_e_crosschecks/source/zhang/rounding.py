"""Sensitivity to the number of printed decimal places in Zhang Table 7."""
import argparse
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRINTED = {"100": ("0.15", "0.057"), "073": ("0.155", "0.062"), "056": ("0.16", "0.063")}


def compute():
    f = HERE/"output"/"summary.json"
    doc = json.loads(f.read_bytes())
    results = {}
    for tag, pair in PRINTED.items():
        modes = {"exact": (0, 0), "plus_minus_half_ms": (F(1, 2),)*2,
                 "plus_minus_one_ms": (1, 1),
                 "half_last_printed_digit": tuple(F(500, 10**len(x.split(".")[1])) for x in pair)}
        results[tag] = {}
        for name, margins in modes.items():
            pairs = {}
            for channel in ("motor", "load", "both", "any"):
                intervals = []
                for s, law, tol in zip(pair, ("ip", "ipf"), margins, strict=True):
                    row = doc["cases"][tag+"_"+law]
                    times = row["continuous_bounds"]["ideal_settling_ms_open_closed"]
                    m = F(s)*1000
                    if m != row["table7_ms"]:
                        raise ValueError("incorrect Table 7 transcription")
                    lo, hi = times[channel] if channel != "any" else (
                        min(a for a, _ in times.values()), max(b for _, b in times.values()))
                    intervals.append(((m-tol)/hi, (m+tol)/lo))
                ip, ipf = intervals
                x, y = max(ip[0], ipf[0]), min(ip[1], ipf[1])
                status = "excluded" if x >= y else "inconclusive"
                if name == "plus_minus_half_ms":
                    old = doc["common_scale"][tag][channel]
                    if old["disjoint"] != (x >= y):
                        raise ValueError("reference result mismatch")
                pairs[channel] = dict(ip_closed_open=list(map(str, ip)),
                                      ipf_closed_open=list(map(str, ipf)), outcome=status)
            results[tag][name] = dict(tolerances_ms=list(map(str, margins)), tests=pairs)
    for mode, decision in (
        ("plus_minus_half_ms", "excluded"), ("plus_minus_one_ms", "inconclusive"),
        ("half_last_printed_digit", "inconclusive"),
    ):
        if results["056"][mode]["tests"]["both"]["outcome"] != decision:
            raise ValueError("rounding sensitivity changed")
    return dict(doi=doc["doi"], source="Table 7", printed_seconds=PRINTED, results=results,
                summary_sha256=hashlib.sha256(f.read_bytes()).hexdigest(),
                scope="Exact arithmetic on conditional necessary intervals. "
                      "Chosen tolerances do not imply stated measurement uncertainty. "
                      "Overlap does not establish feasibility.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args()
    expected = json.dumps(compute(), indent=2)+"\n"
    path = HERE/"rounding.json"
    if args.verify:
        if path.read_text(encoding="utf-8") != expected:
            raise ValueError("different rounding report")
    else:
        with path.open("x", encoding="utf-8") as out:
            out.write(expected)
    print(hashlib.sha256(path.read_bytes()).hexdigest(), "rounding.json")
