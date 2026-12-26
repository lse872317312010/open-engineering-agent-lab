"""Reconstruct inputs and re-audit all six measured-data interventions."""

import argparse
import json
import tempfile
from pathlib import Path

import latches
from contrast import baseline, compare, view
from countercodes import REGISTER, projections
from study import (
    CASES,
    CHANNELS,
    DIRECTIONS,
    HERE,
    check,
    checked,
    cold_sources,
    header,
    inputs,
    sha,
    stem,
    write,
)


def index(folder, pair):
    path = folder / "manifest.json"
    check(path.is_file() and not path.is_symlink(), "manifest required")
    raw = path.read_bytes()
    info = json.loads(raw)
    check((json.dumps(info, indent=2, allow_nan=False) + "\n").encode() == raw, "manifest shape")
    fixed = header()
    check(set(info) == fixed.keys() | {"environment", "records"}, "manifest fields")
    check(all(info[k] == v for k, v in fixed.items()), "producer identity")
    env = info["environment"]
    check(
        set(env) == {"python", "numpy", "scipy"}
        and all(type(v) is str and v for v in env.values()),
        "environment",
    )
    records = info["records"]
    check(list(records) == [stem(*key) for key in CASES], "incomplete matrix")
    originals = inputs(pair)
    names = {"manifest.json"}
    for n, group in CASES:
        name = stem(n, group)
        item = records[name]
        donor = DIRECTIONS[n][1]
        filename = item["trace"]
        check(filename in (name + ".npz", name + ".json"), "trace identity")
        raw_path = checked(folder / filename, item["sha256"])
        check(
            type(item["recipient_n"]) is int
            and item
            == dict(
                recipient_n=n,
                group=group,
                donor=pair[donor].key,
                donor_sha256=sha(originals[donor]),
                trace=filename,
                sha256=sha(raw_path),
            ),
            "wrong metadata",
        )
        names.add(filename)
    check(not any(p.is_symlink() for p in folder.iterdir()), "linked records")
    check({p.name for p in folder.iterdir()} - {"report.json"} == names, "unregistered records")
    return records


def physics(z, other, trial, group, sources):
    return audit_readings(z, view(z, other, group), trial, sources)


def audit_readings(z, measured, trial, sources):
    """Only the sensor reconstruction sees the modified view. Use z for the plant."""
    import independent
    import review
    import shaft

    local = independent.isolated(review)
    local.SPEC = {**review.SPEC, "known": []}
    local.field = review.field
    local.calibration = review.calibration
    local.measurements = lambda row, *args: review.measurements(measured, *args)
    inspection = local.inspect(z, trial.cell, sources)
    physical, _ = shaft.evaluate(z, trial.cell.point, review.field(sources))
    return dict(
        prefix_work_errors_j=physical["errors_j"],
        diagnostic_scores={k: inspection[k] for k in review.SCORES},
    )


def aggregate(rows):
    outcomes = {}
    for group in CHANNELS:
        items = [rows[stem(n, group)] for n in DIRECTIONS]
        complete = all(r["status"] == "complete" for r in items)
        outcomes[group] = dict(
            complete=complete,
            both_halved=complete and all(r["peak_halved"] for r in items),
            both_within_5ma=complete and all(r["within_5ma"] for r in items),
            same_latches_as_full=complete
            and all(r["versus_full"]["unequal_halves"] == 0 for r in items),
        )
    return outcomes


def audit(folder, sources, pair):
    from read_shaft import load

    records = index(folder, pair)
    data, original = baseline(pair)
    diagnostic = {str(n): projections(n, pair, data) for n in DIRECTIONS}
    predictions = {str(n): latches.enumerate_paths(n, data, pair, sources) for n in DIRECTIONS}
    registered = checked(
        HERE / "predictions.json",
        "75f3e2dfa6ad13d7a23c2c4e914a000edaf6dfd77977318131325c27af1d8ec0",
    )
    check(
        (json.dumps(predictions, indent=2) + "\n").encode() == registered.read_bytes(),
        "old-path predictions",
    )
    rows = {}
    for n, group in CASES:
        forecast = diagnostic[str(n)]["by_channel"]
        name = stem(n, group)
        record = records[name]
        path = folder / record["trace"]
        if path.suffix == ".json":
            from stopped import replay_stop

            detail = json.loads(path.read_bytes())
            diagnosis = replay_stop(n, group, pair, sources, data, record, detail, forecast)
            rows[name] = dict(status="domain_stop", detail=detail, diagnostic_prefix=diagnosis)
            continue
        z = load(path, n)
        own, other, _, _ = DIRECTIONS[n]
        result = compare(z, n, group, pair, data, original["peak_a"], forecast)
        physical = physics(z, data[other], pair[own], group, sources)
        rows[name] = dict(status="complete", **result, **physical)
    return dict(
        schema="oeal.hu.aperture-channels.review.v1",
        level="model_simulated",
        manifest_sha256=sha(folder / "manifest.json"),
        baseline=original,
        supplementary=dict(registration=REGISTER, full_paths=diagnostic),
        digital_prefix=dict(
            registration=latches.REGISTER,
            predictions=predictions,
            matches_both={
                str(n): latches.crosscheck(predictions[str(n)]["trials"], rows[stem(n, "both")])
                for n in DIRECTIONS
            },
        ),
        records=rows,
        outcomes=aggregate(rows),
    )


def verify(folder, publish=False):
    with tempfile.TemporaryDirectory() as tmp:
        sources, pair = cold_sources(Path(tmp))
        report = audit(folder, sources, pair)
    path = folder / "report.json"
    if publish:
        write(path, report)
    else:
        expected = (json.dumps(report, indent=2, allow_nan=False) + "\n").encode()
        check(path.read_bytes() == expected, "report differs from audited results")
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--publish", action="store_true", help="create the report once")
    args = cli.parse_args()
    print(json.dumps(verify(args.folder.resolve(), args.publish)["outcomes"], indent=2))
