"""Portable comparison after both fresh and reference studies pass their raw gates."""

import argparse
import json
from pathlib import Path

import numpy as np
from audit import near
from enclosures import PLAN
from inputs import HERE, config, require


def read(root, name):
    return json.loads((root / name).read_bytes())


def selected(rows, keys):
    return [tuple(r[k] for k in keys.split()) for r in rows]


def compare(first, age, anchor=HERE / "evidence"):
    cfg = config()
    old, new = (read(r, "poles.json") for r in (anchor, first))
    keys = "hz scale gain edge_factor matched classification"
    require(selected(old, keys) == selected(new, keys), "pole labels")
    for k in ("rho", "rho_expm", "rho_centered"):
        near(
            [r[k] for r in old],
            [r[k] for r in new],
            cfg["spectra"]["accept"]["spectral_radius_abs"],
            k,
        )
    a, b = (read(r, "clocks.json") for r in (anchor, first))
    keys = "hz scale gain age_ns profile"
    require(selected(a, keys) == selected(b, keys), "clock labels")
    for k in ("log10_centered", "log10_expm"):
        diff = np.subtract([x[k] for x in a], [x[k] for x in b])
        bound = cfg["clocks"]["accept"]["log10_norm_per_tick_abs"]
        require(np.max(abs(diff) / cfg["clocks"]["horizon_ticks"]) <= bound, "clock prefix drift")
        require([x[k][-1] > 0 for x in a] == [x[k][-1] > 0 for x in b], "prefix verdict")
    ref = anchor / "aperture"
    ages, repeat = (read(r, "ages.json") for r in (ref, age))
    require(
        selected(ages, "hz scale gain age_ns verdict boxes")
        == selected(repeat, "hz scale gain age_ns verdict boxes"),
        "root bounds changed",
    )
    edges, observed = (read(r, "changes.json") for r in (ref, age))
    keys = "hz scale gain grid_ns age_ns verdicts confirmed boxes"
    require(selected(edges, keys) == selected(observed, keys), "sign intervals changed")
    for parent, replay, name, fields, tol in [
        (
            anchor,
            first,
            "matrices.npz",
            ("full", "measured", "reference"),
            cfg["spectra"]["accept"]["jacobian_abs"],
        ),
        (ref, age, "maps.npz", ("direct", "ref"), PLAN["accept"]["jacobian_abs"]),
    ]:
        with (
            np.load(parent / name, allow_pickle=False) as x,
            np.load(replay / name, allow_pickle=False) as y,
        ):
            for field in fields:
                near(x[field], y[field], tol, field)
    print(
        f"Agreed: {len(old)} spectra, {len(a)} products, {len(ages)} cells, {len(edges)} brackets"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("first", type=Path)
    p.add_argument("age", type=Path)
    args = p.parse_args()
    compare(args.first, args.age)
