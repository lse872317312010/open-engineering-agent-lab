"""Brescia source-indexed two-OC voltage-box diagnostic, not full Eq29."""

import argparse
import hashlib
import itertools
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
DOI = "10.1109/JESTPE.2023.3292526"
PINS = {
    "docs/brescia-voltage-bounds.md":
        "7a15fa849d8f414339a0a7075ae63397c45377d01c4e7d13b656d7eb5a2e53ae",
    "benchmarks/frontier_brescia_epoch.py":
        "cfa0c6b201b9d835a689797e9d0bf8b0d7b287d4a6dfc1ca8c1ffe342d8d02fe",
    "docs/frontier-brescia-epoch.md":
        "195e1a1f899797a8cd672de66dee74c51413655537890f29cc4ff702535b34f5",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
}
R, PSI, VERR = 0.67, 0.02682, 0.5
R_LIM = Fraction(1, 4)
GRID = tuple(itertools.product((6000, 15000, 30000), (-3.5, -7.0, -14.0)))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pair(a, b):
    """A/B=(mechanical rpm, corrected current A), 2 pole pairs."""
    if any(not math.isfinite(v) or v == 0 for v in (*a, *b)):
        raise ValueError("finite nonzero speed and current required")
    ratio = Fraction(str(a[1])) * Fraction(str(b[0])) / (Fraction(str(b[1])) * Fraction(str(a[0])))
    # Exact rational ratio guards, independent of floating near-boundary rounding.
    allowed = ratio < Fraction(9, 10) or ratio > Fraction(11, 10)
    base = dict(a=list(a), b=list(b), r=float(ratio), ratio_guard=allowed)
    if ratio == 1:
        return dict(**base, rank=1, accepted=False, voltage_ignored_accept=False)
    ia, ib = a[1], b[1]
    wa, wb = (v[0] * math.tau * 2 / 60 for v in (a, b))
    mat = np.array([[ia, wa], [ib, wb]])
    nominal = np.array([R, PSI])
    u = mat @ nominal
    # Eq16 index and independent inverse: signed perturbations at both OCs.
    rho = float(ratio)
    bound_r = VERR * (1 + abs(wb / wa)) / abs(ib * (1 - rho))
    # Equivalent explicit determinant formula, not derived by evaluating corners.
    det = ia * wb - ib * wa
    bound_psi = VERR * (abs(ia) + abs(ib)) / abs(det)
    corners = []
    for ea, eb in itertools.product((-VERR, VERR), repeat=2):
        d = np.linalg.solve(mat, np.array([ea, eb]))
        literal = (eb - ea * wb / wa) / (ib * (1 - rho))
        corners.append((float(d[0]), float(d[1]), float(d[0] - literal)))
    c = np.array(corners)
    max_r, max_psi = np.max(np.abs(c[:, :2]), axis=0)
    if abs(max_r - bound_r) > 1e-11 or abs(max_psi - bound_psi) > 1e-13:
        raise ValueError("voltage box corners and analytic majorant differ")
    if np.max(abs(c[:, 2])) > 1e-11:
        raise ValueError("indexed Eq16 and independent solve differ")
    r_hat, psi_hat = np.linalg.solve(mat, u)
    threshold = float(R_LIM) * R
    accepted = allowed and bound_r < threshold
    # Conditional +/-10% R and +/-0.5mWb flux variation in auxiliary only.
    # These are not source parameters and not an AC/temperature model.
    stress = []
    for dr, dp in itertools.product((-0.1 * R, 0.1 * R), (-0.0005, 0.0005)):
        d = np.linalg.solve(mat, np.array([0.0, ib * dr + wb * dp]))
        stress.append(abs(float(d[0])))
    mismatch = max(stress)
    worst = bound_r + mismatch
    return dict(
        **base,
        rank=2,
        accepted=accepted,
        voltage_ignored_accept=allowed,
        same_model_R_ohm=float(r_hat),
        same_model_flux_Wb=float(psi_hat),
        voltage_R_bound_ohm=bound_r,
        voltage_flux_bound_Wb=bound_psi,
        worst_corner_R_ohm=float(max_r),
        worst_corner_flux_Wb=float(max_psi),
        max_eq16_independent_residual_ohm=float(np.max(abs(c[:, 2]))),
        nominal_relative_R_threshold_ohm=threshold,
        conditional_mismatch_only_R_bound_ohm=mismatch,
        conditional_voltage_plus_mismatch_R_bound_ohm=worst,
        voltage_only_accept_but_mismatch_not_covered=accepted and worst >= threshold,
        independent_corner_checks=len(c),
    )


def replay():
    for rel, pin in PINS.items():
        p = ROOT / rel
        if p.resolve() != p or sha(p.read_bytes()) != pin:
            raise ValueError("prior reviewed source or dependency differs")
    rows = [pair(a, b) for a, b in itertools.permutations(GRID, 2)]
    boundary = [pair((30000, i), (30000, -10.0)) for i in (-8.99, -9.0, -10.0, -11.0, -11.01)]
    selections = []
    for a in GRID:
        candidates = [r for r in rows if r["a"] == list(a) and r["accepted"]]
        best = min((v["voltage_R_bound_ohm"] for v in candidates), default=None)
        ties = [v for v in candidates if abs(v["voltage_R_bound_ohm"] - best) <= 1e-14]
        selections.append(
            dict(
                a=list(a),
                accepted_aux_count=len(candidates),
                selected_b=None if best is None else ties[0]["b"],
                selected_R_bound_ohm=None if best is None else ties[0]["voltage_R_bound_ohm"],
                tied_minimizer_B=[v["b"] for v in ties],
            )
        )
    return dict(
        doi=DOI,
        source_pdf_binary_available=False,
        source_raw_data_available=False,
        original_AOC_selection_reproduced=False,
        native_replayed=False,
        original_numerical_acceptance=False,
        hardware_acceptance=False,
        source_indexed_vor=True,
        source_reported_Ocs=55,
        conditional_Ocs=len(GRID),
        schema="oeal.brescia-voltage-bounds/1",
        runner_sha256=sha(Path(__file__).read_bytes()),
        runtime_pins=PINS,
        conditional_20C_R_fixed_ohm=R,
        conditional_flux_fixed_Wb=PSI,
        source_voltage_bound_V=VERR,
        source_ratio_thresholds=[0.9, 1.1],
        source_xR=0.25,
        rows=rows,
        boundary_cases=boundary,
        selections=selections,
        full_rank_pairs=sum(r["rank"] == 2 for r in rows),
        ratio_allowed_pairs=sum(r["ratio_guard"] for r in rows),
        voltage_bound_accepted_pairs=sum(r["accepted"] for r in rows),
        mismatch_uncovered_accepted_pairs=sum(
            r.get("voltage_only_accept_but_mismatch_not_covered", False) for r in rows
        ),
        zero_voltage_false_admission_pairs=sum(
            r["voltage_ignored_accept"] and not r["accepted"] for r in rows
        ),
        independent_corner_checks=sum(r.get("independent_corner_checks", 0) for r in rows),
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
        name = ".brescia-bounds-stage-" + secrets.token_hex(16)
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
