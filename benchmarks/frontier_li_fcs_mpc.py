"""Source-scoped Li/Song ACSMDO FCS-MPCC native electrical replay."""

import argparse
import cmath
import csv
import hashlib
import io
import json
import math
import platform
import shutil
import tempfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks.reproduce_hu_fscd import advance_electrical
from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.transforms import clarke, park

R = 0.245
L = 0.00084
psi = 0.13
p = 4
J = 0.00277
B = 0.002
Vdc = 310.0
Ts = 20e-6
rpm = 1500.0
w = rpm * 2 * math.pi * p / 60
alpha = 0.335636
beta = 3.892866
N = 900
SUB = 4
mp = [
    ("nominal", 1, 1, 1, 1, 1),
    ("Rlow", 0.1, 1, 1, 1, 1),
    ("Rhigh", 3, 1, 1, 1, 1),
    ("Llow", 1, 0.5, 1, 1, 1),
    ("Lhigh", 1, 2, 1, 1, 1),
    ("fluxlow", 1, 1, 0.8, 1, 1),
    ("fluxhigh", 1, 1, 1.2, 1, 1),
    ("combinedlow", 0.1, 0.5, 0.8, 0.5, 0.5),
    ("combinedhigh", 3, 2, 1.2, 2, 2),
]
gates = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1), (1, 0, 1), (1, 1, 1)]
vectors = np.array([clarke(*(Vdc * np.array(g)))[:2] for g in gates])
ref_vectors = np.array(
    [(0.0, 0.0)]
    + [
        (2 * Vdc / 3 * math.cos(k * math.pi / 3), 2 * Vdc / 3 * math.sin(k * math.pi / 3))
        for k in range(6)
    ]
    + [(0.0, 0.0)]
)
if np.max(np.abs(vectors - ref_vectors)) >= 1e-10:
    raise ValueError("switch vector basis mismatch")
a = R / L
K = 3 * p * p * psi / (2 * J)


def exact(x, w, t, v, R, L, psi):
    c = complex(-R / L, -w)
    g = cmath.exp(c * Ts)
    return (
        g * complex(*x)
        + complex(*v) * cmath.exp(-1j * w * (t + Ts)) * (-math.expm1(-R / L * Ts)) / R
        + (-1j * w * psi / L) * (g - 1) / c
    )


def f_nom(x, wd, vdq):
    d, q = x
    vd, vq = vdq
    return np.array([-a * d + vd / L + wd * q, -a * q + vq / L - wd * d - wd * psi / L])


def f_formula(x, vdq, m):
    ra, la, pa, ja, ba = m
    dr = ra - R
    dl = la - L
    df = pa - psi
    dj = ja - J
    db = ba - B
    d, q = x
    vd, vq = vdq
    # fixed-speed externally balanced load chosen to enforce dωe/dt=0
    tl = 1.5 * p * pa * q - ba * w / p
    co = (R * dl - L * dr) / (L * la)
    return np.array(
        [
            co * d - dl / (L * la) * vd,
            co * q - dl / (L * la) * vq + (psi * dl - L * df) / (L * la) * w,
            3 * p * p * (J * df - psi * dj) / (2 * J * ja) * q - p / ja * tl - (B + db) / ja * w,
        ]
    )


def injection(s, g, adaptive):
    c, k1, k2 = g
    if adaptive:
        r = abs(s)
        h = (1 + (1 - alpha) * r) * math.exp(-beta * r) + alpha * r
        return -(k1 * r * r + k2 / h) * s
    return -k1 * s - k2 * (1 if s > 0 else -1 if s < 0 else 0)


acg = (522.364, 371.399, 1267.627)
awg = (765.734, 492.958, 1306.622)
fg = (700, 450, 1500)
fwg = (700, 1000, 2000)
state = SimpleNamespace(w=w, h=Ts)


def run_fixture():
    buf = io.StringIO()
    cw = csv.writer(buf, lineterminator="\n")
    cw.writerow(
        [
            "case",
            "mode",
            "k",
            "id",
            "iq",
            "id_next",
            "iq_next",
            "ref_q",
            "applied_idx",
            "selected_idx",
            "applied_alpha",
            "applied_beta",
            "selected_alpha",
            "selected_beta",
            "vd_applied",
            "vq_applied",
            "i_hat_d_next",
            "i_hat_q_next",
            "w_hat_next",
            "f_hat_d",
            "f_hat_q",
            "f_hat_w",
            "f_true_d",
            "f_true_q",
            "f_true_w",
            "pred_id2",
            "pred_iq2",
            "prediction_cost",
            "runnerup_gap",
            "local_exact_error",
        ]
    )
    summaries = []
    max_exact = 0
    max_ferr = 0
    maxcosterr = 0
    for name, rm, lm, pm, jm, bm in mp:
        m = (R * rm, L * lm, psi * pm, J * jm, B * bm)
        motor = MotorParameters(m[0], m[1], m[1], m[2], p, m[3], m[4])
        for mode in ("conventional", "CSMDO", "ACSMDO", "matched_fixed"):
            x = np.array([0.0, 0.0])
            ihat = x.copy()
            wh = w
            fh = np.zeros(3)
            ap = 0
            prev_sel = 0
            predhist = []
            prediction_errors = []
            switch_trans = 0
            ties = 0
            e2 = []
            ferr2 = []
            peak = 0.0
            me = 0.0
            guard = None
            for k in range(N):
                t = k * Ts
                theta = w * t
                refq = (5 if k < 300 else 15 if k < 600 else 10) / (0.13 * 1.5 * p)
                # Source reference synchronous hold; synthetic nominal torque conversion.
                # No speed PI.
                ref = np.array([0.0, refq])
                if ap != prev_sel:
                    raise ValueError("applied switching state is not previous selected state")
                vdq = np.array(park(*vectors[ap], theta))
                fact = f_formula(x, vdq, m)
                tl = 1.5 * p * m[2] * x[1] - m[4] * w / p
                dx = state_derivative(PMSMState(*x, w / p, theta / p), PMSMInput(*vdq, tl), motor)
                native_dx = np.array([dx.id_a, dx.iq_a, p * dx.mechanical_speed_rad_s])
                ref_f = native_dx - np.r_[f_nom(x, w, vdq), K * x[1]]
                max_ferr = max(max_ferr, float(np.max(np.abs(fact - ref_f))))
                if np.max(np.abs(fact - ref_f)) >= 1e-7:
                    raise ValueError("Eq10 disturbance mismatch")
                if mode == "conventional":
                    i1 = x + Ts * f_nom(x, w, vdq)
                    w1 = w
                    f1 = np.zeros(3)
                else:
                    gs, gw, ad = (
                        (fg, fwg, False) if mode == "CSMDO" else (acg, awg, mode == "ACSMDO")
                    )
                    s = ihat - x
                    sw = wh - w
                    vsm = np.array(
                        [a * ss + injection(ss, gs, ad) for ss in s] + [injection(sw, gw, ad)]
                    )
                    # Simultaneous Eq24 old fh, old ihat, actual measured cross coupling.
                    i1 = ihat + Ts * (f_nom(x, w, vdq) - a * s + fh[:2] + vsm[:2])
                    w1 = wh + Ts * (K * x[1] + fh[2] + vsm[2])
                    f1 = fh + Ts * np.array([gs[0], gs[0], gw[0]]) * vsm
                vv = np.array([park(*v, theta + Ts * w) for v in vectors])
                # Eq25, Eq27: second speed from observer; reference is not rotated.
                preds = i1 + Ts * (np.array([f_nom(i1, w1, v) for v in vv]) + f1[:2])
                costs = np.sum(np.abs(preds - ref), axis=1)
                # independent analytic candidate formulas directly from gate pattern and sin/cos.
                ct = math.cos(theta + Ts * w)
                st = math.sin(theta + Ts * w)
                rc = []
                for va, vb in ref_vectors:
                    vd = ct * va + st * vb
                    vq = -st * va + ct * vb
                    id2 = (1 - R * Ts / L) * i1[0] + Ts / L * vd + Ts * w1 * i1[1] + Ts * f1[0]
                    iq2 = (
                        (1 - R * Ts / L) * i1[1]
                        + Ts / L * vq
                        - Ts * w1 * i1[0]
                        - Ts * w1 * psi / L
                        + Ts * f1[1]
                    )
                    rc.append(abs(ref[0] - id2) + abs(ref[1] - iq2))
                maxcosterr = max(maxcosterr, np.max(np.abs(costs - np.array(rc))))
                sel = int(np.argmin(costs))
                if costs[sel] > min(rc) + 1e-10:
                    raise ValueError("candidate argmin differs from independent cost")
                ordered = np.sort(costs)
                gap = ordered[1] - ordered[0]
                if gap < 1e-12:
                    ties += 1
                if k >= 2:
                    prediction_errors.append(float(np.linalg.norm(x - predhist[k - 2])))
                e2.append(float(np.sum((x - ref) ** 2)))
                ferr2.append(float(np.sum((fh[:2] - fact[:2]) ** 2)))
                predhist.append(preds[sel].copy())
                exactnext = exact(x, w, t, vectors[ap], *m[:3])
                native_next = advance_electrical(state, motor, x, t, *vectors[ap], SUB)
                le = abs(complex(*native_next) - exactnext)
                me = max(me, le)
                max_exact = max(max_exact, le)
                peak = max(peak, float(np.max(np.abs(native_next))))
                switch_trans += sum(a != b for a, b in zip(gates[ap], gates[sel], strict=True))
                cw.writerow(
                    [
                        name,
                        mode,
                        k,
                        *[
                            format(float(v), ".17g")
                            for v in [
                                *x,
                                *native_next,
                                refq,
                                ap,
                                sel,
                                *vectors[ap],
                                *vectors[sel],
                                *vdq,
                                *i1,
                                w1,
                                *fh,
                                *fact,
                                *preds[sel],
                                costs[sel],
                                gap,
                                le,
                            ]
                        ],
                    ]
                )
                if (
                    not np.all(np.isfinite(native_next))
                    or np.max(np.abs(native_next)) > 100
                    or np.max(np.abs(f1)) > 1e8
                    or abs(w1) > 1e5
                ):
                    guard = k
                    break
                x = native_next
                ihat = i1
                wh = w1
                fh = f1
                ap = sel
                prev_sel = sel
            n = len(e2)
            tail = np.array(e2)
            summaries.append(
                dict(
                    case=name,
                    mode=mode,
                    n=n,
                    guard=guard,
                    joint_rmse=float(math.sqrt(np.mean(tail))),
                    tail_joint_rmse=float(math.sqrt(np.mean(tail[n // 3 :]))),
                    prediction_rmse=float(math.sqrt(np.mean(np.square(prediction_errors))))
                    if prediction_errors
                    else None,
                    electrical_disturbance_rmse=float(math.sqrt(np.mean(ferr2))),
                    max_exact=me,
                    peak=peak,
                    tie_count=ties,
                    gate_transition_equiv_hz=switch_trans / (6 * Ts * n),
                )
            )
    trace = buf.getvalue()
    if max_exact >= 1e-6 or maxcosterr >= 1e-9:
        raise ValueError("independent reference threshold failed")
    summary = dict(
        scope=(
            "fixed 1500rpm synthetic current step 5/15/10Nm nominal torque conversion; "
            "observer initialization exact sampled speed, other states zero; 900 samples, "
            "source parameters and 9 mismatch variants; no full speed PI or "
            "published metrics claimed"
        ),
        cases=summaries,
        trace_rows=sum(z["n"] for z in summaries),
        trace_bytes=len(trace.encode()),
        trace_sha256=hashlib.sha256(trace.encode()).hexdigest(),
        max_stationary_exact=max_exact,
        max_eq10=max_ferr,
        max_candidate_cost_ref_error=float(maxcosterr),
        substeps=SUB,
    )
    return summary, trace.encode("utf-8")


DOI = "10.3390/en19235672"
SOURCE_URL = "https://www.mdpi.com/1996-1073/19/23/5672"
BASE = "16ee3aed32eced3660cf187d3bc334fd26417e4d"
HISTORICAL_TRACE = "9679eeb980b0d59d2736bf4abd5ba1177a64f427cf5782fa4f5d9c3ab6c67577"
PINS = {
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
}
ROOT = Path(__file__).resolve().parents[1]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(data):
    return (json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode(
        "utf-8"
    )


def verify_dependencies():
    for name, expected in PINS.items():
        path = ROOT / name
        if path.is_symlink() or not path.is_file() or digest(path.read_bytes()) != expected:
            raise ValueError(f"reviewed dependency identity differs: {name}")


def certificate():
    """Review Eq18--23 local sectors and an isolated switched-residual counterexample."""
    eta = 0.15
    P = np.array([[1.0, -eta], [-eta, 1.0]])
    rP = 2 * math.sqrt(1 - eta * eta)
    hroot = math.log(beta / alpha) / beta
    h_min = math.exp(-beta * hroot) + alpha * hroot
    result = {}
    for name, g, drift, lo, hi, printed_rho in [
        ("electrical", acg, a, 402.0, 5224.0, 0.9931),
        ("speed", awg, 0.0, 226.0, 5598.0, 0.9980),
    ]:
        C, k1, k2 = g
        # Convex lower bound k1*r²+k2/(1+r), minimizing positive derivative root.
        left, right = 0.0, 4.0
        for _ in range(80):
            mid = (left + right) / 2
            if 2 * k1 * mid - k2 / (1 + mid) ** 2 < 0:
                left = mid
            else:
                right = mid
        r = (left + right) / 2
        lower = k1 * r * r + k2 / (1 + r)
        b = C * (C - drift)
        sector_lower = lower - C
        sector_upper = 4 * k1 + k2 / h_min - C
        if not (b > 0 and lower > C and lo <= sector_lower and hi >= sector_upper):
            raise ValueError("printed conservative sector does not cover the analytic bound")
        rhos = []
        for gamma in (lo, hi):
            phi = np.eye(2) + Ts * np.array([[-gamma, math.sqrt(b)], [-math.sqrt(b), -C]])
            eigen = np.linalg.eigvals(np.linalg.solve(P, phi.T @ P @ phi))
            rhos.append(math.sqrt(max(float(v.real) for v in eigen)))
        rho = max(rhos)
        if not (rho <= printed_rho + 1e-12 < 1):
            raise ValueError("printed local contraction condition failed")
        budget = (1 - printed_rho) * rP
        # isolated increment at epsilon=0; not a bound on the complete actual switched residual.
        increment = (2 * Vdc / 3) / L if name == "electrical" else p * 10 / J
        increment_budget = budget * math.sqrt(b)
        result[name] = dict(
            continuous_coefficient_lower=lower,
            sector_analytic_lower=sector_lower,
            sector_analytic_upper=sector_upper,
            printed_sector=[lo, hi],
            induced_norm_endpoints=rhos,
            induced_norm_max=rho,
            printed_rho=printed_rho,
            sufficient_residual_norm_budget=budget,
            isolated_increment_budget_at_zero_plant_residual=increment_budget,
            isolated_switch_or_load_increment=increment,
            isolated_component_exceeds_budget=increment > increment_budget,
        )
    return dict(
        scope=(
            "Local noiseless certificate only; switched residual and initial-error conditions "
            "must independently hold."
        ),
        h_lower_min=h_min,
        channels=result,
    )


def run():
    verify_dependencies()
    summary, trace = run_fixture()
    if len(summary["cases"]) != 36 or summary["trace_rows"] != 32400:
        raise ValueError("fixed bounded fixture incompletely executed")
    cases = summary["cases"]
    indexed = {(case["case"], case["mode"]): case for case in cases}
    mismatch = [name for name, *_ in mp if name != "nominal"]
    comparisons = []
    for name in mismatch:
        baseline = indexed[name, "conventional"]["joint_rmse"]
        candidate = indexed[name, "ACSMDO"]["joint_rmse"]
        comparisons.append(
            dict(
                case=name,
                conventional_rmse_a=baseline,
                acs_rmse_a=candidate,
                improves=candidate < baseline,
            )
        )
    summary.update(
        schema="oeal.li-fcs-mpc-scoped/1",
        doi=DOI,
        source_url=SOURCE_URL,
        source_kind="reviewed_publisher_html_equation_transcription",
        source_pdf_sha256=None,
        original_experiment_reproduced=False,
        hardware_verified=False,
        scientific_acceptance="not_evaluated",
        model_scope="native fixed-speed electrical projection, not complete joint or speed loop",
        mismatch_comparisons=comparisons,
        mismatch_improves=sum(row["improves"] for row in comparisons),
        mismatch_worsens=sum(row["acs_rmse_a"] > row["conventional_rmse_a"] for row in comparisons),
        historical_trace_sha256=HISTORICAL_TRACE,
        matches_historical_trace=summary["trace_sha256"] == HISTORICAL_TRACE,
        local_certificate=certificate(),
    )
    result = json_bytes(summary)
    receipt = json_bytes(
        dict(
            schema="oeal.li-fcs-mpc-receipt/1",
            reviewed_dependency_base=BASE,
            source_url=SOURCE_URL,
            source_pdf_sha256=None,
            dependency_sha256=PINS,
            entrypoint_sha256=digest(Path(__file__).read_bytes()),
            python=platform.python_version(),
            numpy=np.__version__,
            artifacts={
                name: dict(bytes=len(data), sha256=digest(data))
                for name, data in {"result.json": result, "trace.csv": trace}.items()
            },
            scientific_acceptance="not_evaluated",
            hardware_verified=False,
        )
    )
    return {"result.json": result, "trace.csv": trace, "receipt.json": receipt}


def verify_files(path, expected):
    if path.is_symlink() or not path.is_dir() or {p.name for p in path.iterdir()} != set(expected):
        raise ValueError("output inventory differs")
    for name, data in expected.items():
        p = path / name
        if (
            p.is_symlink()
            or not p.is_file()
            or p.stat().st_size != len(data)
            or p.read_bytes() != data
        ):
            raise ValueError(f"output differs: {name}")


def replay(target, *, verify_only=False):
    target = Path(target)
    if verify_only:
        if target.is_symlink() or not target.is_dir():
            raise ValueError("existing replay directory required")
        expected = run()
        verify_files(target, expected)
        return
    if target.exists() or target.is_symlink() or not target.parent.is_dir():
        raise ValueError("fresh output directory with existing parent required")
    expected = run()
    stage = Path(tempfile.mkdtemp(prefix=".li-fcs-mpc-", dir=target.parent))
    try:
        for name, data in expected.items():
            (stage / name).write_bytes(data)
        verify_files(stage, expected)
        if target.exists() or target.is_symlink():
            raise ValueError("output appeared during replay")
        stage.rename(target)
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    replay(args.output_dir, verify_only=args.verify_only)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
