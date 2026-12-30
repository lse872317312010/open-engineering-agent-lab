"""Independent continuous-angle current-only bounds for selected author H9 LUT nodes."""

import argparse
import hashlib
import json
import math
import os
import tempfile
from pathlib import Path

import numpy as np

BASE_SHA = "7824b83054ad5de0694bf0e8758ac6488c2894ba828d1f5509de1803ad701327"
BASE_COMMIT = "37ef8197959d189ecd2e1482fe3c0ee8e5cb7800"
PRIOR_SHA = "7f0a41cc0602e37a8083c4a43ca41e14bf69a715b7b925bd94fdb7d81f04866d"
H = np.array([1, 3, 5, 7, 9], dtype=float)
LIMITS = (4.34, 4.341)
# Explicit floating allowance, not directed-rounding certified interval arithmetic.
FP_MARGIN = 2e-10


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verified_base(path=None):
    expected = Path(__file__).resolve().with_name("frontier_yepes_lut.py")
    path = expected if path is None else Path(path).absolute()
    if path != expected or path.resolve() != path or not path.is_file() or sha(path) != BASE_SHA:
        raise ValueError("prior exact source decoder differs")
    from benchmarks import frontier_yepes_lut as mod

    if Path(mod.__file__).resolve() != expected:
        raise ValueError("prior imported decoder identity differs")
    return mod


def values(c, t):
    t = np.asarray(t)
    return np.cos(t[..., None] * H) @ c[::2] + np.sin(t[..., None] * H) @ c[1::2]


def derivative(c, t):
    t = np.asarray(t)
    return -np.sin(t[..., None] * H) @ (H * c[::2]) + np.cos(t[..., None] * H) @ (H * c[1::2])


def check_coeff(c):
    c = np.asarray(c, dtype=float)
    if c.shape != (10,) or not np.all(np.isfinite(c)) or np.max(np.abs(c)) > 100:
        raise ValueError("invalid H9 current coefficients")
    return c


def stationary(c):
    c = check_coeff(c)
    if not np.any(c):
        return 0.0, 0.0, 0, 0.0
    # Derivative = sum j*h*a_h z^h -j*h*conj(a_h) z^-h.
    # Remove zero outer coefficients (harmonic degree can be less than 9).
    poly = np.zeros(19, complex)
    for h, r, s in zip(H.astype(int), c[::2], c[1::2], strict=True):
        a = (r - 1j * s) / 2
        poly[9 + h] = 1j * h * a
        poly[9 - h] = -1j * h * a.conjugate()
    roots = np.polynomial.polynomial.polyroots(np.trim_zeros(poly, "fb"))
    near = roots[np.abs(np.abs(roots) - 1) < 1e-6]
    angles = np.r_[0.0, np.angle(near)]
    q = np.abs(values(c, angles))
    k = int(np.argmax(q))
    residual = float(np.max(np.abs(derivative(c, np.angle(near))))) if len(near) else math.inf
    return float(q[k]), float(angles[k]), len(near), residual


def enclosure(c, n):
    c = check_coeff(c)
    if type(n) is not int or n < 16 or n > 131072:
        raise ValueError("invalid grid size")
    # Odd harmonics: f(theta+pi)=-f(theta), all phase shifts share full-cycle peak.
    grid = np.linspace(0, math.pi, n + 1)
    sample = float(np.max(np.abs(values(c, grid))))
    m2 = float(np.sum(H**2 * np.hypot(c[::2], c[1::2])))
    # On each interval, |f - linear interpolation| <= M2*h^2/8.
    # This produces a mathematically justified enclosure in exact arithmetic,
    # with stated numerical allowance, not a formal FP interval certificate.
    return max(0.0, sample - FP_MARGIN), sample + m2 * (math.pi / n) ** 2 / 8 + FP_MARGIN


def classify(lo, hi, limit):
    if not (0 <= lo <= hi and math.isfinite(hi) and math.isfinite(limit) and limit > 0):
        raise ValueError("invalid enclosure")
    return "above" if lo > limit else ("at_or_below" if hi <= limit else "undecided")


def node(c):
    c = check_coeff(c)
    root, angle, count, residual = stationary(c)
    n = 1024
    while True:
        lo, hi = enclosure(c, n)
        if n >= 32768 or (
            hi - lo <= 2e-6 and all(classify(lo, hi, x) != "undecided" for x in LIMITS)
        ):
            break
        n *= 2
    # Independent candidate may be lower if ill-conditioned roots were missed.
    # Never use root enumeration as the upper bound.
    return dict(
        root_candidate_A=root,
        root_angle_rad=angle,
        root_count=count,
        root_derivative_residual_A_per_rad=residual,
        interval_grid_n=n,
        lower_A=lo,
        upper_A=hi,
        root_candidate_inside_enclosure=lo - 1e-8 <= root <= hi + 1e-8,
        classification={str(x): classify(lo, hi, x) for x in LIMITS},
    )


def select(data, prior):
    valid = data["valid"]
    i, j = np.where(valid)
    last = np.max(np.where(valid, np.arange(valid.shape[1])[None, :], -1), axis=1)
    bd = np.flatnonzero((j == last[i]) | (j == 0) | (abs(data["f"][j] - data["lo"][i]) < 0.001))
    interior = np.flatnonzero(~np.isin(np.arange(len(i)), bd))

    def spread(seq, n):
        return seq[np.linspace(0, len(seq) - 1, n).astype(int)]

    pool = np.unique(np.r_[spread(bd, 256), spread(interior, 256)])
    # Only this 512-point candidate pool: never rerun full source comparison.
    th = np.arange(1, 51) * math.tau / 50
    coarse = np.array([np.max(values(data["c"][i[k], j[k]], th)) for k in pool])
    near = pool[np.argsort(abs(coarse - LIMITS[0]), kind="stable")[:64]]
    worst = []
    for key in ("source_50_angle_metrics", "dense_subset_1440_angle_metrics"):
        for tag in ("all_phase_abs_A", "first_phase_positive_A"):
            w = prior[key]["maxima"][tag]
            q = np.flatnonzero(
                (data["t"][i] == w["torque_ref_Nm"]) & (data["f"][j] == w["frequency_Hz"])
            )
            if len(q) != 1:
                raise ValueError("prior coordinate identity mismatch")
            worst.append(q[0])
    zero = np.flatnonzero(np.all(data["c"][i, j] == 0.0, axis=1))
    chosen = np.unique(np.r_[spread(bd, 128), spread(interior, 64), near, worst, zero[:1]]).astype(
        int
    )
    tags = {int(k): [] for k in chosen}
    for label, seq in (
        ("boundary", spread(bd, 128)),
        ("interior", spread(interior, 64)),
        ("near_threshold_pool", near),
        ("prior_worst", worst),
        ("valid_zero", zero[:1]),
    ):
        for k in seq:
            tags[int(k)].append(label)
    return i, j, chosen, tags, len(pool)


def run(source, prior_path):
    mod = verified_base()
    source = Path(source).absolute()
    prior_path = Path(prior_path).absolute()
    if not source.is_dir() or source.resolve() != source:
        raise ValueError("linked or missing exact source root")
    if (
        not prior_path.is_file()
        or prior_path.resolve() != prior_path
        or prior_path.stat().st_size > 4 * 1024**2
        or sha(prior_path) != PRIOR_SHA
    ):
        raise ValueError("prior aggregate identity mismatch")
    prior = json.loads(prior_path.read_text())
    data = mod.source_data(source)  # original identity guard before scipy
    i, j, selected, tags, pool_n = select(data, prior)
    rows = []
    for k in selected:
        a, b = int(i[k]), int(j[k])
        rows.append(
            dict(
                torque_Nm=float(data["t"][a]),
                frequency_Hz=float(data["f"][b]),
                selection=tags[int(k)],
                **node(data["c"][a, b]),
            )
        )
    invalid = np.sum(~data["valid"])
    zero = np.all(data["c"] == 0, axis=-1)
    if np.any(~zero & ~data["valid"]):
        raise ValueError("nonzero invalid padding")
    summary = {}
    for limit in LIMITS:
        summary[str(limit)] = {
            label: sum(r["classification"][str(limit)] == label for r in rows)
            for label in ("above", "at_or_below", "undecided")
        }
    # Source-grid lower and independent bound for the selected subset only.
    return dict(
        doi=mod.DOI,
        dataset_doi=mod.DATASET,
        commit=mod.COMMIT,
        license="CC BY 4.0",
        original_file_sha256={k: v[1] for k, v in mod.PINS.items()},
        code_sha256=sha(Path(__file__)),
        prior_decoder_sha256=BASE_SHA,
        prior_result_sha256=PRIOR_SHA,
        native_source_commit=BASE_COMMIT,
        valid_nodes=len(i),
        invalid_zero_padding=int(invalid),
        valid_zero_rows=int(np.sum(zero & data["valid"])),
        pool_nodes=pool_n,
        selected_nodes=len(rows),
        fp_margin_A=FP_MARGIN,
        angle_bound_scope=(
            "exact-arithmetic interpolation error + numerical allowance; "
            "not directed-rounding certification"
        ),
        current_scope=(
            "static odd-harmonic phase current only; no EMF/voltage, "
            "interpolation, firmware or hardware"
        ),
        classification=summary,
        max_bound_width_A=max(r["upper_A"] - r["lower_A"] for r in rows),
        root_candidate_outside_count=sum(not r["root_candidate_inside_enclosure"] for r in rows),
        highest_lower=max(rows, key=lambda r: r["lower_A"]),
        rows=rows,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--prior", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    if (
        a.output.exists()
        or a.output.is_symlink()
        or a.output.parent.resolve() != a.output.parent.absolute()
    ):
        raise ValueError("unsafe or existing output")
    result = run(a.source, a.prior)
    fd, tmp = tempfile.mkstemp(dir=a.output.parent)
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(result, f, sort_keys=True, indent=2, allow_nan=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.link(tmp, a.output)
    finally:
        os.unlink(tmp)


if __name__ == "__main__":
    main()
