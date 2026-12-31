"""Xiang Fig13 exact vector display and conditional transfer-chain step gate."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import secrets
import stat
import subprocess
from pathlib import Path

from benchmarks.frontier_xiang_dual_encoder import DOI, JL, JM, KS, PDF_BYTES, PDF_SHA, source_guard
from benchmarks.qu_source_feedforward import _same_parent, output_directory
from benchmarks.track_e.joint import ideal_joint
from oeal.multiphysics import joint_rhs, rk4

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/frontier_xiang_dual_encoder.py":
        "3fdf6bfc97b236e0454d9d9fda7ee49e0744751a1a9f270eb9d863cbfb78acf1",
    "benchmarks/qu_source_feedforward.py":
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f",
    "benchmarks/track_e/joint.py":
        "f98752260efc878b76cf4d48e84109dae4a3db4aa1e41c87cf1245d42e43d2d0",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/models/__init__.py":
        "e2b59295bde93e12b922876d581058f3fa578d72234d1a7ee72aa74938fbe57d",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/studies.py": "c0c80073b5129969ac97cd3183b1d0db48ccac006130e5cc3c24a4951c194414",
}
R, L, TPWM, TDEAD, TSI, TFI, TSV, TFV = (
    0.00125,
    0.0002,
    0.0001,
    0.000002,
    0.0001,
    0.0006,
    0.0001,
    0.0005,
)
VKI, CKP, CKI, KT_PRINTED = 0.001, 0.42, 0.2, 100.0
WEIGHTS = (0.8, 0.7, 0.6, 0.5)
FACTORS = (1.0, 0.01, 0.0001, 0.00001)
STEP_RPM = 300.0
PANELS = (
    (33, 34, 35, 459, 421),
    (80, 81, 83, 453, 392),
    (128, 129, 131, 443, 392),
    (176, 177, 179, 455, 485),
)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_pdf(path):
    source_guard(path)
    for name, pin in PINS.items():
        if sha(ROOT / name) != pin:
            raise ValueError("source/runtime implementation differs")
    raw = subprocess.run(
        ["pdftotext", "-f", "16", "-l", "17", "-raw", str(path), "-"],
        text=True,
        check=True,
        stdout=subprocess.PIPE,
    ).stdout
    text = " ".join(raw.split())
    for term in (
        "300 revolutions per minute",
        "Time (5ms)",
        "Vkp = 15",
        "Vki = 0.001",
        "Ckp = 0.42",
        "Cki = 0.2",
        "k1 = 0.6",
        "k1 = 0.7",
    ):
        if term not in text:
            raise ValueError("Fig13 source caption or axis differs")


def source_vectors(pdf):
    import fitz

    with fitz.open(pdf) as doc:
        if len(doc) != 19:
            raise ValueError("wrong Xiang source pages")
        paths = doc[15].get_drawings()
    if len(paths) != 195:
        raise ValueError("source vector inventory differs")
    rows = []
    for weight, (ci, mi, li, nm, nl) in zip(WEIGHTS, PANELS, strict=True):
        c, m, load_path = (paths[i] for i in (ci, mi, li))
        if (len(c["items"]), len(m["items"]), len(load_path["items"])) != (3, nm, nl):
            raise ValueError("source line inventory differs")
        if not (
            max(c["color"]) < 0.001
            and m["color"][2] > 0.99
            and max(m["color"][:2]) < 0.001
            and load_path["color"][0] > 0.99
            and max(load_path["color"][1:]) < 0.001
        ):
            raise ValueError("source vector colors differ")
        if any(u[0] != "l" for v in (c, m, load_path) for u in v["items"]):
            raise ValueError("unexpected nonlinear vector path")
        (_, start, p0), (_, p1, p2), (_, p3, end) = c["items"]
        if p0 != p1 or p2 != p3 or start.y != p0.y or end.y != p2.y:
            raise ValueError("source setting path differs")
        dx = end.x - start.x
        dy = start.y - end.y
        if not (170 < dx < 195 and 80 < dy < 110 and p0.x < p2.x):
            raise ValueError("source axis support differs")

        # 400..1000 displayed ticks at 5ms = 3s. Setting endpoints 0 and 300rpm.
        # No raster, raw sample or polyline output. Conservative 1.2pt aperture.
        def one(path, start, end, p0, p2, dx, dy):
            segs = [(u[1].x, u[1].y, u[2].x, u[2].y) for u in path["items"]]
            if any(b < a - 1e-7 for a, _, b, _ in segs):
                raise ValueError("nonmonotone source path")

            def crossing(y):
                for a, ya, b, yb in segs:
                    if ya >= y and yb < y:
                        return a + (b - a) * (ya - y) / (ya - yb)
                raise ValueError("source crossing absent")

            rise = {}
            for pct in (10, 50, 90):
                y = start.y - dy * pct / 100
                lo = crossing(y + 1.2)
                hi = crossing(y - 1.2)
                rise[str(pct)] = [
                    max(0.0, (lo - 1.2 - p2.x) * 3 / dx - 0.0025),
                    (hi + 1.2 - p0.x) * 3 / dx + 0.0025,
                ]
            tail_x = end.x - dx / 6
            vals = []
            for a, ya, b, yb in segs:
                if b < tail_x:
                    continue
                if a < tail_x and b > a:
                    ya += (yb - ya) * (tail_x - a) / (b - a)
                vals.extend((ya, yb))
            if not vals:
                raise ValueError("source tail absent")
            low = (start.y - max(vals)) * 300 / dy
            high = (start.y - min(vals)) * 300 / dy
            error = 1.2 * 300 / dy
            return dict(
                first_rise_s=rise,
                tail_visible_rpm=[low - error, high + error],
                tail_peak_to_peak_rpm=[max(0.0, high - low - 2 * error), high - low + 2 * error],
            )

        rows.append(
            dict(
                caption_k1=weight,
                caption_k2=1 - weight,
                command_vector_stroke="black",
                motor=one(m, start, end, p0, p2, dx, dy),
                reducer=one(load_path, start, end, p0, p2, dx, dy),
                source_plot_duration_s=3.0,
                source_setting_step_epoch_after_left_s=[
                    (p0.x - start.x) * 3 / dx,
                    (p2.x - start.x) * 3 / dx,
                ],
                source_tail_window_s=0.5,
            )
        )
    return rows


def gains(vkp, convention):
    if convention == "time_constants":
        return vkp / VKI, CKP / CKI
    if convention == "integral_gains":
        return VKI, CKI
    raise ValueError("unknown PI convention")


def matrix(k, kp, convention, factor):
    import numpy as np

    if (
        not all(math.isfinite(x) for x in (k, kp, factor))
        or not 0 <= k <= 1
        or kp <= 0
        or factor <= 0
    ):
        raise ValueError("invalid condition")
    vi, ci = gains(kp, convention)
    kt = KT_PRINTED * factor
    # State strain, rotor/load reflected speed, PI integrals, inverter lags,
    # current, current sample/filter lags, speed sample/filter lags.
    A = np.zeros((12, 12))
    B = np.zeros(12)
    A[0, [1, 2]] = [1, -1]
    A[1, [0, 7]] = [-KS / JM, kt / JM]
    A[2, 0] = KS / JL
    A[3, 11] = -vi
    B[3] = vi
    A[4, [3, 9, 11]] = [ci, -ci, -ci * kp]
    B[4] = ci * kp
    A[5, [3, 4, 9, 11, 5]] = [CKP / TPWM, 1 / TPWM, -CKP / TPWM, -CKP * kp / TPWM, -1 / TPWM]
    B[5] = CKP * kp / TPWM
    A[6, [5, 6]] = [1 / TDEAD, -1 / TDEAD]
    A[7, [6, 7]] = [1 / L, -R / L]
    A[8, [7, 8]] = [1 / TSI, -1 / TSI]
    A[9, [8, 9]] = [1 / TFI, -1 / TFI]
    A[10, [1, 2, 10]] = [k / TSV, (1 - k) / TSV, -1 / TSV]
    A[11, [10, 11]] = [1 / TFV, -1 / TFV]
    return A, B


def native(k, kp, convention, factor):
    import numpy as np

    vi, ci = gains(kp, convention)
    motor, joint = ideal_joint(JM, JL, KS)

    def rhs(x, ref):
        d, wm, wl, zv, zi, u1, u2, i, ic, ifilt, wc, wf = x
        ev = ref - wf
        ei = kp * ev + zv - ifilt
        mech = joint_rhs([d, wm, 0.0, wl], motor, joint, KT_PRINTED * factor * i, 0.0)
        return np.array(
            [
                wm - wl,
                mech[1],
                mech[3],
                vi * ev,
                ci * ei,
                (CKP * ei + zi - u1) / TPWM,
                (u1 - u2) / TDEAD,
                (u2 - R * i) / L,
                (i - ic) / TSI,
                (ic - ifilt) / TFI,
                (k * wm + (1 - k) * wl - wc) / TSV,
                (wc - wf) / TFV,
            ]
        )

    return rhs


def radius(eig, h):
    q = eig * h
    return float(max(abs(1 + q + q * q / 2 + q**3 / 6 + q**4 / 24)))


def evaluate(k, kp, convention, factor, *, native_duration=0.05, source_row=None):
    import numpy as np
    from scipy.linalg import expm

    if (not math.isfinite(native_duration) or not 0 < native_duration <= .05
            or not math.isclose(native_duration / 2e-6, round(native_duration / 2e-6))):
        raise ValueError("native initial interval must be positive, bounded and on both grids")
    A, B = matrix(k, kp, convention, factor)
    rhs = native(k, kp, convention, factor)
    basis = np.eye(12)
    zero = np.zeros(12)
    native_A = np.column_stack([rhs(v, 0.0) for v in basis])
    native_B = rhs(zero, 1.0)
    discrepancy = float(max(np.max(abs(A - native_A)), np.max(abs(B - native_B))))
    eig = np.linalg.eigvals(A)
    real = float(max(eig.real))
    result = dict(
        k1=k,
        k2=1 - k,
        vkp=kp,
        convention=convention,
        normalization_factor=factor,
        printed_Kt=KT_PRINTED,
        effective_numeric_torque_mapping=KT_PRINTED * factor,
        maximum_real_pole_per_s=real,
        fastest_abs_pole_per_s=float(max(abs(eig))),
        matrix_native_max_abs=discrepancy,
        source_100us_rk4_radius=radius(eig, TPWM),
        source_100us_grid_rejected=radius(eig, TPWM) >= 1,
        native_runs=[],
    )
    if real >= 0:
        return result | dict(status="rejected_conditional_continuous_instability")
    if factor != FACTORS[-1]:
        return result | dict(status="stable_poles_only_not_native_selected")
    ref = STEP_RPM * math.tau / 60
    aug = np.zeros((13, 13))
    aug[:12, :12] = A
    aug[:12, 12] = B * ref
    z0 = np.r_[zero, 1.0]
    stride = 0.005
    E = expm(aug * stride)
    state = z0.copy()
    sampled = [state.copy()]
    for _ in range(600):
        state = E @ state
        sampled.append(state.copy())
    display = np.array(sampled)
    speeds = display[:, 1:3] * 60 / math.tau

    def measure(col):
        v = speeds[:, col]
        cross = {}
        for p in (10, 50, 90):
            hits = np.flatnonzero(v >= STEP_RPM * p / 100)
            cross[str(p)] = (
                None
                if len(hits) == 0
                else [max(0, int(hits[0]) - 1) * stride, int(hits[0]) * stride]
            )
        out = dict(
            first_rise_5ms_bracket_s=cross,
            peak_rpm=float(max(v)),
            final_rpm=float(v[-1]),
            tail_peak_to_peak_rpm=float(np.ptp(v[-101:])),
        )
        if source_row is not None:
            # Source display ends around 2.6s after step. Use only the
            # entire uncertain tail-window union on our 5ms reference grid.
            tlo, thi = source_row["source_setting_step_epoch_after_left_s"]
            lower = 2.5 - thi
            upper = 3.0 - tlo
            select = v[math.ceil(lower / stride) : math.floor(upper / stride) + 1]
            out["source_tail_union_reference_grid_window_s"] = [lower, upper]
            out["source_tail_union_reference_sampled_rpm"] = [
                float(min(select)),
                float(max(select)),
            ]
            out["source_tail_union_reference_sampled_peak_to_peak_rpm"] = float(np.ptp(select))
            source = source_row["motor" if col == 0 else "reducer"]
            out["source_crossing_bracket_overlap"] = {
                p: None
                if q is None
                else max(q[0], source["first_rise_s"][p][0])
                <= min(q[1], source["first_rise_s"][p][1])
                for p, q in cross.items()
            }
        return out

    for h in (2e-6, 1e-6):
        rr = radius(eig, h)
        if rr >= 1:
            result["native_runs"].append(dict(step_s=h, status="grid_rejected", native_ticks=0))
            continue
        count = round(native_duration / h)
        every = round(stride / h)
        x = zero.copy()
        err = 0.0
        for n in range(count):
            x = rk4(lambda _t, q: rhs(q, ref), n * h, x, h)
            if (n + 1) % every == 0:
                err = max(err, float(max(abs(x - display[(n + 1) // every, :12]))))
        target = expm(aug * native_duration) @ z0
        result["native_runs"].append(
            dict(
                step_s=h,
                status="completed",
                native_ticks=count,
                radius=rr,
                duration_s=native_duration,
                independent_max_sample_state_abs=err,
                independent_terminal_state_abs=float(max(abs(x - target[:12]))),
                motor_rpm=float(x[1] * 60 / math.tau),
                reducer_rpm=float(x[2] * 60 / math.tau),
            )
        )
    return result | dict(
        status="stable_conditional_refined_native_initial_segment",
        independent_3s_reference=dict(motor=measure(0), reducer=measure(1)),
    )


def run(pdf):
    verify_pdf(pdf)
    rows = source_vectors(pdf)
    cases = [
        evaluate(k, kp, conv, factor, source_row=(rows[WEIGHTS.index(k)] if kp == 15 else None))
        for k, kp in [*((k, 15.0) for k in WEIGHTS), (0.5, 4.0)]
        for conv in ("time_constants", "integral_gains")
        for factor in FACTORS
    ]
    return dict(
        doi=DOI,
        source_sha256=PDF_SHA,
        source_bytes=PDF_BYTES,
        runner_sha256=sha(__file__),
        core_pins=PINS,
        source_fig13_vector_intervals=rows,
        source_axis_time_tick_s=0.005,
        source_caption_vkp=15.0,
        source_body_vkp=4.0,
        source_body_k1=0.5,
        source_caption_fig13c_k1=0.6,
        source_prose_fig13c_k1=0.7,
        source_step_rpm=STEP_RPM,
        source_body_command_color="pink",
        source_vector_command_color="black",
        normalization_units_unknown=True,
        gear_ratio_unknown_reflected_coordinates=True,
        source_printed_Kt=KT_PRINTED,
        source_printed_Kt_unit="0",
        source_pi_convention_unknown=True,
        source_raw_waveform_unavailable=True,
        source_closed_loop_acceptance=False,
        independent_hardware_acceptance=False,
        source_rk4_step_not_specified=True,
        source_continuous_transfer_chain=True,
        conditional_factors=list(FACTORS),
        native_refined_initial_only=True,
        reference_3s_only_not_native=True,
        independent_vector_aperture_pt=1.2,
        source_vector_not_raw_samples=True,
        conditions=cases,
    )


def publish(pdf, output, verify_only=False):
    source = Path(pdf).absolute()
    if source.resolve() != source or not source.is_file():
        raise ValueError("canonical source required")
    with output_directory(output) as (p, fd):
        if p.is_relative_to(source.parent):
            raise ValueError("output outside source directory required")
        try:
            existing = os.stat(p.name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            existing = None
        if verify_only:
            if (
                existing is None
                or not stat.S_ISREG(existing.st_mode)
                or existing.st_size > 1024 * 1024
            ):
                raise ValueError("existing regular result required")
        elif existing is not None:
            raise FileExistsError("output already exists")
        raw = (json.dumps(run(source), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        _same_parent(p, fd)
        if verify_only:
            rf = os.open(p.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(rf, "rb") as stream:
                current = os.fstat(stream.fileno())
                if (
                    not stat.S_ISREG(current.st_mode)
                    or current.st_size != len(raw)
                    or (current.st_dev, current.st_ino) != (existing.st_dev, existing.st_ino)
                    or stream.read(len(raw) + 1) != raw
                ):
                    raise ValueError("existing result differs")
            _same_parent(p, fd)
            return
        tmp = ".xiang-step-stage-" + secrets.token_hex(16)
        f = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, 0o600, dir_fd=fd)
        try:
            with os.fdopen(f, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            _same_parent(p, fd)
            os.link(tmp, p.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(tmp, dir_fd=fd)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.pdf, a.output, a.verify_only)


if __name__ == "__main__":
    main()
