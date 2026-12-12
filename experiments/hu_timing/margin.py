"""Exact integer-nanosecond inequalities for the registered joint schedule only."""

import argparse
import json
from pathlib import Path

from clock_check import BASE, reference, require

CONTRACT = json.loads(Path(__file__).with_name("margin.json").read_bytes())
JOINT = reference("joint")


def evaluate(advance_ns):
    require(type(advance_ns) is int and 0 <= advance_ns <= 25000, "advance must be 0..25000 ns")
    start = BASE.copy()
    start[1:] -= advance_ns
    ready = start + JOINT["compute_ns"]
    slack = BASE + 25000 - ready
    margin = start[1:] - JOINT["adc_time_ns"][1:] - 2500
    counts = dict(
        first_misses=int((slack <= 0).sum()),
        second_misses=int((ready >= BASE + 50000).sum()),
        unready_adc=int((margin < 0).sum()),
        overlaps=int((ready[:-1] > start[1:]).sum()),
    )
    return dict(
        advance_ns=advance_ns,
        feasible=not any(counts.values()),
        **counts,
        minimum_slack_ns=int(slack.min()),
        minimum_adc_margin_ns=int(margin.min()),
    )


def interval():
    costs = JOINT["compute_ns"]
    # Subsequent jobs move together; only the boot-to-1 transition changes.
    require(costs[0] < 25000 and max(costs[1:]) <= 50000, "no schedulable release")
    lo = max(0, int(max(costs[1:])) - 25000 + 1)
    hi = min(25000, 50000 - int(costs[0]), 22500 - int(max(JOINT["jitter_ns"][1:])))
    return [lo, hi] if lo <= hi else []


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("advance_ns", type=int)
    args = cli.parse_args()
    print(json.dumps(dict(inclusive_ns=interval(), sample=evaluate(args.advance_ns)), indent=2))
