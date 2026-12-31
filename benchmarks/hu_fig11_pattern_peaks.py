# ruff: noqa: E501
"""Hu Fig11 operator-local vector peak comparison and conditional native holds."""

from __future__ import annotations

import argparse
import cmath
import hashlib
import json
import math
from collections import deque
from pathlib import Path

import numpy as np

from benchmarks import ab3_hu as old
from benchmarks import reproduce_hu_fscd as hu
from oeal.foc import average_svpwm
from oeal.models import MotorParameters

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.1109/TTE.2025.3619989"
PDF = (4287763, "785cbaadc2ccc0520bf99ac14cf90da2f4a531fa864be0dd7e69eea1be5c02f6")
PINS = {
    "benchmarks/ab3_hu.py": "125768623a71e5e0343c6496029aab7a855de7f4b69e805bde755d5de167842e",
    "benchmarks/ab4_hu.py": "fe9770a7ca67726ab4b166289b2cccab6c4c1be6205199d10a808b52fa122895",
    "benchmarks/ab4_hu_facts.json": "012928eba004d30278b1d91f7275b23b212339a17d20607030987d6beb3be16e",
    "benchmarks/reproduce_hu_fscd.py": "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093",
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
R, L, FE, TS, BUS = 0.57, 0.00375, 125.0, 0.0001, 300.0
PSI = 0.08853484  # Earlier Fig12a effective flux proxy, not a Fig11 fit or measured PM flux.
GAINS = (0.2, 0.3, 0.4, 0.5)
PATTERNS = {
    # curve strokes, horizontal grid, vertical major grid, black reference, legend sample
    "dual": ((119, 138, 157, 176), 35, 31, 195, (201, 208, 215, 222)),
    "dq": ((323, 342, 361), 243, 239, 380, (386, 393, 400)),
    "ab": ((501, 520, 539), 421, 417, 558, (564, 571, 578)),
}
COLORS = (
    (0.906000018119812, 0.19200000166893005, 0.20000000298023224),
    (0.2939999997615814, 0.5450000166893005, 0.7490000128746033),
    (0.37299999594688416, 0.7179999947547913, 0.3610000014305115),
    (1.0, 0.5490000247955322, 0.09799999743700027),
)
DIGIT_PATHS = (38, 55, 22, 50)  # Source glyph topology after K=0.; independently OCR-reviewed.


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_pins():
    for rel, digest in PINS.items():
        p = ROOT / rel
        require(
            p.resolve() == p and sha(p.read_bytes()) == digest, "reviewed Hu dependency differs"
        )


def source(path):
    import fitz

    p = Path(path).absolute()
    require(
        p.resolve() == p and p.is_file() and p.stat().st_size == PDF[0],
        "exact unlinked Hu AAM required",
    )
    raw = p.read_bytes()
    require(sha(raw) == PDF[1], "Hu AAM bytes differ")
    with fitz.open(stream=raw, filetype="pdf") as doc:
        require(len(doc) == 12, "Hu AAM edition differs")
        page = doc[7]
        ds = page.get_drawings()
        text = " ".join(page.get_text().split())
        require(
            len(ds) == 580 and all(t in text for t in ("Fig. 11.", "1500", "10 kHz", "50 µs")),
            "Hu Fig11 vector/text identity differs",
        )
    return ds


def centroid(rect, axis):
    return (getattr(rect, axis + "0") + getattr(rect, axis + "1")) / 2


def extract(ds):
    result, calibration = {}, {}
    for name, (strokes, gy, gx, ref, legends) in PATTERNS.items():
        yy = [centroid(ds[gy + i]["rect"], "y") for i in range(7)]
        xx = [centroid(ds[gx + i]["rect"], "x") for i in range(4)]
        sy, sx = (yy[0] - yy[-1]) / 6, (xx[-1] - xx[0]) / 1.5
        require(10.4 < sy < 10.41 and 44.3 < sx < 44.7, "Hu Fig11 tick scale differs")
        require(
            max(abs(y - (yy[0] - i * sy)) for i, y in enumerate(yy)) < 0.005
            and max(abs(x - (xx[0] + i * sx / 2)) for i, x in enumerate(xx)) < 0.015,
            "Hu Fig11 vector tick calibration differs",
        )

        def amps(y, origin=yy[0], scale=sy):
            return 1 + (origin - y) / scale

        def times(x, origin=xx[0], scale=sx):
            return (x - origin) / scale

        # Black filled dashed step: verify observed plateau and near-0.1 ms vertical extent.
        d = ds[ref]
        require(
            d["type"] == "f"
            and d["fill"] == (0.0, 0.0, 0.0)
            and len(d["items"]) in (341, 343, 345),
            "Hu Fig11 reference vector differs",
        )
        points = [(v.x, amps(v.y)) for item in d["items"] for v in item[1:] if hasattr(v, "x")]
        mid = [times(x) for x, y in points if 1.8 < y < 6.4]
        plateau = [y for x, y in points if times(x) > 0.25]
        require(
            mid
            and 0.08 < min(mid) < 0.1 < max(mid) < 0.12
            and plateau
            and 6.5 < min(plateau) <= max(plateau) < 6.7,
            "Hu Fig11 reference step unsupported",
        )
        calibration[name] = dict(
            pt_per_A=sy,
            pt_per_ms=sx,
            ref_edge_ms=[min(mid), max(mid)],
            ref_high_A=[min(plateau), max(plateau)],
        )
        result[name] = {}
        for index, (stroke, legend) in enumerate(zip(strokes, legends, strict=True)):
            path, mark = ds[stroke], ds[legend]
            require(
                path["type"] == mark["type"] == "s"
                and path["color"] == mark["color"] == COLORS[index]
                and len(path["items"]) == 19
                and all(i[0] == "l" for i in path["items"])
                and len(mark["items"]) == 1
                and abs(path["width"] - 1) < 0.001
                and tuple(len(ds[legend - k]["items"]) for k in range(5, 0, -1))
                == (63, 20, 25, 9, DIGIT_PATHS[index]),
                "Hu Fig11 curve/legend glyph differs",
            )
            pts = [v for item in path["items"] for v in item[1:]]
            peak = max(amps(v.y) for v in pts)
            first = min(pts, key=lambda v: v.x)
            # 1 pt includes half line stroke and half tick width/calibration; 2 pt broader.
            # Source vector vertex extrema, not recovered ADC samples or unseen peak ripple.
            result[name][str(GAINS[index])] = dict(
                peak_center_A=peak,
                peak_display_1pt_A=[peak - 1 / sy, peak + 1 / sy],
                peak_display_2pt_A=[peak - 2 / sy, peak + 2 / sy],
                initial_center_A=amps(first.y),
                visible_path_segments=len(path["items"]),
                overshoot_center_percent=100 * max(0.0, peak - 6.6) / 5.0,
            )
    return result, calibration


def independent_coeff(c, pattern):
    a = -R / L - 1j * c.w
    g = cmath.exp(a * c.h)
    h = cmath.exp(-1j * c.w * c.h) * (1 - math.exp(-R * c.h / L)) / (R / L)
    terms = []
    for j in range(2):
        term = g ** (1 - j) * h
        if pattern == "ab":
            term *= cmath.exp(-1j * c.w * c.h * ((j - 1) % 2))
        terms.append(term)
    p, q = terms[1], terms[0]
    x, y = (2, 1) if pattern == "dual" else (1, 0)
    return (
        g * g,
        p,
        q,
        (
            x * p.conjugate(),
            (1 - x) * p.conjugate() + q.conjugate(),
            p.conjugate() + y * q.conjugate(),
            (1 - y) * q.conjugate(),
        ),
    )


def trial(pattern, gain_k, alpha, *, wrong_epoch=False, bus=BUS):
    require(
        pattern in PATTERNS
        and gain_k in GAINS[: len(PATTERNS[pattern][0])]
        and alpha in (0.0, 0.1)
        and math.isfinite(bus)
        and bus > 0,
        "outside source-visible pattern/gain or conditional parameter",
    )
    c = hu.Case(R, L, FE, TS, 2, 1)
    if pattern == "ab":
        actual = old.coefficients(c, True)
    else:
        actual = hu.paper_parts(c, pattern == "dual")
    G, p, q, (a, b, y, d) = actual
    Gi, pi, qi, (ai, bi, yi, di) = independent_coeff(c, pattern)
    require(
        max(
            abs(x - z)
            for x, z in zip((G, p, q, a, b, y, d), (Gi, pi, qi, ai, bi, yi, di), strict=True)
        )
        < 1e-13,
        "Hu independent coefficient disagreement",
    )
    kg = gain_k * L / hu.paper_normalizer(p, q)
    kgi = gain_k * L / abs(pi + qi) ** 2
    eta = -1 if pattern == "ab" else -1.5
    ra = alpha / TS * L * cmath.exp(1j * eta * c.w * c.h)
    fb = ra / L
    g, h, emf = c.substep()
    initial = 1.6j
    ff = (L * (1 - G) * initial + 1j * c.w * PSI * emf * (1 + g)) / (p + q)
    limit = bus / math.sqrt(3)
    require(abs(ff) < limit, "initial voltage outside linear modulation")
    motor = MotorParameters(R, L, L, PSI, 5, 0.002)

    def words(k, u1, u2):
        # First new word applied at epoch 2k+1, second at 2k+2.
        return [
            (
                u
                * cmath.exp(
                    1j
                    * c.w
                    * c.h
                    * (2 * k + (0 if wrong_epoch else 1) + (0 if pattern == "ab" else j))
                ),
                k,
            )
            for j, u in enumerate((u1, u2))
        ]

    queue = deque(words(-1, ff, ff)[-1:])
    qi_queue = deque(words(-1, ff, ff)[-1:])
    x = np.array([0.0, 1.6])
    z = initial
    prev = initial
    old_u2 = ff
    e1 = e2 = dv_old = 0j
    e1i = e2i = memory = 0j
    trace, other = [], []
    max_gap = max_word = max_coeff_gap = peak_v = 0.0
    first_apply = None
    for k in range(18):
        native = complex(*x)
        ref = initial if k == 0 else 6.6j
        trace.append(native)
        other.append(z)
        max_gap = max(max_gap, abs(native - z))
        if k == 17:
            break  # terminal sample no extra actuation
        e = ref - native
        dv = kg * (e + (p * fb - G) * e1 + q * fb * e2)
        u2 = old_u2 + y * dv + d * dv_old - ra * (native - prev)
        u1 = u2 - (y - a) * dv
        # Independent position form of Eq18, independent controller state and
        # independently integrated analytic plant, no native measured inputs.
        ei = ref - z
        mem = memory + kgi * (ei - Gi * e1i + fb * (pi * e1i + qi * e2i))
        bias = ff - ra * (z - initial)
        v1 = bias + ai * mem + bi * memory
        v2 = bias + yi * mem + di * memory
        peak_v = max(peak_v, abs(u1), abs(u2), abs(v1), abs(v2))
        require(peak_v < limit, "voltage headroom exceeded; no unverified saturation")
        max_word = max(max_word, abs(u1 - v1), abs(u2 - v2))
        max_coeff_gap = max(max_coeff_gap, abs(kg - kgi))
        if pattern != "dual":
            require(
                abs(u1 - u2) < 1e-10 and abs(v1 - v2) < 1e-10, "constant pattern unequal commands"
            )
        prev, old_u2, e2, e1, dv_old = native, u2, e1, e, dv
        e2i, e1i, memory = e1i, ei, mem
        queue.extend(words(k, u1, u2))
        qi_queue.extend(words(k, v1, v2))
        for j in range(2):
            issued, owner = queue.popleft()
            exact_issued, owner_i = qi_queue.popleft()
            require(owner == owner_i, "native/analytic issued epoch differs")
            epoch = 2 * k + j
            if owner == 1 and first_apply is None:
                first_apply = epoch
            at = epoch * c.h
            alpha_v, beta_v, _ = average_svpwm(issued.real, issued.imag, bus)
            require(abs(complex(alpha_v, beta_v) - issued) < 1e-10, "linear SVPWM hold differs")
            x = hu.advance_electrical(c, motor, x, at, alpha_v, beta_v, 32)
            # Independent exact SPMSM complex hold: stationary voltage projected at start.
            decay = complex(-R / L, -c.w)
            gg = cmath.exp(decay * c.h)
            hh = cmath.exp(-1j * c.w * c.h) * (-math.expm1(-R / L * c.h)) / (R / L)
            ee = (gg - 1) / decay
            dq = exact_issued * cmath.exp(-1j * c.w * at)
            z = gg * z + (hh * dq - ee * 1j * c.w * PSI) / L
            max_gap = max(max_gap, abs(complex(*x) - z))
    require(
        first_apply == 3 and max_gap < 1e-8 and max_word < 1e-6,
        "Hu analytic/native or epoch disagreement",
    )
    peak = max(v.imag for v in trace)
    return dict(
        pattern=pattern,
        K=gain_k,
        conditional_alpha_A=alpha,
        wrong_angle_epoch=wrong_epoch,
        samples=len(trace),
        native_holds=34,
        first_new_word_epoch=first_apply,
        first_response_sample=next(i for i, v in enumerate(trace) if abs(v - initial) > 1e-7),
        q_peak_A=peak,
        overshoot_percent=100 * max(0, peak - 6.6) / 5,
        peak_v=peak_v,
        voltage_margin_v=limit - peak_v,
        max_abs_d_A=max(abs(v.real) for v in trace),
        max_native_analytic_A=max_gap,
        max_independent_word_V=max_word,
        max_gain_difference=max_coeff_gap,
    )


def relation(a, b):
    # Positive means constant-pattern peak greater than dual.
    if b[0] > a[1]:
        return "constant_higher"
    if b[1] < a[0]:
        return "constant_lower"
    return "unresolved_overlap"


def build(path):
    verify_pins()
    shown, cal = extract(source(path))
    cases = {}
    for alpha in (0.1, 0.0):
        cases[str(alpha)] = {}
        for p in PATTERNS:
            cases[str(alpha)][p] = {}
            for k in GAINS[: len(PATTERNS[p][0])]:
                r = trial(p, k, alpha)
                d = shown[p][str(k)]
                r["within_source_1pt"] = (
                    d["peak_display_1pt_A"][0] <= r["q_peak_A"] <= d["peak_display_1pt_A"][1]
                )
                r["within_source_2pt"] = (
                    d["peak_display_2pt_A"][0] <= r["q_peak_A"] <= d["peak_display_2pt_A"][1]
                )
                cases[str(alpha)][p][str(k)] = r
    comparisons = {}
    for k in (0.2, 0.3, 0.4):
        key = str(k)
        comparisons[key] = {}
        for p in ("dq", "ab"):
            a, b = shown["dual"][key], shown[p][key]
            comparisons[key][p] = dict(
                source_peak_center_difference_A=b["peak_center_A"] - a["peak_center_A"],
                source_1pt_order=relation(a["peak_display_1pt_A"], b["peak_display_1pt_A"]),
                source_2pt_order=relation(a["peak_display_2pt_A"], b["peak_display_2pt_A"]),
                conditional_peak_difference_A={
                    alpha: cases[alpha][p][key]["q_peak_A"] - cases[alpha]["dual"][key]["q_peak_A"]
                    for alpha in cases
                },
            )
    bad = trial("dual", 0.4, 0.1, wrong_epoch=True)
    return dict(
        schema="oeal.hu-fig11-pattern-peaks/1",
        doi=DOI,
        source_kind="institutional accepted manuscript; not VOR",
        source_sha256=PDF[1],
        code_sha256=sha(Path(__file__).read_bytes()),
        dependency_sha256=PINS,
        scope="Source vector peaks only; no ADC or waveform reconstruction. Fig11 axis is current, q interpretation from displayed 1.6-to-6.6 A step and adjacent Fig12 description; no observed d trace. Fig11 alpha_A and actual PM flux not stated; .1/Ts carried as conditional prior Fig12 convention and zero sensitivity, prior flux proxy .08853484 Wb without fitting; fixed speed, ideal average voltage, exact source n2/m1 clock. No author firmware/hardware/full reproduction.",
        calibration=cal,
        source_peaks=shown,
        native_conditional=cases,
        paired_peak_comparisons=comparisons,
        wrong_angle_negative=bad,
        scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--out", type=Path)
    g.add_argument("--verify-only", type=Path)
    a = p.parse_args()
    raw = (json.dumps(build(a.pdf), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if a.out:
        with a.out.open("xb") as f:
            f.write(raw)
    elif a.verify_only.read_bytes() != raw:
        raise SystemExit("reviewed aggregate differs")


if __name__ == "__main__":
    main()
