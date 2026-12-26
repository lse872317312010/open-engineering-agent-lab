"""Evaluate Maxwell stress by NumPy FFT of the two retained FEM boundary rings."""

import argparse
import csv
import io
import json
import math
import tempfile
from pathlib import Path

import numpy as np
from extract_rings import BYTES_PER_ANGLE, COUNT, RADII_M, entries, matched_samples
from harmonics import LENGTH_M, read
from native import ORIGIN, POINTS, digest, require
from verify import check, measures, read_native

HERE = Path(__file__).resolve().parent
REGISTER = "77b65bd3e58868320e9b20be73a7b185ae2ee93c"
RING_SHA = "e01a3287d92b3ffc53a25d696c957b84bbacd0006e978658ce07b4fb24a45e86"
MU0 = 4e-7 * math.pi
LIMITS = (64, 129, 257, 258)


def torques(samples, angle_rad):
    """Use real harmonic amplitudes represented by c - i*s. z is the log radius."""
    require(samples.shape == (2, COUNT) and np.isfinite(samples).all(), "ring samples")
    require(math.isfinite(angle_rad), "angle")
    width = math.log(RADII_M[1] / RADII_M[0])
    order = np.arange(1, COUNT // 2 + 1, dtype=float)
    # Split the DC component before the FFT so a constant has no spurious harmonics.
    means = np.mean(samples, axis=1)
    terms = np.fft.rfft(samples - means[:, None], axis=1) / COUNT
    terms[:, 0] = means
    f, g = 2 * terms[:, 1:]
    # At Nyquist each local cosine already has unit amplitude in a one-sided DFT.
    f[-1] = terms[0, -1].real
    g[-1] = terms[1, -1].real
    f *= np.exp(-1j * order * angle_rad)
    product = (f * g.conjugate()).imag
    contributions = math.pi * LENGTH_M / MU0 * order**2 * product / np.sinh(order * width)
    totals = {str(k): math.fsum(contributions[:k]) for k in LIMITS}

    # Direct stress at the geometric mean radius using only resolvable harmonics.
    mid = math.sqrt(RADII_M[0] * RADII_M[1])
    fields = np.zeros_like(terms)
    fields[1, 0] = (terms[0, 0] - terms[1, 0]) / (width * mid)
    h = order[:-1]
    a = (f[:-1] + g[:-1]) / (2 * np.cosh(h * width / 2))
    dz = h * (g[:-1] - f[:-1]) / (2 * np.sinh(h * width / 2))
    fields[0, 1:-1] = 1j * h * a / (2 * mid)
    fields[1, 1:-1] = -dz / (2 * mid)
    br, bt = np.fft.irfft(fields * COUNT, n=COUNT, axis=1)
    stress = math.tau * LENGTH_M * mid**2 / MU0 * math.fsum(br * bt) / COUNT
    require(abs(stress - totals["257"]) <= 1e-10, "midpoint stress vs harmonic sum")
    return totals, stress


def stats(a, b):
    delta = [x - y for x, y in zip(a, b, strict=True)]
    return {
        "peak_abs_nm": max(map(abs, delta)),
        "rms_nm": math.sqrt(math.fsum(x * x for x in delta) / len(delta)),
    }


def calculate(sweep, raw):
    require(len(raw) == POINTS * BYTES_PER_ANGLE, "incomplete or duplicate boundary")
    native = read_native(sweep)
    buf = io.StringIO()
    out = csv.writer(buf, lineterminator="\n")
    out.writerow(
        [
            "index",
            "mechanical_deg",
            "solution_sha256",
            "sample_sha256",
            "block_nm",
            "gap_nm",
            *[f"k{k}_nm" for k in LIMITS],
            "mid_stress_nm",
        ]
    )
    stresses = []
    result = {str(k): [] for k in LIMITS}
    for i, (item, point) in enumerate(zip(entries(sweep), native, strict=True)):
        chunk = raw[i * BYTES_PER_ANGLE : (i + 1) * BYTES_PER_ANGLE]
        x = np.frombuffer(chunk, dtype="<f8").reshape(2, COUNT)
        nm, stress = torques(x, math.radians(ORIGIN + i / 2))
        for k, series in result.items():
            series.append(nm[k])
        stresses.append(stress)
        out.writerow(
            [
                i,
                i / 2,
                item["solution_sha256"],
                digest(chunk),
                point.block,
                point.gap,
                *nm.values(),
                stress,
            ]
        )
    report = {
        "registration": REGISTER,
        "rings_sha256": digest(raw),
        "radii_m": list(RADII_M),
        "nodes_per_ring": COUNT,
        "angles": POINTS,
        "primary_cutoff": 257,
        "stress_vs_sum": stats(stresses, result["257"]),
        "cutoffs": {
            k: {
                "grid_1_deg": measures(t[::2]),
                "grid_half_deg": measures(t),
                "vs_block": stats(t, [p.block for p in native]),
                "vs_gap": stats(t, [p.gap for p in native]),
                "vs_primary": stats(t, result["257"]),
            }
            for k, t in result.items()
        },
    }
    return report, buf.getvalue().encode("ascii")


def review(sweep, directory, *, publish=False, solutions=None, pinned=False):
    raw = read(directory / "rings.bin")
    if pinned:
        require(digest(raw) == RING_SHA, "published ring data changed")
    if solutions is not None:
        require(raw == b"".join(matched_samples(sweep, solutions)), "ring samples vs solutions")
    result, table = calculate(sweep, raw)
    text = (json.dumps(result, indent=2, allow_nan=False) + "\n").encode("ascii")
    for name, data in (("trace.csv", table), ("report.json", text)):
        path = directory / name
        if publish:
            with path.open("xb") as stream:
                stream.write(data)
        else:
            require(read(path) == data, "ring replay mismatch: " + name)
    require(
        {p.name for p in directory.iterdir()} == {"rings.bin", "report.json", "trace.csv"},
        "ring inventory",
    )
    return result


def published(solutions=None):
    from archive import unpack

    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp).resolve()
        unpack(target)
        check(target)
        return review(target, HERE / "rings", solutions=solutions, pinned=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--solutions", type=Path, help="also parse and compare every original .ans and .fem"
    )
    cli.add_argument("--local", nargs=2, type=Path, metavar=("SWEEP", "RINGS"))
    args = cli.parse_args()
    if args.local:
        check(args.local[0])
        info = review(*args.local, solutions=args.solutions)
    else:
        info = published(args.solutions)
    print(json.dumps(info, indent=2, allow_nan=False))
