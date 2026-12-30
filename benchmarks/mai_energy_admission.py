"""Mai rated-domain coenergy and angular torque admission diagnostic.

Requires exact CC BY author FEM data and the existing Mai source adapter.
This is a rejection/diagnostic gate, not a general flux inverter or plant.
No data or seam corrected, no author ILC/NN or hardware admission.
"""

import argparse
import math
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import mai_fem_angle_holdout as mai
from benchmarks import p7_angle_flux, p7_local_flux_model

BASE = "46b511415fd904e5054ecfff65e4a0d7566b7e4e"
WAVE8_PATCH_SHA = "73f56c4eed68fa3597554c8f85508591cf611c0cf2419d60711a847f465d3075"
PINS = {
    mai: "721010e3b5d351e2a48cef80c64169673ec546bbc5b0ce9f63cfe0ead6507dae",
    p7_angle_flux: "60094b50f8056ab5c6b7e28fedf0973dfc2a4a749359934bb186f4db2c79aa74",
    p7_local_flux_model: "6c3e6b2e8a1f3a202bf68a325cf0ce64215cc5cd414045a98fb9879b053e587b",
}
GAMMA = np.deg2rad(np.arange(-180, 181, 10))
RADII = np.arange(37) * 10.0
THETA = mai.THETA
P = mai.POLES
SCALE = 1.5
TRAIN = np.arange(0, 60, 2)
HELD = np.arange(1, 60, 2)


def verify_native():
    mai.verify_native()
    root = Path(__file__).resolve().parents[1]
    for m, pin in PINS.items():
        p = root / "benchmarks" / (m.__name__.split(".")[-1] + ".py")
        if Path(m.__file__).resolve() != p or mai.sha(p.read_bytes()) != pin:
            raise ValueError(f"Source adapter identity mismatch: {m.__name__}")


def metric(x):
    x = np.asarray(x)
    if not x.size or not np.isfinite(x).all():
        raise ValueError("Expected finite nonempty residuals")
    return {"rms": float(np.sqrt(np.mean(x * x))), "max_abs": float(np.max(abs(x)))}


def trapcum(y, grid, axis):
    """Cumulative trapezoid using actual endpoints, no periodic overwrite."""
    p = np.moveaxis(y, axis, 0)
    h = np.diff(grid).reshape((-1,) + (1,) * (p.ndim - 1))
    integral = np.concatenate([np.zeros_like(p[:1]), np.cumsum((p[:-1] + p[1:]) * h / 2, axis=0)])
    return np.moveaxis(integral, 0, axis)


def polar_components(lam, gamma, radii):
    er = np.column_stack([-np.sin(gamma), np.cos(gamma)])
    eg = np.column_stack([-np.cos(gamma), -np.sin(gamma)])
    radial = np.einsum("grti,gi->grt", lam, er)
    angular = np.einsum("grti,gi->grt", lam, eg) * radii[None, :, None]
    return radial, angular, er, eg


def current_loops(lam, cur):
    """Trapezoidal source flux line integrals on actual chord cells."""
    radial = cur[:, 1:] - cur[:, :-1]
    angular = cur[1:] - cur[:-1]
    a = np.einsum("grti,gri->grt", (lam[:, 1:] + lam[:, :-1]) / 2, radial)
    b = np.einsum("grti,gri->grt", (lam[1:] + lam[:-1]) / 2, angular)
    return a[:-1] + b[:, 1:] - a[1:] - b[:, :-1]


def local_jacobian(lam, gamma, radii):
    """Central difference current Jacobian at interior radial/gamma points only."""
    _, _, er, eg = polar_components(lam, gamma, radii)
    dr = (lam[1:-1, 2:] - lam[1:-1, :-2]) / (radii[2:] - radii[:-2])[None, :, None, None]
    dg = (lam[2:, 1:-1] - lam[:-2, 1:-1]) / (gamma[2:] - gamma[:-2])[:, None, None, None]
    dg = dg / radii[None, 1:-1, None, None]
    j = np.einsum("grti,gj->grtij", dr, er[1:-1]) + np.einsum("grti,gj->grtij", dg, eg[1:-1])
    return j


def harmonic(y, derivative=False):
    """Train only even angular knots; evaluate only odd held knots."""
    a = mai.basis(THETA[TRAIN])
    b = mai.basis(THETA[HELD], derivative)
    fit = np.linalg.lstsq(a, y.reshape(-1, 61)[:, TRAIN].T, rcond=None)[0].T
    return (fit @ b.T).reshape(y.shape[:-1] + (len(HELD),))


def torque_increment(lam_d, lam_q, id_a, iq_a, dw_dtheta):
    # W is amplitude-invariant dq normalized coenergy. Convert electrical
    # angle derivative to mechanical angle and restore 3-phase scale.
    return SCALE * P * (lam_d * iq_a - lam_q * id_a + dw_dtheta)


def cycle_balance(lam, current, torque_increment_nm, coenergy, theta):
    """Physical incremental cycle balance, with independently formed J*flux."""
    jflux = np.stack([-lam[..., 1], lam[..., 0]], axis=-1)
    cross = np.sum(current[..., None, :] * jflux, axis=-1)
    work = SCALE * trapcum(cross, theta, axis=-1)[..., -1]
    i_delta = SCALE * np.sum(current * (lam[..., -1, :] - lam[..., 0, :]), axis=-1)
    mech = trapcum(torque_increment_nm, theta, axis=-1)[..., -1] / P
    storage = i_delta - SCALE * (coenergy[..., -1] - coenergy[..., 0])
    return work + i_delta - mech - storage, storage, mech


def canonical_mask():
    use = np.ones((36, 37), dtype=bool)
    use[:, 0] = False
    use[0, 0] = True
    return use


def replay(files):
    from scipy.integrate import cumulative_simpson

    mat, idq = mai.get_arrays(files)
    # Source 37 gamma × 63 radial (0..620), 61 rotor angle points. Rated
    # radial subset 0..360 includes both raw gamma endpoints.
    lam = np.stack([mat[n] for n in mai.FIELDS[:2]], axis=-1).reshape(37, 63, 61, 2)[:, :37]
    torque = mat[mai.FIELDS[2]].reshape(37, 63, 61)[:, :37]
    current = idq.reshape(37, 63, 2)[:, :37]
    raw_endpoint = lam[:, :, 60] - lam[:, :, 0]
    torque_endpoint = torque[:, :, 60] - torque[:, :, 0]
    radial, angular, _, _ = polar_components(lam, GAMMA, RADII)
    wt = trapcum(radial, RADII, axis=1)
    at = trapcum(angular, GAMMA, axis=0)
    ws = cumulative_simpson(radial, x=RADII, axis=1, initial=0.0)
    ars = cumulative_simpson(angular, x=GAMMA, axis=0, initial=0.0)
    path_t = wt[:1] + at - wt
    path_s = ws[:1] + ars - ws
    loop = current_loops(lam, current)
    jac = local_jacobian(lam, GAMMA, RADII)
    asym = jac[..., 0, 1] - jac[..., 1, 0]
    sym = (jac + jac.swapaxes(-1, -2)) / 2.0
    eig = np.linalg.eigvalsh(sym)[..., 0]
    # Distinct held angular samples: pure torque increment consistency uses
    # actual held flux in first comparison, then entirely held waveform from
    # training fit in a separate comparison.
    use = canonical_mask()
    di = current[:36, :, None, 0]
    qi = current[:36, :, None, 1]
    ld = lam[:36, :, HELD, 0]
    lq = lam[:36, :, HELD, 1]
    t0 = torque[0, 0, HELD]
    target = torque[:36, :, HELD] - t0
    cross = torque_increment(ld, lq, di, qi, 0.0)
    dwt = harmonic(wt[:36], True)
    dws = harmonic(ws[:36], True)
    dwa = harmonic((ws[:1] + ars)[:36], True)
    fd = (wt[:36, :, HELD + 1] - wt[:36, :, HELD - 1]) / (2 * math.tau / 60)
    ld_fit = harmonic(lam[:36, :, :, 0])
    lq_fit = harmonic(lam[:36, :, :, 1])
    rows = {
        "cross_only_held_source_flux": cross,
        "harmonic_trapezoid_radial_held_source_flux": torque_increment(ld, lq, di, qi, dwt),
        "harmonic_simpson_radial_held_source_flux": torque_increment(ld, lq, di, qi, dws),
        "harmonic_simpson_angular_path_held_source_flux": torque_increment(ld, lq, di, qi, dwa),
        "center_difference_trapezoid_held_source_flux": torque_increment(ld, lq, di, qi, fd),
        "harmonic_simpson_radial_all_held_flux_predicted": torque_increment(
            ld_fit, lq_fit, di, qi, dws
        ),
    }
    contrasts = {}
    for name, pred in rows.items():
        err = (pred - target)[use]
        contrasts[name] = {
            "torque_increment_error_Nm": metric(err),
            "over_P7_local_reference_0p1Nm_count": int(np.count_nonzero(abs(err) > 0.1)),
            "held_points": int(err.size),
        }
    # Gauge consistency. Zero-current torque is the derivative of the
    # angle-dependent zero-current coenergy gauge, but absolute offset is unknown.
    # Exact periodic gauge would require net mechanical work=0 over one electrical cycle.
    gauge_work = trapcum(torque[0, 0], THETA, axis=0)[-1] / P
    # Independent fixed-current cycle identity: use raw source flux end-start,
    # cross term trapezoidal integral, and measured/FEM torque increment
    # integral, not a source power invented by the balance identity.
    diagnostics = {}
    for name, energy in (
        ("trapezoid_radial", wt),
        ("simpson_radial", ws),
        ("simpson_angular_path", ws[:1] + ars),
    ):
        residual, storage_delta, incremental_work = cycle_balance(
            lam[:36], current[:36], torque[:36] - torque[0, 0], energy[:36], THETA
        )
        diagnostics[name] = {
            "cycle_port_residual_J": metric(residual[use]),
            "storage_delta_J": metric(storage_delta[use]),
            "mechanical_work_J": metric(incremental_work[use]),
        }
    # Existing P7 guard does not accept even the first nonzero source radius.
    try:
        p7_angle_flux.AngleFlux.current(np.array([10.0, 0.0]))
    except ValueError:
        p7_reject = True
    else:
        p7_reject = False
    if not p7_reject:
        raise RuntimeError("Existing P7 guard unexpectedly changed")
    return {
        "schema": "oeal.mai.energy-admission-diagnostic/1",
        "base": BASE,
        "wave8_patch_sha256": WAVE8_PATCH_SHA,
        "source_doi": "10.3390/machines11080784",
        "dataset_doi": "10.5281/zenodo.7866449",
        "source_hashes": {
            k: {"bytes": n, "sha256": h, "md5": m} for k, (n, h, m) in mai.SOURCES.items()
        },
        "native_source_adapter_pins": {m.__name__: h for m, h in PINS.items()},
        "unique_rated_AP": int(use.sum()),
        "above_rated_rejected_AP": 936,
        "raw_flux_endpoint_max_Wb": np.max(abs(raw_endpoint), axis=(0, 1)).tolist(),
        "raw_torque_endpoint_max_Nm": float(np.max(abs(torque_endpoint))),
        "current_loop_count": int(loop.size),
        "current_chord_circulation_normalized_J": metric(loop),
        "raw_path_trapezoid_delta_normalized_J": metric(path_t),
        "raw_path_simpson_delta_normalized_J": metric(path_s),
        "radial_quadrature_difference_normalized_J": metric(ws - wt),
        "angular_quadrature_difference_normalized_J": metric(ars - at),
        "trapezoid_gamma_circle_closure_normalized_J": metric(at[-1]),
        "simpson_gamma_circle_closure_normalized_J": metric(ars[-1]),
        "local_jacobian_count": int(asym.size),
        "raw_reciprocity_residual_H": metric(asym),
        "symmetric_part_min_eigenvalue_H": float(eig.min()),
        "symmetric_part_nonpositive_count": int(np.count_nonzero(eig <= 0)),
        "held_angle_count": len(HELD),
        "train_angle_count": len(TRAIN),
        "torque_increment_contrasts": contrasts,
        "zero_current_gauge_cycle_mechanical_work_J": float(gauge_work),
        "zero_current_gauge_relative_coenergy_offset_normalized_J": float(gauge_work / SCALE),
        "zero_current_torque_endpoint_delta_Nm": float(torque[0, 0, 60] - torque[0, 0, 0]),
        "fixed_current_cycle_diagnostics": diagnostics,
        "P7_fixed_local_guard_rejects_first_nonzero_source_radius": p7_reject,
        "P7_0p1Nm_reference_only_not_transferable_acceptance_threshold": True,
        "raw_data_proven_nonconservative": False,
        "angle_dependent_energy_model_admitted": False,
        "native_closed_loop_verified": False,
        "independent_hardware_verified": False,
        "scientific_acceptance": False,
        "remaining_gate": "Converged conservative fit on rated map with independent "
        "flux/torque holdout, "
        "gauge/seam and angular/phase convention resolution, validated current-flux "
        "inversion and energy ports. P7 fixed 2A local assumptions incompatible; "
        "P8 angle-averaged fit is not a 3D angular plant.",
        "scope": "Quadrature and finite-difference diagnostics of raw FEM source grid. "
        "No mesh refinement "
        "data or numerical uncertainty supplied; residuals are not proof of physical violation. "
        "No seam edits or author ILC/NN data, no raw redistribution.",
    }


def run(root, out, verify_only=False):
    target = Path(out)
    if not verify_only and (target.exists() or target.is_symlink()):
        raise ValueError("Output directory must be fresh")
    verify_native()
    report = replay(mai.read_sources(root))
    result = mai.json_bytes(report)
    receipt = mai.json_bytes(
        {
            "schema": "oeal.mai.energy-admission-receipt/1",
            "artifacts": {"result.json": {"bytes": len(result), "sha256": mai.sha(result)}},
        }
    )
    files = {"result.json": result, "receipt.json": receipt}
    if verify_only:
        if target.is_symlink() or not target.is_dir():
            raise ValueError("Missing or linked output directory")
        if {p.name for p in target.iterdir()} != set(files):
            raise ValueError("Unexpected receipt inventory")
        for name, expected in files.items():
            p = target / name
            if p.is_symlink() or not p.is_file() or p.read_bytes() != expected:
                raise ValueError(f"Receipt replay mismatch: {name}")
    else:
        with tempfile.TemporaryDirectory(dir=target.parent) as temp:
            stage = Path(temp) / "result"
            stage.mkdir()
            for name, data in files.items():
                p = stage / name
                p.write_bytes(data)
                if p.read_bytes() != data:
                    raise RuntimeError("Staged bytes differ")
            if target.exists() or target.is_symlink():
                raise ValueError("Output directory must remain fresh")
            stage.rename(target)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        run(args.source_root, args.out, args.verify_only)
    except (ImportError, OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
