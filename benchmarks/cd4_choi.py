"""Choi Eqs 11–14. Blind causal voltage-port exclusion, with unobserved z and W."""

import argparse
import math
from dataclasses import asdict
from pathlib import Path

import numpy as np

from benchmarks import cd_choi as m
from benchmarks import cd_dq
from benchmarks.paper_replay_evidence import archive_stream, publish, replay, reviewed
from oeal.algorithm_model import compile_model
from oeal.current_control import radial_limit

P, T = m.c, m.T
PORTS = ("terminal", "latch", "request")
OMEGA = math.tau * 3 * 1360 / 60
CUT = 48
OFFSET = 6


def infer(adc, ref, w, issued, port, delta_v, sign=1):
    """Necessary intersection for a shared unknown initial W. No z or true W input.

    Arrays are synchronized N x 2: digital ADC A, reference A, and two logged V traces.
    delta_v bounds absolute errors per voltage component. Known fixed electrical rad/s.
    """
    y, r, u, v = np.asarray([adc, ref, issued, port], float)
    if (
        y.ndim != 2
        or y.shape[1] != 2
        or len(y) < 2
        or not np.isfinite([y, r, u, v]).all()
        or not np.isfinite([w, delta_v]).all()
        or delta_v < 0
        or sign not in (-1, 1)
    ):
        raise ValueError("invalid observation window")
    g = T * P.ELL
    a, beta = 1 - g, 1 - T * P.G * P.RHO
    error = r - y
    force = (P.R0 - P.ELL * P.L0) * y - np.array([P.nominal_coupling(i, w) for i in y])
    target = u[1:] - force[1:] - a * u[:-1] + force[:-1] - g * v[:-1]
    next_term = T * P.G * ((error[:-1] ** 2).sum(axis=1) + P.RHO * P.W0)
    reg = sign * P.L0 * (beta * error[1:] - a * error[:-1])
    target -= sign * P.L0 * next_term[:, None] * error[1:]
    width = (1 + abs(a) + g) * delta_v + 1e-10
    lower, upper = 0.0, math.inf
    scale, offset = 1.0, 0.0
    good = [True]
    for values, row, nu in zip(target, reg, next_term, strict=True):
        for t, s in zip(values - offset * row, scale * row, strict=True):
            if s == 0:
                if abs(t) > width:
                    upper = -1.0
                continue
            x, z = (t - width) / s, (t + width) / s
            lower = max(lower, min(x, z))
            upper = min(upper, max(x, z))
        scale, offset = beta * scale, beta * offset + nu
        good.append(bool(lower <= upper))
    return dict(
        first_conflict=good.index(False) if False in good else None,
        min_W_rad_s=float(lower),
        max_W_rad_s=None if math.isinf(upper) else float(upper),
    ), np.array(good)


def simulate(root, src, key, streams, port_name, sign, cut):
    spec = m.spec(src, sign, False)
    model = compile_model(spec, src)
    state = model.initial_state
    x, queued, z = np.zeros((3, 2))
    if sign == -1:
        queued[1] = 4.6
    gain = P.W0
    seq, log, truth = [], [], []
    for k in range(80 if sign == 1 else 32):
        ref = 0.5 if sign == -1 else 3.0 if k < 30 else 5.0
        cap = (0.36 if k == cut else 1.0) * P.V
        v = np.array(radial_limit(*queued, cap))
        sample = dict(id=float(x[0]), iq=float(x[1]), omega=OMEGA, ref=ref)
        port = v if port_name == "terminal" else queued
        if port_name == "request":
            probe = model.step(sample | dict(vd=0.0, vq=0.0), state)["outputs"]
            port = np.array([probe["ud"], probe["uq"]])
        sample.update(vd=float(port[0]), vq=float(port[1]))
        seq.append(sample)
        result = model.step(sample, state)
        state = result["state"]
        req = np.array([result["outputs"][c] for c in ("ud", "uq")])
        err = np.array([0.0, ref]) - x
        p = (P.R0 - P.ELL * P.L0) * x - P.nominal_coupling(x, OMEGA)
        cmd = sign * P.L0 * gain * err + p - z
        new_z = z + T * P.ELL * (p - port - z)
        new_gain = gain + T * P.G * (err @ err + P.RHO * (P.W0 - gain))
        tail = cd_dq.advance(P.ACT, OMEGA, x, v, T, 8)
        exact = cd_dq.matrix(P.ACT, OMEGA, T) @ np.r_[x, v, 1.0]
        truth.append(
            [
                k * T,
                *cmd,
                *z,
                gain,
                *new_z,
                new_gain,
                np.linalg.norm(req - cmd),
                np.linalg.norm(tail - exact),
            ]
        )
        if np.linalg.norm(tail) > 30:
            raise ValueError("current stop")
        log.append([k * T, *x, 0.0, ref, *req, *queued, *v, cap, *tail])
        queued, x, z, gain = req, tail, new_z, new_gain
    streams[key] = archive_stream(
        root,
        key,
        "time_s adc_d_a adc_q_a ref_d_a ref_q_a req_d_v req_q_v latch_d_v latch_q_v "
        "terminal_d_v terminal_q_v cap_v end_d_a end_q_a",
        log,
        "Known digital current and commands at kT. FIFO one tick. Last currents at (k+1)T.",
    )
    receipt, cols, rows = replay(root / ("model_" + key), m.TEXT, src, spec, seq)
    result = np.array(rows)[:, [cols.index("output." + k) for k in ("ud", "uq")]]
    if not np.array_equal(result, np.array(log)[:, 5:7]):
        raise ValueError("command drift")
    np.savetxt(
        root / ("model_" + key) / "independent.csv",
        truth,
        comments="",
        delimiter=",",
        header="time_s,ud_v,uq_v,zd_v,zq_v,W_per_s,next_zd_v,next_zq_v,next_W_per_s,du_v,di_a",
    )
    return dict(
        receipt=receipt, errors_v_a=np.max(np.array(truth)[:, -2:], axis=0).tolist()
    ), np.array(log)


def judge(root, key, streams, log, step):
    data = log[OFFSET:]
    u = np.rint(data[:, 5:11] / step) * step
    # Independent hypotheses receive only the digitized public columns, never the chosen key.
    decisions = {}
    for sign in (1, -1):
        history = []
        for name, port in zip(PORTS, (u[:, 4:6], u[:, 2:4], u[:, :2]), strict=True):
            d, ok = infer(data[:, 1:3], data[:, 3:5], OMEGA, u[:, :2], port, step / 2, sign)
            d["first_conflict"] = None if ok.all() else OFFSET + d["first_conflict"]
            decisions[f"{sign}_{name}"] = d
            history.append(ok)
        label = f"{key}_{'fine' if step < 1 else 'coarse'}_{'plus' if sign == 1 else 'minus'}"
        streams[label] = archive_stream(
            root,
            label,
            "time_s req_d_v req_q_v latch_d_v latch_q_v terminal_d_v terminal_q_v "
            "enabled contacts predictor_fallback",
            np.column_stack([data[:, 0], u, *history]).tolist(),
            "kT. Outer feasibility bits for terminal, latch and request respectively. "
            "Pulse first affects the following command. Initial hidden state is free.",
        )
    return decisions


def run(root):
    root.mkdir(exist_ok=False, parents=True)
    src = reviewed(m.TEXT, m.DOI, m.SHA)
    runs, streams, cases = {}, {}, {}
    for sign, name in ((s, p) for s in (1, -1) for p in PORTS):
        key = f"{sign}_{name}"
        cut = CUT if sign == 1 else 10
        runs["model_" + key], log = simulate(root, src, key, streams, name, sign, cut)
        cuts = np.flatnonzero(np.linalg.norm(log[:, 7:9] - log[:, 9:11], axis=1) > 1e-10)
        cases[key] = dict(
            event=cut,
            cuts=cuts.tolist(),
            fine=judge(root, key, streams, log, 0.001),
            coarse=judge(root, key, streams, log, 10.0),
        )

    def left(d):
        return [name for name, r in d.items() if r["first_conflict"] is None]

    checks = dict(
        only_one_cut=all(v["cuts"] == [v["event"]] for v in cases.values()),
        blind=all(left(v["fine"]) == [k] for k, v in cases.items()),
        causal=all(
            cases[f"{s}_{k}"]["fine"][f"{s}_{q}"]["first_conflict"] == event + 1
            for s, event in ((1, CUT), (-1, 10))
            for k, q in (("terminal", "latch"), ("latch", "terminal"))
        ),
        ambiguous=all(
            len(left(v["coarse"])) > 1 and k in left(v["coarse"]) for k, v in cases.items()
        ),
        independent=all(max(r["errors_v_a"]) < 1e-8 for r in runs.values()),
    )
    return publish(
        root,
        __file__,
        m.DOI,
        runs,
        streams,
        dict(
            base="49dafac73faeb7696aafa45c1ff489c4a3182b41",
            layers=[
                "conditional DOB sign and port exclusion",
                "limited native electrical simulation only",
                "paper metrics unverified",
                "hardware unverified",
            ],
            source="Scientific Reports 14 (2024) 28985, PMC Eqs8–16,20,22. Old W.",
            cases=cases,
            period_s=T,
            omega_rad_s=OMEGA,
            motor=asdict(P.ACT),
            offset=OFFSET,
            step_v=[0.001, 10.0],
            limit_a=30.0,
            voltage_limit_v=P.V,
            hypothesis="Nominal flux. Both signs, three ports, hidden z and W.",
            initial_q_v={"1": 0.0, "-1": 4.6},
            fixtures="Plus 80 ticks step 3 to 5 A at 30. Printed minus short 32 ticks 0.5 A. "
            "One 36% limit. No ranking between different windows.",
        ),
        [
            "Digital ADC and reference must match observer inputs exactly.",
            "Exclusions are conditional. Unknown timing, rounding or gains can invalidate them.",
            "No author logs or original implementation confirmed.",
        ],
        checks,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    raise SystemExit(run(p.parse_args().output))
