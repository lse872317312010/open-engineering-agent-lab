"""Wohlleben Figs6–9 angle-only source comparison; no model fit or raw export."""

import argparse
import hashlib
import itertools
import json
import math
import os
import secrets
import stat
from pathlib import Path

import numpy as np

from benchmarks import frontier_wohlleben_fourbar as prior
from benchmarks.qu_source_feedforward import _same_parent, output_directory

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.1002/pamm.202400027"
PINS = {
    "benchmarks/frontier_wohlleben_fourbar.py": (
        "4f2661432dfeb4524ec44ab5478e8a8f2ceec6946434b3c0524b5d576b76edfb"
    ),
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
}
# Fig, page index, training/test, full displayed duration, paths first gray index,
# x first tick (10 s interval), y zero tick (50 rad Stair; 20 rad Sine), table and text.
FIGS = (
    (
        6,
        7,
        "Stair",
        "Stair",
        40.0,
        376,
        (66, 240),
        (5, 181),
        (32, 208),
        (0.3237, 0.6083),
        (0.3236, 0.6083),
        (0.6862, 0.9477),
        (1.62, 2.23),
    ),
    (
        7,
        8,
        "Sine",
        "Sine",
        59.7,
        399,
        (74, 261),
        (5, 194),
        (36, 225),
        (0.8722, 1.6173),
        (0.8722, 1.6173),
        (1.7478, 1.4427),
        (4.45, 3.67),
    ),
    (
        8,
        9,
        "Sine",
        "Stair",
        40.0,
        374,
        (66, 240),
        (5, 181),
        (32, 208),
        (2.1691, 0.4134),
        (2.1691, 0.4134),
        (2.69, 0.08),
        (6.34, 0.2),
    ),
    (
        9,
        10,
        "Stair",
        "Sine",
        59.7,
        400,
        (74, 261),
        (5, 194),
        (36, 225),
        (1.4442, 2.1122),
        (1.4442, 2.1122),
        (0.7195, 2.5918),
        (1.83, 6.6),
    ),
)
GRAY = (0.5788052082061768, 0.5870450735092163, 0.5973144173622131)
COLORS = (
    (0.9308308362960815, 0.12043946236371994, 0.1412375122308731),
    (0.21986724436283112, 0.32446783781051636, 0.6436865925788879),
)
MARGINS = (0.05, 0.25, 0.5)
METHODS = ("continuous", "discrete")


def require(flag, msg):
    if not flag:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def axis(ds, first_x, first_y, family):
    nx = 5 if family == "Stair" else 6
    ny = 2 if family == "Stair" else 3
    ystep = 50 if family == "Stair" else 20
    xx = np.array([ds[first_x + i]["rect"].x0 for i in range(nx)])
    yy = np.array([ds[first_y + i]["rect"].y0 for i in range(ny)])
    sx = (xx[-1] - xx[0]) / (10 * (nx - 1))
    sy = (yy[0] - yy[-1]) / (ystep * (ny - 1))
    err = max(
        np.max(abs(xx - (xx[0] + np.arange(nx) * 10 * sx))),
        np.max(abs(yy - (yy[0] - np.arange(ny) * ystep * sy))),
    )
    require(
        err < 0.002 and 2.7 < sx < 4.4 and 0.59 < sy < 0.71, "angle axis tick calibration differs"
    )
    return float(xx[0]), float(yy[0]), float(sx), float(sy), float(err)


def path(d, color, dashed, x0, x1):
    require(
        d["color"] == color
        and (d["dashes"] != "[] 0") == dashed
        and len(d["items"]) > 300
        and all(a[0] == "l" for a in d["items"]),
        "angle vector path identity differs",
    )
    a = np.array([[s.x, s.y, t.x, t.y] for _, s, t in d["items"]])
    require(
        np.all(a[:, 2] >= a[:, 0])
        and np.array_equal(a[:-1, 2:], a[1:, :2])
        and abs(a[0, 0] - x0) < 0.002
        and abs(a[-1, 2] - x1) < 0.002,
        "angle curve full support or continuity differs",
    )
    return np.vstack((a[0, :2], a[:, 2:])), float(d["width"]) / 2


def intersections(points, q):
    xx, yy = points.T
    require(xx[0] - 0.002 <= q <= xx[-1] + 0.002, "missing source path query")
    q = max(xx[0], min(xx[-1], q))
    lo = int(np.searchsorted(xx, q, "left"))
    hi = int(np.searchsorted(xx, q, "right"))
    if hi > lo:
        return float(min(yy[lo:hi])), float(max(yy[lo:hi]))
    v = yy[lo - 1] + (q - xx[lo - 1]) / (xx[lo] - xx[lo - 1]) * (yy[lo] - yy[lo - 1])
    return float(v), float(v)


def display(points, stroke, t, cal):
    x0, y0, sx, sy, _ = cal
    xx, yy = points.T
    center = []
    bounds = [[] for _ in MARGINS]
    for ti in t:
        x = x0 + ti * sx
        low_y, high_y = intersections(points, x)
        center.append((y0 - (low_y + high_y) / 2) / sy)
        for i, m in enumerate(MARGINS):
            # First two center geometry sensitivities, third includes half stroke.
            a, b = max(xx[0], x - m), min(xx[-1], x + m)
            left, right = intersections(points, a), intersections(points, b)
            middle = yy[(xx > a) & (xx < b)]
            low = min(left[0], right[0], float(min(middle)) if len(middle) else math.inf)
            high = max(left[1], right[1], float(max(middle)) if len(middle) else -math.inf)
            v = m + (stroke if i == 2 else 0.0)
            bounds[i].append(((y0 - high - v) / sy, (y0 - low + v) / sy))
    return np.array(center), np.array(bounds)


def rms(a):
    return float(np.sqrt(np.mean(a * a)))


def summarize_errors(model, gray, model_bounds=None, gray_bounds=None):
    errors = model[None, :] - gray
    rep = [rms(e) for e in errors]
    pooled = rms(errors)
    alt = math.sqrt(math.fsum(float(x) ** 2 for x in errors.ravel()) / errors.size)
    require(abs(alt - pooled) < 1e-12, "independent RMS arithmetic differs")
    out = dict(
        mean_rep_RMSE_rad=float(np.mean(rep)),
        pooled_RMSE_rad=pooled,
        per_rep_RMSE_rad=rep,
        independent_RMS_error_rad=abs(alt - pooled),
        endpoint_signed_mean_rad=float(np.mean(errors[:, -1])),
        endpoint_mean_absolute_rad=float(np.mean(abs(errors[:, -1]))),
        endpoint_absolute_mean_rad=abs(float(np.mean(errors[:, -1]))),
        endpoint_mean_measured_rad=float(np.mean(gray[:, -1])),
    )
    out["endpoint_relative_mean_absolute_pct"] = (
        100 * out["endpoint_mean_absolute_rad"] / abs(out["endpoint_mean_measured_rad"])
    )
    out["endpoint_relative_absolute_mean_pct"] = (
        100 * out["endpoint_absolute_mean_rad"] / abs(out["endpoint_mean_measured_rad"])
    )
    if model_bounds is not None:
        intervals = []
        for mb, gb in zip(model_bounds, gray_bounds, strict=True):
            a, b = mb[None, :, 0] - gb[:, :, 1], mb[None, :, 1] - gb[:, :, 0]
            low = np.where((a <= 0) & (b >= 0), 0.0, np.minimum(abs(a), abs(b)))
            high = np.maximum(abs(a), abs(b))
            intervals.append(
                dict(
                    mean_rep=[
                        float(np.mean([rms(x) for x in low])),
                        float(np.mean([rms(x) for x in high])),
                    ],
                    pooled=[rms(low), rms(high)],
                )
            )
        out["RMSE_display_intervals_rad"] = intervals
    return out


def source_logs(root, family):
    result = {}
    summary = {}
    schedule = np.loadtxt(root / f"input-{family}_0.txt", delimiter=",", comments="%")
    for mass in ("honey", "empty"):
        logs = []
        info = []
        for i in range(3):
            a = np.loadtxt(
                root / f"output_{mass}-{family}_0_output_0{i}.txt", delimiter=",", comments="%"
            )
            require(
                a.ndim == 2
                and a.shape[1] == 6
                and np.all(np.isfinite(a))
                and np.all(np.diff(a[:, 0]) > 0),
                "malformed source trajectory",
            )
            angle = np.unwrap(a[:, 4])
            logs.append((a[:, 0], angle, a[:, 4]))
            match = prior.schedule_check(a, schedule)
            require(
                match["beyond_count"] == 0 and match["max_goal_diff_mA"] <= 0.011,
                "source schedule differs",
            )
            info.append(
                dict(
                    rows=len(a),
                    sample_median_s=float(np.median(np.diff(a[:, 0]))),
                    time_first_s=float(a[0, 0]),
                    time_last_s=float(a[-1, 0]),
                    **match,
                )
            )
        result[mass] = logs
        summary[mass] = info
    return result, summary


def source_comparison(t, gray, model, logs):
    # Common supported fixed .1s instants only. No extrapolation or fit of time/angle offsets.
    mask = np.logical_and.reduce(
        [(t >= a[0][0]) & (t <= a[0][-1]) for group in logs.values() for a in group]
    )
    sub = t[mask]
    require(len(sub) > 390, "insufficient raw common grid")
    variants = {}
    for mass, group in logs.items():
        for mode in ("unwrapped_absolute", "unwrapped_relative_first", "wrapped_wrong"):
            angles = np.array(
                [
                    np.interp(
                        sub,
                        ts,
                        ang
                        if mode == "unwrapped_absolute"
                        else ang - ang[0]
                        if mode == "unwrapped_relative_first"
                        else wrap,
                    )
                    for ts, ang, wrap in group
                ]
            )
            scores = []
            for order in itertools.permutations(range(3)):
                e = gray[:, mask] - angles[list(order), :]
                scores.append({"candidate_order": list(order), "pooled_RMSE_rad": rms(e)})
            variants[mass + "_" + mode] = dict(
                permutations=scores,
                minimum_RMSE_rad=min(x["pooled_RMSE_rad"] for x in scores),
                maximum_RMSE_rad=max(x["pooled_RMSE_rad"] for x in scores),
                model_vs_raw=summarize_errors(model[mask], angles),
            )
    return dict(
        grid_count=len(sub),
        window_s=[float(sub[0]), float(sub[-1])],
        excluded_endpoint_count=len(t) - len(sub),
        variants=variants,
    )


def run(source_root):
    import fitz

    root = Path(source_root).absolute()
    for p, h in PINS.items():
        require(sha((ROOT / p).read_bytes()) == h, "reviewed dependency differs")
    prior.source_identity(root)
    source_data = {f: source_logs(root, f) for f in ("Stair", "Sine")}
    logs = {f: source_data[f][0] for f in source_data}
    inventory = {f: source_data[f][1] for f in source_data}
    out = []
    with fitz.open(root / "article.pdf") as doc:
        require(len(doc) == 16, "Wohlleben edition differs")
        for spec in FIGS:
            (
                fig,
                pg,
                train,
                test,
                duration,
                npaths,
                starts,
                xstarts,
                ystarts,
                table,
                text,
                endpoint,
                pct,
            ) = spec
            page = doc[pg]
            ds = page.get_drawings()
            require(len(ds) == npaths and not page.get_images(), "vector source edition differs")
            t = np.arange(round(duration * 10) + 1, dtype=float) / 10
            for j, method in enumerate(METHODS):
                cal = axis(ds, xstarts[j], ystarts[j], test)
                xmax = cal[0] + duration * cal[2]
                paths = [
                    path(ds[starts[j] + i], GRAY if i < 3 else COLORS[j], i == 3, cal[0], xmax)
                    for i in range(4)
                ]
                values = [display(p, w, t, cal) for p, w in paths]
                gray = np.array([v[0] for v in values[:3]])
                gray_bounds = np.stack([v[1] for v in values[:3]], axis=1)
                model, model_bounds = values[3]
                metrics = summarize_errors(model, gray, model_bounds, gray_bounds)
                metrics["Table2_in_display_intervals"] = [
                    {k: a <= table[j] <= b for k, (a, b) in v.items()}
                    for v in metrics["RMSE_display_intervals_rad"]
                ]
                out.append(
                    dict(
                        figure=fig,
                        training=train,
                        test=test,
                        method=method,
                        source_grid_count=len(t),
                        source_window_s=[0.0, duration],
                        tick_max_residual_pt=cal[-1],
                        table2_printed_RMSE_rad=table[j],
                        text_printed_RMSE_rad=text[j],
                        text_printed_endpoint_rad=endpoint[j],
                        text_printed_endpoint_pct=pct[j],
                        source_display=metrics,
                        exact_raw_comparison=source_comparison(t, gray, model, logs[test]),
                    )
                )
    return dict(
        doi=DOI,
        source_pdf_sha256=prior.PDF_SHA,
        source_metadata_sha256=prior.METADATA_SHA,
        source_assets={k: list(v) for k, v in prior.PINS.items()},
        runner_sha256=sha(Path(__file__).read_bytes()),
        code_dependencies=PINS,
        runtime={"numpy": np.__version__, "pymupdf": fitz.VersionBind},
        cases=out,
        display_margins_pt=list(MARGINS),
        source_log_timing_and_schedule=inventory,
        source_sample_clock_verified=False,
        original_GPR_verified=False,
        source_membership_verified=False,
        original_scientific_acceptance=False,
        hardware_acceptance=False,
        scope="Angle-only source Figs6–9 top panels. 0.1s uniform geometric centers "
        "full displayed window, separate 0.05/0.25pt x/y center sensitivities and "
        "0.5pt plus half stroke envelope, not statistical. Geometry through dash gaps "
        "and possible overdraw; not raw author model output. Original raw comparison "
        "on common supported grid only, no endpoint extrapolation. All three honey "
        "and empty logs, all six order permutations, absolute/first-relative angle "
        "and wrapped negative, no offset fit. Different metric definitions may "
        "produce different values; unknown preprocessing and original membership. "
        "Actual records nominal 4ms, source goal schedule checked outside +/-12ms "
        "transitions. "
        "No native dynamic model or author training rerun, no source error or hardware.",
        execution_trust_scope=("Trusted interpreter, exact source/core, no concurrent mutation."),
    )


def publish(root, output, verify_only=False):
    root = Path(root).absolute()
    require(root.resolve() == root and root.is_dir(), "canonical source root required")
    with output_directory(output) as (p, fd):
        require(not p.is_relative_to(root), "output outside source directory required")
        try:
            existing = os.stat(p.name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            existing = None
        if verify_only:
            require(
                existing is not None
                and stat.S_ISREG(existing.st_mode)
                and existing.st_size <= 1024 * 1024,
                "bounded existing regular result required",
            )
        elif existing is not None:
            raise FileExistsError("output already exists")
        raw = (json.dumps(run(root), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        _same_parent(p, fd)
        if verify_only:
            readfd = os.open(p.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(readfd, "rb") as stream:
                actual = os.fstat(stream.fileno())
                require(
                    stat.S_ISREG(actual.st_mode)
                    and actual.st_size == len(raw)
                    and (actual.st_ino, actual.st_dev) == (existing.st_ino, existing.st_dev)
                    and stream.read(len(raw) + 1) == raw,
                    "result differs",
                )
            _same_parent(p, fd)
            return
        tmp = ".wohlleben-table2-stage-" + secrets.token_hex(16)
        stage = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            with os.fdopen(stage, "wb") as stream:
                require(stream.write(raw) == len(raw), "short write")
                stream.flush()
                os.fsync(stream.fileno())
            _same_parent(p, fd)
            os.link(tmp, p.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(tmp, dir_fd=fd)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-root", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.source_root, a.output, a.verify_only)


if __name__ == "__main__":
    main()
