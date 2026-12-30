"""Zhu 2020 source-bound 1.5-period prediction, aperture and gain evidence."""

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
from oeal.algorithm_model import compile_model
from oeal.models import MotorParameters
from oeal.paper_source import ingest_source, verify_source

DOI = "10.3390/electronics981325"
PDF = "d661adb250c76e0f7df73697cbeea46a1c7b95cfa0de38558075ea3adc44d087"
PPM = {
    12: "9ca85adf652c776616390e9459e7650fa70901987c30473e806390dbe0d55da8",
    14: "634854eab16745d10ea9826362b8264df2d359310e84b6df966d9650dd1ecc5a",
    15: "db5afba5419ac53644a8264a98b57566bc6a3eeb67c248bd1c3cdf60cafaf394",
}
FORMULA_PAGES = {
    7: "9ab1cacc4270c912b7871908784b50087d5e904cbf5d8d4f2454d9c27efa072e",
    8: "31e0d8b2fcb108c24bda72ac4c97f1325e0f4160eecc09fa7eee2a5e29dcc4b2",
}
T, R, L, PSI, P = 1e-4, 0.0113, 0.000322, 0.011, 4
W = P * 3000 * math.tau / 60
TARGET = 0.2 / (1.5 * P * PSI)
BUS = 36.0
LIMIT = BUS / math.sqrt(3)
MOTOR = MotorParameters(R, L, L, PSI, P, 0.002)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path, h):
    raw = path.read_bytes()
    if sha(raw) != h:
        raise ValueError("source identity mismatch")
    return raw


def page(path, h):
    raw = pin(path, h)
    header = b"P6\n1241 1754\n255\n"
    if not raw.startswith(header) or len(raw) != len(header) + 1241 * 1754 * 3:
        raise ValueError("source page geometry mismatch")
    return np.frombuffer(raw[len(header) :], dtype=np.uint8).reshape(1754, 1241, 3)


def extent(im, coords, limits, color):
    x0, x1, y0, y1 = coords
    lo, hi = limits
    crop = im[y0 + 1 : y1, x0 + 1 : x1, :]
    r, g, b = crop[:, :, 0], crop[:, :, 1], crop[:, :, 2]
    mask = (
        (r > 150) & (g < 110) & (b < 110) if color == "red" else (b > 150) & (r < 110) & (g < 110)
    )
    ys, xs = np.where(mask)
    if not len(ys) or len(set(xs)) < (x1 - x0) * 0.7:
        raise ValueError("source color trace not sufficiently visible")
    factor = (hi - lo) / (y1 - y0)
    top = hi - (int(ys.min()) + 1) * factor
    bottom = hi - (int(ys.max()) + 1) * factor
    peak = max(abs(top), abs(bottom))
    return dict(
        min=bottom,
        max=top,
        max_abs=peak,
        guard3=3 * factor,
        guard6=6 * factor,
        visible_columns=len(set(xs)),
        columns=x1 - x0 - 1,
    )


def source_figures(root):
    imgs = {p: page(root / f"raw-{p}.ppm", h) for p, h in PPM.items()}
    for p, h in FORMULA_PAGES.items():
        pin(root / f"page-{p:02d}.png", h)
    rows = []
    cases = [
        ("10a", 12, (297, 565, 413, 630), (-1, 1), "blue", "d conventional"),
        ("10b", 12, (699, 967, 415, 633), (-1, 1), "red", "d proposed"),
        ("10c", 12, (296, 564, 700, 917), (-1, 1), "blue", "q conventional"),
        ("10d", 12, (695, 964, 700, 918), (-1, 1), "red", "q proposed"),
        ("14a", 14, (282, 568, 1193, 1425), (-1, 5), "blue", "1000rpm no load"),
        ("14b", 14, (705, 987, 1196, 1424), (-1, 4), "red", "1000rpm .4Nm"),
        ("14c", 15, (277, 566, 193, 425), (-2, 4), "blue", "2000rpm no load"),
        ("14d", 15, (706, 987, 197, 425), (-1, 4), "red", "2000rpm .4Nm"),
        ("14e", 15, (281, 562, 496, 724), (-2, 4), "blue", "3000rpm load label conflict"),
        ("14f", 15, (704, 990, 494, 725), (-1, 4), "red", "3000rpm .4Nm"),
    ]
    for label, p, box, limits, color, condition in cases:
        metric = extent(imgs[p], box, limits, color)
        claim = 0.4 if label.startswith("10") else 4.0
        rows.append(
            dict(
                figure=label,
                condition=condition,
                unit="A" if label.startswith("10") else "deg",
                tested_bound=claim,
                claim_applies=label in ("10b", "10d") or label.startswith("14"),
                **metric,
                outside_3px=metric["max_abs"] - metric["guard3"] > claim,
                outside_6px=metric["max_abs"] - metric["guard6"] > claim,
            )
        )
    return rows


def compiler(literal):
    text = (
        "Eq22 literal L times delta current lacks Ts. Eq23 and Eq21 independent 1.5Ts "
        "average: r*(i+ir)/2+l*2*(ir-i)/(3*ts)+w*psi."
    )
    h = sha(text.encode())
    src = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI + " typed q voltage relation",
            source_kind="transcription",
            extractor="utf8",
            source_sha256=h,
            pages=[dict(page=1, text=text, sha256=h)],
        )
    )
    expr = "r*(i+ir)/2+l*2*(ir-i)/3+w*psi" if literal else "r*(i+ir)/2+l*2*(ir-i)/(3*ts)+w*psi"
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="zhu-deadbeat-prediction",
            source_sha256=h,
            period_s=T,
            assumptions=["Scalar average q relation; id=0, fixed angle convention."],
            inputs={
                "r": "V/A",
                "i": "A",
                "ir": "A",
                "l": "V*s/A",
                "ts": "s",
                "w": "1/s",
                "psi": "V*s",
            },
            parameters={},
            states={},
            equations=[
                dict(
                    name="avg",
                    unit="V",
                    expr=expr,
                    anchor=dict(page=1, start=0, end=len(text), sha256=h),
                )
            ],
            outputs={"avg": "avg"},
            updates={},
        ),
        src,
    )


def scalar_audit():
    model = compiler(False)
    errs = []
    for i in (-2.0, 0.0, 2.0):
        for ref in (0.0, TARGET):
            got = model.step(dict(r=R, i=i, ir=ref, l=L, ts=T, w=W, psi=PSI))["outputs"]["avg"]
            errs.append(abs(got - (R * (i + ref) / 2 + L * 2 * (ref - i) / (3 * T) + W * PSI)))
    try:
        compiler(True)
    except ValueError as err:
        reject = str(err)
    else:
        raise ValueError("literal Eq22 unit rejection lost")
    # Actual flux smaller than assumed controller flux by 0.5 psi.
    delta = -0.5 * PSI
    literal = W * delta / (3 * R * T + 4 * L)
    correct = -6 * T * W * delta / (3 * R * T + 4 * L)
    jury = []
    for ratio in (1.0, 1.5):
        for gain in (0.0, 0.05, 2 / 3, 0.7):
            a = [1, ratio * (1 + gain) - 2, 1 - ratio]
            radius = float(max(abs(np.roots(a))))
            jury.append(
                dict(
                    ratio=ratio,
                    kts=gain,
                    radius=radius,
                    strict_conditions=[a[0] + a[1] + a[2], a[0] - a[1] + a[2], a[0] - abs(a[2])],
                    strict_stable=bool(
                        all(
                            v > 1e-12
                            for v in (a[0] + a[1] + a[2], a[0] - a[1] + a[2], a[0] - abs(a[2]))
                        )
                    ),
                )
            )
    return dict(
        typed_cases=len(errs),
        compiler_max_v=max(errs),
        literal_eq22_rejection=reject,
        eq25_literal_flux_number_not_a=literal,
        eq25_independent_flux_term_a=correct,
        ratio_resistance_approx=3 * R * T / (4 * L),
        jury=jury,
    )


def coeff(h, r, ind):
    a = complex(-r / ind, -W)
    g = cmath.exp(a * h)
    # stationary voltage expressed relative to rotor at interval start
    b = cmath.exp(-1j * W * h) * (-math.expm1(-r / ind * h)) / r
    e = (-1j * W / ind) * (g - 1) / a
    return g, b, e


def exact_step(i, u_start, h, r=R, ind=L, psi=PSI):
    g, b, e = coeff(h, r, ind)
    return g * i + b * u_start + e * psi


def command(i, u, ref, comp, ind, psi, mode, offset):
    d, q = i.real, i.imag
    qr = ref + comp
    if mode == "source29":
        return complex(
            -3 * W * ind * (q + ref) / 4 - u.real / 2,
            3 * R * (q + qr) / 4 + ind * (qr - q) / T + 1.5 * W * psi - u.imag / 2,
        )
    if mode == "derived22":
        return complex(
            3 * R * d / 4 - ind * d / T - 3 * W * ind * (q + qr) / 4 - u.real / 2,
            3 * R * (q + qr) / 4
            + ind * (qr - q) / T
            + 3 * W * ind * d / 4
            + 1.5 * W * psi
            - u.imag / 2,
        )
    if mode == "conventional20":
        a = complex(1 - R * T / ind, -W * T)
        b = T / ind
        pred = a * i + b * u - 1j * W * psi * T / ind
        return (1j * qr - a * pred + 1j * W * psi * T / ind) / b
    if mode == "exact_horizon":
        half = exact_step(i, u * cmath.exp(1j * W * (offset - 0.5) * T), T / 2, R, ind, psi)
        g, b, e = coeff(T, R, ind)
        return (1j * qr - g * half - e * psi) / (b * cmath.exp(1j * W * offset * T))
    raise ValueError("unknown prediction mode")


def native_case(mode, lf, pf, kts, offset, n=600):
    # Sample at t=0. Half old hold, half new hold; boundary prediction at 1.5Ts.
    ind, psi = L * lf, PSI * pf
    i = np.zeros(2)
    old = 1j * W * PSI
    integ = 0.0
    info = SimpleNamespace(w=W, h=T / 2)
    max_ref = 0.0
    clips = 0
    rated_exceed = 0
    trace = []
    d_error = []
    q_error = []
    boundary = []
    ended = True
    for k in range(n):
        t = k * T
        ref = TARGET if k >= 10 else 0.0
        current = complex(*i)
        integ += kts * (ref - current.imag)
        if not math.isfinite(integ) or abs(integ) > 200 or abs(current) > 100:
            ended = False
            break
        candidate = command(current, old, ref, integ, ind, psi, mode, offset)
        if not math.isfinite(abs(candidate)):
            ended = False
            break
        u = candidate
        if abs(u) > LIMIT:
            clips += 1
            u *= LIMIT / abs(u)
        old_start = old * cmath.exp(1j * W * (offset - 0.5) * T)
        actual_old = old_start * cmath.exp(1j * W * t)
        a = advance_electrical(info, MOTOR, i, t, actual_old.real, actual_old.imag, 2)
        ref_half = exact_step(current, old_start, T / 2)
        max_ref = max(max_ref, abs(complex(*a) - ref_half))
        new_start = u * cmath.exp(1j * W * offset * T)
        actual_new = new_start * cmath.exp(1j * W * (t + T / 2))
        new = advance_electrical(info, MOTOR, a, t + T / 2, actual_new.real, actual_new.imag, 2)
        rated_exceed += int(abs(complex(*new)) > 1.27 / (1.5 * P * PSI))
        sample = exact_step(complex(*a), new_start, T / 2)
        max_ref = max(max_ref, abs(complex(*new) - sample))
        end = exact_step(ref_half, new_start, T)
        if k >= 10:
            boundary.append(abs(end - 1j * ref))
            d_error.append(float(new[0]))
            q_error.append(float(new[1] - ref))
        if k % 10 == 0 or k == n - 1:
            trace.append([k + 1, float(new[0]), float(new[1]), ref, end.real, end.imag, abs(u)])
        i, old = new, u
    count = len(q_error)
    return dict(
        mode=mode,
        ldq_ratio=lf,
        flux_ratio=pf,
        k3ts=kts,
        angle_offset_period=offset,
        completed=ended,
        ticks=k + 1 if ended else k,
        clamps=clips,
        rated_current_exceed_samples=rated_exceed,
        native_max_diff_a=max_ref,
        sample_rms_a=math.sqrt(
            sum(d * d + q * q for d, q in zip(d_error, q_error, strict=True)) / count
        )
        if count
        else None,
        boundary_rms_a=math.sqrt(sum(b * b for b in boundary) / count) if count else None,
        terminal_d_a=d_error[-1] if count else None,
        terminal_q_error_a=q_error[-1] if count else None,
        post_tail_max_a=max(
            math.hypot(d, q) for d, q in zip(d_error[-100:], q_error[-100:], strict=True)
        )
        if count
        else None,
        trace=trace,
    )


def native():
    inventory = [
        (m, 1.0, 1.0, 0.0, 0.5)
        for m in ("source29", "derived22", "conventional20", "exact_horizon")
    ]
    inventory += [
        (m, ind, p, g, 0.5)
        for m in ("source29", "derived22")
        for ind, p in ((1.5, 1.0), (1.0, 1.5))
        for g in (0.0, 0.05, 0.7)
    ]
    inventory += [("source29", 1.0, 1.0, 0.0, 0.0), ("source29", 1.5, 1.0, 0.05, 0.0)]
    return [native_case(*spec) for spec in inventory]


def output_paths(output):
    requested = Path(output)
    result = Path(os.path.abspath(requested))
    receipt = result.with_suffix(".receipt.json")
    if (
        result == receipt
        or requested.resolve() != result
        or not result.parent.is_dir()
        or result.parent.resolve() != result.parent
    ):
        raise ValueError("linked or invalid output")
    for path in (result, receipt):
        if os.path.lexists(path):
            raise FileExistsError(path.name)
    return result, receipt


def publish(output, raw, receipt):
    targets = output_paths(output)
    with tempfile.TemporaryDirectory(prefix=".zhu-stage-", dir=targets[0].parent) as tmp:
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
    args = p.parse_args()
    output_paths(args.output)
    raw = pin(args.pdf, PDF)
    try:
        s = ingest_source(args.pdf, citation=DOI)
        intake = dict(status="accepted", source_sha256=s["source_sha256"])
    except ValueError as e:
        extract = subprocess.run(
            ["pdftotext", "-enc", "UTF-8", "-", "-"], input=raw, capture_output=True, check=True
        ).stdout
        intake = dict(
            status="rejected",
            reason=str(e),
            raw_sha256=sha(extract),
            raw_bytes=len(extract),
            control_glyphs=[
                (p + 1, i, ord(c))
                for p, pg in enumerate(extract.decode().split(chr(12)))
                for i, c in enumerate(pg)
                if ord(c) < 32 and ord(c) not in (9, 10, 13)
            ],
        )
    result = dict(
        doi=DOI,
        pdf_sha256=PDF,
        pdf_bytes=len(raw),
        ppm_sha256=PPM,
        formula_pages_sha256=FORMULA_PAGES,
        intake=intake,
        figures=source_figures(args.pages),
        scalar=scalar_audit(),
        native=native(),
        scope=(
            "Conditional fixed-speed native current demand, not source speed loop/PLL/hardware. "
            "Rated 36V treated conditionally as DC bus; actual bus and K3 unavailable."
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
        args.output,
        raw,
        (json.dumps(receipt, sort_keys=True, separators=(",", ":")) + "\n").encode(),
    )
    print(receipt["result_sha256"])


if __name__ == "__main__":
    main()
