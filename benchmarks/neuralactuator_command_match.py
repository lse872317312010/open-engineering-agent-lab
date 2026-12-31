"""NAD exact matched-command reference ambiguity, no fit, force estimate or model execution."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np

from benchmarks import neuralactuator_force_diagnostic as prior

ROOT = Path(__file__).resolve().parents[1]
PRIOR_SHA = "bd1993ad2fcb0b97c47bfb030a1aa6e91ee257254830820283c3a18262caf9d2"
ARCHIVE_SHA = "ee0c44287bc61ab7a70e7a1d1bcd8bc1cfb3d3facb25e147aa2016c441d435f1"
DOI = "10.15607/RSS.2026.XXII.159"
TOL = 1e-12
GOALS = tuple(f"goal_pos{i}" for i in range(1, 6)) + ("goal_aperture",)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(v):
    return (json.dumps(v, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def source(archive):
    p = Path(archive).absolute()
    q = ROOT / "benchmarks/neuralactuator_force_diagnostic.py"
    if (p.resolve() != p or not p.is_file() or p.stat().st_size != 90890
            or q.resolve() != q or sha(q.read_bytes()) != PRIOR_SHA
            or Path(prior.__file__).resolve() != q):
        raise ValueError("exact reviewed archive and dependency required")
    raw = p.read_bytes()
    if sha(raw) != ARCHIVE_SHA:
        raise ValueError("exact source archive required")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if len(z.infolist()) != 7 or set(z.namelist()) != (
            set(prior.SOURCES) | {"ATTRIBUTION.txt", "SHA256SUMS.txt"}
        ):
            raise ValueError("source inventory differs")
        result = {}
        for name, expected in prior.SOURCES.items():
            v = z.read(name)
            if (len(v), sha(v), prior.blob_sha(v)) != expected:
                raise ValueError("source member identity differs")
            result[name] = v
    if b"dataset is released under the same MIT license" not in result[prior.SCHEMA]:
        raise ValueError("dataset license differs")
    return result


def parse(raw, name):
    table = csv.DictReader(io.StringIO(raw.decode("utf-8")))
    rows = list(table)
    fields = table.fieldnames or []
    if len(fields) != 44 or len(set(fields)) != 44 or len(rows) != prior.ROW_COUNTS[name]:
        raise ValueError("source schema differs")
    n = {k: np.array([float(r[k]) for r in rows]) for k in fields}
    if not all(np.isfinite(v).all() for v in n.values()) or not np.all(np.diff(n["timestamp"]) > 0):
        raise ValueError("invalid observation")
    force = np.column_stack([n[f"force_{axis}"] for axis in "xyz"])
    if (name == prior.REFERENCE and not np.all(force == prior.SENTINEL)
            or name != prior.REFERENCE and np.any(force == prior.SENTINEL)):
        raise ValueError("force availability differs")
    return n


def goals(n):
    return np.column_stack([n[k] for k in GOALS])


def matching(a, b):
    if (a.ndim != 2 or b.ndim != 2 or a.shape[1] != 6 or b.shape[1] != 6
            or not np.isfinite(a).all() or not np.isfinite(b).all()):
        raise ValueError("invalid command vectors")
    same = np.all(abs(a[:, None, :] - b[None, :, :]) <= TOL, axis=2)
    # Independent grouping reference. Exact source grid is far apart relative to
    # tolerance; do not generally equate rounded keys with distance.
    ka, kb = [list(map(tuple, np.round(v, 12))) for v in (a, b)]
    groups = {}
    for i, k in enumerate(kb):
        groups.setdefault(k, []).append(i)
    other = [groups.get(k, []) for k in ka]
    if any(v != np.flatnonzero(same[i]).tolist() for i, v in enumerate(other)):
        raise ValueError("rounded-key and direct command-aperture membership differ")
    return same, ka


def stats(d):
    return dict(mean=float(np.mean(d)), rmse=float(np.sqrt(np.mean(d*d))),
                max_abs=float(np.max(abs(d))))


def contrasts(c, r, match, name, scale):
    a, b = c[name]*scale, r[name]*scale
    dif = a[:, None] - b[None, :]
    lower = np.min(np.where(match, dif, np.inf), axis=1)
    upper = np.max(np.where(match, dif, -np.inf), axis=1)
    row = a-b
    if not np.all((lower <= row) & (row <= upper)):
        raise ValueError("row pair not contained in all-command aperture")
    positive = lower > 0
    negative = upper < 0
    ambiguous = ~(positive | negative)
    return dict(channel=name, row_pair=stats(row),
                all_matching_delta_min=float(lower.min()),
                all_matching_delta_max=float(upper.max()),
                max_matching_aperture_width=float((upper-lower).max()),
                definite_positive_count=int(positive.sum()),
                definite_negative_count=int(negative.sum()),
                includes_zero_count=int(ambiguous.sum()),
                row_nonzero_count=int((row != 0).sum()),
                row_nonzero_but_zero_in_aperture=int(((row != 0) & ambiguous).sum()))


def run(archive):
    s = source(archive)
    c, r = [parse(s[n], n) for n in (prior.TEST, prior.REFERENCE)]
    cg, rg = goals(c), goals(r)
    match, keys = matching(cg, rg)
    n = len(cg)
    if n != len(rg) or not np.diag(match).all():
        raise ValueError("source row commands not matched")
    counts = match.sum(axis=1)
    t, u = c["timestamp"], r["timestamp"]
    shift = t-u
    near = np.argmin(abs(t[:, None]-u[None,:]), axis=1)
    # No same-time assertion across distinct recordings, no shift fitting.
    refs = np.broadcast_to(u, match.shape)
    tspan = np.max(np.where(match, refs, -np.inf), axis=1)-np.min(
        np.where(match, refs, np.inf), axis=1)
    repeat = Counter(keys)
    train = [parse(s[k], k) for k in prior.TRAIN]
    # Train data retained only for source inventory; no fit or model invocation.
    return dict(
        schema="oeal.neuralactuator.command-match/1", doi=DOI,
        archive_sha256=ARCHIVE_SHA, prior_runner_sha256=PRIOR_SHA,
        runner_sha256=sha(Path(__file__).read_bytes()), source_members=prior.SOURCES,
        author_commit=prior.AUTHOR_REF, source_license="MIT dataset; third-party models excluded",
        conference_pdf_binary_verified=False, external_model_loaded=False,
        contact_rows=n, reference_rows=len(rg),
        original_train_rows=[len(v["timestamp"]) for v in train],
        reference_measured_force_rows=0, reference_sentinel_axis_values=3*len(rg),
        command_columns=list(GOALS), command_aperture_rad_or_mm=TOL,
        largest_row_position_command_difference_rad=float(np.max(abs(cg[:,:5]-rg[:,:5]))),
        largest_row_aperture_command_difference_mm=float(np.max(abs(cg[:,5]-rg[:,5]))),
        matching_candidate_pairs=int(match.sum()),
        unique_command_keys=len(repeat), max_candidate_count=int(counts.max()),
        single_candidate_rows=int((counts==1).sum()), ambiguous_rows=int((counts>1).sum()),
        independent_key_membership_exact=True,
        exact_same_recorded_timestamp_rows=int((t==u).sum()),
        row_timestamp_difference_s=stats(shift),
        each_record_time_since_start_only=True,
        maximum_candidate_reference_time_span_s=float(max(tspan)),
        nearest_recorded_timestamp_same_command_rows=int(match[np.arange(n),near].sum()),
        reversed_row_same_command_rows=int(match[np.arange(n),np.arange(n)[::-1]].sum()),
        contact_median_sample_interval_s=float(np.median(np.diff(t))),
        reference_median_sample_interval_s=float(np.median(np.diff(u))),
        current_delta_A=[contrasts(c,r,match,f"current{i}",.001) for i in range(1,5)],
        position_delta_rad=[contrasts(c,r,match,f"pos{i}",1.) for i in range(1,5)],
        reference_force_truth_available=False, paired_force_difference_available=False,
        force_classifier_or_estimator_trained=False, native_replayed=False,
        original_numerical_acceptance=False, independent_hardware=False,
        scope=("Separate contact and no-contact reference recordings. Same-command row membership "
               "and all reference candidates, not synchronized measured states. Repeated commands "
               "make current/position contrast nonunique; unknown external force label in "
               "reference. "
               "No correlation fitted, no force/torque/power inferred, no external model/code "
               "execution."),
    )


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    print(canonical(run(p.parse_args().archive)).decode(), end="")
