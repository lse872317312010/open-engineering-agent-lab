"""Yu/Hao publisher calibration-residual stroke audit; no raw data or reducer fit."""

from __future__ import annotations

import argparse
import hashlib
import io
import itertools
import json
import os
import secrets
import stat
from pathlib import Path

import numpy as np

from benchmarks import jakobeit_stratified as atom

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.1038/s41598-022-25683-4"
PINS = {
    "benchmarks/jakobeit_stratified.py": (
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43"
    ),
    "benchmarks/frontier_yu_hao_rv_metrology.py": (
        "0a7ce67d109e3fc51bcd855903e5e271c6027e6a554c2dbc7297c7d2ef010b6f"
    ),
}
ASSETS = {
    13: (421384, "201e59733d2297b7152f45c2446a5af3a50eb076279811efd5408e2e84e9d6e8", (1305, 393)),
    14: (446402, "d39e8c4bb6a2687210048325eb1fb89b272cee03f43c3c79dbe50355a10a8408", (1305, 370)),
    15: (476142, "b6ab5a2f748704c90fdb3842c21408b7717a5e22793718508f899b28689191e2", (1306, 370)),
}
# Hand-registered labeled tick centers, not border-line extrema.
YAXES = {13: (20.0, 317.0, 4.0, -1.0), 14: (20.0, 299.0, 4.0, -1.0), 15: (20.0, 299.0, 20.0, -5.0)}
# Endpoint and independent interior tick registrations; the final truncated
# interval of MSOS is not assumed to have the same x tick spacing.
XAXES = {
    13: ((124.0, 1263.0, 0.0, 50.0), (214.0, 1216.0, 4.0, 48.0)),
    14: ((123.0, 1260.0, 0.0, 2000.0), (220.0, 1189.0, 170.0, 1870.0)),
    15: ((124.0, 1261.0, 0.0, 2000.0), (221.0, 1190.0, 170.0, 1870.0)),
}
# Fixed interior crop, avoids border and Fig15 legend (ends at about y60).
X0, X1 = 127, 1257


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(root):
    base = Path(root).absolute()
    if base.resolve() != base or not base.is_dir():
        raise ValueError("exact unlinked source image root required")
    for p, d in PINS.items():
        if sha((ROOT / p).read_bytes()) != d:
            raise ValueError("reviewed dependency differs")
    out = {}
    for n, (size, digest, _shape) in ASSETS.items():
        p = base / f"fig{n}.png"
        if p.resolve() != p or not p.is_file() or p.stat().st_size != size:
            raise ValueError("source image identity differs")
        data = p.read_bytes()
        if sha(data) != digest:
            raise ValueError("source image digest differs")
        out[n] = data
    return out


def decode(raw, n):
    from PIL import Image

    with Image.open(io.BytesIO(raw)) as img:
        if img.format != "PNG" or img.size != ASSETS[n][2]:
            raise ValueError("source image format or size differs")
        return np.asarray(img.convert("RGB"), dtype=np.int16)


def mask(a, n, kind, level):
    if level not in (0, 1, 2):
        raise ValueError("three fixed threshold levels required")
    r, g, b = a.transpose(2, 0, 1)
    if n == 13 and kind == "dark":
        chosen = (a.max(2) < 200 - 20 * level) & (g - r > 2 + 2 * level) & (b - r > 2 * level)
    elif n in (14, 15) and kind == "teal":
        chosen = (g - r > 18 + 8 * level) & (b - r > 16 + 8 * level) & (r < 190 - 15 * level)
    elif n == 15 and kind == "purple":
        chosen = (
            (r - g > 32 + 8 * level) & (b - g > 32 + 8 * level) & (g < 175 - 15 * level) & (r < 235)
        )
    else:
        raise ValueError("unreviewed plot/stroke identity")
    chosen[: 62 if n == 15 else 22, :] = False
    chosen[316 if n == 13 else 297 :, :] = False
    chosen[:, :X0] = False
    chosen[:, X1 + 1 :] = False
    return chosen


def centers(m):
    out = {}
    for x in range(X0, X1 + 1):
        rows = np.flatnonzero(m[:, x])
        if len(rows):
            out[x] = float(np.median(rows))
    return out


def calibrate(p, axis, dx0=0, dx1=0):
    p0, p1, v0, v1 = axis
    p0 += dx0
    p1 += dx1
    if p1 <= p0:
        raise ValueError("invalid axis calibration")
    return v0 + (float(p) - p0) * (v1 - v0) / (p1 - p0)


def interval(pixels, axes, guard):
    return [
        min(
            vals := [
                calibrate(p, axis, d0, d1)
                for p, axis, d0, d1 in itertools.product(
                    pixels, axes, (-guard, guard), (-guard, guard)
                )
            ]
        ),
        max(vals),
    ]


def peak_interval(ylo, yhi, axis, guard):
    lohi = [
        max(abs(calibrate(ylo, axis, d0, d1)), abs(calibrate(yhi, axis, d0, d1)))
        for d0, d1 in itertools.product((-guard, guard), repeat=2)
    ]
    # extrema can change sign dominance; conservative component-wise range
    # avoids treating corner minimum of max(abs()) as exact interior minimum.
    signed = [interval([p], [axis], guard) for p in (ylo, yhi)]
    lower = max(0.0, signed[0][0], -signed[1][1])
    return [lower, max(lohi)]


def characterize(a, n, kind):
    records = []
    for level in (0, 1, 2):
        m = mask(a, n, kind, level)
        y, x = np.nonzero(m)
        c = centers(m)
        if not len(y) or len(c) < 900 or m.sum(0).max() > 25:
            raise ValueError("source stroke support or width differs")
        low, high = min(c.values()), max(c.values())
        peakx = [k for k, v in c.items() if v == low]
        axes = YAXES[n]
        records.append(
            dict(
                threshold=level,
                selected_pixels=len(x),
                covered_columns=len(c),
                total_crop_columns=X1 - X0 + 1,
                max_selected_pixels_per_column=int(m.sum(0).max()),
                center_min_arcsec=calibrate(high, axes),
                center_max_arcsec=calibrate(low, axes),
                outer_stroke_min_arcsec=calibrate(int(y.max()), axes),
                outer_stroke_max_arcsec=calibrate(int(y.min()), axes),
                center_peak_abs_axis2_arcsec=peak_interval(low, high, axes, 2),
                center_peak_abs_axis4_arcsec=peak_interval(low, high, axes, 4),
                outer_stroke_peak_abs_axis2_arcsec=peak_interval(
                    int(y.min()), int(y.max()), axes, 2
                ),
                outer_stroke_peak_abs_axis4_arcsec=peak_interval(
                    int(y.min()), int(y.max()), axes, 4
                ),
                center_positive_peak_torque_axis2_Nm=interval(
                    [min(peakx), max(peakx)], XAXES[n], 2
                ),
                center_positive_peak_torque_axis4_Nm=interval(
                    [min(peakx), max(peakx)], XAXES[n], 4
                ),
            )
        )
    keys = (
        "center_peak_abs_axis2_arcsec",
        "center_peak_abs_axis4_arcsec",
        "outer_stroke_peak_abs_axis2_arcsec",
        "outer_stroke_peak_abs_axis4_arcsec",
        "center_positive_peak_torque_axis2_Nm",
        "center_positive_peak_torque_axis4_Nm",
    )
    combined = {k: [min(r[k][0] for r in records), max(r[k][1] for r in records)] for k in keys}
    return dict(figure=n, color=kind, thresholds=records, combined_envelope=combined)


def comparison(a14, a15):
    records = []
    for level, shift in itertools.product((0, 1, 2), (-2, -1, 0, 1, 2)):
        early = centers(mask(a14, 14, "teal", level))
        poly = centers(mask(a15, 15, "purple", level))
        spline = centers(mask(a15, 15, "teal", level))
        # Same visible interior columns, shifted ±2 pixels as a declared
        # alignment sensitivity; no interpolated/inpainted points or fit.
        xs = [x for x in early if x + shift in poly and x + shift in spline]
        if len(xs) < 900:
            raise ValueError("insufficient common visible support")
        p = np.array([calibrate(early[x], YAXES[14]) for x in xs])
        q = np.array([calibrate(spline[x + shift], YAXES[15]) for x in xs])
        r = np.array([calibrate(poly[x + shift], YAXES[15]) for x in xs])

        # These are equal-column display statistics, never raw data RMSE.
        # Normalize only by displayed y span (5 vs25 arcsec), not fitted scale.
        def rms(v):
            return float(np.sqrt(np.mean(v * v)))

        def axis_samples(values, axis, guard):
            p0, p1, v0, v1 = axis
            v = np.array(values)
            return [
                v0 + (v - p0 - d0) * (v1 - v0) / (p1 + d1 - p0 - d0)
                for d0, d1 in itertools.product((-guard, guard), repeat=2)
            ]

        finite = {}
        for guard in (2, 4):
            pa = axis_samples([early[x] for x in xs], YAXES[14], guard)
            qa = axis_samples([spline[x + shift] for x in xs], YAXES[15], guard)
            ra = axis_samples([poly[x + shift] for x in xs], YAXES[15], guard)

            def bounds(v):
                return [min(v), max(v)]

            finite[str(guard)] = dict(
                spline_to_proposed_display_rms_ratio=bounds(
                    [rms(y) / rms(x) for x, y in itertools.product(pa, qa)]
                ),
                polynomial_to_proposed_display_rms_ratio=bounds(
                    [rms(y) / rms(x) for x, y in itertools.product(pa, ra)]
                ),
                normalized_shape_rms=bounds(
                    [rms(x / 5 - y / 25) for x, y in itertools.product(pa, qa)]
                ),
            )
        records.append(
            dict(
                threshold=level,
                x_shift_pixels=shift,
                independent_axis_corner_sensitivity=finite,
                common_columns=len(xs),
                total_crop_columns=X1 - X0 + 1,
                proposed_display_rms_arcsec=rms(p),
                spline_display_rms_arcsec=rms(q),
                polynomial_display_rms_arcsec=rms(r),
                spline_to_proposed_display_rms_ratio=rms(q) / rms(p),
                polynomial_to_proposed_display_rms_ratio=rms(r) / rms(p),
                fig14_vs_fig15_spline_normalized_y_rms=rms(p / 5 - q / 25),
                fig14_vs_fig15_spline_normalized_y_max=float(np.max(abs(p / 5 - q / 25))),
            )
        )
    return records


def run(root):
    arrays = {n: decode(b, n) for n, b in pinned(root).items()}
    plots = [
        characterize(arrays[n], n, k)
        for n, k in ((13, "dark"), (14, "teal"), (15, "teal"), (15, "purple"))
    ]
    comparisons = comparison(arrays[14], arrays[15])
    # Proposed and baseline visible magnitude separation persists in widest
    # registered axes and color threshold envelopes, not a raw RMSE claim.
    a, b, c, d = [q["combined_envelope"]["outer_stroke_peak_abs_axis4_arcsec"] for q in plots]
    return dict(
        doi=DOI,
        source_type="exact publisher PNG display assets, not original PDF or raw data",
        source_sha256={str(k): v[1] for k, v in ASSETS.items()},
        source_sizes={str(k): v[0] for k, v in ASSETS.items()},
        dependency_sha256=PINS,
        runner_sha256=sha(Path(__file__).read_bytes()),
        displayed_calibration_only=True,
        plots=plots,
        common_mso_display=comparisons,
        printed_msi_bound_arcsec=1,
        printed_mso_bound_arcsec=2,
        source_report_raw_residual_reproduced=False,
        source_pdf_recovered=False,
        msi_visible_stroke_peak_interval_contains_printed_1=(a[0] <= 1 <= a[1]),
        mso_visible_stroke_peak_upper_below_printed_2=b[1] < 2,
        mso_visible_stroke_peak_separated_from_baselines=b[1] < min(c[0], d[0]),
        common_display_geometry_is_not_raw_series_identity=True,
        original_numerical_acceptance=False,
        independent_hardware=False,
        new_native_dynamic_steps=0,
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
        name = ".yu-hao-stage-" + secrets.token_hex(16)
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
