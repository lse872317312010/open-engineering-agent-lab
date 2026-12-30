"""Shi/Sheng source-conditioned LPTN parameter sensitivity on native thermal ports."""

import argparse
import hashlib
import inspect
import json
import math
from pathlib import Path

import numpy as np

from oeal.multiphysics import ThermalParameters, thermal_rhs

DOI = "10.3390/en19041031"
PDF_URL = "https://mdpi-res.com/d_attachment/energies/energies-19-01031/article_deploy/energies-19-01031.pdf"
PDF_SHA = "0cbf68014e92189e431d39d3197d18c4f84ded2b5ca5f7839692c6a3b4e127f1"
NATIVE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
ALPHA = 0.00393
F = 0.05
DT = 1.0
WINDOW = 180
P0 = np.array([6.1, 60.0, 1.0])
TRUE = np.array([9.1, 60.0, 1.0])
# Native three-state representative winding/case/board; not the paper 39-node geometry.
RWC, RBC, RBA, CC, CB = 0.8, 1.2, 2.4, 200.0, 25.0
PARAMETERS = ("case_ambient_resistance", "winding_capacity", "copper_loss_scale")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def canonical(o):
    return (json.dumps(o, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def source(path):
    p = Path(path).absolute()
    if not p.is_file() or p.resolve() != p or p.stat().st_size != 5572430:
        raise ValueError("Shi exact source PDF missing, linked or wrong size")
    if sha(p.read_bytes()) != PDF_SHA:
        raise ValueError("Shi source PDF identity differs")


def config(p, ambient):
    r, c, _ = p
    return ThermalParameters(
        winding_j_per_k=float(c),
        case_j_per_k=CC,
        board_j_per_k=CB,
        winding_case_k_per_w=RWC,
        case_ambient_k_per_w=float(r),
        board_case_k_per_w=RBC,
        board_ambient_k_per_w=RBA,
        ambient_c=float(ambient),
    )


def weights(n):
    return -np.expm1(-np.arange(1, n + 1) / (F * n)) / -math.expm1(-1 / F)


def forcing(n):
    # Deterministic synthetic losses and boundary; 1-Hz timestamp convention.
    t = np.arange(n, dtype=float)
    pw = 5 + 2 * (np.sin(2 * np.pi * t / 130.0) > 0) + 1.5 * (t >= 360)
    pb = 0.6 + 0.3 * (np.cos(2 * np.pi * t / 75.0) > 0)
    ambient = 25 + 0.3 * np.sin(2 * np.pi * t / 600.0)
    measured_tw = 25 + 10 * (1 - np.exp(-t / 100.0))
    return np.column_stack((pw, pb, ambient, measured_tw))


def simulate(p, inputs, *, feedback=False, sensitivity=False, ignore_chain=False, x0=None):
    r, c, scale = np.asarray(p, dtype=float)
    if min(r, c, scale) <= 0:
        raise ValueError("nonphysical thermal parameter")
    x = np.array([25.0, 25.0, 25.0] if x0 is None else x0, dtype=float)
    s = np.zeros((3, 3))
    tshape = []
    sens = []
    for p20, pb, ambient, measured_tw in inputs:
        tw, tc, _tb = x
        t_loss = tw if feedback else measured_tw
        u = p20 * (1 + ALPHA * (t_loss - 20.0))
        dx = thermal_rhs(x, config((r, c, scale), ambient), scale * u, pb)
        if sensitivity:
            # Discrete Euler Jacobian from physical heat balances. Source Eq35 chain
            # corresponds to external fixed P, with extra dP/dT when state feedback used.
            a = np.array(
                [
                    [-1 / (c * RWC), 1 / (c * RWC), 0.0],
                    [1 / (CC * RWC), -(1 / RWC + 1 / r + 1 / RBC) / CC, 1 / (CC * RBC)],
                    [0.0, 1 / (CB * RBC), -(1 / RBC + 1 / RBA) / CB],
                ]
            )
            if feedback and not ignore_chain:
                a[0, 0] += scale * p20 * ALPHA / c
            b = np.array(
                [
                    [0.0, -dx[0] / c, u / c],
                    [(tc - ambient) / (CC * r * r), 0.0, 0.0],
                    [0.0, 0.0, 0.0],
                ]
            )
            s = (np.eye(3) + DT * a) @ s + DT * b
        x = x + DT * dx
        tshape.append(x.copy())
        if sensitivity:
            sens.append(s.copy())
    return np.asarray(tshape), np.asarray(sens)


def objective(p, inputs, targets, *, feedback=False, ignore_chain=False):
    y, s = simulate(p, inputs, feedback=feedback, sensitivity=True, ignore_chain=ignore_chain)
    e = y[:, :2] - targets
    w = weights(len(e))
    # Eq33 W on time axis: equivalent trace(E W E^T) for sensor-by-time E.
    # For time-by-sensor E used here, correct gradient weights rows.
    j = float(np.sum(w[:, None] * e * e))
    grad = 2 * np.einsum("n,ni,nij->j", w, e, s[:, :2, :])
    return j, grad


def central(p, func):
    cols = []
    for j, v in enumerate(p):
        h = abs(v) * 1e-5
        pp = p.copy()
        pm = p.copy()
        pp[j] += h
        pm[j] -= h
        cols.append((func(pp) - func(pm)) / (2 * h))
    return np.stack(cols, axis=-1)


def audit():
    from scipy.optimize import minimize

    path = Path(inspect.getsourcefile(thermal_rhs))
    if sha(path.read_bytes()) != NATIVE_SHA:
        raise ValueError("reviewed native thermal RHS source differs")
    f = forcing(720)
    records = []
    n = 0
    for fb in (False, True):
        target = simulate(TRUE, f, feedback=fb)[0][:, :2]
        for length in (180, 360, 720):
            x, s = simulate(P0, f[:length], feedback=fb, sensitivity=True)
            direct = central(
                P0, lambda p, length=length, fb=fb: simulate(p, f[:length], feedback=fb)[0],
            )
            maxerr = float(np.max(np.abs(s - direct)))
            j, g = objective(P0, f[:length], target[:length], feedback=fb)
            fd = central(
                P0, lambda p, length=length, target=target, fb=fb:
                objective(p, f[:length], target[:length], feedback=fb)[0],
            )
            graderr = float(np.max(np.abs(g - fd)) / max(1.0, np.max(np.abs(fd))))
            drop = 0.0
            if fb:
                _, bad = simulate(
                    P0, f[:length], feedback=True, sensitivity=True, ignore_chain=True
                )
                drop = float(np.max(np.abs(s - bad)))
                if drop <= 1e-4:
                    raise ValueError("conditional loss feedback sensitivity negative differs")
            if maxerr > 1e-6 or graderr > 1e-6:
                raise ValueError("Shi sensitivity/finite differences disagree")
            # Compare transposed source objective with row-weighted one, and retain
            # non-square literal Eq34 failure instead of silently reshaping.
            e = (x[:, :2] - target[:length]).T
            ww = np.diag(weights(length))
            source_obj = np.trace(e @ ww @ e.T)
            source_err = abs(j - source_obj)
            literal_rejected = False
            try:
                (ww.T + ww) @ e
            except ValueError:
                literal_rejected = True
            if source_err > 1e-8 or not literal_rejected:
                raise ValueError("Shi non-square source orientation witness differs")
            # Eq38 as printed omits Obj(Gamma0). It is valid only as a difference.
            dj = g @ np.array([0.01, 0.0, 0.0])
            jnew = objective(
                P0 + np.array([0.01, 0.0, 0.0]), f[:length], target[:length], feedback=fb
            )[0]
            records.append(
                dict(
                    power_mode="state_feedback" if fb else "fixed_measured_temperature",
                    samples=length,
                    initial_objective=j,
                    analytic_sensitivity_max_abs=maxerr,
                    analytic_objective_gradient_relative_error=graderr,
                    omitted_loss_feedback_chain_max_difference=drop,
                    source_objective_orientation_difference=float(source_err),
                    literal_eq34_left_weight_rejected=literal_rejected,
                    local_perturbed_objective=jnew,
                    first_order_variation=float(dj),
                    first_order_absolute_without_baseline_error=abs(jnew - dj),
                    first_order_with_baseline_error=abs(jnew - j - dj),
                )
            )
            n += length
    # Successive available-history windows, one source-conditioned R variation only.
    # Optimize with the analytic derivative, max 3 iterations per window.
    # This is a representative SciPy SLSQP, not authors' MATLAB timing reproduction.
    target = simulate(TRUE, f, feedback=False)[0][:, :2]
    schedules = []
    for normalize in (False, True):
        r = float(P0[0])
        updates = []
        for length in (180, 360, 540, 720):
            factor = length if normalize else 1.0

            def fun(v, length=length, factor=factor):
                p = P0.copy()
                p[0] = float(v[0])
                loss, grad = objective(p, f[:length], target[:length])
                return loss / factor, np.array([grad[0] / factor])

            before = float(fun([r])[0])
            sol = minimize(
                fun,
                [r],
                jac=True,
                method="SLSQP",
                bounds=[(3.0, 15.0)],
                options=dict(maxiter=3, ftol=1e-12),
            )
            after = float(fun(sol.x)[0])
            accepted = after <= before
            if accepted:
                r = float(sol.x[0])
            updates.append(
                dict(
                    history_samples=length,
                    fitted_R_K_per_W=r,
                    objective_before=before,
                    objective_after=after,
                    objective_normalized_by_rows=normalize,
                    accepted=accepted,
                    optimizer_iterations=int(sol.nit),
                    optimizer_success=bool(sol.success),
                )
            )
        schedules.append(
            dict(
                objective_normalized_by_rows=normalize,
                final_R_K_per_W=r,
                within_0p05_K_per_W=abs(r - 9.1) <= 0.05,
                updates=updates,
            )
        )
    if not schedules[0]["within_0p05_K_per_W"] or schedules[1]["within_0p05_K_per_W"]:
        raise ValueError("Shi optimization scaling witness differs")
    # Steady equilibrium under fixed power: initial-state datum held fixed across
    # parameter perturbation. Thermal capacitance has no static information.
    ambient = 25.0
    p20, pb = 5.0, 0.6
    pw = p20 * (1 + ALPHA * (25.0 - 20.0))
    mat = np.array(
        [
            [1 / RWC, -1 / RWC, 0.0],
            [-1 / RWC, 1 / RWC + 1 / TRUE[0] + 1 / RBC, -1 / RBC],
            [0.0, -1 / RBC, 1 / RBC + 1 / RBA],
        ]
    )
    eq = ambient + np.linalg.solve(mat, np.array([pw, 0.0, pb]))
    steady = np.tile([p20, pb, ambient, 25.0], (180, 1))
    _, ss = simulate(TRUE, steady, sensitivity=True, x0=eq)
    capacity_steady = float(np.max(np.abs(ss[:, :, 1])))
    _, dynamic = simulate(TRUE, f[:180], sensitivity=True)
    capacity_dynamic = float(np.max(np.abs(dynamic[:, :, 1])))
    if capacity_steady > 1e-10 or capacity_dynamic < 1e-5:
        raise ValueError("Shi steady-state capacity counterexample differs")
    return dict(
        paper_doi=DOI,
        source_pdf_url=PDF_URL,
        source_pdf_sha256=PDF_SHA,
        source_pages=18,
        native_thermal_rhs_code_sha256=NATIVE_SHA,
        source_network_nodes=39,
        source_table3_rated_power_kW=10,
        source_table3_poles=12,
        source_table3_rated_rpm=900,
        source_sample_nominal_hz=1,
        source_adaptation_interval_s=180,
        source_weight_F=F,
        source_copper_coefficient_per_K=ALPHA,
        source_copper_reference_C=20.0,
        source_housing_resistance_original_K_per_W=9.1,
        source_housing_resistance_intentionally_perturbed_K_per_W=6.1,
        source_reported_table5_proposed_time_s=107,
        source_reported_table5_numerical_time_s=459,
        source_reported_table5_proposed_variation_C=1.6,
        source_reported_table5_numerical_variation_C=7.6,
        source_reported_final_proposed_error_C=2.3,
        source_reported_final_EKF_error_C=11.9,
        source_39_node_parameters_complete=False,
        source_raw_measurement_rows=0,
        representative_native_thermal_states=3,
        representative_parameter_names=list(PARAMETERS),
        representative_native_sensitivity_ticks=n,
        sensitivity_cases=records,
        representative_single_R_schedules=schedules,
        representative_capacity_steady_max_K_per_JK=capacity_steady,
        representative_capacity_dynamic_max_K_per_JK=capacity_dynamic,
        source_full_SQP_rerun=False,
        source_hardware_rerun=False,
        full_paper_acceptance=False,
        hardware_acceptance=False,
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args(argv)
    source(a.source_pdf)
    raw = canonical(audit())
    if a.verify_only:
        if a.out.read_bytes() != raw:
            raise ValueError("Shi reviewed result replay differs")
    else:
        with a.out.open("xb") as f:
            f.write(raw)
    print(sha(raw))


if __name__ == "__main__":
    main()
