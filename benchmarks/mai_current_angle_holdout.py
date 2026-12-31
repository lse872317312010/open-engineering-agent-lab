"""Independent current-coordinate and rotor-angle holdout of author Mai FEM maps."""

import argparse
import hashlib
import json
import math
import os
import secrets
import stat
from pathlib import Path

import numpy as np

from benchmarks import mai_fem_angle_holdout as mai
from benchmarks.qu_source_feedforward import _same_parent, output_directory

ROOT = Path(__file__).resolve().parents[1]
DEPENDENCIES = {
    "benchmarks/mai_fem_angle_holdout.py": (
        "721010e3b5d351e2a48cef80c64169673ec546bbc5b0ce9f63cfe0ead6507dae"
    ),
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
}
G = tuple(range(1, 36, 2))
R = tuple(range(3, 36, 2))
H = tuple(range(1, 60, 2))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def metrics(errors):
    return mai.metrics(errors)


def report(source):
    for name, pin in DEPENDENCIES.items():
        if digest(ROOT / name) != pin:
            raise ValueError("dependency identity differs")
    mai.verify_native()
    files = mai.read_sources(source)
    mat, idq = mai.get_arrays(files)
    a = np.stack([mat[k] for k in mai.FIELDS], axis=-1).reshape(37, 63, 61, 3)
    current = idq.reshape(37, 63, 2)
    train = a[::2, 2:37:2, :60:2]
    held = np.array([[a[i, j, 1:60:2] for j in R] for i in G])
    grid = np.array(
        [
            [
                train[(i - 1) // 2 : (i + 1) // 2 + 1, (j - 3) // 2 : (j - 1) // 2 + 1].mean(
                    axis=(0, 1)
                )
                for j in R
            ]
            for i in G
        ]
    )
    x = mai.basis(mai.THETA[:60:2])
    xt = mai.basis(mai.THETA[1:60:2])
    dx = mai.basis(mai.THETA[1:60:2], True)
    norms = np.diag(x.T @ x)
    coef = np.einsum("ha,grhf->graf", x, grid) / norms[None, None, :, None]
    pred = np.einsum("ha,graf->grhf", xt, coef)
    derivative = np.einsum("ha,graf->grhf", dx, coef)
    # Separate scalar train-only projection computed from the four raw corners.
    scalar = np.empty_like(coef)
    for h, i in enumerate(G):
        for k, j in enumerate(R):
            for c in range(5):
                for f in range(3):
                    scalar[h, k, c, f] = math.fsum(
                        float(a[gi, ri, 2 * n, f] * x[n, c])
                        for gi in (i - 1, i + 1)
                        for ri in (j - 1, j + 1)
                        for n in range(30)
                    ) / (4 * norms[c])
    parity = float(np.max(np.abs(scalar - coef)))
    if parity > 1e-10:
        raise ValueError("scalar independent projection differs")
    mean = np.broadcast_to(grid.mean(axis=2, keepdims=True), held.shape)
    linear = (grid[:, :, :-1] + grid[:, :, 1:]) / 2
    # +/-180 are independent source endpoints, never wrapped or averaged together.
    # The first/last held gamma rows require one raw seam endpoint; report separately.
    results = {}
    for f, name in enumerate(mai.FIELDS):
        err = pred[..., f] - held[..., f]
        common = linear[..., f] - held[:, :, :29, f]
        mse_diff = np.mean(common**2, axis=2) - np.mean(err[:, :, :29] ** 2, axis=2)
        results[name] = {
            "harmonic_all": metrics(err),
            "mean_all": metrics(mean[..., f] - held[..., f]),
            "harmonic_common_29": metrics(err[:, :, :29]),
            "linear_common_29": metrics(common),
            "harmonic_better_APs": int(np.sum(mse_diff > 0)),
            "harmonic_worse_APs": int(np.sum(mse_diff < 0)),
            "exact_tie_APs": int(np.sum(mse_diff == 0)),
            "seam_adjacent_harmonic": metrics(err[[0, -1]]),
            "seam_excluded_harmonic": metrics(err[1:-1]),
            "last_odd_angle_harmonic": metrics(err[:, :, -1]),
        }
    model, _ = mai.compile_voltage()
    w = mai.POLES * 820 * math.tau / 60
    max_diff, peak, violations, count = 0.0, 0.0, 0, 0
    for ii, i in enumerate(G):
        for jj, j in enumerate(R):
            di, qi = current[i, j]
            mai.current_guard(float(math.hypot(di, qi)))
            for k, t in enumerate(mai.THETA[1:60:2]):
                pd, pq = pred[ii, jj, k, :2]
                dd, dq = derivative[ii, jj, k, :2]
                inp = dict(
                    id_a=float(di),
                    iq_a=float(qi),
                    psi_d=float(pd),
                    psi_q=float(pq),
                    dpsi_d=float(dd),
                    dpsi_q=float(dq),
                    omega_e=w,
                )
                v = model.step(inp)["outputs"]
                native = complex(v["ud"], v["uq"])
                # Independent stationary complex derivative then rotate back.
                stationary = (
                    mai.R * complex(di, qi) + w * (complex(dd, dq) + 1j * complex(pd, pq))
                ) * complex(math.cos(t), math.sin(t))
                ref = stationary * complex(math.cos(t), -math.sin(t))
                max_diff = max(max_diff, abs(native - ref))
                peak = max(peak, abs(native))
                violations += abs(native) > 330 / math.sqrt(3)
                count += 1
    if count != 9180 or max_diff > 1e-10:
        raise ValueError("native fixed-speed voltage parity differs")
    return {
        "schema": "oeal.mai.current-angle-holdout/1",
        "doi": "10.3390/machines11080784",
        "dataset": "10.5281/zenodo.7866449",
        "runner_sha256": digest(__file__),
        "dependency_sha256": DEPENDENCIES,
        "native_sha256": {name: pin for name, (_, pin) in mai.PINS.items()},
        "source": {
            name: {"bytes": len(data), "sha256": mai.sha(data)} for name, data in files.items()
        },
        "split": {
            "training_APs": 342,
            "training_distinct_physical_current_coordinates": 324,
            "training_raw_seam_duplicate_coordinates": 18,
            "training_rotor_samples_per_AP": 30,
            "held_APs": 306,
            "held_rotor_samples_per_AP": 30,
            "held_count": count,
            "training_gamma_deg": list(range(-180, 181, 20)),
            "training_current_A": list(range(20, 361, 20)),
            "held_gamma_deg": list(range(-170, 171, 20)),
            "held_current_A": list(range(30, 351, 20)),
            "seam_adjacent_APs": 34,
            "seam_excluded_APs": 272,
            "linear_common_rotor_samples": 29,
        },
        "fit": results,
        "scalar_coefficient_parity": parity,
        "native_voltage": {
            "fixed_speed_rpm": 820,
            "electrical_pole_pairs": mai.POLES,
            "count": count,
            "max_parity_V": max_diff,
            "max_magnitude_V": peak,
            "conditional_bus_330V_circle_violations": int(violations),
        },
        "scope": "Actual author FEM flux and torque holdout; no source physical measurement, "
        "source voltage, derivative oracle, controller, conservative potential, native dynamics "
        "or hardware acceptance. No zero or 10 A current, no above-rated or rotor endpoint "
        "duplication. The raw +/-180 gamma endpoints are separate source FEM grid knots; "
        "seam-sensitive held APs are reported separately. Linear comparator excludes last "
        "odd rotor angle rather than use untrained endpoint60 or periodic wrap.",
    }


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
            if existing is None or not stat.S_ISREG(existing.st_mode) or existing.st_size > 1048576:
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
        tmp = ".mai-holdout-stage-" + secrets.token_hex(16)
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
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.source_root, a.out, verify_only=a.verify_only)


if __name__ == "__main__":
    main()
