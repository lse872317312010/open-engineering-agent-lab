"""Fang Sec. 5 and Fig. 13. Controller L alone changes, with no promotion."""

import cmath
import math
from dataclasses import replace

import numpy as np

from benchmarks import fang_binding as fang
from benchmarks import fang_timing_limits as f

PLANT = replace(fang.PLANT, stator_resistance_ohm=1.6, flux_linkage_wb=0.006)
CONTROL = replace(
    fang.CONTROL, duration_s=0.0841, step_time_s=0.08, iq_reference_a=0.2, vdc_v=100.0
)
GAINS = {"p1": (f.B1, f.B2), "p3": (0.85 + 0j, 0.50625 + 0j)}


def build(label, ratio):
    source = fang.ingest_source(
        fang.PAPER / "fang_mfcc.md",
        citation="Fang & Chen 2024; Eqs. 12–13",
        source_kind="transcription",
    )
    spec = fang.read_json(fang.PAPER / "fang_mfcc.json")
    spec["assumptions"] = [
        f"500 rad/s, g=Ts/({ratio}*9mH), {label} Table 2, previous issued voltage, unclipped"
    ]
    b1, b2 = GAINS[label]
    changes = dict(g=f.G / ratio, b1r=b1.real, b1i=b1.imag, b2r=b2.real, b2i=b2.imag)
    for key, value in changes.items():
        spec["parameters"][key]["value"] = value
    return fang.compile_model(spec, source)


def independent(label, ratio, rows):
    """Exact stationary hold and closed-loop affine solution for all ticks, including startup."""
    r, lq, psi = PLANT.stator_resistance_ohm, PLANT.q_inductance_h, PLANT.flux_linkage_wb
    b1, b2 = GAINS[label]
    g = f.G / ratio
    a = cmath.exp(complex(-r / lq, -f.W) * f.H)
    b = -math.expm1(-r * f.H / lq) / r * cmath.exp(-2j * f.W * f.H)
    back = -1j * f.W * psi * (1 - a) / (r + 1j * f.W * lq)
    c = 1 - 1j * f.W * f.H
    p = np.array([c - b1, b1, -g, g])
    bias = np.array([-b2, b2, 1.0, 0.0])
    A = np.array([[a, 0, 0, b], p, bias, bias - c / g * p])
    x = np.zeros(4, complex)
    gap = 0.0
    for row in rows:
        x = A @ x + np.array([back, 0, 0, 1j * row["ref_q_a"] / g])
        gap = max(gap, abs(x[0] - complex(row["next_d_a"], row["next_q_a"])))
    # Eq. 14 omits physical R and the issue-angle hold. Keep both model radii.
    z = (ratio - 1) * c * (c - b1)
    poles = np.roots([1, -1 - b1, z + f.G * b2 + b1, -z, 0.0])
    return dict(
        physical_radius=max(abs(np.linalg.eigvals(A))),
        eq14_radius=max(abs(poles)),
        closed_gap_a=gap,
    )


def run():
    metrics, traces = {}, {}
    for name, ratio in [("pi", 1.0), ("p1", 2.0), ("p3", 2.0), ("p1", 2.5), ("p3", 2.5)]:
        model = None if name == "pi" else build(name, ratio)
        result = fang._simulate(model, PLANT, CONTROL, f.W)
        data = result.pop("trace")
        key = name + "_L" + str(int(10 * ratio))
        rows = traces[key] = [dict(zip(data["columns"], r, strict=True)) for r in data["samples"]]
        start = next(k for k, r in enumerate(rows) if r["ref_q_a"])
        step = rows[start:]
        result.update(
            step=start,
            first_response_a=step[2]["iq_a"],
            peak_a=max(r["iq_a"] for r in step),
            tail_peak_error_a=max(abs(r["iq_a"] - 0.2) for r in step[-10:]),
            required_bus_v=result["peak_command_v"] * math.sqrt(3),
            pre_step_a=step[0]["iq_a"],
        )
        if model:
            result.update(independent(name, ratio, rows))
        metrics[key] = result
    return metrics, traces
