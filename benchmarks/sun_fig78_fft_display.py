"""Sun Figs7–8 displayed harmonic order and phase timing; no raw FFT or THD."""

import argparse
import hashlib
import json
import os
import secrets
import stat
from pathlib import Path

import numpy as np

from benchmarks import frontier_sun_figures as prior
from benchmarks.qu_source_feedforward import _same_parent, output_directory

ROOT = Path(__file__).resolve().parents[1]
DOI = prior.DOI
PINS = {
    "benchmarks/frontier_sun_figures.py": (
        "a0b5b151f3cec1459edf76bc2237842fb0d3bce766de23e8ba54277f4b85555f"
    ),
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
}
PHASE_AXES = ((735, 4270), (1648, 5183), (2485, 6020), (3402, 6937))
BAR_STARTS = ((478, 4013), (1392, 4927), (2228, 5763), (3143, 6678))
PRINTED_HARMONICS = ((0.5896, 0.3803), (0.5087, 0.2985), (0.5838, 0.2189), (0.3289, 0.1739))
PRINTED_FUNDAMENTAL = (41.69, 41.67, 41.68, 41.67)
PRINTED_THD = (16.72, 16.95, 8.81, 8.43)
TICKS_COLOR = (0.12939651310443878,) * 3
WINDOWS = (0.12, 0.16, 0.2, 0.4, 0.45, 0.50)
DURATION = 0.09375
DISPLAY_N = 4096
CONTROLS = ((937, 0.2), (938, 0.2), (1500, 0.14))
FS = 10000.0
HARMONIC_MARGINS_PT = (0.05, 0.25, 0.5)


def require(a, msg):
    if not a:
        raise ValueError(msg)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def axis_stroke(ds, index, horizontal):
    d = ds[index]
    r = d["rect"]
    require(
        d["type"] == "s"
        and d["color"] == TICKS_COLOR
        and len(d["items"]) == 1
        and d["items"][0][0] == "l"
        and (r.height == 0 if horizontal else r.width == 0),
        "source axis stroke differs",
    )
    return r


def phase_axis(ds, index):
    x0 = axis_stroke(ds, index, False).x0
    x1 = axis_stroke(ds, index + 1, False).x0
    tx = np.array([axis_stroke(ds, j, False).x0 for j in range(index - 7, index)])
    ty = np.array([axis_stroke(ds, j, True).y0 for j in range(index + 2, index + 5)])
    xt = (x1 - x0) / 6
    yt = (ty[0] - ty[-1]) / 20
    erx = float(max(abs(tx - (x0 + xt * np.arange(7)))))
    ery = float(abs(ty[1] - (ty[0] + ty[2]) / 2))
    require(
        97 < x1 - x0 < 99 and 1.6 < yt < 1.7 and erx < 0.03 and ery < 0.01,
        "phase axis calibration differs",
    )
    return x0, x1, float(ty[1]), float(yt), erx, ery


def harmonic_bars(ds, b, printed):
    bottom = axis_stroke(ds, b + 150, True)
    top = axis_stroke(ds, b + 151, True)
    x = np.array([axis_stroke(ds, b + 152 + j, False).x0 for j in range(8)])
    y = np.array([axis_stroke(ds, b + 178 + j, True).y0 for j in range(4)])
    order_scale = (x[-1] - x[0]) / 7
    mag_scale = (y[0] - y[-1]) / 0.6
    axis_err = float(max(abs(x - (x[0] + np.arange(8) * order_scale))))
    y_err = float(max(abs(y - (y[0] - np.arange(4) * 0.2 * mag_scale))))
    require(
        12.3 < order_scale < 12.6 and 48 < mag_scale < 51 and axis_err < 0.02 and y_err < 0.01,
        "FFT axis calibration differs",
    )
    require(abs(y[0] - bottom.y0) < 0.001, "FFT zero baseline differs")
    centers = []
    heights = []
    outline_errors = []
    at_top = []
    for k in range(75):
        fill = ds[b + k]
        outline = ds[b + 75 + k]
        r = fill["rect"]
        s = outline["rect"]
        require(
            fill["type"] == "f"
            and outline["type"] == "s"
            and outline["color"] == (0.0, 0.0, 0.0)
            and len(fill["items"]) == 1
            and fill["items"][0][0] == "re"
            and (
                (len(outline["items"]) == 1 and outline["items"][0][0] in ("re", "qu"))
                or (
                    len(outline["items"]) == 3
                    and all(a[0] == "l" for a in outline["items"])
                    and abs(r.y0 - top.y0) < 0.03
                )
            )
            and 0.59 < r.width < 0.68
            and abs(r.y1 - bottom.y0) < 0.003
            and r.height > 0,
            "FFT filled bar/outline identity differs",
        )
        centers.append((r.x0 + r.x1) / 2)
        heights.append(r.height)
        outline_errors.append(max(abs(np.array(tuple(r)) - np.array(tuple(s)))))
        if abs(r.y0 - top.y0) < 0.03:
            at_top.append(k)
    center = np.array(centers)
    grid_error = float(max(abs(center - (x[0] + np.arange(75) * order_scale / 10))))
    spacing = float(np.polyfit(np.arange(75), center, 1)[0])
    fit_error = float(max(abs(center - center[0] - spacing * np.arange(75))))
    require(
        grid_error < 0.02 and fit_error < 0.03 and max(outline_errors) < 0.03,
        "FFT order grid or outline differs",
    )
    five_seven = []
    for k, value in zip((50, 70), printed, strict=True):
        mag = float(heights[k] / mag_scale)
        # Source geometry scale and symmetric y display tolerance; no raw amplitude inference.
        bounds = [[mag - m / mag_scale, mag + m / mag_scale] for m in HARMONIC_MARGINS_PT]
        five_seven.append(
            dict(
                order=k / 10,
                printed_Mag=value,
                display_Mag=mag,
                display_intervals_Mag=bounds,
                printed_within=[bool(a <= value <= z) for a, z in bounds],
            )
        )
    return dict(
        bars=75,
        order_tick_spacing_pt=float(order_scale),
        bar_spacing_pt=spacing,
        fitted_order_per_bar=spacing / order_scale,
        max_order_grid_error_pt=grid_error,
        max_spacing_fit_error_pt=fit_error,
        max_axis_tick_error_pt=max(axis_err, y_err),
        max_fill_outline_difference_pt=float(max(outline_errors)),
        top_clipped_candidates=at_top,
        tallest_first_bin=int(np.argmax(heights)),
        display_top_Mag=float((bottom.y0 - top.y0) / mag_scale),
        selected_harmonics=five_seven,
    ), np.array(heights)


def signal(vertices, cal):
    x0, x1, zero, scale, *_ = cal
    require(
        abs(vertices[0, 0] - x0) < 0.005 and abs(vertices[-1, 0] - x1) < 0.005,
        "phase path vs calibrated plot extent differs",
    )
    t = 0.6 * (vertices[:, 0] - x0) / (x1 - x0)
    y = (zero - vertices[:, 1]) / scale
    require(np.all(np.diff(t) >= 0), "reversed source time")
    unique, first, counts = np.unique(t, return_index=True, return_counts=True)
    last = first + counts - 1
    # Do not infer original chronology at repeated x. Keep compatible explicit branches.
    return unique, (y[first], y[last], (y[first] + y[last]) / 2), int(sum(counts - 1))


def window_fft(t, variants, left, n, dt):
    x = left + np.arange(n) * dt
    require(x[0] >= t[0] and x[-1] <= t[-1], "requested window has missing phase plot support")
    branches = []
    for name, v in zip(("first", "last", "endpoint_mean"), variants, strict=True):
        y = np.interp(x, t, v)
        y = y - y.mean()
        bins = abs(np.fft.rfft(y))
        k = int(np.argmax(bins))
        # Independent direct DFT check at the selected bin, not a raw FFT reconstruction.
        direct = abs(np.sum(y * np.exp(-2j * np.pi * k * np.arange(n) / n)))
        err = abs(float(bins[k]) - float(direct)) / max(float(bins[k]), 1e-15)
        require(k > 0 and err < 1e-10, "DFT frequency peak parity differs")
        branches.append(
            dict(
                duplicate_x_policy=name,
                dominant_bin=k,
                frequency_Hz=k / (n * dt),
                independent_DFT_relative_error=float(err),
                centered_smoothed_sign_changes_31=int(
                    np.count_nonzero(np.diff(np.signbit(np.convolve(y, np.ones(31) / 31, "same"))))
                ),
            )
        )
    return dict(
        left_s=left, samples=n, display_dt_s=dt, bin_spacing_Hz=1 / (n * dt), branches=branches
    )


def run(pdf):
    import fitz

    p = Path(pdf).absolute()
    require(p.resolve() == p and p.is_file(), "canonical private source PDF required")
    for f, h in PINS.items():
        require(sha((ROOT / f).read_bytes()) == h, "reviewed dependency differs")
    raw = prior._verified_pdf(p)
    with fitz.open(stream=raw, filetype="pdf") as doc:
        require(len(doc) == 10 and DOI in doc[0].get_text(), "source edition differs")
        ds = doc[5].get_drawings()
    require(len(ds) == 10611, "source drawing inventory differs")
    result = []
    for m, (method, a, b, c, e) in enumerate(prior.DUPLICATION):
        pair_heights = []
        for j, (fig, ids, counts) in enumerate(((7, a, c), (8, b, e))):
            cal = phase_axis(ds, PHASE_AXES[m][j])
            v = prior._vertices(ds, ids[0], prior.COLORS[0], counts[0])
            t, variants, repeated_x = signal(v, cal)
            bars, heights = harmonic_bars(ds, BAR_STARTS[m][j], PRINTED_HARMONICS[m])
            pair_heights.append(heights)
            if fig == 8:
                _, overlay = harmonic_bars(ds, BAR_STARTS[m][j] + 3535, PRINTED_HARMONICS[m])
                overlay_err = float(max(abs(overlay - heights)))
                pair_err = float(max(abs(pair_heights[0] - heights)))
                require(max(overlay_err, pair_err) < 0.002, "source paired bar height differs")
            else:
                overlay_err = pair_err = None
            windows = [window_fft(t, variants, s, DISPLAY_N, DURATION / DISPLAY_N) for s in WINDOWS]
            controls = [window_fft(t, variants, s, n, 1 / FS) for n, s in CONTROLS]
            result.append(
                dict(
                    method=method,
                    figure=fig,
                    phase_duplicate_x_segments=repeated_x,
                    phase_tick_max_x_error_pt=cal[-2],
                    phase_tick_max_y_error_pt=cal[-1],
                    displayed_fundamental_Hz=106.67,
                    printed_fundamental=PRINTED_FUNDAMENTAL[m],
                    printed_THD_percent=PRINTED_THD[m],
                    harmonic_grid=bars,
                    paired_fig7_fig8_bar_height_max_error_pt=pair_err,
                    repeated_fig8_bar_height_max_error_pt=overlay_err,
                    fixed_display_windows=windows,
                    control_windows=controls,
                )
            )
    f = 16 * 400 / 60
    return dict(
        doi=DOI,
        source_sha256=prior.SOURCE_SHA256,
        source_bytes=prior.SOURCE_BYTES,
        runner_sha256=sha(Path(__file__).read_bytes()),
        code_dependencies=PINS,
        runtime={"numpy": np.__version__, "pymupdf": fitz.VersionBind},
        source_pole_pairs=16,
        source_sampling_Hz=FS,
        source_speed_Hz={"400rpm_electrical": f, "800rpm_electrical": 2 * f},
        harmonic_order_spacing=0.1,
        implied_fft_resolution_Hz=f / 10,
        implied_fft_samples=FS / (f / 10),
        implied_fft_duration_s=10 / f,
        source_fig7_declared="400rpm then 800rpm at .3–.305s, 10Nm",
        source_fig8_declared="400rpm maintained, 10Nm to 13Nm at .3s",
        windows=48,
        secondary_windows=24,
        display_interpolation_branches=3,
        harmonic_margins_pt=list(HARMONIC_MARGINS_PT),
        cases=result,
        original_fft_length_verified=False,
        original_fft_window_verified=False,
        raw_THD_recovered=False,
        original_scientific_acceptance=False,
        native_closed_loop=False,
        hardware_acceptance=False,
        scope="Exact source page 9871 vector time and harmonic axes. 75 displayed bars "
        "step .1 order, clipped at top; labels Mag not asserted amperes or percent. "
        "The 106.67Hz header and 10kHz sample claim imply fractional N=937.5 "
        "if each displayed bar is a raw FFT bin; no source processing inferred. "
        "Six fixed 93.75ms source-geometry windows per panel, 4096 interpolation "
        "points not original samples, three duplicate-x choices. Secondary 10kHz "
        "display interpolations 937/938/1500 points not raw samples. Fig8 post-step "
        "geometry tracks 800rpm despite caption 400rpm; paired plotted geometry "
        "not raw identity or author error. No native simulation or raw THD.",
        execution_trust_scope="Trusted interpreter, exact source/core, no concurrent mutation.",
    )


def publish(pdf, output, verify_only=False):
    source = Path(pdf).absolute()
    require(source.resolve() == source and source.is_file(), "canonical PDF required")
    with output_directory(output) as (p, fd):
        require(not p.is_relative_to(source.parent), "output outside source directory required")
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
        raw = (json.dumps(run(source), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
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
        tmp = ".sun-fft-display-" + secrets.token_hex(16)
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
    p.add_argument("--pdf", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.pdf, a.output, a.verify_only)


if __name__ == "__main__":
    main()
