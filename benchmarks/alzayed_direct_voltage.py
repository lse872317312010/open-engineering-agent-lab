"""Alzayed direct-voltage source equations, MTPA and held electrical replay."""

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
from oeal.transforms import inverse_park, park

DOI = "10.3390/designs10040068"
PDF_SHA = "b6f872d929b5f36c59d951cee2d5255f1d003cdf1717a7f67cabccb027f173fd"
PAGE11 = "1d94449cec50a6afda313f143ab97fdcd8c329c98c69e8aff1014aa78d5d1e2a"
PAGE12 = "cdc80b51b5e72d038d9e31f4d1cd6fd7aa424f91de9b73d00dd2b8813e380692"
R, LD, LQ, FLUX, P, TS, BUS = 0.2, 0.0042, 0.0083, 0.108, 3, 50e-6, 350.0
MOTOR = MotorParameters(R, LD, LQ, FLUX, P, 1.0)  # mechanical inertia unknown and unused
SOURCE_TEXT = (
    "Eq5 literal coefficient term: w**2*ld*lq-r.\n"
    "Independent dimensional candidate: w**2*ld*lq-r**2.\n"
    "Eq8: vd=r*d+ld*(d-d0)/ts-lq*w*q; vq=r*q+lq*(q-q0)/ts+ld*w*d+w*flux.\n"
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def compiler(literal=False):
    h = sha(SOURCE_TEXT.encode())
    src = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI + " Eq5/8 typed review",
            source_kind="transcription",
            extractor="utf8",
            source_sha256=h,
            pages=[dict(page=1, text=SOURCE_TEXT, sha256=h)],
        )
    )

    def eq(name, unit, expr, index):
        line = SOURCE_TEXT.splitlines()[index]
        start = SOURCE_TEXT.index(line)
        return dict(
            name=name,
            unit=unit,
            expr=expr,
            anchor=dict(page=1, start=start, end=start + len(line), sha256=sha(line.encode())),
        )

    eqs = [
        eq(
            "coef",
            "V**2/A**2",
            "w**2*ld*lq-r" if literal else "w**2*ld*lq-r**2",
            0 if literal else 1,
        ),
        eq("vd", "V", "r*d+ld*(d-d0)/ts-lq*w*q", 2),
        eq("vq", "V", "r*q+lq*(q-q0)/ts+ld*w*d+w*flux", 2),
    ]
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="alzayed-direct-voltage",
            source_sha256=h,
            period_s=TS,
            assumptions=["Electrical algebra only."],
            inputs={
                "w": "1/s",
                "ld": "V*s/A",
                "lq": "V*s/A",
                "r": "V/A",
                "d": "A",
                "q": "A",
                "d0": "A",
                "q0": "A",
                "ts": "s",
                "flux": "V*s",
            },
            parameters={},
            states={},
            equations=eqs,
            outputs={e["name"]: e["name"] for e in eqs},
            updates={},
        ),
        src,
    )


def torque(d, q):
    return 1.5 * P * (FLUX + (LD - LQ) * d) * q


def mtpa_d(q):
    x = FLUX / (2 * (LQ - LD))
    return x - math.sqrt(x * x + q * q)


def current_for_torque(t):
    if not math.isfinite(t) or abs(t) > 100:
        raise ValueError("unreviewed torque")
    lo, hi = 0.0, 100.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if torque(mtpa_d(mid), mid) < abs(t):
            lo = mid
        else:
            hi = mid
    q = math.copysign((lo + hi) / 2, t) if t else 0.0
    return np.array([mtpa_d(q), q])


def voltage(i, w, previous=None):
    d, q = i
    steady = np.array([R * d - w * LQ * q, R * q + w * (LD * d + FLUX)])
    return steady if previous is None else steady + np.array([LD, LQ]) * (i - previous) / TS


def inverse(vd, vq, w, literal=False):
    k = 1 / (R * R + w * w * LD * LQ)
    return np.array(
        [
            k * (R * vd + (-1 if literal else 1) * w * LQ * vq - w * w * LQ * FLUX),
            k * (R * vq - w * LD * vd - R * w * FLUX),
        ]
    )


def expanded(v, theta, w, literal):
    k1 = 1 / (R * R + w * w * LD * LQ)
    k2 = (LD - LQ) * k1 * k1
    c, s = np.cos(theta), np.sin(theta)
    return (
        1.5
        * P
        * (
            k2 * R * w * LQ * v * v * c * c
            - k2 * R * w * LD * v * v * s * s
            + (k2 * R * R * w * FLUX - k2 * w**3 * LD * LQ * FLUX + k1 * w * LD * FLUX) * v * s
            + (k1 * R * FLUX - 2 * k2 * R * w * w * LQ * FLUX) * v * c
            + 0.5
            * (k2 * w * w * LD * LQ - k2 * (R if literal else R * R))
            * v
            * v
            * np.sin(2 * theta)
            + k2 * w**3 * R * LQ * FLUX**2
            - k1 * R * w * FLUX**2
        )
    )


def voltage_grid():
    w = math.tau * 1800 / 60 * P
    v, theta = np.meshgrid(
        np.linspace(0, BUS / math.sqrt(3), 2001), np.deg2rad(np.arange(51) * 1.8)
    )
    u = np.array([-v * np.sin(theta), v * np.cos(theta)])
    candidate = inverse(*u, w)
    literal = inverse(*u, w, True)
    ref = torque(*candidate)
    term = expanded(v, theta, w, True)
    corrected = expanded(v, theta, w, False)
    no_load = voltage(np.zeros(2), w)
    rated_current = current_for_torque(19.8)
    rated_voltage = voltage(rated_current, w)
    rated_v = float(np.linalg.norm(rated_voltage))
    rated_angle = math.atan2(-rated_voltage[0], rated_voltage[1])
    k1 = 1 / (R * R + w * w * LD * LQ)
    # Keep both source Eq7 omega readings; neither silently replaces Eq4b.
    eq7 = []
    for omega, label in ((w / P, "mechanical"), (w, "electrical")):
        q = k1 * (
            omega * LD * rated_v * math.cos(rated_angle)
            - R * rated_v * math.sin(rated_angle)
            - R * omega * FLUX
        )
        value = 0.75 * P * q * (FLUX + math.sqrt(FLUX**2 + 4 * (LD - LQ) ** 2 * q * q))
        eq7.append(dict(omega_reading=label, printed_q_scalar_a=q, printed_torque_nm=value))
    return dict(
        rated_eq4b_iq_a=float(rated_current[1]),
        rated_eq7_literal=eq7,
        grid_points=int(v.size),
        conditional_base_v=BUS / math.sqrt(3),
        literal_inverse_torque_max_error_nm=float(np.max(abs(torque(*literal) - ref))),
        literal_expansion_max_error_nm=float(np.max(abs(term - ref))),
        corrected_expansion_max_error_nm=float(np.max(abs(corrected - ref))),
        no_load_voltage_v=no_load.tolist(),
        no_load_literal_current_a=inverse(*no_load, w, True).tolist(),
        no_load_independent_current_a=inverse(*no_load, w).tolist(),
    )


def read_page(path, digest):
    from PIL import Image

    with Path(path).open("rb") as f:
        raw = f.read(8_000_001)
    if sha(raw) != digest:
        raise ValueError("exact source page rendering required")
    im = np.array(Image.open(io.BytesIO(raw)).convert("RGB"))
    if im.shape != (2105, 1489, 3):
        raise ValueError("unexpected source render shape")
    return im


def visible(im, crop, color, y0, scale):
    x1, x2, y1, y2 = crop
    z = im[y1:y2, x1:x2]
    if color == "red":
        mask = (z[:, :, 0] > 150) & (z[:, :, 1] < 100) & (z[:, :, 2] < 100)
    else:
        mask = (z[:, :, 2] > 150) & (z[:, :, 0] < 100) & (z[:, :, 1] < 100)
    y, x = np.where(mask)
    if len(np.unique(x)) < 0.5 * (x2 - x1):
        raise ValueError("source figure color aperture incomplete")
    values = (y0 - y - y1) * scale
    return dict(
        median=float(np.median(values)),
        envelope=[float(min(values)), float(max(values))],
        guarded_envelope=[float(min(values) - 3 * scale), float(max(values) + 3 * scale)],
        visible_columns=len(np.unique(x)),
    )


def source_figures(page11, page12):
    a = read_page(page11, PAGE11)
    b = read_page(page12, PAGE12)
    phase = visible(a, (551, 595, 501, 669), "red", 591, 20 / 71)
    amp = visible(a, (558, 605, 781, 949), "blue", 948, 200 / 167)
    ang = visible(a, (553, 599, 1062, 1234), "red", 1233, 80 / 153)
    rms = visible(b, (723, 845, 1160, 1220), "blue", 1260, 5 / 43.5)
    reductions = []
    for name, crop, y0, scale, reported in (
        ("startup", (476, 742, 1354, 1547), 1536, 5 / 61, 64),
        ("load", (827, 1094, 1354, 1547), 1536, 5 / 57.5, 34),
        ("unload", (476, 742, 1632, 1827), 1810, 5 / 81, 11),
        ("stop", (827, 1094, 1632, 1827), 1820, 5 / 37.8, 96),
    ):
        baseline = visible(b, crop, "red", y0, scale)
        dynamic = visible(b, crop, "blue", y0, scale)
        reduction = (1 - dynamic["envelope"][1] / baseline["envelope"][1]) * 100
        lo = (1 - dynamic["guarded_envelope"][1] / (baseline["envelope"][1] - 3 * scale)) * 100
        hi = (
            1 - max(0, dynamic["envelope"][1] - 3 * scale) / baseline["guarded_envelope"][1]
        ) * 100
        reductions.append(
            dict(
                name=name,
                reported_pct=reported,
                baseline=baseline,
                dynamic=dynamic,
                reduction_pct=reduction,
                guarded_reduction_pct=[lo, hi],
            )
        )
    peak_bound = max(abs(v) for v in phase["guarded_envelope"])
    rms_peak = rms["guarded_envelope"][1] * math.sqrt(2)

    def max_torque(peak):
        delta = LQ - LD
        id_ = (FLUX - math.sqrt(FLUX**2 + 8 * delta**2 * peak**2)) / (4 * delta)
        return torque(id_, math.sqrt(peak**2 - id_**2))

    return dict(
        phase_peak_display=phase,
        voltage_amplitude_display=amp,
        voltage_angle_display=ang,
        rms_display=rms,
        transient_peak_reductions=reductions,
        phase_peak_bound_a=peak_bound,
        rms_derived_peak_bound_a=rms_peak,
        phase_peak_torque_upper_nm=max_torque(peak_bound),
        rms_peak_torque_upper_nm=max_torque(rms_peak),
        required_load_peak_a=float(np.linalg.norm(current_for_torque(19.8))),
        required_load_rms_a=float(np.linalg.norm(current_for_torque(19.8)) / math.sqrt(2)),
    )


def native(speed, tq, hold, angle_mode, model):
    from scipy.linalg import expm

    w = math.tau * speed / 60 * P
    reference = current_for_torque(tq)
    # Deliberate d-current perturbation; fixed speed, no speed-error PI or load integration.
    i = reference + np.array([2.0, 0.0])
    independent = i.copy()
    applied = voltage(reference, w)
    aug = np.zeros((5, 5))
    aug[:2, :2] = [[-R / LD, w * LQ / LD], [-w * LD / LQ, -R / LQ]]
    aug[:2, 2:4] = np.diag([1 / LD, 1 / LQ])
    aug[1, 4] = -w * FLUX / LQ
    aug[2, 3] = w
    aug[3, 2] = -w
    exact = expm(aug * TS)
    parity = 0.0
    comp = 0.0
    clips = 0
    traces = []
    stat = np.zeros(2)
    ticks = 2000
    prev_u = applied.copy()
    for k in range(ticks):
        t = k * TS
        target_q = i[1] + TS / LQ * (prev_u[1] - R * i[1] - w * LD * i[0] - w * FLUX)
        target = np.array([mtpa_d(i[1]), target_q])
        requested = voltage(target, w, i)
        if k % 100 == 0:
            out = model.step(
                dict(
                    w=w,
                    ld=LD,
                    lq=LQ,
                    r=R,
                    d=float(target[0]),
                    q=float(target[1]),
                    d0=float(i[0]),
                    q0=float(i[1]),
                    ts=TS,
                    flux=FLUX,
                ),
                {},
            )["outputs"]
            comp = max(comp, float(np.max(abs(requested - [out["vd"], out["vq"]]))))
        magnitude = float(np.linalg.norm(requested))
        if angle_mode == "atan":
            angle = (
                -math.atan(requested[0] / requested[1])
                if requested[1] != 0
                else math.copysign(math.pi / 2, -requested[0])
            )
        else:
            angle = math.atan2(-requested[0], requested[1])
        candidate = np.array([-math.sin(angle), math.cos(angle)]) * magnitude
        # 20kHz sample and 4kHz switching; hold5 is a declared alternate actuation.
        if k % hold == 0:
            if magnitude > BUS / math.sqrt(3):
                candidate *= BUS / math.sqrt(3) / magnitude
                clips += 1
            stat = np.array(inverse_park(*candidate, w * t))
        start = np.array(park(*stat, w * t))
        independent = (exact @ np.r_[independent, start, 1.0])[:2]
        prev_u = start
        i = advance_electrical(SimpleNamespace(w=w, h=TS), MOTOR, i, t, *stat, 2)
        parity = max(parity, float(np.max(abs(i - independent))))
        if not np.all(np.isfinite(i)) or np.linalg.norm(i) > 100:
            return dict(
                speed_rpm=speed,
                initial_torque_nm=tq,
                hold_ticks=hold,
                angle=angle_mode,
                status="current_guard",
                ticks=k + 1,
                clips=clips,
                terminal=i.tolist(),
                independent_error_a=parity,
                compiler_error_v=comp,
            )
        if k % 20 == 19:
            traces.append([(k + 1) * TS, *i.tolist()])
    return dict(
        speed_rpm=speed,
        initial_torque_nm=tq,
        hold_ticks=hold,
        angle=angle_mode,
        status="complete",
        ticks=ticks,
        clips=clips,
        terminal=i.tolist(),
        terminal_torque_nm=torque(*i),
        terminal_mtpa_error_a=abs(i[0] - mtpa_d(i[1])),
        independent_error_a=parity,
        compiler_error_v=comp,
        trace=traces,
    )


def run(pdf, page11, page12):
    with Path(pdf).open("rb") as f:
        raw = f.read(20 * 1024**2 + 1)
    if sha(raw) != PDF_SHA:
        raise ValueError("exact original PDF required")
    extract = subprocess.run(
        ["pdftotext", "-enc", "UTF-8", "-", "-"],
        input=raw,
        check=True,
        capture_output=True,
        timeout=60,
    )
    if extract.stderr or sha(extract.stdout) != (
        "673ce1d9d870c345953cff6130144c6a2e56a91767c0bcba0517f5ee9d1e68f0"
    ):
        raise ValueError("reviewed raw extraction identity mismatch")
    pages = extract.stdout.decode().split("\f")[:-1]
    controls = [
        [i + 1, j, ord(c)]
        for i, page in enumerate(pages)
        for j, c in enumerate(page)
        if ord(c) < 32 and c not in "\r\n\t"
    ]
    try:
        ingest_source(pdf, citation=DOI + " publisher PDF")
    except ValueError as e:
        intake = dict(status="rejected", reason=str(e))
    else:
        raise ValueError("strict source intake semantics changed")
    if len(pages) != 19 or len(controls) != 12 or "invalid page text" not in intake["reason"]:
        raise ValueError("source extraction glyph inventory mismatch")
    intake.update(
        raw_extract_sha256=sha(extract.stdout),
        raw_extract_bytes=len(extract.stdout),
        page_control_glyph_locations=controls,
        typed_transcription_sha256=sha(SOURCE_TEXT.encode()),
    )
    try:
        compiler(True)
    except ValueError as e:
        literal = str(e)
    else:
        raise ValueError("Eq5 literal resistance dimensional mismatch unexpectedly accepted")
    model = compiler()
    grid = voltage_grid()
    figures = source_figures(page11, page12)
    cases = [
        native(speed, tq, hold, mode, model)
        for speed, tq in ((1800.0, 19.8), (500.0, 10.0), (10.0, 10.0), (-500.0, -10.0))
        for hold in (1, 5)
        for mode in ("atan", "atan2")
    ]
    metrics = []
    for name, iae, is_, idc in (
        ("cs_ddvc", 574.7, 450.0, 66.3),
        ("cs_sddvc", 622.3, 452.0, 67.6),
        ("dvc", 734.3, 457.0, 72.4),
        ("foc", 668.2, 455.0, 69.5),
    ):
        metrics.append(
            dict(
                method=name,
                source_iae_rpm_s=iae,
                source_is_as=is_,
                source_idc_as=idc,
                reciprocal_iae_ratio_pct=734.3 / iae * 100,
                iae_reduction_pct=(1 - iae / 734.3) * 100,
            )
        )
    return dict(
        doi=DOI,
        source_sha256=PDF_SHA,
        source_bytes=len(raw),
        source_pages=[PAGE11, PAGE12],
        intake=intake,
        literal_eq5_compiler_rejection=literal,
        candidate_spec_sha256=model.description["spec_sha256"],
        grid=grid,
        source_figures=figures,
        source_table2=metrics,
        cases=cases,
        hardware_acceptance=False,
        scientific_acceptance=False,
        limitations=(
            "No author inertia, speed-loop state, exact PWM update timing or normalization."
        ),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf", type=Path)
    p.add_argument("page11", type=Path)
    p.add_argument("page12", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    result = run(args.pdf, args.page11, args.page12)
    with args.output.open("x") as f:
        f.write(json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")
    receipt = dict(
        schema="oeal.alzayed-direct-voltage/1",
        doi=DOI,
        source_sha256=PDF_SHA,
        source_page_sha256=[PAGE11, PAGE12],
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
