"""Albu 2007 indexed-text scalar replay; not original Fig. 4 or hardware."""

from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
from pathlib import Path

import numpy as np

from oeal.models import MotorParameters
from oeal.multiphysics import JointParameters, joint_rhs, rk4

DOI = "10.1177/0278364907073776"
REFERENCE_TRACE = "eaf2b905cdf05cccd05548d1767c661f89486305e184a7a6abe61cf3e3c2ecc5"
REFERENCE_SCRIPT = "77fd97d0f7b7d178108e6155d10973b17fda14945c06ffd8c3d045f02df1e944"
B, J, K, D = 3.933, 7.45, 21900.0, 9.62
MOTOR = MotorParameters(1.0, 1.0, 1.0, 1.0, 1, B, 0.0)
JOINT = JointParameters(
    ratio=1.0,
    load_inertia_kg_m2=J,
    stiffness_nm_per_rad=K,
    damping_nms=D,
    motor_coulomb_nm=0.0,
    load_coulomb_nm=0.0,
    load_viscous_nms=0.0,
    transmission_error_rad=0.0,
)
GAINS = ((12000, 811, 2, 0.01), (12000, 811, 0, 0), (4000, 270.3, 0, 0))


def matrix(ktheta, btheta, dtheta):
    return np.array(
        [
            [0, 1, 0, 0],
            [-(ktheta + K) / btheta, -(dtheta + D) / btheta, K / btheta, D / btheta],
            [0, 0, 0, 1],
            [K / J, D / J, -K / J, -D / J],
        ]
    )


def run():
    from scipy.linalg import expm

    rng = np.random.default_rng(20261230)
    hsh = hashlib.sha256()
    equation_rows = []
    fixed_rows = []
    native_rows = []
    for kp, kd, kt, ks in GAINS:
        rho = 1 + kt
        bth, kth, dth, ds = B / rho, kp / rho, kd / rho, (ks * K + D) / rho
        qmat = np.array([[dth, -(D - ds) / 2], [-(D - ds) / 2, D]])
        maximum = powererr = 0.0
        bad = 0
        literal = D - 0.25 * (D - ds) ** 2 * dth
        corrected = D - 0.25 * (D - ds) ** 2 / dth
        for j in range(1000):
            theta, w, q, v = rng.uniform(-0.2, 0.2, 4)
            qd = 0.01
            tau, td = K * (theta - q), K * (w - v)
            outer = -kth * (theta - qd) - dth * w
            cmd = rho * outer + tau + D / K * td - rho * (tau + ds / K * td)
            eq4 = -kp * (theta - qd) - kd * w - kt * tau - ks * td
            dot = joint_rhs(np.array([theta, w, q, v]), MOTOR, JOINT, cmd, 0.0)
            resid = max(abs(eq4 - cmd), abs(bth * dot[1] + tau + ds / K * td - outer))
            vd = (
                J * v * dot[3]
                + bth * w * dot[1]
                + K * (theta - q) * (w - v)
                + kth * (theta - qd) * w
            )
            expected = -dth * w * w - D * (w - v) ** 2 + w * (D - ds) * (w - v)
            maximum = max(maximum, resid)
            powererr = max(powererr, abs(vd - expected))
            bad += vd > 1e-10
            hsh.update(f"{rho},{j},{cmd:.15g},{vd:.15g},{expected:.15g}\n".encode())
        equation_rows.append(
            dict(
                gains=[kp, kd, kt, ks],
                rho=rho,
                btheta=bth,
                ds=ds,
                max_equation_residual_nm=float(maximum),
                max_power_residual_w=float(powererr),
                positive_dv=int(bad),
                min_damping_eigenvalue=float(min(np.linalg.eigvalsh(qmat))),
                literal_eq55_margin=literal,
                schur_margin=corrected,
                static_load_stiffness_nm_per_rad=1 / (1 / K + (1 + kt) / kp),
            )
        )
    for frac in [0.1, 0.5, 0.9, 1.1]:
        desired = frac * K
        errs, iterations = [], []
        diverge = 0
        for theta in np.linspace(-0.03, 0.07, 101):
            qd = 0.02
            exact = (theta - frac * qd) / (1 - frac)
            q = theta
            for _it in range(400):
                qnext = theta + frac * (q - qd)
                if abs(qnext - q) < 1e-13:
                    break
                q = qnext
            errs.append(abs(qnext - exact))
            iterations.append(_it + 1)
            diverge += abs(qnext - exact) > 1e-8
            hsh.update(f"{frac},{theta:.15g},{qnext:.15g},{exact:.15g},{_it + 1}\n".encode())
        fixed_rows.append(
            dict(
                fraction=frac,
                points=101,
                max_abs_error_rad=float(max(errs)),
                max_iterations=max(iterations),
                failed=int(diverge),
            )
        )
        if frac >= 1:
            continue
        rho = 3.0
        bth, dth, ds = B / rho, 811.0 / rho, D
        ktheta, h = desired / (1 - frac), 1e-4
        a = matrix(ktheta, bth, dth)
        for load in [-10.0, 10.0]:
            b = np.array([0, ktheta * qd / bth, 0, -load / J])
            aug = np.zeros((5, 5))
            aug[:4, :4], aug[:4, 4] = a, b
            p = expm(aug * h)
            eq = np.linalg.solve(a, -b)
            eq0 = np.array([qd, 0, qd, 0])
            exact = np.r_[eq0, 1.0]

            def fun(t, x, frac=frac, qd=qd, desired=desired, dth=dth, rho=rho, ds=ds, load=load):
                theta, w, q, v = x
                qbar = (theta - frac * qd) / (1 - frac)
                u = -desired * (qbar - qd) - dth * w
                tau, td = K * (theta - q), K * (w - v)
                cmd = rho * u + tau + D / K * td - rho * (tau + ds / K * td)
                return joint_rhs(x, MOTOR, JOINT, cmd, load)

            x = eq0.copy()
            maxerr = 0.0
            for k in range(10000):
                x = rk4(fun, k * h, x, h)
                exact = p @ exact
                maxerr = max(maxerr, float(max(abs(x - exact[:4]))))
                if k % 10 == 0:
                    hsh.update(
                        (f"{frac},{load},{k}," + ",".join(f"{z:.15g}" for z in x) + "\n").encode()
                    )
            native_rows.append(
                dict(
                    stiffness_fraction=frac,
                    opposing_load_nm=load,
                    steps=10000,
                    integration_step_s=h,
                    max_abs_state_error=maxerr,
                    static_stiffness_nm_per_rad=float(-load / (eq[2] - qd)),
                    terminal_load_error_rad=float(abs(x[2] - eq[2])),
                    max_real_pole_per_s=float(max(np.linalg.eigvals(a).real)),
                )
            )
    # Negative witness only: no native rollout is admitted at or above physical K.
    frac = 1.1
    bad_a = matrix(frac * K / (1 - frac), B / 3, 811 / 3)
    unstable = float(max(np.linalg.eigvals(bad_a).real))
    result = dict(
        doi=DOI,
        source_status="indexed_exact_text_verified",
        source_pdf_sha256=None,
        source_reference_script_sha256=REFERENCE_SCRIPT,
        original_figure4_acceptance=False,
        hardware_acceptance=False,
        scientific_acceptance="not_evaluated",
        scope="Conditional scalar reflected rotary, zero gravity, frictionless except shaft D; "
        "continuous ideal torque, no electrical or sampled controller. Printed K N/m "
        "versus rotary units unresolved; Eq55 indexed multiplier/inverse ambiguity retained.",
        parameters=dict(B_kg_m2=B, J_kg_m2=J, K_nm_per_rad=K, D_nm_s_per_rad=D),
        equation_probes=3000,
        fixed_point_probes=404,
        native_steps=60000,
        equations=equation_rows,
        fixed_points=fixed_rows,
        native=native_rows,
        rejected_domain=dict(
            fraction_1="singular",
            fraction_1p1="unstable_not_simulated",
            max_real_pole_per_s=unstable,
        ),
        historical_trace_sha256=hsh.hexdigest(),
        historical_trace_match=hsh.hexdigest() == REFERENCE_TRACE,
    )
    validate(result)
    return result


def validate(result):
    equations, fixed, native = result["equations"], result["fixed_points"], result["native"]
    if len(equations) != 3 or len(fixed) != 4 or len(native) != 6:
        raise ValueError("unexpected case count")
    if any(
        r["max_equation_residual_nm"] >= 1e-8
        or r["max_power_residual_w"] >= 1e-8
        or r["positive_dv"]
        or r["min_damping_eigenvalue"] <= 0
        for r in equations
    ):
        raise ValueError("equation or energy mismatch")
    if not equations[0]["literal_eq55_margin"] < 0 < equations[0]["schur_margin"]:
        raise ValueError("Eq55 ambiguity witness lost")
    if [r["failed"] for r in fixed] != [0, 0, 0, 100]:
        raise ValueError("fixed point domain witness lost")
    if any(
        r["max_abs_state_error"] >= 1e-8
        or r["max_real_pole_per_s"] >= 0
        or abs(r["static_stiffness_nm_per_rad"] - K * r["stiffness_fraction"]) >= 1e-6
        for r in native
    ):
        raise ValueError("native/reference mismatch")
    if result["rejected_domain"]["max_real_pole_per_s"] <= 0:
        raise ValueError("unstable-domain witness lost")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    out = args.out
    if out.exists() or out.is_symlink():
        parser.error("output directory must be fresh")
    out.parent.mkdir(parents=True, exist_ok=True)
    result = run()
    with tempfile.TemporaryDirectory(prefix=".albu-", dir=out.parent) as tmp:
        stage = Path(tmp) / "result"
        stage.mkdir()
        (stage / "result.json").write_text(json.dumps(result, indent=2) + "\n")
        if out.exists() or out.is_symlink():
            parser.error("output appeared during replay")
        stage.rename(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
