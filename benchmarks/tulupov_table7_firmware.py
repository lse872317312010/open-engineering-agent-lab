"""Independent source Table 7 and Fig. 15 numerical checks; no author execution."""

import argparse
import csv
import hashlib
import io
import json
import os
import secrets
import stat
import zipfile
from decimal import Decimal
from pathlib import Path

import numpy as np

from benchmarks import jakobeit_stratified as atom
from benchmarks import tulupov_author_data as old
from benchmarks import tulupov_cross_machine_timing as prior

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/tulupov_cross_machine_timing.py": (
        "a0a966b8097e1301d9d811f9e691580ad458fa873d9860241299ab4018dbcbad"
    ),
    "benchmarks/jakobeit_stratified.py": (
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43"
    ),
}
TABLE7 = {
    "constant_dq": ["2", "8", "13.36", "14.34", "11.68", "10.63", "19.96"],
    "quadratic": ["6", "24", "2.61", "3.29", "2.88", "2.55", "4.48"],
    "cubic": ["10", "40", "0.72", "1.22", "1.04", "0.81", "2.25"],
    "bilinear": ["396", "1584", "0.00", "1.89", "1.01", "0.80", "1.98"],
    "cotm": ["5", "20", "0.69", "1.15", "1.33", "0.98", "2.68"],
}
FIG15 = {"new": ["0.9999", "0.65", "0.55"], "old": ["0.9804", "9.09", "6.18"]}
FIELDS = (
    "values",
    "bytes",
    "calibration_rmse",
    "cross_rmse",
    "random_rmse",
    "random_mae",
    "random_maxae",
)
DATA = ("calibration_100rpm", "cross_speed_300rpm", "random_operating_points")
SOURCE_CODE = (
    "src/cotm.py",
    "src/model_comparison.py",
    "src/offline_models.py",
    "src/metrics.py",
    "src/validation.py",
    "reproduce_article.ipynb",
    "DATA_DICTIONARY.md",
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def comparison(actual, printed, integer=False):
    actual = float(actual)
    expected = Decimal(printed)
    delta = Decimal(0) if integer else Decimal(5).scaleb(expected.as_tuple().exponent - 1)
    lo, hi = expected - delta, expected + delta
    return dict(
        actual=actual,
        printed=printed,
        interval=[str(lo), str(hi)],
        compatible=lo <= Decimal(str(actual)) <= hi,
    )


def metrics(y, p):
    y, p = np.asarray(y), np.asarray(p)
    if len(y) != len(p) or len(y) < 2 or not np.isfinite([y, p]).all():
        raise ValueError("invalid metric support")
    e = p - y
    return dict(
        rmse=float(np.sqrt(np.mean(e * e))),
        mae=float(np.mean(abs(e))),
        maxae=float(np.max(abs(e))),
        r2=float(1 - (e @ e) / sum((y - y.mean()) ** 2)),
    )


def design(x, kind, mean=None, scale=None):
    d, q = x[:, 0], x[:, 1]
    if kind == "constant_dq":
        return np.column_stack([q, d * q])
    d, q = ((x[:, :2] - mean) / scale).T
    terms = [np.ones(len(d)), d, q, d * d, d * q, q * q]
    if kind == "cubic":
        terms += [d**3, d * d * q, d * q * q, q**3]
    return np.column_stack(terms)


def polynomial(train, cases, kind):
    mean, scale = train[:, :2].mean(0), train[:, :2].std(0)
    a = design(train, kind, mean, scale)
    # Column normalized QR, independently compared to SVD.
    norms = np.linalg.norm(a, axis=0)
    m = a / norms
    q, r = np.linalg.qr(m, mode="reduced")
    c = np.linalg.solve(r, q.T @ train[:, 2]) / norms
    other = np.linalg.lstsq(a, train[:, 2], rcond=None)[0]
    outputs = [design(x, kind, mean, scale) @ c for x in cases]
    error = max(
        float(np.max(abs(y - design(x, kind, mean, scale) @ other)))
        for x, y in zip(cases, outputs, strict=True)
    )
    return outputs, error


def lut(train, cases):
    # SciPy's documented Delaunay linear/nearest reconstruction is the source
    # specification, not execution of the author program.
    from scipy.interpolate import (
        LinearNDInterpolator,
        NearestNDInterpolator,
        RegularGridInterpolator,
    )
    from scipy.spatial import Delaunay

    d, q = np.unique(train[:, 0]), np.unique(train[:, 1])
    grid = np.full((len(d), len(q)), np.nan)
    for i, dx in enumerate(d):
        for j, qx in enumerate(q):
            v = train[(train[:, 0] == dx) & (train[:, 1] == qx), 2]
            if len(v):
                grid[i, j] = v.mean()
    xy = np.stack(np.meshgrid(d, q, indexing="ij"), axis=-1)
    m = np.isfinite(grid)
    points, values = xy[m], grid[m]
    missing = xy[~m]
    tri = Delaunay(points)
    simplex = tri.find_simplex(missing)
    linear = LinearNDInterpolator(points, values)(missing)
    nearest = NearestNDInterpolator(points, values)(missing)
    actual = np.where(np.isnan(linear), nearest, linear)
    reference = []
    tie_count = 0
    for v, s in zip(missing, simplex, strict=True):
        if s < 0:
            dist = np.sum((points - v) ** 2, axis=1)
            ii = np.flatnonzero(dist == dist.min())
            tie_count += int(len(ii) > 1)
            reference.append(values[ii[0]])
        else:
            tr = tri.transform[s]
            w = tr[:2] @ (v - tr[2])
            reference.append(np.r_[w, 1 - w.sum()] @ values[tri.simplices[s]])
    grid[~m] = actual
    # Source interpolation semantics independently compared with explicit bilinear weights.
    interp = RegularGridInterpolator((d, q), grid, bounds_error=False, fill_value=np.nan)
    outputs = []
    parity = 0.0
    for x in cases:
        z = x[:, :2]
        i = np.clip(np.searchsorted(d, z[:, 0], side="right") - 1, 0, len(d) - 2)
        j = np.clip(np.searchsorted(q, z[:, 1], side="right") - 1, 0, len(q) - 2)
        u = (z[:, 0] - d[i]) / (d[i + 1] - d[i])
        v = (z[:, 1] - q[j]) / (q[j + 1] - q[j])
        estimate = (
            (1 - u) * (1 - v) * grid[i, j]
            + u * (1 - v) * grid[i + 1, j]
            + (1 - u) * v * grid[i, j + 1]
            + u * v * grid[i + 1, j + 1]
        )
        parity = max(parity, float(np.max(abs(estimate - interp(z)))))
        outputs.append(estimate)
    return outputs, dict(
        shape=list(grid.shape),
        measured_nodes=int(m.sum()),
        reconstructed_nodes=int((~m).sum()),
        linear_nodes=int(np.isfinite(linear).sum()),
        nearest_nodes=int(np.isnan(linear).sum()),
        nearest_distance_ties=tie_count,
        reconstruction_reference_max_Nm=float(np.max(abs(actual - reference))),
        interpolation_reference_max_Nm=parity,
    )


def table7(files):
    raw = [old.load_csv(files["data/" + n + ".csv"])[0] for n in DATA]
    train = raw[0]
    lo, hi = train[:, :2].min(0), train[:, :2].max(0)
    cases = [a[((a[:, :2] >= lo) & (a[:, :2] <= hi)).all(1)] for a in raw]
    outputs, reference = {}, {}
    for k in ("constant_dq", "quadratic", "cubic"):
        outputs[k], reference[k] = polynomial(train, cases, k)
    outputs["bilinear"], reference["bilinear"] = lut(train, cases)
    coef, _ = old.fit(train)
    outputs["cotm"] = [old.offline_prediction(x, coef) for x in cases]
    counts = {
        "constant_dq": design(train, "constant_dq").shape[1],
        "quadratic": design(train, "quadratic", train[:, :2].mean(0), train[:, :2].std(0)).shape[1],
        "cubic": design(train, "cubic", train[:, :2].mean(0), train[:, :2].std(0)).shape[1],
        "bilinear": int(np.prod(reference["bilinear"]["shape"])),
        "cotm": len(coef),
    }
    evaluated = {}
    for k, outputs_k in outputs.items():
        met = [metrics(x[:, 2], y) for x, y in zip(cases, outputs_k, strict=True)]
        actual = [
            counts[k],
            4 * counts[k],
            met[0]["rmse"],
            met[1]["rmse"],
            met[2]["rmse"],
            met[2]["mae"],
            met[2]["maxae"],
        ]
        evaluated[k] = {
            f: comparison(v, p, i < 2)
            for i, (f, v, p) in enumerate(zip(FIELDS, actual, TABLE7[k], strict=True))
        }
    return dict(
        fields=evaluated,
        compatible=sum(c["compatible"] for z in evaluated.values() for c in z.values()),
        total=35,
        raw_counts=list(map(len, raw)),
        rectangular_counts=list(map(len, cases)),
        stricter_native_hull_rejections=[
            sum(not old.in_domain(*row[:2]) for row in x) for x in cases
        ],
        reference=reference,
        lut_axis_values_excluded_from_printed_memory=sum(reference["bilinear"]["shape"]),
        polynomial_standardizer_values_excluded_unless_folded=4,
        verdict="not_all_display_fields_compatible"
        if any(not c["compatible"] for z in evaluated.values() for c in z.values())
        else "all_display_fields_compatible",
        all_predictions_offline=True,
        native_deployed=False,
    )


def firmware(files):
    rows = {}
    for k in ("new", "old"):
        rr = list(csv.DictReader(io.StringIO(files[f"data/firmware_{k}.csv"].decode())))
        point = [(float(r["M_set_Nm"]), float(r["M_measured_Nm"])) for r in rr]
        if len(set(x[0] for x in point)) != len(point):
            raise ValueError("duplicate commanded torque")
        rows[k] = dict(point)
    common = sorted(rows["new"].keys() & rows["old"].keys())
    fields = {}
    for k in rows:
        met = metrics(common, [rows[k][x] for x in common])
        fields[k] = {
            n: comparison(met[n], p) for n, p in zip(("r2", "rmse", "mae"), FIG15[k], strict=True)
        }
    return dict(
        fields=fields,
        compatible=sum(c["compatible"] for z in fields.values() for c in z.values()),
        total=6,
        raw_counts={k: len(v) for k, v in rows.items()},
        common_count=len(common),
        excluded={k: len(v) - len(common) for k, v in rows.items()},
        verdict="all_display_fields_compatible"
        if all(c["compatible"] for z in fields.values() for c in z.values())
        else "not_all_display_fields_compatible",
        measured_torque_source_only=True,
        controller_replayed=False,
    )


def report(root):
    for name, pin in PINS.items():
        if sha((ROOT / name).read_bytes()) != pin:
            raise ValueError("reviewed dependency differs")
    blobs = prior.assets(root)
    manifest, files = prior.source_manifest(blobs)
    import scipy

    with zipfile.ZipFile(io.BytesIO(blobs["package.zip"])) as z:
        for n in ("data/firmware_new.csv", "data/firmware_old.csv"):
            files[n] = z.read(prior.PREFIX + n)
    return dict(
        doi="10.5281/zenodo.22767461",
        data_doi="10.5281/zenodo.21826940",
        source_commit=prior.COMMIT,
        source_assets=prior.ASSETS,
        source_manifest={
            n: manifest[n]
            for n in (
                *SOURCE_CODE,
                *("data/" + n + ".csv" for n in DATA),
                "data/firmware_new.csv",
                "data/firmware_old.csv",
            )
        },
        runner_sha256=sha(Path(__file__).read_bytes()),
        numpy_version=np.__version__,
        scipy_version=scipy.__version__,
        dependency_sha256={**PINS, **prior.PINS},
        table7=table7(files),
        fig15=firmware(files),
        scope=(
            "Table 7 offline static fit and Fig.15 source measurement summaries only; "
            "no new hardware or controller replay"
        ),
        original_full_paper_accepted=False,
        independent_hardware=False,
    )


def checked_output(path, root, verify):
    return atom.checked_output(atom.checked_output(path, ROOT, verify), root, verify)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source_root", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args(argv)
    path = checked_output(a.output, a.source_root, a.verify_only)
    with atom.output_directory(path) as fd:
        raw = (
            json.dumps(report(a.source_root), sort_keys=True, indent=2, allow_nan=False) + "\n"
        ).encode()
        checked_output(path, a.source_root, a.verify_only)
        atom.same_parent(path, fd)
        if a.verify_only:
            f = os.open(path.name, os.O_NOFOLLOW | os.O_NONBLOCK | os.O_RDONLY, dir_fd=fd)
            with os.fdopen(f, "rb") as stream:
                info = os.fstat(stream.fileno())
                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_size != len(raw)
                    or stream.read(len(raw) + 1) != raw
                ):
                    raise ValueError("exact existing result differs")
            return
        name = ".tulupov-table7-stage-" + secrets.token_hex(16)
        stage = os.open(
            name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd
        )
        try:
            atom.write_stage(stage, raw)
            checked_output(path, a.source_root, False)
            atom.same_parent(path, fd)
            os.link(name, path.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(name, dir_fd=fd)


if __name__ == "__main__":
    main()
