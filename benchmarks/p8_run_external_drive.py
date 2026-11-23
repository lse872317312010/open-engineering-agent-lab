"""Run an external fitted magnetic model with explicit domain and error budgets."""
import argparse
import hashlib
import json
import math
from importlib.metadata import version
from pathlib import Path

import numpy as np
from guarded_magnetic_map import (
    DQ_SCALAR_TYPES,
    GuardedMagneticMap,
    MagneticDomainError,
    TrainingHull,
)
from p8_evaluate_final_holdout import HOLDOUT_METRICS
from p8_fit_external import check_source_compatibility, load_points, load_source_manifest

RADIUS_MARGIN = 1 + 64 * np.finfo(float).eps


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def positive(cfg, name):
    value = cfg[name]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be numeric")
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be finite and positive")
    return float(value)


def bounds(cfg, name):
    value = cfg[name]
    if not isinstance(value, list) or len(value) != 4:
        raise ValueError(f"{name} must contain [d_min, d_max, q_min, q_max]")
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in value):
        raise ValueError(f"{name} entries must be numeric")
    if not all(math.isfinite(x) for x in value) or value[0] >= value[1] or value[2] >= value[3]:
        raise ValueError(f"{name} bounds must be finite and ascending")
    return value


def rectangle(limits):
    def contains(z):
        if type(z) in DQ_SCALAR_TYPES:
            return np.bool_(limits[0] <= z.real <= limits[1] and limits[2] <= z.imag <= limits[3])
        z = np.asarray(z)
        return ((z.real >= limits[0]) & (z.real <= limits[1])
                & (z.imag >= limits[2]) & (z.imag <= limits[3]))
    return contains


def within_radius(dq, radius):
    return np.abs(dq) <= radius * RADIUS_MARGIN


def dq_domain(limits, hull=None, radius=None):
    box = rectangle(limits)

    def contains(dq):
        inside = box(dq)
        if hull is not None:
            inside = inside & hull.contains(dq)
        if radius is not None:
            inside = inside & within_radius(dq, radius)
        return inside

    return contains


def load_training_domain(path, fit):
    if sha(path) != fit["input_sha256"]["train"]:
        raise ValueError("training-domain file does not match the fitted training input")
    current, flux = load_points(path)
    return TrainingHull(current), TrainingHull(flux), flux


def training_d_axis_interval(hull, limits):
    """Intersect the training polygon and configured rectangle with q = 0."""
    d_min, d_max, q_min, q_max = limits
    d_normal, _, offset = hull.equations.T
    if not q_min <= 0 <= q_max or np.any(offset[d_normal == 0] > 0):
        return None
    lower = d_normal < 0
    upper = d_normal > 0
    lo = float(np.max(-offset[lower] / d_normal[lower], initial=d_min))
    hi = float(np.min(-offset[upper] / d_normal[upper], initial=d_max))
    return [lo, hi] if lo < hi else None


def supported_pm_flux(training_flux, inverse_map, domain, residual_limit=1e-8, *, interval=None):
    """Find the zero-current flux without querying outside geometric support."""
    from scipy.optimize import root_scalar

    axis = np.unique(training_flux.real).astype(complex)
    inside = axis[domain(axis)].real
    projections = [float(inside[0]), float(inside[-1])] if len(inside) >= 2 else None

    def d_current(d):
        return float(inverse_map(d).real)

    # Prefer the previous sampled endpoints, falling back to the continuous intersection
    # when the training coordinates do not sample both sides of the supported root.
    for bracket in (projections, interval):
        if bracket is None or not np.all(domain(np.asarray(bracket, dtype=complex))):
            continue
        left, right = (d_current(d) for d in bracket)
        if min(left, right) <= 0 <= max(left, right):
            break
    else:
        raise ValueError("training flux support does not give a d-axis root bracket")
    result = root_scalar(d_current, bracket=bracket, method="brentq")
    if not result.converged or not math.isfinite(result.root):
        raise ValueError("zero-current flux solve did not converge within training support")
    residual = float(abs(inverse_map(result.root)))
    if residual > residual_limit:
        raise ValueError("the d-axis flux root does not give zero dq current within tolerance")
    return {"bracket_wb": bracket, "inverse_zero_current_flux_wb": float(result.root),
            "inverse_residual_a": residual, "inverse_residual_limit_a": residual_limit}


def finite_number(cfg, name):
    value = cfg[name]
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return float(value)


def validate_fit(folder, cfg):
    summary_path = folder / "summary.json"
    fit = json.loads(summary_path.read_text(encoding="utf-8"))
    paths = {name: folder / (name + "-model.npz") for name in ("flux", "current")}
    for name, path in paths.items():
        if sha(path) != fit["model_sha256"][name]:
            raise ValueError(f"{name} model hash does not match fit summary")
    gates = (("flux_error_wb", "max_validation_flux_rmse_wb"),
             ("current_error_a", "max_validation_current_rmse_a"))
    for result_name, config_name in gates:
        budget = positive(cfg, config_name)
        observed = fit["results"]["validation"][result_name]["rmse"]
        if (isinstance(observed, bool) or not isinstance(observed, (int, float))
                or not math.isfinite(observed) or observed < 0 or observed > budget):
            raise ValueError(f"validation budget failed: {result_name}")
    pole_pairs = fit["nominal"]["pole_pairs"]
    if isinstance(pole_pairs, bool) or not isinstance(pole_pairs, int) or pole_pairs < 1:
        raise ValueError("invalid fit pole_pairs")
    return fit, paths, pole_pairs


def validate_final_evidence(fit_dir, fit, holdout, budget, evidence):
    """Verify evidence identity and all four declared holdout metrics and limits."""
    report = json.loads(evidence.read_text(encoding="utf-8"))
    limits = json.loads(budget.read_text(encoding="utf-8"))
    if report.get("passed") is not True:
        raise ValueError("final holdout did not pass")
    expected = {
        "train": fit["input_sha256"]["train"],
        "validation": fit["input_sha256"]["validation"],
        "holdout": sha(holdout),
        "budget": sha(budget),
    }
    if report.get("input_sha256") != expected:
        raise ValueError("final holdout inputs do not match fit and supplied files")
    if (report.get("fit_summary_sha256") != sha(fit_dir / "summary.json")
            or report.get("model_sha256") != fit["model_sha256"]):
        raise ValueError("final evidence does not match fit summary or models")
    source_manifests = fit.get("source_manifests")
    if (not isinstance(source_manifests, dict)
            or report.get("source_manifests") != source_manifests):
        raise ValueError("final evidence source manifests do not match fit")
    holdout_manifest = load_source_manifest(holdout)
    if report.get("holdout_source_manifest") != holdout_manifest:
        raise ValueError("final evidence source manifest does not match the holdout file")
    pole_pairs = fit["nominal"]["pole_pairs"]
    train_manifest = source_manifests["train"]
    check_source_compatibility(train_manifest, source_manifests["validation"], pole_pairs)
    check_source_compatibility(train_manifest, holdout_manifest, pole_pairs)
    current, _ = load_points(holdout)
    points = report.get("points")
    if type(points) is not int or points != len(current):
        raise ValueError("final evidence point count does not match the holdout file")
    checks = report.get("checks", {})
    recorded = report.get("budgets", {})
    for key, (quantity, metric) in HOLDOUT_METRICS.items():
        limit = positive(limits, key)
        recorded_limit = recorded.get(key)
        value = report["errors"][quantity][metric]
        if (isinstance(recorded_limit, bool) or recorded_limit != limit
                or checks.get(key) is not True
                or isinstance(value, bool) or not isinstance(value, (int, float))
                or not math.isfinite(value) or value < 0 or value > limit):
            raise ValueError(f"final holdout budget mismatch or failure: {key}")
    return report


def audit_point_support(points, limits, hull):
    """Recompute box and half-plane membership separately from the live guard."""
    d_min, d_max, q_min, q_max = limits
    dq = np.column_stack((points.real, points.imag))
    inside_rectangle = (dq >= [d_min, q_min]) & (dq <= [d_max, q_max])
    finite = np.isfinite(points)
    in_box = finite & np.all(inside_rectangle, axis=1)
    if hull is None:
        return in_box, None
    a, b, c = hull.equations.T
    finite_points = np.where(finite, points, 0j)
    facet_values = finite_points.real[:, None] * a + finite_points.imag[:, None] * b + c
    in_hull = finite & np.all(facet_values <= hull.tolerance, axis=1)
    return in_box & in_hull, in_hull


def save_solver_flux_audit(output, rhs_calls, flux_bounds, *, hull=None, currents=None,
                           radius=None, current_limits=None, current_hull=None):
    trace = np.array(rhs_calls, dtype=[
        ("time_s", "f8"), ("flux_dq_wb", "c16"),
        ("map_calls", "i8"), ("map_rejections", "i8"),
    ])
    flux = trace["flux_dq_wb"]
    # Check the recorded machine states independently of the map's runtime predicate.
    in_domain, in_hull = audit_point_support(flux, flux_bounds, hull)
    raw = {}
    if hull is not None:
        raw.update(training_hull_equations=hull.equations, in_training_hull=in_hull,
                   training_hull_tolerance_wb=hull.tolerance)
    guard_matches = ((trace["map_calls"] == in_domain)
                     & (trace["map_rejections"] == ~in_domain))
    path = output / "solver-flux-audit.npz"
    current_audit = {}
    if currents is not None:
        current = np.asarray(currents, dtype=complex)
        if current.shape != flux.shape:
            raise ValueError("solver current and flux traces must have matching lengths")
        finite = np.isfinite(current)
        unavailable = int(np.count_nonzero(~finite))
        raw["rhs_current_dq_a"] = current
        if radius is not None:
            exceeds = finite & ~within_radius(current, radius)
            current_audit["current_radius_audit"] = {
                "radius_a": radius, "outside": int(np.count_nonzero(exceeds)),
                "unavailable": unavailable,
            }
            raw["current_outside_radius"] = exceeds
        if current_limits is not None:
            admitted, in_current_hull = audit_point_support(current, current_limits, current_hull)
            rejected = np.flatnonzero(finite & ~admitted)
            current_audit["current_geometry_audit"] = {
                "limits_a": current_limits, "outside": int(rejected.size),
                "unavailable": unavailable,
                "first_outside_call_index": int(rejected[0]) if rejected.size else None,
            }
            raw["current_in_geometry"] = admitted
            if current_hull is not None:
                raw.update(current_training_hull_equations=current_hull.equations,
                           current_in_training_hull=in_current_hull,
                           current_training_hull_tolerance_a=current_hull.tolerance)
    np.savez_compressed(path, rhs=trace, in_domain=in_domain, guard_matches=guard_matches, **raw)
    outside = np.flatnonzero(~in_domain)
    invalid_times = int(np.count_nonzero(~np.isfinite(trace["time_s"])))
    mismatches = int(np.count_nonzero(~guard_matches))
    report = {"file": path.name, "sha256": sha(path), "rhs_calls": len(trace),
              "outside_flux_domain": int(outside.size),
              "first_outside_call_index": int(outside[0]) if outside.size else None,
              "guard_mismatches": mismatches, "invalid_times": invalid_times,
              "passed": bool(len(trace) and not (outside.size or mismatches or invalid_times))}
    report.update(current_audit)
    report["passed"] = report["passed"] and all(
        not (record["outside"] or record["unavailable"]) for record in current_audit.values()
    )
    return report


def voltage_signals(result, plant_time):
    """Collect the upstream model and controller time series on their own clocks."""
    from motulator.common.utils import complex2abc

    machine, converter = result.mdl.machine, result.mdl.converter
    physical = {"plant_time_s": plant_time,
                "applied_voltage_dq_v": machine.u_s_ab * machine.exp_j_theta_m.conj(),
                "applied_line_voltage_span_v": np.ptp(complex2abc(machine.u_s_ab), axis=0),
                "plant_dc_voltage_v": converter.u_dc}
    control, ref = result.ctrl, result.ctrl.ref
    commanded = {"controller_time_s": control.t,
                 "voltage_command_abs_v": np.abs(ref.u_s),
                 "voltage_limited_abs_v": np.abs(ref.u_s_lim),
                 "flux_reference_wb": ref.psi_s,
                 "torque_reference_nm": ref.tau_M,
                 "speed_reference_rad_s": ref.w_M}
    for length, group in ((len(plant_time), physical), (len(control.t), commanded)):
        if not length or any(
            np.shape(values) != (length,) or not np.isfinite(values).all()
            for values in group.values()
        ):
            raise ValueError("upstream voltage time series is incomplete or nonfinite")
    return physical | commanded


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fit-dir", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--holdout", type=Path, required=True)
    parser.add_argument("--holdout-budget", type=Path, required=True)
    parser.add_argument("--final-evidence", type=Path, required=True)
    parser.add_argument("--training-domain", type=Path,
                        help="intersect the declared boxes with the fitted training input hulls")
    parser.add_argument("--save-voltage-trace", action="store_true",
                        help="export applied terminal voltage and controller voltage references")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    fit, paths, pole_pairs = validate_fit(args.fit_dir, cfg)
    final = validate_final_evidence(
        args.fit_dir, fit, args.holdout, args.holdout_budget, args.final_evidence
    )
    flux_bounds = bounds(cfg, "flux_domain_wb")
    current_bounds = bounds(cfg, "current_domain_a")
    params = {name: positive(cfg, name) for name in (
        "resistance_ohm", "inertia_kg_m2", "dc_voltage_v", "current_limit_a",
        "speed_bandwidth_hz", "duration_s",
    )}
    controller_parameters = {
        name: positive(cfg, f"controller_{name}") if f"controller_{name}" in cfg else params[name]
        for name in ("resistance_ohm", "inertia_kg_m2")
    }
    speed_ref = finite_number(cfg, "speed_reference_rad_s")
    radius = positive(cfg, "current_domain_radius_a") if "current_domain_radius_a" in cfg else None
    max_step = positive(cfg, "solver_max_step_s") if "solver_max_step_s" in cfg else None
    load_torque = load_time = None
    if "load_step_nm" in cfg or "load_step_time_s" in cfg:
        load_torque = finite_number(cfg, "load_step_nm")
        load_time = finite_number(cfg, "load_step_time_s")
        if not 0 <= load_time < params["duration_s"]:
            raise ValueError("load_step_time_s must be within the requested simulation interval")
    current_hull = flux_hull = training_flux = None
    if args.training_domain is not None:
        current_hull, flux_hull, training_flux = load_training_domain(args.training_domain, fit)
    flux_domain = dq_domain(flux_bounds, flux_hull)
    current_domain = dq_domain(current_bounds, current_hull, radius)
    if args.output.exists() and any(args.output.iterdir()):
        raise ValueError("output directory must be empty")
    args.output.mkdir(parents=True, exist_ok=True)
    import matplotlib.pyplot as plt
    import motulator.drive.control.sm as control
    import motulator.drive.gradnet as gn
    from motulator.drive import model

    plant_map = GuardedMagneticMap(
        gn.CurrentMap(gn.load_gradnet(paths["current"])), flux_domain
    )
    control_map = GuardedMagneticMap(
        gn.FluxMap(gn.load_gradnet(paths["flux"])), current_domain
    )
    rhs_calls = []
    track_current = radius is not None or current_hull is not None
    rhs_currents = [] if track_current else None

    def save_audit():
        return save_solver_flux_audit(
            args.output, rhs_calls, flux_bounds, hull=flux_hull, currents=rhs_currents,
            radius=radius, current_limits=current_bounds if track_current else None,
            current_hull=current_hull,
        )

    class AuditedDrive(model.Drive):
        def rhs(self, t, state_list):
            calls_before = plant_map.evaluations
            rejections_before = plant_map.rejected
            current = complex(math.nan, math.nan)
            try:
                derivative = super().rhs(t, state_list)
                if track_current:
                    current = self.machine.out.i_s_dq
                    if not current_domain(current):
                        raise MagneticDomainError("solver current is outside the declared domain")
                return derivative
            finally:
                rhs_calls.append((t, self.machine.state.psi_s_dq,
                                  plant_map.evaluations - calls_before,
                                  plant_map.rejected - rejections_before))
                if rhs_currents is not None:
                    rhs_currents.append(current)

    solver_cfg = model.SolverCfg(max_step=max_step)
    audit = None
    initialization = None
    stage = "plant_initialization"
    plant_parameters = {"n_p": pole_pairs, "R_s": params["resistance_ohm"]}
    estimate_parameters = {"n_p": pole_pairs, "R_s": controller_parameters["resistance_ohm"]}

    def construct_with_supported_flux(constructor, parameters):
        # The public class supports forward-only initialization, then uses the supplied inverse.
        par = constructor(**parameters, psi_s_dq_fcn=control_map)
        initialization["forward_zero_current_flux_wb"] = float(par.psi_f)
        par.i_s_dq_fcn = plant_map
        par.psi_f = initialization["inverse_zero_current_flux_wb"]
        return par

    try:
        if training_flux is not None:
            residual_limit = 1e-8 * max(1.0, fit.get("base_current_a", 1.0))
            initialization = supported_pm_flux(
                training_flux, plant_map, flux_domain, residual_limit,
                interval=training_d_axis_interval(flux_hull, flux_bounds),
            )
            plant_par = construct_with_supported_flux(
                model.SaturatedSynchronousMachinePars, plant_parameters,
            )
        else:
            plant_par = model.SaturatedSynchronousMachinePars(
                **plant_parameters, i_s_dq_fcn=plant_map,
            )
        mechanics = model.MechanicalSystem(J=params["inertia_kg_m2"])
        if load_torque is not None:
            mechanics.set_external_load_torque(lambda t: load_torque if t >= load_time else 0.0)
        plant = AuditedDrive(
            model.SynchronousMachine(plant_par),
            mechanics,
            model.VoltageSourceConverter(u_dc=params["dc_voltage_v"]),
            sensors=model.DriveSensors(theta_M=model.Sensor()),
        )
        stage = "controller_initialization"
        if initialization is not None:
            estimated = construct_with_supported_flux(
                control.SaturatedSynchronousMachinePars, estimate_parameters,
            )
        else:
            estimated = control.SaturatedSynchronousMachinePars(
                **estimate_parameters, i_s_dq_fcn=plant_map, psi_s_dq_fcn=control_map,
            )
        controller_inertia = controller_parameters["inertia_kg_m2"]
        ctrl_cfg = control.FluxVectorControllerCfg(
            i_s_max=params["current_limit_a"], J=controller_inertia, alpha_i=0,
            alpha_o=2 * math.pi * 8, sensorless=False, online_ref=True
        )
        ctrl = control.VectorControlSystem(
            control.FluxVectorController(estimated, ctrl_cfg),
            control.SpeedController(J=controller_inertia,
                                    alpha_s=2 * math.pi * params["speed_bandwidth_hz"]),
        )
        ctrl.set_speed_ref(lambda t: speed_ref if t > 0.01 else 0.0)
        stage = "simulation"
        result = model.Simulation(plant, ctrl, show_progress=False, cfg=solver_cfg).simulate(
            t_stop=params["duration_s"]
        )
        if not result.success:
            raise RuntimeError("motulator simulation did not complete")
        t = np.asarray(result.mdl.t)
        speed = np.asarray(result.mdl.machine.w_M)
        torque = np.asarray(result.mdl.machine.tau_M)
        flux = np.asarray(result.mdl.machine.psi_s_dq)
        current = np.asarray(result.mdl.machine.i_s_dq)
        load = np.asarray(result.mdl.mechanics.tau_L)
        if (not len(t) or t[-1] < params["duration_s"] * 0.999
                or not all(np.isfinite(x).all() for x in (t, speed, torque, flux, current, load))):
            raise ValueError("simulation result is incomplete or nonfinite")
        if track_current and not current_domain(current).all():
            raise MagneticDomainError("saved machine current is outside the declared domain")
        voltages = voltage_signals(result, t) if args.save_voltage_trace else None
        audit = save_audit()
        if not audit["passed"]:
            raise RuntimeError("solver flux audit failed")
    except Exception as exc:
        if audit is None:
            audit = save_audit()
        failure = {"error_type": type(exc).__name__, "message": str(exc),
                   "stage": stage, "initialization": initialization,
                   "inverse_map_first_rejection": plant_map.first_rejection,
                   "forward_map_first_rejection": control_map.first_rejection,
                   "plant_calls": plant_map.evaluations, "plant_rejected": plant_map.rejected,
                   "controller_calls": control_map.evaluations,
                   "controller_rejected": control_map.rejected,
                   "solver": solver_cfg.solver, "flux_domain_wb": flux_bounds,
                   "drive_config_sha256": sha(args.config),
                   "final_evidence_sha256": sha(args.final_evidence),
                   "model_sha256": fit["model_sha256"], "solver_flux_audit": audit}
        if args.training_domain is not None:
            failure["training_domain_sha256"] = sha(args.training_domain)
        (args.output / "failure.json").write_text(json.dumps(failure, indent=2), encoding="utf-8")
        raise
    np.savez_compressed(args.output / "trajectory.npz", time_s=t, speed_rad_s=speed,
                        torque_nm=torque, flux_dq_wb=flux, current_dq_a=current,
                        external_load_nm=load)
    fig, axes = plt.subplots(2, 1, figsize=(8, 7), sharex=True)
    axes[0].plot(t, speed)
    axes[0].set_ylabel("Mechanical speed (rad/s)")
    axes[1].plot(t, torque)
    axes[1].set(xlabel="Time (s)", ylabel="Electromagnetic torque (Nm)")
    fig.tight_layout()
    fig.savefig(args.output / "trajectory.png", dpi=150)
    plt.close(fig)
    report = {
        "fit_summary_sha256": sha(args.fit_dir / "summary.json"),
        "drive_config_sha256": sha(args.config),
        "final_evidence_sha256": sha(args.final_evidence),
        "final_holdout_sha256": sha(args.holdout),
        "final_budget_sha256": sha(args.holdout_budget),
        "final_holdout_checks": final["checks"],
        "model_sha256": {name: sha(path) for name, path in paths.items()},
        "versions": {name: version(name) for name in ("motulator", "numpy", "scipy")},
        "declared_config": cfg, "fit_validation": fit["results"]["validation"],
        "time_end_s": float(t[-1]), "samples": len(t),
        "plant_map_calls": plant_map.evaluations,
        "plant_jacobian_calls": plant_map.jacobian_evaluations,
        "control_map_calls": control_map.evaluations,
        "control_jacobian_calls": control_map.jacobian_evaluations,
        "solver": solver_cfg.solver,
        "solver_flux_audit": audit,
        "initialization": initialization,
        "limitations": [
            "rectangles and validation budgets are user declarations, not physical proof",
            "source checks compare user-declared metadata",
            "holdout provenance and independence require external evidence",
            "evidence JSON is unsigned",
            "RHS trace covers magnetic flux states evaluated by the solver",
            "online reference, averaged converter; no inverter device nonlinearity",
            "no losses, temperature dynamics, torque-map accuracy or control optimization",
        ],
    }
    if args.training_domain is not None:
        report["training_domain_sha256"] = sha(args.training_domain)
    if voltages is not None:
        voltage_path = args.output / "voltage-trace.npz"
        np.savez_compressed(voltage_path, **voltages)
        report["voltage_trace"] = {"file": voltage_path.name, "sha256": sha(voltage_path)}
    (args.output / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
