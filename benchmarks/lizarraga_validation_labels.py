"""Bound fixed-gain validation summary and two source logs; no controller/plant replay."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import secrets
import stat
from collections import Counter
from decimal import Decimal as D
from pathlib import Path

import numpy as np

from benchmarks import jakobeit_stratified as atom
from benchmarks import lizarraga_firmware_replay as fw

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.3390/eng7080397"
COMMIT = "8c74893a15c2c110e880d41eabd0d648bd2dcc93"
CSV = "amplitude_validation_summary.csv"
EARLY = "experiment_2026_06_13_16_30_29_L298N_VALIDATION_AMPLITUDES.mat"
LATE = "experiment_2026_06_13_17_29_55_L298N_VALIDATION_AMPLITUDES.mat"
SOURCES = {
    CSV: (
        46166,
        "7c509b70b07ba49aca7e6a409867d0d2368fa8017b6e5712a90d8383f6f7fc79",
        "c5cf28a7278f4555903c9201b22b0586ba8c13cd",
    ),
    EARLY: (
        3998,
        "c09292675a116cbf14d2c5a9d980a8bd1d241ebbeb40d245c96cba1bfca3e911",
        "fd90f2d8f1bbc131ceb569da9dc61021fc52a381",
    ),
    LATE: (
        3841,
        "e7091f45753f5a445f962de7c25a01b38b8e8b18a443e888d861645cb895ce87",
        "7c718c0faee33d3a4c055cdcc1c42d5170cb9ae7",
    ),
    "LICENSE": (
        1268,
        "10202f50980d9f5eac02f71f128fcb437d9332b7648a5f64c08bfb795596fbb3",
        "ee459ebf68c92223b312484cff9e5320e498fc0f",
    ),
    "ObjectiveFunction.m": (
        1553,
        "98522213be49cebbbfc6b7363cd57a1ebd6d549b14031c93847c494499c889a7",
        "162127b71525f7d21afbdb842be82e56bd5993a4",
    ),
    "PenaltyFunction.m": (
        2313,
        "8fae3792cc06993e3aa1c87da9e77c75efe4772235e072eb5fb8a4728d2b479e",
        "a75ef0048c9edde0acf7dd026900fd91cc0c6248",
    ),
}
PINS = {
    "benchmarks/lizarraga_firmware_replay.py": (
        "873040582ac542d72c8bb4fc3d5ca0c9d3e24117b41e75a195d01c57f604921b"
    ),
    "benchmarks/jakobeit_stratified.py": (
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43"
    ),
    "benchmarks/frontier_lizarraga_pid.py": (
        "8feae3c7016ecefd88c8b30bca7befd3309577af283555eaf0823e232e242a12"
    ),
}
GAINS = ("4.99901025476315", "8.00337810067222", "0.156947206631783")
GAIN_KEYS = ("Kp", "Ki", "Kd")
HEADER = (
    "eval",
    "A",
    "rep",
    *GAIN_KEYS,
    "Je",
    "Ju",
    "Jdu",
    "Mp_percent",
    "Ts_s",
    "e_final_abs",
    "sat_ratio",
    "Jobj",
    "P",
    "J",
    "valid",
    "objLabel",
    "penLabel",
    "status",
    "errMsg",
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(root):
    root = Path(root).absolute()
    if root.resolve() != root or not root.is_dir():
        raise ValueError("exact unlinked source root required")
    for name, pin in PINS.items():
        if sha((ROOT / name).read_bytes()) != pin:
            raise ValueError("reviewed dependency differs")
    result = {}
    for name, (n, pin, blob) in SOURCES.items():
        p = root / name
        if p.resolve() != p or not p.is_file() or p.stat().st_size != n:
            raise ValueError("source file identity differs")
        raw = p.read_bytes()
        if (
            sha(raw) != pin
            or hashlib.sha1(b"blob " + str(n).encode() + b"\0" + raw).hexdigest() != blob
        ):
            raise ValueError("source byte identity differs")
        result[name] = raw
    return result


def uncertainty(x):
    return D(10) ** D(x).as_tuple().exponent / 2


def rounded_compatible(row, keys, weights, total):
    predicted = sum(D(row[k]) * w for k, w in zip(keys, weights, strict=True))
    error = abs(predicted - D(row[total]))
    allowance = uncertainty(row[total]) + sum(
        uncertainty(row[k]) * w for k, w in zip(keys, weights, strict=True)
    )
    return error, error <= allowance


def summary(raw):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    if tuple(reader.fieldnames or ()) != HEADER:
        raise ValueError("source validation summary columns differ")
    rows = list(reader)
    expected = [
        (i + 1, a, r)
        for i, (a, r) in enumerate((a, r) for a in range(-1000, 981, 30) for r in (1, 2, 3))
    ]
    if [(int(x["eval"]), int(x["A"]), int(x["rep"])) for x in rows] != expected:
        raise ValueError("source amplitude/rep inventory differs")
    for x in rows:
        if tuple(x[k] for k in GAIN_KEYS) != GAINS:
            raise ValueError("source fixed controller differs")
        for k in ("Je", "Ju", "Jdu", "Mp_percent", "e_final_abs", "sat_ratio", "Jobj", "P", "J"):
            if not D(x[k]).is_finite():
                raise ValueError("nonfinite reported numeric metric")
    obj = [
        rounded_compatible(x, ("Je", "Ju", "Jdu"), (D(1), D(".0001"), D(".001")), "Jobj")
        for x in rows
    ]
    total = [rounded_compatible(x, ("Jobj", "P"), (D(1), D(1)), "J") for x in rows]
    negative = [x for x in rows if D(x["A"]) < 0]
    positive = [x for x in rows if D(x["A"]) > 0]
    out = dict(
        rows=len(rows),
        amplitudes=len({x["A"] for x in rows}),
        replicates_per_amplitude=3,
        fixed_controller_decimal=list(GAINS),
        gain_rounds_to_paper_eq57=[str(D(v).quantize(D(".000001"))) for v in GAINS],
        valid_completed=sum(x["valid"] == "1" and x["status"] == "ok" for x in rows),
        infinite_reported_settling=sum(x["Ts_s"] == "Inf" for x in rows),
        penalty_ge_jfail=sum(D(x["P"]) >= D("1e12") for x in rows),
        negative_amplitude_rows=len(negative),
        positive_amplitude_rows=len(positive),
        negative_amplitude_labels=dict(Counter(x["penLabel"] for x in negative)),
        positive_amplitude_labels=dict(Counter(x["penLabel"] for x in positive)),
        objective_display_compatible=sum(v[1] for v in obj),
        total_display_compatible=sum(v[1] for v in total),
        objective_max_decimal_defect=str(max(v[0] for v in obj)),
        total_max_decimal_defect=str(max(v[0] for v in total)),
    )
    return out, rows[90]


def inspect(raw, row):
    e = fw.decode(raw)["E"]
    q = fw.prepare(e)  # existing reviewed RUN/ACK, quantized encoder and 25ms clock only
    t, r, y, u = (np.asarray(e["data"][k], dtype=float) for k in ("t_s", "r", "y", "u"))
    if e["request"]["A"] != -100 or np.flatnonzero(r != r[0]).tolist() != list(range(20, 121)):
        raise ValueError("not the predeclared negative step")
    dt = float(np.mean(np.diff(t)))
    err = r - y
    du = np.r_[0, np.diff(u)]
    vals = [dt * float(np.sum(v * v)) for v in (err, u, du)]
    scalar = [dt * math.fsum(float(x) ** 2 for x in v) for v in (err, u, du)]
    je, ju, jdu = vals
    j = je + 0.0001 * ju + 0.001 * jdu
    rf = float(np.mean(r[-11:]))
    peak = float(np.max(y))
    amplitude = abs(rf)
    mag = float(np.max(abs(y)))
    literal_overshoot = max(0.0, (peak - rf) / amplitude * 100)
    directional_overshoot = max(0.0, (float(np.max(-y)) - amplitude) / amplitude * 100)
    inside = abs(y - rf) <= 0.02 * amplitude
    indices = np.flatnonzero(inside)
    suffix = np.flatnonzero(np.logical_and.accumulate(inside[::-1])[::-1])
    legacy = float(t[indices[0]]) if len(indices) and inside[indices[0] :].all() else None
    suffix_time = float(t[suffix[0]]) if len(suffix) else None
    metrics = dict(
        Je=je,
        Ju=ju,
        Jdu=jdu,
        Jobj=j,
        Mp_percent=literal_overshoot,
        e_final_abs=float(np.mean(abs(err[-10:]))),
        sat_ratio=float(np.mean(abs(u) >= 254.5)),
    )
    matches = {
        k: math.isclose(v, float(row[k]), rel_tol=1e-12, abs_tol=1e-9) for k, v in metrics.items()
    }
    gains_match = all(
        math.isclose(float(q["request"][i]), float(row[k]), rel_tol=1e-12)
        for i, k in enumerate(GAIN_KEYS)
    )
    # Preserve the legacy signed A hypothesis and separate absolute-amplitude comparator.
    # Neither inferred configuration nor a corrected author result is asserted.
    signed_bound = -150.0
    signed_penalty = 1e12 + 50000 * (mag - signed_bound) ** 2
    absolute_bound = 150.0
    absolute_divergence = mag > absolute_bound
    absolute_penalty = 1e12 + 50000 * (mag - absolute_bound) ** 2 if absolute_divergence else None
    implied_bound = mag - math.sqrt((float(row["P"]) - 1e12) / 50000)
    metric_binding = (
        gains_match and all(matches.values()) and (row["Ts_s"] == "Inf") == (legacy is None)
    )
    return dict(
        measured_position_max_abs_deg=mag,
        measured_position_min_deg=float(min(y)),
        measured_position_max_deg=peak,
        reference_final_deg=rf,
        log_period_s=dt,
        logged_samples=len(t),
        step_index=20,
        max_encoder_error_deg=q["max_encoder_error_deg"],
        max_reference_error_deg=q["max_reference_error_deg"],
        requested_gains=list(q["request"]),
        gain_matches_csv_eval91=gains_match,
        metrics=metrics,
        metric_matches_csv_eval91=matches,
        exact_csv_eval91_metric_binding=metric_binding,
        scalar_reference_max_defect=max(abs(a - b) for a, b in zip(vals, scalar, strict=True)),
        directional_overshoot_percent=directional_overshoot,
        literal_source_overshoot_percent=literal_overshoot,
        repository_first_hit_settling_s=legacy,
        source_suffix_settling_s=suffix_time,
        signed_bound_hypothesis_deg=signed_bound,
        signed_hypothesis_penalty=signed_penalty,
        signed_hypothesis_total=signed_penalty + j,
        signed_hypothesis_total_matches_csv_eval91=(
            metric_binding and abs(signed_penalty + j - float(row["J"])) <= 0.0051
        ),
        signed_hypothesis_penalty_matches_csv_eval91=(
            metric_binding and abs(signed_penalty - float(row["P"])) <= 0.0051
        ),
        implied_bound_deg_assuming_printed_lambda_and_jfail=implied_bound
        if metric_binding
        else None,
        absolute_bound_hypothesis_deg=absolute_bound,
        absolute_bound_divergence=absolute_divergence,
        absolute_bound_divergence_penalty=absolute_penalty,
    )


def run(root):
    blobs = pinned(root)
    aggregate, row = summary(blobs[CSV])
    early = inspect(blobs[EARLY], row)
    late = inspect(blobs[LATE], row)
    if (
        early["exact_csv_eval91_metric_binding"]
        or not late["exact_csv_eval91_metric_binding"]
        or not late["signed_hypothesis_penalty_matches_csv_eval91"]
        or late["absolute_bound_divergence"]
    ):
        raise ValueError("pinned validation session/negative guard differs")
    return dict(
        doi=DOI,
        author_commit=COMMIT,
        source_sha256={k: v[1] for k, v in SOURCES.items()},
        source_git_blob_sha1={k: v[2] for k, v in SOURCES.items()},
        dependency_sha256=PINS,
        runner_sha256=sha(Path(__file__).read_bytes()),
        summary=aggregate,
        selected_csv_eval=91,
        selected_amplitude_deg=-100,
        predeclared_early_session=early,
        predeclared_late_session=late,
        source_signed_configuration_confirmed=False,
        published_figure_identity_confirmed=False,
        entire_validation_raw_replayed=False,
        author_code_executed=False,
        new_native_dynamic_steps=0,
        original_numerical_acceptance=False,
        independent_hardware=False,
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args(argv)

    def check(path):
        return atom.checked_output(
            atom.checked_output(path, ROOT, a.verify_only), a.source, a.verify_only
        )

    path = check(a.output)
    with atom.output_directory(path) as fd:
        raw = (json.dumps(run(a.source), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        check(path)
        atom.same_parent(path, fd)
        if a.verify_only:
            f = os.open(path.name, os.O_NOFOLLOW | os.O_NONBLOCK | os.O_RDONLY, dir_fd=fd)
            with os.fdopen(f, "rb") as stream:
                info = os.fstat(stream.fileno())
                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_size != len(raw)
                    or (stream.read(len(raw) + 1) != raw)
                ):
                    raise ValueError("exact existing result differs")
            return
        name = ".lizarraga-validation-stage-" + secrets.token_hex(16)
        stage = os.open(
            name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd
        )
        try:
            atom.write_stage(stage, raw)
            check(path)
            atom.same_parent(path, fd)
            os.link(name, path.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(name, dir_fd=fd)


if __name__ == "__main__":
    main()
