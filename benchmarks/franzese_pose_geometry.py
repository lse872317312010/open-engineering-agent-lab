"""Franzese Panda3 six original pose files: conditional SE(3) geometry binding."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import os
import secrets
import stat
from pathlib import Path

import numpy as np

from benchmarks import frontier_franzese_mukca as prior
from benchmarks.qu_source_feedforward import _same_parent, output_directory

ROOT = Path(__file__).resolve().parents[1]
METADATA_PINS = {
    "LICENSE": (
        "5c99e58fd6214f2f23ae975bfc69eacd90fcc9430945545494c29b01ad0e7338",
        "a6474d41805d26eb8bb394524c887d2d71257a37",
    ),
    "data/README.md": (
        "47eae7c0467f089d6a4d944afe51e20d727af523ff63f4c319a7c4c023911974",
        "45c307d3291f9770d2071a8cfcc237347bc8552e",
    ),
}
POSE_PINS = {
    "data/panda_3/front/hole_0_pose.csv": (
        "fba614d3b81192de21eede92645df5fe170d3c1acc1f222bb60c88872a2ecf5c",
        "acbd4d636d1d116913f9c26bf9bf4fdbed006d21",
    ),
    "data/panda_3/front/hole_1_pose.csv": (
        "f68883bc5a9d023327e5a66b70a925d6533ffd3667c9588d214e0db888a6620c",
        "37a3897ec2ef9366317de9e10fc7062f77a1c8c8",
    ),
    "data/panda_3/left/hole_0_pose.csv": (
        "572c452f16aeee4cd3fad582f932269e7c5a0a5fd4601c2b7674b1c9008308df",
        "b1a8c2a732e1ea03fcaed57ea83f59f12dbf5136",
    ),
    "data/panda_3/left/hole_1_pose.csv": (
        "edbad9705fa67f08cb561ff0276a915c840f390f38f187084db1fa584cac60c5",
        "26a673172c0c5d566f431a76ecbfeda4f198b24a",
    ),
    "data/panda_3/right/hole_0_pose.csv": (
        "c7bb7222a7dba78d687617a3b0b05519ca9420794e525eda0316b2fcb3d6cb05",
        "5f2d46ce650f4544b044508a2c2aae032fe8527c",
    ),
    "data/panda_3/right/hole_1_pose.csv": (
        "a3fadc80e6dc6718c7331f3c216a3a86d30ff3340c68dccdc5c2d5cb4df372bb",
        "5faf11d3f0021788c3264b44405d6076ba4a1020",
    ),
}
PINS = {
    "benchmarks/frontier_franzese_mukca.py": (
        "8b7beab00eb628a02b40bd505437acb4a48516e6ce33de1814c6a8ed74ae4ecb"
    ),
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
    "benchmarks/frontier_qu_double_position.py": (
        "f5d2995dd5b9b3b5ddc3bcdfc32d18fefea69aa83a62ffd43e4429d413b79917"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": (
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078"
    ),
}
# Declared before inspection of complete pairing. Sensitivities not tuned to maximize matches.
TOLS = ((0.0001, 0.001), (0.00001, 0.0001))
FRAMES = ("panda_joint8", "panda_hand_joint", "panda_hand_tcp_joint", "ball_joint")
TCP = FRAMES[2]
KINDS = {"nominal": "urdf/panda.urdf", "calibrated": "calibrated_urdf/panda_3/panda.urdf"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def assets(root):
    root = Path(root).absolute()
    if not root.is_dir() or root.resolve() != root:
        raise ValueError("canonical Franzese author root required")
    a = prior.verified_assets(root)
    for name, (digest, blob) in (POSE_PINS | METADATA_PINS).items():
        p = root / name
        if p.resolve() != p or not p.is_file() or p.stat().st_size > 1024 * 1024:
            raise ValueError("missing or linked original pose file")
        data = p.read_bytes()
        if (
            sha(data) != digest
            or hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() != blob
        ):
            raise ValueError("original pose asset differs")
        a[name] = data
    for name, digest in PINS.items():
        p = ROOT / name
        if p.resolve() != p or not p.is_file() or sha(p.read_bytes()) != digest:
            raise ValueError("Franzese native code differs")
    return a


def load_pose(raw):
    a = np.loadtxt(io.BytesIO(raw), delimiter=",")
    if a.ndim != 2 or a.shape[1] != 7 or not np.isfinite(a).all() or not 10 <= len(a) <= 100:
        raise ValueError("unexpected pose-like CSV")
    norms = np.linalg.norm(a[:, 3:], axis=1)
    if not np.all(abs(norms - 1) < 0.001):
        raise ValueError("quaternion magnitude outside normalization assumption")
    return a


def quat_matrix(q, order):
    q = np.asarray(q, dtype=float)
    if q.shape != (4,) or not np.isfinite(q).all():
        raise ValueError("invalid quaternion")
    if order == "xyzw":
        q = np.r_[q[3], q[:3]]
    elif order != "wxyz":
        raise ValueError("unknown quaternion order")
    n = np.linalg.norm(q)
    if q.shape != (4,) or not np.isfinite(q).all() or abs(n - 1) > 0.001:
        raise ValueError("invalid quaternion")
    w, x, y, z = q / n
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
            [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
            [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)],
        ]
    )


def axis_rotation(angle, axis):
    # Independent reference: compose elementary axis rotations, not prior RPY formula.
    c, s = math.cos(angle), math.sin(angle)
    a = np.eye(3)
    i, j = (axis + 1) % 3, (axis + 2) % 3
    a[i, i] = a[j, j] = c
    a[i, j] = -s
    a[j, i] = s
    return a


def transform_prefixes(model, steps, q):
    a = np.eye(4)
    ref = np.eye(4)
    idx = 0
    out = {}
    errp = errr = 0.0
    for name, xyz, rpy, kind in steps:
        b = np.eye(4)
        other = b.copy()
        b[:3, :3] = prior.rpy_rotation(rpy)
        b[:3, 3] = xyz
        other[:3, :3] = (
            axis_rotation(rpy[2], 2) @ axis_rotation(rpy[1], 1) @ axis_rotation(rpy[0], 0)
        )
        other[:3, 3] = xyz
        if kind == "revolute":
            c, s = math.cos(float(q[idx])), math.sin(float(q[idx]))
            b[:3, :3] = b[:3, :3] @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
            other[:3, :3] = other[:3, :3] @ axis_rotation(float(q[idx]), 2)
            idx += 1
        a = prior.compose_native(model, a, b)
        ref = ref @ other
        errp = max(errp, float(np.max(abs(a[:3, 3] - ref[:3, 3]))))
        errr = max(errr, float(np.max(abs(a[:3, :3] - ref[:3, :3]))))
        if name in FRAMES:
            out[name] = a.copy()
    if idx != 7 or len(out) != 4 or max(errp, errr) > 1e-12:
        raise ValueError("independent SE(3) reference differs")
    return out, errp, errr


def errors(transform, pose, order):
    """Rows q, columns pose-like records; position Euclidean and SO(3) geodesic."""
    p = transform[:, :3, 3]
    r = transform[:, :3, :3]
    q = np.asarray([quat_matrix(v, order) for v in pose[:, 3:]])
    d = np.linalg.norm(p[:, None, :] - pose[None, :, :3], axis=2)
    # Q=R^T R_obs, angle via atan2; robust at small angles and pi.
    rel = np.einsum("nik,mij->nmkj", r, q)
    sin = (
        np.linalg.norm(
            np.stack(
                [
                    rel[:, :, 2, 1] - rel[:, :, 1, 2],
                    rel[:, :, 0, 2] - rel[:, :, 2, 0],
                    rel[:, :, 1, 0] - rel[:, :, 0, 1],
                ],
                axis=2,
            ),
            axis=2,
        )
        / 2
    )
    cos = (np.trace(rel, axis1=2, axis2=3) - 1) / 2
    angle = np.arctan2(sin, np.clip(cos, -1, 1))
    return d, angle


def monotonic(mask):
    """Exact longest increasing pair sequence, distinct path counts (no duplicate skips)."""
    if mask.ndim != 2 or mask.dtype != bool:
        raise ValueError("boolean correspondence candidate matrix required")
    nodes = [tuple(int(x) for x in v) for v in np.argwhere(mask)]
    lengths = []
    counts = []
    paths = []
    for k, (i, j) in enumerate(nodes):
        pred = [n for n, (a, b) in enumerate(nodes[:k]) if a < i and b < j]
        best = max([lengths[n] for n in pred], default=0)
        pred = [n for n in pred if lengths[n] == best]
        lengths.append(best + 1)
        counts.append(sum(counts[n] for n in pred) if pred else 1)
        paths.append((min(paths[n] for n in pred) if pred else ()) + ((i, j),))
    if not nodes:
        return dict(matched=0, optimal_sequence_count=1, representative=[])
    best = max(lengths)
    end = [i for i, x in enumerate(lengths) if x == best]
    return dict(
        matched=best,
        optimal_sequence_count=sum(counts[i] for i in end),
        representative=list(min(paths[i] for i in end)),
    )


def metrics(p, a, indices):
    if not indices:
        return None
    i, j = zip(*indices, strict=True)
    pos = p[np.array(i), np.array(j)]
    ang = a[np.array(i), np.array(j)]
    return dict(
        count=len(indices),
        position_rms_m=float(np.sqrt(np.mean(pos * pos))),
        position_max_m=float(max(pos)),
        orientation_rms_rad=float(np.sqrt(np.mean(ang * ang))),
        orientation_max_rad=float(max(ang)),
    )


def correspondence(p, a, tol):
    pos_ok = p <= tol[0]
    angle_ok = a <= tol[1]
    mask = pos_ok & angle_ok
    r = monotonic(mask)
    indices = r.pop("representative")
    return dict(
        **r,
        candidate_edges=int(mask.sum()),
        q_without_candidate=int(np.sum(~mask.any(axis=1))),
        q_without_pos_candidate=int(np.sum(~pos_ok.any(axis=1))),
        q_with_pos_but_no_joint_candidate=int(np.sum(pos_ok.any(axis=1) & ~mask.any(axis=1))),
        pose_without_pos_candidate=int(np.sum(~pos_ok.any(axis=0))),
        pose_with_pos_but_no_joint_candidate=int(np.sum(pos_ok.any(axis=0) & ~mask.any(axis=0))),
        pose_without_candidate=int(np.sum(~mask.any(axis=0))),
        q_multiple_candidates=int(np.sum(mask.sum(axis=1) > 1)),
        pose_multiple_candidates=int(np.sum(mask.sum(axis=0) > 1)),
        unmatched_q=int(mask.shape[0] - r["matched"]),
        unmatched_pose=int(mask.shape[1] - r["matched"]),
        same_index_eligible=int(np.trace(mask)),
        skip_first_q_same_index_eligible=int(np.trace(mask[1:])),
        skip_first_both_same_index_eligible=int(np.trace(mask[1:, 1:])),
        representative_metrics=metrics(p, a, indices),
    ), indices


def aggregate(cases):
    primary = [a["nominal_tcp_wxyz_primary"] for a in cases]
    strict = [a["nominal_tcp_wxyz_strict"] for a in cases]
    chosen = [a["representative_metrics"] for a in primary if a["representative_metrics"]]
    calibrated = [
        v["nominal_selected_indices_metrics"]
        for a in cases
        for v in a["alternatives"]
        if v["model"] == "calibrated" and v["frame"] == TCP and v["quaternion_order"] == "wxyz"
    ]

    def combine(rows):
        n = sum(v["count"] for v in rows)
        return dict(
            count=n,
            position_rms_m=math.sqrt(sum(v["count"] * v["position_rms_m"] ** 2 for v in rows) / n),
            orientation_rms_rad=math.sqrt(
                sum(v["count"] * v["orientation_rms_rad"] ** 2 for v in rows) / n
            ),
            position_max_m=max(v["position_max_m"] for v in rows),
            orientation_max_rad=max(v["orientation_max_rad"] for v in rows),
        )

    return dict(
        primary_matched=sum(a["matched"] for a in primary),
        strict_matched=sum(a["matched"] for a in strict),
        primary_unmatched_q=sum(a["unmatched_q"] for a in primary),
        primary_unmatched_pose=sum(a["unmatched_pose"] for a in primary),
        primary_same_index=sum(a["same_index_eligible"] for a in primary),
        primary_skip_first_q_only_same_index=sum(
            a["skip_first_q_same_index_eligible"] for a in primary
        ),
        primary_skip_first_both_same_index=sum(
            a["skip_first_both_same_index_eligible"] for a in primary
        ),
        primary_q_without_pos_candidate=sum(a["q_without_pos_candidate"] for a in primary),
        primary_q_with_pos_but_no_joint_candidate=sum(
            a["q_with_pos_but_no_joint_candidate"] for a in primary
        ),
        primary_pose_without_pos_candidate=sum(a["pose_without_pos_candidate"] for a in primary),
        primary_pose_with_pos_but_no_joint_candidate=sum(
            a["pose_with_pos_but_no_joint_candidate"] for a in primary
        ),
        primary_multi_candidate_q=sum(a["q_multiple_candidates"] for a in primary),
        primary_multi_candidate_pose=sum(a["pose_multiple_candidates"] for a in primary),
        primary_optimal_sequence_product=math.prod(a["optimal_sequence_count"] for a in primary),
        other_alternative_count=sum(
            1
            for a in cases
            for v in a["alternatives"]
            if (v["model"], v["frame"], v["quaternion_order"]) != ("nominal", TCP, "wxyz")
        ),
        other_alternative_matched=sum(
            v["candidate_alignment"]["matched"]
            for a in cases
            for v in a["alternatives"]
            if (v["model"], v["frame"], v["quaternion_order"]) != ("nominal", TCP, "wxyz")
        ),
        source_pose_norm_deviation_max=max(a["quaternion_norm_deviation_max"] for a in cases),
        nominal_selected=combine(chosen),
        calibrated_on_nominal_selected=combine(calibrated),
    )


def report(root):
    data = assets(root)
    model, _ = prior.model()
    chains = {k: prior.chain(data[v]) for k, v in KINDS.items()}
    cases = []
    maxp = maxr = 0.0
    count = 0
    for loc in prior.LOCS:
        for hole in (0, 1):
            prefix = f"data/panda_3/{loc}/hole_{hole}"
            q = prior.load_q(data[prefix + ".csv"])
            pose = load_pose(data[prefix + "_pose.csv"])
            transforms = {}
            for k, st in chains.items():
                temp = []
                for qrow in q:
                    frames, ep, er = transform_prefixes(model, st, qrow)
                    temp.append(frames)
                    maxp = max(maxp, ep)
                    maxr = max(maxr, er)
                    count += len(st)
                transforms[k] = {name: np.stack([f[name] for f in temp]) for name in FRAMES}
            primary_p, primary_a = errors(transforms["nominal"][TCP], pose, "wxyz")
            base, indices = correspondence(primary_p, primary_a, TOLS[0])
            strict, _ = correspondence(primary_p, primary_a, TOLS[1])
            alternatives = []
            for kind in KINDS:
                for frame in FRAMES:
                    for order in ("wxyz", "xyzw"):
                        p, a = errors(transforms[kind][frame], pose, order)
                        result, _ = correspondence(p, a, TOLS[0])
                        alternatives.append(
                            dict(
                                model=kind,
                                frame=frame,
                                quaternion_order=order,
                                candidate_alignment=result,
                                nominal_selected_indices_metrics=metrics(p, a, indices),
                            )
                        )
            cases.append(
                dict(
                    location=loc,
                    socket=hole,
                    q_rows=len(q),
                    pose_rows=len(pose),
                    quaternion_norm_deviation_max=float(
                        max(abs(np.linalg.norm(pose[:, 3:], axis=1) - 1))
                    ),
                    nominal_tcp_wxyz_primary=base,
                    nominal_tcp_wxyz_strict=strict,
                    alternatives=alternatives,
                )
            )
    return dict(
        doi=prior.DOI,
        author_commit=prior.COMMIT,
        prior_asset_hashes=prior.PINS,
        pose_asset_hash_blob={k: list(v) for k, v in POSE_PINS.items()},
        metadata_asset_hash_blob={k: list(v) for k, v in METADATA_PINS.items()},
        code_dependencies=PINS,
        runner_sha256=sha(Path(__file__).read_bytes()),
        runtime=dict(numpy=np.__version__),
        tolerances_pos_m_angle_rad=TOLS,
        source_q_rows=sum(a["q_rows"] for a in cases),
        source_pose_like_rows=sum(a["pose_rows"] for a in cases),
        native_transform_products=count,
        independent_translation_max_m=maxp,
        independent_rotation_matrix_max=maxr,
        source_timestamp_rows=0,
        source_pose_producer_frame_documented=False,
        source_original_pdf_bytes_verified=False,
        independent_external_pose_rows=0,
        cases=cases,
        summary=aggregate(cases),
        scope="Exact author original pose-like CSVs; hypothesized first 3 xyz meters and next 4 "
        "quaternion wxyz or xyzw, normalized only within 0.001 norm tolerance. Nominal/calibrated "
        "URDF prefix frames and complete 6D native transform DAG; geometry thresholds predeclared. "
        "Monotonic longest correspondence and count of distinct optimal sequences, "
        "representative metrics are one deterministic earliest geometry path, not time alignment "
        "or ground truth. All models compared on same nominal-selected correspondences and own "
        "candidate alignment. No inference of pose origin, calibration degradation or hardware.",
        execution_trust_scope="Trusted interpreter, pinned source/core, no concurrent mutation.",
        original_scientific_acceptance=False,
        hardware_acceptance=False,
    )


def publish(source, out, *, verify_only=False):
    root = Path(source).absolute()
    if root.resolve() != root or not root.is_dir():
        raise ValueError("canonical source root required")
    with output_directory(out) as (p, fd):
        if p.is_relative_to(root):
            raise ValueError("output outside source root required")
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
                raise ValueError("verify-only requires bounded regular result")
        elif existing is not None:
            raise FileExistsError("output exists")
        raw = (json.dumps(report(root), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        _same_parent(p, fd)
        if verify_only:
            rfd = os.open(p.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(rfd, "rb") as stream:
                st = os.fstat(stream.fileno())
                if (
                    not stat.S_ISREG(st.st_mode)
                    or st.st_size != len(raw)
                    or (st.st_ino, st.st_dev) != (existing.st_ino, existing.st_dev)
                    or stream.read(len(raw) + 1) != raw
                ):
                    raise ValueError("result replay differs")
            _same_parent(p, fd)
            return
        tmp = ".franzese-stage-" + secrets.token_hex(16)
        stage = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            with os.fdopen(stage, "wb") as stream:
                if stream.write(raw) != len(raw):
                    raise OSError("short write")
                stream.flush()
                os.fsync(stream.fileno())
            _same_parent(p, fd)
            os.link(tmp, p.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(tmp, dir_fd=fd)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-root", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.source_root, a.output, verify_only=a.verify_only)


if __name__ == "__main__":
    main()
