"""Independent read-only check of both downloadable Track E archives.

Run: python OEAL-E-Audit.py [directory containing both original ZIPs]
Python 3.11+ standard library. Nothing is extracted, imported or executed from either ZIP.
Verifies bytes, original sample grids, matched comparisons and selected statistics.
The test checks implementation consistency only. It cannot validate paper hypotheses.
"""

import argparse
import csv
import hashlib
import io
import json
import math
import struct
import zipfile
from collections import Counter
from pathlib import Path

PIN = "1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f"
N_CASES = {"zhang": 12, "liu": 9, "wang": 9, "kahsay": 15}
SHA = {
    "OEAL-E-Closed": "dc7b3e107eebbf141ee7cbcf3e7ad98b90d7d24d898274dab53e8daddee67bc7",
    "OEAL-E-Crosschecks": "d191aa50af85ce493f841635bb9c9b8fb48f27862913f56c176f4a855c812527",
}


def require(ok, message):
    if not ok:
        raise ValueError(str(message))


def same(a, b):
    if a is None or b is None:
        require(a is b, (a, b))
    else:
        require(math.isclose(a, b, rel_tol=2e-12, abs_tol=2e-12), (a, b))


def digest(b):
    return hashlib.sha256(b).hexdigest()


def checked(folder, stem):
    path = folder / (stem + ".zip")
    with path.open("rb") as f:
        require(hashlib.file_digest(f, "sha256").hexdigest() == SHA[stem], path)
    return zipfile.ZipFile(path)


def inventory(z, prefix):
    rows = z.read(prefix + "SHA256SUMS").decode().splitlines()
    names = {prefix + "SHA256SUMS"}
    for line in rows:
        sha, rel = line.split("  ", 1)
        key = prefix + rel
        require(key not in names, key)
        names.add(key)
        with z.open(key) as stream:
            require(hashlib.file_digest(stream, "sha256").hexdigest() == sha, key)
    require(sorted(names) == sorted(z.namelist()), prefix)
    return len(rows)


def load_csv(raw, spec):
    reader = csv.reader(io.StringIO(raw.decode()))
    cols = next(reader)
    require(len(cols) == len(set(cols)) and cols[0] == "time_s", spec["path"])
    values = [tuple(map(float, row)) for row in reader]
    require(len(values) == spec["rows"], spec["path"])
    for i, row in enumerate(values):
        require(len(row) == len(cols) and all(map(math.isfinite, row)), i)
        same(row[0], spec["first_s"] + i * spec["period_s"])
    same(values[-1][0], spec["last_s"])
    return dict(zip(cols, zip(*values, strict=True), strict=True))


def kahsay_inner(raw, outer):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(z.namelist() == ["samples.npy"], "Kahsay inner array")
        body = z.read("samples.npy")
    head = struct.unpack_from("<H", body, 8)[0] + 10
    require(
        body.startswith(b"\x93NUMPY\x01\x00")
        and b"'descr': '<f8'" in body[:head]
        and b"'fortran_order': False" in body[:head]
        and b"'shape': (60001, 21)" in body[:head],
        "unexpected npy schema",
    )
    require(len(body) == head + 60001 * 21 * 8, "inner length")
    count = [0, 0]
    outer_rows = iter(zip(*list(outer.values())[:21], strict=True))
    for i, row in enumerate(struct.iter_unpack("<21d", memoryview(body)[head:])):
        same(row[0], i * 0.00005)
        if i % 10 == 0:
            require(row == next(outer_rows), ("Kahsay clock disagreement", i))
        if i < 60000:
            for k in range(2):
                require(row[17 + k] in (0.0, 1.0), ("Kahsay invalid flag", i))
                count[k] += int(row[17 + k])
    require(next(outer_rows, None) is None, "extra outer rows")
    return count


def rms(values):
    return math.sqrt(math.fsum(x * x for x in values) / len(values))


def diff(x, y):
    return [a - b for a, b in zip(x, y, strict=True)]


def settle(errors, level):
    last = max((i for i, value in enumerate(errors) if value > level), default=-1)
    return None if last == len(errors) - 1 else (last + 1) * 0.00005


def observed(name, key, runs, streams, limits, endpoints):
    out = streams[0]
    metrics = runs[key]["metrics"]
    results = {}
    flags = limits
    if name == "zhang":
        (target,) = set(out["reference_rad_s"])
        error = [
            max(abs(m - target), abs(load - target))
            for m, load in zip(out["motor_speed_rad_s"], out["load_speed_rad_s"], strict=True)
        ]
        require(
            all(a == -b for a, b in zip(out["paper_tl_nm"], out["load_nm"], strict=True)),
            "load sign",
        )
        results.update(
            both_initial_return_s=settle(error[:6001], 0.05 * target),
            both_load_return_s=settle(error[6000:], 0.05 * target),
            last_50ms_max_abs_rad_s=max(error[-1001:]),
            final_load_rad_s=out["load_speed_rad_s"][-1],
        )
        flags = [sum(out[s][:-1]) for s in ("current_limited", "voltage_limited")]
    elif name == "liu":
        endpoint = endpoints[key]["endpoint"]
        same(endpoint["time_s"], 0.35)
        error = diff(out["ref_rad"], out["angle_rad"]) + [0.08 - endpoint["angle_rad"]]
        degrees = [math.degrees(e) for e in error]
        results.update(
            peak_abs_tracking_deg=max(map(abs, degrees)),
            final_error_deg=degrees[-1],
            tail_max_abs_error_deg=max(map(abs, degrees[-401:])),
            rms_error_deg=rms(degrees),
        )
        flags = [sum(out[s]) for s in ("current_limited", "voltage_limited")]
    elif name == "wang":
        inside = streams[1]
        results.update(
            rms_ref_speed_error_rad_s=rms(diff(out["ref_rad_s"], out["motor_actual_rad_s"])),
            rms_true_e_rad=rms(
                diff(inside["motor_angle_rad"], [81 * x for x in inside["load_angle_rad"]])
            ),
            inner_ticks=len(inside["time_s"]),
            outer_ticks=len(out["time_s"]),
        )
        flags = [sum(inside[s]) for s in ("current_limited", "voltage_limited")]
    else:
        for metric, a, b in (
            ("last_200ms_load_speed_mae_rad_s", "load_speed_rad_s", "reference_rad_s"),
            ("last_200ms_shaft_mae_nm", "shaft_nm", "est_shaft_nm"),
        ):
            results[metric] = math.fsum(map(abs, diff(out[a][-401:], out[b][-401:]))) / 401
        results.update(
            load_speed_final_rad_s=out["load_speed_rad_s"][-1],
            final_est_shaft_nm=out["est_shaft_nm"][-1],
        )
    results.update(current_limited_ticks=flags[0], voltage_limited_ticks=flags[1])
    for metric, value in results.items():
        same(value, metrics[metric])
    return results


def primary(z, prefix, paper):
    name, runs = paper["name"], paper["runs"]
    require(len(runs) == N_CASES[name], name)
    endpoints = (
        json.loads(z.read(prefix + paper["inputs_and_evidence"]))["runs"] if name == "liu" else {}
    )
    values = {}
    paired_inputs = {}
    for key, rec in runs.items():
        streams, counts = [], None
        for item in rec["raw"]:
            data = z.read(prefix + item["path"])
            require(digest(data) == item["sha256"], item["path"])
            if item["path"].endswith(".csv"):
                streams.append(load_csv(data, item))
            else:
                counts = kahsay_inner(data, streams[0])
        values[key] = observed(name, key, runs, streams, counts, endpoints)
        cols = {
            "zhang": ["reference_rad_s"],
            "liu": ["ref_rad", "ref_rad_s", "ref_rad_s2"],
            "wang": ["command_rad_s", "ref_rad_s"],
            "kahsay": ["reference_rad_s"],
        }[name]
        paired_inputs[key] = [streams[0][col] for col in ["time_s", *cols]] + [
            streams[-1]["load_nm"]
        ]
        if name == "wang" and key == "pi_100":
            pi = diff(streams[0]["ref_rad_s"], streams[0]["motor_actual_rad_s"])
    for key, rec in runs.items():
        peer = rec["comparator"]
        require(
            peer != key and runs[peer]["common_inputs_sha256"] == rec["common_inputs_sha256"], key
        )
        for a, b in zip(paired_inputs[key], paired_inputs[peer], strict=True):
            n = min(len(a), len(b))
            require(a[:n] == b[:n], (name, key, peer, n))
        cmp = rec["comparison"]
        require(cmp["reference"] == peer, key)
        if not cmp["full_horizon"]:
            require(key == "fig6_100" and peer == "pi_100", key)
            same(rms(pi[:45]), cmp["comparator"]["rms_ref_speed_error_rad_s"])
        else:
            for side, alias in (("selected", key), ("comparator", peer)):
                for metric in values[alias].keys() & cmp[side].keys():
                    same(values[alias][metric], cmp[side][metric])
    outcomes = Counter(r["limit_outcome"] for r in runs.values())
    require(outcomes == paper["counts"], name)
    return {"counts": outcomes, "read_back": values}


def audit(folder):
    info = {"oeal": PIN, "scientific_acceptance": "not_evaluated", "checks": {}}
    for stem in SHA:
        prefix = stem + "/"
        with checked(folder, stem) as z:
            n = inventory(z, prefix)
            index = "reports/results.json" if stem.endswith("Closed") else "results.json"
            doc = json.loads(z.read(prefix + index))
            require(doc["main"] == PIN and len(doc["papers"]) == 4, stem)
            info[stem] = {"checked_files": n, "csv_rows": doc["csv_rows"]}
            for doi, p in doc["papers"].items():
                require(
                    doi == p["doi"]
                    and not p["author_reproduction"]
                    and not p["hardware_experiment"]
                    and p["scientific_acceptance"] == "not_evaluated",
                    doi,
                )
                if stem.endswith("Closed"):
                    info["checks"][doi] = primary(z, prefix, p)
                else:
                    require(doi in info["checks"], doi)
                    require(digest(z.read(prefix + p["summary"])) == p["summary_sha256"], doi)
                    if p["name"] == "liu":
                        t4 = p["measures"]["comparisons"]["t4_modified"]
                        same(t4["secant_load_settling_s"], 0.468085)
                        same(t4["secant_full_settling_s"], 2.06799)
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", default=Path(__file__).resolve().parent)
    print(json.dumps(audit(parser.parse_args().directory), allow_nan=False, indent=2))
