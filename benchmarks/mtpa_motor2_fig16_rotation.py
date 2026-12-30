"""Motor 2 rotating torque display audit on the prior frozen MTPA map."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import mtpa_motor2_source as prior
from oeal.models.pmsm import PMSMState, electromagnetic_torque

DOI = prior.DOI
PDF_SHA = prior.PDF_SHA
PINS = (
    (188, (543, 933, 3), "af4ebeed9c478cf81ddbc615aeafdb4221163441320d2d8a6beb76f8a0ba7ec5"),
    (189, (546, 923, 3), "33f987989411a4e95e03bb9df1ee7e64bb02ea931b91a49ce95042316c3af308"),
    (190, (546, 922, 3), "67331ac6a17242f1e18845fcae39c23a24186f4b00c25edaed9c29baf3375d7a"),
)
PRIOR_SHA = "55ee72a3b3d9877f523926ad90fe38c0ba307e81b8f069affdc1a4258a05b0e6"
PRIOR_CODE = "18b68a65d76c356dac4932ff1ac0d5faec9f66e0cc507d60563c8bb4e11921c1"
CORE = "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"
# Labeled plot-box coordinates; current and torque limits differ between panels.
AXES = (
    ("a", 95.5, 907.5, 0.5, 1.5, 16.5, 473.5, 0.0, 2.0, (0.65, 0.85, 1.05, 1.25, 1.35)),
    ("b", 95.5, 907.5, 1.5, 3.0, 11.5, 468.5, 1.5, 3.5, (1.7, 2.0, 2.3, 2.6, 2.8)),
    ("c", 95.5, 907.5, 3.0, 4.0, 14.5, 471.5, 3.0, 4.5, (3.1, 3.3, 3.5, 3.7, 3.9, 3.97)),
)
GUARDS = (2, 4)
THRESHOLDS = ((40, 110), (60, 80), (80, 50))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(path, size, digest):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != size:
        raise ValueError("exact unlinked source required")
    raw = p.read_bytes()
    if sha(raw) != digest:
        raise ValueError("exact source digest differs")
    return raw


def verify_inputs(pdf, old):
    raw = exact(pdf, prior.PDF_SIZE, PDF_SHA)
    r = json.loads(exact(old, 24896, PRIOR_SHA))
    if sha(Path(prior.__file__).read_bytes()) != PRIOR_CODE:
        raise ValueError("prior frozen map code differs")
    path = Path(prior.ROOT) / "src/oeal/models/pmsm.py"
    if sha(path.read_bytes()) != CORE:
        raise ValueError("native torque core differs")
    if (
        r["source_pdf_sha256"],
        r["benchmark_sha256"],
        r["native_code_sha256"],
        r["fit_coefficients"],
    ) != (PDF_SHA, PRIOR_CODE, CORE, [prior.A, prior.B, prior.C, prior.D, prior.E]):
        raise ValueError("prior map identity differs")
    if not (r["scientific_acceptance"] is False and r["hardware_acceptance"] is False):
        raise ValueError("prior scope differs")
    return raw


def images(raw):
    import fitz

    with fitz.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 17 or [q[0] for q in doc[13].get_images()] != [188, 189, 190]:
            raise ValueError("source Fig16 does not match reviewed edition")
        for xref, shape, h in PINS:
            pix = fitz.Pixmap(doc, xref)
            a = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, pix.n)
            if a.shape != shape or sha(pix.samples) != h:
                raise ValueError("source image RGB differs")
            yield a.astype(int)


def affine_bounds(values, lo_px, hi_px, lo_v, hi_v, w):
    """Independent tick and ink endpoint displacement, not confidence bounds."""
    a = [
        lo_v + (hi_v - lo_v) * (v - left) / (h - left)
        for v in values
        for left in (lo_px - w, lo_px + w)
        for h in (hi_px - w, hi_px + w)
    ]
    return [min(a), max(a)]


def aperture(image, axis, c, color):
    panel, x0, x1, c0, c1, y0, y1, t0, t1, _ = axis
    px = round(x0 + (c - c0) * (x1 - x0) / (c1 - c0))
    # Restrict to plot interior, remove top-left legend. Beyond legend x700
    # use plot interior (not its border). Endpoints remain inside 4 A domain.
    left, right = px - 3, px + 4
    ymin = 155 if left <= 704 else math.ceil(y0) + 4
    ymax = math.floor(y1) - 3
    r, g, b = image[ymin:ymax, left:right, :].transpose(2, 0, 1)
    variants = []
    for chrom, dark in THRESHOLDS:
        mask = {
            "red": (r - g > chrom) & (r - b > chrom),
            "blue": (b - r > chrom) & (b - g > chrom),
            "black": (r < dark) & (g < dark) & (b < dark),
        }[color]
        ys, xs = np.where(mask)
        cols = len(np.unique(xs))
        variants.append(
            dict(
                chroma=chrom,
                dark=dark,
                ink_pixels=len(xs),
                columns=cols,
                readable=bool(cols >= 4 and len(xs) >= 7),
                span_px=[int(ys.min() + ymin), int(ys.max() + ymin)] if len(xs) else None,
                center_px=float(np.median(ys) + ymin) if len(xs) else None,
            )
        )
    valid = all(v["readable"] for v in variants)
    ys = [z for v in variants if v["readable"] for z in v["span_px"]]
    guards = []
    for w in GUARDS:
        current = affine_bounds([left, right - 1], x0, x1, c0, c1, w)
        # Invert y-axis; add explicit stroke allowance separately from tick placement.
        torque = (
            affine_bounds([y1 - (max(ys) + w), y1 - (min(ys) - w)], 0, y1 - y0, t0, t1, w)
            if valid
            else None
        )
        guards.append(dict(width_px=w, current_a=current, torque_nm=torque))
    center = (
        t0 + (y1 - float(np.median([v["center_px"] for v in variants]))) * (t1 - t0) / (y1 - y0)
        if valid
        else None
    )
    return dict(
        panel=panel,
        current_nominal_a=c,
        pixel_x=px,
        color=color,
        readable=valid,
        variants=variants,
        center_torque_nm=center,
        guards=guards,
    )


def independent_torque(i, q):
    p = prior.parameters(q, "Lq_and_PM", 0.0329)
    scalar = 4.5 * (p.flux_linkage_wb + (p.d_inductance_h - p.q_inductance_h) * i) * q
    native = electromagnetic_torque(PMSMState(i, q), p)
    if abs(native - scalar) > 1e-12:
        raise ValueError("independent native torque differs")
    return native, abs(native - scalar)


def predict(c, scheme, ld, interval):
    if not 0 < interval[0] <= c <= interval[1] <= 4:
        raise ValueError("display current aperture outside fixed prior domain")
    values = []
    gaps = []
    parity = []
    for rad in (interval[0], c, interval[1]):
        i, q, own, gap = prior.operating_point(rad, scheme, ld)
        v, e = independent_torque(i, q)
        values.append(v)
        gaps.append(gap)
        parity.append(e)
    return dict(
        common_map_center_nm=values[1],
        common_map_three_point_range_nm=[min(values), max(values)],
        max_native_torque_formula_residual_nm=max(parity),
        prior_own_model_grid_min_gap_nm=min(gaps),
    )


def run(pdf, old):
    raw = verify_inputs(pdf, old)
    rows = []
    for a, axis in zip(images(raw), AXES, strict=True):
        for c in axis[-1]:
            for scheme, color in prior.SCHEMES.items():
                q = aperture(a, axis, c, color)
                q["scheme"] = scheme
                # Use the wider current aperture for a conservative, source-conditioned
                # comparison. Three points, not an interval proof or a new fit.
                by = {}
                for key, ld in prior.LDS.items():
                    p = predict(c, scheme, ld, q["guards"][1]["current_a"])
                    band = p["common_map_three_point_range_nm"]
                    p["overlap"] = [
                        None if not g["torque_nm"] else prior.inside(g["torque_nm"], band)
                        for g in q["guards"]
                    ]
                    by[key] = p
                q["frozen_model_branches"] = by
                rows.append(q)
    pairs = []
    for axis in AXES:
        for c in axis[-1]:
            trace = {
                q["scheme"]: q
                for q in rows
                if q["panel"] == axis[0] and q["current_nominal_a"] == c
            }
            red = trace["Lq_and_PM"]
            for other in ("fixed_intercepts", "Lq_only"):
                q = trace[other]
                out = []
                for a, b in zip(red["guards"], q["guards"], strict=True):
                    r, t = a["torque_nm"], b["torque_nm"]
                    if r is None or t is None or t[0] <= 0:
                        out.append(None)
                    else:
                        out.append(
                            dict(
                                gain_nm=[r[0] - t[1], r[1] - t[0]],
                                gain_percent=[100 * (r[0] / t[1] - 1), 100 * (r[1] / t[0] - 1)],
                            )
                        )
                pairs.append(
                    dict(
                        panel=axis[0],
                        current_a=c,
                        comparison=other,
                        center_gain_nm=None
                        if not (red["readable"] and q["readable"])
                        else red["center_torque_nm"] - q["center_torque_nm"],
                        guards=out,
                    )
                )
    return dict(
        doi=DOI,
        pdf_sha256=PDF_SHA,
        prior_result_sha256=PRIOR_SHA,
        prior_code_sha256=PRIOR_CODE,
        native_code_sha256=CORE,
        runner_sha256=sha(Path(__file__).read_bytes()),
        source_page=14,
        image_pins=[list(x) for x in PINS],
        source_rotating_torque_transducer_display=True,
        source_current_semantics_confirmed=False,
        source_speed_temperature_confirmed=False,
        raw_samples_available=False,
        source_max_gain_percent=3.2,
        source_max_gain_same_fig16_aperture_confirmed=False,
        native_dynamic_rerun=False,
        scientific_acceptance=False,
        hardware_acceptance=False,
        torque_display=rows,
        paired_display=pairs,
    )


def encode(r):
    return (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--pdf", required=True, type=Path)
    p.add_argument("--prior", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    raw = encode(run(a.pdf, a.prior))
    out = a.out.absolute()
    if a.verify_only:
        if exact(out, len(raw), sha(raw)) != raw:
            raise ValueError("reviewed aggregate differs")
        return
    if out.exists() or out.is_symlink() or out.parent.resolve() != out.parent:
        raise ValueError("fresh private output required")
    with tempfile.NamedTemporaryFile(dir=out.parent, delete=False) as f:
        temp = Path(f.name)
        f.write(raw)
    try:
        os.link(temp, out)
    finally:
        temp.unlink()


if __name__ == "__main__":
    main()
