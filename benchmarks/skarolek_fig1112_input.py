"""Source Fig11/12 DC-input display agreement, not an inverter loss model."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import secrets
import stat
from pathlib import Path

import numpy as np

from oeal.models import MotorParameters, PMSMInput, PMSMState, state_derivative

DOI = "10.3390/electronics11091503"
PDF = "4225e6c0749dc93a62222ec62888761906e0b438d13cbc913db7d48c60eba59b"
ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "src/oeal/models/__init__.py":
        "e2b59295bde93e12b922876d581058f3fa578d72234d1a7ee72aa74938fbe57d",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
FIGURES = {
    333: ("fecba89eff0a880852970ebcd0a0898d75fc5db8eb7c0a1dc782cd631c0bba88",
          (794, 2152, 3), ((127.5, 669.5), (844.5, 1386), (1561.5, 2102.5)),
          (35.5, 581), ((0, 1200), (0, 2000), (0, 3000))),
    334: ("53fe51b6ef439f5ecd024b215b637fd7d595d80172357a4e6eedbbb155a7aad0",
          (801, 2168, 3), ((121, 683.5), (843.5, 1406), (1564.5, 2127.5)),
          (32.5, 582), ((.94, 1.10), (.92, 1.06), (.86, 1.02))),
}
SPEEDS = (1500, 2000, 2500)
LOADS = (200, 100, 50, 33, 25)
# Table 2 current values A with stated precision; no entry for 1500/25.
TABLE = {
    (1500, 200): (.4020, .3990, 4), (1500, 100): (.5051, .5030, 4),
    (1500, 50): (.7162, .7120, 4), (1500, 33): (.9225, .9170, 4),
    (2000, 200): (.5730, .5570, 4), (2000, 100): (.7470, .7280, 4),
    (2000, 50): (1.095, 1.072, 3), (2000, 33): (1.446, 1.418, 3),
    (2000, 25): (1.771, 1.738, 3),
}
R, LD, LQ, P, BUS, IMAX = 1.63, .0103, .0109, 2, 100., 3.6


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(path):
    path = Path(path).absolute()
    if path.resolve() != path or not path.is_file() or path.stat().st_size != 7036479:
        raise ValueError("canonical exact publisher PDF required")
    raw = path.read_bytes()
    if sha(raw) != PDF:
        raise ValueError("publisher PDF identity differs")
    # Existing strict generic ingest rejection has not been overridden.
    import fitz
    with fitz.open(stream=raw, filetype="pdf") as doc:
        page = doc[9]
        present = {x[0] for x in page.get_images()}
        if not set(FIGURES) <= present:
            raise ValueError("source figure xref absent on page 10")
        out = {}
        for x, (digest, shape, *_) in FIGURES.items():
            pix = fitz.Pixmap(doc, x)
            if (pix.height, pix.width, pix.n) != shape or sha(pix.samples) != digest:
                raise ValueError("source display pixels differ")
            out[x] = np.frombuffer(pix.samples, np.uint8).reshape(shape)
        return out


def extract(image, xref):
    # Exact source displays, bounded color-support median at 21 integer x bins.
    # Overlap/missing colors not reconstructed. No pixel arrays in result.
    _, shape, axes, (top, bot), limits = FIGURES[xref]
    if image.shape != shape:
        raise ValueError("display geometry differs")
    r, g, b = image.astype(int).transpose(2, 0, 1)
    masks = ((b-r > 40) & (b-g > 25) & (g-r > 10),
             (r-g > 95) & (g-b > 15) & (r > 190),
             (r-g > 15) & (g-b > 80) & (r > 180),
             (g-r > 25) & (g-b > 60),
             (r-g > 55) & (r-b > 40) & (r < 210) & (b-g > 10))
    out = {}
    for rpm, (x0, x1), (lo, hi) in zip(SPEEDS, axes, limits, strict=True):
        scale = (hi-lo)/(bot-top)
        for load, mask in zip(LOADS, masks, strict=True):
            vals = []
            for j in range(21):
                x = round(x0 + (x1-x0)*j/20)
                yy, _ = np.where(mask[round(top):round(bot)+1, x-3:x+4])
                # Reject dispersed color supports; do not bridge separate curves.
                if len(yy) < 2 or int(yy.max()-yy.min()) > 25:
                    vals.append(None)
                else:
                    vals.append(float(lo+(bot-float(np.median(yy))-round(top))*scale))
            out[rpm, load] = (vals, scale)
    return out


def intersect(a, b):
    return max(a[0], b[0]) <= min(a[1], b[1])


def interval(v, half):
    return v-half, v+half


def ratio_interval(v, base, half):
    if not all(math.isfinite(x) for x in (v, base, half)) or min(v, base) <= half or half < 0:
        raise ValueError("positive measurement interval required")
    return (v-half)/(base+half), (v+half)/(base-half)


def summarize(raw, normalized):
    results = []
    for key in raw:
        a, sa = raw[key]
        b, sb = normalized[key]
        if any(v is None for v in a) or a[0] <= 0:
            raise ValueError("required raw source marker absent")
        rpm, load = key
        row = dict(rpm=rpm, load_ohm=load, raw_markers=21,
                   normalized_visible=sum(v is not None for v in b),
                   raw_baseline_mA=a[0], raw_min_mA=min(a), raw_endpoint_mA=a[-1],
                   raw_endpoint_reduction_percent=100*(1-a[-1]/a[0]),
                   normalized_min_pu=min(v for v in b if v is not None),
                   normalized_endpoint_pu=b[-1])
        # Independent display bounds; 4/8 raw pixels, 3/6 normalized pixels.
        for raw_px, norm_px in ((4, 3), (8, 6)):
            h, q = raw_px*sa, norm_px*sb
            observed = [(j, v) for j, v in enumerate(b) if v is not None and j > 0]
            misses = [j for j, v in observed
                      if not intersect(ratio_interval(a[j], a[0], h), interval(v, q))]
            wrong = [j for j, v in observed
                     if not intersect(ratio_interval(a[j], raw[rpm, 200][0][0], h),
                                      interval(v, q))]
            candidates = [j for j, v in enumerate(a) if v-h <= min(a)+h]
            # At zero threshold the defined ratio is I(0)/I(0)=1 exactly,
            # even if a particular line's raster color is hidden at origin.
            norm_bounds = [(1., 1.)] + [None if v is None else interval(v, q) for v in b[1:]]
            min_upper = min(v[1] for v in norm_bounds if v is not None)
            normalized_candidates = [j for j, v in enumerate(norm_bounds)
                                     if v is None or v[0] <= min_upper]
            observed_pairs = [(x, y) for x, y in zip(b[:-1], b[1:], strict=True)
                              if x is not None and y is not None]
            known_pairs = [(x, y) for x, y in zip(norm_bounds[:-1], norm_bounds[1:], strict=True)
                           if x is not None and y is not None]
            center_rises = sum(y > x for x, y in zip(a[:-1], a[1:], strict=True))
            robust_rises = sum(y-h > x+h for x, y in zip(a[:-1], a[1:], strict=True))
            guard = dict(raw_pixel_half_width=raw_px, normalized_pixel_half_width=norm_px,
                         compared_nonzero=len(observed), normalization_miss_count=len(misses),
                         wrong_shared_speed_baseline_miss_count=len(wrong),
                         minimum_candidate_limits_percent=candidates,
                         normalized_min_candidates_including_unresolved=normalized_candidates,
                         normalized_adjacent_visible_pairs=len(observed_pairs),
                         normalized_adjacent_known_pairs_including_defined_origin=len(known_pairs),
                         normalized_defined_origin_interval_pu=(1., 1.),
                         normalized_resolved_rising_edges=sum(y[0] > x[1] for x,y in known_pairs),
                         normalized_resolved_falling_edges=sum(y[1] < x[0] for x,y in known_pairs),
                         normalized_endpoint_interval_pu=interval(b[-1], q),
                         normalized_min_visible_interval_pu=interval(
                             min(v for v in b if v is not None), q),
                         raw_center_rising_edges=center_rises,
                         raw_resolved_rising_edges=robust_rises,
                         endpoint_ratio_interval=ratio_interval(a[-1], a[0], h),
                         baseline_display_interval_mA=interval(a[0], h),
                         minimum_display_interval_mA=interval(min(a), h))
            if key in TABLE:
                first, final, digits = TABLE[key]
                tol = 500*10**(-digits)
                guard["table2_baseline_overlap"] = intersect(interval(1000*first, tol),
                                                              interval(a[0], h))
                guard["table2_min_overlap"] = intersect(interval(1000*final, tol),
                                                         interval(min(a), h))
            row[f"guard_{raw_px}_{norm_px}"] = guard
        results.append(row)
    return results


def equilibrium(rpm, id_a, iq_a, flux, *, headroom=1., wrong_sign=False):
    """Conditional fixed-speed native derivative, ideal voltage circle only."""
    if (not all(math.isfinite(v) for v in (rpm, id_a, iq_a, flux, headroom))
            or not 0 < rpm <= 3000 or flux <= 0 or not 0 < headroom <= 1
            or math.hypot(id_a, iq_a) > IMAX):
        raise ValueError("outside conditional speed/current/flux/headroom domain")
    w = P*rpm*math.tau/60
    vd = R*id_a - w*LQ*iq_a
    vq = R*iq_a + w*(LD*id_a+flux)
    radius = headroom*BUS/math.sqrt(3)
    mag = math.hypot(vd, vq)
    row = dict(rpm=rpm, id_a=id_a, iq_a=iq_a, conditional_flux_wb=flux,
               headroom_fraction=headroom, required_voltage_v=mag, circle_v=radius,
               wrong_q_emf_sign=wrong_sign)
    if mag > radius:
        return row | dict(status="rejected_voltage_circle", native_samples=0)
    p = MotorParameters(R, LD, LQ, flux, P, 1.)
    actual_q = 2*R*iq_a-vq if wrong_sign else vq
    dx = state_derivative(PMSMState(id_a, iq_a, w/P, 0.), PMSMInput(vd, actual_q), p)
    # Independent equilibrium residual: substituting commanded q-voltage.
    expected = (0., -2*w*(LD*id_a+flux)/LQ if wrong_sign else 0.)
    measured = (dx.id_a, dx.iq_a)
    return row | dict(status="conditional_native_derivative", native_samples=1,
                      residual_a_per_s=measured, reference_a_per_s=expected,
                      reference_max_error_a_per_s=max(
                          abs(x-y) for x, y in zip(measured, expected, strict=True)))


def conditional():
    rows = []
    w = P*2500*math.tau/60
    lim = BUS/math.sqrt(3)
    for id_a in (0., -1.):
        iq_a = 1.
        vd = R*id_a-w*LQ*iq_a
        # Positive q-voltage boundary, conditional current only; not a fit.
        flux_bound = (math.sqrt(lim**2-vd**2)-R*iq_a)/w-LD*id_a
        for factor in (.95, 1.05):
            for headroom in (1., .90):
                rows.append(equilibrium(2500, id_a, iq_a, flux_bound*factor,
                                        headroom=headroom) | dict(flux_bound_wb=flux_bound))
        rows.append(equilibrium(2500, id_a, iq_a, flux_bound*.95, wrong_sign=True)
                    | dict(flux_bound_wb=flux_bound))
    return rows


def run(pdf):
    for rel, digest in PINS.items():
        if sha((ROOT/rel).read_bytes()) != digest:
            raise ValueError("native implementation identity differs")
    images = source(pdf)
    a, b = (extract(images[x], x) for x in (333, 334))
    return dict(doi=DOI, source_sha256=PDF,
                source_figure_rgb_sha256={x: v[0] for x,v in FIGURES.items()},
                runner_sha256=sha(Path(__file__).read_bytes()), core_sha256=PINS,
                source_scope="page 10 Fig11/12 display bounds, not raw measurements",
                source_display=summarize(a,b), conditional_native=conditional(),
                bus_v=BUS, pwm_hz=100000, current_control_hz=25000, lut_hz=10,
                original_scientific_acceptance=False, independent_hardware_acceptance=False,
                limitations="Unknown original flux/load torque/FW/id/iq/PI/voltages; "
                            "no loss optimum, no dynamic replay, no author measurement "
                            "reconstruction or error attribution.")


def stage_bytes(stream, raw):
    if stream.write(raw) != len(raw):
        raise OSError("short staged result write")
    stream.flush()
    os.fsync(stream.fileno())


def publish(pdf, output, *, verify_only=False):
    # Trusted operator-local nonconcurrent workspace. Canonical parents, no links,
    # no overwrite. Exclusive stage and hard link make the single result complete.
    src = Path(pdf).absolute()
    dest = Path(output).absolute()
    if (src.resolve() != src or dest.parent.resolve() != dest.parent
            or ".." in dest.parts or dest.is_relative_to(src.parent)):
        raise ValueError("canonical separate output required")
    found = dest.lstat() if os.path.lexists(dest) else None
    if verify_only:
        if found is None or not stat.S_ISREG(found.st_mode) or found.st_size > 1048576:
            raise ValueError("verify-only requires bounded regular result")
    elif found is not None:
        raise FileExistsError("output already exists")
    raw = (json.dumps(run(src), indent=2, sort_keys=True, allow_nan=False)+"\n").encode()
    if verify_only:
        fd = os.open(dest, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            current = os.fstat(stream.fileno())
            if (not stat.S_ISREG(current.st_mode) or (current.st_dev,current.st_ino)
                    != (found.st_dev,found.st_ino) or stream.read(len(raw)+1) != raw):
                raise ValueError("existing result differs from replay")
        return
    temp = dest.parent/(".skarolek-display-stage-"+secrets.token_hex(16))
    fd = os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stage_bytes(stream, raw)
        os.link(temp, dest, follow_symlinks=False)
    finally:
        temp.unlink()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pdf", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--verify-only", action="store_true")
    p = ap.parse_args()
    publish(p.pdf, p.output, verify_only=p.verify_only)


if __name__ == "__main__":
    main()
