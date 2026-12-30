"""Zhang et al. source-scoped incremental current loop and QRC audit."""

import argparse
import hashlib
import io
import json
import math
import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks.reproduce_hu_fscd import advance_electrical
from oeal.algorithm_model import compile_model
from oeal.models import MotorParameters
from oeal.paper_source import ingest_source, verify_source
from oeal.transforms import inverse_clarke, inverse_park, park

DOI = "10.3390/electronics15173790"
PDF_SHA = "b5e17b7a0f74c56f5c73df767e6ed4c787c75ff1aae710dc05ee694d0764a52c"
PAGE_SHA = "2b88e03bd5b97c182d33644e27780ba86364217e30733bd392101ac75c4460b8"
R, L, FLUX, P, TS, BUS = 0.077, 0.000745, 0.1781, 4, 0.0001, 540.0
W = math.tau * 50 / 60 * P
IQ = 1 / (1.5 * P * FLUX)
MOTOR = MotorParameters(R, L, L, FLUX, P, 0.01225)
GAINS = {
    "initial": (100.0, 5.0, 0.2, 100.0, 0.5, 0.5, 0.5, 5.0),
    "tuned": (212.56, 8.64, 0.37, 219.49, 0.22, 0.71, 0.91, 8.23),
}
SOURCE_TEXT = "Eq20: y=b0*e+b2*e2-a1*y1-a2*y2.\n"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def compiled_qrc():
    h = sha(SOURCE_TEXT.encode())
    src = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI + " Eq20 typed review",
            source_kind="transcription",
            extractor="utf8",
            source_sha256=h,
            pages=[dict(page=1, text=SOURCE_TEXT, sha256=h)],
        )
    )
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="zhang-idpcc-qrc",
            source_sha256=h,
            period_s=TS,
            assumptions=["Recurrence algebra only"],
            inputs={
                "b0": "V/A",
                "b2": "V/A",
                "e": "A",
                "e2": "A",
                "a1": "1",
                "a2": "1",
                "y1": "V",
                "y2": "V",
            },
            parameters={},
            states={},
            equations=[
                dict(
                    name="y",
                    unit="V",
                    expr="b0*e+b2*e2-a1*y1-a2*y2",
                    anchor=dict(
                        page=1,
                        start=0,
                        end=len(SOURCE_TEXT) - 1,
                        sha256=sha(SOURCE_TEXT[:-1].encode()),
                    ),
                )
            ],
            outputs={"y": "y"},
            updates={},
        ),
        src,
    )


def coefficients(speed, gain):
    if gain not in GAINS or not math.isfinite(speed):
        raise ValueError("unreviewed QRC gain or speed")
    kr, wb, *_ = GAINS[gain]
    w0 = 6 * math.tau * speed / 60 * P
    d = 4 + 4 * wb * TS + w0 * w0 * TS * TS
    a1 = 2 * (w0 * w0 * TS * TS - 4) / d
    a2 = (4 - 4 * wb * TS + w0 * w0 * TS * TS) / d
    b0 = 4 * kr * wb * TS / d
    return a1, a2, b0, -b0


def frequency_audit():
    rows = []
    for gain in GAINS:
        kr, wb, *_ = GAINS[gain]
        for speed in (-50.0, -1.0, 0.0, 1.0, 50.0):
            a1, a2, b0, b2 = coefficients(speed, gain)
            w0 = abs(6 * math.tau * speed / 60 * P)
            rho = float(max(abs(np.roots([1, a1, a2]))))
            error = 0.0
            for f in (0.1, 1.0, 20.0, 100.0, 1000.0):
                z = np.exp(2j * math.pi * f * TS)
                s = 2 / TS * (1 - 1 / z) / (1 + 1 / z)
                exact = 2 * kr * wb * s / (s * s + 2 * wb * s + w0 * w0)
                candidate = (b0 + b2 / z**2) / (1 + a1 / z + a2 / z**2)
                error = max(error, abs(candidate - exact))
            rows.append(
                dict(
                    gain=gain,
                    speed_rpm=speed,
                    radius=rho,
                    bilinear_max_error=float(error),
                    dc_denominator=1 + a1 + a2,
                    strict_frozen_radius=bool(speed != 0 and rho < 1),
                    zero_speed_pole_cancellation=bool(speed == 0),
                )
            )
    return rows


def fal(x, alpha, delta):
    return np.where(np.abs(x) <= delta, x / delta ** (1 - alpha), np.sign(x) * np.abs(x) ** alpha)


def source_audit(page):
    from PIL import Image

    with Path(page).open("rb") as f:
        raw = f.read(8_000_001)
    if sha(raw) != PAGE_SHA:
        raise ValueError("exact reviewed page20 render required")
    im = np.array(Image.open(io.BytesIO(raw)).convert("RGB"))
    if im.shape != (2105, 1489, 3):
        raise ValueError("source rendering shape mismatch")
    fft = []
    for method, x0, xend, dy, reported in (
        ("pi", 171, 518, 46.8, 7.43),
        ("ieso", 589, 935, 100.0, 4.26),
        ("proposed", 1003, 1348, 117.2, 3.25),
    ):
        vals = []
        for k in range(46):
            x = round(x0 + (xend - x0) / 45 * k)
            crop = im[760:1086, x - 3 : x + 4]
            mask = (
                (crop[:, :, 2] > 80)
                & (crop[:, :, 0] < 80)
                & (crop[:, :, 1] > 50)
                & (crop[:, :, 1] < 180)
            )
            ys = np.where(mask)[0]
            vals.append(float((1085 - (min(ys) + 760)) / dy) if len(ys) else 0.0)

        def band(indices, n, vals=vals, dy=dy):
            v = np.array([vals[k] for k in indices])
            return [
                float(np.linalg.norm(v)),
                float(np.linalg.norm(np.maximum(0, v - n / dy))),
                float(np.linalg.norm(v + n / dy)),
            ]

        nonfund = [k for k in range(1, 46) if k != 3]
        harmonic = [k for k in range(6, 46, 3)]
        fft.append(
            dict(
                method=method,
                reported_thd_pct=reported,
                display_bins_pct=vals,
                all_non_dc_nonfundamental=band(nonfund, 2),
                all_non_dc_nonfundamental_wide=band(nonfund, 4),
                harmonic_only=band(harmonic, 2),
                dc_included_wide=band([0, *nonfund], 4),
                fifth_seventh_pct=[vals[15], vals[21]],
                fundamental_bin_clipped=True,
            )
        )
    speed = []
    for name, x1, x2, y1, y2, color in (
        ("11a", 470, 848, 191, 290, "red"),
        ("11c", 470, 848, 339, 438, "red"),
        ("11e", 470, 848, 489, 588, "red"),
        ("13a", 491, 862, 1280, 1417, "blue"),
        ("13b", 951, 1322, 1280, 1417, "blue"),
        ("13c", 491, 862, 1475, 1611, "blue"),
        ("13d", 951, 1322, 1475, 1611, "blue"),
    ):
        crop = im[y1:y2, x1:x2]
        if color == "red":
            mask = (crop[:, :, 0] > 160) & (crop[:, :, 1] < 100) & (crop[:, :, 2] < 100)
        else:
            mask = (crop[:, :, 2] > 160) & (crop[:, :, 0] < 100) & (crop[:, :, 1] < 100)
        y, x = np.where(mask)
        if len(np.unique(x)) < 0.9 * (x2 - x1):
            raise ValueError("incomplete source visible speed trace")
        values = 70 - y * 40 / (y2 - y1)
        guard = 3 * 40 / (y2 - y1)
        speed.append(
            dict(
                figure=name,
                visible_columns=len(np.unique(x)),
                displayed_minmax_rpm=[float(values.min()), float(values.max())],
                half_span_rpm=float(np.ptp(values) / 2),
                max_deviation_with_guard_rpm=[
                    float(max(0, max(abs(values - 50)) - guard)),
                    float(max(abs(values - 50)) + guard),
                ],
            )
        )
    return dict(fft=fft, speed=speed)


def native(gain, model, controller, qrc, compiled, voltage_scale):
    from scipy.linalg import expm

    if controller not in ("idpcc", "ieso_both", "ieso_prediction_only"):
        raise ValueError("unreviewed compensation port candidate")
    if model not in ("nominal", "common_2l", "q_only_2l"):
        raise ValueError("unreviewed mismatch branch")
    rn = R if model == "nominal" else 0.5 * R
    ld = 2 * L if model == "common_2l" else L
    lq = L if model == "nominal" else 2 * L
    a = np.array([[1 - TS * rn / ld, TS * W * lq / ld], [-TS * W * ld / lq, 1 - TS * rn / lq]])
    b = TS * np.array([1 / ld, 1 / lq])
    # True native stationary hold reference, source actual plant.
    aug = np.zeros((5, 5))
    aug[:2, :2] = [[-R / L, W], [-W, -R / L]]
    aug[:2, 2:4] = np.eye(2) / L
    aug[1, 4] = -W * FLUX / L
    aug[2, 3] = W
    aug[3, 2] = -W
    exact = expm(aug * TS)
    ref = np.array([0.0, IQ])
    i = ref.copy()
    independent = i.copy()
    prev = i.copy()
    applied = np.array([-W * L * IQ, R * IQ + W * FLUX])
    prev_u = applied.copy()
    dhat = np.zeros(2)
    fhat = np.zeros(2)
    e1 = np.zeros(2)
    e2 = np.zeros(2)
    y1 = np.zeros(2)
    y2 = np.zeros(2)
    _, _, h1, h2, alpha1, delta1, alpha2, delta2 = GAINS[gain]
    a1, a2, b0, b2 = coefficients(50.0, gain)
    parity = 0.0
    comp_parity = 0.0
    clip = 0
    command_clip = 0
    records = []
    ticks = 12000
    for k in range(ticks):
        t = k * TS
        di = i - prev
        du = applied - prev_u
        discrepancy = di - dhat
        # Eq17 as printed incremental nonlinear feedback, prior estimate at k.
        prediction = i + a @ di + b * du + (TS * fhat if controller != "idpcc" else 0.0)
        command = (
            applied
            + (
                ref
                - prediction
                - a @ (prediction - i)
                - (TS * fhat if controller == "ieso_both" else 0.0)
            )
            / b
        )
        if qrc:
            err = ref - i
            y = b0 * err + b2 * e2 - a1 * y1 - a2 * y2
            if k % 100 == 0:
                for axis in (0, 1):
                    val = compiled.step(
                        {
                            "b0": b0,
                            "b2": b2,
                            "e": float(err[axis]),
                            "e2": float(e2[axis]),
                            "a1": a1,
                            "a2": a2,
                            "y1": float(y1[axis]),
                            "y2": float(y2[axis]),
                        },
                        {},
                    )["outputs"]["y"]
                    comp_parity = max(comp_parity, abs(float(y[axis]) - val))
            y2, y1 = y1, y
            e2, e1 = e1, err
            command = command + y
        # Disturbance in voltage reference before inverse Park, source Eq31.
        disturbance = voltage_scale * np.array([math.sin(6 * W * t), math.cos(6 * W * t)])
        voltage = applied + disturbance
        radius = float(np.linalg.norm(voltage))
        if radius > BUS / math.sqrt(3):
            voltage = voltage * BUS / math.sqrt(3) / radius
            clip += 1
        # Queue stores the realizable controller command, not the hidden disturbance.
        command_radius = float(np.linalg.norm(command))
        if command_radius > BUS / math.sqrt(3):
            command_clip += 1
            command = command * BUS / math.sqrt(3) / command_radius
        stat = np.array(inverse_park(*voltage, W * t))
        ind_start = np.array(park(*stat, W * t))
        independent = (exact @ np.r_[independent, ind_start, 1.0])[:2]
        if controller != "idpcc":
            dhat, fhat = (
                a @ dhat + b * du + TS * fhat + h1 * fal(discrepancy, alpha1, delta1),
                fhat + h2 * fal(discrepancy, alpha2, delta2),
            )
        prev = i.copy()
        i = advance_electrical(SimpleNamespace(w=W, h=TS), MOTOR, i, t, *stat, 2)
        parity = max(parity, float(np.max(abs(i - independent))))
        prev_u, applied = applied, command
        records.append(i.copy())
        if not np.all(np.isfinite(i)) or np.linalg.norm(i) > 100:
            return dict(
                gain=gain,
                model=model,
                controller=controller,
                qrc=qrc,
                status="current_guard",
                ticks=k + 1,
                voltage_clip_count=clip,
                command_clip_count=command_clip,
                terminal=i.tolist(),
                independent_current_error_a=parity,
                compiler_max_error=comp_parity,
            )
    window = np.array(records[-9000:])
    t = np.arange(ticks - 9000 + 1, ticks + 1) * TS
    abc = np.array(
        [inverse_clarke(*inverse_park(*x, W * tt))[0] for x, tt in zip(window, t, strict=True)]
    )
    amp = 2 * np.abs(np.fft.rfft(abc)) / len(abc)
    fundamental = amp[3]
    thd = float(np.linalg.norm(amp[6:46:3]) / fundamental * 100) if fundamental > 1e-10 else None
    allbin = (
        float(np.linalg.norm(np.r_[amp[1:3], amp[4:46]]) / fundamental * 100)
        if fundamental > 1e-10
        else None
    )
    return dict(
        gain=gain,
        model=model,
        controller=controller,
        qrc=qrc,
        status="complete",
        ticks=ticks,
        voltage_clip_count=clip,
        command_clip_count=command_clip,
        terminal=i.tolist(),
        independent_current_error_a=parity,
        compiler_max_error=comp_parity,
        current_rmse_a=float(np.sqrt(np.mean((window - ref) ** 2))),
        phase_harmonic_only_thd_pct=thd,
        phase_all_nonfundamental_pct=allbin,
        phase_fundamental_a=float(fundamental),
        retained_dq=[[float((k + 1) * TS), *records[k].tolist()] for k in range(99, ticks, 100)],
    )


def run(pdf, page):
    with Path(pdf).open("rb") as f:
        raw = f.read(20 * 1024**2 + 1)
    if sha(raw) != PDF_SHA:
        raise ValueError("exact original PDF required")
    extracted = subprocess.run(
        ["pdftotext", "-enc", "UTF-8", "-", "-"],
        input=raw,
        check=True,
        capture_output=True,
        timeout=60,
    )
    if extracted.stderr or sha(extracted.stdout) != (
        "f0f7b0bf8bc0bc055db170a55ef3deaa9e6e0580a236593854b57d1c84ca0bff"
    ):
        raise ValueError("reviewed source extraction identity mismatch")
    pages = extracted.stdout.decode().split("\f")[:-1]
    controls = [
        [i + 1, j, ord(c)]
        for i, page in enumerate(pages)
        for j, c in enumerate(page)
        if ord(c) < 32 and c not in "\r\n\t"
    ]
    if len(pages) != 26 or len(controls) != 34:
        raise ValueError("reviewed source control glyph inventory mismatch")
    try:
        src = ingest_source(pdf, citation=DOI + " publisher PDF")
        intake = dict(status="accepted", pages=len(src["pages"]))
    except ValueError as e:
        intake = dict(status="rejected", reason=str(e))
    if intake != {
        "status": "rejected",
        "reason": "empty or invalid page text; no OCR or guess fallback",
    }:
        raise ValueError("strict reviewed intake semantics changed")
    intake.update(
        raw_extract_sha256=sha(extracted.stdout),
        raw_extract_bytes=len(extracted.stdout),
        page_control_glyph_locations=controls,
        typed_transcription_sha256=sha(SOURCE_TEXT.encode()),
    )
    audit = source_audit(page)
    model = compiled_qrc()
    rows = []
    for mismatch in ("nominal", "common_2l", "q_only_2l"):
        for gain, controller, qrc in (
            ("initial", "idpcc", False),
            ("initial", "ieso_both", False),
            ("initial", "ieso_both", True),
            ("tuned", "ieso_both", False),
            ("tuned", "ieso_both", True),
            ("tuned", "ieso_prediction_only", True),
        ):
            rows.append(native(gain, mismatch, controller, qrc, model, 1.0))
    # Nonlinear differencing counterexample and Eq9 constant-speed boundary.
    a1, d1 = GAINS["tuned"][4:6]
    nonlinear_diff = float(fal(2.0, a1, d1) - fal(1.0, a1, d1))
    incremental = float(fal(1.0, a1, d1))
    return dict(
        doi=DOI,
        source_sha256=PDF_SHA,
        source_bytes=len(raw),
        source_page_sha256=PAGE_SHA,
        intake=intake,
        source_display=audit,
        qrc_coefficients=frequency_audit(),
        nonlinear_fal_increment=dict(
            difference_of_fal=nonlinear_diff, fal_of_difference=incremental
        ),
        source_eq9_c_sign="printed minus Delta C; direct subtraction plus Delta C",
        qrc_compiler_spec_sha256=model.description["spec_sha256"],
        cases=rows,
        hardware_acceptance=False,
        scientific_acceptance=False,
        limitations="Fixed speed, conditional IESO compensation ports, no actor or speed loop.",
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf", type=Path)
    p.add_argument("page", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    result = run(args.pdf, args.page)
    with args.output.open("x") as f:
        f.write(json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")
    receipt = dict(
        schema="oeal.zhang-idpcc-qrc/1",
        doi=DOI,
        source_sha256=PDF_SHA,
        source_page_sha256=PAGE_SHA,
        benchmark_sha256=sha(Path(__file__).read_bytes()),
        result_sha256=sha(args.output.read_bytes()),
        hardware_acceptance=False,
        scientific_acceptance=False,
    )
    with args.output.with_suffix(".receipt.json").open("x") as f:
        f.write(json.dumps(receipt, sort_keys=True, separators=(",", ":")) + "\n")
    print(receipt["result_sha256"])


if __name__ == "__main__":
    main()
