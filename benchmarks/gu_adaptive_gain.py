"""Gu et al. source-scoped current-increment gain identification."""

import argparse
import hashlib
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
from oeal.transforms import inverse_park, park

DOI = "10.3390/wevj17030145"
PDF_SHA = "37628f691b3573ad58e48a4de3340b75bacc5ad7fb9cf6592867d7771203358c"
PAGE_SHA = "495b7d4c906ea0ae15e262916a09789b56942ee8cf4a51ded6a79752109dd1e6"
R, L, FLUX, P, BUS, TS = 0.559, 0.00435, 0.2748, 4, 300.0, 40e-6
W = math.tau * 600 / 60 * P
TRUE = 1 / L
IQ = 12 / (1.5 * P * FLUX)
MOTOR = MotorParameters(R, L, L, FLUX, P, 1.0)  # mechanical state not replayed
SOURCE_TEXT = (
    "Eq18 printed: dx=alpha*u+f, with dx=xk-xprevious.\n"
    "Eq21 candidate with slope-normalized difference: "
    "gain=(ddx/ts+k*sgn*previous)/(du+k*sgn).\n"
    "Eq24 zero voltage difference holds previous gain.\n"
)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def compiled(literal=False):
    text = SOURCE_TEXT
    h = sha(text.encode())
    source = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI + " p7 typed Eq18/21/24",
            source_kind="transcription",
            extractor="utf8",
            source_sha256=h,
            pages=[dict(page=1, text=text, sha256=h)],
        )
    )
    line = text.splitlines()[0 if literal else 1]
    start = text.index(line)
    anchor = dict(page=1, start=start, end=start + len(line), sha256=sha(line.encode()))
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="gu-gain",
            source_sha256=h,
            period_s=TS,
            assumptions=["Only algebra; zero guard external."],
            inputs={"ddx": "A", "ts": "s", "k": "V", "sgn": "1", "previous": "A/V/s", "du": "V"},
            parameters={},
            states={},
            equations=[
                dict(
                    name="gain",
                    unit="A/V/s",
                    anchor=anchor,
                    expr=(
                        "(ddx+k*sgn*previous)/(du+k*sgn)"
                        if literal
                        else "(ddx/ts+k*sgn*previous)/(du+k*sgn)"
                    ),
                )
            ],
            outputs={"gain": "gain"},
            updates={},
        ),
        source,
    )


def update(previous, ddx, du, k, branch):
    if branch not in ("normalized", "literal", "double_weighted"):
        raise ValueError("unknown estimator branch")
    if not all(math.isfinite(v) for v in (previous, ddx, du, k)) or k <= 0:
        raise ValueError("nonfinite or invalid gain argument")
    if du == 0:
        return previous
    sign = math.copysign(1.0, du)
    value = (ddx / (1.0 if branch == "literal" else TS) + k * sign * previous) / (du + k * sign)
    if branch == "double_weighted":
        gamma = k / (abs(du) + k)
        value = (1 - gamma) * value + gamma * previous
    return value


def figure(page):
    from PIL import Image

    with Path(page).open("rb") as f:
        raw = f.read(8_000_001)
    if sha(raw) != PAGE_SHA:
        raise ValueError("exact reviewed 150dpi page13 rendering required")
    import io

    im = np.array(Image.open(io.BytesIO(raw)).convert("RGB"))
    if im.shape != (1754, 1241, 3):
        raise ValueError("page shape mismatch")
    # Last 0.4s of Fig10 and last ~0.8 division of each Fig11 panel, labels excluded.
    result = []
    for name, x1, x2, y1, y2, y0, scale in (
        ("fig10", 755, 949, 292, 322, 348, 50 / 71.5),
        ("fig11a", 410, 478, 971, 987, 1015, 200 / 32.7),
        ("fig11b", 750, 812, 971, 987, 1015, 200 / 32.7),
        ("fig11c", 1085, 1148, 971, 987, 1015, 200 / 32.7),
    ):
        crop = im[y1:y2, x1:x2]
        for color, mask in (
            ("red", (crop[:, :, 0] > 150) & (crop[:, :, 1] < 100) & (crop[:, :, 2] < 100)),
            ("blue", (crop[:, :, 2] > 140) & (crop[:, :, 0] < 100) & (crop[:, :, 1] < 100)),
        ):
            y, x = np.where(mask)
            base = 200.0 if name == "fig10" else 0.0
            # Blue trace largely covered in Fig11; do not assign median to hidden trace.
            available = len(np.unique(x)) >= 0.5 * (x2 - x1)
            values = base + (y0 - y - y1) * scale
            result.append(
                dict(
                    figure=name,
                    color=color,
                    visible_pixels=len(y),
                    visible_columns=len(np.unique(x)),
                    columns=x2 - x1,
                    visible=bool(available),
                    median=float(np.median(values)) if available else None,
                    envelope_with_two_pixel_guard=[
                        float(min(values) - 2 * scale),
                        float(max(values) + 2 * scale),
                    ]
                    if available
                    else None,
                    pixel_guard_gain=2 * scale,
                )
            )
    return result


def input_sequence(mode, n=2000):
    """Declared engineering stimulus, not author voltage data."""
    base = np.array([-W * L * IQ, R * IQ + W * FLUX])
    out = []
    for k in range(n):
        # Four-cycle balanced d/q perturbations; periodic zero differences explicit.
        d = (1.0, 1.0, -1.0, -1.0, 0.0, 0.0, 1.0, -1.0)[k % 8]
        q = (0.0, 1.0, 1.0, -1.0, -1.0, 0.0, 0.0, 0.0)[k % 8]
        if mode == "unexcited_q":
            q = 0.0
        amplitude = 1.0 if mode == "small" else 20.0
        out.append(base + amplitude * np.array([d, q]))
    return np.array(out)


def simulate(mode):
    from scipy.linalg import expm

    voltages = input_sequence(mode)
    a = np.array([[-R / L, W], [-W, -R / L]])
    augmented = np.zeros((5, 5))
    augmented[:2, :2] = a
    augmented[:2, 2:4] = np.eye(2) / L
    augmented[1, 4] = -W * FLUX / L
    augmented[2, 3] = W
    augmented[3, 2] = -W
    exact = expm(augmented * TS)
    native = np.array([0.0, IQ])
    reference = native.copy()
    current = [native.copy()]
    u_start = []
    discrepancy = 0.0
    for n, v in enumerate(voltages):
        t = n * TS
        stationary = np.array(inverse_park(*v, W * (t + TS / 2)))
        if np.linalg.norm(stationary) > BUS / math.sqrt(3):
            raise ValueError("declared voltage outside linear bus")
        start = np.array(park(*stationary, W * t))
        u_start.append(start)
        native = advance_electrical(SimpleNamespace(w=W, h=TS), MOTOR, native, t, *stationary, 4)
        reference = (exact @ np.r_[reference, start, 1.0])[:2]
        discrepancy = max(discrepancy, float(np.max(abs(native - reference))))
        current.append(native.copy())
    return np.array(current), voltages, np.array(u_start), discrepancy


def estimate(mode, current, voltages, initial, k, branch, epoch, model):
    result = np.full(2, initial, dtype=float)
    trace = []
    zero = 0
    error = 0.0
    negatives = 0
    slopes = np.diff(current, axis=0)
    for j in range(1, len(voltages)):
        diff = voltages[j] - voltages[j - 1]
        ddx = slopes[j] - slopes[j - 1]
        for axis in (0, 1):
            prev = result[axis]
            du = float(diff[axis])
            dx = float(ddx[axis])
            value = update(prev, dx, du, k, branch)
            if du == 0.0:
                zero += 1
            elif branch == "normalized":
                u = model.step(
                    dict(
                        previous=float(prev), ddx=dx, du=du, k=k, ts=TS, sgn=math.copysign(1.0, du)
                    ),
                    {},
                )["outputs"]["gain"]
                error = max(error, abs(value - u))
            if value < 0.0:
                negatives += 1
            result[axis] = value
        if j % 100 == 0 or j == len(voltages) - 1:
            trace.append([(j + 1) * TS, *result.tolist()])
    return dict(
        mode=mode,
        initial=initial,
        k_v=k,
        branch=branch,
        voltage_epoch=epoch,
        epochs=len(voltages) - 1,
        zero_axis_updates=zero,
        negative_axis_updates=negatives,
        compiler_max_error=error,
        terminal=result.tolist(),
        trace=trace,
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
        "9a66932696c69d4b8df0fdfa7d9aac8a233fdf9b33738963b6b8c70f5edbb23d"
    ):
        raise ValueError("reviewed source extraction identity mismatch")
    pages = extracted.stdout.decode().split("\f")[:-1]
    controls = [
        [i + 1, j, ord(c)]
        for i, page in enumerate(pages)
        for j, c in enumerate(page)
        if ord(c) < 32 and c not in "\r\n\t"
    ]
    if len(pages) != 20 or len(controls) != 10:
        raise ValueError("source extraction control inventory mismatch")
    try:
        source = ingest_source(pdf, citation=DOI + " publisher PDF")
        intake = dict(status="accepted", pages=len(source["pages"]))
    except ValueError as e:
        intake = dict(status="rejected", reason=str(e))
    if intake != {
        "status": "rejected",
        "reason": "empty or invalid page text; no OCR or guess fallback",
    }:
        raise ValueError("reviewed strict source intake semantics changed")
    intake.update(
        raw_extract_sha256=sha(extracted.stdout),
        raw_extract_bytes=len(extracted.stdout),
        page_control_glyph_locations=controls,
        typed_transcription_sha256=sha(SOURCE_TEXT.encode()),
    )
    display = figure(page)
    try:
        compiled(True)
    except ValueError as e:
        literal_rejection = str(e)
    else:
        raise ValueError("literal missing time dimension unexpectedly admitted")
    model = compiled()
    cases = []
    parity = {}
    for mode in ("small", "large", "unexcited_q"):
        current, mid, start, parity[mode] = simulate(mode)
        for epoch, u in (("midpoint_command", mid), ("start_frame", start)):
            for initial in (10.0, 100.0, 1000.0):
                for k in (1.0, 10.0, 100.0):
                    for branch in ("normalized", "literal", "double_weighted"):
                        cases.append(estimate(mode, current, u, initial, k, branch, epoch, model))
    return dict(
        doi=DOI,
        source_sha256=PDF_SHA,
        source_bytes=len(raw),
        source_page_sha256=PAGE_SHA,
        source_figures=display,
        intake=intake,
        literal_compiler_rejection=literal_rejection,
        source_eq16_duplicate_beta1=True,
        source_eq24_zero_hold=True,
        candidate_spec_sha256=model.description["spec_sha256"],
        true_gain=TRUE,
        literal_unregularized_limit=TS * TRUE,
        source_iq_at_12nm_a=IQ,
        native_intervals=6000,
        native_parity_a=parity,
        cases=cases,
        hardware_acceptance=False,
        scientific_acceptance=False,
        limitations="K1 and original excitation unknown; no author MPC/LESO trace replay.",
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
        schema="oeal.gu-adaptive-gain/1",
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
