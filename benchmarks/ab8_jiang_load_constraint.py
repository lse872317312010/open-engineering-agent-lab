"""Jiang conditional load-step headroom and mismatch gate (DOI 10.3390/machines13110995).

Fixed 370 rpm, torque-equivalent current references, 340/400 V bus and load-angle
errors are synthetic hypotheses, not digitized author conditions. Rated 17 A is
not a known hardware limit. Preserve Eq. 12 literal and corrected candidate.
Exact nominal hold and endpoint projection are engineering comparisons, not the
source algorithm, actual PWM/deadtime or global optimization. No raw source data,
external fetch, or output on import. SciPy supplies expm and numerical optimizers.
"""

import argparse
import csv
import hashlib
import itertools
import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy.linalg import expm
from scipy.optimize import brentq, minimize_scalar

from benchmarks import jiang_inverse_binding as j
from oeal.foc import average_svpwm

REPO = Path(__file__).resolve().parents[1]
PINNED_SOURCES = {
    "benchmarks/jiang_inverse_binding.py": (
        "21e4c7b0ad2d5f6018e559fb73b3c87c308d97c5690aed18df20a6e4c6da2c16"
    ),
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "examples/paper/jiang_inverse_binding.md": (
        "cc9872ddfb29a4c0d767c95eafb8711f0e28512755f320706b4d17760ccce06e"
    ),
    "src/oeal/foc.py": ("5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c"),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/models/pmsm.py": ("494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"),
}
W = math.tau * 370 * j.POLE / 60
J = np.array([[0.0, -1.0], [1.0, 0.0]])
E = np.eye(2)


def rot(t):
    return E * math.cos(t) + J * math.sin(t)


def flow(m, h):
    D = np.diag([m.d_inductance_h, m.q_inductance_h])
    r = m.stator_resistance_ohm
    Q = np.zeros((5, 5))
    Q[:2, :2] = np.linalg.solve(D, -r * E - W * J @ D)
    Q[:2, 2:4] = np.linalg.inv(D)
    Q[2:4, 2:4] = -W * J
    Q[:2, 4] = np.linalg.solve(D, -W * J @ np.array([m.flux_linkage_wb, 0]))
    X = expm(Q * h)
    return X[:2, :2], X[:2, 2:4], X[:2, 4]


def clip(v, lim):
    return v / max(1.0, np.linalg.norm(v) / lim)


def opt(B, target, lim):
    v = np.linalg.solve(B, target)
    if np.linalg.norm(v) <= lim:
        return v
    S = B.T @ B
    y = B.T @ target

    def f(lam):
        return np.linalg.norm(np.linalg.solve(S + lam * E, y)) - lim

    hi = 1.0
    while f(hi) > 0:
        hi *= 2
    lam = brentq(f, 0, hi, xtol=1e-15)
    u = np.linalg.solve(S + lam * E, y)
    if abs(np.linalg.norm(u) - lim) > 1e-7 or np.linalg.norm((S + lam * E) @ u - y) > 1e-8:
        raise ValueError("KKT")
    return u


def load_bound_source():
    """Verify all recorded source pins before the benchmark creates outputs."""
    for relative, expected in PINNED_SOURCES.items():
        actual = hashlib.sha256((REPO / relative).read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError(f"Pinned Jiang benchmark source mismatch: {relative}: {actual}")
    return j.ingest_source(j.SOURCE, citation=j.DOI, source_kind="transcription")


def make(m, h, src):
    spec = j.specification(src)
    spec["period_s"] = h
    for k, v in [
        ("R", m.stator_resistance_ohm),
        ("Ld", m.d_inductance_h),
        ("Lq", m.q_inductance_h),
        ("h", h),
    ]:
        spec["parameters"][k]["value"] = v
    return j.compile_model(spec, src)


def source_command(m, h, model, i, v, ref, mode):
    D = np.diag([m.d_inductance_h, m.q_inductance_h])
    r = m.stator_resistance_ohm
    P = rot(W * h)
    emf = m.flux_linkage_wb * (P - E)[:, 0] / h
    pred = P.T @ (i + h * np.linalg.solve(D, v - r * i - emf))
    target = P @ ref
    out = model.step(
        dict(
            id=float(pred[0]),
            iq=float(pred[1]),
            td=float(target[0]),
            tq=float(target[1]),
            ed=float(emf[0]),
            eq=float(emf[1]),
        ),
        model.initial_state,
    )["outputs"]
    raw = np.array([out["ud"], out["uq"]])
    independent = r * pred + D @ (target - pred) / h + emf
    if np.linalg.norm(raw - independent) > 1e-10:
        raise ValueError("compiled mismatch")
    if mode == "printed":
        raw[1] += r * (pred[0] - pred[1])
    return pred, raw


def torq(i):
    return 1.5 * j.POLE * (j.PSI + (j.LD - j.LQ) * i[0]) * i[1]


def run(h, bus, offset, mis, mode, *, src):
    rr, ll, pp = mis
    m = replace(
        j.MOTOR,
        stator_resistance_ohm=j.R * rr,
        d_inductance_h=j.LD * ll,
        q_inductance_h=j.LQ * ll,
        flux_linkage_wb=j.PSI * pp,
    )
    F, B, d = flow(j.MOTOR, h)
    f, b, e = flow(m, h)
    limit = bus / math.sqrt(3)
    ref0 = np.array([0.0, 47 / (1.5 * j.POLE * j.PSI)])
    ref1 = np.array([0.0, 119 / (1.5 * j.POLE * j.PSI)])
    need = [np.linalg.norm(np.linalg.solve(B, (E - F) @ r - d)) for r in [ref0, ref1]]
    state = ref0.copy()
    z = state.copy()
    held = np.linalg.solve(B, (E - F) @ state - d)
    if need[0] > limit:
        return dict(
            status="initial_voltage_infeasible",
            h=h,
            bus=bus,
            offset=offset,
            mis=mis,
            mode=mode,
            need=need,
        ), []
    model = make(m, h, src)
    # Unknown load-angle offset: predictor uses nominal prior command in start dq frame;
    # actual plant receives additional rotor rotation. Initial history aligned.
    command_hold = held.copy()
    rows = []
    angle = rot(W * h * offset)
    case = j.Case(j.R, j.LD, W / math.tau, h, 1, 1)
    for k in range(240):
        ref = ref0 if k < 40 or k >= 180 else ref1
        if mode in ("printed", "corrected"):
            pred, raw = source_command(m, h, model, state, command_hold, ref, mode)
        else:
            pred = f @ state + b @ command_hold + e
            raw = np.linalg.solve(b, ref - f @ pred - e)
        # Radial and exact endpoint optimum use only the nominal model, not offset/mismatch.
        radial = clip(raw, limit)
        if mode == "exact_opt":
            stage = opt(b, ref - f @ pred - e, limit)
            rerr = np.linalg.norm(f @ pred + b @ radial + e - ref)
            oerr = np.linalg.norm(f @ pred + b @ stage + e - ref)
            if oerr > rerr + 1e-8:
                raise ValueError("objective worsened")
        else:
            stage = radial
            rerr = oerr = float(np.linalg.norm(f @ pred + b @ stage + e - ref))
        # Independent native circular SVPWM limiter, with staging at next rotor epoch + offset.
        if mode != "exact_opt":
            stat = rot(W * (k + 1) * h) @ raw
            native_v = np.array(average_svpwm(*map(float, stat), bus)[:2])
            if np.linalg.norm(native_v - rot(W * (k + 1) * h) @ stage) > 1e-9:
                raise ValueError("clip disagreement")
        applied = rot(W * k * h) @ held
        nxt = j.advance_electrical(
            case,
            j.MOTOR,
            state,
            k * h,
            float(applied[0]),
            float(applied[1]),
            36 if h > 0.0005 else 18,
        )
        z = F @ z + B @ held + d
        loc = np.linalg.norm(nxt - (F @ state + B @ held + d))
        if loc > 1e-6:
            raise ValueError("native exact mismatch")
        rows.append(
            [
                k,
                k * h,
                ref[1],
                *state,
                *pred,
                *raw,
                *radial,
                *stage,
                *held,
                *nxt,
                *z,
                loc,
                np.linalg.norm(nxt - z),
                int(np.linalg.norm(raw) > limit + 1e-9),
                int(np.linalg.norm(nxt) > 17),
                torq(nxt),
                rerr,
                oerr,
            ]
        )
        # nominal command history and actual loaded voltage differ only by unknown angle offset
        state = nxt
        command_hold = stage
        held = angle @ stage
        if np.linalg.norm(state) > 40 or not np.isfinite(state).all():
            break
    a = np.array(rows)
    hi = a[(a[:, 0] >= 140) & (a[:, 0] < 180)]
    if not len(hi):
        hi = a[-20:]
    # columns 0k 1t 2ref 3,4i 5,6pred 7,8raw 9,10rad 11,12stage 13,14held
    # 15,16next 17,18exact 19local 20global 21clip 22above17 23torque 24,25 nominal err
    return dict(
        status="complete" if len(rows) == 240 else "envelope_stop",
        h=h,
        bus=bus,
        offset=offset,
        mis=mis,
        mode=mode,
        need=need,
        ref_high=ref1[1],
        ticks=len(rows),
        clips=int(sum(a[:, 21])),
        above17=int(sum(a[:, 22])),
        tail_error_a=float(np.sqrt(np.mean(hi[:, 15] ** 2 + (hi[:, 16] - ref1[1]) ** 2))),
        tail_torque_nm=float(np.mean(hi[:, 23])),
        peak_i=float(max(np.hypot(a[:, 15], a[:, 16]))),
        max_local_a=float(max(a[:, 19])),
        max_global_a=float(max(a[:, 20])),
        max_nominal_projection_gain_a=float(max(a[:, 24] - a[:, 25])),
    ), rows


def run_benchmark(output_dir: Path) -> None:
    """Replay conditional cases and feasibility into a new directory."""
    src = load_bound_source()
    output_dir.mkdir(parents=True, exist_ok=False)
    summary = []
    cases = itertools.product(
        [0.0005, 0.001],
        [340.0, 400.0],
        [0.0, 0.25],
        [(1.0, 1.0, 1.0), (0.8, 0.8, 1.0), (1.2, 1.2, 1.0), (1.0, 1.0, 0.8), (1.0, 1.0, 1.2)],
        ["printed", "corrected", "exact_radial", "exact_opt"],
    )
    for idx, c in enumerate(cases):
        result, rows = run(*c, src=src)
        summary.append(result)
        with (output_dir / f"trace-{idx:03}.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(
                (
                    "k time_s ref_q_a id_a iq_a pd_a pq_a raw_d_v raw_q_v radial_d_v "
                    "radial_q_v stage_d_v stage_q_v applied_d_v applied_q_v next_d_a next_q_a "
                    "oracle_d_a oracle_q_a local_a global_a clipped above17 torque_nm "
                    "nominal_radial_error_a nominal_applied_error_a"
                ).split()
            )
            writer.writerows(rows)
    (output_dir / "result.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    # independent current-circle torque bound for both peak/RMS hypotheses
    fs = []
    for current in [17.0, 17 * math.sqrt(2)]:
        q = minimize_scalar(
            lambda a, current=current: -torq(current * np.array([math.cos(a), math.sin(a)])),
            bounds=(0, math.pi),
            method="bounded",
        )
        v = current * np.array([math.cos(q.x), math.sin(q.x)])
        fs.append(dict(I=current, max_torque_nm=torq(v), arg_dq=v.tolist()))
    print(
        len(summary),
        sum(x.get("ticks", 0) for x in summary),
        max(x.get("max_local_a", 0) for x in summary),
        max(x.get("max_global_a", 0) for x in summary),
        fs,
    )
    # The archived feasibility artifact additionally contains an independent
    # analytic current-circle optimum, generated here rather than copied.
    # For T proportional to (psi + delta * id) * sqrt(I**2 - id**2), the
    # stationarity equation is 2*delta*id**2 + psi*id - delta*I**2 = 0.
    delta = j.LD - j.LQ
    for entry in fs:
        current = entry["I"]
        direct = (-j.PSI + math.sqrt(j.PSI * j.PSI + 8 * delta * delta * current**2)) / (4 * delta)
        quadrature = math.sqrt(current**2 - direct * direct)
        analytic_torque = 1.5 * j.POLE * (j.PSI + delta * direct) * quadrature
        if abs(analytic_torque - entry["max_torque_nm"]) > 1e-8:
            raise ValueError("independent analytic torque bound disagreement")
        entry["independent_analytic_torque_nm"] = analytic_torque
        entry["independent_id_a"] = direct
    (output_dir / "feasibility.json").write_text(json.dumps(fs, indent=2), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        run_benchmark(args.output_dir)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
