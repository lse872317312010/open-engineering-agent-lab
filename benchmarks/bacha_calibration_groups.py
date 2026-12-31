"""Bacha group-disjoint reference-sensor calibration, no fault classifier."""
import argparse
import hashlib
import io
import json
import math
import os
import secrets
import stat
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np

from benchmarks import frontier_bacha_inverter_data as old
from benchmarks import jakobeit_stratified as atom

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/frontier_bacha_inverter_data.py":
        "0587e0fc99abf14b303f78114561d8db39f0d1d651505f9f9ece13f9652bd04a",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
}
CAL = "raw_data/thermistor_calib_data/"
FILES = {
    CAL+"SETPOINT30.csv":
        (37232, "56897e8000c18d92120f0d8ef8eb3f048d5f29a00f13e54ae5821e501b0fea06"),
    CAL+"SETPOINT40.csv":
        (26335, "7fc687075d7046122bf6aae52eebdaee08ae3fc6ce9377dd76ca48ef1306eb02"),
    CAL+"SETPONT50.csv":
        (33356, "a1aed9b1af7cdea21b8e7696fabe70cf082974cc6f0c7ded2a6ed5432b05ea32"),
    CAL+"SETPOINT60.csv":
        (29288, "90e2af4770ec857147c4bf984b1c020bbce04518a3b2b3d6887c31db6757bf35"),
    CAL+"temperature_data.csv":
        (37232, "56897e8000c18d92120f0d8ef8eb3f048d5f29a00f13e54ae5821e501b0fea06"),
    CAL+"thermistor_calib_data.csv":
        (123148, "ca99628cc64e50501e9828dd65246782a9b18cd4d8366d11957c507676528451"),
    "code/calibrage_thermistance.cpp":
        (2585, "cb25949ea5f7199baf799c3c30b718686b157c6d9cf4c5e7433df821841d1a14"),
    "metadata/sensor_specs.csv":
        (832, "53d6c5d9f807fc60b8ae553b16cc90a536bb32d43983afd21d5fa3f640642af4"),
    "README.md":
        (4513, "3c5332139977f51009712e97550f8beae739f40020a618e7bff42deb3dd9950f"),
    "code/data_conversion_script_v4.py":
        (5299, "30c916565529851f483bbed5842c5ffbae3d04b3623d16eec1a0afe622cfcff1"),
}
GROUPS = tuple(list(FILES)[:4])
AUTHOR = np.array([.0012666, .00023661, .000000096094])
TEMPERATURE_REF = (-40., 125.)  # finite engineering domain, not source calibration certainty


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_source(path):
    p = Path(path).absolute()
    if p.resolve() != p:
        raise ValueError("exact unlinked archive required")
    for f, h in PINS.items():
        code = ROOT / f
        if code.resolve() != code or sha(code.read_bytes()) != h:
            raise ValueError("reviewed dependency differs")
    raw = old.source_bytes(p)
    # Existing archive/member identity check only, no historical feature replay.
    old.archive_members(raw)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        members = {}
        for rel, (n, h) in FILES.items():
            b = z.read(old.ROOT+rel)
            if len(b) != n or sha(b) != h:
                raise ValueError("exact calibration file differs")
            members[rel] = b
    if ("10k NTC thermistor  with 10k ohm resistor" not in
            members["metadata/sensor_specs.csv"].decode("utf-16")
            or "10k resistor voltage divider" not in members["README.md"].decode("utf-8")
            or "R1 = 10000" not in members["code/data_conversion_script_v4.py"].decode("utf-8")):
        raise ValueError("documented divider source differs")
    return members


def timestamp_ms(t):
    h, m, s = t.split(":")
    sec, ms = s.split(".")
    vals = tuple(map(int, (h, m, sec, ms)))
    if not (0 <= vals[0] < 24 and 0 <= vals[1] < 60 and 0 <= vals[2] < 60
            and len(ms) == 3 and 0 <= vals[3] < 1000):
        raise ValueError("invalid acquisition timestamp")
    return 1000*(3600*vals[0]+60*vals[1]+vals[2])+vals[3]


def groups(members):
    lines = {k: members[k].decode("ascii").splitlines() for k in GROUPS}
    all_lines = [line for k in GROUPS for line in lines[k]]
    if (len(all_lines) != 3067 or len(set(all_lines)) != len(all_lines)
            or members[CAL+"temperature_data.csv"] != members[GROUPS[0]]
            or Counter(all_lines) != Counter(
                members[CAL+"thermistor_calib_data.csv"].decode("ascii").splitlines())):
        raise ValueError("source calibration aliases/group inventory differs")
    data = {}
    last = -1
    for k in GROUPS:
        rows = []
        for line in lines[k]:
            t, values = line.split(" -> ")
            target, pwm, ref, adc = map(float, values.split())
            stamp = timestamp_ms(t)
            if (not all(math.isfinite(v) for v in (target, pwm, ref, adc))
                    or not 0 <= pwm <= 255 or not 0 < adc < 1023 or int(adc) != adc
                    or not TEMPERATURE_REF[0] <= ref <= TEMPERATURE_REF[1]
                    or ref*2 != int(ref*2) or stamp <= last):
                raise ValueError("invalid or overlapping calibration observation")
            rows.append((stamp, target, pwm, ref, adc))
            last = stamp
        data[k] = np.asarray(rows, dtype=float)
    return data


def basis(adc, divider):
    if divider not in (1000, 10000) or np.any((adc <= 0) | (adc >= 1023)):
        raise ValueError("unreviewed divider or singular ADC")
    r = divider*adc/(1023-adc)
    log = np.log(r)
    return np.column_stack((np.ones(len(adc)), log, log**3))


def predict(x, coefficients):
    inv = x @ coefficients
    if np.any(~np.isfinite(inv) | (inv <= 0)):
        raise ValueError("nonphysical reciprocal Kelvin")
    return 1/inv-273.15


def scalar(adc, divider, coefficients):
    # Independent direct source order, no vectorized matrix multiplication.
    r = divider/(1023/adc-1)
    y = math.log(r)
    a, b, c = coefficients
    return 1/(a+b*y+c*y**3)-273.15


def stats(ref, pred, mask):
    x = (pred-ref)[mask]
    if not len(x):
        return dict(count=0, bias_C=None, rmse_C=None, max_abs_C=None)
    return dict(count=len(x), bias_C=float(np.mean(x)), rmse_C=float(np.sqrt(np.mean(x*x))),
                max_abs_C=float(np.max(np.abs(x))))


def near_setpoint(rows):
    # Descriptive stratum, not a predictor/training filter or guarantee of equilibrium.
    # Entire trailing five observed rows within 0.5 C of their same recorded setpoint.
    out = np.zeros(len(rows), dtype=bool)
    for k in range(4, len(rows)):
        w = rows[k-4:k+1]
        out[k] = bool(np.all(w[:, 1] == w[0, 1])
                      and np.all(np.abs(w[:, 3]-w[:, 1]) <= .5)
                      and np.ptp(w[:, 4]) <= 3)
    return out


def assess(data):
    results = []
    for hold, rows in data.items():
        train_keys = [k for k in GROUPS if k != hold]
        train = [data[k] for k in train_keys]
        x = np.vstack([basis(a[:, 4], 10000)/math.sqrt(len(a)) for a in train])
        y = np.concatenate([1/(a[:, 3]+273.15)/math.sqrt(len(a)) for a in train])
        # Group-equal weighting, three coefficients, all training records only.
        scale = np.linalg.norm(x, axis=0)
        fit, _, rank, singular = np.linalg.lstsq(x/scale, y, rcond=None)
        coef = fit/scale
        if rank != 3 or not np.isfinite(coef).all():
            raise ValueError("rank-deficient calibration training")
        lo = min(float(a[:, 4].min()) for a in train)
        hi = max(float(a[:, 4].max()) for a in train)
        adc, ref = rows[:, 4], rows[:, 3]
        inside = (adc >= lo) & (adc <= hi)
        stable = near_setpoint(rows)
        all_mask = np.ones(len(rows), dtype=bool)
        curves = []
        for name, div, c in (("author_10k", 10000, AUTHOR),
                             ("hypothetical_1k_same_coefficients", 1000, AUTHOR),
                             ("train_only_10k", 10000, coef)):
            xx = basis(adc, div)
            pred = predict(xx, c)
            compare = np.array([scalar(v, div, c) for v in adc])
            parity = float(np.max(np.abs(pred-compare)))
            if parity > 1e-10:
                raise ValueError("independent scalar conversion differs")
            # Derivative monotonicity witness on the whole held observed ADC interval.
            z = np.log(div*np.array([adc.min(), adc.max()])/(1023-np.array([adc.min(), adc.max()])))
            d = c[1]+3*c[2]*z*z
            curves.append(dict(name=name, divider_ohm=div, coefficients=c.tolist(),
                               scalar_parity_max_C=parity, decreasing_temperature=bool(min(d)>0),
                               all_rows=stats(ref, pred, all_mask),
                               train_adc_range=stats(ref, pred, inside),
                               outside_train_adc_range=stats(ref, pred, ~inside),
                               near_setpoint_rows=stats(ref, pred, stable)))
        results.append(dict(held_record=hold, rows=len(rows),
                            actual_setpoint_counts={str(k):v for k,v in
                                                    Counter(rows[:, 1].tolist()).items()},
                            training_records=train_keys, train_adc_range=[lo, hi],
                            held_adc_range=[float(adc.min()), float(adc.max())],
                            training_rank=int(rank),
                            scaled_condition=float(singular[0]/singular[-1]),
                            curves=curves))
    return results


def replay(source):
    data = groups(verify_source(source))
    return dict(doi=old.DOI, dataset_doi=old.DATASET, archive_sha256=old.ARCHIVE_SHA,
                source_files=FILES, documented_divider_ohm=10000,
                hypothetical_negative_divider_ohm=1000,
                runner_sha256=sha(Path(__file__).read_bytes()),
                runtime_pins=PINS, unique_calibration_rows=3067,
                alias_temperature_data_is_setpoint30=True, combined_is_exact_union=True,
                calibration_independent_of_author_fit_verified=False,
                source_reference_calibration_verified=False, same_sensor_as_fault_verified=False,
                fault_acquisition_records=9, fault_labels=9,
                held_fault_class_unseen_in_training=9, classifier_trained=False,
                native_replayed=False, independent_hardware=False,
                original_numerical_acceptance=False, groups=assess(data))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args(argv)
    path = atom.checked_output(a.output, ROOT, a.verify_only)
    with atom.output_directory(path) as fd:
        raw = (json.dumps(replay(a.source), sort_keys=True, indent=2, allow_nan=False)
               + "\n").encode()
        atom.checked_output(path, ROOT, a.verify_only)
        atom.same_parent(path, fd)
        if a.verify_only:
            f = os.open(path.name, os.O_NOFOLLOW | os.O_NONBLOCK | os.O_RDONLY, dir_fd=fd)
            with os.fdopen(f, "rb") as stream:
                info = os.fstat(stream.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_size != len(raw)
                        or stream.read(len(raw)+1) != raw):
                    raise ValueError("exact existing result differs")
            return
        name = ".bacha-calibration-stage-" + secrets.token_hex(16)
        stage = os.open(name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW,
                        0o600, dir_fd=fd)
        try:
            atom.write_stage(stage, raw)
            atom.checked_output(path, ROOT, False)
            atom.same_parent(path, fd)
            os.link(name, path.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(name, dir_fd=fd)


if __name__ == "__main__":
    main()
