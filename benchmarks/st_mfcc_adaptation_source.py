"""Exact ST-MFCC Fig5 adaptation display and source-defined two-hold gate."""
# ruff: noqa: E501

import argparse
import hashlib
import math
import subprocess
from pathlib import Path

DOI = "10.3390/electronics14224542"
PDF_SHA = "387ae6df550ee22dbb49d613c404f48ca3b5ba3ab7656eae2323386b3bc6a345"
PDF_BYTES = 3642271
TEXT_SHA = "ac4d6e0e6c5459ed3c1549de70df8faf941d5d31a74c4475acbead1cdf5b704b"
IMAGES = {
    318: (
        1963,
        884,
        "05e31ca0bf15f6ba6a505b4f322ef74c32b64dc91acba31478f00c32a996cd59",
        "42e756856ffbfa6423cac5e09d524db892bbbd011648ae47939cc064991b2a18",
    ),
    319: (
        1963,
        441,
        "f47be25834395de1ffcfa850581fa58b0e46143cff072ff379bdde086caaad0e",
        "31c7e3febf44eb619ad1656f4f2d932e1a87e1a96dc6f0e0e8c6ce6859f6394d",
    ),
}
ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/frontier_delay_audit.py": "309644694cb3b93d4db2cfa4f0e5b48ac1b521fb379ffe4ab11cf641bc2a4f95",
    "research/paper-intake/frontier_delay/st.md": "f67edf9a55287c60fcbd737641ec8d53d0069d44b4b4a38ab9bbd6ef2090bc13",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/algorithm_model.py": "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "benchmarks/li_acsmdo_mismatch_completion.py": "5e66c867a9eb381ba11fd81b9ba73db95ae281b4c27bce547457aae869f098db",
}
T, R, L = 1e-4, 1.6, 0.009
ALPHA = 1 / L
ALPHA_EFFECTIVE = -math.expm1(-R * T / L) / (R * T)
ALPHAS = (30.0, ALPHA / 3, ALPHA_EFFECTIVE, ALPHA, 5 * ALPHA)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def check(pdf):
    p = Path(pdf).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked ST VOR required")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA:
        raise ValueError("ST VOR identity differs")
    for q, h in PINS.items():
        t = ROOT / q
        if t.resolve() != t or sha(t.read_bytes()) != h:
            raise ValueError("reviewed ST core differs")
    extracted = subprocess.run(
        ["pdftotext", "-enc", "UTF-8", "-", "-"],
        input=raw,
        capture_output=True,
        check=True,
        timeout=20,
    )
    if extracted.stderr or len(extracted.stdout) != 36436 or sha(extracted.stdout) != TEXT_SHA:
        raise ValueError("unmodified ST text identity differs")
    text = extracted.stdout.decode()
    pages = text.split("\f")[:-1]
    if (
        len(pages) != 13
        or not all(s in pages[7] for s in ("1.6 Ω", "9 mH", "0.006 Wb", "10 k"))
        or "initial parameter value is set to 30" not in pages[8]
        or "αc = k α sign[id (ref) − id (k + 2)]" not in pages[6]
    ):
        raise ValueError("ST source conditions differ")
    controls = [
        (i + 1, j, ord(c))
        for i, t in enumerate(pages)
        for j, c in enumerate(t)
        if ord(c) < 32 and c not in "\r\n\t"
    ]
    if len(controls) != 8 or any(q[0] != 3 for q in controls):
        raise ValueError("ST invalid glyph fingerprint differs")
    return p, controls


def source_figure(pdf):
    p, _ = check(pdf)
    import fitz
    import numpy as np

    arrays = {}
    with fitz.open(str(p)) as doc:
        if len(doc) != 13:
            raise ValueError("source page count differs")
        page = doc[7]
        for xref, (w, h, d, rgb) in IMAGES.items():
            if xref not in [q[0] for q in page.get_images()]:
                raise ValueError("original Fig5 xref missing")
            data = doc.extract_image(xref)["image"]
            pix = fitz.Pixmap(doc, xref)
            if (
                sha(data) != d
                or (pix.width, pix.height, pix.n) != (w, h, 3)
                or sha(pix.samples) != rgb
            ):
                raise ValueError("Fig5 exact original image identities differ")
            arrays[xref] = np.frombuffer(pix.samples, np.uint8).reshape(h, w, 3).astype(int)
        a, b = [page.get_image_rects(x)[0] for x in IMAGES]
        if (
            abs(a.y1 - b.y0) > 1e-3
            or abs(a.width - b.width) > 1e-3
            or abs(a.height / 884 - b.height / 441) > 1e-3
        ):
            raise ValueError("source adjacent image registration differs")
    r, g, b = arrays[318].transpose(2, 0, 1)
    counts = []
    for threshold in (40, 55, 70):
        mask = (r < threshold) & (g < threshold) & (b < threshold)
        for yoff in (-2, 0, 2):
            v = mask[322 + yoff : 339 + yoff, 246:1885].sum(axis=0)
            xs = np.flatnonzero(v > 8) + 246
            groups = [q for q in np.split(xs, np.flatnonzero(np.diff(xs) > 1) + 1) if len(q) > 1]
            if len(groups) != 145:
                raise ValueError("Fig5 black reference visible pulse groups differ")
            counts.append(dict(threshold=threshold, y_offset=yoff, visible_groups=len(groups)))
    blue = {}
    for xref, a in arrays.items():
        r, g, b = a.transpose(2, 0, 1)
        blue[xref] = (b - r > 70) & (b - g > 70) & (b > 100)
    bands = []
    # Source parts remain separate. Coordinates for vertical calibration are
    # relative to their verified adjacent placement; no reconstructed image.
    for x0, x1, label, part, y0, y1 in (
        (247, 258, "start", 319, 150, 200),
        (280, 300, "early", 319, 0, 65),
        (350, 375, "rising", 318, 810, 884),
        (600, 640, "mid", 318, 750, 810),
        (1400, 1450, "late", 318, 700, 780),
        (1750, 1850, "tail", 318, 700, 780),
    ):
        ys = np.nonzero(blue[part][y0:y1, x0:x1])[0] + y0 + (884 if part == 319 else 0)
        # The selected rising band lies above the split; early band below it.
        if len(ys) < 30:
            raise ValueError("Fig5 alpha visible aperture inadequate")
        for guard in (2, 4):
            vals = [
                20 + 100 * (bottom - y) / (bottom - top)
                for bottom in (1099 - guard, 1099 + guard)
                for top in (695 - guard, 695 + guard)
                for y in (int(ys.min()) - guard, int(ys.max()) + guard)
            ]
            bands.append(
                dict(
                    label=label,
                    guard_px=guard,
                    alpha_interval=[min(vals), max(vals)],
                    visible_ink_count=len(ys),
                )
            )
    wide = [q["alpha_interval"] for q in bands if q["guard_px"] == 4]
    if not all(wide[j][1] < wide[j + 1][0] for j in range(4)):
        raise ValueError("source multi-level alpha witness differs")
    return dict(
        source_display_only=True,
        visible_reference_pulse_counts=counts,
        printed_extent_ms=1.5,
        stated_control_period_ms=0.1,
        conservative_min_distinct_peak_span_ms=144 * T * 1000,
        alpha_bands=bands,
        letter_alpha_axis_unit_unspecified=True,
        source_alpha_initial=30.0,
        source_nominal_alpha=ALPHA,
        source_injection_a=0.1,
        source_constant_direct_sign_compatible=False,
        display_clock_or_filter_unknown=True,
    )


def sgn(v):
    return (v > 0) - (v < 0)


def two_holds():
    from benchmarks import frontier_delay_audit as d

    if (
        d.H["st"],
        d.MOTORS["st"].stator_resistance_ohm,
        d.MOTORS["st"].d_inductance_h,
    ) != (T, R, L):
        raise ValueError("source native motor identity differs")
    model = d.model("st-direct")
    rows = []
    for alpha in ALPHAS:
        for reference in (0.1, -0.1):
            u = reference / (alpha * T)
            first = d.native("st", 0.0, 0j, 0j, hold="dq")
            second = d.native("st", 0.0, first, complex(u, 0), hold="dq")
            exact = reference * ALPHA_EFFECTIVE / alpha
            euler = reference * ALPHA / alpha
            # Floating-point equality at the declared analytic zero crossings
            # is evaluated independently using the exact ratio, not native round-off.
            e = reference - euler
            ex = reference - exact
            sign_e = sgn(e)
            sign_x = sgn(ex)
            direct = d.checked_step("st-direct", model, {"kalpha": 1.0, "sg": sign_e})["outputs"][
                "direct"
            ]
            direct_exact = d.checked_step("st-direct", model, {"kalpha": 1.0, "sg": sign_x})[
                "outputs"
            ]["direct"]
            if (
                abs(second - complex(exact, 0)) > 1e-10
                or direct != sign_e
                or direct_exact != sign_x
                or first != 0j
            ):
                raise ValueError("independent two-hold source candidate differs")
            rows.append(
                dict(
                    alpha_c=alpha,
                    reference_a=reference,
                    command_v=u,
                    first_d_a=first.real,
                    table1_euler_second_a=euler,
                    native_second_a=second.real,
                    analytic_second_a=exact,
                    independent_endpoint_error_a=abs(second - complex(exact, 0)),
                    euler_error_sign=sign_e,
                    exact_error_sign=sign_x,
                    direct_output_per_unit_kalpha=direct,
                    direct_divisor_valid=direct > 0,
                    direct_exact_output_per_unit_kalpha=direct_exact,
                    direct_exact_divisor_valid=direct_exact > 0,
                    # Direction only, not a guessed gain or implemented accumulator.
                    positive_accumulator_direction=sign_e,
                    polarity_normalized_negative_direction=-sgn(reference) * sign_e,
                    positive_accumulator_exact_direction=sign_x,
                    polarity_normalized_negative_exact_direction=-sgn(reference) * sign_x,
                    target_nominal_direction=sgn(ALPHA - alpha),
                    target_exact_hold_direction=sgn(ALPHA_EFFECTIVE - alpha),
                )
            )
    return dict(
        rows=rows,
        actual_native_holds=2 * len(rows),
        nominal_alpha=ALPHA,
        exact_effective_alpha=ALPHA_EFFECTIVE,
        standstill_and_zero_prior_voltage_conditional=True,
        source_bus_gains_and_accumulator_unknown=True,
        table1_ratio="alpha_m / alpha_c",
        source_prose_larger_alpha_overtracks=True,
    )


def run(pdf):
    p, controls = check(pdf)
    from oeal.paper_source import ingest_source

    try:
        ingest_source(p, citation=DOI)
    except ValueError as exc:
        if str(exc) != "empty or invalid page text; no OCR or guess fallback":
            raise
        strict = {
            "status": "rejected",
            "reason": str(exc),
            "control_glyphs": controls,
            "text_sha256": TEXT_SHA,
        }
    else:
        raise ValueError("unexpected generic source intake acceptance")
    return dict(
        schema="oeal.st-mfcc-adaptation-source/1",
        doi=DOI,
        source_sha256=PDF_SHA,
        source_bytes=PDF_BYTES,
        source_pages=13,
        source_edition="20 Nov 2025 publisher VOR CC BY4.0",
        core_sha256=PINS,
        code_sha256=sha(Path(__file__).read_bytes()),
        strict_source_intake=strict,
        source_images={str(k): list(v) for k, v in IMAGES.items()},
        figure5=source_figure(p),
        two_holds=two_holds(),
        table3_source_step_cycles={
            "accurate": [2, 2, 2],
            "Rcx10": ["DC Bias", 2, 2],
            "psicx10": ["DC Bias", 2, 2],
            "Lc0.2": [">15", 15, 2],
            "Lc3": ["Unstable", "Unstable", 2],
        },
        full_acceptance=False,
        independent_hardware=False,
    )


def main():
    from benchmarks.li_acsmdo_mismatch_completion import publish

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", required=True)
    p.add_argument("--output", required=True)
    a = p.parse_args()
    publish(a, lambda: run(a.pdf))


if __name__ == "__main__":
    main()
