"""Wang Fig11 full-delay robust root locus with explicit uncertainty conventions."""

import argparse
import cmath
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks import wang_rst_binding as w

ROOT = Path(__file__).resolve().parents[1]
DOI = w.DOI
PDF_SHA = "97f9ca78d5d95c9e1ee64526e54309ff38692aee67ffd62f8e47462ac304e41d"
PDF_BYTES = 1354191
CORE_SHA = "84d2804ff4cc1c7cebc2f4bae1685ec1139af1cb327a3cfacd5776c849a95d01"
FREQUENCIES = tuple(range(50, 801, 50))
PERTURB = (0.0, 0.1, 0.2, 0.3, 0.4)
BRANCHES = ("actual_plant_Rup_Ldown", "estimated_Rdown_Lup")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def flow(r, inductance, hz):
    omega = math.tau * hz
    return (
        cmath.exp(complex(-r / inductance, -omega) * w.H),
        -math.expm1(-r / inductance * w.H) / r * cmath.exp(-2j * omega * w.H),
    )


def denominator(design, hz, dr, dl, convention):
    if design not in (1, 2) or hz not in FREQUENCIES or dr not in PERTURB or dl not in PERTURB:
        raise ValueError("outside reviewed finite lattice")
    if convention == BRANCHES[0]:
        a, b = flow(w.RS * (1 + dr), w.L * (1 - dl), hz)
        ah, bh = flow(w.RS, w.L, hz)
    elif convention == BRANCHES[1]:
        a, b = flow(w.RS, w.L, hz)
        ah, bh = flow(w.RS * (1 - dr), w.L * (1 + dl), hz)
    else:
        raise ValueError("unknown source uncertainty convention")
    t = ah if design == 1 else abs(ah)
    p = w.P
    s1 = ah - t - 3 * p
    s3 = -t * p**3 / ah
    s2 = -1 - s1 - s3
    S = np.asarray([1, s1, s2, s3], dtype=complex)
    R = np.asarray(
        [(3 * p * (t + p) - s2 + ah * s1) / bh, (-p * p * (3 * t + p) - s3 + ah * s2) / bh]
    )
    den = np.polynomial.polynomial.polymul([1, -a], S)
    den[2:4] += b * R
    # Independent explicit old-state augmented one-tick recurrence:
    # [i(k), i(k-1), u(k-1), u(k-2), u(k-3)] -> next.
    matrix = np.asarray(
        [
            [a, 0, b, 0, 0],
            [1, 0, 0, 0, 0],
            [-R[0], -R[1], -s1, -s2, -s3],
            [0, 0, 1, 0, 0],
            [0, 0, 0, 1, 0],
        ],
        dtype=complex,
    )
    eig = np.linalg.eigvals(matrix)
    poly = np.poly(matrix)
    discrepancy = max(abs(poly - np.append(den, 0)))
    if discrepancy > 1e-11:
        raise ValueError("full delay polynomial and augmented recurrence differ")
    if dr == dl == 0:
        target = np.polynomial.polynomial.polymul([1, -t], [1, -3 * p, 3 * p * p, -(p**3)])
        if max(abs(den - target)) > 1e-12:
            raise ValueError("nominal Eq18 factor mismatch")
        if hz in (50, 200):
            prev = w.coefficients(hz, design)
            if (
                max(abs(np.asarray(prev[4]) - S)) > 1e-10
                or max(abs(np.asarray(prev[5]) - R)) > 1e-9
            ):
                raise ValueError("nominal source-bound compiler identity differs")
    roots = np.roots(den)
    return roots, eig, float(discrepancy), den


def source_boxes(path):
    import fitz

    p = Path(path).absolute()
    if not p.is_file() or p.resolve() != p or p.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked Wang PDF required")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA or not raw.startswith(b"%PDF-"):
        raise ValueError("Wang PDF identity differs")
    with fitz.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 13:
            raise ValueError("source edition differs")
        pix = doc[8].get_pixmap(matrix=fitz.Matrix(3, 3), colorspace=fitz.csRGB)
        a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)
    if a.shape != (2526, 1786, 3):
        raise ValueError("source raster geometry differs")
    a = a[520:1280, 930:1600].astype(int)
    result = {}
    # Only zoom panels. Exclude blue rectangle/arrows, black grid/text.
    # Source panel axes crop coordinates calibrated from original printed ticks.
    for design, rect, axes, zoom in (
        (
            1,
            (500, 630, 35, 334),
            (497, 631, 0.9, 1.0, 30, 338, 0.0, -0.5),
            ([0.9, 1.0], [-0.5, 0.0]),
        ),
        (
            2,
            (482, 622, 445, 740),
            (532, 623, 0.995, 1.0, 460, 589, 0.01, 0.0),
            ([0.992, 1.0], [-0.012, 0.012]),
        ),
    ):
        x0, x1, y0, y1 = rect
        r, g, b = a[y0:y1, x0:x1].transpose(2, 0, 1)
        xlo, xhi, xlv, xhv, ylo, yhi, ylv, yhv = axes

        def xr(x, xlv=xlv, xlo=xlo, xhv=xhv, xhi=xhi):
            return xlv + (x - xlo) * (xhv - xlv) / (xhi - xlo)

        def yr(y, ylv=ylv, ylo=ylo, yhv=yhv, yhi=yhi):
            return ylv + (y - ylo) * (yhv - ylv) / (yhi - ylo)

        bands = []
        for threshold in (35, 45, 60):
            color = (np.maximum.reduce([r, g, b]) - np.minimum.reduce([r, g, b]) > threshold) & (
                (r > b + 25) | (g > r + 20)
            )
            yy, xx = np.where(color)
            if len(xx) < 100:
                raise ValueError("source cloud unreadable")
            bands.append(
                (
                    [xr(int(xx.min()) + x0 - 5), xr(int(xx.max()) + x0 + 5)],
                    [yr(int(yy.max()) + y0 + 5), yr(int(yy.min()) + y0 - 5)],
                )
            )
        result[str(design)] = dict(
            real_interval=[min(x[0][0] for x in bands), max(x[0][1] for x in bands)],
            imag_interval=[min(x[1][0] for x in bands), max(x[1][1] for x in bands)],
            zoom_real=zoom[0],
            zoom_imag=zoom[1],
        )
    return result


def in_box(z, real, imag):
    return real[0] <= z.real <= real[1] and imag[0] <= z.imag <= imag[1]


def sweep(design, convention, source=None):
    count = unstable = outside = inside = match = 0
    max_poly = 0.0
    max_eig_radius_diff = 0.0
    worst = None
    extrema = []
    for hz in FREQUENCIES:
        for dr in PERTURB:
            for dl in PERTURB:
                roots, eig, err, _ = denominator(design, hz, dr, dl, convention)
                outer = max(roots, key=abs)
                radius = float(abs(outer))
                count += 1
                unstable += int(radius >= 1.0)
                max_poly = max(max_poly, err)
                max_eig_radius_diff = max(max_eig_radius_diff, abs(radius - max(abs(eig))))
                extrema.append(outer)
                if worst is None or radius > worst["radius"]:
                    worst = dict(
                        hz=hz,
                        dR=dr,
                        dL=dl,
                        radius=radius,
                        outer=[float(outer.real), float(outer.imag)],
                    )
                if source is not None:
                    if in_box(outer, source["zoom_real"], source["zoom_imag"]):
                        inside += 1
                        match += int(
                            in_box(outer, source["real_interval"], source["imag_interval"])
                        )
                    else:
                        outside += 1
    result = dict(
        design=design,
        branch=convention,
        cases=count,
        unstable_or_boundary_cases=unstable,
        worst=worst,
        outer_real_span=[float(min(z.real for z in extrema)), float(max(z.real for z in extrema))],
        outer_imag_span=[float(min(z.imag for z in extrema)), float(max(z.imag for z in extrema))],
        max_polynomial_coefficient_error=max_poly,
        max_eigen_radius_error=float(max_eig_radius_diff),
    )
    if worst["radius"] >= 1.0:
        roots, _, _, den = denominator(design, worst["hz"], worst["dR"], worst["dL"], convention)
        pole = max(roots, key=abs)
        history = [pole ** (-k) for k in range(4)]
        for _ in range(100):
            history = [-sum(den[k + 1] * history[k] for k in range(4))] + history[:3]
        expected = pole**100
        if abs(history[0] - expected) / abs(expected) > 1e-10:
            raise ValueError("unstable homogeneous recurrence differs")
        result["unstable_free_response_100_ticks"] = dict(
            magnitude=float(abs(history[0])),
            expected_magnitude=float(abs(expected)),
            relative_error=float(abs(history[0] - expected) / abs(expected)),
        )
    if source is not None:
        result.update(
            outer_inside_zoom=inside,
            outside_zoom=outside,
            inside_zoom_and_display_cloud_rectangle=match,
        )
    return result


def build(path):
    if sha((ROOT / "benchmarks/wang_rst_binding.py").read_bytes()) != CORE_SHA:
        raise ValueError("reviewed source-bound nominal code differs")
    boxes = source_boxes(path)
    cases = [sweep(d, c, boxes[str(d)]) for d in (1, 2) for c in BRANCHES]
    return dict(
        schema="oeal.wang-rst-fig11-locus/1",
        doi=DOI,
        source_pdf_sha256=PDF_SHA,
        benchmark_sha256=sha(Path(__file__).read_bytes()),
        nominal_code_sha256=CORE_SHA,
        frequencies_hz=list(FREQUENCIES),
        independent_fraction_lattice=list(PERTURB),
        source_zoom_boxes=boxes,
        cases=cases,
        scope=(
            "source Fig11 simulation pole-cloud display; two explicit finite perturbation "
            "conventions, full unsaturated linear delay; not original sweep or global proof"
        ),
        scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    data = json.dumps(build(a.source_pdf), sort_keys=True, indent=2, allow_nan=False) + "\n"
    with a.out.open("x", encoding="utf8") as f:
        f.write(data)


if __name__ == "__main__":
    main()
