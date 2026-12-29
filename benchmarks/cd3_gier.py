"""Gierczyński. Static recovery vs dynamic counterexample using printed constants only."""

import argparse
import math
from dataclasses import asdict
from itertools import product
from pathlib import Path

import numpy as np

from benchmarks import cd3_common as a
from benchmarks import cd_gier as g
from benchmarks import gierczynski_identification as gi
from benchmarks.paper_replay_evidence import archive_stream, digest, replay, reviewed
from oeal.models import MotorParameters

SHA = "48ccde2c94957db0d6d51832ef59d59adcc7fc5aefcf00be0f44d2352b88682e"
B = a.Bench(0.0001, 600.0, 195.0, 250.0, g.LQ, -0.68)
PARAMS = [g.R, g.LD, g.LQ, g.PM]
MOTOR = MotorParameters(*PARAMS, 4, 1.0)
BIAS = np.array([0.24, -0.32])
TRAIN = (
    (-20.0, 50.0),
    (-40.0, -25.0),
    (-86.0, 72.0),
    (-120.0, -91.0),
    (-151.0, 30.0),
    (-170.0, 133.0),
)
TEST = ((-73.2, 40.1), (-124.8, -100.2), (-164.7, 138.3), tuple(g.PEAK))


def static_cases(root, src, label):
    if label not in {"even", "odd", "clean"}:
        raise ValueError("unknown voltage errors")
    seq, truth = [], []
    for point, sign in product((*TRAIN, *TEST), (1, -1)):
        i = np.asarray(point)
        if np.linalg.norm(i) > B.stop_a:
            raise ValueError("outside disk")
        w = sign * g.W
        err = BIAS * {"clean": 0, "even": 1, "odd": sign}[label]
        u = a.flux_voltage(PARAMS, i, w) + err
        seq.append(
            dict(
                id=float(i[0]), iq=float(i[1]), ud=float(u[0]), uq=float(u[1]), omega=w, R=1.2 * g.R
            )
        )
        psi = np.array([g.PM + g.LD * i[0], g.LQ * i[1]])
        torque = 6 * (psi[0] * i[1] - psi[1] * i[0])
        bias = 6 * ((g.R - 1.2 * g.R) * (i @ i) + i @ err) / w
        truth.append([*i, w, *psi, torque, bias])
    receipt, cols, rows = replay(root / label, gi.SOURCE, src, gi.specification(src), seq)
    values = np.array(rows)[:, [cols.index("output." + k) for k in ("dflux", "qflux", "torque")]]
    paired = values.reshape(-1, 2, 3).mean(axis=1)
    raw = np.asarray(truth)
    path = root / label / "independent.csv"
    np.savetxt(
        path,
        np.c_[raw, values, np.repeat(paired, 2, axis=0)],
        delimiter=",",
        comments="",
        header="id_a,iq_a,w_rad_s,pd_wb,pq_wb,Te_nm,bias_nm,d_wb,q_wb,T_nm,"
        "pair_d_wb,pair_q_wb,pair_T_nm",
    )
    n = len(TRAIN)
    # R from the voltage sum and psi from the odd component. Fixed slope LS and static QR differ.
    matrix = []
    rhs = []
    for j, (d, q) in enumerate(TRAIN):
        matrix.extend([[d, 0, 1], [0, q, 0]])
        rhs.extend(paired[j, :2])
    ld, lq, pm = np.linalg.lstsq(matrix, rhs, rcond=None)[0]
    i = np.array(TRAIN)
    avg = np.array([[v["ud"], v["uq"]] for v in seq[: 2 * n]]).reshape(n, 2, 2).mean(axis=1)
    # Unknown constant sensor offset cancels after centering both sides.
    centered = i - i.mean(axis=0)
    r = float((centered * (avg - avg.mean(axis=0))).sum() / (centered**2).sum())
    fit = [r, ld, lq, pm]
    valid = raw[2 * n :: 2]
    predict = np.array([6 * q * (pm + (ld - lq) * d) for d, q in TEST])
    return dict(
        receipt=receipt,
        transcription=gi.SOURCE.name,
        fit=fit,
        torque_identity_nm=float(max(abs((values[:, 2] - raw[:, 5]) - raw[:, 6]))),
        unpaired_max_nm=float(max(abs(values[2 * n :, 2] - raw[2 * n :, 5]))),
        paired_max_nm=float(max(abs(paired[n:, 2] - valid[:, 5]))),
        held_predicted_max_nm=float(max(abs(predict - valid[:, 5]))),
        held_flux_max_wb=float(max(np.linalg.norm(paired[n:, :2] - valid[:, 3:5], axis=1))),
    )


def dynamic(root, src, ref, key, streams):
    # Same inputs for static Eq3 and the derivative-aware, source-bound diagnostic.
    m = np.loadtxt(root / streams[key]["csv"], delimiter=",", skiprows=1)
    static, full = [], []
    for row in m:
        d, q = map(float, row[6:8])
        u = dict(id=d, iq=q, ud=float(row[19]), uq=float(row[20]), omega=float(row[1]), R=g.R)
        static.append(u)
        full.append(
            u | dict(psi_d=g.PM + g.LD * d, psi_q=g.LQ * q, Ldd=g.LD, Lqq=g.LQ, Ldq=0.0, Lqd=0.0)
        )
    spec = g.g.specification(ref)
    spec.update(
        id="gier-printed-linear",
        period_s=B.period_s,
        assumptions=[
            "Printed constant extension only, no S5 or measured flux.",
            "At kT before the next constant dq hold.",
        ],
    )
    name = "flow_" + key
    receipt, cols, rows = replay(root / name, g.g.SOURCE, ref, spec, full)
    diff = np.array(rows)[:, [cols.index("output." + k) for k in ("dd", "dq", "Te")]]
    independent = np.array([g.g.independent_derivative(r) for r in full])
    np.savetxt(
        root / name / "independent.csv",
        np.c_[m[:, 0], independent, m[:, 25]],
        delimiter=",",
        comments="",
        header="time_s,id_slope_a_per_s,iq_slope_a_per_s,T_nm",
    )
    flow = dict(
        receipt=receipt,
        transcription=g.g.SOURCE.name,
        derivative_error_a_s=float(np.max(abs(diff[:, :2] - independent))),
        torque_error_nm=float(max(abs(diff[:, 2] - m[:, 25]))),
    )
    name2 = "static_" + key
    rec, c2, r2 = replay(root / name2, gi.SOURCE, src, gi.specification(src), static)
    values = np.asarray(r2)[:, [c2.index("output." + k) for k in ("dflux", "qflux", "torque")]]
    secant = (m[:, 21:23] - m[:, 6:8]) / B.period_s
    predicted, delayed = [
        6 * np.sum(m[:, 6:8] * [g.LD, g.LQ] * z, axis=1) / m[:, 1] for z in (independent, secant)
    ]
    error = values[:, 2] - m[:, 25]
    np.savetxt(
        root / name2 / "independent.csv",
        np.c_[m[:, 0], error, predicted, delayed],
        delimiter=",",
        comments="",
        header="time_s,static_bias_nm,slope_bias_nm,secant_bias_nm",
    )
    streams[name2] = archive_stream(
        root,
        name2,
        "time_s truth_nm static_nm delayed_nm oracle_nm",
        np.c_[
            m[:, 0], m[:, 25], values[:, 2], values[:, 2] - delayed, values[:, 2] - predicted
        ].tolist(),
        "Start torque. Delayed uses k+1 current and oracle uses exact left-hand derivative. "
        "Neither is fed back. Static inverse applied outside steady state deliberately.",
    )
    return {
        name: flow,
        name2: dict(
            receipt=rec,
            transcription=gi.SOURCE.name,
            max_static_bias_nm=float(max(abs(error))),
            max_delayed_bias_nm=float(max(abs(error - delayed))),
            identity_error_nm=float(max(abs(error - predicted))),
        ),
    }


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    src = reviewed(gi.SOURCE, gi.DOI, SHA)
    ref = reviewed(g.g.SOURCE, gi.DOI, g.SHA)
    reviewed(g.NOTE, g.COMPANION, g.NOTE_SHA)
    runs = {k: static_cases(root, src, k) for k in ("clean", "even", "odd")}
    cases, streams = {}, {}
    prior = [g.R * 1.2, g.LD * 1.1, g.LQ * 0.9, g.PM * 0.9]
    for rpm, scene in product((1250, -1550), a.SCENES):
        for label, p in (("prior", prior), ("paired", runs["even"]["fit"])):
            key = f"{label}_{rpm}_{scene}"
            cases[key] = a.frozen(
                root,
                streams,
                key,
                B,
                scene,
                MOTOR,
                rpm * math.tau * 4 / 60,
                (0.617, 73.0, 1.221, 73.0, 1000.0),
                p,
            )
            if label == "paired" and scene == "stress":
                runs.update(dynamic(root, src, ref, key, streams))
    checks = dict(
        even_cancels=max(runs["even"]["paired_max_nm"], runs["even"]["held_predicted_max_nm"])
        < 1e-10
        and runs["even"]["unpaired_max_nm"] > 10,
        odd_remains=runs["odd"]["paired_max_nm"] > 1,
        static_identity=all(
            runs[k]["torque_identity_nm"] < 1e-10 for k in ("clean", "even", "odd")
        ),
        dynamic_identity=all(
            r["identity_error_nm"] < 1e-8 and r["max_static_bias_nm"] > 10
            for k, r in runs.items()
            if k.startswith("static_")
        ),
        flow_check=all(
            r["derivative_error_a_s"] < 1e-7 and r["torque_error_nm"] < 1e-10
            for k, r in runs.items()
            if k.startswith("flow_")
        ),
        transfer=all(x["status"] == "complete" for x in cases.values()),
    )
    return a.finish(
        root,
        __file__,
        gi.DOI,
        B,
        runs,
        streams,
        cases,
        dict(
            source="Energies 17,6096 (3a–c),(4), Table 1 and 17,4796 (10)–(11).",
            static_binding=digest(gi.__file__),
            flux_binding=digest(g.g.__file__),
            note_sha=g.NOTE_SHA,
            companion=g.COMPANION,
            s5_present=False,
            observations_present=False,
            constants=g.published(),
            motor=asdict(MOTOR),
            train_a=TRAIN,
            held_a=TEST,
            static="Synthetic fixed L. ±550 rpm. Read R x1.2. Constant offset [0.24,-.32] V "
            "even or reversed with speed. Recover R by centered even voltage and L,PM by paired "
            "flux on six training points. Four unseen positions. No refit on speed transfer.",
            timing="Dynamic inverse is diagnostic. Secant available only at k+1. True R here.",
        ),
        [
            "S5 and four workbooks absent. No new measured data or off-grid FEM error claims.",
            "The printed linear extension cannot reproduce saturation, iron losses or a dynamic "
            "trajectory of the authors. Speed reversal and stationary biases are test assumptions.",
        ],
        checks,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    raise SystemExit(run(p.parse_args().output))
