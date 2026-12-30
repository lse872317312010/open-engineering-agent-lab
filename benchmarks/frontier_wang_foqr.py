"""Wang FOQR Eq56 printed operator and native current-port witness."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks.reproduce_hu_fscd import advance_electrical
from oeal.algorithm_model import compile_model
from oeal.models.pmsm import MotorParameters
from oeal.paper_source import verify_source
from oeal.transforms import inverse_park

DOI = "10.3390/fractalfract10070491"
URL = "https://www.mdpi.com/2504-3110/10/7/491"
FIG11_URL = (
    "https://mdpi-res.com/fractalfract/fractalfract-10-00491/article_deploy/"
    "html/images/fractalfract-10-00491-g011.png"
)
FIG11_SHA256 = "b8600ccbef949ac3524b4262a516060cfeffcc77964fe153187ec3733813f6a1"
FIG11_RGB_SHA256 = "adb8deddea8d1abb9f8fdc79bbd356b95f675d4c4bb72855dbb89af27e7eb6df"
FIG11_SIZE = 28612
SOURCE_TEXT = (
    "Xiaohong Wang et al., DOI 10.3390/fractalfract10070491; typed transcription.\n"
    "Eq56: s^1.2 approximated by N(z)/D(z) at 16 kHz. Descending powers: "
    "N=[1,-3.479,4.584,-2.794,.7531,-.0644]; "
    "D=[7.682e-6,-1.691e-5,1.233e-5,-3.456e-6,4.581e-7,-6.675e-8].\n"
    "Eq28: R=2 kr wc sin(mu*pi/2) q/(q*q+(2 wc-2 cos(mu*pi/2) wr^mu) q"
    "+wr^(2mu)), q=s^mu. Eq29: wr=6 omega_e_hat.\n"
    "Table1: R=1.875 ohm, Ld=Lq=.0044 H, flux=.0733 Wb, pole pairs=4. "
    "Section5: 300/600/2000 rpm experiments; PWM16kHz; deadtime2us.\n"
    "Fig11: ideal fractional derivative and IRID approximated curves. "
    "Source raw data and high-precision coefficients not public.\n"
)
SOURCE_SHA256 = "fb3e5c13eac23d0ae72199d48711ae6c992d25f4a7f3ebbe759c1da238d29e67"
NUM = np.array([1.0, -3.479, 4.584, -2.794, 0.7531, -0.0644])
DEN = np.array([7.682e-6, -1.691e-5, 1.233e-5, -3.456e-6, 4.581e-7, -6.675e-8])
FS = 16000
TS = 1 / FS
MU = 1.2
R, L, FLUX, POLES = 1.875, 0.0044, 0.0733, 4


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def _read_fig11(b):
    # Exact fetched-byte identity first; no optional decode before wrong-source guard.
    if len(b) != FIG11_SIZE or _sha(b) != FIG11_SHA256:
        raise ValueError("exact publisher Figure11 fetched PNG bytes required")
    try:
        from PIL import Image
    except ImportError as exc:
        raise ValueError("optional Pillow required for Figure11 raster audit") from exc
    with Image.open(io.BytesIO(b)) as im:
        if im.format != "PNG" or im.size != (2275, 1735):
            raise ValueError("unexpected source figure dimensions")
        rgb = np.array(im.convert("RGB"), dtype=np.uint8)
    if _sha(rgb.tobytes()) != FIG11_RGB_SHA256:
        raise ValueError("decoded source figure RGB digest mismatch")
    return rgb


def _compile():
    source = verify_source(
        {
            "schema": "oeal.paper-source/1",
            "citation": DOI + " Eq56 typed transcription",
            "source_kind": "transcription",
            "source_sha256": SOURCE_SHA256,
            "extractor": "utf8",
            "pages": [{"page": 1, "text": SOURCE_TEXT, "sha256": SOURCE_SHA256}],
        }
    )
    start = SOURCE_TEXT.index("Eq56:")
    end = SOURCE_TEXT.index("\n", start)
    anchor = {
        "page": 1,
        "start": start,
        "end": end,
        "sha256": _sha(SOURCE_TEXT[start:end].encode()),
    }
    states = {f"{p}{k}": {"unit": "1", "initial": 0.0} for p in ("x", "y") for k in range(1, 6)}
    params = {f"b{k}": {"unit": "1", "value": float(v)} for k, v in enumerate(NUM)}
    params.update({f"a{k}": {"unit": "1", "value": float(v)} for k, v in enumerate(DEN)})
    expr = "(b0*u+" + "+".join(f"b{k}*x{k}" for k in range(1, 6))
    expr += "-(" + "+".join(f"a{k}*y{k}" for k in range(1, 6)) + "))/a0"
    updates = {"x1": "u", "y1": "out"}
    for k in range(2, 6):
        updates[f"x{k}"] = f"x{k - 1}"
        updates[f"y{k}"] = f"y{k - 1}"
    equations = [{"name": "out", "unit": "1", "expr": expr, "anchor": anchor}]
    for name, rhs in updates.items():
        equations.append({"name": name + "_next", "unit": "1", "expr": rhs, "anchor": anchor})
    updates = {name: name + "_next" for name in updates}
    return compile_model(
        {
            "schema": "oeal.algorithm-spec/1",
            "id": "wang-2026-printed-irid-eq56",
            "source_sha256": SOURCE_SHA256,
            "period_s": TS,
            "assumptions": [
                "Literal printed finite-precision coefficients; no corrected precision invented",
                "Numeric normalized current input (1 A scale), derivative numerical output; "
                "fractional dimensions not asserted by integer-unit compiler",
                "Standalone operator only; not observer, not full closed loop",
            ],
            "inputs": {"u": "1"},
            "parameters": params,
            "states": states,
            "equations": equations,
            "outputs": {"out": "out"},
            "updates": updates,
        },
        source,
    )


def _freq(f):
    if not math.isfinite(f) or not 0 <= f <= FS / 2:
        raise ValueError("frequency outside source sample Nyquist domain")
    z = np.exp(2j * np.pi * f / FS)
    return complex(np.polyval(NUM, z) / np.polyval(DEN, z))


def _reference_filter(u):
    x, y = np.zeros(5), np.zeros(5)
    result = []
    for v in u:
        out = float((NUM[0] * v + np.dot(NUM[1:], x) - np.dot(DEN[1:], y)) / DEN[0])
        x = np.r_[v, x[:-1]]
        y = np.r_[out, y[:-1]]
        result.append(out)
    return np.array(result)


def _compiled_filter(u):
    m = _compile()
    state = m.initial_state
    result = []
    for v in u:
        step = m.step({"u": float(v)}, state)
        result.append(step["outputs"]["out"])
        state = step["state"]
    return np.array(result), m.description["spec_sha256"]


def _figure_checks(rgb):
    r = rgb.astype(int)
    mask = (r[:, :, 2] > 180) & (r[:, :, 0] < 80) & (r[:, :, 1] < 80)
    mask[:27, :] = False
    mask[687:871, :] = False
    mask[1531:, :] = False
    mask[:, :268] = False
    mask[:, 2220:] = False
    mask[57:218, 301:1081] = False  # printed legend, not response
    rows = []
    for f in (1.0, 10.0, 100.0, 120.0, 240.0, 800.0, 1000.0, 4000.0, 7900.0):
        target = 268 + math.log10(f) * (2219 - 268) / 4
        for label, lo, hi in (("magnitude", 27, 687), ("phase", 871, 1531)):
            y, x = np.where(mask[lo:hi])
            col = x[np.argmin(np.abs(x - target))]
            ys = y[x == col] + lo
            if abs(float(col) - target) > 23 or not len(ys) or np.ptp(ys) > 12:
                raise ValueError("ambiguous or distant dashed source trace")
            actual = 10 ** ((float(col) - 268) * 4 / (2219 - 268))
            cy = float(ys.mean())
            visible = (685 - cy) / 5.7 if label == "magnitude" else (1201 - cy) * 180 / 329
            h = _freq(actual)
            pred = 20 * math.log10(abs(h)) if label == "magnitude" else math.degrees(np.angle(h))
            # Conservative +-7 original pixels reading along vertical; use actual nearest visible x.
            bound = 7 / 5.7 if label == "magnitude" else 7 * 180 / 329
            rows.append(
                {
                    "target_hz": f,
                    "actual_plot_hz": actual,
                    "panel": label,
                    "pixel_column": int(col),
                    "visible": visible,
                    "literal_eq56": pred,
                    "difference": pred - visible,
                    "vertical_pixel_uncertainty": bound,
                    "outside_pixel_uncertainty": abs(pred - visible) > bound,
                }
            )
    return rows


def _native_port(rpm):
    """Source motor, speed and sample period, explicitly synthetic ideal 1 V test."""
    w = rpm * 2 * math.pi * POLES / 60
    f = 6 * w / (2 * math.pi)
    n = 1600
    motor = MotorParameters(R, L, L, FLUX, POLES, 0.001)  # unused mechanical inertia
    case = SimpleNamespace(w=w, h=TS)
    x = np.zeros(2)
    exact = np.zeros(2)
    samples = []
    error = 0.0
    decay = math.exp(-R / L * TS)
    phase = np.exp(1j * w * TS)
    for k in range(n):
        t = k * TS
        theta = w * t
        samples.append(float(x[0]))
        # Unit d voltage excitation and speed-dependent equilibrium q voltage.
        # Unlimited ideal stationary hold; source DC link not specified.
        ab = inverse_park(math.sin(2 * math.pi * f * t), w * FLUX, theta)
        x = advance_electrical(case, motor, x, t, *ab, 4)
        # Independent exact complex stationary hold integration, then dq rotation.
        iab = complex(*exact) * np.exp(1j * theta)
        e = 1j * w * FLUX * np.exp(1j * theta)
        inext = (
            decay * iab
            + (1 - decay) / R * complex(*ab)
            - e / L * (phase - decay) / (R / L + 1j * w)
        )
        exact_c = inext * np.exp(-1j * (theta + w * TS))
        exact = np.array([exact_c.real, exact_c.imag])
        error = max(error, float(np.linalg.norm(x - exact)))
    samples = np.array(samples)
    out, spec = _compiled_filter(samples)
    ref = _reference_filter(samples)
    # Six-harmonic coherent window, 800 ticks: exactly 6/12/40 integer cycles.
    t = np.arange(800) * TS
    ker = np.exp(-2j * np.pi * f * t)
    got = np.dot(ker, out[-800:]) / np.dot(ker, samples[-800:])
    h = _freq(f)
    return {
        "rpm": rpm,
        "sixth_harmonic_hz": f,
        "native_holds": n,
        "rk4_substeps": 4 * n,
        "native_exact_max_A": error,
        "compiled_reference_max": float(np.max(np.abs(out - ref))),
        "filter_output_abs_max": float(np.max(np.abs(out))),
        "filter_tail_fft_relative_error": abs(got / h - 1),
        "literal_magnitude_dB": 20 * math.log10(abs(h)),
        "literal_phase_deg": math.degrees(np.angle(h)),
        "ideal_magnitude_dB": 24 * math.log10(2 * math.pi * f),
        "ideal_phase_deg": 108.0,
        "spec_sha256": spec,
    }


def replay(fig11):
    rgb = _read_fig11(fig11)
    poles = np.roots(DEN)
    zeros = np.roots(NUM)
    if max(abs(poles)) >= 1:
        raise ValueError("literal rational operator unstable")
    dc = float(_freq(0).real)
    # Rounded numerator sum interval: half a last visible decimal, leading 1 exact.
    # This diagnoses ill conditioning, not reconstruction of original coefficients.
    uncertainty = 0.0005 * 3 + 0.00005 * 2
    rounding = [float(NUM.sum() - uncertainty), float(NUM.sum() + uncertainty)]
    step = np.ones(800)
    compiled, spec = _compiled_filter(step)
    reference = _reference_filter(step)
    cases = [_native_port(rpm) for rpm in (300, 600, 2000)]
    if (
        max(
            float(np.max(np.abs(compiled - reference))),
            *(c["compiled_reference_max"] for c in cases),
        )
        > 1e-6
    ):
        raise ValueError("generated recurrence disagrees with direct independent history")
    if max(c["native_exact_max_A"] for c in cases) > 1e-8:
        raise ValueError("native current port disagrees with independent stationary reference")
    if max(c["filter_tail_fft_relative_error"] for c in cases) > 1e-3:
        raise ValueError(
            "coherent native current-port phasor disagrees with literal rational response"
        )
    return {
        "doi": DOI,
        "url": URL,
        "source_kind": "transcription",
        "source_sha256": SOURCE_SHA256,
        "spec_sha256": spec,
        "fig11_url": FIG11_URL,
        "fig11_sha256": FIG11_SHA256,
        "fig11_rgb_sha256": FIG11_RGB_SHA256,
        "scope": "literal Eq56 arithmetic source figure and ideal native current-port witness",
        "operator_sample_hz": FS,
        "mu": MU,
        "max_pole_radius": float(max(abs(poles))),
        "max_zero_radius": float(max(abs(zeros))),
        "printed_dc_gain": dc,
        "ideal_derivative_dc_gain": 0.0,
        "printed_num_sum": float(NUM.sum()),
        "num_sum_rounding_interval": rounding,
        "step_final_output": float(compiled[-1]),
        "step_compiled_reference_max": float(np.max(np.abs(compiled - reference))),
        "source_plot_comparisons": _figure_checks(rgb),
        "native_port_cases": cases,
        "native_holds": sum(c["native_holds"] for c in cases),
        "native_input_assumptions": (
            "synthetic unit 1V d excitation, fixed speed, unlimited ideal terminal hold"
        ),
        "missing_original_parameters": (
            "full precision IRID coefficients, FOQR wc matching, "
            "observer digital timing and dc link"
        ),
        "scientific_validation": "not_independently_validated",
        "native_closed_loop": "not_evaluated",
        "original_paper_numerical_reproduction": "not_evaluated",
        "hardware_acceptance": "not_evaluated",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fig11", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        if args.fig11.stat().st_size != FIG11_SIZE:
            raise ValueError("exact publisher Figure11 fetched PNG size required")
        result = replay(args.fig11.read_bytes())
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
