"""Source-conditioned Wrobel Fig7 mechanical feedback test, not author's MPC reproduction."""

import argparse
import hashlib
import json
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from oeal.multiphysics import JointParameters, joint_rhs, joint_terms, rk4

DOI = "10.3390/en18236113"
URL = "https://www.mdpi.com/1996-1073/18/23/6113"
PDF_SHA = "8345b083462ffa8d2d33f2b5dea4b4e3c4914bb245d3b9cdd42b2bd6de342997"
PDF_BYTES = 4145391
DT = 0.0005
N, NC = 10, 2
T1 = T2 = 0.203
TC = 0.0026
LIMIT = 1.5
REF = 0.75
LOAD = 0.75
EVENT = 1000
TICKS = 2000
# Engineering weights, not recovered: reuse preceding Track F illustrative ratios.
Q = np.array([3.0, 6.0, 0.5])
R = 0.03
A = np.array([[0, 0, -1 / T1, 0], [0, 0, 1 / T2, -1 / T2], [1 / TC, -1 / TC, 0, 0], [0, 0, 0, 0]])
B = np.array([1 / T1, 0, 0, 0])
C = np.array([1.0, 0, 0, 0])
a, p = 0.7, 75
K = np.array(
    [
        4 * a * p,
        4 * a * p * T1 * (TC * T2 * p * p - 1) / T2,
        (T1 / T2 + 1 - T1 * TC * (4 * a * a + 2) * p * p) / TC,
        -T1 * T2 * TC * p**4,
    ]
)
INITIAL = np.array([[0, 0, -1.5, -1.5], [0, 0, 1.5, 1.5], [0, 0, 2, 2]])
BRANCHES = ("ideal", "single", "multi_memory", "multi_equal")
COLS = (
    "k",
    "t_s",
    "motor_pu",
    "load_speed_pu",
    "shaft_pu",
    "load_torque_pu",
    "estimate_motor_pu",
    "estimate_load_speed_pu",
    "estimate_shaft_pu",
    "estimate_load_pu",
    "command_pu",
    "next_motor_pu",
    "next_load_speed_pu",
    "next_shaft_pu",
    "weight0",
    "weight1",
    "weight2",
    "qp_violation",
    "plant_exact_local_gap",
    "observer_error_recurrence_gap",
    "qp_kkt_gap",
)
ROOT = Path(__file__).resolve().parents[1]
CORE = {
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "benchmarks/track_f_synthetic.py": (
        "b9843d6fa0f7708ac8f373e535bcb57f02abee00351963b579339f50f5caf2d9"
    ),
}


@dataclass(frozen=True)
class Rotor:
    # Pseudo-unit state representation, NOT physical SI inertia.
    inertia_kg_m2: float = T1
    viscous_friction_nms: float = 0.0


PLANT = JointParameters(
    ratio=1.0,
    load_inertia_kg_m2=T2,
    stiffness_nm_per_rad=1 / TC,
    damping_nms=0.0,
    motor_coulomb_nm=0.0,
    load_coulomb_nm=0.0,
    load_viscous_nms=0.0,
    transmission_error_rad=0.0,
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def verify_source(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != PDF_BYTES:
        raise ValueError("source PDF size/identity mismatch")
    if sha(path.read_bytes()) != PDF_SHA:
        raise ValueError("source PDF SHA mismatch")
    for f, expected in CORE.items():
        if sha((ROOT / f).read_bytes()) != expected:
            raise ValueError("native source pin mismatch: " + f)


def from_native(x, load):
    return np.array([x[1], x[3], joint_terms(x, PLANT)[3], load])


def prediction():
    """Fixed source N/Nc, assumed forward-Euler predictor and two absolute commands."""
    F = np.eye(4) + DT * A
    G = DT * B
    S, U = [], []
    s, u = np.eye(4), np.zeros((4, 2))
    for k in range(N):
        s = F @ s
        u = F @ u
        u[:, min(k, NC - 1)] += G
        S.append(s[:3])
        U.append(u[:3])
    return np.vstack(S), np.vstack(U)


def observer_modes():
    """Independent same-input error transition, source Fig7 matched initial states."""
    f = np.eye(4) + DT * (A - np.outer(K, C))
    poles = np.linalg.eigvals(A - np.outer(K, C))
    target = complex(-a * p, p * np.sqrt(1 - a * a))
    # Fourth-order repeated complex pole pair. Compare polynomial coefficients,
    # not individual numerically ill-conditioned repeated eigenvalues.
    got = np.poly(A - np.outer(K, C))
    expected = np.poly([target, target, target.conjugate(), target.conjugate()]).real
    gap = float(np.max(abs((got - expected) / expected)))
    if gap > 1e-10:
        raise ValueError("printed observer gain/pole polynomial mismatch")
    er = INITIAL.copy()
    maximum = 0.0
    for _ in range(TICKS):
        er = er @ f.T
        maximum = max(
            maximum, float(np.max(abs(er[0] + er[1]))), float(np.max(abs(er[2] - (4 / 3) * er[1])))
        )
    return {
        "pole_polynomial_rel_error": gap,
        "euler_spectral_radius": float(max(abs(1 + DT * poles))),
        "collinear_bank_error_max_pu": maximum,
        "exact_zero_error_fusion": [0.5, 0.5, 0.0],
        "only_matched_preload_model": True,
    }


def qp_setup():
    S, U = prediction()
    q = np.tile(Q, N)
    D = np.array([[1.0, 0.0], [-1.0, 1.0]])
    H = 2 * (U.T @ (q[:, None] * U) + R * D.T @ D)
    # Each proposed predicted output and both absolute controls limited.
    G = np.vstack((U, -U, np.eye(2), -np.eye(2)))
    return S, U, q, D, H, G


def select(x, previous, setup):
    from scipy.optimize import linprog, minimize, nnls

    S, U, q, D, H, G = setup
    y0 = S @ x
    upper = np.r_[LIMIT - y0, LIMIT + y0, np.full(4, LIMIT)]
    target = np.tile([REF, REF, 0.0], N)
    g = 2 * (U.T @ (q * (y0 - target)) - R * D.T @ np.array([previous, 0.0]))
    # Scale optimization by positive constant to condition SLSQP, no effect on minimizer.
    scale = float(np.max(H))
    result = minimize(
        lambda v: (0.5 * v @ H @ v + g @ v) / scale,
        np.full(2, previous),
        jac=lambda v: (H @ v + g) / scale,
        constraints=[dict(type="ineq", fun=lambda v: upper - G @ v, jac=lambda v: -G)],
        method="SLSQP",
        options={"ftol": 1e-12, "maxiter": 200},
    )
    v = result.x
    gap = float(np.max(G @ v - upper))
    if not result.success or gap > 1e-7 or not np.isfinite(v).all():
        # Independent feasibility diagnostic: soften all inequalities by a common
        # nonnegative slack. This is NOT a fallback command.
        lp = linprog(
            [0.0, 0.0, 1.0],
            A_ub=np.column_stack((G, -np.ones(len(G)))),
            b_ub=upper,
            bounds=[(None, None), (None, None), (0, None)],
            method="highs",
        )
        if not lp.success or not np.isfinite(lp.x).all():
            raise ValueError("independent feasibility LP did not converge")
        return None, max(0.0, gap), result.message, float(lp.x[2])
    # Independent convex KKT certificate using nonnegative multipliers at active inequalities.
    active = G[np.abs(G @ v - upper) < 2e-7]
    grad = (H @ v + g) / scale
    kkt = float(nnls(active.T, -grad)[1]) if len(active) else float(np.linalg.norm(grad))
    if kkt > 1e-5:
        raise ValueError(f"conditional optimizer KKT mismatch {kkt}")
    return float(v[0]), max(gap, 0.0), "", kkt


def weight(cost, mode):
    if mode == "multi_equal":
        return np.full(3, 1 / 3)
    # Explicit missing Eq20 parameter alternatives: leaky memory .995, exponent1,
    # regularizer 1e-5. No claim this is author's gamma/beta/window implementation.
    raw = 1 / (cost + 1e-5)
    return raw / raw.sum()


def simulate(mode, integrator):
    from scipy.linalg import expm

    if mode not in BRANCHES or integrator not in ("euler", "rk4"):
        raise ValueError("unknown branch/solver")
    setup = qp_setup()
    ex = expm(DT * np.block([[A, B[:, None]], [np.zeros((1, 5))]]))
    F = np.eye(4) + DT * (A - np.outer(K, C))
    # Independent error-mode result for row-vector bank states under same Euler plant.
    v0 = INITIAL.copy()
    observer = INITIAL.copy()
    cost = np.zeros(3)
    x = np.zeros(4)
    previous = 0.0
    rows = []
    fail = None
    for k in range(TICKS):
        load = LOAD if k >= EVENT else 0.0
        xx = from_native(x, load)
        # Measurement is current epoch speed; load step abrupt and unmeasured by observer.
        if mode == "ideal":
            w = np.zeros(3)
            estimate = xx
        elif mode == "single":
            w = np.array([0.0, 1.0, 0.0])
            estimate = observer[1]
        else:
            w = weight(cost, mode)
            estimate = w @ observer
        u, violation, reason, kkt = select(estimate, previous, setup)
        if u is None:
            fail = {
                "tick": k,
                "reason": str(reason),
                "qp_violation": violation,
                "estimate": estimate.tolist(),
                "true": xx.tolist(),
                "independent_min_common_constraint_slack_pu": kkt,
                "classification": "infeasible" if kkt > 1e-7 else "solver_failure_unresolved",
            }
            break

        def native_rate(_, state, u=u, load=load):
            return joint_rhs(state, Rotor(), PLANT, u, load)

        xn = x + DT * native_rate(0, x) if integrator == "euler" else rk4(native_rate, 0, x, DT)
        yy = from_native(xn, load)
        exact = (ex @ np.r_[xx, u])[:4]
        local_gap = float(np.max(abs(yy - exact)))
        # Known-load piecewise constant exact coordinate map and independent Euler update.
        if integrator == "euler":
            if np.max(abs(yy - ((np.eye(4) + DT * A) @ xx + DT * B * u))) > 1e-11:
                raise ValueError("native Euler independent map mismatch")
        elif local_gap > 1e-7:
            raise ValueError("native RK4 vs independent exact local mismatch")
        innovation = xx[0] - observer[:, 0]
        on = observer + DT * (observer @ A.T + B * u + innovation[:, None] * K)
        expected_error = (observer - xx) @ F.T
        egap = float(np.max(abs((on - yy) - expected_error)))
        if integrator == "euler" and egap > 1e-10:
            raise ValueError("independent observer error recurrence mismatch")
        if k < EVENT and integrator == "euler":
            v0 = v0 @ F.T
            if np.max(abs(on - yy - v0)) > 1e-9:
                raise ValueError("full-history initial-error propagation mismatch")
        rows.append([k, k * DT, *xx, *estimate, u, *yy[:3], *w, violation, local_gap, egap, kkt])
        cost = 0.995 * cost + DT * abs(innovation)
        observer, x, previous = on, xn, u
    r = np.asarray(rows)
    if not len(r) or not np.isfinite(r).all():
        raise ValueError("no finite intervals")
    pre = r[:EVENT]
    reached = []
    for j in (2, 3):
        within = pre[:, j] >= 0.9 * REF
        exits = np.flatnonzero(~within)
        n = int(exits[-1] + 1) if len(exits) else 0
        reached.append(n * DT if n < len(pre) and len(pre) == EVENT else None)
    return {
        "mode": mode,
        "plant_integrator": integrator,
        "ticks": len(rows),
        "failure": fail,
        "rise_90_stay_until_load_s": reached,
        "peak_abs_sampled_shaft_pu": float(np.max(abs(r[:, [4, 13]]))),
        "peak_abs_sampled_command_pu": float(np.max(abs(r[:, 10]))),
        "shaft_limit_sampled_violations": int(
            np.count_nonzero(abs(np.r_[r[:, 4], r[-1, 13]]) > LIMIT + 1e-7)
        ),
        "speed_abs_error_mean_preload_pu": np.mean(abs(pre[:, 2:4] - REF), axis=0).tolist(),
        "max_qp_violation": float(r[:, -4].max()),
        "max_exact_local_gap": float(r[:, -3].max()),
        "max_observer_error_map_gap": float(r[:, -2].max()),
        "max_qp_kkt_gap": float(r[:, -1].max()),
        "trace": {"columns": COLS, "samples": rows},
    }


def run(source, out):
    verify_source(source)
    if out.exists() or not out.parent.is_dir():
        raise ValueError("output must be fresh under existing parent")
    import scipy

    result = {
        "doi": DOI,
        "source_pdf_sha256": PDF_SHA,
        "source_pdf_bytes": PDF_BYTES,
        "model_simulated": True,
        "full_scientific_acceptance": False,
        "hardware_acceptance": False,
        "clock_s": DT,
        "horizon": [N, NC],
        "plant_time_constants_s": [T1, T2, TC],
        "source_initial_observer": INITIAL.tolist(),
        "source_observer_dynamic_parameters": [a, p],
        "source_plot_read_assumptions": {
            "reference_pu": REF,
            "load_pu": LOAD,
            "load_epoch_s": EVENT * DT,
            "duration_s": TICKS * DT,
            "limits_pu": LIMIT,
            "approximate_rise_time_advantage_s": 0.1,
            "author_definition_unknown": True,
            "source_plot_and_time_constants_transfer_to_simulation_conditional": True,
        },
        "engineering_only": {
            "weights_Q": Q.tolist(),
            "weights_R": R,
            "predictor": "Euler",
            "multi_memory_decay": 0.995,
            "multi_regularizer": 1e-5,
            "multi_exponent": 1,
            "solver": "scipy SLSQP (continuous), not author explicit/pattern-search optimization",
        },
        "observer_mode_audit": observer_modes(),
        "scipy_version": scipy.__version__,
        "numpy_version": np.__version__,
        "core_sha256": CORE,
        "runs": [],
    }
    for solver in ("euler", "rk4"):
        for mode in BRANCHES:
            result["runs"].append(simulate(mode, solver))
    raw = encode(result)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        pth = Path(tmp) / "staging"
        pth.mkdir()
        (pth / "result.json").write_bytes(raw)
        receipt = encode(
            {"source_pdf_sha256": PDF_SHA, "result_sha256": sha(raw), "bytes": len(raw)}
        )
        (pth / "receipt.json").write_bytes(receipt)
        pth.rename(out)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.source_pdf, args.out)
    print(
        json.dumps([{k: v for k, v in x.items() if k != "trace"} for x in result["runs"]], indent=2)
    )


if __name__ == "__main__":
    main()
