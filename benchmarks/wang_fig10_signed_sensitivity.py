"""Wang Fig10 signed source display and nominal RST sensitivity; no physical replay."""

import argparse
import cmath
import hashlib
import json
import math
import os
import secrets
import stat
from pathlib import Path

from benchmarks import jakobeit_stratified as atom
from benchmarks import wang_rst_binding as base

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.1631/FITEE.1601390"
PDF_SHA = "97f9ca78d5d95c9e1ee64526e54309ff38692aee67ffd62f8e47462ac304e41d"
PINS = {
    "benchmarks/wang_rst_binding.py": (
        "84d2804ff4cc1c7cebc2f4bae1685ec1139af1cb327a3cfacd5776c849a95d01"
    ),
    "benchmarks/wang_disturbance_probe.py": (
        "8b37416444750d2c4e273a1b9dfc5ccbb9b4de94b2242a4484dab01c2fe1ef81"
    ),
    "benchmarks/jakobeit_stratified.py": (
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43"
    ),
}
FREQ = (-0.08, -0.05, -0.03, -0.02, -0.01, 0.0, 0.02, 0.05, 0.08)
# page8 reviewed axis bounds and paths; only existing two 2DOF designs.
PANELS = {
    "voltage_main": ((349.02, 503.7, 570.78, 455.64, -0.5, 0.5, 4.0), ((9422,), (9421,))),
    "voltage_inset": ((448.86, 503.7, 536.16, 487.2, -0.1, 0.1, 0.4), ((9438, 9439), (9437,))),
    "noise_main": ((348.0, 504.12, 702.66, 598.8, -0.5, 0.5, 1.4), ((9475,), (9474,))),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(path, digest, size=None):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file() or (size is not None and p.stat().st_size != size):
        raise ValueError("exact unlinked source required")
    raw = p.read_bytes()
    if sha(raw) != digest:
        raise ValueError("reviewed byte identity differs")
    return raw


def transfer(ratio, design, port):
    """Eq22 evaluated at signed f/fs, including both computation-delay factors."""
    if not math.isfinite(ratio) or not -0.5 <= ratio <= 0.5:
        raise ValueError("signed normalized frequency outside Nyquist")
    if design not in (1, 2) or port not in ("voltage", "noise"):
        raise ValueError("reviewed design and port required")
    a, b, _, t, S, R, _ = base.coefficients(200, design)
    x = cmath.exp(-2j * math.pi * ratio)
    sigma = sum(v * x**i for i, v in enumerate(S))
    rho = sum(v * x**i for i, v in enumerate(R))
    numerator = b * x * x * (sigma if port == "voltage" else -rho)
    den = (1 - a * x) * sigma + b * x * x * rho
    out = numerator / den
    # Independent factorized denominator and direct Horner numerator.
    horner = 0j
    for term in reversed(S if port == "voltage" else tuple(-v for v in R)):
        horner = term + x * horner
    oracle = b * x * x * horner / ((1 - t * x) * (1 - base.P * x) ** 3)
    reduced = b * x * x * horner / (1 - base.P * x) ** 3
    if abs(out - oracle) > 1e-9:
        raise ValueError("full characteristic polynomial differs")
    return out, abs(out - oracle), abs(out - reduced)


def split(points):
    levels = [points]
    while len(levels[-1]) > 1:
        prev = levels[-1]
        levels.append(
            [
                ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                for a, b in zip(prev[:-1], prev[1:], strict=True)
            ]
        )
    return [v[0] for v in levels], [v[-1] for v in levels[::-1]]


def ys(points, lo, hi, depth=6):
    """Conservative Bezier hull over an aperture; line ranges clipped exactly."""
    xs = [p[0] for p in points]
    if max(xs) < lo or min(xs) > hi:
        return []
    if len(points) == 2:
        a, b = points
        if a[0] == b[0]:
            return [a[1], b[1]]
        q = sorted(((lo - a[0]) / (b[0] - a[0]), (hi - a[0]) / (b[0] - a[0])))
        return [a[1] + v * (b[1] - a[1]) for v in (max(0.0, q[0]), min(1.0, q[1]))]
    if not depth or min(xs) >= lo and max(xs) <= hi:
        return [p[1] for p in points]
    left, right = split(points)
    return ys(left, lo, hi, depth - 1) + ys(right, lo, hi, depth - 1)


def source_interval(drawings, panel, design, ratio, guard):
    (x0, x1, y0, y1, f0, f1, top), ids = PANELS[panel]
    x = x0 + (ratio - f0) / (f1 - f0) * (x1 - x0)
    values = []
    for i in ids[design - 1]:
        d = drawings[i]
        if design == 1:
            if tuple(round(v, 3) for v in d["color"]) != (0.851, 0.325, 0.098):
                raise ValueError("orange solid trace identity differs")
        elif d["fill"] != (0.0, 0.0, 1.0):
            raise ValueError("blue dashed trace identity differs")
        for item in d["items"]:
            if item[0] == "re":
                r = item[1]
                if r.x0 <= x + guard and r.x1 >= x - guard:
                    values.extend((r.y0, r.y1))
            elif item[0] in ("l", "c"):
                values.extend(ys([(p.x, p.y) for p in item[1:]], x - guard, x + guard))
            else:
                raise ValueError("unexpected source vector primitive")
    if not values:
        return None
    scale = top / (y0 - y1)
    low = max(0.0, (y0 - max(values) - guard) * scale)
    high = min(top, (y0 - min(values) + guard) * scale)
    if low > high:
        raise ValueError("display extraction outside axis")
    return [low, high]


def experiment(pdf):
    raw = exact(pdf, PDF_SHA, 1354191)
    for path, digest in PINS.items():
        exact(ROOT / path, digest)
    import fitz

    with fitz.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 13 or len(doc[7].get_drawings()) != 9485:
            raise ValueError("reviewed source page geometry differs")
        drawings = doc[7].get_drawings()
        rows = []
        for panel in PANELS:
            port = "noise" if panel == "noise_main" else "voltage"
            for design in (1, 2):
                for f in FREQ:
                    out, err, wrong = transfer(f, design, port)
                    intervals = [
                        source_interval(drawings, panel, design, f, g) for g in (0.75, 1.5)
                    ]
                    statuses = [
                        (
                            "no_vector_support_above_axis"
                            if abs(out) > PANELS[panel][0][-1]
                            else "no_vector_support"
                        )
                        if v is None
                        else "axis_ceiling_not_numeric"
                        if v[1] == PANELS[panel][0][-1] < abs(out)
                        else "within"
                        if v[0] <= abs(out) <= v[1]
                        else "outside"
                        for v in intervals
                    ]
                    rows.append(
                        dict(
                            panel=panel,
                            design=design,
                            frequency_over_fs=f,
                            frequency_hz=f * 10000,
                            computed_magnitude=abs(out),
                            unit="A/V" if port == "voltage" else "1",
                            primary_interval=intervals[0],
                            wide_interval=intervals[1],
                            primary_status=statuses[0],
                            wide_status=statuses[1],
                            factorized_parity=err,
                            wrong_reduced_denominator_error=wrong,
                        )
                    )
    return dict(
        doi=DOI,
        source_pdf_sha256=PDF_SHA,
        runner_sha256=sha(Path(__file__).read_bytes()),
        dependencies=PINS,
        source_page=8,
        source_control_period_s=base.H,
        source_electrical_hz=200,
        source_target_bandwidth_hz=500,
        nominal_pole=base.P,
        guards_page_points=[0.75, 1.5],
        rows=rows,
        dc_vpi_not_modeled=True,
        original_native_replayed=False,
        original_numerical_acceptance=False,
        independent_hardware=False,
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args(argv)
    path = atom.checked_output(a.output, ROOT, a.verify_only)
    with atom.output_directory(path) as fd:
        raw = (
            json.dumps(experiment(a.pdf), sort_keys=True, indent=2, allow_nan=False) + "\n"
        ).encode()
        atom.checked_output(path, ROOT, a.verify_only)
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
        name = ".wang-signed-stage-" + secrets.token_hex(16)
        stage = os.open(
            name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd
        )
        try:
            atom.write_stage(stage, raw)
            atom.checked_output(path, ROOT, False)
            atom.same_parent(path, fd)
            os.link(name, path.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(name, dir_fd=fd)


if __name__ == "__main__":
    main()
