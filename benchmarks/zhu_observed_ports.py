"""Zhu review: conditional structural observations and unobserved input families."""

import argparse
import hashlib
import json
import math
import os
import secrets
import stat
from fractions import Fraction
from pathlib import Path

import numpy as np

from benchmarks import jakobeit_stratified as atom

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.1109/ACCESS.2021.3072959"
PINS = {
    "docs/zhu-observed-ports.md":
        "d6392d2e7060a7a775a15e38c13516c5b98ef06341f1cfdfa66826626b5da09c",
    "examples/paper/cd_zhu.md":
        "2deed2cd968c3f65021369e0ecc15e20a2bbfbb61ea3d1f4be09c0282441cd31",
    "benchmarks/cd_zhu.py":
        "fc6bcf5bfa26c459d69bb1c6f94ff92730a50e5cd925feb2690352d4a23fada9",
    "benchmarks/cd3_zhu.py":
        "368cb1bc6411b4403b91c429e5c57f543d10cedfc1e72d6b6b827551b73a45fd",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
}
# Deliberately new, finite steady-state conditional witnesses, no prior experiment replay.
PTS = ((0, 2, 200), (3, 4, 600), (-3, 4, 400), (4, -3, -300))
SCALE = np.array([0.1, 0.001, 0.001, 0.01])
PARAM = np.array([0.2, 0.0005, 0.0007, 0.014])
LABELS = ("R", "Ld", "Lq", "psi")
MODES = (
    "both_terminal",
    "d_terminal_q_unobserved",
    "radial_unknown_each",
    "dq_unknown_each",
    "dq_unknown_each_measured_torque",
    "dq_unknown_each_unknown_load",
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact_rank(mat):
    a = [[Fraction(int(v)) for v in row] for row in mat]
    if not a:
        return 0
    r = 0
    for j in range(len(a[0])):
        k = next((i for i in range(r, len(a)) if a[i][j]), None)
        if k is None:
            continue
        a[r], a[k] = a[k], a[r]
        divisor = a[r][j]
        a[r] = [v / divisor for v in a[r]]
        for i in range(r + 1, len(a)):
            if a[i][j]:
                f = a[i][j]
                a[i] = [v - f * u for v, u in zip(a[i], a[r], strict=True)]
        r += 1
        if r == len(a):
            break
    return r


def matrices(mode):
    if mode not in MODES:
        raise ValueError("unknown observation contract")
    rows = []
    null = []
    # unknown dq and unknown mechanical load each have independent local nuisance.
    # torque row is a measured independent channel only in its explicit mode.
    k = {
        "both_terminal": 0,
        "d_terminal_q_unobserved": 1,
        "radial_unknown_each": 1,
        "dq_unknown_each": 2,
        "dq_unknown_each_measured_torque": 2,
        "dq_unknown_each_unknown_load": 3,
    }[mode]
    t = mode.endswith(("measured_torque", "unknown_load"))
    for h, (d, q, w) in enumerate(PTS):
        a = np.array([[d, 0, -w * q, 0], [q, w * d, 0, w]], int)
        if t:
            # 1.5*p=6 with 4 pole pairs.
            a = np.vstack((a, [0, 6 * d * q, -6 * d * q, 6 * q]))
        b = np.zeros((len(a), k * len(PTS)), int)
        if mode == "d_terminal_q_unobserved":
            b[:, k * h] = [0, 1]
        elif mode == "radial_unknown_each":
            b[:, k * h] = [d, q]  # proportional to unknown radial voltage / |i|.
        elif k >= 2:
            b[0, k * h] = 1
            b[1, k * h + 1] = 1
            if k == 3:
                b[2, k * h + 2] = -1  # unobserved opposing load torque.
        rows.extend(a)
        null.extend(b)
    return np.array(rows, int), np.array(null, int)


def structural(mode):
    a, n = matrices(mode)
    joint = np.column_stack((a, n))
    rn = exact_rank(n)
    re = exact_rank(joint) - rn
    # Independently project the scaled motor columns orthogonally off the nuisance range.
    if n.shape[1]:
        u, s, _ = np.linalg.svd(n.astype(float), full_matrices=False)
        rn_num = int((s > 1e-10 * s[0]).sum())
        projected = (np.eye(n.shape[0]) - u[:, :rn_num] @ u[:, :rn_num].T) @ (a * SCALE)
    else:
        rn_num = 0
        projected = a * SCALE
    sp = np.linalg.svd(projected, compute_uv=False)
    rnum = int((sp > 1e-9 * max(1.0, float(np.linalg.norm(a * SCALE, 2)))).sum())
    if (rnum, rn_num) != (re, rn):
        raise ValueError("exact elimination and orthogonal projection differ")
    # Exact choice of null direction(s) in physical parameter order.
    dirs = {
        "both_terminal": (),
        "d_terminal_q_unobserved": ((0, 1, 0, 0), (0, 0, 0, 1)),
        "radial_unknown_each": ((1, 0, 0, 0),),
        "dq_unknown_each": tuple(np.eye(4, dtype=int)),
        "dq_unknown_each_measured_torque": ((1, 0, 0, 0), (0, 1, 1, 0)),
        "dq_unknown_each_unknown_load": tuple(np.eye(4, dtype=int)),
    }[mode]
    if len(dirs) != 4 - re:
        raise ValueError("incomplete stated null basis")
    residuals = []
    for v in dirs:
        v = np.array(v) * SCALE
        # Common L direction uses identical scale (1mH) for d and q.
        residuals.append(float(np.max(abs((projected / SCALE) @ v))))
    if max(residuals, default=0) > 1e-8:
        raise ValueError("declared null direction not eliminated")
    return dict(
        mode=mode,
        measurement_rows=len(a),
        nuisance_columns=n.shape[1],
        nuisance_rank=rn,
        augmented_rank=exact_rank(joint),
        motor_rank=re,
        projection_rank=rnum,
        projected_singular_values=sp.tolist(),
        null_basis_scaled_parameters=[list(map(int, v)) for v in dirs],
        null_projection_max=max(residuals, default=0.0),
    )


def counterexample(mode, dp):
    a, n = matrices(mode)
    # Null nuisance shift must match observation exactly; choose positive nominal radial
    # amplitude .4 V at each point and a positive load offset for mechanical nuisance.
    x = np.zeros(n.shape[1])
    if mode == "radial_unknown_each":
        x = np.array([0.4 / math.hypot(d, q) for d, q, _ in PTS])
    if mode == "dq_unknown_each_unknown_load":
        x[2::3] = (a @ PARAM)[2::3]  # Exact steady balance, zero known viscous term.
    shift = np.linalg.lstsq(n, -a @ dp, rcond=None)[0] if n.shape[1] else np.empty(0)
    before = a @ PARAM + n @ x
    after = a @ (PARAM + dp) + n @ (x + shift)
    residual = float(max(abs(before - after)))
    if residual > 1e-11 or min(PARAM + dp) <= 0:
        raise ValueError("explicit positive parameter counterexample failed")
    rec = dict(
        mode=mode,
        initial_params=PARAM.tolist(),
        alternate_params=(PARAM + dp).tolist(),
        nuisance_initial=x.tolist(),
        nuisance_alternate=(x + shift).tolist(),
        max_observation_difference=residual,
    )
    if mode == "radial_unknown_each":
        amp = np.array([math.hypot(d, q) for d, q, _ in PTS])
        rec["initial_radial_amplitudes_V"] = (x * amp).tolist()
        rec["alternate_radial_amplitudes_V"] = ((x + shift) * amp).tolist()
        if min(rec["alternate_radial_amplitudes_V"]) <= 0:
            raise ValueError("radial counterexample unexpectedly changed polarity")
    if mode == "dq_unknown_each_unknown_load":
        rec["initial_load_torque_Nm"] = x[2::3].tolist()
        rec["alternate_load_torque_Nm"] = (x+shift)[2::3].tolist()
        rec["max_mechanical_balance_observation_Nm"] = float(
            max(abs(before[2::3]).max(),abs(after[2::3]).max()))
        if rec["max_mechanical_balance_observation_Nm"] > 1e-11:
            raise ValueError("steady mechanical balance is not zero")
    return rec


def replay():
    for rel, pin in PINS.items():
        p = ROOT / rel
        if p.resolve() != p or sha(p.read_bytes()) != pin:
            raise ValueError("reviewed source/dependency differs")
    rows = [structural(k) for k in MODES]
    witnesses = [
        counterexample("d_terminal_q_unobserved", np.array([0, 0.0001, 0, 0.001])),
        counterexample("radial_unknown_each", np.array([0.05, 0, 0, 0])),
        counterexample("dq_unknown_each", np.array([0.05, 0.0001, -0.0001, 0.001])),
        counterexample("dq_unknown_each_measured_torque", np.array([0.05, 0.0001, 0.0001, 0])),
        counterexample("dq_unknown_each_unknown_load", np.array([0.05, 0.0001, -0.0001, 0.001])),
    ]
    return dict(
        doi=DOI,
        schema="oeal.zhu-observed-ports/1",
        runner_sha256=sha(Path(__file__).read_bytes()),
        runtime_pins=PINS,
        source_indexed_review=True,
        source_pdf_binary_verified_this_gate=False,
        source_raw_records_available=False,
        conditional_points=[list(v) for v in PTS],
        parameter_order=list(LABELS),
        parameter_scales=SCALE.tolist(),
        rows=rows,
        witnesses=witnesses,
        native_replayed=False,
        original_controller_applicable=False,
        original_experiment_acceptance=False,
        independent_hardware=False,
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args(argv)
    path = atom.checked_output(a.output, ROOT, a.verify_only)
    with atom.output_directory(path) as fd:
        raw = (json.dumps(replay(), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        atom.checked_output(path, ROOT, a.verify_only)
        atom.same_parent(path, fd)
        if a.verify_only:
            f = os.open(path.name, os.O_NOFOLLOW | os.O_NONBLOCK | os.O_RDONLY, dir_fd=fd)
            with os.fdopen(f, "rb") as stream:
                info = os.fstat(stream.fileno())
                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_size != len(raw)
                    or stream.read(len(raw) + 1) != raw
                ):
                    raise ValueError("exact existing result differs")
            return
        name = ".zhu-ports-stage-" + secrets.token_hex(16)
        stage = os.open(
            name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd
        )
        try:
            atom.write_stage(stage, raw)
            atom.checked_output(path, ROOT, False)
            atom.same_parent(path, fd)
            os.link(name, path.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(name, dir_fd=fd)


if __name__ == "__main__":
    main()
