"""Skarolek 2022 GaN pulse omission source-data and conditional voltage witness."""

import argparse
import cmath
import hashlib
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks.reproduce_hu_fscd import advance_electrical
from oeal.foc import average_svpwm
from oeal.models import MotorParameters
from oeal.paper_source import ingest_source
from oeal.transforms import clarke, inverse_clarke

DOI = "10.3390/electronics11091503"
PDF = "4225e6c0749dc93a62222ec62888761906e0b438d13cbc913db7d48c60eba59b"
PAGES = {
    4: "a9ae67e757b89dbcaee263fd3f7d352c99a1ff5ca6b13a50bb58c674dbe33211",
    5: "b407497a8fdf986986de463886a88b1540567f9fe45ae0eebd2d14c583164734",
    6: "c4e179b178f42be235cba77bf5bb53ea30368d78bfa477562ff9d30967af87bd",
    9: "0cc6b6f4db3f0f07b78b6fe12a6091477a8c42be40893a3953f2b18deb30043c",
    12: "ec8795a5c4a9656bd7ec629e4112cba25fbee89697bedd1d326d5968a3a37184",
}
PPM = "033d0ca44889de69a2527e29db41b451f2630630049f95f2830a318a34d5cef8"
R, LD, LQ, P = 1.63, 0.0103, 0.0109, 2
PWM, CTRL, LUT, BUS = 10e-6, 40e-6, 0.1, 100.0
W = P * 2000 * math.tau / 60
ANGLE = math.pi / 12
BASE = BUS / math.sqrt(3)
TABLE = [
    (1500, 200, 0.4020, 0.3990, 0.75, 4),
    (1500, 100, 0.5051, 0.5030, 0.42, 4),
    (1500, 50, 0.7162, 0.7120, 0.59, 4),
    (1500, 33, 0.9225, 0.9170, 0.60, 4),
    (2000, 200, 0.5730, 0.5570, 2.87, 4),
    (2000, 100, 0.7470, 0.7280, 2.61, 4),
    (2000, 50, 1.095, 1.072, 2.15, 3),
    (2000, 33, 1.446, 1.418, 1.97, 3),
    (2000, 25, 1.771, 1.738, 1.90, 3),
]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path, h):
    raw = path.read_bytes()
    if sha(raw) != h:
        raise ValueError("source identity mismatch")
    return raw


def fit(power):
    if not math.isfinite(power) or not 0 <= power <= 1:
        raise ValueError("outside reviewed source LUT power domain")
    return 28.79 * power - 24.74 * power**2 + 8.102 * power**3


def source_figures(root):
    for p, h in PAGES.items():
        pin(root / f"page-{p:02d}.png", h)
    raw = pin(root / "raw-12.ppm", PPM)
    header = b"P6\n1241 1754\n255\n"
    if not raw.startswith(header) or len(raw) != len(header) + 1241 * 1754 * 3:
        raise ValueError("source pixel geometry mismatch")
    im = np.frombuffer(raw[len(header) :], dtype=np.uint8).reshape(1754, 1241, 3)
    points = []
    for k in range(11):
        power = k / 10
        x = round(412 + 487 * power)
        expected = round(532 - fit(power) * 247 / 14)
        crop = im[max(285, expected - 20) : min(538, expected + 21), x - 2 : x + 3]
        red, green, blue = crop[:, :, 0], crop[:, :, 1], crop[:, :, 2]
        mask = (blue > 80) & (red < 90) & (green < 145) & (blue.astype(int) - red.astype(int) > 35)
        yy = np.where(mask)[0]
        if not len(yy):
            raise ValueError("source LUT marker not visible")
        y = float(np.median(yy)) + max(285, expected - 20)
        val = (532 - y) * 14 / 247
        guard = 3 * 14 / 247
        points.append(
            dict(
                power_pu=power,
                marked_percent=val,
                lower_percent=max(0, val - guard),
                upper_percent=val + guard,
                fit_percent=fit(power),
                within_3px=abs(val - fit(power)) <= guard,
            )
        )
    rows = []
    for rpm, load, a, b, pct, places in TABLE:
        h = 0.5 * 10 ** (-places)
        baseline = 100 * (a - b) / a
        final = 100 * (a - b) / b
        old = (100 * (1 - (b + h) / (a - h)), 100 * (1 - (b - h) / (a + h)))
        new = (100 * ((a - h) / (b + h) - 1), 100 * ((a + h) / (b - h) - 1))
        rows.append(
            dict(
                rpm=rpm,
                load_ohm=load,
                unlimited_a=a,
                limited_a=b,
                source_percent=pct,
                conventional_input_reduction_percent=baseline,
                limited_denominator_percent=final,
                baseline_rounding_interval=old,
                limited_rounding_interval=new,
                baseline_in_guard=old[0] - 0.005 <= pct <= old[1] + 0.005,
                limited_in_guard=new[0] - 0.005 <= pct <= new[1] + 0.005,
                dc_input_watts_saved=BUS * (a - b),
            )
        )
    return dict(
        lut=points,
        table=rows,
        thermal_display=dict(
            unlimited_max_c=61,
            limited_max_c=57,
            same_marker_before=[61, 61, 50],
            same_marker_after=[57, 55, 47],
            prose_hottest_drop_c=6,
        ),
        pwm_hz=1 / PWM,
        current_sample_control_hz=1 / CTRL,
        lut_hz=1 / LUT,
        pwm_per_control=4,
        control_per_lut=2500,
        pwm_per_lut=10000,
        source_thd_numeric_available=False,
    )


def centered(phases):
    a, b, c = phases
    if len(set(phases)) < 3:
        raise ValueError("strict source sector tie")
    if a > b > c or c > b > a:
        return np.array([a - c, 2 * b - a - c, c - a]) / (2 * BUS)
    if b > a > c or c > a > b:
        return np.array([2 * a - b - c, b - c, c - b]) / (2 * BUS)
    return np.array([a - b, b - a, 2 * c - a - b]) / (2 * BUS)


def omit(duties, limit, mode):
    if not 0 <= limit < 0.5:
        raise ValueError("invalid fractional pulse limit")
    d = np.asarray(duties)
    if np.any(d < -1e-12) or np.any(d > 1 + 1e-12):
        raise ValueError("duty outside physical range")
    clipped = np.clip(d, 0, 1)
    if limit == 0 and mode in ("literal_first", "dual"):
        return clipped
    if mode == "literal_first":
        if limit > 0 and np.any(clipped == limit):
            raise ValueError("literal source equality undefined")
        return np.where(clipped > limit, clipped, np.where(clipped < limit, 0.0, 1.0))
    if mode == "dual":
        # Explicit engineering equality policy; source strict inequalities incomplete.
        return np.where(clipped < limit, 0.0, np.where(1 - clipped < limit, 1.0, clipped))
    raise ValueError("unknown omission mode")


def voltage(duty):
    return complex(*clarke(*(BUS * np.asarray(duty)))[:2])


def modulation():
    max_duty = 0.0
    literal_negative = 0
    mismatch = 0.0
    rows = []
    for threshold in (0.0, 0.05, 0.1, 0.2, fit(1) / 100):
        errors = []
        flips = 0
        short = 0
        vectors = []
        for k in range(720):
            theta = math.tau * (k + 0.123) / 720
            cmd = BASE * cmath.exp(1j * theta)
            _, _, d = average_svpwm(cmd.real, cmd.imag, BUS)
            c = centered(inverse_clarke(cmd.real, cmd.imag))
            max_duty = max(max_duty, float(np.max(abs(c + 0.5 - np.array(d)))))
            literal_negative += int(np.any(c < 0)) if threshold == 0 else 0
            dual = omit(d, threshold, "dual")
            first = omit(d, threshold, "literal_first")
            flips += int(np.count_nonzero(abs(dual - np.array(d)) > 1e-12))
            short += int(np.count_nonzero((first > 1 - threshold) & (first < 1)))
            v = voltage(dual)
            ref = complex(
                BUS * (dual[0] - (dual[1] + dual[2]) / 2) * 2 / 3,
                BUS * (dual[1] - dual[2]) / math.sqrt(3),
            )
            mismatch = max(mismatch, abs(v - ref))
            errors.append(abs(v - cmd))
            vectors.append(v)
        spec = np.fft.fft(vectors) / len(vectors)
        fund = abs(spec[1])
        dist = math.sqrt(sum(abs(x) ** 2 for j, x in enumerate(spec) if j != 1)) / fund
        rows.append(
            dict(
                threshold_fraction=threshold,
                min_duration_us=threshold * PWM * 1e6,
                switched_phase_slots=flips,
                literal_first_upper_short_slots=short,
                max_voltage_error_v=max(errors),
                rms_voltage_error_v=math.sqrt(sum(e * e for e in errors) / len(errors)),
                voltage_vector_nonfundamental_ratio=dist,
            )
        )
    return dict(
        centered_plus_half_native_max=max_duty,
        unshifted_negative_cases=literal_negative,
        independent_voltage_max_v=mismatch,
        rows=rows,
    )


def transition_matrix():
    # Differential dq plant with rotating held alpha/beta voltage difference.
    a = np.array(
        [
            [-R / LD, W * LQ / LD, 1 / LD, 0],
            [-W * LD / LQ, -R / LQ, 0, 1 / LQ],
            [0, 0, 0, W],
            [0, 0, -W, 0],
        ]
    )
    term = np.eye(4)
    m = term.copy()
    for n in range(1, 30):
        term = term @ (a * PWM) / n
        m += term
    return m


def differential(threshold, ratio, mode):
    # Reference voltage sampled at every 10us midpoint; implemented request
    # updates only every four PWM carriers, or wrong 100k update comparator.
    # Unknown PM flux cancels by subtracting native paths with same dummy flux.
    motor = MotorParameters(R, LD, LQ, 0.01, P, 1.0)
    check_motor = MotorParameters(R, LD, LQ, 0.02, P, 2.0)
    cfg = SimpleNamespace(w=W, h=PWM)
    delta = np.zeros(2)
    prop = transition_matrix()
    max_parity = 0.0
    max_cancel = 0.0
    trace = []
    err = []
    vr = []
    for k in range(4500):
        t = k * PWM
        ideal = BASE * cmath.exp(1j * (W * (t + PWM / 2) + ANGLE))
        clock = (k // ratio) * ratio * PWM + ratio * PWM / 2
        command = BASE * cmath.exp(1j * (W * clock + ANGLE))
        _, _, d = average_svpwm(command.real, command.imag, BUS)
        applied = voltage(omit(d, threshold, mode))
        du = applied - ideal
        native = advance_electrical(cfg, motor, delta, t, du.real, du.imag, 1)
        zero = advance_electrical(cfg, motor, np.zeros(2), t, 0, 0, 1)
        observed = native - zero
        rot = du * cmath.exp(-1j * W * t)
        exact = (prop @ np.array([*delta, rot.real, rot.imag]))[:2]
        max_parity = max(max_parity, float(np.linalg.norm(observed - exact)))
        if k % 750 == 0:
            other = advance_electrical(cfg, check_motor, delta, t, du.real, du.imag, 1)
            other_zero = advance_electrical(cfg, check_motor, np.zeros(2), t, 0, 0, 1)
            max_cancel = max(max_cancel, float(np.linalg.norm(observed - (other - other_zero))))
        delta = observed
        if k >= 3000:
            err.append(float(np.linalg.norm(delta)))
            vr.append(abs(du))
        if k % 100 == 0 or k == 4499:
            trace.append([k + 1, float(delta[0]), float(delta[1]), abs(du)])
    return dict(
        threshold_fraction=threshold,
        control_ratio=ratio,
        mode=mode,
        native_hold_intervals=4500,
        independent_max_a=max_parity,
        flux_cancel_negative_check_max_a=max_cancel,
        final_period_rms_delta_current_a=math.sqrt(sum(x * x for x in err) / len(err)),
        final_period_peak_delta_current_a=max(err),
        final_period_rms_voltage_error_v=math.sqrt(sum(x * x for x in vr) / len(vr)),
        trace=trace,
    )


def output_paths(output):
    p = Path(output)
    result = Path(os.path.abspath(p))
    receipt = result.with_suffix(".receipt.json")
    if (
        result == receipt
        or p.resolve() != result
        or not result.parent.is_dir()
        or result.parent.resolve() != result.parent
    ):
        raise ValueError("linked or invalid output")
    for x in (result, receipt):
        if os.path.lexists(x):
            raise FileExistsError(x.name)
    return result, receipt


def publish(output, raw, receipt):
    targets = output_paths(output)
    with tempfile.TemporaryDirectory(prefix=".gan-stage-", dir=targets[0].parent) as tmp:
        stage = [Path(tmp) / "result", Path(tmp) / "receipt"]
        for p, data in zip(stage, (raw, receipt), strict=True):
            with p.open("xb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
        try:
            for p, t in zip(stage, targets, strict=True):
                os.link(p, t, follow_symlinks=False)
        except BaseException:
            for p, t in reversed(list(zip(stage, targets, strict=True))):
                try:
                    a, b = p.lstat(), t.lstat()
                    if (a.st_dev, a.st_ino) == (b.st_dev, b.st_ino):
                        t.unlink()
                except FileNotFoundError:
                    pass
            raise


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--pages", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    output_paths(a.output)
    raw = pin(a.pdf, PDF)
    try:
        s = ingest_source(a.pdf, citation=DOI)
        intake = dict(status="accepted", source_sha256=s["source_sha256"])
    except ValueError as e:
        b = subprocess.run(
            ["pdftotext", "-enc", "UTF-8", "-", "-"], input=raw, capture_output=True, check=True
        ).stdout
        intake = dict(
            status="rejected",
            reason=str(e),
            raw_sha256=sha(b),
            raw_bytes=len(b),
            control_glyphs=[
                (p + 1, i, ord(c))
                for p, pg in enumerate(b.decode().split(chr(12)))
                for i, c in enumerate(pg)
                if ord(c) < 32 and ord(c) not in (9, 10, 13)
            ],
        )
    result = dict(
        doi=DOI,
        pdf_sha256=PDF,
        pdf_bytes=len(raw),
        page_sha256=PAGES,
        ppm_sha256=PPM,
        intake=intake,
        source=source_figures(a.pages),
        modulation=modulation(),
        conditional=[
            differential(limit, ratio, mode)
            for limit, ratio, mode in [
                (0.0, 4, "dual"),
                (0.05, 4, "dual"),
                (0.1, 4, "dual"),
                (0.2, 4, "dual"),
                (fit(1) / 100, 4, "dual"),
                (0.05, 4, "literal_first"),
                (0.05, 1, "dual"),
            ]
        ],
        scope=(
            "Conditional fixed-speed differential average-voltage port; no source current loop, "
            "switching/conduction/iron loss, hardware or actual THD replication."
        ),
        scientific_acceptance=False,
    )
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
    print(receipt["result_sha256"])


if __name__ == "__main__":
    main()
