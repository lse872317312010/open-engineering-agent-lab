"""Estimate current offsets from a zero-current capture and validate on a separate capture."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

PHASES = ("ia_a", "ib_a", "ic_a")


def capture(path):
    fields = ("time_ms", *PHASES)
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        header = reader.fieldnames or []
        if len(set(header)) != len(header) or not set(fields) <= set(header):
            raise ValueError("expected distinct columns time_ms,ia_a,ib_a,ic_a")
        for record in reader:
            row = tuple(float(record[k]) for k in fields)
            if not all(map(math.isfinite, row)) or (rows and row[0] <= rows[-1][0]):
                raise ValueError("use finite readings with strictly increasing times")
            rows.append(row)
    if len(rows) < 2:
        raise ValueError("each capture needs at least two samples")
    return rows


def estimate(train, check):
    def mean(values):
        return math.fsum(values) / len(values)

    zero, before, after, residual = [], [], [], []
    for phase in range(1, 4):
        offset = mean([r[phase] for r in train])
        observed = [r[phase] for r in check]
        errors = [v - offset for v in observed]
        zero.append(offset)
        before.append(math.sqrt(mean([v * v for v in observed])))
        after.append(math.sqrt(mean([v * v for v in errors])))
        residual.append(mean(errors))
    return dict(
        train_n=len(train),
        holdout_n=len(check),
        zero_abc_a=zero,
        holdout_mean_after_a=residual,
        holdout_rms_before_a=before,
        holdout_rms_after_a=after,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("train", "holdout", "base"):
        parser.add_argument(key, type=Path)
    for key in ("output", "report"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    paths = [getattr(args, k).resolve() for k in ("train", "holdout", "base", "output", "report")]
    if len(set(paths)) != len(paths):
        parser.error("use separate captures, request, output and report paths")
    report = estimate(capture(args.train), capture(args.holdout))
    request = json.loads(args.base.read_text())
    if not isinstance(request.get("bridge"), dict):
        parser.error("use a drive request containing a bridge configuration")
    request["bridge"]["zero_abc_a"] = report["zero_abc_a"]
    for key in ("train", "holdout"):
        report[key + "_sha256"] = hashlib.sha256(getattr(args, key).read_bytes()).hexdigest()
    for path, obj in ((args.output, request), (args.report, report)):
        path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
