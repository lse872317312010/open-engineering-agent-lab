"""Exact Zmood Fig12 resonant detuning display and gain-normalization audit."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks.classic_zmood_bode import PDF_BYTES, PDF_SHA, W0, raster

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.1109/TPEL.2003.810852"
DAMPING = (0.0, math.pi / 8, math.pi / 2, 2 * math.pi, 8 * math.pi)
K = 1.0
HELPER_SHA = "082fbd5819e14e32c039bab54fdce2bc70d075fcfedc9e7096e0794e8c662030"
BRANCHES = {
    "printed_eq12": (2.0, 2.0),
    "double_numerator": (4.0, 2.0),
    "half_denominator_damping": (2.0, 1.0),
}
# x and isolated y strips read from Fig12 exact PDF raster crop, away from
# curve labels and the two annotated vertical reference frequency lines.
# Broad (8*pi) phase curve is separately identifiable by continuity/order,
# not nearest anonymous ink. Magnitude shoulder low-damping curves overlap.
MAG_WIDE = ((455, 262, 269), (475, 250, 257), (480, 247, 253), (520, 248, 255))
MAG_LOW = ((455, 254, 261), (475, 235, 241), (480, 226, 233), (486, 215, 223))
PHASE_WIDE = (
    (430, 431, 438),
    (440, 436, 443),
    (455, 447, 453),
    (480, 481, 488),
    (520, 579, 588),
    (535, 602, 610),
    (550, 616, 623),
    (600, 636, 643),
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def response(w, wc, branch="printed_eq12", gain=K):
    num, damp = BRANCHES[branch]
    if (
        not math.isfinite(w)
        or not math.isfinite(wc)
        or w <= 0
        or wc < 0
        or not math.isfinite(gain)
        or gain <= 0
    ):
        raise ValueError("invalid Zmood resonant frequency, damping or gain")
    den = complex(W0 * W0 - w * w, damp * wc * w)
    if den == 0:
        raise ValueError("lossless transfer singular at exact resonance")
    return num * gain * 1j * w / den


def state_response(w, wc, branch="printed_eq12", gain=K):
    num, damp = BRANCHES[branch]
    a = np.array([[0.0, 1.0], [-(W0**2), -damp * wc]])
    b = np.array([0.0, 1.0])
    c = np.array([0.0, num * gain])
    return c @ np.linalg.solve(1j * w * np.eye(2) - a, b)


def load_plot(pdf):
    path = Path(pdf).absolute()
    if not path.is_file() or path.resolve() != path or path.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked Zmood original PDF required")
    raw = path.read_bytes()
    if sha(raw) != PDF_SHA or not raw.startswith(b"%PDF-"):
        raise ValueError("Zmood original source PDF identity differs")
    import fitz

    with fitz.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 9:
            raise ValueError("Zmood original edition differs")
        plot = raster(doc[5], (45, 65, 290, 252))
    if plot.shape != (748, 980):
        raise ValueError("Zmood Fig12 raster geometry differs")
    return plot


def visible_feature(plot, region, kind, wcs):
    x, lower, upper = region
    ys = np.flatnonzero(np.mean(plot[lower : upper + 1, x - 1 : x + 2], axis=1) < 100) + lower
    if not len(ys):
        raise ValueError("missing isolated Zmood source curve feature")
    # Axes: x=74..933, log frequency 100..1000 rad/s; magnitude
    # y=44..335, 20..-50 dB; phase y=386..678, +100..-100 deg.
    w_bounds = [100 * 10 ** ((xx - 74) / (933 - 74)) for xx in (x - 4, x + 4)]
    high, top, bottom, span = (20, 44, 335, 70) if kind == "magnitude_db" else (100, 386, 678, 200)
    interval = [high - (y - top) * span / (bottom - top) for y in (max(ys) + 4, min(ys) - 4)]
    result = {}
    for branch in BRANCHES:
        values = []
        err = 0.0
        for wc in wcs:
            for w in np.linspace(*w_bounds, 201):
                h = response(float(w), wc, branch)
                values.append(
                    20 * math.log10(abs(h))
                    if kind == "magnitude_db"
                    else math.degrees(math.atan2(h.imag, h.real))
                )
                err = max(err, abs(h - state_response(float(w), wc, branch)))
        envelope = [min(values), max(values)]
        if err > 1e-9:
            raise ValueError("Zmood independent oscillator frequency response differs")
        result[branch] = dict(
            prediction_interval=envelope,
            overlaps=bool(interval[0] <= envelope[1] and envelope[0] <= interval[1]),
            independent_state_max_error=float(err),
        )
    return dict(
        kind=kind,
        w_rad_s_interval=w_bounds,
        display_interval=interval,
        source_curve="wide_8pi" if wcs == (DAMPING[-1],) else "overlapping_small_damping_set",
        branches=result,
    )


def analytic_detuning():
    rows = []
    for wc in DAMPING:
        vals = [20 * math.log10(abs(response(math.tau * f, wc))) for f in (48.0, 52.0)]
        if wc:
            peak = abs(response(W0, wc))
            # Exact half-power roots from (w^2-w0^2)^2=4 wc^2 w^2.
            radial = math.hypot(W0, wc)
            low, high = radial - wc, radial + wc
            width = (high - low) / math.tau
            if (
                not math.isclose(peak, 1 / wc, rel_tol=1e-12)
                or not math.isclose(width, 2 * wc / math.tau, rel_tol=1e-12)
                or any(
                    not math.isclose(abs(response(w, wc)), peak / math.sqrt(2), rel_tol=1e-12)
                    for w in (low, high)
                )
            ):
                raise ValueError("Zmood exact relative half-power bandwidth differs")
        else:
            peak, width = None, None  # singular ideal resonator; no finite relative half power
        rows.append(
            dict(
                omega_c_rad_s=wc,
                fixed_k_peak_linear=peak,
                relative_half_power_width_hz=width,
                fixed_k_detune_48_db=vals[0],
                fixed_k_detune_52_db=vals[1],
                fixed_ki_1_detune_48_db=None
                if not wc
                else 20 * math.log10(abs(response(math.tau * 48, wc, gain=wc))),
            )
        )
    if not rows[0]["fixed_k_detune_48_db"] < -20:
        raise ValueError("Zmood printed detune inequality differs")
    fk = [row["fixed_k_detune_48_db"] for row in rows]
    fi = [row["fixed_ki_1_detune_48_db"] for row in rows[1:]]
    if not all(a > b for a, b in zip(fk[:-1], fk[1:], strict=True)) or not all(
        a < b for a, b in zip(fi[:-1], fi[1:], strict=True)
    ):
        raise ValueError("Zmood source normalization sensitivity differs")
    return rows


def run(pdf):
    if sha((ROOT / "benchmarks/classic_zmood_bode.py").read_bytes()) != HELPER_SHA:
        raise ValueError("Zmood existing source renderer identity differs")
    plot = load_plot(pdf)
    features = [visible_feature(plot, r, "magnitude_db", (DAMPING[-1],)) for r in MAG_WIDE]
    features.extend(visible_feature(plot, r, "phase_deg", (DAMPING[-1],)) for r in PHASE_WIDE)
    features.extend(visible_feature(plot, r, "magnitude_db", DAMPING[:3]) for r in MAG_LOW)
    wide = features[: len(MAG_WIDE) + len(PHASE_WIDE)]
    counts = {k: sum(f["branches"][k]["overlaps"] for f in wide) for k in BRANCHES}
    return dict(
        schema="oeal.zmood-fig12-detune/1",
        doi=DOI,
        source_pdf_sha256=PDF_SHA,
        benchmark_sha256=sha(Path(__file__).read_bytes()),
        source_helper_sha256=HELPER_SHA,
        features=features,
        wide_branch_overlap_counts=counts,
        wide_feature_count=len(wide),
        analytic=analytic_detuning(),
        scope=dict(
            source="Fig12 fixed K=1 resonant term only, not Fig9 full PR or physical loop",
            bands="isolated visible ink with ±4 raster pixels; not measurement confidence",
            low_damping_set="overlapping small-damping curves not individually bound",
            normalization="fixed Ki alternative rescales K=Ki*wc, not claimed source figure",
            ideal_resonance="singular transfer, no finite relative half-power interval",
            no_original_closed_loop=True,
        ),
        scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    out = args.out.absolute()
    if (
        out.exists()
        or out.is_symlink()
        or not out.parent.is_dir()
        or out.parent.resolve() != out.parent
    ):
        parser.error("fresh unlinked output file required")
    try:
        payload = json.dumps(run(args.source_pdf), sort_keys=True, indent=2, allow_nan=False) + "\n"
        with out.open("x", encoding="utf-8") as stream:
            stream.write(payload)
    except (OSError, ValueError, ImportError, RuntimeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
