"""Source-scoped mixed radial-current/electrical-angle coenergy rectangle check."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks import mai_fem_angle_holdout as mai

BASE = "16f749d3e9cfdf55b8e155d9153d93cd65271204"
ADAPTER = "721010e3b5d351e2a48cef80c64169673ec546bbc5b0ce9f63cfe0ead6507dae"
ENERGY = "2cbadf647262ceb405ce783d3df9b073f15a7582e36b23cae77e4174dcd334e2"
P = 8
SCALE = 1.5
# Disjoint nodes in both coordinates, separate parity gamma rings.
# Four source-grid intervals per edge; all points lie inside rated r<=360.
COHORTS = (
    (range(0, 36, 2), (1, 13, 25), (1, 13, 25, 37, 49)),
    (range(1, 36, 2), (7, 19, 31), (7, 19, 31, 43, 55)),
)
QUADS = {
    "coarse_trapezoid": np.array([1, 0, 2, 0, 1]) / 1.0,
    "fine_trapezoid": np.array([0.5, 1, 1, 1, 0.5]),
    "coarse_simpson": np.array([2, 0, 8, 0, 2]) / 3,
    "fine_simpson": np.array([1, 4, 2, 4, 1]) / 3,
}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rectangle(radial, angular, dr, dtheta, weights):
    """Loops at constant gamma: +r at theta0, +theta at r1, return."""
    if radial.shape != (5, 5) or angular.shape != (5, 5):
        raise ValueError("Expected five by five source rectangle")
    if not np.isfinite(radial).all() or not np.isfinite(angular).all():
        raise ValueError("Nonfinite rectangle")
    return float(
        dr * (weights @ (radial[:, 0] - radial[:, -1]))
        + dtheta * (weights @ (angular[-1, :] - angular[0, :]))
    )


def metric(a):
    a = np.asarray(a)
    return {"rms": float(np.sqrt(np.mean(a * a))), "max_abs": float(np.max(abs(a)))}


def check_split():
    nodes = []
    for gs, rs, ts in COHORTS:
        nodes.append(
            {
                (g, r, t)
                for g in gs
                for r0 in rs
                for t0 in ts
                for r in range(r0, r0 + 5)
                for t in range(t0, t0 + 5)
            }
        )
    if any({x[k] for x in nodes[0]} & {x[k] for x in nodes[1]} for k in range(3)):
        raise ValueError("Current/angular subgroup overlap")
    return [len(x) for x in nodes]


def source_replay(root):
    if (
        digest(mai.__file__) != ADAPTER
        or digest(Path(mai.__file__).with_name("mai_energy_admission.py")) != ENERGY
    ):
        raise ValueError("Prior source adapter changed")
    mai.verify_native()
    raw = mai.read_sources(Path(root))
    mat, cur = mai.get_arrays(raw)
    flux = np.stack([mat["Psid_mat"], mat["Psiq_mat"]], axis=-1).reshape(37, 63, 61, 2)
    torque = mat["Torque_mat"].reshape(37, 63, 61)
    cur = cur.reshape(37, 63, 2)
    theta = np.arange(61) * math.tau / 60
    gamma = np.deg2rad(np.arange(-180, 181, 10))
    radial = flux[..., 0] * -np.sin(gamma)[:, None, None]
    radial += flux[..., 1] * np.cos(gamma)[:, None, None]
    cross = flux[..., 0] * cur[..., 1, None] - flux[..., 1] * cur[..., 0, None]
    angular = torque / (SCALE * P) - cross
    gauge = 0.14 * np.cos(3 * theta) - 0.2 * np.sin(7 * theta)
    split = check_split()
    groups = []
    independent_max = 0.0
    for index, (gs, rs, ts) in enumerate(COHORTS):
        rec = []
        for g in gs:
            for r0 in rs:
                for t0 in ts:
                    s = np.s_[g, r0 : r0 + 5, t0 : t0 + 5]
                    a, b = radial[s], angular[s]
                    vals = {k: rectangle(a, b, 10.0, math.tau / 60, w) for k, w in QUADS.items()}
                    gauge_err = max(
                        abs(rectangle(a, b + gauge[t0 : t0 + 5], 10.0, math.tau / 60, w) - v)
                        for k, v in vals.items()
                        for w in (QUADS[k],)
                    )
                    rev = rectangle(
                        a,
                        -torque[s] / (SCALE * P) - cross[s],
                        10.0,
                        math.tau / 60,
                        QUADS["fine_simpson"],
                    )
                    omit = rectangle(
                        a, torque[s] / (SCALE * P), 10.0, math.tau / 60, QUADS["fine_simpson"]
                    )

                    # Independent line sum uses actual raw source Id/Iq directions,
                    # Simpson panels formed one-by-one, without local polar helper.
                    def edge(sequence, h):
                        return (
                            h
                            / 3
                            * sum(
                                sequence[j] + 4 * sequence[j + 1] + sequence[j + 2] for j in (0, 2)
                            )
                        )

                    def radial_edge(ti, g=g, r0=r0):
                        pts = range(r0, r0 + 5)
                        return edge(
                            [float(flux[g, r, ti] @ cur[g, r]) / (r * 10) for r in pts], 10.0
                        )

                    def angle_edge(ri, g=g, t0=t0):
                        return edge(
                            [
                                float(
                                    torque[g, ri, t] / (SCALE * P)
                                    - flux[g, ri, t, 0] * cur[g, ri, 1]
                                    + flux[g, ri, t, 1] * cur[g, ri, 0]
                                )
                                for t in range(t0, t0 + 5)
                            ],
                            math.tau / 60,
                        )

                    independent = (
                        radial_edge(t0) + angle_edge(r0 + 4) - radial_edge(t0 + 4) - angle_edge(r0)
                    )
                    independent_max = max(independent_max, abs(independent - vals["fine_simpson"]))
                    lo, hi = min(vals.values()), max(vals.values())
                    rec.append(
                        {
                            "quadrature": vals,
                            "zero_excluded_empirical_quadrature_range": lo > 1e-12 or hi < -1e-12,
                            "quadrature_span": hi - lo,
                            "gauge_error": gauge_err,
                            "wrong_torque_sign": rev,
                            "omitted_cross": omit,
                        }
                    )
        result = {
            "cohort": "A" if index == 0 else "B",
            "gamma_indices": list(gs),
            "radial_starts_A": [10 * r for r in rs],
            "theta_start_indices": list(ts),
            "nodes": split[index],
            "rectangles": len(rec),
            "quadrature_residual_normalized_J": {
                k: metric([x["quadrature"][k] for x in rec]) for k in QUADS
            },
            "quadrature_span_normalized_J": metric([x["quadrature_span"] for x in rec]),
            "zero_excluded_empirical_quadrature_range_count": sum(
                x["zero_excluded_empirical_quadrature_range"] for x in rec
            ),
            "gauge_cancellation_error_normalized_J": max(x["gauge_error"] for x in rec),
            "wrong_torque_sign_fine_simpson_residual_normalized_J": metric(
                [x["wrong_torque_sign"] for x in rec]
            ),
            "omit_cross_fine_simpson_residual_normalized_J": metric(
                [x["omitted_cross"] for x in rec]
            ),
        }
        groups.append(result)
    return {
        "schema": "oeal.mai.mixed-holonomy/1",
        "base": BASE,
        "source_doi": "10.3390/machines11080784",
        "dataset_doi": "10.5281/zenodo.7866449",
        "dataset_version": "v1",
        "source_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in raw.items()},
        "code_sha256": digest(__file__),
        "prior_source_adapter_sha256": ADAPTER,
        "prior_energy_diagnostic_sha256": ENERGY,
        "groups": groups,
        "source_is_FEM_not_measured": True,
        "fit_performed": False,
        "independent_scalar_simpson_max_error_normalized_J": independent_max,
        "no_periodic_seam_crossing": True,
        "gamma_minus180_canonical_endpoint_included": True,
        "historically_verified_dataset_license": "CC BY 4.0",
        "fresh_official_metadata_unavailable": True,
        "quadrature_range_is_not_FEM_uncertainty_bound": True,
        "angular_cycle_normalized_not_source_timebase": True,
        "native_model_admitted": False,
        "scientific_acceptance": False,
        "hardware_acceptance": False,
        "scope": "Conditional amplitude-invariant dq frame and electrical angle. "
        "Raw flux/torque radial-current x rotor-angle closed rectangles; "
        "no source modification, fitting, seam correction, "
        "physical nonconservation claim, "
        "old current-plane or full-cycle replay, or hardware.",
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-root", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    result = source_replay(a.source_root)
    out = a.output.absolute()
    if out.parent.resolve() != out.parent or out.exists() or out.is_symlink():
        raise ValueError("Fresh canonical private output required")
    with out.open("xb") as fp:
        fp.write((json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())


if __name__ == "__main__":
    main()
