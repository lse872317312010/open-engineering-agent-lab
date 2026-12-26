"""Audit the two additional runs, independently of the primary six-arm scoring."""

import argparse
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

import numpy as np
import produce
from check_channels import audit_readings
from contrast import TICKS, baseline, midpoints, residual, timing, view
from corrections import POSITIONS, correct, scope
from study import DIRECTIONS, check, checked, cold_sources, inputs, sha, write


def reconstruct(z, other, n):
    measured = view(z, other, "both")
    target, source = midpoints(z), midpoints(other)
    for key, name in (("adc_bus", "edge_vdc_v"), ("encoder", "edge_theta_rad")):
        measured[name] = z[name].copy()
        for k, field in POSITIONS[n].items():
            if key == field:
                measured[name][target[k - 1]] = other[name][source[k - 1]]
    return measured


def check_input(folder, pair):
    path = folder / "manifest.json"
    check(path.is_file() and not path.is_symlink(), "missing manifest")
    raw = path.read_bytes()
    doc = json.loads(raw)
    check((json.dumps(doc, indent=2, allow_nan=False) + "\n").encode() == raw, "manifest shape")
    env = doc["environment"]
    check(
        set(env) == {"python", "numpy", "scipy"}
        and all(type(v) is str and v for v in env.values()),
        "environment",
    )
    paths = inputs(pair)
    records = {}
    expected = {path.name}
    for n, (_, other, _, _) in DIRECTIONS.items():
        key = f"n{n}-two"
        record = doc["records"][key]
        trace = record["trace"]
        check(trace in (key + ".npz", key + ".json"), "trace identity")
        file = checked(folder / trace, record["sha256"])
        records[key] = dict(
            recipient_n=n,
            group="both_plus_two",
            donor=pair[other].key,
            donor_sha256=sha(paths[other]),
            trace=trace,
            sha256=sha(file),
        )
        expected.add(trace)
    rebuilt = dict(**scope(), environment=env, records=records)
    check((json.dumps(rebuilt, indent=2) + "\n").encode() == raw, "corrections index")
    check(not any(p.is_symlink() for p in folder.iterdir()), "linked records")
    check({p.name for p in folder.iterdir()} - {"report.json"} == expected, "coverage")
    return records


def compare(z, n, pair, data, peak, sources):
    from independent import observed
    from plan import prior
    from review import EDGE_FIELDS

    own, other, replay, _ = DIRECTIONS[n]
    full, donor = data[replay], data[other]
    trial = pair[own]
    measured = reconstruct(z, donor, n)
    point = trial.cell.point
    x, y = observed(donor, point), observed(measured, point)
    physical = audit_readings(z, measured, trial, sources)
    delta = timing(full, z, x, y)
    codes = [
        [int(i), key, int(x[key][i]), int(y[key][i])]
        for key in prior.SENSORS
        for i in np.flatnonzero(x[key] != y[key])
    ]
    different_edges = [key for key in EDGE_FIELDS if not np.array_equal(z[key], full[key])]
    matched = (
        [(i, key) for i, key, _, _ in codes] == ([] if n == 4 else [(251, "encoder")])
        and not different_edges
        and delta["unequal_halves"] == 0
    )
    return dict(
        status="complete",
        versus_full=delta,
        equal_halves=2 * TICKS - delta["unequal_halves"],
        codes_donor_receiver=codes,
        different_edge_fields=different_edges,
        prediction_matches=matched,
        **residual(z, donor, peak),
        **physical,
    )


def audit(folder, sources, pair):
    from read_shaft import load

    raw = check_input(folder, pair)
    data, original = baseline(pair)
    rows = {}
    for n in DIRECTIONS:
        key = f"n{n}-two"
        path = folder / raw[key]["trace"]
        if path.suffix == ".json":
            with tempfile.TemporaryDirectory() as target:
                with patch.object(produce, "receiver", return_value=correct(n)):
                    stopped = produce.execute(n, "both", pair, inputs(pair), sources, Path(target))
                check(stopped["sha256"] == sha(path), "stop not reproduced")
            rows[key] = dict(status="domain_stop", detail=json.loads(path.read_bytes()))
            continue
        rows[key] = compare(load(path, n), n, pair, data, original["peak_a"], sources)
    return dict(
        schema="oeal.hu.aperture-corrections.review.v1",
        level="model_simulated",
        manifest_sha256=sha(folder / "manifest.json"),
        records=rows,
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
        check(path.read_bytes() == expected, "correction report mismatch")
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--publish", action="store_true")
    args = cli.parse_args()
    result = verify(args.folder.resolve(), args.publish)
    print(json.dumps(result["records"], indent=2, allow_nan=False))
