"""Score the archived channels without the simulation adapter. Retain failed screens."""

import argparse
import io
import json
from pathlib import Path

import numpy as np
from binding import (
    BASE,
    BUDGET,
    DIGEST,
    HERE,
    PLAN,
    dump,
    grid,
    require,
    sha,
    sources,
)
from measure import metrics, mode
from reference import field, validate


def read_record(folder, key, t, record):
    require(
        record.keys() == {"task", "ticks", "sha256", "size"}
        and record["task"] == t.fields()
        and record["ticks"] == t.ticks,
        "task mismatch: " + key,
    )
    path = folder / (key + ".npz")
    require(path.stat().st_size == record["size"], "wrong length: " + key)
    data = path.read_bytes()
    require(sha(data) == record["sha256"], "wave hash: " + key)
    with np.load(io.BytesIO(data), allow_pickle=False) as archive:
        require(len(set(archive.files)) == len(archive.files), "repeated column: " + key)
        return {k: archive[k] for k in archive.files}


def at_halves(z):
    return np.column_stack([field(z, "mid"), field(z, "end")]).ravel()


def parent_trace(src, t, z):
    """Additional regression against the actual legacy pulse after independent scoring."""
    loop, _ = src.loop(t.hz, t.scale, BASE["paper_gain"])
    old = loop.pulse(BASE, t.target_a)
    legacy = old["end_id_a"] + 1j * old["end_iq_a"]
    peak = float(max(abs(legacy - at_halves(z))))
    require(peak <= BUDGET["hold_current_a"], "legacy pulse drift")
    return peak


def contrasts(rows, waves, cases):
    """Only compare cases with the same stimulus, bus, pulse and observation horizon."""
    lookup = {
        (t.group, t.hz, t.scale, t.target_a, t.pulse_ticks, t.profile): k for k, t in cases.items()
    }
    require(len(lookup) == len(cases), "duplicate profile")

    def other(t, profile, *, group=None, sign=1):
        return lookup[
            (group or t.group, sign * t.hz, t.scale, sign * t.target_a, t.pulse_ticks, profile)
        ]

    pairs = []
    checks = []

    def record(k, anchor, reason, peak, tolerance):
        require(peak <= BUDGET[tolerance], f"{reason}: {k}, {anchor}: {peak}")
        checks.append(dict(key=k, other=anchor, kind=reason, absolute_a=float(peak)))

    def compare(k, anchor, kind):
        a, b = rows[k], rows[anchor]
        x, y = a["short"], b["short"]
        pairs.append(
            dict(
                key=k,
                other=anchor,
                kind=kind,
                feedback_error_a=a["feedback_error_a"] - b["feedback_error_a"],
                post_deadline_a=x["post_deadline_a"] - y["post_deadline_a"],
                clipped=a["clipped"] - b["clipped"],
                joint=int(x["joint"]) - int(y["joint"]),
                delivery=int(x["delivery"]) - int(y["delivery"]),
                recovered=int(x["recovered"]) - int(y["recovered"]),
            )
        )

    for k, t in cases.items():
        a = waves[k]
        if t.group == "long":
            anchor = other(t, t.profile, group="core")
            short = waves[anchor]
            record(k, anchor, "prefix", max(abs(a[: len(short)] - short)), "prefix_a")
            require(rows[k]["short"] == rows[anchor]["short"], "short score drift")
            continue
        now = other(t, "now")
        if k != now:
            compare(k, now, "versus_now")
        if t.predicted:
            raw = t.profile.removeprefix("p_") if t.group != "local" else "raw"
            compare(k, other(t, raw), "versus_raw")
            if t.scale == 1:
                record(k, now, "matched", max(abs(a - waves[now])), "mirror_and_match_a")
        if t.group == "mirror":
            anchor = other(t, t.profile, group="core", sign=-1)
            record(
                k, anchor, "mirror", max(abs(a - waves[anchor].conjugate())), "mirror_and_match_a"
            )
        if t.group == "bias":
            compare(k, other(t, t.profile, group="core"), "calibrated_minus_nominal")
    return pairs, checks


def aggregate(rows, cases):
    result = {}
    for key, t in cases.items():
        if t.group == "long":
            continue
        cell = result.setdefault(t.group, {}).setdefault(
            t.profile, dict(total=0, delivery=0, recovered=0, joint=0, limited=0, reachable=0)
        )
        row = rows[key]
        cell["total"] += 1
        for gate in ("delivery", "recovered", "joint"):
            cell[gate] += int(row["short"][gate])
        cell["limited"] += int(row["clipped"] > 0)
        cell["reachable"] += int(row["witness"]["physical_zero_witness_ticks"] is not None)
    return result


def audit(folder, cases=None):
    local = cases is not None
    if not local:
        cases = grid()
    manifest = json.loads((folder / "manifest.json").read_bytes())
    require(
        manifest["schema"] == "oeal.t3.hu-finite.archive.v1"
        and manifest["level"] == PLAN["evidence_level"]
        and manifest["contract"] == DIGEST,
        "unbound archive",
    )
    require(manifest["kind"] == ("local" if local else "registered"), "archive scope")
    for k, file in (("binding", "binding.py"), ("implementation", "simulate.py")):
        require(manifest[k] == sha((HERE / file).read_bytes()), "source drift: " + k)
    require(manifest["records"].keys() == cases.keys(), "case list")
    names = {k + ".npz" for k in cases}
    names.update(["manifest.json", "review.json"])
    require(all(p.is_file() and p.name in names for p in folder.iterdir()), "unknown archive entry")
    rows, waves, errors, legacy, linear = {}, {}, {}, {}, {}
    src = None
    for k, t in cases.items():
        try:
            z = read_record(folder, k, t, manifest["records"][k])
            residual = validate(t, z)
            for name, diff in residual.items():
                errors[name] = max(errors.get(name, 0.0), diff)
            rows[k] = metrics(t, z)
            waves[k] = at_halves(z)
            if t.group == "long":
                linear[k] = mode(t, z)
            if (
                t.group in ("bias", "core")
                and t.profile == "now"
                and (t.scale == 1 or t.bias == "calibrated")
            ):
                src = src or sources()
                legacy[k] = parent_trace(src, t, z)
        except (ValueError, KeyError) as e:
            raise ValueError(f"{k} — {e}") from e
    pairs, checks = contrasts(rows, waves, cases)
    if not local:
        require(len(legacy) == 16 and len(linear) == 2, "parent coverage")
        require(len(checks) == 30 + 24, "matched, mirror and prefix coverage")
    report = dict(
        schema="oeal.t3.hu-finite.review.v1",
        contract=DIGEST,
        manifest=sha((folder / "manifest.json").read_bytes()),
        kind=manifest["kind"],
        ticks=sum(t.ticks for t in cases.values()),
        errors=errors,
        legacy=legacy,
        agreements=checks,
        groups=aggregate(rows, cases),
        long=linear,
        pairs=pairs,
        results=rows,
    )
    # Normalize NumPy scalar storage and reject non-finite derived numbers.
    return json.loads(json.dumps(report, allow_nan=False))


def check_saved(candidate, original, location="review"):
    """Recheck a saved report across compatible platforms. No tolerance on verdicts."""
    if type(candidate) is float:
        require(
            type(original) is float and abs(candidate - original) <= 1e-10 * max(1, abs(candidate)),
            "report drift: " + location,
        )
    elif type(candidate) is dict:
        require(
            type(original) is dict and candidate.keys() == original.keys(), "fields: " + location
        )
        for k, v in candidate.items():
            check_saved(v, original[k], location + "." + k)
    elif type(candidate) is list:
        require(type(original) is list and len(candidate) == len(original), "count: " + location)
        for i, (v, w) in enumerate(zip(candidate, original, strict=True)):
            check_saved(v, w, location + "." + str(i))
    else:
        require(
            type(candidate) is type(original) and candidate == original, "disagreement: " + location
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--save", action="store_true", help="create a review in a new run")
    args = p.parse_args()
    candidate = audit(args.directory)
    path = args.directory / "review.json"
    if args.save:
        dump(path, candidate)
    else:
        check_saved(candidate, json.loads(path.read_bytes()))
    print(len(candidate["results"]), "cases,", candidate["ticks"], "ticks verified")


if __name__ == "__main__":
    main()
