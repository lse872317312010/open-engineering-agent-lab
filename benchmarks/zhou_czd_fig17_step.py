"""Zhou 2021 Fig17 conditional dynamic current-polarity diagnostic."""

from __future__ import annotations

import argparse
import cmath
import hashlib
import json
import math
import os
import secrets
import stat
import subprocess
from pathlib import Path

from benchmarks import frontier_zhou_dp_czd as prior
from benchmarks.qu_source_feedforward import _same_parent, output_directory
from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.paper_source import ingest_source

ROOT = Path(__file__).resolve().parents[1]
PINS = prior.CORE_PINS | {
    "benchmarks/frontier_zhou_dp_czd.py": "82b718d429fde899e720d8da93fc19bf76e6f5b47dadc53fbbac7b91e17e2c3d",  # noqa: E501
    "benchmarks/qu_source_feedforward.py": "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f",  # noqa: E501
}
PDF_SHA = prior.PDF_SHA
TEXT_SHA = "1a031abc980e17bfa1e9819c4dfcc47b022032480d34c42d8119e279229f8c10"
IMAGES = (
    (163, 934, 413, 21, 322, "48328c12be9372c71f6db3d4e61d0afc36ac5be18383295e0bb9db70c2bfbcf7"),
    (164, 934, 413, 21, 322, "37449ac591a832f3f4606466234be51a4ca334af2c5a6201a69d31844c58f72f"),
    (165, 933, 413, 18, 319, "66126890ffec28b2c0728a64c714aa65b7580e4d5341fa2faf1b6f94ac90c687"),
    (166, 933, 413, 21, 322, "6d8e7fb2bf1a25b6d4719ba71da66e92cec213248a52b4c3993903d37827e8ec"),
)
W = 200 * math.tau / 60 * prior.P
T = 1 / 12000
N = 900
LABELS = ("FOC_DM", "FOC_DP", "predictive_DM", "predictive_DP")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def check_source(pdf):
    p = Path(pdf).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != prior.PDF_BYTES:
        raise ValueError("exact unlinked source required")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA:
        raise ValueError("source SHA mismatch")
    prior.verify_core()
    for name, digest in PINS.items():
        f = ROOT / name
        if f.resolve() != f or sha(f.read_bytes()) != digest:
            raise ValueError("reviewed dependency differs: " + name)
    for fn, name in (
        (prior.model, "benchmarks/frontier_zhou_dp_czd.py"),
        (output_directory.__wrapped__, "benchmarks/qu_source_feedforward.py"),
    ):
        if Path(fn.__code__.co_filename).resolve() != ROOT / name:
            raise ValueError("reviewed dependency import differs")
    manifest = ingest_source(p, citation=prior.DOI)
    if manifest["source_sha256"] != PDF_SHA or len(manifest["pages"]) != 22:
        raise ValueError("source manifest mismatch")
    rawtext = subprocess.run(
        ["pdftotext", "-f", "15", "-l", "16", "-layout", "-", "-"],
        input=raw,
        capture_output=True,
        check=True,
        timeout=20,
    ).stdout
    if sha(rawtext) != TEXT_SHA or not all(
        t in rawtext.decode()
        for t in ("200 r/min", "1.2 A to 2.9 A", "0.30 A to 0.95 A", "0.21 A to 0.09 A")
    ):
        raise ValueError("Fig17 text mismatch")
    return manifest


def visible_bounds(arr, top, bottom):
    """Numeric aggregate original ink only; no source waveform reconstruction."""
    import numpy as np

    z = arr.astype(int)
    values = []
    for label, (lo, hi) in zip(("early", "late"), ((120, 245), (750, 865)), strict=True):
        result = {}
        for signal, k in (("id_red", 0), ("iq_blue", 2)):
            all_low = []
            all_high = []
            spans = []
            for limit in (45, 70):
                mask = z[:, :, k] - z[:, :, [i for i in (0, 1, 2) if i != k]].max(2) > limit
                yy, xx = np.where(mask[30:310, lo:hi])
                if len(np.unique(xx)) != hi - lo:
                    raise ValueError("unsupported source ink column")
                ylo, yhi = int(yy.min() + 30), int(yy.max() + 30)
                all_low.extend(
                    -1 + 5 * (b - (yhi + 2)) / (b - a)
                    for a in (top - 1, top + 1)
                    for b in (bottom - 1, bottom + 1)
                )
                all_high.extend(
                    -1 + 5 * (b - (ylo - 2)) / (b - a)
                    for a in (top - 1, top + 1)
                    for b in (bottom - 1, bottom + 1)
                )
                spans.extend(
                    [
                        5 * max(0, yhi - ylo - 4) / (bottom - top + 2),
                        5 * (yhi - ylo + 4) / (bottom - top - 2),
                    ]
                )
            result[signal] = dict(
                visible_a=[min(all_low), max(all_high)],
                span_a=[min(spans), max(spans)],
                supported_columns=hi - lo,
            )
        values.append(dict(window=label, columns_half_open=[lo, hi], signals=result))
    return values


def display(pdf):
    import fitz
    import numpy as np

    rows = []
    with fitz.open(pdf) as doc:
        if tuple(x[0] for x in doc[15].get_images()[:4]) != tuple(x[0] for x in IMAGES):
            raise ValueError("Fig17 panels differ")
        for label, (xref, width, height, top, bottom, digest) in zip(LABELS, IMAGES, strict=True):
            img = fitz.Pixmap(doc, xref)
            if (img.width, img.height, img.n, sha(img.samples)) != (width, height, 3, digest):
                raise ValueError("Fig17 exact decoded image differs")
            ar = np.frombuffer(img.samples, dtype=np.uint8).reshape(height, width, 3)
            dark = ar.max(2) < 160
            if min(int(dark[top].sum()), int(dark[bottom].sum())) < 800:
                raise ValueError("source grid calibration differs")
            rows.append(
                dict(
                    label=label,
                    xref=xref,
                    image_sha256=digest,
                    windows=visible_bounds(ar, top, bottom),
                )
            )
    return rows


def coherent(samples, cycles):
    """Exact native sample aperture, direct FFT against independent projection."""
    import numpy as np

    x = np.asarray(samples, dtype=float)
    if x.ndim != 1 or len(x) != N * cycles or cycles < 1 or not np.isfinite(x).all():
        raise ValueError("exact integer-cycle native aperture required")
    fft = np.fft.rfft(x)
    a = [2 * abs(fft[h * cycles]) / len(x) for h in range(1, 21)]
    phase = math.tau * np.arange(len(x)) / N
    reference = [
        2 * abs(np.dot(x, np.cos(h * phase)) - 1j * np.dot(x, np.sin(h * phase))) / len(x)
        for h in range(1, 21)
    ]
    if a[0] <= 1e-9:
        raise ValueError("fundamental too small for THD")
    return dict(
        samples=len(x),
        cycles=cycles,
        fundamental_peak_a=a[0],
        h5_percent=100 * a[4] / a[0],
        h7_percent=100 * a[6] / a[0],
        thd_2_20_percent=100 * math.sqrt(sum(v * v for v in a[1:])) / a[0],
        projection_max_a=max(abs(u - v) for u, v in zip(a, reference, strict=True)),
    )


def summary(series, target, cycles):
    import numpy as np

    a = np.asarray(series, dtype=float)
    z = a[:, 0] + 1j * a[:, 1]
    if len(z) != cycles * N:
        raise ValueError("wrong plateau aperture")
    phase = math.tau * np.arange(len(z)) / N
    return dict(
        samples=len(z),
        id_mean_a=float(z.real.mean()),
        iq_mean_a=float(z.imag.mean()),
        id_peak_to_peak_a=float(np.ptp(z.real)),
        iq_peak_to_peak_a=float(np.ptp(z.imag)),
        dq_tracking_rms_a=float(np.sqrt(np.mean(abs(z - 1j * target) ** 2))),
        id_h6_peak_a=float(2 * abs(np.dot(z.real, np.exp(-6j * phase))) / len(z)),
        iq_h6_peak_a=float(2 * abs(np.dot(z.imag, np.exp(-6j * phase))) / len(z)),
        phase_a=coherent(a[:, 2], cycles),
    )


def native(m, *, period=T, cycles=6):
    if period != T or cycles not in (5, 6):
        raise ValueError("declared exact reciprocal clock and full windows required")
    R, L, PSI = prior.R, prior.L, prior.PSI
    mot = MotorParameters(R, L, L, PSI, prior.P, 0.01)
    lam = -R / L - 1j * W
    ex = cmath.exp(lam * period)
    vdead = prior.ev(m, ts=period, w=W)["vdead"]
    options = (
        ("DM_issued", 0.1, 0.08),
        ("DP_issued", 0.1, 0.08),
        ("DP_actual_oracle", 0.1, 0.08),
        ("DP_stale_angle", 0.1, 0.08),
        ("DP_issued", 0.05, 0.08),
        ("DP_issued", 0.2, 0.08),
        ("DM_issued", 0.1, 0.0),
        ("DP_issued", 0.1, 0.0),
    )
    result = []
    for branch, threshold, noise in options:
        i = 1.2j
        command = R * i + 1j * W * (L * i + PSI)
        selected = None
        comp = 0j
        held = []
        wrong = [0, 0, 0]
        residual = [0.0, 0.0, 0.0]
        counts = [0, 0, 0]
        maxerr = maxpred = maxvolt = peak = 0.0
        clip = physical_over_circle = rated_excess = 0
        transition_peak = 0.0
        for k in range(cycles * N):
            theta = W * period * k
            # Conditional current reference, source gives measured response only.
            target = 1.2 if k < 2 * N else 2.9
            region = (
                0
                if N <= k < 2 * N
                else 1
                if 2 * N <= k < 3 * N
                else 2
                if k >= (cycles - 2) * N
                else None
            )
            pa = prior.phase(i, theta)
            true = tuple(prior.source_sign(v) for v in pa)
            physical = prior.dcoef(theta, true) * vdead
            applied = command + physical
            physical_over_circle += abs(applied) > prior.VDC / math.sqrt(3)
            if selected is not None and region is not None:
                wrong[region] += sum(a != b for a, b in zip(true, selected, strict=True))
                residual[region] += abs(physical - comp) ** 2
                counts[region] += 1
            held.append((i.real, i.imag, pa[0]))
            if 2 * N <= k < 3 * N:
                transition_peak = max(transition_peak, abs(i - 2.9j))
            # Previous issued command is physically held in current interval.
            used = applied if branch == "DP_actual_oracle" else command
            q = prior.ev(
                m,
                ts=period,
                w=W,
                idc=i.real,
                iq=i.imag,
                rd=0.0,
                rq=target,
                ud=used.real,
                uq=used.imag,
            )
            pred = complex(q["idpred"], q["iqpred"])
            desired = complex(q["vdp"], q["vqp"])
            independent = i + period * (used - R * i - 1j * W * (L * i + PSI)) / L
            expected = (
                R * independent
                + L * (1j * target - independent) / period
                + 1j * W * (L * independent + PSI)
            )
            maxpred = max(maxpred, abs(pred - independent))
            maxvolt = max(maxvolt, abs(desired - expected))
            measured = tuple(
                v + noise * (-1) ** (k + j) if abs(v) < 0.1 else v for j, v in enumerate(pa)
            )
            future = theta + W * period
            predicted = prior.phase(pred, theta if branch == "DP_stale_angle" else future)
            selected = (
                tuple(prior.source_sign(v) for v in measured)
                if branch == "DM_issued"
                else prior.choose(measured, predicted, threshold)
            )
            comp = prior.dcoef(future, selected) * vdead
            command = desired - comp
            if abs(command) > prior.VDC / math.sqrt(3):
                clip += 1
                command *= prior.VDC / math.sqrt(3) / abs(command)
            exact = ex * i + (applied - 1j * W * PSI) / L * (ex - 1) / lam

            def slope(z, applied=applied):
                d = state_derivative(
                    PMSMState(z.real, z.imag, W / prior.P, 0.0),
                    PMSMInput(applied.real, applied.imag, 0.0),
                    mot,
                )
                return complex(d.id_a, d.iq_a)

            h = period / 8
            for _ in range(8):
                a = slope(i)
                b = slope(i + h * a / 2)
                c = slope(i + h * b / 2)
                d = slope(i + h * c)
                i += h * (a + 2 * b + 2 * c + d) / 6
            maxerr = max(maxerr, abs(i - exact))
            rated_excess += abs(i) > 3.0
            peak = max(peak, abs(i))
            if not math.isfinite(peak) or peak > 10:
                raise ValueError("conditional 10 A guard exceeded")
        result.append(
            dict(
                branch=branch,
                threshold_a=threshold,
                sign_noise_a=noise,
                holds=len(held),
                voltage_caps=clip,
                applied_over_linear_circle=physical_over_circle,
                conditional_rated_3a_peak_excess=rated_excess,
                peak_current_a=peak,
                transition_first_cycle_error_peak_a=transition_peak,
                early=summary(held[N : 2 * N], 1.2, 1),
                late=summary(held[-2 * N :], 2.9, 2),
                wrong_signs_by_region=wrong,
                region_residual_rms_v=[
                    math.sqrt(x / n) for x, n in zip(residual, counts, strict=True)
                ],
                region_counts=counts,
                native_reference_max_a=maxerr,
                compiler_predictor_max_a=maxpred,
                compiler_voltage_max_v=maxvolt,
            )
        )
    return dict(
        rows=result,
        holds=sum(r["holds"] for r in result),
        substeps=8 * sum(r["holds"] for r in result),
        vdead_conditional_v=vdead,
        sample_clock_s=period,
        source_table_rounded_s=prior.TS,
        source_compiler_period_metadata_s=prior.TS,
        conditional_clock_overrides_algebra_ts_input_only=True,
        region_labels=["early_second_cycle", "transition_first_cycle", "late_final_two_cycles"],
        conditional_current_rating_convention="3A peak sensitivity; source convention unknown",
        cycle_holds=N,
        conditional_step_s=2 * N * period,
        source_step_time_known=False,
        source_angular_speed_actual_trajectory=False,
    )


def run(pdf):
    manifest = check_source(pdf)
    return dict(
        doi=prior.DOI,
        source_sha256=PDF_SHA,
        source_text_sha256=TEXT_SHA,
        runner_sha256=sha(Path(__file__).read_bytes()),
        dependency_sha256=PINS,
        source_fig17=dict(
            rpm=200,
            q_response_a=[1.2, 2.9],
            printed_ripple_a=[[0.30, 0.95], [0.21, 0.09]],
            printed_decrease_wording=True,
            original_metric_definition_known=False,
            original_switching_hz=12000,
            current_sampling_epoch_known=False,
            display=display(pdf),
        ),
        native=native(prior.model(manifest)),
        source_raw_rows=0,
        source_full_controller=False,
        source_original_numerical_acceptance=False,
        independent_hardware_acceptance=False,
        scope="Conditional held-dq current-reference step, not measured source q response, "
        "outer loop or load torque. Fixed speed oracle, sampled polarity held over applied "
        "dq voltage interval, constant datasheet disturbance, no actual adaptive LMS, "
        "gain, ADC/PWM, FOC, or hardware equivalence. Native THD2:20 only.",
    )


def publish(pdf, output, *, verify_only=False):
    src = Path(pdf).absolute()
    if src.resolve() != src or not src.is_file():
        raise ValueError("canonical source required")
    with output_directory(output) as (dst, fd):
        if dst.is_relative_to(src.parent):
            raise ValueError("separate output required")
        try:
            st = os.stat(dst.name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            st = None
        if verify_only:
            if st is None or not stat.S_ISREG(st.st_mode) or st.st_size > 1048576:
                raise ValueError("bounded existing result required")
        elif st is not None:
            raise FileExistsError("output already exists")
        raw = (json.dumps(run(src), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        _same_parent(dst, fd)
        if verify_only:
            rfd = os.open(dst.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(rfd, "rb") as f:
                actual = os.fstat(f.fileno())
                if (
                    not stat.S_ISREG(actual.st_mode)
                    or (actual.st_dev, actual.st_ino) != (st.st_dev, st.st_ino)
                    or f.read(len(raw) + 1) != raw
                ):
                    raise ValueError("exact replay differs")
            _same_parent(dst, fd)
            return
        name = ".zhou-czd-fig17-" + secrets.token_hex(16)
        stage = os.open(
            name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd
        )
        try:
            with os.fdopen(stage, "wb") as f:
                if f.write(raw) != len(raw):
                    raise OSError("short staged write")
                f.flush()
                os.fsync(f.fileno())
            _same_parent(dst, fd)
            os.link(name, dst.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(name, dir_fd=fd)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.pdf, a.output, verify_only=a.verify_only)


if __name__ == "__main__":
    main()
