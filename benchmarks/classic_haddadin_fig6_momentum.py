"""Exact classic Haddadin Fig6 vector-selected scalar momentum observer check."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import zipfile
from pathlib import Path

import numpy as np

DOI = "10.1109/tro.2017.2723903"
BASE = "4e4cd7c3e706da49d27bed0df295890adeb80f6f"
ARCHIVE = (10485782, "56155cd4e0d0ed669e8fa6f4d4cada09013f1ad2a4359ad95306298780effdae")
MEMBER = "papers/2017_Haddadin_robot-collisions.pdf"
PDF = (2124082, "9c77965309d17cb2e4c1a5ae9b6975af47e539fdd86141886f20ea551dcf7d7f")
CORE = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
SAMPLES_MS = (4, 8, 12, 14, 16, 20, 24, 30, 45, 60, 75, 84, 90, 94, 115, 125, 140)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(path, identity):
    path = Path(path).absolute()
    if path.resolve() != path or not path.is_file() or path.stat().st_size != identity[0]:
        raise ValueError("exact unlinked source required")
    raw = path.read_bytes()
    if sha(raw) != identity[1]:
        raise ValueError("reviewed source digest differs")
    return raw


def affine(points, values):
    a, b = np.polyfit(points, values, 1)
    err = float(np.max(abs(a * np.asarray(points) + b - values)))
    if a == 0 or err > 0.03:
        raise ValueError("vector axis anchor differs")
    return float(a), float(b), err


def line_items(draw, legend=False):
    items = draw["items"]
    if any(x[0] != "l" for x in items):
        raise ValueError("source line type differs")
    if legend:
        _, p, q = items[0]
        if not (210 < p.x < 211 and 232 < q.x < 233 and p.y == q.y):
            raise ValueError("expected detached legend swatch")
        items = items[1:]
    if any(x[2] != y[1] for x, y in zip(items[:-1], items[1:], strict=True)):
        raise ValueError("noncontiguous display line")
    return items


def interval(items, x, dx, y_axis, stroke):
    """Selected local display aperture only; no regenerated source graph."""
    values = []
    for _, p, q in items:
        if q.x < p.x:
            raise ValueError("backtracking source line")
        lo, hi = max(p.x, x - dx), min(q.x, x + dx)
        if hi < lo:
            continue
        if q.x == p.x:
            values += [p.y, q.y]
        else:
            values += [p.y + (q.y - p.y) * (v - p.x) / (q.x - p.x) for v in (lo, hi)]
    if not values:
        raise ValueError("selected sample not supported")
    a, b, _ = y_axis
    y = [a * v + b for v in values]
    dy = abs(a) * stroke + y_axis[2]
    return min(y) - dy, max(y) + dy


def source(archive):
    import io

    import fitz

    if fitz.VersionBind != "1.26.6":
        raise ValueError("reviewed vector decoder version required")
    with zipfile.ZipFile(io.BytesIO(exact(archive, ARCHIVE))) as z:
        if z.namelist().count(MEMBER) != 1:
            raise ValueError("archive member identity differs")
        raw = z.read(MEMBER)
    if (len(raw), sha(raw)) != PDF:
        raise ValueError("reviewed source PDF differs")
    with fitz.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 21:
            raise ValueError("source page count differs")
        page = doc[12]
        text = page.get_text()
        equation_text = doc[7].get_text()
        if not all(x in text for x in ("Fig. 6.", "kO ,i = 15", "150 s", "q01", "q02")):
            raise ValueError("Fig6 caption differs")
        if not all(x in equation_text for x in ("(47)", "(48)", "KO(τ ext −r)")):
            raise ValueError("source observer equation differs")
        draws = page.get_drawings()
        if len(draws) != 1232 or page.get_images():
            raise ValueError("source vector inventory differs")
        # Reviewed outline glyph transcriptions (not text extraction): y=0,2,4,6,8,10;
        # x=0,20,40,60,80,100,120,140. Repeated glyph paths and axis anchors checked.
        if [len(draws[i]["items"]) for i in range(7, 14)] != [16, 19, 22, 20, 20, 14, 16]:
            raise ValueError("reviewed torque tick glyphs differ")
        if [len(draws[i]["items"]) for i in range(14, 32)] != (
            [16, 19, 16, 22, 16, 20, 16, 20, 16, 14, 16, 16, 14, 19, 16, 14, 22, 16]
        ):
            raise ValueError("reviewed time tick glyphs differ")
        if [len(draws[i]["items"]) for i in range(162, 167)] != [23, 10, 37, 26, 10]:
            raise ValueError("reviewed t[ms] outline differs")
        grid_x = [draws[i]["rect"].x0 for i in range(99, 121, 3)]
        grid_y = [draws[i]["rect"].y0 for i in range(81, 97, 3)]
        x_axis = affine(grid_x, np.arange(8) * 20.0)
        y_axis = affine(grid_y, np.arange(6) * 2.0)
        for i, n, color in (
            (125, 20, (0.270588, 0.270588, 0.270588)),
            (127, 547, (0.8, 0.270588, 0.270588)),
            (128, 561, (0.270588, 0.270588, 0.8)),
        ):
            q = draws[i]
            if (
                len(q["items"]) != n
                or max(abs(a - b) for a, b in zip(q["color"], color, strict=True)) > 1e-5
            ):
                raise ValueError("reviewed input/response vector style differs")
        gray = line_items(draws[125], True)
        red = line_items(draws[127])
        blue = line_items(draws[128], True)
        edges = [(p, q) for _, p, q in gray if abs(p.y - q.y) > 1.0]
        if len(edges) != 2 or not (edges[0][1].y < edges[0][0].y and edges[1][1].y > edges[1][0].y):
            raise ValueError("reviewed displayed torque steps differ")
        a, b, _ = x_axis
        times = [(a * v.x + b) / 1000 for edge in edges for v in edge]
        if not (0.0095 < times[0] < times[1] < 0.0105 and 0.0795 < times[2] < times[3] < 0.0805):
            raise ValueError("unexpected source step edge")
        # Conditional displayed input 0/10 Nm; finite ramp times derived from vector edges.
        # Only discrete response apertures, no graph or raw trace emitted.
        stroke = draws[127]["width"] / 2
        d_x = stroke + x_axis[2] / abs(a)
        points = []
        for t in SAMPLES_MS:
            x = (t - b) / a
            points.append(
                dict(
                    t_ms=t,
                    red_Nm=interval(red, x, d_x, y_axis, stroke),
                    blue_Nm=interval(blue, x, d_x, y_axis, stroke),
                )
            )
        return times, points, d_x * abs(a) / 1000, x_axis[2], y_axis[2]


def advance(y, u0, u1, dt, k):
    """Independent analytic first-order response to an affine input segment."""
    if dt <= 0 or k <= 0 or not math.isfinite(k):
        raise ValueError("positive duration/gain required")
    a = math.exp(-k * dt)
    h = -math.expm1(-k * dt)
    return a * y + h * u0 + (u1 - u0) * (1 - h / (k * dt))


def drive(t, edges):
    a, b, c, d = edges
    if t <= a or t >= d:
        return 0.0
    if t < b:
        return 10 * (t - a) / (b - a)
    if t <= c:
        return 10.0
    return 10 * (d - t) / (d - c)


def solve(t, edges, k=150.0, sign=1.0, offset=0.0, native=False):
    if t <= 0:
        return 0.0
    if native:
        from oeal import multiphysics

        if sha(Path(multiphysics.__file__).read_bytes()) != CORE:
            raise ValueError("reviewed native RK4 differs")
    cuts = [0.0, *[v for v in edges if 0 < v < t], t]
    y = 0.0
    for left, right in zip(cuts[:-1], cuts[1:], strict=True):
        if native:
            n = math.ceil((right - left) / 0.000025)
            h = (right - left) / n
            for j in range(n):

                def rhs(ti, x):
                    return k * (sign * drive(ti, edges) + offset - x)

                y = float(multiphysics.rk4(rhs, left + j * h, np.array([y]), h)[0])
        else:
            y = advance(
                y,
                sign * drive(left, edges) + offset,
                sign * drive(right, edges) + offset,
                right - left,
                k,
            )
    return y


def replay(archive):
    edges, points, dt, axis_xerr, axis_yerr = source(archive)
    outcomes = {}
    for label, k, sign, offset, shift in (
        ("source_gain_150", 150.0, 1.0, 0.0, 0.0),
        ("wrong_gain_15", 15.0, 1.0, 0.0, 0.0),
        ("wrong_sign", 150.0, -1.0, 0.0, 0.0),
        ("two_ms_late_input", 150.0, 1.0, 0.0, 0.002),
        ("conditional_disturbance_half_Nm", 150.0, 1.0, 0.5, 0.0),
    ):
        ext = [v + shift for v in edges]
        matches = 0
        worst = 0.0
        numerical = 0.0
        for point in points:
            t = point["t_ms"] / 1000
            center = solve(t, ext, k, sign, offset)
            n = solve(t, ext, k, sign, offset, True)
            numerical = max(numerical, abs(center - n))
            for key in ("red_Nm", "blue_Nm"):
                lo, hi = point[key]
                gap = max(lo - center, center - hi, 0.0)
                matches += gap == 0
                worst = max(worst, gap)
            if label == "source_gain_150":
                point["conditional_exact_Nm"] = center
                point["native_rk4_Nm"] = n
        outcomes[label] = {
            "overlap_count": matches,
            "max_outside_display_Nm": worst,
            "max_native_reference_error_Nm": numerical,
        }
    if max(v["max_native_reference_error_Nm"] for v in outcomes.values()) > 1e-8:
        raise ValueError("independent scalar/RK4 mismatch")
    return dict(
        schema="oeal.classic-haddadin-fig6-momentum/1",
        doi=DOI,
        base=BASE,
        archive_sha256=ARCHIVE[1],
        pdf_sha256=PDF[1],
        native_core_sha256=CORE,
        runner_sha256=sha(Path(__file__).read_bytes()),
        source_page=13,
        source_model_scope="Eq47-48 scalar ideal momentum residual, exact M/beta assumed",
        displayed_input_edge_times_ms=[v * 1000 for v in edges],
        display_time_half_aperture_ms=dt * 1000,
        axis_time_max_anchor_error_ms=axis_xerr,
        axis_torque_max_anchor_error_Nm=axis_yerr,
        selected_display_samples=points,
        comparisons=len(points) * 2,
        outcomes=outcomes,
        source_is_author_lab_public_copy=True,
        source_redistribution_license_confirmed=False,
        raw_graph_reconstructed=False,
        original_signal_samples_available=False,
        actual_robot_dynamics_known=False,
        actual_velocity_observer_reproduced=False,
        physical_safety_acceptance=False,
        hardware_acceptance=False,
        scientific_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    out = a.output.absolute()
    if out.parent.resolve() != out.parent or out.exists() or out.is_symlink():
        raise ValueError("fresh canonical private output required")
    raw = (json.dumps(replay(a.archive), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with out.open("xb") as f:
        f.write(raw)


if __name__ == "__main__":
    main()
