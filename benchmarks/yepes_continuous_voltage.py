"""Continuous line-voltage enclosure for selected exact author H9 LUT nodes."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import secrets
import stat
from pathlib import Path

import numpy as np

from benchmarks import frontier_yepes_lut as base
from benchmarks.qu_source_feedforward import _same_parent, output_directory

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/frontier_yepes_lut.py": "7824b83054ad5de0694bf0e8758ac6488c2894ba828d1f5509de1803ad701327",  # noqa: E501
    "benchmarks/qu_source_feedforward.py": "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f",  # noqa: E501
}
PRIOR_SHA = "7f0a41cc0602e37a8083c4a43ca41e14bf69a715b7b925bd94fdb7d81f04866d"
H = np.array(base.H, dtype=float)
SHIFTS = np.arange(6) * math.tau / 6
LIMITS = (290.0, 290.001)
MARGIN = 1e-7  # explicit floating allowance, not directed rounding
REF_GRID = 3600


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def check_dependencies():
    for name, digest in PINS.items():
        p = ROOT / name
        if p.resolve() != p or sha(p.read_bytes()) != digest:
            raise ValueError("reviewed dependency differs: " + name)
    if Path(base.__file__).resolve() != ROOT / "benchmarks/frontier_yepes_lut.py":
        raise ValueError("reviewed decoder import differs")
    if Path(output_directory.__wrapped__.__code__.co_filename).resolve() != ROOT / (
        "benchmarks/qu_source_feedforward.py"
    ):
        raise ValueError("reviewed output helper import differs")


def knots(a, e):
    a = np.asarray(a, dtype=float)
    e = np.asarray(e, dtype=float)
    if (
        a.shape != (126,)
        or e.shape != a.shape
        or not np.isfinite(a).all()
        or not np.isfinite(e).all()
        or a[0] != 0.0
        or a[-1] != math.tau
        or np.any(np.diff(a) <= 0.0)
        or e[0] != e[-1]
    ):
        raise ValueError("exact monotonic periodic EMF seam required; no silent closure")
    # Every shifted knot (including seam) from all six phases.
    shifted = np.mod(a[:-1, None] + SHIFTS[None, :], math.tau).ravel()
    union = np.unique(np.r_[0.0, shifted, math.tau])
    if union[0] != 0.0 or union[-1] != math.tau or np.any(np.diff(union) <= 0):
        raise ValueError("invalid shifted knot union")
    return union


def grid_for(k, n):
    if type(n) is not int or n < 1 or n > 128:
        raise ValueError("invalid subinterval partition")
    x = (k[:-1, None] + np.diff(k)[:, None] * np.arange(n)[None, :] / n).ravel()
    return np.r_[x, math.tau]


def basis(theta, a, e):
    p = np.asarray(theta, dtype=float)[:, None] - SHIFTS[None, :]
    cos = np.cos(p[:, :, None] * H)
    sin = np.sin(p[:, :, None] * H)
    ee = np.interp(np.mod(p, math.tau), a, e)
    return cos, sin, ee


def voltage_coeff(c, w):
    c = np.asarray(c, dtype=float)
    if c.shape != (10,) or not np.isfinite(c).all() or np.max(abs(c)) > 100 or not 0 <= w <= 1e5:
        raise ValueError("invalid source coefficient or speed")
    r = c[::2]
    s = c[1::2]
    lh = base.LH[::2]
    return base.RS * r + w * lh * H * s, base.RS * s - w * lh * H * r


def voltage(b, c, w):
    cos, sin, ee = b
    r, s = voltage_coeff(c, w)
    return cos @ r + sin @ s + w * ee / base.P


def peaks(v):
    opposite = v[:, 0] - v[:, 3]
    return np.array([np.max(opposite), np.max(abs(opposite)), np.max(np.ptp(v, axis=1))])


def curvature(c, w):
    r, s = voltage_coeff(c, w)
    amp = np.hypot(r, s)
    # Affine EMF term has zero curvature inside each shifted knot partition.
    # Pair separation m: amplitude multiplier 2 |sin(h*m*pi/6)|.
    m2 = np.array([np.sum(2 * abs(np.sin(H * m * math.pi / 6)) * H**2 * amp) for m in (1, 2, 3)])
    return np.array([m2[2], m2[2], max(m2)])


def independent(theta, a, e, c, w):
    # Direct phase current/derivative and VSD inductance matrix, rather
    # than pre-combined voltage coefficients. Independent linear interpolation.
    p = np.asarray(theta)[:, None] - SHIFTS
    angle = np.mod(p, math.tau)
    idx = np.searchsorted(a, angle, side="right") - 1
    idx = np.minimum(idx, len(a) - 2)
    frac = (angle - a[idx]) / (a[idx + 1] - a[idx])
    emf = e[idx] + frac * (e[idx + 1] - e[idx])
    i = np.zeros_like(p)
    di = np.zeros_like(p)
    for h, r, s in zip(H, c[::2], c[1::2], strict=True):
        i += r * np.cos(h * p) + s * np.sin(h * p)
        di += w * h * (-r * np.sin(h * p) + s * np.cos(h * p))
    _, lp = base.vsd()
    return base.RS * i + di @ lp.T + w * emf / base.P


def classify(lo, hi, lim):
    if not (0 <= lo <= hi and math.isfinite(hi)):
        raise ValueError("invalid nonnegative voltage enclosure")
    return "above" if lo > lim else "at_or_below" if hi <= lim else "undecided"


def select(d, prior):
    i, j = np.where(d["valid"])
    validindex = np.arange(len(i))
    last = np.max(np.where(d["valid"], np.arange(len(d["f"]))[None, :], -1), axis=1)
    boundary = validindex[(j == last[i]) | (j == 0) | (abs(d["f"][j] - d["lo"][i]) < 0.001)]
    pool = np.unique(boundary[np.linspace(0, len(boundary) - 1, 256).astype(int)])
    c = d["c"][i[pool], j[pool]]
    coarse = base.metrics(c, d["t"][i[pool]], d["f"][j[pool]], d["a"], d["e"], 50)
    near_o = pool[np.argsort(abs(coarse[:, 4] - 290.0), kind="stable")[:32]]
    near_all = pool[np.argsort(abs(coarse[:, 5] - 290.0), kind="stable")[:32]]
    worst = []
    for group in ("source_50_angle_metrics", "dense_subset_1440_angle_metrics"):
        for key in ("selected_opposite_positive_V", "selected_opposite_abs_V", "all_line_abs_V"):
            item = prior[group]["maxima"][key]
            found = validindex[
                (d["t"][i] == item["torque_ref_Nm"]) & (d["f"][j] == item["frequency_Hz"])
            ]
            if len(found) != 1:
                raise ValueError("prior voltage coordinate differs")
            worst.extend(found.tolist())
    zero = validindex[np.all(d["c"][i, j] == 0.0, axis=1)][:1]
    spread = boundary[np.linspace(0, len(boundary) - 1, 128).astype(int)]
    selected = np.unique(np.r_[spread, near_o, near_all, worst, zero]).astype(int)
    tags = {}
    for label, v in (
        ("spread_boundary", spread),
        ("near_opposite_50", near_o),
        ("near_all_line_50", near_all),
        ("prior_worst", worst),
        ("valid_zero", zero),
    ):
        for k in v:
            tags.setdefault(int(k), []).append(label)
    return i, j, selected, tags, len(boundary), len(pool)


def run(source, prior_path):
    check_dependencies()
    source = Path(source).absolute()
    prior_path = Path(prior_path).absolute()
    if source.resolve() != source or not source.is_dir():
        raise ValueError("exact unlinked source directory required")
    if (
        prior_path.resolve() != prior_path
        or not prior_path.is_file()
        or prior_path.stat().st_size > 4 * 1024**2
        or sha(prior_path.read_bytes()) != PRIOR_SHA
    ):
        raise ValueError("exact prior aggregate required")
    prior = json.loads(prior_path.read_bytes())
    d = base.source_data(source)
    a, e = d["a"], d["e"]
    k = knots(a, e)
    i, j, indices, tags, nb, npool = select(d, prior)
    coarse = base.metrics(
        d["c"][i[indices], j[indices]], d["t"][i[indices]], d["f"][j[indices]], a, e, 50
    )
    theta_ref = np.arange(REF_GRID) * math.tau / REF_GRID
    br = basis(theta_ref, a, e)
    # 32 subdivisions for each of the actual shifted EMF intervals.
    # 64 where enclosure is not resolved or wider than 0.001V.
    fine = {n: basis(grid_for(k, n), a, e) for n in (32, 64)}
    rows = []
    names = ("opposite_positive", "opposite_absolute", "all_line_absolute")
    for q, index in enumerate(indices):
        it, jf = int(i[index]), int(j[index])
        c = d["c"][it, jf]
        w = math.tau * float(d["f"][jf])
        m2 = curvature(c, w)
        for n in (32, 64):
            p = peaks(voltage(fine[n], c, w))
            lo = np.maximum(0.0, p - MARGIN)
            hi = p + m2 * (np.max(np.diff(k)) / n) ** 2 / 8 + MARGIN
            if n == 64 or (
                max(hi - lo) < 0.001
                and all(
                    classify(low, high, x) != "undecided"
                    for low, high in zip(lo, hi, strict=True)
                    for x in LIMITS
                )
            ):
                break
        independ = independent(theta_ref, a, e, c, w)
        direct = voltage(br, c, w)
        err = float(np.max(abs(independ - direct)))
        rp = peaks(independ)
        if err > 1e-9 or np.any(rp > hi + MARGIN):
            raise ValueError("independent voltage reference outside enclosure")
        # 50-angle source positive opposite vs absolute and all line separate.
        sampled = coarse[q, [4, 7, 5]]
        if np.any(sampled > hi + MARGIN):
            raise ValueError("source sampled peak outside enclosure")
        # Phase symmetry means all 15 pairs can be obtained by common angle shift,
        # but never assume opposite is necessarily maximal.
        rows.append(
            dict(
                torque_Nm=float(d["t"][it]),
                frequency_Hz=float(d["f"][jf]),
                selection=tags[int(index)],
                subdivisions_per_knot_interval=n,
                independent_voltage_max_error_V=err,
                metrics={
                    name: dict(
                        source_50_V=float(sampled[m]),
                        independent_3600_V=float(rp[m]),
                        lower_V=float(lo[m]),
                        upper_V=float(hi[m]),
                        curvature_bound_V_per_rad2=float(m2[m]),
                        classification={str(x): classify(lo[m], hi[m], x) for x in LIMITS},
                    )
                    for m, name in enumerate(names)
                },
            )
        )
    counts = {}
    for name in names:
        counts[name] = {
            str(x): {
                label: sum(r["metrics"][name]["classification"][str(x)] == label for r in rows)
                for label in ("above", "at_or_below", "undecided")
            }
            for x in LIMITS
        }
        counts[name]["50_below_continuous_above_290"] = sum(
            r["metrics"][name]["source_50_V"] <= 290.0
            and r["metrics"][name]["classification"]["290.0"] == "above"
            for r in rows
        )
    return dict(
        doi=base.DOI,
        dataset_doi=base.DATASET,
        commit=base.COMMIT,
        source_license="CC BY 4.0",
        original_file_sha256={k: v[1] for k, v in base.PINS.items()},
        original_pdf_sha256=None,
        prior_aggregate_sha256=PRIOR_SHA,
        code_sha256=sha(Path(__file__).read_bytes()),
        dependency_sha256=PINS,
        source_valid_nodes=int(d["valid"].sum()),
        boundary_nodes=nb,
        pool_nodes=npool,
        selected_nodes=len(rows),
        shifted_intervals=len(k) - 1,
        seam_emf_values=[float(e[0]), float(e[-1])],
        max_shifted_interval_rad=float(np.max(np.diff(k))),
        reference_grid=REF_GRID,
        margin_V=MARGIN,
        voltage_ceiling_V=290.0,
        counts=counts,
        rows=rows,
        source_topology="Source topology0: single-neutral star or isolated open-end converters; "
        "source positive opposite pair k=1,4; all 15 absolute differences diagnostic.",
        derived_scope="Continuous-angle static voltage enclosure for selected valid LUT nodes, "
        "piecewise-affine source EMF and harmonic RL; exact-arithmetic interpolation "
        "bound plus numerical margin, not interval-certified FP. All line span tests "
        "conditional common-bus feasibility, not all open-end topology equivalence.",
        no_source_script_execution=True,
        closed_loop_admission=False,
        original_publication_acceptance=False,
        independent_hardware_acceptance=False,
    )


def publish(source, prior, output, *, verify_only=False):
    src = Path(source).absolute()
    previous = Path(prior).absolute()
    if src.resolve() != src or previous.resolve() != previous:
        raise ValueError("canonical source and previous aggregate required")
    with output_directory(output) as (dst, fd):
        if dst.is_relative_to(src) or dst == previous:
            raise ValueError("separate derived output required")
        try:
            st = os.stat(dst.name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            st = None
        if verify_only:
            if st is None or not stat.S_ISREG(st.st_mode) or st.st_size > 4 * 1024**2:
                raise ValueError("bounded regular existing result required")
        elif st is not None:
            raise FileExistsError("output already exists")
        raw = (
            json.dumps(run(src, previous), sort_keys=True, indent=2, allow_nan=False) + "\n"
        ).encode()
        _same_parent(dst, fd)
        if verify_only:
            rfd = os.open(dst.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(rfd, "rb") as f:
                actual = os.fstat(f.fileno())
                if (
                    not stat.S_ISREG(actual.st_mode)
                    or (actual.st_ino, actual.st_dev) != (st.st_ino, st.st_dev)
                    or f.read(len(raw) + 1) != raw
                ):
                    raise ValueError("existing result differs from replay")
            _same_parent(dst, fd)
            return
        name = ".yepes-voltage-" + secrets.token_hex(16)
        stage = os.open(
            name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd
        )
        try:
            with os.fdopen(stage, "wb") as f:
                if f.write(raw) != len(raw):
                    raise OSError("short staged write")
                f.flush()
                os.fsync(f.fileno())
            _same_parent(dst, fd)
            os.link(name, dst.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(name, dir_fd=fd)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--prior", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.source, a.prior, a.output, verify_only=a.verify_only)


if __name__ == "__main__":
    main()
