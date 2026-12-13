"""Reconstruct receiver physics and verify the single-aperture exchanges."""

import json
import tempfile
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from generate_shaft import metadata, reference, run_one
from scope import (
    CONTRACT,
    ORIGINAL,
    SINGLE,
    base,
    check,
    original_path,
    pinned,
    read,
    schedule,
)

# isort: split
import independent
import review
from common import same_report
from contrasts import prefix
from design import TICKS
from plan import prior
from protocol import bind_sources
from refine_drive import descriptor


def index(folder, local):
    header = read(folder / "manifest.json")
    expected = metadata()
    check(set(header) == set(expected) | {"files", "inherit", "local"}, "manifest keys")
    for k, v in expected.items():
        if k == "environment":
            check(
                header[k].keys() == v.keys()
                and all(type(s) is str and s for s in header[k].values()),
                "versions",
            )
        else:
            check(header[k] == v, "registration " + k)
    check(header["contract"] == CONTRACT, "contract")
    inherit = header["inherit"]
    check(type(inherit) is bool and not (inherit and local is not None), "inherit setting")
    check(
        json.dumps(header["local"], sort_keys=True) == json.dumps(local, sort_keys=True),
        "local request",
    )
    files = header["files"]
    tasks = schedule(local)
    check(list(files) == [t.key for t in tasks], "membership")
    stored = {"manifest.json"}
    for t in tasks:
        item = files[t.key]
        name = item["trace"]
        if base(t) and inherit:
            check(item == reference(t), "inherited trace")
        else:
            check(
                name in (t.key + ".npz", t.key + ".json")
                and item == descriptor(t, name, item["sha256"]),
                "unexpected file",
            )
            stored.add(name)
    check(
        {p.name for p in folder.iterdir() if p.name != "report.json"} == stored, "unregistered file"
    )
    return files


def trace(folder, key, item):
    path = original_path(key) if item["origin"] != "local" else folder / item["trace"]
    pinned(path, item["sha256"])
    return path


def load(path, n):
    if n in (1, 2, 4, 8):
        return independent.read_npz(path, n)
    check(n in (16, 32), "unregistered resolution")
    # Same channel schema, proportionate size ceiling for the new subdivisions.
    columns = review.EDGE_FIELDS + review.HALF_FIELDS + review.TICK_FIELDS
    limit = 2 * TICKS * 16 * n
    with ZipFile(path) as z:
        check(
            len(z.infolist()) == len(columns)
            and set(z.namelist()) == {k + ".npy" for k in columns},
            "unknown signals",
        )
        check(all(f.file_size <= 8 * limit + 512 for f in z.infolist()), "channel size")
    with np.load(path, allow_pickle=False) as archive:
        z = dict(archive)
    count = z["edge_end_s"].size
    check(0 < count <= limit and count % n == 0, "unexpected integration count")
    for fields, size in (
        (review.EDGE_FIELDS, count),
        (review.HALF_FIELDS, 2 * TICKS),
        (review.TICK_FIELDS, TICKS),
    ):
        for k in fields:
            x = z[k]
            check(
                x.shape == (size,)
                and x.dtype == np.dtype("<i4" if k in review.INTS else "<f8")
                and np.isfinite(x).all(),
                "invalid signal " + k,
            )
    return z


def legacy(row):
    old = ORIGINAL[row["key"]]

    def subset(item):
        return {
            k: v for k, v in item.items() if k not in ("origin", "sha256", "parent_bytes_equal")
        }

    same_report(subset(row), subset(old), "original " + row["key"])
    row["parent_bytes_equal"] = row["sha256"] == old["sha256"]


def swapped(z, donor):
    # Modify the converter's input view only. Never use it in the plant check.
    k = SINGLE["k"]

    def end(x):
        i = np.searchsorted(x["edge_half"], 2 * k - 1) - 1
        check(
            i >= 0 and abs(x["edge_end_s"][i] - SINGLE["stamp_ns"] * 1e-9) < 2e-14,
            "wrong exchanged time",
        )
        return i

    phase = z["edge_ia_a"].copy()
    phase[end(z)] = donor["edge_ia_a"][end(donor)]
    return {**z, "edge_ia_a": phase}


def inspect_single(t, z, donor, recipient, sources):
    check(
        donor is not None and recipient is not None and t.role in ("X", "Y"),
        "missing reciprocal source",
    )
    view = swapped(z, donor)
    edited = independent.isolated(review)
    edited.SPEC = {**review.SPEC, "known": []}
    edited.field = review.field
    edited.calibration = review.calibration
    edited.measurements = lambda row, *args: review.measurements(view, *args)
    result = edited.inspect(z, t.cell, sources)
    k = SINGLE["k"]
    actual = independent.observed(view, t.cell.point)
    original = independent.observed(recipient, t.cell.point)
    event = prior.diagnostics(original, actual)
    check(
        event["first_input"] == k
        and event["input_channels"] == [SINGLE["channel"]]
        and z["adc_a"][k] == donor["adc_a"][k],
        "wrong single input",
    )
    for key in review.TICK_FIELDS:
        check(np.array_equal(recipient[key][:k], z[key][:k]), "premature change " + key)
    h = event["first_applied_half"]
    prefix(recipient, z, 2 * TICKS if h is None else h)
    changed = np.logical_or.reduce([z[key] != recipient[key] for key in prior.SENSORS])
    later = np.flatnonzero(changed & (np.arange(TICKS) > k))
    event.update(
        old_code=int(recipient["adc_a"][k]),
        new_code=int(z["adc_a"][k]),
        next_input_tick=int(later[0]) if later.size else None,
        unchanged_other_codes=all(z[key][k] == recipient[key][k] for key in prior.SENSORS[1:]),
    )
    return result, event


def stop(t, files, folder, sources):
    bind_sources(sources)
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp)
        donors = {}
        if t.donor:
            k = t.donor.key
            item = files[k]
            raw = trace(folder, k, item)
            (target / raw.name).write_bytes(raw.read_bytes())
            donors[k] = {**item, "origin": "local"}
        key, actual = run_one(t, sources=sources, folder=target, donors=donors)
        check(key == t.key and actual == files[key], "unreproducible domain stop")
        return read(target / actual["trace"])


def verify_trial(t, folder, files, sources, loaded):
    item = files[t.key]
    path = trace(folder, t.key, item)
    row = dict(key=t.key, input=t.cell.point.key, arm=t.cell.arm, **item)
    if path.suffix == ".npz":
        z = load(path, t.cell.n)
        donor = loaded.get(t.donor.key) if t.donor else None
        if t.role in ("X", "Y"):
            details, event = inspect_single(t, z, donor, loaded.get(t.cell.key), sources)
            details["exchange"] = event
        else:
            details = independent.inspect(z, t, sources, donor)
        loaded[t.key] = z
        row.update(status="complete", **details)
    else:
        detail = stop(t, files, folder, sources)
        row.update(
            status="unavailable" if "unavailable" in detail else "domain_stop",
            detail=detail,
            **dict.fromkeys(review.SCORES, False),
        )
    if base(t):
        legacy(row)
    return row
