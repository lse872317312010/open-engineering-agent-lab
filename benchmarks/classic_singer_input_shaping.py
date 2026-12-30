"""Singer/Seering indexed journal equations and source textual robustness thresholds."""

import argparse
import cmath
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.multiphysics import rk4
from oeal.paper_source import verify_source

DOI = "10.1115/1.2894142"
SOURCE = (
    "https://citeseerx.ist.psu.edu/document?"
    "doi=558e513cdf1f4f7c943978b29dcd330a14e068bd&repid=rep1&type=pdf"
)
PRECURSOR = "https://hdl.handle.net/1721.1/6048"
TEXT = (
    "Independent transcription of the indexed 1990 journal Eqs 1–8 and Figs 2–8: "
    "a damped mode response after the final impulse is a sum of in-phase "
    "and quadrature components. Normalize by total command amplitude. "
    "Two, three and four impulse constraints respectively cancel a nominal "
    "residual and its first and second frequency derivatives. Convolve "
    "sequences to suppress independent modes. Positive amplitudes sum to one."
)
TRANS_SHA = "a520c6fb7e671ced0c3eed628238ddbc17472294f8253799b920aebde0be0a0f"
MODEL_SHA = "7b177017ee67f71d477b213514c88f442aecbcea54eaa8e930f62e4f3266bff1"
DESIGN_HZ = 50.0


def shaper(f_hz, damping, order):
    if (
        not math.isfinite(f_hz)
        or f_hz <= 0
        or not math.isfinite(damping)
        or not 0 <= damping < 1
        or type(order) is not int
        or order not in (1, 2, 3)
    ):
        raise ValueError("require positive finite frequency, underdamping and order 1/2/3")
    dt = 1 / (2 * f_hz * math.sqrt(1 - damping**2))
    k = math.exp(-math.pi * damping / math.sqrt(1 - damping**2))
    a = [math.comb(order, j) * k**j / (1 + k) ** order for j in range(order + 1)]
    return [(j * dt, v) for j, v in enumerate(a)]


def check_sequence(seq):
    if (
        not seq
        or any(not math.isfinite(t) or not math.isfinite(a) or t < 0 or a < 0 for t, a in seq)
        or any(seq[i][0] >= seq[i + 1][0] for i in range(len(seq) - 1))
        or abs(sum(a for _, a in seq) - 1) > 1e-12
    ):
        raise ValueError("nonnegative ordered unity-gain shaper required")


def equation_model():
    if hashlib.sha256(TEXT.encode()).hexdigest() != TRANS_SHA:
        raise ValueError("reviewed transcription identity differs")
    source = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            source_sha256=TRANS_SHA,
            extractor="utf8",
            pages=[dict(page=1, text=TEXT, sha256=TRANS_SHA)],
        )
    )
    anchor = dict(page=1, start=0, end=len(TEXT), sha256=TRANS_SHA)
    spec = dict(
        schema="oeal.algorithm-spec/1",
        id="singer-seering-residual-components",
        source_sha256=TRANS_SHA,
        period_s=1.0,
        assumptions=[
            "Static arithmetic accumulator for externally computed modal factors.",
            "No physical impulse actuation or sampled plant in this DAG.",
        ],
        inputs={k: "1" for k in ("amp", "decay", "sine", "cosine", "oldc", "olds")},
        parameters={},
        states={},
        updates={},
        equations=[
            dict(name="c", expr="oldc+amp*decay*cosine", unit="1", source=anchor),
            dict(name="s", expr="olds+amp*decay*sine", unit="1", source=anchor),
        ],
        outputs={"c": "c", "s": "s"},
    )
    # Existing OEAL compiler schema binds each equation to a source anchor.
    for e in spec["equations"]:
        e["anchor"] = e.pop("source")
    if document_hash(spec) != MODEL_SHA:
        raise ValueError("reviewed arithmetic specification identity differs")
    return compile_model(spec, source), MODEL_SHA


def residual(seq, f, z, compiled=None):
    check_sequence(seq)
    if not math.isfinite(f) or f <= 0 or not math.isfinite(z) or not 0 <= z < 1:
        raise ValueError("invalid actual modal frequency/damping")
    w = math.tau * f
    wd = w * math.sqrt(1 - z * z)
    end = seq[-1][0]
    exponential = complex(-z * w, wd)
    ref = sum(a * cmath.exp(exponential * (end - t)) for t, a in seq)
    c = s = 0.0
    for t, a in seq:
        d = end - t
        if compiled is None:
            c += a * math.exp(-z * w * d) * math.cos(wd * d)
            s += a * math.exp(-z * w * d) * math.sin(wd * d)
        else:
            step = compiled.step(
                dict(
                    amp=a,
                    decay=math.exp(-z * w * d),
                    cosine=math.cos(wd * d),
                    sine=math.sin(wd * d),
                    oldc=c,
                    olds=s,
                ),
                {},
            )["outputs"]
            c, s = step["c"], step["s"]
    err = abs(complex(c, s) - ref)
    if err > 1e-12:
        raise ValueError("compiled quadrature differs")
    # Actual step displacement envelope uses the canonical two-pole prefactor;
    # also retain the normalized complex sum alone (common input-shaper convention).
    return abs(complex(c, s)), abs(complex(c, s)) / math.sqrt(1 - z * z), err


def contiguous_band(x, y, limit=0.05):
    center = int(np.argmin(abs(x - 1)))
    if y[center] >= limit:
        raise ValueError("nominal residual threshold failed")
    lo = hi = center
    while lo and y[lo - 1] < limit:
        lo -= 1
    while hi + 1 < len(y) and y[hi + 1] < limit:
        hi += 1
    return float(x[lo]), float(x[hi])


def native_end(seq, f, z):
    """Existing OEAL RK4, exact piecewise-held command epochs, unit DC-gain mode."""
    check_sequence(seq)
    w = math.tau * f
    wd = w * math.sqrt(1 - z * z)
    x = np.zeros(2)
    t0 = 0.0
    command = 0.0
    ticks = 0

    def integrate(a, b, state, u):
        n = max(1, math.ceil((b - a) * f * 500))
        h = (b - a) / n
        for j in range(n):
            state = rk4(
                lambda _t, y: np.array([y[1], w * w * (u - y[0]) - 2 * z * w * y[1]]),
                a + j * h,
                state,
                h,
            )
        return state, n

    for t, a in seq:
        if t > t0:
            x, n = integrate(t0, t, x, command)
            ticks += n
        command += a
        t0 = t
    end_envelope = math.hypot(x[0] - 1, (x[1] + z * w * (x[0] - 1)) / wd)
    # Verify via free response after final command, not sampled maxima as a proxy.
    future, extra = integrate(t0, t0 + 1 / f, x, command)
    pred = math.hypot(future[0] - 1, (future[1] + z * w * (future[0] - 1)) / wd)
    return end_envelope, abs(pred - end_envelope * math.exp(-z * w / f)), ticks + extra


def run():
    compiled, spec_sha = equation_model()
    ratios = np.linspace(0.4, 1.6, 601)
    curve = []
    max_parity = 0.0
    for z in (0.0, 0.05, 0.2):
        for order in (1, 2, 3):
            seq = shaper(DESIGN_HZ, z, order)
            vals = [residual(seq, DESIGN_HZ * r, z, compiled) for r in ratios]
            max_parity = max(max_parity, max(v[2] for v in vals))
            complex_sum = np.array([v[0] for v in vals])
            envelopes = np.array([v[1] for v in vals])
            curve.append(
                dict(
                    damping=z,
                    order=order,
                    impulses=len(seq),
                    amplitudes=[a for _, a in seq],
                    delay_s=seq[-1][0],
                    complex_sum_band=contiguous_band(ratios, complex_sum),
                    displacement_envelope_band=contiguous_band(ratios, envelopes),
                    nominal_fraction=vals[300][1],
                )
            )
    # Source reports approximate ±5%, ±20%, −30/+40%, not numeric plot datasets.
    nominal_bands = [r for r in curve if r["damping"] == 0.05]
    damping_cases = [
        dict(
            order=n,
            actual_damping=z,
            residual_fraction=residual(shaper(DESIGN_HZ, 0.05, n), DESIGN_HZ, z, compiled)[1],
        )
        for n in (1, 2, 3)
        for z in (0, 0.025, 0.05, 0.1, 0.15, 0.2)
    ]
    native = []
    for order in (1, 2, 3):
        seq = shaper(DESIGN_HZ, 0.05, order)
        for f, z in ((50, 0.05), (45, 0.05), (60, 0.05), (50, 0.2)):
            expected = residual(seq, f, z, compiled)[1]
            actual, tail, ticks = native_end(seq, f, z)
            native.append(
                dict(
                    order=order,
                    frequency_hz=f,
                    damping=z,
                    steps=ticks,
                    native_envelope=actual,
                    closed_form_envelope=expected,
                    native_absolute_error=abs(actual - expected),
                    tail_decay_error=tail,
                )
            )
    direct = shaper(50, 0.05, 2)
    second = shaper(120, 0.08, 2)
    combined = sorted((t + u, a * b) for t, a in direct for u, b in second)
    multi = [
        dict(
            frequency_hz=f,
            damping=z,
            first_only=residual(direct, f, z, compiled)[1],
            combined=residual(combined, f, z, compiled)[1],
        )
        for f, z in ((50, 0.05), (120, 0.08))
    ]
    # Digital timing example is independent and not an author clock.
    neg = []
    for n in (1, 2, 3):
        seq = shaper(50, 0.2, n)
        rounded = [(round(t / 0.001) * 0.001, a) for t, a in seq]
        reversed_weights = [(t, a) for (t, _), (_, a) in zip(seq, reversed(seq), strict=True)]
        neg.append(
            dict(
                order=n,
                ideal=residual(seq, 50, 0.2, compiled)[1],
                fixed_1ms_epoch=residual(rounded, 50, 0.2, compiled)[1],
                wrong_weight_order=residual(reversed_weights, 50, 0.2, compiled)[1],
            )
        )
    if (
        max(r["native_absolute_error"] for r in native) >= 1e-7
        or max(r["tail_decay_error"] for r in native) >= 1e-7
    ):
        raise ValueError("native and analytical residual or tail-decay mismatch")
    return dict(
        schema="oeal.classic-singer-source-diagnostic/1",
        doi=DOI,
        source=dict(
            edition="ASME JDSMC 112(1), 76–82, 1990",
            url=SOURCE,
            kind="indexed_exact_journal_body",
            pdf_byte_identity_checked=False,
            precursor_url=PRECURSOR,
            precursor_not_journal=True,
            direct_access="CiteSeerX HTTP 429; MIT repository download HTTP 405",
            original_drs_data_available=False,
            commercial_rights_confirmed=False,
        ),
        model_spec_sha256=spec_sha,
        transcription_sha256=TRANS_SHA,
        design_frequency_hz=DESIGN_HZ,
        frequency_ratio_grid=[0.4, 1.6, 0.002],
        static_conditions=len(curve) * len(ratios),
        compiled_complex_parity_max=max_parity,
        frequency_bands=curve,
        source_text_approx_bands=[[-0.05, 0.05], [-0.2, 0.2], [-0.3, 0.4]],
        source_text_scope="approximate Fig3/5/7 narrative thresholds, no plot readback",
        nominal_damping_005_bands=nominal_bands,
        damping_cases=damping_cases,
        native_cases=native,
        two_mode_convolution=multi,
        combined_impulses=len(combined),
        combined_duration_s=combined[-1][0],
        timing_and_weight_negatives=neg,
        native_scope="synthetic canonical second-order unit-DC-gain mode; no DRS plant",
        hardware_acceptance=False,
        scientific_acceptance="not_evaluated",
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    data = (json.dumps(run(), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if args.verify_only:
        if args.out.read_bytes() != data:
            raise ValueError("reviewed output differs")
    else:
        with args.out.open("xb") as f:
            f.write(data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
