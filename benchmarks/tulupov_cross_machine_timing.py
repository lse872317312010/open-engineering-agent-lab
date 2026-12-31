"""Tulupov v2 exact source cross-machine and timing comparison; no author execution."""

import argparse
import hashlib
import io
import json
import math
import os
import secrets
import stat
import zipfile
from collections import defaultdict
from pathlib import Path

import numpy as np

from benchmarks import tulupov_author_data as old
from benchmarks.qu_source_feedforward import _same_parent, output_directory

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/tulupov_author_data.py": (
        "538a858d99bd1f7a8f9e3e392f852e5bb84b8f67c6e147c9aab4fb17fae35d1a"
    ),
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
}
ASSETS = {
    "package.zip": (
        1024581,
        "9c6a3bdcac7ef06750460ba7d4d5d96e87308495091452b60d229677370dce6a",
        "e5028050ddb2392a7f8812b40708d02c",
    ),
    "preprint.pdf": (
        4204627,
        "3da2436992e843bf18b07a54de4afca1855931d309edc89ab44814c9de5353b4",
        "ff4736154749d15e4712718fb0d79c1d",
    ),
}
PREFIX = "control_oriented_torque_model_for_IPMSM_drives-2.0.0/"
COMMIT = "59e53edd4c3102828595c097e12d7b1a581f3346"
Q = np.array(
    [0, 14, 43, 71, 100, 129, 157, 186, 214, 243, 271, 300, 329, 357, 386, 414, 443, 471, 500]
)
D = np.array(
    [
        0,
        -14,
        -29,
        -43,
        -57,
        -71,
        -86,
        -100,
        -114,
        -129,
        -143,
        -157,
        -171,
        -186,
        -200,
        -214,
        -229,
        -243,
        -257,
        -271,
        -286,
        -300,
    ]
)
TABLE5 = {
    "Gen1.1": [329, 54, 0.999790, 1.415, 0.386, 1.120, 3.258],
    "Gen2": [341, 54, 0.999831, 1.320, 0.344, 1.031, 3.447],
    "e2": [342, 54, 0.999320, 2.633, 0.691, 2.155, 5.832],
    "e10": [341, 54, 0.999593, 3.036, 0.537, 2.425, 7.066],
    "MathWorks": [716, 201, 0.999303, 1.977, 0.696, 1.505, 5.475],
}
TABLE6 = [
    [383, 0.999795, 1.345, 1.084, 4.076],
    [50, 0.999658, 1.425, 1.078, 3.585],
    [29, 0.999599, 1.528, 1.124, 3.585],
    [29, 0.999626, 1.475, 1.137, 3.279],
    [29, 0.999579, 1.562, 1.329, 2.823],
]
TABLE8 = {
    "CONSTANT_DQ": [0.369, 0.9977, 0.66],
    "COTM": [0.557, 0.9994, 1.0],
    "POLYNOMIAL_2": [0.674, 0.9996, 1.21],
    "POLYNOMIAL_3": [0.748, 0.9989, 1.34],
    "LUT_DQ": [2.575, 0.9993, 4.62],
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def assets(root):
    for name, pin in PINS.items():
        if sha((ROOT / name).read_bytes()) != pin:
            raise ValueError("dependency pin differs")
    for module, pin in old.PINS.items():
        p = ROOT / "src/oeal" / (module.__name__.split(".")[-1] + ".py")
        if Path(module.__file__).resolve() != p or sha(p.read_bytes()) != pin:
            raise ValueError("native pin differs")
    root = Path(root).absolute()
    if root.resolve() != root or not root.is_dir():
        raise ValueError("canonical source root required")
    out = {}
    for name, (size, pin, md5) in ASSETS.items():
        p = root / name
        if p.resolve() != p or not p.is_file() or p.stat().st_size != size:
            raise ValueError("source identity differs")
        raw = p.read_bytes()
        if sha(raw) != pin or hashlib.md5(raw).hexdigest() != md5:
            raise ValueError("source digest differs")
        out[name] = raw
    return out


def source_manifest(blobs):
    with zipfile.ZipFile(io.BytesIO(blobs["package.zip"])) as z:
        info = z.infolist()
        if z.comment.decode() != COMMIT or len(info) != 39 or len({x.filename for x in info}) != 39:
            raise ValueError("release manifest differs")
        items, files = {}, {}
        for x in info:
            if x.is_dir():
                continue
            name = x.filename
            if not name.startswith(PREFIX) or ".." in Path(name).parts or x.file_size > 1000000:
                raise ValueError("unsafe archive member")
            relative = name[len(PREFIX) :]
            data = z.read(x)
            items[relative] = {
                "bytes": len(data),
                "sha256": sha(data),
                "git_blob_sha1": old.blob_sha(data),
            }
            if relative.endswith(".xlsx") or relative in old.SOURCES:
                files[relative] = data
        for name, identity in old.SOURCES.items():
            d = items[name]
            if (d["bytes"], d["sha256"], d["git_blob_sha1"]) != identity:
                raise ValueError("prior exact tag identity differs")
        return items, files


def sheet(files, name, sheet_name, rows, cols):
    from openpyxl import load_workbook

    w = load_workbook(io.BytesIO(files["data/" + name]), read_only=True, data_only=True)
    try:
        if w.sheetnames != [sheet_name]:
            raise ValueError("worksheet differs")
        v = list(w[sheet_name].values)
        if len(v) != rows + 1 or len(v[0]) != cols:
            raise ValueError("worksheet dimensions differ")
        return [dict(zip(v[0], a, strict=True)) for a in v[1:]]
    finally:
        w.close()


def finite(value):
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def coords(row):
    radius = finite(row["RMSCurrent"])
    phase = finite(row["PhaseAdvance"])
    if radius is None or phase is None:
        raise ValueError("source current coordinate differs")
    return -radius * math.sin(math.radians(phase)), radius * math.cos(math.radians(phase))


def regular(rows):
    grouped = defaultdict(list)
    rejected = defaultdict(int)
    for row in rows:
        d, q = coords(row)
        t = finite(row["ShaftTorque"])
        if t is None:
            rejected["nonfinite"] += 1
            continue
        dn = D[np.argmin(abs(D - d))]
        qn = Q[np.argmin(abs(Q - q))]
        if abs(d - dn) > 8 or abs(q - qn) > 8:
            rejected["snap_outside_8A"] += 1
        elif qn == 0:
            rejected["zero_q_group"] += 1
        else:
            grouped[qn, dn].append(t)
    points = np.asarray(
        [(d, q, math.fsum(v) / len(v), 0.0) for (q, d), v in sorted(grouped.items())]
    )
    return points, dict(rejected), sum(len(v) - 1 for v in grouped.values())


def reg_split(points):
    rng = np.random.default_rng(42)
    test = []
    for q in sorted(set(points[:, 1])):
        idx = np.flatnonzero(points[:, 1] == q)
        if len(idx) >= 4:
            test.extend(rng.choice(idx, size=max(1, round(len(idx) * 0.15)), replace=False))
    mask = np.ones(len(points), dtype=bool)
    mask[test] = False
    return points[mask], points[~mask]


def fit(points):
    groups = []
    for q in sorted(set(points[:, 1])):
        z = points[points[:, 1] == q]
        if len(z) < 2:
            continue
        d = z[:, 0]
        t = z[:, 2] / 6
        dc = d - d.mean()
        if dc @ dc <= 0:
            raise ValueError("degenerate q slice")
        k = dc @ (t - t.mean()) / (dc @ dc)
        groups.append((q, k, t.mean() - k * d.mean()))
    z = np.array(groups)
    scale = max(abs(z[:, 0]))
    q = z[:, 0] / scale

    def solve(matrix, y):
        u, r = np.linalg.qr(matrix, mode="reduced")
        return np.linalg.solve(r, u.T @ y)

    co = np.r_[
        solve(np.column_stack([q**4, q**2, q]), z[:, 1]) / [scale**4, scale**2, scale],
        solve(np.column_stack([q**2, q]), z[:, 2]) / [scale**2, scale],
    ]
    return co, len(groups)


def metrics(points, pred):
    y = points[:, 2]
    e = pred - y
    rmse = math.sqrt(float(np.mean(e**2)))
    return {
        "n": len(y),
        "r2": 1 - float(e @ e) / float(np.sum((y - y.mean()) ** 2)),
        "rmse_Nm": rmse,
        "nrmse_span_percent": 100 * rmse / float(np.ptp(y)),
        "mae_Nm": float(np.mean(abs(e))),
        "max_Nm": float(max(abs(e))),
        "mean_prediction_minus_reference_Nm": float(e.mean()),
    }


def evaluate(points, coef, source):
    model, _ = old.build_model(coef, source)
    prediction = old.offline_prediction(points, coef)
    # Static arithmetic on exact external records, no reuse of old fixed motor hull.
    p = 0.0
    for (d, q, _, _), target in zip(points, prediction, strict=True):
        actual = model.step({"id_a": float(d), "iq_a": float(q)})["outputs"]["torque_over_one_nm"]
        p = max(p, abs(float(actual) - target))
    if p > 1e-9:
        raise ValueError("native static arithmetic differs")
    return metrics(points, prediction), p


def mathworks(rows):
    points = []
    for r in rows:
        d, q, t = [finite(r[k]) for k in ("I_d", "I_q", "Trq_msr")]
        if None not in (d, q, t) and d <= 0 and q >= 0 and abs(t) >= 1:
            points.append((d, q, t, 0.0))
    p = np.array(points)
    db = np.round(p[:, 0] / 5) * 5
    qb = np.round(p[:, 1] / 40) * 40
    valid = (abs(p[:, 0] - db) <= 5) & (abs(p[:, 1] - qb) <= 20)
    p, db, qb = p[valid], db[valid], qb[valid]
    keep = np.zeros(len(p), bool)
    for q in set(qb):
        m = qb == q
        if m.sum() >= 10 and len(set(db[m])) >= 5:
            keep |= m
    p, db, qb = p[keep], db[keep], qb[keep]
    test = np.random.default_rng(42).random(len(p)) < 0.2
    tr = defaultdict(list)
    for d, q, t in zip(db[~test], qb[~test], p[~test, 2], strict=True):
        tr[q, d].append(t)
    grid = np.array([(d, q, math.fsum(v) / len(v), 0.0) for (q, d), v in sorted(tr.items())])
    return grid, p[~test], p[test]


def timing(rows):
    x = np.array([r["Количество вызовов"] for r in rows], float)
    if not np.array_equal(x, np.arange(100, 1001, 100)):
        raise ValueError("timing schedule differs")
    out = {}
    for name in TABLE8:
        y = np.array([r["TRQ_MODEL_" + name] for r in rows], float)
        xc = x - x.mean()
        slope = float(xc @ (y - y.mean()) / (xc @ xc))
        intercept = float(y.mean() - slope * x.mean())
        r2 = 1 - float(np.sum((y - intercept - slope * x) ** 2)) / float(
            np.sum((y - y.mean()) ** 2)
        )
        ref = float(np.polyfit(x, y, 1)[0])
        if abs(ref - slope) > 1e-12:
            raise ValueError("independent slope mismatch")
        increments = np.diff(y) / np.diff(x)
        out[name] = {
            "slope_us": slope,
            "intercept_us": intercept,
            "r2": r2,
            "adjacent_increment_us_range": [float(min(increments)), float(max(increments))],
            "cycles_at_240MHz": slope * 240,
            "wrong_total_over_last_call_us": float(y[-1] / x[-1]),
            "independent_slope_error_us": abs(ref - slope),
        }
    for name, r in out.items():
        r["ratio"] = r["slope_us"] / out["COTM"]["slope_us"]
        r["printed"] = TABLE8[name]
        r["rounded_match"] = [
            round(r[k], digits) == target
            for k, digits, target in zip(
                ("slope_us", "r2", "ratio"), (3, 4, 2), TABLE8[name], strict=True
            )
        ]
    return out


def report(root):
    blobs = assets(root)
    manifest, files = source_manifest(blobs)
    source = files["src/cotm.py"]
    results = {}
    total = 0
    parity = 0.0
    for name, path in (
        ("Gen1.1", "test_Gen1.1.xlsx"),
        ("Gen2", "test-Gen2.xlsx"),
        ("e2", "test_e2.xlsx"),
        ("e10", "test_e10.xlsx"),
    ):
        allp, rejected, duplicates = regular(sheet(files, path, "Magnetic", 418, 19))
        train, test = reg_split(allp)
        coef, slices = fit(train)
        m, p = evaluate(test, coef, source)
        total += len(test)
        parity = max(parity, p)
        results[name] = {
            "train": len(train),
            "test": m,
            "rejected": rejected,
            "all_retained_torque_span_Nm": float(np.ptp(allp[:, 2])),
            "merged_duplicate_rows": duplicates,
            "q_slices": slices,
            "printed": TABLE5[name],
        }
        if name == "Gen1.1":
            gen = allp
    rows = sheet(files, "MathWorks_dataset.xlsx", "Sheet1", 962, 5)
    grid, train, test = mathworks(rows)
    coef, slices = fit(grid)
    m, p = evaluate(test, coef, source)
    total += len(test)
    parity = max(parity, p)
    results["MathWorks"] = {
        "train": len(train),
        "train_binned_grid": len(grid),
        "test": m,
        "all_retained_torque_span_Nm": float(np.ptp(np.r_[train[:, 2], test[:, 2]])),
        "raw_workbook_torque_span_Nm": float(np.ptp([r["Trq_msr"] for r in rows])),
        "q_slices": slices,
        "filtered_rows": 962 - len(train) - len(test),
        "printed": TABLE5["MathWorks"],
    }
    for r in results.values():
        m = r["test"]
        values = [
            r["train"],
            m["n"],
            m["r2"],
            m["rmse_Nm"],
            m["nrmse_span_percent"],
            m["mae_Nm"],
            m["max_Nm"],
        ]
        r["rounded_match"] = [
            round(v, d) == t
            for v, d, t in zip(values, (0, 0, 6, 3, 3, 3, 3), r["printed"], strict=True)
        ]
        r["nrmse_full_retained_span_percent"] = (
            100 * m["rmse_Nm"] / r["all_retained_torque_span_Nm"]
        )
        r["full_span_rounds_to_print"] = (
            round(r["nrmse_full_retained_span_percent"], 3) == r["printed"][4]
        )
        if "raw_workbook_torque_span_Nm" in r:
            r["nrmse_full_raw_workbook_span_percent"] = (
                100 * m["rmse_Nm"] / r["raw_workbook_torque_span_Nm"]
            )
    coef, _ = fit(gen)
    independent = sheet(files, "test2_Gen1.1.xlsx", "Magnetic", 110, 20)
    groups = defaultdict(dict)
    rejected = defaultdict(int)
    for row in independent:
        speed = int(row["ShaftSpeed"])
        d, q = coords(row)
        t = finite(row["ShaftTorque"])
        if t is None:
            rejected[str(speed)] += 1
            continue
        key = (round(float(row["RMSCurrent"]), 6), round(float(row["PhaseAdvance"]), 6))
        if speed in groups[key]:
            raise ValueError("duplicate speed/current point")
        groups[key][speed] = (d, q, t, float(speed))
    speeds = (1000, 3000, 6000)
    common = [k for k, v in groups.items() if set(v) == set(speeds)]
    off = np.array([v[1000] for v in groups.values() if 1000 in v])
    matched = [np.array([groups[k][s] for k in common]) for s in speeds]
    if len(gen) != 383 or len(off) != 50 or len(common) != 29 or dict(rejected) != {"6000": 1}:
        raise ValueError("source split differs")
    t6 = []
    for label, points, printed in zip(
        ("regular", "offgrid", "matched1000", "matched3000", "matched6000"),
        [gen, off, *matched],
        TABLE6,
        strict=True,
    ):
        m, p = evaluate(points, coef, source)
        total += len(points)
        parity = max(parity, p)
        values = [m[k] for k in ("n", "r2", "rmse_Nm", "mae_Nm", "max_Nm")]
        t6.append(
            {
                "label": label,
                "result": m,
                "printed": printed,
                "rounded_match": [
                    round(v, d) == t
                    for v, d, t in zip(values, (0, 6, 3, 3, 3), printed, strict=True)
                ],
            }
        )
    change = {}
    for s, z in zip(speeds[1:], matched[1:], strict=True):
        if not np.array_equal(z[:, :2], matched[0][:, :2]):
            raise ValueError("exact matched currents differ")
        delta = z[:, 2] - matched[0][:, 2]
        change[str(s)] = {
            "mean_MC_change_Nm": float(delta.mean()),
            "max_abs_MC_change_Nm": float(max(abs(delta))),
        }
    wrong = off.copy()
    wrong[:, :2] *= math.sqrt(2)
    negative = metrics(off, old.offline_prediction(wrong, coef))
    return {
        "schema": "oeal.tulupov.cross-machine-timing/1",
        "doi": "10.5281/zenodo.22767461",
        "data_doi": "10.5281/zenodo.21826940",
        "runner_sha256": sha(Path(__file__).read_bytes()),
        "dependency_sha256": PINS,
        "native_sha256": {m.__name__: p for m, p in old.PINS.items()},
        "source": {"archive_commit_comment": COMMIT, "assets": ASSETS, "member_manifest": manifest},
        "table5": results,
        "table6": t6,
        "table6_rejected": dict(rejected),
        "table6_speed_change": change,
        "wrong_sqrt2_current_offgrid": negative,
        "table8": timing(sheet(files, "models_time_comparison.xlsx", "Comparison", 10, 6)),
        "native_static_arithmetic_count": total,
        "native_max_parity_Nm": parity,
        "native_count_includes_repeated_matched_1000rpm_and_in_sample_regular": True,
        "table5_fit_count": 5,
        "table6_fit_count": 1,
        "source_timing_distinct_call_counts_per_model": 10,
        "scope": "Exact author simulation/processed reference datasets and timing totals. "
        "Machine-specific fits only on declared training records; fixed Gen1.1 coefficients "
        "for independent off-grid/speed groups. No original notebook, third-party code, "
        "old source experiments, hardware run, model hull admission or dynamics. "
        "Timing slope includes incremental call/loop overhead, not WCET.",
    }


def publish(root, out, verify_only=False):
    root = Path(root).absolute()
    with output_directory(out) as (p, fd):
        if p.is_relative_to(root):
            raise ValueError("output outside source root")
        try:
            existing = os.stat(p.name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            existing = None
        if verify_only:
            if existing is None or not stat.S_ISREG(existing.st_mode) or existing.st_size > 1048576:
                raise ValueError("verify-only requires bounded existing result")
        elif existing is not None:
            raise FileExistsError("output exists")
        raw = (json.dumps(report(root), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        _same_parent(p, fd)
        if verify_only:
            rfd = os.open(p.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(rfd, "rb") as stream:
                st = os.fstat(stream.fileno())
                if (
                    not stat.S_ISREG(st.st_mode)
                    or st.st_size != len(raw)
                    or (st.st_ino, st.st_dev) != (existing.st_ino, existing.st_dev)
                    or stream.read(len(raw) + 1) != raw
                ):
                    raise ValueError("replay differs")
            _same_parent(p, fd)
            return
        tmp = ".tulupov-stage-" + secrets.token_hex(16)
        stage = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            with os.fdopen(stage, "wb") as stream:
                if stream.write(raw) != len(raw):
                    raise OSError("short write")
                stream.flush()
                os.fsync(stream.fileno())
            _same_parent(p, fd)
            os.link(tmp, p.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(tmp, dir_fd=fd)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.source_root, a.out, a.verify_only)


if __name__ == "__main__":
    main()
