"""Liu angle-domain learning source display and conditional native frequency gate."""

import argparse
import hashlib
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from oeal.algorithm_model import compile_model
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.multiphysics import rk4
from oeal.paper_source import ingest_source, verify_source

DOI = "10.3390/app16083920"
PDF = "a8d4050eae16f149bc2adb0433d50dd1d429371a29a1786d89c0b310312dad18"
PAGES = {
    17: "bd9bf4c52054a5d4c953e8b5e59f173b3669842d662dfc974881b87a4ff20d68",
    18: "d94378f3f6ef4dd8d3389a6b4ccf4c1a44bc2a1232b979c56039190b0991bb9f",
    19: "758dbdcb289424f462bdc58c4f2840bd5bd159a3466bf0ae53d1145bd4d71839",
}
T, R, IND, PSI, J, POLES = 1e-4, 0.06, 0.00019, 0.0133, 4.03e-5, 4
KT = 1.5 * POLES * PSI
MOTOR = MotorParameters(R, IND, IND, PSI, POLES, J)
Q, GAIN = 0.8, 8.0
PI = CurrentPIParameters(0.716, 0.037, 0.716, 0.037, 48 / math.sqrt(3), 1.91 / KT, 1000)
SOURCE = {
    100: ([1.05, 7.49, 1.88], [0.25, 2.50, 0.96]),
    50: ([3.50, 10.51, 0.61], [0.56, 3.39, 0.45]),
}
ORDERS = (1, 2, 6)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path, sha):
    raw = path.read_bytes()
    if digest(raw) != sha:
        raise ValueError("source identity mismatch")
    return raw


def image(path, sha):
    raw = pin(path, sha)
    header = b"P6\n1158 1638\n255\n"
    if not raw.startswith(header) or len(raw) != len(header) + 1158 * 1638 * 3:
        raise ValueError("reviewed page geometry mismatch")
    return np.frombuffer(raw[len(header) :], dtype=np.uint8).reshape(1638, 1158, 3)


def pixel_peak(im, x, y0, y1, scale, color, *, bar=False):
    crop = im[y0 : y1 + 1, x - 2 : x + 3, :]
    r, g, b = crop[:, :, 0], crop[:, :, 1], crop[:, :, 2]
    mask = (
        (r > 150) & (g < 110) & (b < 110) if color == "red" else (b > 150) & (r < 110) & (g < 110)
    )
    yy = np.where(np.any(mask, axis=1))[0]
    if bar and len(yy):
        # Isolate the colored run attached to the baseline, excluding the legend.
        runs = np.split(yy, np.where(np.diff(yy) > 1)[0] + 1)
        eligible = [r for r in runs if r[-1] >= y1 - y0 - 3]
        if len(eligible) != 1:
            raise ValueError("bar baseline component not uniquely visible")
        yy = eligible[0]
    if not len(yy):
        return None
    v = (y1 - y0 - int(yy.min())) * scale / (y1 - y0)
    guard = 3 * scale / (y1 - y0)
    return [v, max(0, v - guard), v + guard]


def source_display(pages):
    imgs = {p: image(pages / f"raw-{p}.ppm", sha) for p, sha in PAGES.items()}
    rows = []
    for rpm, pg, y0, y1, scale, centers in (
        (100, 18, 171, 496, 8, ((441, 480), (575, 614), (710, 749))),
        (50, 19, 169, 494, 12, ((399, 437), (534, 573), (667, 707))),
    ):
        for i, (red, blue) in enumerate(centers):
            for method, color, x in ((0, "red", red), (1, "blue", blue)):
                v = pixel_peak(imgs[pg], x, y0, y1, scale, color, bar=True)
                source = SOURCE[rpm][method][i]
                rows.append(
                    dict(
                        rpm=rpm,
                        order=ORDERS[i],
                        method=method,
                        table=source,
                        bar=v,
                        table_in_guard=v[1] - 0.005 <= source <= v[2] + 0.005,
                    )
                )
    fft = []
    for rpm, pg, method, x0, x1, y0, y1, fmax in (
        (100, 17, 0, 710, 988, 383, 606, 60),
        (100, 17, 1, 710, 988, 761, 984, 60),
        (50, 18, 0, 723, 1013, 613, 845, 30),
        (50, 18, 1, 729, 1019, 997, 1230, 30),
    ):
        for i, order in enumerate(ORDERS):
            freq = order * rpm * POLES / 60
            x = round(x0 + (x1 - x0) * freq / fmax)
            val = pixel_peak(imgs[pg], x, y0, y1, 20, "red")
            mech = round(x0 + (x1 - x0) * order * rpm / 60 / fmax)
            fft.append(
                dict(
                    rpm=rpm,
                    method=method,
                    order=order,
                    electrical_hz=freq,
                    mechanical_hz=order * rpm / 60,
                    table=SOURCE[rpm][method][i],
                    electrical_peak=val,
                    mechanical_peak=pixel_peak(imgs[pg], mech, y0, y1, 20, "red"),
                )
            )
    return dict(
        bars=rows,
        fft=fft,
        fft_vertical_label="Amplitude (A), despite speed caption",
        reduction_percent={
            str(rpm): [100 * (1 - b / a) for a, b in zip(*SOURCE[rpm], strict=True)]
            for rpm in SOURCE
        },
        current_thd_percent=[6.151, 6.656],
    )


def typed_learning(literal_unit=False):
    text = "Eq19: vi=Q*(prev+gain*error); conditional output current and error angular speed."
    h = digest(text.encode())
    src = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI + " typed Eq19",
            source_kind="transcription",
            extractor="utf8",
            source_sha256=h,
            pages=[dict(page=1, text=text, sha256=h)],
        )
    )
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="liu-angle-learning",
            source_sha256=h,
            period_s=T,
            assumptions=["Conditional current output and angular speed error; per angular index."],
            inputs={"q": "1", "prev": "A", "gain": "1" if literal_unit else "A*s", "error": "1/s"},
            parameters={},
            states={},
            equations=[
                dict(
                    name="vi",
                    unit="A",
                    expr="q*(prev+gain*error)",
                    anchor=dict(page=1, start=0, end=len(text), sha256=h),
                )
            ],
            outputs={"vi": "vi"},
            updates={},
        ),
        src,
    )


def compiler_evidence():
    model = typed_learning()
    error = 0.0
    for v in (-3.0, 0.0, 3.0):
        for e in (-1.0, 0.0, 1.0):
            out = model.step(dict(q=Q, prev=v, gain=GAIN, error=e))["outputs"]["vi"]
            error = max(error, abs(out - Q * (v + GAIN * e)))
    try:
        typed_learning(True)
    except ValueError as e:
        return dict(max_a=error, dimensionless_gain_rejection=str(e), cases=9)
    raise ValueError("dimensionless gain accepted unexpectedly")


def raw_extract(raw):
    data = subprocess.run(
        ["pdftotext", "-enc", "UTF-8", "-", "-"], input=raw, capture_output=True, check=True
    ).stdout
    glyphs = [
        (p + 1, i, ord(c))
        for p, page in enumerate(data.decode("utf-8").split("\f"))
        for i, c in enumerate(page)
        if ord(c) < 32 and c not in "\n\r\t"
    ]
    return dict(raw_extract_bytes=len(data), raw_extract_sha256=digest(data), control_glyphs=glyphs)


def formula_negatives():
    c1, c2, lam = 20.0, 1.0, 1.4
    values = []
    for e in (-4000.0, -10.0, -0.01, 0.01, 10.0):
        exact = c1 + c2 * lam * math.copysign(abs(e) ** (lam - 1), e)
        printed = c1 + c2 * lam * abs(e) ** (lam - 1)
        flow = -c1 * e - c2 * abs(e) ** lam
        values.append(
            dict(
                e=e,
                derivative_correct=exact,
                derivative_printed=printed,
                sliding_e_dot=flow,
                nonlinear_over_linear=abs(e) ** (lam - 1) * c2 / c1,
            )
        )
    return dict(
        surface=values,
        negative_equilibrium=-((c1 / c2) ** (1 / (lam - 1))),
        eso_acceleration_to_torque_factor=J,
        source_eso_output_unit="rad/s^2",
        source_eq23_feedforward_expected_unit="N*m",
        zero_near_origin_finite_time_claim=False,
    )


def native_step(x, v, rpm):
    # Conditional source Table2 PI comparator, not NTSMC. State deviations: d,q,w,zd,zq,zspeed.
    w0 = rpm * math.tau / 60
    d, q, dw, zd, zq, zs = x
    zn = zs - 13 * T * dw
    ref = -5 * dw + zn + v
    out = current_control_step(
        PI,
        CurrentPIState(zd, zq),
        reference_d_a=0.0,
        reference_q_a=ref,
        measured_d_a=d,
        measured_q_a=q,
        period_s=T,
        feedforward_d_v=-POLES * (w0 + dw) * IND * q,
        feedforward_q_v=POLES * (w0 + dw) * (IND * d + PSI),
    )
    if out.voltage_limited or out.current_reference_limited:
        raise ValueError("small signal guard clipped")

    def rhs(t, y):
        dd, qq, ww = y
        z = state_derivative(PMSMState(dd, qq, w0 + ww, 0), PMSMInput(out.vd_v, out.vq_v), MOTOR)
        return np.array([z.id_a, z.iq_a, z.mechanical_speed_rad_s])

    y = np.array([d, q, dw])
    for k in range(2):
        y = rk4(rhs, k * T / 2, y, T / 2)
    return np.array([*y, out.next_state.integral_d_v, out.next_state.integral_q_v, zn])


def reference_map(rpm):
    # Independently build exact continuous linearized electrical/mechanical hold.
    w0 = rpm * math.tau / 60
    a = np.array(
        [[-R / IND, POLES * w0, 0], [-POLES * w0, -R / IND, -POLES * PSI / IND], [0, KT / J, 0]]
    )
    b = np.array([[1 / IND, 0], [0, 1 / IND], [0, 0]])
    aug = np.zeros((5, 5))
    aug[:3, :3] = a
    aug[:3, 3:] = b
    term = np.eye(5)
    exp = term.copy()
    for k in range(1, 41):
        term = term @ (aug * T) / k
        exp += term

    def step(x, v):
        d, q, dw, zd, zq, zs = x
        zn = zs - 13 * T * dw
        ref = -5 * dw + zn + v
        zd -= 0.037 * T * d
        zq += 0.037 * T * (ref - q)
        u = np.array(
            [
                -0.716 * d + zd - POLES * w0 * IND * q,
                0.716 * (ref - q) + zq + POLES * w0 * IND * d + POLES * PSI * dw,
            ]
        )
        return np.array([*(exp[:3, :3] @ x[:3] + exp[:3, 3:] @ u), zd, zq, zn])

    Z = np.zeros(6)
    return np.column_stack([step(e, 0) for e in np.eye(6)]), step(Z, 1)


def learning_factor(p, gain, placement):
    if placement == "whole":
        return Q * (1 - p * gain)
    if placement == "unfiltered_error":
        return Q - p * gain
    raise ValueError("unreviewed Q placement")


def conditional():
    rows = []
    for rpm in SOURCE:
        A, B = reference_map(rpm)
        radius = float(max(abs(np.linalg.eigvals(A))))
        if radius >= 1:
            raise ValueError("conditional PI comparator unstable")
        # Native small-signal finite difference checks independently derived ZOH map.
        h = 1e-5
        DA = np.column_stack(
            [
                (native_step(h * e, 0, rpm) - native_step(-h * e, 0, rpm)) / (2 * h)
                for e in np.eye(6)
            ]
        )
        DB = (native_step(np.zeros(6), h, rpm) - native_step(np.zeros(6), -h, rpm)) / (2 * h)
        for indexing in ("electrical", "mechanical"):
            for order in ORDERS:
                f = order * rpm / 60 * (POLES if indexing == "electrical" else 1)
                z = np.exp(1j * math.tau * f * T)
                X = np.linalg.solve(z * np.eye(6) - A, B)
                p = X[2]
                # Actual native small sinusoidal replay initialized at the independently
                # computed periodic state; compare every retained state, not fitted output.
                amplitude = 0.001
                x = X.real * amplitude
                max_speed = 0.0
                ticks = math.ceil(1 / (f * T))
                for k in range(ticks):
                    x = native_step(x, amplitude * (z**k).real, rpm)
                    max_speed = max(max_speed, abs(x[2] - amplitude * (X[2] * z ** (k + 1)).real))
                options = []
                for unit, scale in (
                    ("A_per_rad_s", 1.0),
                    ("A_per_rpm", 60 / math.tau),
                    ("Nm_per_rad_s", 1 / KT),
                    ("accel_per_rad_s", J / KT),
                ):
                    for placement in ("whole", "unfiltered_error"):
                        a = learning_factor(p, GAIN * scale, placement)
                        # Independent complex iterative recurrence around its fixed point.
                        # Eq19 additive sign uses negative speed-error response.
                        v = 1 + 0j
                        for _ in range(20):
                            v = (
                                Q * (v - GAIN * scale * p * v)
                                if placement == "whole"
                                else Q * v - GAIN * scale * p * v
                            )
                        options.append(
                            dict(
                                unit=unit,
                                placement=placement,
                                factor=abs(a),
                                contracting=bool(abs(a) < 1),
                                twenty_iteration_abs=abs(v),
                                analytic_abs=abs(a) ** 20,
                            )
                        )
                rows.append(
                    dict(
                        rpm=rpm,
                        order=order,
                        indexing=indexing,
                        frequency_hz=f,
                        sensitivity_real=p.real,
                        sensitivity_imag=p.imag,
                        conditional_radius=radius,
                        native_map_difference=float(max(np.max(abs(DA - A)), np.max(abs(DB - B)))),
                        native_ticks=ticks,
                        native_speed_max_error=max_speed,
                        options=options,
                    )
                )
    return rows


def output_paths(output):
    """Reject existing or linked destinations before running expensive evidence."""
    requested = Path(output)
    result = Path(os.path.abspath(requested))
    receipt = result.with_suffix(".receipt.json")
    if result == receipt or requested.resolve() != result:
        raise ValueError("linked or aliased Liu output")
    if not result.parent.is_dir() or result.parent.resolve() != result.parent:
        raise ValueError("Liu output requires an existing unlinked parent")
    for path in (result, receipt):
        if os.path.lexists(path):
            raise FileExistsError(f"Liu output already exists: {path.name}")
        if path.resolve() != path:
            raise ValueError("linked or aliased Liu output")
    return result, receipt


def publish_pair(output, result_bytes, receipt_bytes):
    """Publish receipt last as completion marker; never overwrite final names.

    Staging is on the same filesystem. Normal collision/failure restores the
    prior state; this is not a two-name atomic transaction or crash recovery.
    """
    targets = output_paths(output)
    with tempfile.TemporaryDirectory(prefix=".liu-stage-", dir=targets[0].parent) as directory:
        staged = tuple(Path(directory) / name for name in ("result", "receipt"))
        for path, raw in zip(staged, (result_bytes, receipt_bytes), strict=True):
            with path.open("xb") as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
        try:
            # Hard links atomically fail when a destination already exists.
            # Receipt is the completion marker and must always be linked last.
            for path, target in zip(staged, targets, strict=True):
                os.link(path, target, follow_symlinks=False)
        except BaseException:
            # Remove only links to our staged files. Never unlink a collision
            # from another ordinary writer. Not an adversarial directory guard.
            for path, target in reversed(list(zip(staged, targets, strict=True))):
                try:
                    local = path.lstat()
                    final = target.lstat()
                    if (local.st_dev, local.st_ino) == (final.st_dev, final.st_ino):
                        target.unlink()
                except FileNotFoundError:
                    pass
            raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", required=True, type=Path)
    parser.add_argument("--pages", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output_paths(args.output)
    raw = pin(args.pdf, PDF)
    try:
        src = ingest_source(args.pdf, citation=DOI)
        intake = dict(status="accepted", source_sha256=src["source_sha256"])
    except ValueError as err:
        intake = dict(status="rejected", reason=str(err), **raw_extract(raw))
    result = dict(
        doi=DOI,
        pdf_sha256=PDF,
        pdf_bytes=len(raw),
        page_sha256=PAGES,
        intake=intake,
        display=source_display(args.pages),
        negative=formula_negatives(),
        typed_compiler=compiler_evidence(),
        conditional=conditional(),
        scope=(
            "Source measured display only; conditional native PI small-signal, "
            "not NTSMC/ESO/author ILC or hardware."
        ),
        scientific_acceptance=False,
    )
    raw = (
        json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()
    receipt = dict(
        doi=DOI,
        pdf_sha256=PDF,
        entry_sha256=digest(Path(__file__).read_bytes()),
        result_sha256=digest(raw),
    )
    receipt_raw = (json.dumps(receipt, sort_keys=True, separators=(",", ":")) + "\n").encode()
    publish_pair(args.output, raw, receipt_raw)
    print(receipt["result_sha256"])


if __name__ == "__main__":
    main()
