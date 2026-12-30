"""Lan Fig6 PDF vector-ink Eq3 diagnostic; not sampled author data."""

import argparse
import hashlib
import itertools
import json
import math
import tempfile
from pathlib import Path

import numpy as np

from oeal.algorithm_model import compile_model
from oeal.paper_source import ingest_source, read_json

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.3390/en18164306"
URL = "https://www.mdpi.com/1996-1073/18/16/4306"
PDF_URL = "https://mdpi-res.com/d_attachment/energies/energies-18-04306/article_deploy/energies-18-04306.pdf"
PDF_SHA = "187b02d6bc51cc2673aee1e92a7e82674787e7cf6fde051478383c28b24a6cd1"
PDF_BYTES = 5169302
# Fig6 page8 axes: x0, x1 for 0..1 s, zero-current y, vertical points per current tick,
# current tick in A. PDF source line paths, not raw ADC rows.
CAL = {1: (72.19, 292.21, 161.667, 25.98, 7.0), 2: (321.07, 541.09, 161.667, 25.98, 3.0)}
COUNTS = {1: {"d": 3862, "q": 3717}, 2: {"d": 4472, "q": 4162}}
TABLE = {
    1: {
        "r": 0.063,
        "l": 0.00013,
        "reported_r": 0.068,
        "reported_ld": 0.000125,
        "reported_lq": 0.000129,
        "d_voltages": (0.8, 1.1),
        "q_voltages": (5.6, 7.8),
    },
    2: {
        "r": 0.232,
        "l": 0.00031,
        "reported_r": 0.231,
        "reported_ld": 0.000295,
        "reported_lq": 0.000324,
        "d_voltages": (1.2, 1.8),
        "q_voltages": (8.0, 9.6),
    },
}
D_WINDOWS = ((0.12, 0.25), (0.32, 0.44))
AC_WINDOWS = ((0.54, 0.68), (0.75, 0.90))
UNCERTAINTY_PT = 0.75
QTEXT = ROOT / "examples/paper/lan_lq_pulse.md"
QSPEC = ROOT / "examples/paper/lan_lq_pulse.json"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def points(items):
    if not items or any(q[0] != "l" for q in items):
        raise ValueError("non-line or absent source vector path")
    if any(a[2] != b[1] for a, b in zip(items[:-1], items[1:], strict=True)):
        raise ValueError("discontinuous source path")
    return np.array([(i[1].x, i[1].y) for i in items] + [(items[-1][2].x, items[-1][2].y)])


def extract(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size != PDF_BYTES:
        raise ValueError("source PDF identity/size mismatch")
    raw = path.read_bytes()
    if len(raw) != PDF_BYTES or sha(raw) != PDF_SHA:
        raise ValueError("source PDF hash mismatch")
    try:
        import fitz
    except ImportError as exc:
        raise ValueError("optional PyMuPDF required for exact vector-path audit") from exc

    curves = {}
    with fitz.open(stream=raw, filetype="pdf") as doc:
        if len(doc) != 19:
            raise ValueError("source page count mismatch")
        for d in doc[7].get_drawings():
            rect, color, n = d["rect"], d["color"], len(d["items"])
            if not (rect.y0 > 80 and rect.y1 < 214 and n > 3000 and color):
                continue
            motor = 1 if rect.x0 < 300 else 2
            axis = "d" if color[0] > 0.9 else ("q" if color[2] > 0.9 else None)
            key = (motor, axis)
            if axis is None or key in curves or n != COUNTS[motor][axis]:
                raise ValueError("unexpected source vector identity")
            xy = points(d["items"])
            x0, x1, y0, dy, da = CAL[motor]
            t = (xy[:, 0] - x0) / (x1 - x0)
            a = (y0 - xy[:, 1]) * da / dy
            if np.min(np.diff(t)) < -0.001 or not np.isfinite(xy).all():
                raise ValueError("source display orientation invalid")
            curves[key] = (
                t,
                a,
                {
                    "segments": n,
                    "path_stroke_pt": d["width"],
                    "rounded_xy_sha256": sha(encoded(np.round(xy, 5).tolist())),
                    "backward_x_segments": int(np.sum(np.diff(t) < 0)),
                    "unique_display_abscissas": len(np.unique(xy[:, 0])),
                },
            )
    if set(curves) != {(m, a) for m in (1, 2) for a in ("d", "q")}:
        raise ValueError("missing source curve")
    return curves


def positive_pulses(t, a, threshold):
    mask = a > threshold
    starts = np.flatnonzero(mask & ~np.r_[False, mask[:-1]])
    ends = np.flatnonzero(mask & ~np.r_[mask[1:], False])
    if len(starts) != 6 or len(ends) != 6:
        raise ValueError("six positive source pulse lobes required")
    peaks = []
    for i, j in zip(starts, ends, strict=True):
        if j < i:
            raise ValueError("pulse lobe ordering")
        peaks.append(float(np.max(a[i : j + 1])))
    if not (t[starts[2]] < t[starts[3]] and np.all(np.diff(t[starts]) > 0)):
        raise ValueError("pulse group ordering")
    return peaks


def display_plateau(t, a, window):
    # Uniform integration on plotted polyline; no vertex-count weighting.
    if min(t) > window[0] or max(t) < window[1]:
        raise ValueError("display window not covered")
    order = np.argsort(t, kind="stable")
    grid = np.linspace(*window, 4001)
    return float(np.mean(np.interp(grid, t[order], a[order])))


def amplitude_and_frequency(t, a, window):
    inwin = (t >= window[0]) & (t <= window[1])
    vals = a[inwin]
    if len(vals) < 100:
        raise ValueError("insufficient displayed sinusoidal path")
    crossing = (t[:-1] >= window[0]) & (t[1:] <= window[1]) & (a[:-1] < 0) & (a[1:] >= 0)
    tx = t[:-1][crossing] + (t[1:][crossing] - t[:-1][crossing]) * (-a[:-1][crossing]) / (
        a[1:][crossing] - a[:-1][crossing]
    )
    if len(tx) < 10:
        raise ValueError("insufficient source display crossings")
    frequency = 1 / float(np.polyfit(np.arange(len(tx)), tx, 1)[0])
    return float(np.ptp(vals) / 2), frequency, len(tx)


def positive_interval_delta(aa, bb, error):
    if bb - aa <= 2 * error:
        raise ValueError("source differential interval includes nonpositive denominator")
    return bb - aa - 2 * error, bb - aa + 2 * error


def ld_eq3(r, a1, a2):
    num = a2 * a2 - a1 * a1
    den = (a1 * 2 * math.pi * 200) ** 2 - (a2 * 2 * math.pi * 100) ** 2
    if min(r, a1, a2, num, den) <= 0:
        raise ValueError("Eq3 inductance domain")
    return r * math.sqrt(num / den)


def interval_contains(bounds, value):
    return bounds[0] <= value <= bounds[1]


def analyze(curves, uncertainty_pt=UNCERTAINTY_PT):
    source = ingest_source(QTEXT, citation=f"Lan {DOI}, Eq. (3) legacy pulse fixture")
    model = compile_model(read_json(QSPEC), source)
    data = []
    worst_compiler_diff = 0.0
    for motor, item in TABLE.items():
        td, ad, md = curves[(motor, "d")]
        tq, aq, mq = curves[(motor, "q")]
        err = uncertainty_pt * CAL[motor][-1] / CAL[motor][-2]
        plateau = [display_plateau(td, ad, w) for w in D_WINDOWS]
        # Source averaging interval unknown; alternate settled-window boundaries retained.
        variants = [
            display_plateau(td, ad, (w[0] + shift, w[1] - shift))
            for w in D_WINDOWS
            for shift in (0, 0.005, 0.01)
        ]
        ddelta = (
            min(variants[3:]) - max(variants[:3]) - 2 * err,
            max(variants[3:]) - min(variants[:3]) + 2 * err,
        )
        if ddelta[0] <= 0:
            raise ValueError("nonpositive visible plateau contrast")
        du = item["d_voltages"][1] - item["d_voltages"][0]
        rbounds = [du / ddelta[1], du / ddelta[0]]
        amps = [amplitude_and_frequency(td, ad, w) for w in AC_WINDOWS]
        a1, a2 = amps[0][0], amps[1][0]
        # Positive equal-amplitude-voltage Eq3 domain; conservative independent corners.
        ldvals = [
            ld_eq3(r, x, y)
            for r, x, y in itertools.product(
                (*rbounds, item["reported_r"]), (a1 - err, a1 + err), (a2 - err, a2 + err)
            )
        ]
        ldbounds = [min(ldvals), max(ldvals)]
        # Required voltage amplitude ratio if the reported R/Ld and visible current
        # amplitudes shared a stationary ideal RL model. Actual source amplitudes absent.
        imp = [
            math.hypot(item["reported_r"], 2 * math.pi * f * item["reported_ld"])
            for f in (200, 100)
        ]
        voltage_ratio = [
            (a2 - err) * imp[1] / ((a1 + err) * imp[0]),
            (a2 + err) * imp[1] / ((a1 - err) * imp[0]),
        ]
        peaks = positive_pulses(tq, aq, 2.0 if motor == 1 else 1.0)
        avg = [float(np.mean(peaks[:3])), float(np.mean(peaks[3:]))]
        qdelta = positive_interval_delta(*avg, err)
        h_results = []
        u1, u2 = item["q_voltages"]
        for h in (0.0001, 0.0002):
            value = model.step({"u1": u1, "u2": u2, "i1": avg[0], "i2": avg[1], "h": h})["outputs"][
                "Lq_est"
            ]
            exact = (u2 - u1) * h / (avg[1] - avg[0])
            worst_compiler_diff = max(worst_compiler_diff, abs(value - exact))
            bounds = [(u2 - u1) * h / qdelta[1], (u2 - u1) * h / qdelta[0]]
            h_results.append(
                {
                    "h_s": h,
                    "source_scope": "Sec2.3 experiment" if h == 0.0002 else "Sec2.2 generic",
                    "visible_peak_eq3_h": value,
                    "conditional_interval_h": bounds,
                    "reported_lq_in_interval": interval_contains(bounds, item["reported_lq"]),
                }
            )
        data.append(
            {
                "motor": motor,
                "source_table": item,
                "d_vector": md,
                "q_vector": mq,
                "display_uncertainty_a": err,
                "plateau_display_average_a": plateau,
                "conditional_r_interval_ohm": rbounds,
                "reported_r_in_interval": interval_contains(rbounds, item["reported_r"]),
                "sinusoidal_display": [
                    {
                        "window_s": w,
                        "nominal_frequency_hz": f,
                        "half_peak_to_peak_a": x[0],
                        "display_crossing_frequency_hz": x[1],
                        "crossings": x[2],
                    }
                    for w, f, x in zip(AC_WINDOWS, (200, 100), amps, strict=True)
                ],
                "conditional_equal_voltage_ld_interval_h": ldbounds,
                "reported_ld_in_interval": interval_contains(ldbounds, item["reported_ld"]),
                "conditional_required_voltage_amp2_to_amp1": voltage_ratio,
                "visible_three_plus_three_q_peaks_a": peaks,
                "visible_group_mean_a": avg,
                "q_positive_pulse_width_not_resolved": True,
                "conditional_delta_i_required_for_reported_lq_at_200us_a": (u2 - u1)
                * 0.0002
                / item["reported_lq"],
                "conditional_effective_h_at_reported_lq_s": item["reported_lq"]
                * (avg[1] - avg[0])
                / (u2 - u1),
                "q_eq3_branches": h_results,
            }
        )
    if worst_compiler_diff > 1e-14:
        raise ValueError("compiled Eq3 parity")
    return {
        "schema": "oeal.lan-fig6-source-diagnostic/1",
        "doi": DOI,
        "url": URL,
        "source_pdf_url": PDF_URL,
        "source_pdf_sha256": PDF_SHA,
        "source_pdf_bytes": PDF_BYTES,
        "source_license": "CC BY 4.0",
        "page": 8,
        "display_uncertainty_pt": uncertainty_pt,
        "source_transcription_sha": source["source_sha256"],
        "compiled_q_eq3_max_abs_h": worst_compiler_diff,
        "motors": data,
        "original_numerical_reproduction": False,
        "independent_hardware_validation": False,
        "limitations": [
            "Vector paths are display geometry, not raw ADC samples or acquisition clock.",
            "Source actual filter, averaging windows, sinusoidal voltage amplitudes, "
            "pulse sample epoch and source raw waveforms unavailable.",
            "Equal voltage amplitude ideal-RL assumption and visible peak surrogate "
            "are conditional; mismatch does not establish author error.",
            "Printed generic 100us and experiment 200us investigated separately.",
        ],
    }


def run(path, out, verify=False):
    path, out = Path(path), Path(out)
    if out.is_symlink() or (out.exists() and not verify):
        raise ValueError("fresh output required")
    if verify and (
        not out.is_dir() or {p.name for p in out.iterdir()} != {"result.json", "receipt.json"}
    ):
        raise ValueError("receipt inventory differs")
    curves = extract(path)
    obj = analyze(curves)
    obj["wider_display_uncertainty_sensitivity"] = [
        {
            "uncertainty_pt": e,
            "motors": [
                {
                    k: row[k]
                    for k in (
                        "motor",
                        "conditional_r_interval_ohm",
                        "conditional_equal_voltage_ld_interval_h",
                        "reported_ld_in_interval",
                        "q_eq3_branches",
                    )
                }
                for row in analyze(curves, e)["motors"]
            ],
        }
        for e in (1.0, 1.5)
    ]
    result = encoded(obj)
    receipt = encoded(
        {
            "schema": "oeal.lan-fig6-source-receipt/1",
            "source_pdf_sha256": PDF_SHA,
            "result_sha256": sha(result),
        }
    )
    if verify:
        if (
            any(
                (out / name).is_symlink() or not (out / name).is_file()
                for name in ("result.json", "receipt.json")
            )
            or (out / "result.json").read_bytes() != result
            or (out / "receipt.json").read_bytes() != receipt
        ):
            raise ValueError("replay mismatch")
        return
    if out.exists():
        raise ValueError("fresh output required")
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        stage = Path(temp) / "stage"
        stage.mkdir()
        (stage / "result.json").write_bytes(result)
        (stage / "receipt.json").write_bytes(receipt)
        if out.exists() or out.is_symlink():
            raise ValueError("fresh output required")
        stage.rename(out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    args = p.parse_args()
    run(args.source_pdf, args.out, args.verify_only)


if __name__ == "__main__":
    main()
