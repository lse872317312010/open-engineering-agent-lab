"""Bounded Wen/Chen/Yu source-scoped IPMSM RLS timing benchmark."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks.reproduce_hu_fscd import advance_electrical
from oeal.algorithm_model import compile_model
from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.paper_source import verify_source
from oeal.transforms import inverse_park, park

DOI = "10.3390/en19163745"
URL = "https://www.mdpi.com/1996-1073/19/16/3745"
SOURCE_TEXT = (
    "Wen/Chen/Yu, DOI 10.3390/en19163745; typed equation transcription.\n"
    "Table1: Ld=.0216 H, Lq=.0397 H, psi=.92 Wb, p=5, Ts=.0001 s.\n"
    "Eq11: e_d=(did*dLd-w*Ts*iq*dLq)/Ldm; "
    "e_q=(w*Ts*id*dLd+diq*dLq)/Lqm.\n"
    "Section5: Ldm=.0108 H; Lqm=.05955 H; P0=10000 I; lambda=.995; "
    "correction limits plus/minus 50 percent.\n"
)
SOURCE_SHA256 = "e0fe779f7a1a84d0f99c48514182b34de4554f06ef93966329f753b11e5c4acf"
LD, LQ, FLUX, POLES, TS = .0216, .0397, .92, 5, 1e-4
R = .3  # synthetic, not provided by the author
L = np.array([LD, LQ])
ML = np.array([.0108, .05955])
DELTA = ML - L
LAMBDA = .995
P0 = 1e4 * np.eye(2)
CONDITIONS = ("id0", "steady_mtp", "rich")
VARIANTS = (
    "oracle_equiv", "start_epoch", "midpoint_epoch", "stale_epoch", "R_half",
    "flux_half", "voltage_offset", "literal_eq18_error", "literal_eq18_PI",
)


def _compile_eq11():
    source = verify_source({
        "schema": "oeal.paper-source/1", "citation": DOI + " Eq11 typed transcription",
        "source_kind": "transcription", "source_sha256": SOURCE_SHA256,
        "extractor": "utf8",
        "pages": [{"page": 1, "text": SOURCE_TEXT, "sha256": SOURCE_SHA256}],
    })
    start = SOURCE_TEXT.index("Eq11:")
    end = SOURCE_TEXT.index("\n", start)
    anchor = {"page": 1, "start": start, "end": end,
              "sha256": hashlib.sha256(SOURCE_TEXT[start:end].encode()).hexdigest()}
    h = "V*s/A"
    return compile_model({
        "schema": "oeal.algorithm-spec/1", "id": "wen-2026-eq11-oracle",
        "source_sha256": SOURCE_SHA256, "period_s": TS,
        "assumptions": [
            "Eq11 equivalent Euler voltage oracle, not physical terminal voltage epoch",
            "fixed nominal L, exact true increments and known R and PM flux",
            "algebra component only; no original closed-loop or hardware claim",
        ],
        "inputs": {"id": "A", "iq": "A", "did": "A", "diq": "A",
                   "w": "1/s", "dld": h, "dlq": h},
        "parameters": {
            "ts": {"unit": "s", "value": TS},
            "ldm": {"unit": h, "value": float(ML[0])},
            "lqm": {"unit": h, "value": float(ML[1])},
        },
        "states": {}, "equations": [
            {"name": "ed", "unit": "A", "expr": "(did*dld-w*ts*iq*dlq)/ldm",
             "anchor": anchor},
            {"name": "eq", "unit": "A", "expr": "(w*ts*id*dld+diq*dlq)/lqm",
             "anchor": anchor},
        ],
        "outputs": {"ed": "ed", "eq": "eq"}, "updates": {},
    }, source)


def _exp(a):
    """Independent NumPy-only matrix exponential via scaling/Taylor/squaring."""
    norm = float(np.linalg.norm(a, ord=np.inf))
    scale = max(0, math.ceil(math.log2(max(1.0, 2 * norm))))
    v = a / 2**scale
    out = np.eye(len(a))
    term = out.copy()
    for k in range(1, 81):
        term = term @ v / k
        out += term
        if np.linalg.norm(term, ord=np.inf) < 1e-17:
            break
    else:
        raise ValueError("matrix series failed to converge")
    for _ in range(scale):
        out = out @ out
    return out


def _desired(k, condition):
    if condition == "id0":
        return np.array([0., 10.])
    if condition == "steady_mtp":
        return np.array([-5., 10.])
    if condition == "rich":
        return np.array([-5.+1.7*math.sin(.11*k), 10.+2.3*math.cos(.17*k)])
    raise ValueError("unknown excitation")


def _rhs(x, w, u, ld, lq, r, flux):
    d, q = x
    vd, vq = u
    return np.array([(vd-r*d+w*lq*q)/ld, (vq-r*q-w*(ld*d+flux))/lq])


def _inverse_euler(x, y, w):
    d, q = x
    ds = (y-x)/TS
    return np.array([R*d+LD*ds[0]-w*LQ*q, R*q+LQ*ds[1]+w*(LD*d+FLUX)])


def _regressor(x, w, diagonal):
    return np.array([
        [diagonal[0]/ML[0], -w*TS*x[1]/ML[0]],
        [w*TS*x[0]/ML[1], diagonal[1]/ML[1]],
    ])


def _rls(rows, project):
    theta = np.zeros(2)
    p = P0.copy()
    gram = np.linalg.inv(P0)
    rhs = np.zeros(2)
    maxbatch = 0.
    clips = 0
    for x, y in rows:
        px = p @ x.T
        gain = np.linalg.solve(LAMBDA*np.eye(2)+x@px, px.T).T
        theta += gain @ (y-x@theta)
        p = (p-gain@x@p)/LAMBDA
        p = (p+p.T)*.5
        if project:
            projected = np.clip(theta, -.5*L, .5*L)
            clips += int(np.any(projected != theta))
            theta = projected
        else:
            gram = LAMBDA*gram+x.T@x
            rhs = LAMBDA*rhs+x.T@y
            batch = np.linalg.solve(gram, rhs)
            maxbatch = max(maxbatch, float(np.max(np.abs(theta-batch))))
    allx = np.vstack([a for a, _ in rows])
    ally = np.concatenate([b for _, b in rows])
    sv = np.linalg.svd(allx, compute_uv=False)
    rank = int(np.sum(sv > max(1e-9, sv[0]*1e-10)))
    return {
        "theta_H": theta.tolist(), "rank": rank, "singular_values": sv.tolist(),
        "clips": clips, "postfit_rmse_A": float(np.sqrt(np.mean((ally-allx@theta)**2))),
        "true_residual_max_A": float(np.max(np.abs(ally-allx@DELTA))),
        "max_batch_difference_H": maxbatch,
        "numerical_full_rank_only": rank == 2,
    }


def replay():
    """Fixed six-trace diagnostic. No configurable undisclosed author values."""
    compiler = _compile_eq11()
    motor = MotorParameters(R, LD, LQ, FLUX, POLES, .01)
    summary = []
    max_native = max_rhs = max_identity = max_compiled = max_batch = 0.
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["rpm", "condition", "k", "id", "iq", "id_next", "iq_next",
                     "v_alpha", "v_beta", "vd_start", "vq_start", "vd_equiv", "vq_equiv",
                     "native_exact_error", "eq11_residual_d", "eq11_residual_q"])
    for rpm in (200, 600):
        w = rpm*2*math.pi*POLES/60
        a = np.array([
            [-R/LD, w*LQ/LD, 1/LD, 0., 0.],
            [-w*LD/LQ, -R/LQ, 0., 1/LQ, -w*FLUX/LQ],
            [0., 0., 0., w, 0.],
            [0., 0., -w, 0., 0.],
            [0., 0., 0., 0., 0.],
        ])
        e = _exp(a*TS)
        h = e[:2, 2:4]
        case = SimpleNamespace(w=w, h=TS)
        for condition in CONDITIONS:
            x = _desired(0, condition)
            previous_ab = None
            records = {key: [] for key in VARIANTS}
            integral = np.zeros(2)
            maxv = 0.
            for k in range(600):
                t = k*TS
                angle = w*t
                target = _desired(k+1, condition)
                vdq = np.linalg.solve(h, target-e[:2, :2]@x-e[:2, 4])
                ab = inverse_park(*vdq, angle)
                u = np.array(park(*ab, angle))
                mid = np.array(park(*ab, angle+w*TS/2))
                stale_ab = ab if previous_ab is None else previous_ab
                stale = np.array(park(*stale_ab, angle))
                previous_ab = ab
                exact = (e @ np.r_[x, u, 1.])[:2]
                y = advance_electrical(case, motor, x, t, *ab, 4)
                native_error = float(np.linalg.norm(y-exact))
                max_native = max(max_native, native_error)
                maxv = max(maxv, math.hypot(*ab))
                state = PMSMState(*x, w/POLES, angle/POLES)
                dx = state_derivative(state, PMSMInput(*u), motor)
                ref = _rhs(x, w, u, LD, LQ, R, FLUX)
                max_rhs = max(max_rhs, float(np.linalg.norm([dx.id_a-ref[0], dx.iq_a-ref[1]])))
                eqv = _inverse_euler(x, y, w)
                inc = y-x
                xmat = _regressor(x, w, inc)
                def error(voltage, rm=R, pm=FLUX, x=x, y=y, w=w):
                    return y-x-TS*_rhs(x, w, voltage, *ML, rm, pm)
                pred_error = error(eqv)
                residual = pred_error-xmat@DELTA
                max_identity = max(max_identity, float(np.linalg.norm(residual)))
                generated = compiler.step(dict(
                    id=float(x[0]), iq=float(x[1]), did=float(inc[0]), diq=float(inc[1]),
                    w=w, dld=float(DELTA[0]), dlq=float(DELTA[1]),
                ))["outputs"]
                compiled = np.array([generated["ed"], generated["eq"]])
                max_compiled = max(max_compiled, float(np.linalg.norm(compiled-pred_error)))
                cases = (
                    ("oracle_equiv", eqv, R, FLUX), ("start_epoch", u, R, FLUX),
                    ("midpoint_epoch", mid, R, FLUX), ("stale_epoch", stale, R, FLUX),
                    ("R_half", eqv, R*.5, FLUX), ("flux_half", eqv, R, FLUX*.5),
                    ("voltage_offset", eqv+np.array([1., -.6]), R, FLUX),
                )
                for key, voltage, rm, pm in cases:
                    records[key].append((xmat, error(voltage, rm, pm)))
                records["literal_eq18_error"].append((_regressor(x, w, pred_error), pred_error))
                epi = pred_error+integral
                integral += .1*pred_error
                records["literal_eq18_PI"].append((_regressor(x, w, epi), epi))
                writer.writerow([rpm, condition, k, *[
                    format(float(q), ".17g")
                    for q in [*x, *y, *ab, *u, *eqv, native_error, *residual]
                ]])
                x = y
            estimators = {}
            for key, rows in records.items():
                projected = _rls(rows, True)
                projected.pop("max_batch_difference_H")  # not evaluated for constrained RLS
                raw = _rls(rows, False)
                projected["unprojected_theta_H"] = raw["theta_H"]
                projected["unprojected_batch_difference_H"] = raw["max_batch_difference_H"]
                max_batch = max(max_batch, raw["max_batch_difference_H"])
                estimators[key] = projected
            summary.append(dict(rpm=rpm, condition=condition,
                                max_stationary_voltage_V=maxv, estimators=estimators))
    mtpa = []
    for current in (1., 2., 5., 10., 20.):
        dl = LD-LQ
        literal = FLUX**2+8*dl*current**2
        corrected = FLUX**2+8*dl**2*current**2
        mtpa.append(dict(current_A=current, literal_radicand=literal,
                         corrected_radicand=corrected,
                         corrected_id_A=(-FLUX+math.sqrt(corrected))/(4*dl)))
    trace = stream.getvalue().encode()
    if max_native >= 1e-9 or max_rhs >= 1e-8 or max_identity >= 1e-10 or max_compiled >= 1e-10:
        raise RuntimeError("independent numerical witness tolerance failed")
    return {
        "doi": DOI, "source_url": URL, "source_kind": "transcription",
        "source_sha256": SOURCE_SHA256, "spec_sha256": compiler.description["spec_sha256"],
        "synthetic_resistance_ohm": R, "sample_period_s": TS,
        "assumptions": [
            "fixed-speed ideal terminal voltage holds force current targets; unlimited voltage",
            "oracle Euler voltage uses true parameters and measured endpoints; not deployable",
            "nominal L frozen; offline RLS with projection, no feedback to plant",
            "600rpm hardware speed is only a synthetic electrical condition, not author test",
        ],
        "scope": "Eq11 algebra and native fixed-speed electrical projection only",
        "scientific_validation": "not_independently_validated",
        "native_closed_loop": "not_evaluated",
        "original_paper_numerical_reproduction": "not_evaluated",
        "hardware_acceptance": "not_evaluated",
        "native_holds": 3600, "native_rk4_substeps": 14400,
        "offline_estimator_cases": 54, "delta_true_H": DELTA.tolist(),
        "max_native_exact_error_A": max_native, "max_rhs_error_A_s": max_rhs,
        "max_eq11_identity_error_A": max_identity, "max_compiled_error_A": max_compiled,
        "max_unprojected_batch_difference_H": max_batch,
        "trace_sha256": hashlib.sha256(trace).hexdigest(), "trace_bytes": len(trace),
        "mtpa_literal_and_candidate": mtpa, "conditions": summary,
    }, trace


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--trace-only", action="store_true", help="emit exact CSV to stdout")
    modes.add_argument("--verify", type=Path, help="recompute and verify saved JSON")
    parser.add_argument("--verify-trace", type=Path, help="also compare saved trace bytes")
    args = parser.parse_args(argv)
    if args.verify_trace and not args.verify:
        parser.error("--verify-trace requires --verify")
    result, trace = replay()
    if args.verify:
        try:
            if json.loads(args.verify.read_text(encoding="utf-8")) != result:
                raise ValueError("receipt differs from recomputed result")
            if args.verify_trace and args.verify_trace.read_bytes() != trace:
                raise ValueError("trace differs from recomputed bytes")
        except (OSError, ValueError) as exc:
            parser.exit(1, f"verification failed: {exc}\n")
        print(json.dumps({"verified": True, "trace_sha256": result["trace_sha256"],
                          "saved_trace_verified": bool(args.verify_trace)}, sort_keys=True))
    elif args.trace_only:
        sys.stdout.buffer.write(trace)
    else:
        print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
