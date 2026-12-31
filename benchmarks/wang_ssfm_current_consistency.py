"""Wang Fig4 current display vs Eq5 torque consistency, source-scoped only."""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import os
import secrets
import stat
import subprocess
from pathlib import Path

from benchmarks.frontier_wang_ssfm import DOI, PDF_SHA, evaluate, model, reference, source_identity
from benchmarks.qu_source_feedforward import _same_parent, output_directory
from benchmarks.track_e.joint import ideal_joint
from oeal.multiphysics import joint_rhs

ROOT = Path(__file__).resolve().parents[1]
OLD_SHA = "b17b61c4fd14c1d400aac6e787d4e1986d988fcf8adaa979487325df807ed0a0"
FIG_SHA = "0877d359d983daa19899923d76bb96ff17aebbc7dfd8686ef947e10d089a3ed5"
PINS = {
    "benchmarks/frontier_wang_ssfm.py":
        "ecee5ac65d0dbdbfb4066a4d740a753233268cd3c0643e0f436e5301c6efb70c",
    "benchmarks/qu_source_feedforward.py":
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f",
    "benchmarks/track_e/joint.py":
        "f98752260efc878b76cf4d48e84109dae4a3db4aa1e41c87cf1245d42e43d2d0",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/models/__init__.py":
        "e2b59295bde93e12b922876d581058f3fa578d72234d1a7ee72aa74938fbe57d",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/studies.py": "c0c80073b5129969ac97cd3183b1d0db48ccac006130e5cc3c24a4951c194414",
}
PANELS = (
    (0.1, 36, 209, (31, 119, 180)),
    (0.3, 271, 444, (255, 127, 14)),
    (0.5, 505, 679, (44, 160, 44)),
    (1.0, 740, 914, (214, 39, 40)),
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact_inputs(pdf, old):
    pdf, old = Path(pdf).absolute(), Path(old).absolute()
    if pdf.resolve() != pdf or old.resolve() != old or not pdf.is_file() or not old.is_file():
        raise ValueError("canonical exact local inputs required")
    source_identity(pdf)
    if old.stat().st_size != 4497 or sha(old.read_bytes()) != OLD_SHA:
        raise ValueError("prior reviewed Fig5 aggregate does not match")
    for name, pin in PINS.items():
        if sha((ROOT / name).read_bytes()) != pin:
            raise ValueError("pinned implementation differs")
    txt = subprocess.run(
        ["pdftotext", "-f", "5", "-l", "5", "-raw", str(pdf), "-"],
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    ).stdout
    txt = " ".join(txt.split())
    if not all(
        x in txt
        for x in (
            "0.1 rad/s, 0.3 rad/s, 0.5 rad/s, and 1 rad/s",
            "0.25 A",
            "0.3 A",
            "Fig. 4. Current acquisition.",
        )
    ):
        # Supply explicit '-' output: pdftotext must never create a source-local txt file.
        raise ValueError("source Fig4 prose differs")
    obj = json.loads(old.read_bytes())
    if (
        obj["doi"] != DOI
        or obj["source_pdf_sha"] != PDF_SHA
        or obj["full_publication_acceptance"]
        or obj["hardware_acceptance"]
    ):
        raise ValueError("prior reviewed source scope differs")
    return obj


def display(pdf):
    import fitz
    import numpy as np

    with fitz.open(pdf) as doc:
        if len(doc) != 10 or 49 not in {x[0] for x in doc[4].get_images()}:
            raise ValueError("exact Fig4 xref absent")
        p = fitz.Pixmap(doc, 49)
        if (p.width, p.height, p.n, p.alpha) != (1182, 969, 3, 0) or sha(p.samples) != FIG_SHA:
            raise ValueError("exact original RGB bytes differ")
        image = np.frombuffer(p.samples, np.uint8).reshape(969, 1182, 3)
    result = []
    for speed, top, bot, color in PANELS:
        # Verified dark tick peaks for both labelled .300/.200 A anchors.
        for row in (top, bot):
            black = (image[row - 3 : row + 4, 83:96].max(axis=2) < 100).sum(axis=1)
            if int(np.argmax(black)) != 3 or black[3] < 5:
                raise ValueError("expected source axis tick differs")
        crop = image[top - 20 : bot + 20, 150:850].astype(float)
        distance = np.linalg.norm(crop - np.array(color), axis=2)
        bands = []
        for threshold in (20.0, 40.0):
            mask = distance < threshold
            if np.any(mask[[0, -1], :]):
                raise ValueError("colored support clipped by selected y window")
            centers = []
            lows = []
            highs = []
            for column in mask.T:
                y = np.flatnonzero(column) + top - 20
                if not len(y):
                    raise ValueError("source trace column missing; no fill")
                centers.append(float(np.median(y)))
                lows.append(float(min(y)))
                highs.append(float(max(y)))
            if len(centers) != 700:
                raise ValueError("source common interior width differs")

            def interval(ylo, yhi, top, bot):
                # independent tick ±1 px, ink ±2 px. Calibration affine corners.
                cases = [
                    0.3 + (t - y) * 0.1 / (b - t)
                    for t, b, y in itertools.product(
                        (top - 1, top + 1), (bot - 1, bot + 1), (ylo - 2, yhi + 2)
                    )
                ]
                return [min(cases), max(cases)]

            mean = float(np.mean(centers))
            bands.append(
                dict(
                    color_distance=threshold,
                    supported_columns=700,
                    equal_x_center_A=0.3 + (top - mean) * 0.1 / (bot - top),
                    centroid_bound_A=interval(mean, mean, top, bot),
                    visible_ink_bound_A=interval(min(lows), max(highs), top, bot),
                )
            )

        def union(k, bands):
            return [min(x[k][0] for x in bands), max(x[k][1] for x in bands)]

        result.append(
            dict(
                speed_rad_s=speed,
                source_x_window_columns=[150, 849],
                color_thresholds=bands,
                centroid_bound_A=union("centroid_bound_A", bands),
                visible_ink_bound_A=union("visible_ink_bound_A", bands),
            )
        )
    return result


def positive_interval(x):
    if len(x) != 2 or not all(math.isfinite(v) for v in x) or not 0 < x[0] <= x[1]:
        raise ValueError("positive ordered interval required")
    return x


def divide(a, b):
    a, b = positive_interval(a), positive_interval(b)
    return [a[0] / b[1], a[1] / b[0]]


def overlap(a, b):
    return max(a[0], b[0]) <= min(a[1], b[1])


def crosscheck(display_rows, law, torque_rows):
    motor, joint = ideal_joint(1.0, 1.0, 1.0)
    result = []
    for key in ("centroid_bound_A", "visible_ink_bound_A"):
        measured = display_rows[0][key]
        k = divide(torque_rows[0], measured)
        rows = []
        for x, f in zip(display_rows, torque_rows, strict=True):
            v = x["speed_rad_s"]
            current = x[key]
            if f is None:
                rows.append(dict(speed_rad_s=v, status="prior_source_display_value_unavailable"))
                continue
            training = v == .1
            # The calibration current and torque are correlated with K=f/i.
            # At the training point, the ratio is exactly one by definition,
            # and torque residual exactly zero, not an independent interval.
            prediction = list(current) if training else divide(f, k)
            residual = [0., 0.] if training else [k[0] * current[0] - f[1],
                                                    k[1] * current[1] - f[0]]
            # Torque-port identity at zero elastic strain, equal shaft speeds;
            # dummy inertia 1 kg m² only converts acceleration back to Nm.
            checks = []
            corners = (
                ((fc/ic, ic, fc) for ic, fc in itertools.product(current, f))
                if training else itertools.product(k, current, f)
            )
            for kc, ic, fc in corners:
                net = kc * ic - fc
                dx = joint_rhs([0.0, v, 0.0, v], motor, joint, net, 0.0)
                checks.append(abs(dx[1] * motor.inertia_kg_m2 - net))
            rows.append(
                dict(
                    speed_rad_s=v,
                    status="training" if training else "conditional_holdout",
                    torque_interval_numeric=f,
                    predicted_current_A=prediction,
                    source_current_A=current,
                    current_interval_overlap=overlap(prediction, current),
                    required_Kt_numeric_interval=divide(f, current),
                    source_current_ratio=[1., 1.] if training else divide(current, measured),
                    model_torque_ratio=[1., 1.] if training else divide(f, torque_rows[0]),
                    torque_residual_numeric=residual,
                    zero_torque_residual_possible=residual[0] <= 0 <= residual[1],
                    native_torque_port_probes=len(checks),
                    native_torque_identity_max=max(checks),
                )
            )
        result.append(
            dict(
                law=law,
                current_bound_kind=key,
                training_speed_rad_s=0.1,
                conditional_Kt_numeric_interval=k,
                rows=rows,
            )
        )
    return result


def run(pdf, old):
    prior = exact_inputs(pdf, old)
    measured = display(pdf)
    compiled = model()
    source_torque = []
    compiler_err = []
    for x in measured:
        v = x["speed_rad_s"]
        independent = reference(v)
        got = evaluate(compiled, v, kt=1.0)
        compiler_err.extend([abs(got["torque"] - independent), abs(got["ic"] - independent)])
        source_torque.append([independent, independent])
    old_display = prior["source_display"]
    slope, intercept = old_display["plot_tail_slope"], old_display["plot_tail_intercept"]
    tail = [[intercept + slope * x["speed_rad_s"]] * 2 for x in measured]
    known = {x["plot_speed"]: x["fitted_display"] for x in old_display["samples"]}
    direct = [known.get(x["speed_rad_s"]) for x in measured]
    return dict(
        doi=DOI,
        source_sha256=PDF_SHA,
        source_fig4_rgb_sha256=FIG_SHA,
        prior_fig5_aggregate_sha256=OLD_SHA,
        runner_sha256=sha(Path(__file__).read_bytes()),
        core_pins=PINS,
        source_display=measured,
        compiler_eq2_3_5_max_error=max(compiler_err),
        old_fig5_tail_numeric_slope=slope,
        old_fig5_tail_numeric_intercept=intercept,
        old_fig5_tail_fit_domain_min=0.5,
        old_fig5_tail_low_speed_extrapolated=True,
        prior_fig5_direct_display_missing_speed_rad_s=0.3,
        reviews=[
            *crosscheck(measured, "literal_table_angular_numeric", source_torque),
            *crosscheck(measured, "prior_fig5_linear_tail_extrapolation_numeric", tail),
            *crosscheck(measured, "prior_fig5_direct_red_display_numeric", direct),
        ],
        native_torque_port_only=True,
        dummy_inertia_not_source=True,
        source_Kt_unknown=True,
        source_current_phase_amplitude_convention_unknown=True,
        source_speed_frame_unknown=True,
        source_friction_parameter_units_ambiguous=True,
        source_no_load_constant_speed_assumed=True,
        source_centroid_not_raw_sample_mean=True,
        source_visible_range_not_full_measurement=True,
        source_fig4_fig5_may_share_data=True,
        source_holdout_model_only_not_author_split=True,
        no_source_gait_or_dynamic_reproduction=True,
        original_scientific_acceptance=False,
        independent_hardware_acceptance=False,
    )


def stage_bytes(stream, raw):
    if stream.write(raw) != len(raw):
        raise OSError("short staged result write")
    stream.flush()
    os.fsync(stream.fileno())


def publish(pdf, old, output, *, verify_only=False):
    pdf, old = Path(pdf).absolute(), Path(old).absolute()
    if pdf.resolve() != pdf or old.resolve() != old or not pdf.is_file() or not old.is_file():
        raise ValueError("canonical source inputs required")
    with output_directory(output) as (p, fd):
        if p.is_relative_to(pdf.parent) or p == old:
            raise ValueError("output must be separate from source inputs")
        try:
            existing = os.stat(p.name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            existing = None
        if verify_only:
            if existing is None or not stat.S_ISREG(existing.st_mode) or existing.st_size > 1048576:
                raise ValueError("existing bounded regular result required")
        elif existing is not None:
            raise FileExistsError("output already exists")
        raw = (json.dumps(run(pdf, old), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        _same_parent(p, fd)
        if verify_only:
            f = os.open(p.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(f, "rb") as stream:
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
        tmp = ".wang-fig4-stage-" + secrets.token_hex(16)
        f = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, 0o600, dir_fd=fd)
        try:
            with os.fdopen(f, "wb") as stream:
                stage_bytes(stream, raw)
            _same_parent(p, fd)
            os.link(tmp, p.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(tmp, dir_fd=fd)


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--pdf", type=Path, required=True)
    a.add_argument("--prior-fig5", type=Path, required=True)
    a.add_argument("--output", type=Path, required=True)
    a.add_argument("--verify-only", action="store_true")
    p = a.parse_args()
    publish(p.pdf, p.prior_fig5, p.output, verify_only=p.verify_only)


if __name__ == "__main__":
    main()
