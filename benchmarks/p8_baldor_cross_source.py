"""Screen a locked FEM-only Baldor GradNet against the published measured flux map."""

import argparse
import json
from importlib.metadata import version
from pathlib import Path

import numpy as np
from p8_fit_external import evaluate, file_hash, load_points, positive_number


def current_grid(d_axis, q_axis):
    return (d_axis[:, None] + 1j * q_axis).ravel()


def fem_angle_mean(current, flux, angle):
    """Validate every sampled angle at every FEM current before averaging."""
    axis = np.arange(-30, 31)
    expected_current = current_grid(axis, axis)
    expected_angle = np.deg2rad(np.arange(0, 60, 2))
    if angle.shape != current.shape or len(current) != len(expected_current) * len(expected_angle):
        raise ValueError("Baldor FEM sample count differs from the frozen angular grid")
    order = np.lexsort((angle, current.imag, current.real))
    shape = (len(expected_current), len(expected_angle))
    if (not np.all(current[order].reshape(shape) == expected_current[:, None])
            or not np.allclose(angle[order].reshape(shape), expected_angle, rtol=0, atol=1e-12)):
        raise ValueError("Baldor FEM current/angle pairs differ from the frozen grid")
    return expected_current, flux[order].reshape(shape).mean(axis=1)


def save_error_plot(path, current, comparisons, rated_current):
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 3, sharex=True, sharey=True, figsize=(12, 4), layout="constrained")
    max_error = max(float(errors.max()) for _, errors in comparisons)
    for ax, (label, errors) in zip(axes, comparisons, strict=True):
        points = ax.scatter(current.real, current.imag, c=errors, s=12,
                            vmin=0, vmax=max_error, cmap="viridis")
        ax.add_patch(plt.Circle((0, 0), rated_current, fill=False, linestyle="--", linewidth=1))
        ax.set(title=label, xlabel="d-axis current (A peak)", aspect="equal")
    axes[0].set_ylabel("q-axis current (A peak)")
    fig.colorbar(points, ax=axes, label="Flux vector error (Wb)")
    fig.savefig(path, dpi=160)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream-root", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() and any(args.output.iterdir()):
        raise ValueError("output directory must be empty")
    protocol = json.loads(args.protocol.read_text(encoding="utf-8"))
    paths = {role: args.upstream_root / info["path"] for role, info in protocol["files"].items()}
    digests = {role: file_hash(path) for role, path in paths.items()}
    for role, digest in digests.items():
        if digest != protocol["files"][role]["sha256"]:
            raise ValueError(f"{role} SHA-256 differs from the frozen protocol")
    if version("motulator") != protocol["motulator_version"]:
        raise ValueError("installed motulator version differs from the frozen protocol")

    import motulator.drive.gradnet as gn
    from motulator.drive.utils import BaseValues, NominalValues

    nominal = protocol["nominal"]
    base = BaseValues.from_nominal(NominalValues(
        U=nominal["voltage_v"], I=nominal["current_a"], f=nominal["frequency_hz"],
        P=nominal["power_w"], tau=nominal["torque_nm"],
    ), n_p=nominal["pole_pairs"])
    limits = protocol["screening"]
    rated_current = positive_number(limits, "max_current_pu") * float(base.i)
    rmse_limit = positive_number(limits, "max_flux_rmse_pu")
    max_limit = positive_number(limits, "max_flux_error_pu")

    fem_current, fem_flux = load_points(paths["fem"])
    with np.load(paths["fem"], allow_pickle=False) as raw:
        fem_current, fem_mean_flux = fem_angle_mean(fem_current, fem_flux, raw["theta_m"])
    current, measured = load_points(paths["measurement"])
    measured_grid = current_grid(np.arange(-20, 21, 2), np.arange(-26, 27, 2))
    if not np.array_equal(np.sort(current), measured_grid):
        raise ValueError("measurement currents differ from the frozen grid")
    matched = np.searchsorted(fem_current, current)
    if np.any(matched == len(fem_current)) or not np.array_equal(fem_current[matched], current):
        raise ValueError("measurement currents must match exact FEM grid points")
    fem_at_measured = fem_mean_flux[matched]
    predicted = np.asarray(gn.FluxMap(gn.load_gradnet(paths["flux_map"]))(current))
    rated = np.abs(current) <= rated_current
    if np.count_nonzero(rated) != 121:
        raise ValueError("rated subset differs from the frozen 121-point protocol")

    pairs = (
        ("gradnet_vs_measurement", "GradNet vs measurement", predicted, measured),
        ("gradnet_vs_fem", "GradNet vs FEM mean", predicted, fem_at_measured),
        ("fem_vs_measurement", "FEM mean vs measurement", fem_at_measured, measured),
    )
    comparison = {}
    for key, _, actual, reference in pairs:
        comparison[key] = {}
        for group, mask in (("all", np.ones(len(current), dtype=bool)), ("rated", rated)):
            errors = evaluate(reference[mask], actual[mask])
            errors["mae"] = float(np.mean(np.abs(actual[mask] - reference[mask])))
            comparison[key][group] = {
                "points": int(mask.sum()), "wb": errors,
                "pu": {metric: value / float(base.psi) for metric, value in errors.items()},
            }
    rated_error = comparison["gradnet_vs_measurement"]["rated"]["pu"]
    checks = {"rated_flux_rmse_pu": rated_error["rmse"] <= rmse_limit,
              "rated_flux_max_pu": rated_error["max"] <= max_limit}
    args.output.mkdir(parents=True, exist_ok=True)
    results = args.output / "point-results.npz"
    np.savez_compressed(results, current_dq_a=current, measured_flux_dq_wb=measured,
                        fem_mean_flux_dq_wb=fem_at_measured, gradnet_flux_dq_wb=predicted,
                        rated_mask=rated)
    save_error_plot(args.output / "flux-error.png", current,
                    [(label, np.abs(actual - reference)) for _, label, actual, reference in pairs],
                    rated_current)
    report = {
        "model_id": protocol["model_id"], "upstream_commit": protocol["upstream_commit"],
        "protocol_sha256": file_hash(args.protocol), "input_sha256": digests,
        "point_results_sha256": file_hash(results),
        "versions": {name: version(name) for name in ("motulator", "numpy", "matplotlib")},
        "base_current_a": float(base.i), "base_flux_wb": float(base.psi),
        "rated_current_limit_a": rated_current, "screening": limits, "comparison": comparison,
        "checks": checks, "passed": all(checks.values()),
        "limitations": [
            "the published measurements were used in earlier experiments on this project",
            "temperature and measurement uncertainty are unavailable in the input arrays",
            "forward angle-averaged flux comparison only",
        ],
    }
    (args.output / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    if not report["passed"]:
        raise SystemExit("rated-region FEM-to-measurement flux screening failed")


if __name__ == "__main__":
    main()
