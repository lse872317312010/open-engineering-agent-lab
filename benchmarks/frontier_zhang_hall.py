"""Zhang embedded-Hall current reconstruction: exact-source figure and bounded phasor audit."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from oeal.algorithm_model import compile_model
from oeal.paper_source import verify_source
from oeal.transforms import clarke, inverse_clarke, inverse_park, park

DOI = "10.1109/TIE.2025.3645483"
URL = "https://purehost.bath.ac.uk/ws/files/382558131/25-TIE-4159_A_Novel_Stator_Current_Detection_Method_Based_on_Embedded_Linear_Hall_Sensors_in_FSCW-SPMSM_final_1.pdf"
PDF_SHA = "4828b92f6dfb0cc33aafbe6964921b5b5bd46b68420465b31eeafe2806344273"
K, TS, POLES = 0.00337, 1e-4, 5
# Experimental signal gain/units and no-load phasor magnitude not recorded.
BASE = 0.4  # illustrative signal unit, not measured T or V
OFFSET = 0.27  # illustrative fixed in/anti phase installation difference
TEXT = (
    "Zhang et al. DOI 10.1109/TIE.2025.3645483, independent mathematical notes.\n"
    "Eq10–12: d=(anti0-anti*c)/k; q=anti*s/k, c and s of relative-phase change.\n"
    "Eq23: d=(in_amp-anti*c)/k. Section IV: k=.00337, 10kHz interrupt.\n"
)
TRANS_SHA = "fbb5690e1a29768f02b14909331cd75111dae80804b34905f0b13890dc775a89"
VARIANTS = (
    "ideal",
    "saturation_shared",
    "saturation_unequal",
    "gain_drift",
    "phase_drift",
    "sensor_unbalanced",
)


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def verify_pdf(path):
    p = Path(path).absolute()
    if not p.is_file() or p.resolve() != p or sha(p.read_bytes()) != PDF_SHA:
        raise ValueError("exact Zhang accepted-manuscript PDF required")
    return p


def figure23(path):
    """Vector center and entire marker aperture, not author numeric log."""
    p = verify_pdf(path)
    import fitz  # optional, source pin checked before import

    with fitz.open(p) as doc:
        if len(doc) != 14:
            raise ValueError("source page count differs")
        drawings = doc[10].get_drawings()
    # Exact published plot frame from black four-edge rectangle; narrow verified page location.
    frames = [
        d["rect"]
        for d in drawings
        if d["type"] == "s"
        and len(d["items"]) == 4
        and d["color"] == (0.0, 0.0, 0.0)
        and abs(d["rect"].x0 - 81.2225) < 0.02
        and abs(d["rect"].y0 - 100.2344) < 0.02
    ]
    if len(frames) != 1:
        raise ValueError("Fig23 frame not unique")
    f = frames[0]
    markers = []
    for d in drawings:
        r = d["rect"]
        fill = d.get("fill")
        if (
            fill
            and max(abs(x - y) for x, y in zip(fill, (0.18, 0.459, 0.714), strict=True)) < 1e-4
            and 80 < r.x0 < 284
            and 105 < r.y0 < 150
            and 2.3 < r.width < 2.6
            and 2.3 < r.height < 2.6
        ):
            markers.append(r)
    if len(markers) != 12:
        raise ValueError("Fig23 marker identity differs")
    out = []
    for i, r in enumerate(sorted(markers, key=lambda a: a.x0)):
        cx = (r.x0 + r.x1) / 2
        cy = (r.y0 + r.y1) / 2
        rpm = 12 if i == 0 else 60 if i == 1 else 120 * (i - 1)
        x = 1200 * (cx - f.x0) / f.width
        # Extra 0.5 pt frame/pen registration in addition to full marker aperture.
        lower = 12 * (f.y1 - r.y1 - 0.5) / f.height
        upper = 12 * (f.y1 - r.y0 + 0.5) / f.height
        if abs(x - rpm) > 1.0:
            raise ValueError("Fig23 marker x assignment differs")
        out.append(
            dict(
                rpm=rpm,
                plot_x_rpm=x,
                center_percent=12 * (f.y1 - cy) / f.height,
                aperture_percent=[lower, upper],
                above_5_entire_aperture=lower > 5,
                source_narrative_above360=rpm > 360,
            )
        )
    return dict(
        page=11,
        frame_pt=list(f),
        markers=out,
        above360_entire_aperture_above5=[
            r["rpm"] for r in out if r["rpm"] > 360 and r["above_5_entire_aperture"]
        ],
        scope="Vector marker aperture and registration, not logged measurement uncertainty.",
    )


def compile_inverse():
    digest = sha(TEXT.encode())
    if digest != TRANS_SHA:
        raise ValueError("source note hash differs")
    source = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            source_sha256=digest,
            extractor="utf8",
            pages=[dict(page=1, text=TEXT, sha256=digest)],
        )
    )

    def anchor(prefix):
        start = TEXT.index(prefix)
        end = TEXT.index("\n", start)
        return dict(page=1, start=start, end=end, sha256=sha(TEXT[start:end].encode()))

    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="zhang-hall-phasor-inverse",
            period_s=TS,
            source_sha256=digest,
            assumptions=[
                "Normalized Hall signal unit (source gain unknown).",
                "Phasor extraction assumed settled; no original MCCF or PLL tune.",
            ],
            inputs={"anti0": "1", "anti": "1", "inamp": "1", "c": "1", "s": "1", "k": "1/A"},
            parameters={},
            states={},
            equations=[
                dict(name="id0", unit="A", expr="(anti0-anti*c)/k", anchor=anchor("Eq10")),
                dict(name="iq", unit="A", expr="anti*s/k", anchor=anchor("Eq10")),
                dict(name="id23", unit="A", expr="(inamp-anti*c)/k", anchor=anchor("Eq23")),
            ],
            outputs={"id10": "id0", "iq11": "iq", "id23": "id23"},
            updates={},
        ),
        source,
    )


def signals(id_a, iq_a, rpm, variant, n):
    """Native inverse Park/Clarke of source-defined fundamental phasors; own nuisances."""
    if variant not in VARIANTS:
        raise ValueError("unknown source condition")
    sag = 0.018 * (abs(id_a) / 7.5 + abs(iq_a) / 25) if variant.startswith("saturation") else 0.0
    anti = complex(BASE - sag - K * id_a, K * iq_a)
    inamp = BASE - (sag if variant == "saturation_shared" else 0.4 * sag)
    if not variant.startswith("saturation"):
        inamp = BASE
    anti *= np.exp(1j * OFFSET)
    if variant == "gain_drift":
        anti *= 1.01
    if variant == "phase_drift":
        anti *= np.exp(1j * math.radians(1))
    theta = np.arange(n) * TS * rpm * math.tau * POLES / 60
    aa = []
    ii = []
    for t in theta:
        a = np.array(inverse_clarke(*inverse_park(anti.real, anti.imag, float(t))))
        b = np.array(inverse_clarke(*inverse_park(inamp, 0.0, float(t))))
        if variant == "sensor_unbalanced":
            a = a * np.array([1.02, 0.98, 1.01]) + [0.002, -0.001, 0.0005]
        aa.append(a)
        ii.append(b)
    return theta, np.array(aa), np.array(ii)


def extract(theta, abc):
    """Known-angle native synchronous mean and independent LS with offsets."""
    if len(theta) != len(abc) or len(theta) < 4 or not np.all(np.isfinite(abc)):
        raise ValueError("invalid signal array")
    ab = np.array([clarke(*a)[:2] for a in abc])
    native = np.mean([park(*a, float(t)) for a, t in zip(ab, theta, strict=True)], axis=0)
    # Independent physical phase A/B/C cosine least squares with per-channel DC.
    c = np.cos(theta)
    s = np.sin(theta)
    h = np.column_stack([c, s, np.ones(len(theta))])
    rank = int(np.linalg.matrix_rank(h))
    condition = float(np.linalg.cond(h)) if rank == 3 else None
    if rank < 3:
        return complex(*native), None, rank, condition
    beta = np.linalg.lstsq(h, abc, rcond=None)[0]
    reference = np.mean(
        (beta[0] - 1j * beta[1]) * np.exp(1j * np.array([0.0, 2 * math.pi / 3, -2 * math.pi / 3]))
    )
    return complex(*native), complex(reference), rank, condition


def inverse(a, b, a0, b0, k, model):
    if k <= 0 or not math.isfinite(k) or min(abs(a), abs(b), abs(a0), abs(b0)) < 1e-12:
        raise ValueError("unobservable Hall phase/amplitude or gain")
    phase = np.angle(a / b) - np.angle(a0 / b0)
    c, s = math.cos(phase), math.sin(phase)
    out = model.step(
        dict(anti0=float(abs(a0)), anti=float(abs(a)), inamp=float(abs(b)), c=c, s=s, k=float(k))
    )["outputs"]
    # Independent complex division instead of sin/cos of relative angles.
    corrected = a / (b / abs(b)) / (a0 / b0 / abs(a0 / b0))
    ref = np.array(
        [(abs(a0) - corrected.real) / k, corrected.imag / k, (abs(b) - corrected.real) / k]
    )
    actual = np.array([out["id10"], out["iq11"], out["id23"]])
    return actual, float(np.max(np.abs(actual - ref)))


def replay(pdf):
    fig = figure23(pdf)
    model = compile_inverse()

    def measured(d, q, rpm, mode, n=200):
        t, a, b = signals(d, q, rpm, mode, n)
        return extract(t, a), extract(t, b)

    a0, b0 = measured(0, 0, 1200, "ideal")
    # Ideal generated calibration only; actual source coefficient fixed from paper.
    cal = [(d, abs(measured(d, 0, 1200, "ideal")[0][0])) for d in range(0, -15, -2)]
    kfit = -float(
        np.linalg.lstsq(
            np.column_stack([[d for d, _ in cal], np.ones(len(cal))]),
            [a for _, a in cal],
            rcond=None,
        )[0][0]
    )
    cases = []
    probe = 0
    maxerr = 0.0
    ls_max = 0.0
    for variant in VARIANTS:
        errors = []
        ref_errors = []
        for d in (0.0, -2.5, -5.0, -7.5):
            for q in np.arange(0, 25.01, 2.5):
                a, b = measured(d, float(q), 1200, variant)
                out, err = inverse(a[0], b[0], a0[0], b0[0], K, model)
                probe += 1
                maxerr = max(maxerr, err)
                out2, _ = inverse(a[1], b[1], a0[1], b0[1], K, model)
                ls_max = max(ls_max, float(np.max(np.abs(out2 - out))))
                errors.append(out - np.array([d, q, d]))
                ref_errors.append(out2 - np.array([d, q, d]))
        e = np.array(errors)
        f = np.array(ref_errors)
        cases.append(
            dict(
                variant=variant,
                points=len(e),
                native_samples=200 * len(e),
                synchronous_rmse_A=np.sqrt(np.mean(e * e, axis=0)).tolist(),
                synchronous_max_A=np.max(np.abs(e), axis=0).tolist(),
                independent_ls_rmse_A=np.sqrt(np.mean(f * f, axis=0)).tolist(),
            )
        )
    low = []
    for rpm in (0, 12, 60, 120, 360, 480, 1200, -120):
        a, b = measured(0, 12.5, rpm, "sensor_unbalanced", 100)
        out, _ = inverse(a[0], b[0], a0[0], b0[0], K, model)
        ref = None if a[1] is None else inverse(a[1], b[1], a0[1], b0[1], K, model)[0]
        low.append(
            dict(
                rpm=rpm,
                window_s=0.01,
                temporal_rank=a[2],
                temporal_condition=a[3],
                synchronous_q_error_A=float(out[1] - 12.5),
                independent_ls_q_error_A=None if ref is None else float(ref[1] - 12.5),
            )
        )
    return dict(
        doi=DOI,
        source_pdf_sha256=PDF_SHA,
        source_url=URL,
        source_note_sha256=TRANS_SHA,
        source_calibration=dict(
            k=K,
            source_id_A=list(range(0, -15, -2)),
            source_reported_R2=[0.985, 0.992],
            independent_ideal_k=kfit,
            actual_calibration_data=False,
        ),
        figure23=fig,
        author_static_points=44,
        author_step_90pct_ms=[4.6, 4.8],
        author_zero_crossing_max_A=4.2,
        author_interrupt_hz=10000,
        author_execution_us=6.45,
        native_fixed_angle_samples=sum(c["native_samples"] for c in cases) + 8 * 100 + 9 * 200,
        compiler_probes=probe,
        independent_inverse_max_A=maxerr,
        independent_phasor_comparison_max_A=ls_max,
        cases=cases,
        short_window=low,
        scope="Native transforms on source-scoped synthetic Hall fundamentals; "
        "known angle oracle, not original FEA/MCCF/PLL or closed loop.",
        original_raw_data=False,
        original_closed_loop_acceptance=False,
        independent_hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf", type=Path)
    a = p.parse_args()
    print(json.dumps(replay(a.pdf), sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
