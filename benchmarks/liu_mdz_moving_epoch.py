"""Source-scoped moving-epoch single-shunt current reconstruction, Liu Machines 2026."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import secrets
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

DOI = "10.3390/machines14080896"
PDF_SHA = "595eeae9cb4e108b60e087322e7ae5fde7acfa433f02f0e730d57b3ca298f4bd"
PDF_BYTES = 7377761
CORE = {
    "benchmarks/frontier_liu_mdz.py": (
        "826703d5bd55993e49a4bc2d656fe7f73c65c356761cb114387eac0f7957164c"
    ),
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": (
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078"
    ),
    "src/oeal/current_control.py": (
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2"
    ),
    "src/oeal/transforms.py": ("2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0"),
    "src/oeal/multiphysics.py": (
        "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
    ),
    "src/oeal/models/pmsm.py": ("494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"),
}
R, LD, LQ, FLUX, P, TS = 0.425, 0.0078, 0.0105, 0.12475, 5, 1e-4
BUS = 150.0
# conditional controller, NOT author PI
BW = math.tau * 300.0
CASES = (
    ("IDCS", "oracle"),
    ("IDCS", "lifted"),
    ("IDCS", "mixed"),
    ("IDCS", "stale_angle"),
    ("IDCS", "model_mismatch"),
    ("RACS", "oracle"),
    ("RACS", "lifted"),
    ("RACS", "mixed"),
    ("RACS", "hold_omitted"),
    ("RACS", "model_mismatch"),
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_core(pdf):
    p = Path(pdf).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked Liu PDF required")
    if sha(p.read_bytes()) != PDF_SHA:
        raise ValueError("Liu PDF identity differs")
    root = Path(__file__).resolve().parents[1]
    for name, digest in CORE.items():
        q = root / name
        if q.resolve() != q or sha(q.read_bytes()) != digest:
            raise ValueError("Liu core identity differs")


def phase_row(switch, theta):
    """Independent physical balanced phase projection, no OEAL transform reused."""
    import numpy as np

    angles = theta + np.array([0.0, -math.tau / 3, math.tau / 3])
    return np.array([np.dot(switch, np.cos(angles)), -np.dot(switch, np.sin(angles))])


def affine(voltage, t, h, w, model, theta_offset=0.0):
    """Independent exact fixed-speed stationary-hold lift via augmented exp series.

    [id,iq,cos(theta),sin(theta),1]; no OEAL derivative, RK or transform.
    """
    import numpy as np

    r, ld, lq, psi = model
    a, b = voltage
    if (
        h < 0
        or not all(math.isfinite(v) for v in (*model, t, h, w, a, b, theta_offset))
        or min(model) <= 0
    ):
        raise ValueError("invalid hold domain")
    mat = np.array(
        [
            [-r / ld, w * lq / ld, a / ld, b / ld, 0.0],
            [-w * ld / lq, -r / lq, b / lq, -a / lq, -w * psi / lq],
            [0.0, 0.0, 0.0, -w, 0.0],
            [0.0, 0.0, w, 0.0, 0.0],
            [0.0, 0.0, 0.0, 0.0, 0.0],
        ]
    )
    # Scaling and squaring with fixed-order Taylor to make high voltage units safe.
    m = mat * h
    n = max(0, math.ceil(math.log2(max(1.0, np.linalg.norm(m, ord=np.inf)))))
    m /= 2**n
    result = term = np.eye(5)
    for k in range(1, 25):
        term = term @ m / k
        result = result + term
    for _ in range(n):
        result = result @ result
    th = w * t + theta_offset
    return result[:2, :2], result[:2, 2:] @ np.array([math.cos(th), math.sin(th), 1.0])


def reconstruct(observations):
    import numpy as np

    if len(observations) != 2:
        raise ValueError("two independent active samples required")
    rows = np.array([v[0] for v in observations])
    z = np.array([v[1] for v in observations])
    if (
        rows.shape != (2, 2)
        or z.shape != (2,)
        or not np.all(np.isfinite(rows))
        or not np.all(np.isfinite(z))
    ):
        raise ValueError("invalid sample observation domain")
    sv = np.linalg.svd(rows, compute_uv=False)
    if sv[-1] < 1e-6 or sv[0] / sv[-1] > 10:
        raise ValueError("sample observation rank/condition guard")
    return np.linalg.solve(rows, z), float(sv[0] / sv[-1])


def run_case(rpm, mode, branch, *, bus=BUS, count=400):
    import numpy as np

    from benchmarks import frontier_liu_mdz as old
    from benchmarks.reproduce_hu_fscd import advance_electrical
    from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
    from oeal.models.pmsm import MotorParameters
    from oeal.transforms import inverse_clarke, inverse_park, park

    if rpm not in (150, 1000) or (mode, branch) not in CASES or bus <= 0 or count < 4:
        raise ValueError("case outside declared benchmark domain")
    w = rpm * math.tau * P / 60
    nominal = (R, LD, LQ, FLUX)
    model = (2 * R, 0.5 * LD, 1.5 * LQ, 0.8 * FLUX) if branch == "model_mismatch" else nominal
    # bus not given; no voluntary nonphysical clipping of source-speed EMF.
    if w * FLUX >= bus / math.sqrt(3):
        return dict(
            rpm=rpm,
            mode=mode,
            branch=branch,
            bus_V=bus,
            completed=0,
            rejected="EMF outside declared circular linear limit",
        )
    motor = MotorParameters(*nominal, P, 0.0009)
    pi = CurrentPIParameters(LD * BW, R * BW, LQ * BW, R * BW, bus / math.sqrt(3), 4.0, BW)
    state = CurrentPIState()
    compiled = old.recurrence()
    debt = compiled.initial_state
    x = np.array([0.0, 1.0])
    y = x.copy()
    estimate = x.copy()
    pending = None
    last_omitted = False
    max_ref = max_cmp = max_cond = max_vbalance = max_mixed_gap = 0.0
    max_vport = max_rot_pair = 0.0
    all_aperture = []
    metrics = []
    errors = []
    skipped_errors = []
    measured_errors = []
    n_sample = n_skip = n_segments = n_halves = n_clips = n_mdz = 0
    rejected = None
    for k in range(count):
        t = k * TS
        theta = w * t
        target_q = (
            1.0 if k < count // 3 else 3.0
        )  # source 2 A load-current step; dq interpretation conditional.
        if pending is not None:
            command, original, first = pending
            pending = None
            measured = False
            max_vbalance = max(max_vbalance, float(np.linalg.norm(first + command - 2 * original)))
            rotated = np.array(inverse_park(*original, w * TS))
            max_rot_pair = max(
                max_rot_pair, float(np.linalg.norm(first + command - original - rotated))
            )
            n_skip += 1
        else:
            elapsed = 2 * TS if mode == "RACS" and k > 0 and last_omitted else TS
            out = current_control_step(
                pi,
                state,
                reference_d_a=0.0,
                reference_q_a=target_q,
                measured_d_a=float(estimate[0]),
                measured_q_a=float(estimate[1]),
                period_s=elapsed,
                feedforward_d_v=-w * LQ * estimate[1],
                feedforward_q_v=w * (LD * estimate[0] + FLUX),
            )
            state = out.next_state
            n_clips += int(out.voltage_limited)
            original = np.array(inverse_park(out.vd_v, out.vq_v, theta)) / bus
            requested = (
                original + np.array([debt["ea"], debt["eb"]]) if mode == "IDCS" else original
            )
            if not old.allowed(requested):
                rejected = "compensated target outside ideal hexagon"
                break
            command = old.map_near(requested)
            ports = dict(
                ra=float(original[0]),
                rb=float(original[1]),
                na=float(command[0]),
                nb=float(command[1]),
            )
            result = compiled.step(ports, debt)
            if mode == "IDCS":
                next_debt = np.array([result["state"]["ea"], result["state"]["eb"]])
                max_cmp = max(max_cmp, float(np.linalg.norm(next_debt - (requested - command))))
                debt = result["state"]
            elif not old.allowed(original, measured=True):
                n_mdz += 1
                second = np.array([result["outputs"]["seconda"], result["outputs"]["secondb"]])
                max_cmp = max(max_cmp, float(np.linalg.norm(second - (2 * original - command))))
                if not old.allowed(second):
                    rejected = "RACS second outside ideal hexagon"
                    break
                pending = (second, original, command)
            measured = True
        if not old.allowed(command, measured=measured):
            rejected = "unusable sampling or voltage command"
            break
        # actual native, independent true reference, and independent affine
        # assumed observer model propagated through each physical dwell.
        start = x.copy()
        M = np.eye(2)
        c = np.zeros(2)
        obs = []
        raw = []
        centered = None
        Mc = np.eye(2)
        cc = np.zeros(2)
        after_center = False
        local = 0.0
        volts = np.zeros(2)
        apertures = []
        offset = -w * TS if branch == "stale_angle" else 0.0
        for vector, duty in old.sequence(command):
            h = max(0.0, duty) * TS
            if h <= 1e-14:
                continue
            n_segments += 1
            u = bus * old.V[vector]
            volts += u * h
            for part in range(2):
                dt = h / 2
                time = t + local
                x = advance_electrical(SimpleNamespace(w=w, h=dt), motor, x, time, *u, 4)
                A, b = affine(u, time, dt, w, nominal)
                y = A @ y + b
                max_ref = max(max_ref, float(np.max(np.abs(x - y))))
                A, b = affine(u, time, dt, w, model, offset)
                M, c = A @ M, A @ c + b
                if after_center:
                    Mc, cc = A @ Mc, A @ cc + b
                local += dt
                n_halves += 1
                if part == 0 and vector not in (0, 7) and local < TS / 2 - 1e-12 and measured:
                    apertures.append(local)
                    theta_sample = w * (t + local)
                    phase = np.array(inverse_clarke(*inverse_park(*x, theta_sample)))
                    z = float(np.dot(old.STATES[vector], phase))
                    true_row = phase_row(old.STATES[vector], theta_sample)
                    max_mixed_gap = max(max_mixed_gap, abs(z - float(true_row @ x)))
                    row = phase_row(old.STATES[vector], theta_sample + offset)
                    obs.append((row @ M, z - float(row @ c)))
                    raw.append((old.STATES[vector], z))
                if abs(local - TS / 2) < 1e-10:
                    centered = x.copy()
                    after_center = True
        max_vport = max(max_vport, float(np.linalg.norm(volts / TS - bus * command)))
        if abs(local - TS) > 1e-10 or centered is None or max_vport > 1e-8:
            raise ValueError("invalid physical dwell timing")
        if measured:
            if len(apertures) != 2 or apertures[1] <= apertures[0]:
                raise ValueError("invalid sampling aperture order")
            all_aperture.append(apertures[1] - apertures[0])
            initial, condition = reconstruct(obs)
            max_cond = max(max_cond, condition)
            if branch in ("mixed",):
                abc = np.linalg.solve(
                    np.array([raw[0][0], raw[1][0], [1, 1, 1]]), [raw[0][1], raw[1][1], 0.0]
                )
                # Independent Clarke then declared center frame, transport to end.
                ab = (abc[0], (abc[1] - abc[2]) / math.sqrt(3))
                estimate = Mc @ np.array(park(*ab, w * (t + TS / 2))) + cc
            elif branch == "oracle":
                estimate = x.copy()
            else:
                estimate = M @ initial + c
            n_sample += 2
            measured_errors.append(float(np.linalg.norm(estimate - x)))
        else:
            # Comparison branch explicitly holds stale dq state across omitted cycle.
            if branch == "oracle":
                estimate = x.copy()
            elif branch != "hold_omitted":
                estimate = M @ estimate + c
            skipped_errors.append(float(np.linalg.norm(estimate - x)))
        last_omitted = not measured
        errors.append(float(np.linalg.norm(estimate - x)))
        metrics.append([float(x[0]), float(x[1] - target_q)])
        if not np.all(np.isfinite(x)) or np.linalg.norm(x) > 12.0:
            rejected = "conditional overcurrent/divergence guard"
            break
        if not np.all(np.isfinite(start)):
            raise ValueError("non-finite native start")

    # Never hide rejected prefixes, and no held-out author data inferred.
    def rms(values):
        return float(np.sqrt(np.mean(np.square(values)))) if len(values) else None

    return dict(
        rpm=rpm,
        mode=mode,
        branch=branch,
        bus_V=bus,
        completed=len(metrics),
        rejected=rejected,
        samples=n_sample,
        omitted_cycles=n_skip,
        mdz_pairs_chosen=n_mdz,
        pwm_segments=n_segments,
        half_holds=n_halves,
        pi_clips=n_clips,
        reconstruction_rms_A=rms(errors),
        measured_epoch_rms_A=rms(measured_errors),
        omitted_epoch_rms_A=rms(skipped_errors),
        max_reconstruction_error_A=max(errors, default=None),
        dq_tracking_rms_A=[rms(np.array(metrics)[:, j]) for j in range(2)] if metrics else None,
        max_native_independent_A=max_ref,
        max_compiler_pu=max_cmp,
        max_observation_condition=max_cond,
        max_phase_projection_A=max_mixed_gap,
        max_frozen_pair_debt_pu=max_vbalance,
        max_same_dq_rotating_pair_debt_pu=max_rot_pair,
        max_stationary_dwell_mean_error_V=max_vport,
        aperture_separation_s=[min(all_aperture), max(all_aperture)] if all_aperture else None,
        pending_unexecuted_pair=pending is not None,
    )


def run(pdf):
    source_core(pdf)
    rows = [
        run_case(rpm, *case, count=800 if rpm == 150 else 400)
        for rpm in (150, 1000)
        for case in CASES
    ]
    rows.append(run_case(1000, "IDCS", "lifted", bus=48.0))
    return dict(
        schema="oeal.source-scoped-liu-mdz-moving/1",
        doi=DOI,
        source_pdf_sha256=PDF_SHA,
        source_pdf_bytes=PDF_BYTES,
        code_sha256=sha(Path(__file__).read_bytes()),
        core_sha256=CORE,
        author_context={
            "speed_rpm": [150, 1000],
            "load_current_A": 1.0,
            "transient_load_change_A": 2.0,
            "Table4_rms_A": [0.69873, 0.22409, 0.21316, 0.16701],
            "Table5_rms_A": [0.23009, 0.50869, 0.18586, 0.17297],
            "Table3": [R, LD, LQ, FLUX, P, TS, 2e-6, 1e-6],
            "xblind": 0.08,
        },
        assumptions={
            "bus_V": BUS,
            "q_ref_A": [1.0, 3.0],
            "pi_bandwidth_rad_s": BW,
            "fixed_speed": True,
            "ideal_switches": True,
            "midpoint_first_half": True,
            "no_ADC_raw_or_author_gains": True,
            "RACS_omission_PI_updates": False,
            "command_selected_at_period_start_no_additional_compute_delay": True,
            "oracle_true_end_current_is_nondeployable": True,
            "lifted_observer_is_new_conditional_diagnostic_not_author_algorithm": True,
        },
        cases=rows,
        scientific_acceptance=False,
        independent_hardware=False,
    )


@contextmanager
def output_directory(path):
    p = Path(path).absolute()
    if ".." in p.parts or not p.name:
        raise ValueError("fresh normalized output required")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(p.anchor, flags)
    try:
        for part in p.parent.parts[1:]:
            nxt = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = nxt
        yield p, fd
    finally:
        os.close(fd)


def publish(pdf, output):
    with output_directory(output) as (p, fd):
        try:
            os.stat(p.name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise FileExistsError("output already exists")
        raw = (json.dumps(run(pdf), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        tmp = ".liu-mdz-moving-stage-" + secrets.token_hex(16)
        stage = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            with os.fdopen(stage, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            with output_directory(p) as (_, check):
                a, b = os.fstat(fd), os.fstat(check)
                if (a.st_dev, a.st_ino) != (b.st_dev, b.st_ino):
                    raise ValueError("output parent changed")
                os.link(tmp, p.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(tmp, dir_fd=fd)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", required=True)
    p.add_argument("--output", required=True)
    args = p.parse_args()
    publish(args.pdf, args.output)


if __name__ == "__main__":
    main()
