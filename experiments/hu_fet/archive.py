"""Verify the exact, pinned capture before scoring. Never load vendor material for a rescore."""

import io
import json

import numpy as np
import partition
import sweep
from acquisition import PLAN, ROOT, check, sha, verified
from fixture import anchors
from solve import VERSION, complete, grid, sources

PINS = {
    "native": "9df64da145785e0f13a51c893972c4d1293a98e30e87650ed475d84f9c06ac6c",
    "partition": "97e7f12acbf514554f886ebaa1608c27a0cfc1da9035bf8a234c298035d5e5b3",
    "sweep": "a5d90c132d8afa546e6cf5002ac11502910ed3dd1b1f4394fc1972d3fec45486",
}


def read(path, digest):
    return json.loads(verified(path.read_bytes(), digest, path.name))


def load_one(folder, meta, item):
    key, deck = item
    check(
        meta["key"] == key and meta["deck_sha256"] == sha(deck.encode("ascii")),
        "fixture key or deck",
    )
    check(
        meta["exit_code"] == 0
        and not meta["flags"]
        and all(
            meta[x] is True for x in ("accepted", "produced", "bsim3v32", "version_3_2", "complete")
        ),
        "invalid solver status",
    )
    payload = verified((folder / (key + ".npz")).read_bytes(), meta["archive_sha256"], key)
    with np.load(io.BytesIO(payload), allow_pickle=False) as archive:
        check(archive.files == ["samples"], "unexpected archive field")
        a = archive["samples"]
    check(
        a.dtype == np.dtype("<f8")
        and a.shape == (meta["rows"], meta["cols"])
        and sha(a.tobytes()) == meta["f64le_sha256"]
        and complete(key, a),
        "changed raw measurements",
    )
    return a


def batch(folder, records, items):
    specs = list(items)
    keys = [k for k, _ in specs]
    check([r["key"] for r in records] == keys, "case enumeration")
    check({p.stem for p in folder.glob("*.npz")} == set(keys), "missing or unexpected measurement")
    return {pair[0]: load_one(folder, m, pair) for m, pair in zip(records, specs, strict=True)}


def capture(base):
    folder = base / "native"
    info = read(folder / "capture.json", PINS["native"])
    check(info["schema"] == VERSION and sources() == info["recorded"], "source drift")
    check(info["engine"] == PLAN["dialect"]["engine_sha256"], "wrong solver")
    probe = read(folder / "backend.json", info["backend_sha256"])
    attempts = probe["attempts"]
    check(
        probe["passed"]
        and probe["selected"] == "ps_equals/direct"
        and attempts[-1]["derived_sha256"] == info["model_sha256"]
        and sum(row["accepted"] for row in attempts) == 1
        and attempts[-1]["accepted"],
        "unexpected kernel selection",
    )
    check(info["selected"] == 0 and set(info["groups"]) == {"anchors", "r0"}, "foreign capture")
    out = {}
    for name, items in (("anchors", anchors()), ("r0", grid(0))):
        group = read(folder / (name + ".json"), info["groups"][name])
        check(not group["refused"], "unresolved run")
        out[name] = batch(folder / name, group["entries"], items)
    v = float(out["anchors"]["threshold_check"][0, 1])
    for name, module in (("partition", partition), ("sweep", sweep)):
        folder = base / name
        headers = read(folder / (name + ".json"), PINS[name])
        check(
            headers["adapter"] == sha((ROOT / (name + ".py")).read_bytes())
            and headers["plan"] == module.PLAN_SHA,
            "stale diagnostic",
        )
        out[name] = batch(folder, headers["entries"], module.decks(v))
    return out
