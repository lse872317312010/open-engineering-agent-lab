"""He Table4 source-condition native sample and physical excitation audit."""

import argparse
import cmath
import hashlib
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks import he_source_sweep as hs
from benchmarks import he_zoh_binding as hz
from benchmarks.reproduce_hu_fscd import advance_electrical
from benchmarks.zhu_deadbeat_prediction import output_paths, publish
from oeal.paper_source import ingest_source
from oeal.transforms import inverse_clarke, inverse_park

DOI = hs.DOI
PDF = hs.PDF_SHA
PAGES = {
    "12": "de5bb86b0b3a16296f3b17767acd06beed09587b61fe302d664c43da0bc2d3e0",
    "17": "3876b774e7cfd95e77d7f36336dcfd0596fda4cc9eeab8a75e07c172fde4fa8f",
}
R, L, PSI, P, T = hz.R, hz.L, hz.PSI, hz.P, hz.T
H = T / 2
N = 400
NOMINAL = np.array([R, L, PSI])


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(pdf, pages):
    text = hs.extract(pdf)
    for p, digest in PAGES.items():
        path = pages / f"page-{p}.png"
        if not path.is_file() or path.is_symlink() or path.stat().st_size > 10_000_000:
            raise ValueError("missing source display identity")
        if sha(path.read_bytes()) != digest:
            raise ValueError("source display identity mismatch")
    _, tables = hs.parse(text)
    rows = {}
    for row in tables[0]:
        rpm = int(row[0])
        if rpm in (500, 1500, 3000):
            rows[rpm] = [float(row[1]), float(row[3]) * 1e-3, float(row[5])]
    if (
        set(rows) != {500, 1500, 3000}
        or "PWM Frequency/kHz" not in text[11]
        or "fixed load of 3" not in text[16]
        or "amplitude of 0.5 A" not in text[12]
        or "frequency of 10 Hz" not in text[12]
    ):
        raise ValueError("He source condition mismatch")
    src = ingest_source(pdf, citation=DOI)
    if src["source_sha256"] != PDF or len(src["pages"]) != 23:
        raise ValueError("He source exact intake mismatch")
    return dict(
        table4={str(k): v for k, v in rows.items()},
        nominal=list(NOMINAL),
        source_current_injection_a=0.5,
        conditional_injection_hz=10,
        injection_hz_context="Section 4.1 2000 rpm/4 Nm; conditional carryover to Table4.",
        source_load_nm=3.0,
        source_pwm_hz=4000,
        source_control_period_s=T,
        source_rated_voltage_v=380,
        source_dc_bus_known=False,
        source_intake=dict(status="accepted", extractor=src["extractor"], page_count=23),
    )


def coefficients(w, h, params=NOMINAL):
    r, inductance, psi = map(float, params)
    if not all(math.isfinite(x) and x > 0 for x in (r, inductance, psi)):
        raise ValueError("positive finite physical parameters required")
    a = complex(-r / inductance, -w)
    A = cmath.exp(a * h)
    B = -cmath.exp(-1j * w * h) * math.expm1(-r * h / inductance) / r
    C = -1j * w * psi / inductance * (A - 1) / a
    return A, B, C


def prediction(i, u, w, h, params=NOMINAL):
    a, b, c = coefficients(w, h, params)
    return a * i + b * u + c


def jacobian(i, u, w, h):
    """Analytic relative/log-parameter Jacobian at fixed measured state and held voltage."""
    a = complex(-R / L, -w)
    x = math.exp(-R * h / L)
    A, B, C = coefficients(w, h)
    out = []
    for j, da in enumerate((-R / L, R / L, 0.0)):
        dA = A * h * da
        dB = cmath.exp(-1j * w * h) * (-x * h * da) / R - B * (j == 0)
        integ_deriv = (dA * a - (A - 1) * da) / (a * a)
        dC = C * ((j == 2) - (j == 1)) - 1j * w * PSI / L * integ_deriv
        out.append(dA * i + dB * u + dC)
    return np.array(out)


def central_jacobian(i, u, w, h, eps=1e-5):
    result = []
    for j in range(3):
        plus = NOMINAL.copy()
        minus = NOMINAL.copy()
        plus[j] *= math.exp(eps)
        minus[j] *= math.exp(-eps)
        result.append((prediction(i, u, w, h, plus) - prediction(i, u, w, h, minus)) / (2 * eps))
    return np.array(result)


def rank_summary(rows):
    if not rows:
        return dict(rows=0, rank=0, singular_values_a=[], relative_condition=None, column_rms_a=[])
    matrix = np.array(rows)
    sig = np.linalg.svd(matrix, compute_uv=False)
    rank = int(np.sum(sig > sig[0] * 1e-8)) if sig[0] > 0 else 0
    return dict(
        rows=len(rows),
        rank=rank,
        singular_values_a=list(map(float, sig)),
        relative_condition=float(sig[0] / sig[-1]) if rank == 3 else None,
        column_rms_a=list(map(float, np.sqrt(np.mean(matrix**2, axis=0)))),
    )


def case(rpm, injection, params):
    if rpm not in (500, 1500, 3000) or injection not in (0.0, 0.5):
        raise ValueError("unreviewed He Table4 operating condition")
    w = P * rpm * math.tau / 60
    cfg = SimpleNamespace(w=w, h=H)
    iq_nom = 3 / (1.5 * P * PSI)

    def target(t):
        return complex(injection * math.sin(2 * math.pi * 10 * t), iq_nom)

    currents = np.array([*map(float, (target(0).real, target(0).imag))])
    groups = {k: [] for k in ("full", "dual", "dual_gate_T", "dual_gate_H")}
    gate_count = {"T": 0, "H": 0}
    max_native = max_jacobian = max_target = max_voltage = 0.0
    resid = {"full": [], "dual": []}
    error_signed = {"full": [], "dual": []}
    for k in range(N):
        t = k * T
        A, B, C = coefficients(w, T)
        # Inverse nominal ZOH oracle creates an excitation trajectory, not a controller.
        u = (target(t + T) - A * target(t) - C) / B
        stat = complex(*inverse_park(u.real, u.imag, w * t))
        max_voltage = max(max_voltage, abs(stat))
        start = complex(*currents)
        js = []
        flags = {"T": [], "H": []}
        for half in range(2):
            at = t + half * H
            i = complex(*currents)
            local_u = stat * cmath.exp(-1j * w * at)
            abc = inverse_clarke(*inverse_park(i.real, i.imag, w * at))
            for name, dt in (("T", T), ("H", H)):
                flags[name].append(min(map(abs, abc)) > abs(i) * math.sin(w * dt))
            j = jacobian(i, local_u, w, H)
            max_jacobian = max(
                max_jacobian, float(np.max(abs(j - central_jacobian(i, local_u, w, H))))
            )
            js.extend((j.real, j.imag))
            actual = advance_electrical(cfg, hz.MOTOR, currents, at, stat.real, stat.imag, 8)
            end = complex(*actual)
            exact = prediction(i, local_u, w, H)
            max_native = max(max_native, abs(end - exact))
            candidate = prediction(i, local_u, w, H, params)
            resid["dual"].append(abs(candidate - end))
            error_signed["dual"].append(candidate - end)
            currents = actual
        end = complex(*currents)
        j = jacobian(start, u, w, T)
        max_jacobian = max(max_jacobian, float(np.max(abs(j - central_jacobian(start, u, w, T)))))
        groups["full"].extend((j.real, j.imag))
        groups["dual"].extend(js)
        for name in ("T", "H"):
            if all(flags[name]):
                groups["dual_gate_" + name].extend(js)
                gate_count[name] += 1
        candidate = prediction(start, u, w, T, params)
        resid["full"].append(abs(candidate - end))
        error_signed["full"].append(candidate - end)
        max_native = max(max_native, abs(prediction(start, u, w, T) - end))
        max_target = max(max_target, abs(end - target(t + T)))
    return dict(
        rpm=rpm,
        injection_a=injection,
        ideal_iq_a=iq_nom,
        pwm_intervals=N,
        native_half_holds=2 * N,
        peak_inverse_oracle_voltage_v=max_voltage,
        max_native_reference_error_a=max_native,
        max_target_endpoint_error_a=max_target,
        max_relative_jacobian_fd_error_a=max_jacobian,
        gate_accepted_periods=gate_count,
        excitation={name: rank_summary(rows) for name, rows in groups.items()},
        source_table4_parameters=list(params),
        table4_prediction_residual={
            name: dict(
                rms_a=math.sqrt(sum(x * x for x in values) / len(values)),
                peak_a=max(values),
                mean_d_a=float(np.mean([x.real for x in error_signed[name]])),
                mean_q_a=float(np.mean([x.imag for x in error_signed[name]])),
            )
            for name, values in resid.items()
        },
    )


def run(pdf, pages):
    s = source(pdf, pages)
    rows = [case(rpm, a, s["table4"][str(rpm)]) for rpm in (500, 1500, 3000) for a in (0.0, 0.5)]
    return dict(
        doi=DOI,
        pdf_sha256=PDF,
        page_png_sha256=PAGES,
        source=s,
        scope=(
            "Source Table4 speed/load/amplitude and source 4kHz clock; conditional 10Hz carryover "
            "from Section 4.1. Nominal inverse-oracle native electrical acquisition and physical "
            "local sensitivity; no author estimator, hardware or raw voltage."
        ),
        scientific_acceptance=False,
        rows=rows,
        native_half_holds=sum(x["native_half_holds"] for x in rows),
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--pages", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    output_paths(a.output)
    result = run(a.pdf, a.pages)
    raw = (
        json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()
    receipt = dict(
        doi=DOI,
        pdf_sha256=PDF,
        entry_sha256=sha(Path(__file__).read_bytes()),
        result_sha256=sha(raw),
    )
    publish(
        a.output, raw, (json.dumps(receipt, sort_keys=True, separators=(",", ":")) + "\n").encode()
    )


if __name__ == "__main__":
    main()
