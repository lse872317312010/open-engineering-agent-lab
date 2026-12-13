"""Blindly re-audit all saved columns, signed work and paired effects from the manifest."""

import argparse
import json
import tempfile
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

from read_shaft import index, verify_trial
from scope import (
    CONTRACT,
    LAST,
    LEVELS,
    PROFILES,
    SINGLE,
    SPEC,
    TARGET,
    Cell,
    check,
    pairing,
    points,
    read,
    schedule,
    targets,
)
from shaft import evaluate, shaft_pair

# isort: split
import contrasts
from common import same_report, sha, write
from contrasts import peak
from design import extract
from independent import current, isolated
from review import field, paired_cost

# The #143 time base represents up to eight subintervals. With 32, a
# 25 µs / 4096 comparison slot has 3125 units of 1 ns / 16384.
FINE = isolated(contrasts)
FINE.TIME = 1e-9 / 16384

PREVIOUS = {(r["input"], r["arm"], r["n"]): r for r in LAST["pairs"]}


def one_exchange(z, comparison):
    check(
        comparison["input"] == TARGET
        and comparison["arm"] == SINGLE["arm"]
        and comparison["n"] == SINGLE["n"]
        and comparison["peak_tick"] == SINGLE["peak_tick"],
        "off-target intervention",
    )
    a, d, x, y = [current(z[k]) for k in "ADXY"]
    k = SINGLE["peak_tick"]
    axis = (d[k] - a[k]) / abs(d[k] - a[k])
    size = abs(d[k] - a[k])

    def direction(src, other, changed, sign):
        after = abs(other[k] - changed[k])
        i, amp = peak(src, changed)
        peak_k, peak_residual = peak(other, changed)
        return dict(
            projection_a=float(((changed[k] - src[k]) * axis.conjugate()).real * sign),
            remaining_a=float(after),
            remaining_ratio=float(after / size),
            half_or_less=bool(after <= size / 2),
            max_change_a=amp,
            change_tick=i,
            max_remaining_a=peak_residual,
            remaining_tick=peak_k,
        )

    coarse = direction(a, d, x, 1)
    fine = direction(d, a, y, -1)
    return dict(
        complete=True,
        delta_a=float(size),
        tick=k,
        X=coarse,
        Y=fine,
        sufficient=coarse["half_or_less"] and fine["half_or_less"],
    )


def adjacent(p, arm, n, base, rows, loaded, signals):
    if base:
        roles = {
            k: next(t for t in base if t.cell.n == level and t.donor is None)
            for k, level in (("A", n), ("D", 2 * n))
        }
    else:
        roles = pairing(p, arm, n)
    full = {k: t for k, t in roles.items() if k not in ("X", "Y")}
    reader = FINE if n >= 8 else contrasts
    result = reader.compare(p, arm, n, full, rows, loaded)
    key = p.key, arm, n
    if key in PREVIOUS:
        old = PREVIOUS[key]
        for k in (
            "complete",
            "disagree",
            "peak_s",
            "peak_tick",
            "peak_a",
            "event",
            "resolution_pass",
        ):
            same_report(result[k], old[k], "prior " + k)
    result["shaft"] = {"shaft_pass": False}
    if result["complete"]:
        a, d = [roles[key].key for key in "AD"]
        result["shaft"] = shaft_pair(signals[a], signals[d], rows[a]["work"]["k0_j"])
        if result["diagnostic"] and not result["available"]:
            result["shaft"]["shaft_pass"] = False
    if "X" in roles:
        result["exchange"] = {"complete": False, "sufficient": False}
        if all(t.key in loaded for t in roles.values()):
            result["exchange"] = one_exchange({k: loaded[t.key] for k, t in roles.items()}, result)
    return result


def job(batch, *, folder, files, sources):
    p, arm, seq = batch
    rows, loaded, signals = {}, {}, {}
    table = field(sources)
    for t in seq:
        row = verify_trial(t, folder, files, sources, loaded)
        if t.key in loaded:
            work, series = evaluate(loaded[t.key], p, table)
            row["work"] = work
            signals[t.key] = series
        rows[t.key] = row
    natural = [t for t in seq if t.donor is None]
    ns = sorted(t.cell.n for t in natural)
    check(
        ns
        == (
            [1, 2, 4, 8, 16, 32]
            if p.key == TARGET
            else LEVELS
            if p.key == "local"
            else [1, 2, 4, 8]
        ),
        "mechanical levels",
    )
    comparisons = [
        adjacent(
            p,
            arm,
            n,
            [] if p.key in (TARGET, "local") and n >= 4 else natural,
            rows,
            loaded,
            signals,
        )
        for n in ns[:-1]
    ]
    return list(rows.values()), comparisons


def summarize(records, comparisons, local):
    p = targets(local)
    rows = {r["key"]: r for r in records}
    target = {(q["arm"], q["n"]): q for q in comparisons if q["input"] == p.key and q["n"] >= 4}
    check(
        len(target) == 6 and len(records) == len(rows) == (144 if local is None else 26),
        "report size",
    )
    check(len(comparisons) == (94 if local is None else 6), "comparisons")
    costs = []
    for n in LEVELS:
        x, y = [rows[Cell(p, arm, n).key] for arm in PROFILES]
        costs.append(paired_cost(x, y))
    strict = all(rows[Cell(p, "pred_off", n).key]["full_pass"] for n in LEVELS)
    cost = all(r["cost_pass"] for r in costs)
    summary = dict(
        strict=strict,
        cost=cost,
        transfer=strict and cost,
        complete=all(r["status"] == "complete" for r in records),
        finer={},
    )
    for arm in PROFILES:
        fine = [target[arm, n] for n in (8, 16)]
        summary["finer"][arm] = dict(
            current=all(q["resolution_pass"] for q in fine),
            mechanical=all(q["shaft"]["shaft_pass"] for q in fine),
        )
    if local is None:
        q = target[SINGLE["arm"], 4]
        summary.update(
            original_exception=not q["resolution_pass"],
            history_dominant=q["available"] and q["replay"]["signed"]["screen"] == "words",
            single_sufficient=q["exchange"]["sufficient"],
        )
    times = [r for r in records if r["status"] == "complete"]
    return dict(
        outcomes=summary,
        costs=costs,
        stops=[r["key"] for r in records if r["status"] != "complete"],
        endpoint_total=sum(r["edge_count"] for r in times),
        max_errors_j={
            k: max(r["work"]["errors_j"][k] for r in times)
            for k in ("shaft", "split", "power", "drag", "load")
        }
        if times
        else {},
        period_work_j=times[0]["work"]["period_work_j"] if times else None,
    )


def audit(folder, jobs=1, local=None):
    files = index(folder, local)
    seq = schedule(local)
    inputs = points() if local is None else [targets(local)]
    batches = [
        (p, arm, [t for t in seq if t.cell.arm == arm and t.cell.point.key == p.key])
        for p in inputs
        for arm in PROFILES
    ]
    records, comparisons = [], []
    with tempfile.TemporaryDirectory() as tmp:
        sources = Path(tmp) / "sources"
        extract(sources)
        fn = partial(job, folder=folder, files=files, sources=sources)
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            for group, pairs in pool.map(fn, batches):
                records.extend(group)
                comparisons.extend(pairs)
    return dict(
        schema=SPEC["schema"],
        contract=CONTRACT,
        manifest=sha(folder / "manifest.json"),
        local=local,
        inputs=[
            dict(key=p.key, fixture=p.fixture, setup=p.setup, target_a=p.target) for p in inputs
        ],
        records=records,
        pairs=comparisons,
        **summarize(records, comparisons, local),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--input", type=Path)
    cli.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    report = audit(args.folder, args.jobs, read(args.input) if args.input else None)
    path = args.folder / "report.json"
    if args.check:
        check(
            json.dumps(report, sort_keys=True, allow_nan=False)
            == json.dumps(read(path), sort_keys=True, allow_nan=False),
            "unexpected report",
        )
    else:
        check(not path.exists(), "report exists, use --check")
        write(path, report)
    print(len(report["records"]), len(report["pairs"]), report["endpoint_total"])
    print(report["outcomes"])
