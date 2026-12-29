"""Choi. Separate one-tick latency, voltage limitation and measured DOB port."""

import argparse
import math
from dataclasses import asdict
from itertools import product
from pathlib import Path

import numpy as np

from benchmarks import cd3_common as a
from benchmarks import cd_choi as c
from benchmarks import cd_dq
from benchmarks.paper_replay_evidence import archive_stream, replay, reviewed
from oeal.algorithm_model import compile_model
from oeal.current_control import CurrentPIParameters, CurrentPIState, radial_limit

P = c.c
B = a.Bench(c.T, 15.0, 20.0, 30.0, P.ACT.q_inductance_h)
MODES = {"printed": -1, "terminal": 1, "latch": 1, "request": 1, "fl": 0, "pi": 0}


def drive(root, key, src, streams, mode, rpm, scene):
    if mode not in MODES or rpm not in (1450, 2250):
        raise ValueError("unknown run")
    sign = MODES[mode]
    w = math.tau * P.ACT.pole_pairs * rpm / 60
    spec = c.spec(src, sign, False)
    model = compile_model(spec, src)
    state = model.initial_state
    pi = CurrentPIParameters(
        P.W0 * P.L0[0],
        P.W0 * P.R0,
        P.W0 * P.L0[1],
        P.W0 * P.R0,
        B.bus_v / math.sqrt(3),
        B.ref_a,
        P.W0,
    )
    zpi = CurrentPIState()
    s = a.challenge(B, scene)
    _, ref, noise, cap, pulse = s
    rows, seq, history, observer = [], [], [], []
    x, queue, aux = np.zeros((3, 2))
    gain = P.W0
    cuts = 0
    for k in range(a.N):
        y = x + noise[k]
        u = np.array(radial_limit(*(queue + pulse[k]), cap[k]))
        couple = P.nominal_coupling(y, w)
        port = u
        if mode == "pi":
            cmd, zpi, clip = a.pi_step(pi, zpi, ref[k], y, c.T, -couple)
            cuts += int(clip)
            gain1 = P.W0
            aux1 = np.array([zpi.integral_d_v, zpi.integral_q_v])
        else:
            sample = dict(id=float(y[0]), iq=float(y[1]), omega=w, ref=float(ref[k, 1]))
            port = queue if mode == "latch" else u
            if mode == "request":
                # Request is independent of the current DOB input. No state commit here.
                probe = model.step(sample | dict(vd=0.0, vq=0.0), state)["outputs"]
                port = np.array([probe["ud"], probe["uq"]])
            sample.update(vd=float(port[0]), vq=float(port[1]))
            result = model.step(sample, state)
            state = result["state"]
            cmd = np.array([result["outputs"]["ud"], result["outputs"]["uq"]])
            seq.append(sample)
            err = ref[k] - y
            if sign:
                ref_u = sign * P.L0 * gain * err + (P.R0 - P.ELL * P.L0) * y - couple - aux
                gain1 = (1 - c.T * P.G * P.RHO) * gain + c.T * P.G * (P.RHO * P.W0 + err @ err)
                aux1 = (1 - c.T * P.ELL) * aux + c.T * P.ELL * (
                    (P.R0 - P.ELL * P.L0) * y - couple - port
                )
            else:
                ref_u = P.L0 * gain * err - couple + aux
                gain1 = gain
                aux1 = aux + c.T * P.R0 * P.W0 * err
            history.append(
                [
                    k * c.T,
                    *ref_u,
                    *aux1,
                    gain1,
                    max(abs(ref_u - cmd)),
                    max(abs(aux1 - [state["zd"], state["zq"]])),
                    abs(gain1 - state["W"]),
                ]
            )
        observer.append([k * c.T, *port, *aux, *aux1, gain, gain1, *cmd])
        end = cd_dq.advance(P.ACT, w, x, u, c.T, 6)
        exact = cd_dq.matrix(P.ACT, w, c.T) @ np.r_[x, u, 1.0]
        stop = np.linalg.norm(end) > B.stop_a
        rows.append(a.trial(k, B, s, P.ACT, w, x, cmd, queue, u, u, end, exact, stop))
        if stop:
            break
        x, queue, aux, gain = end, cmd, aux1, gain1
    score = a.score(root, streams, key, B, scene, rows, "norm_stop" if stop else "complete")
    streams[key + "_state"] = archive_stream(
        root,
        key + "_state",
        "time_s port_d_v port_q_v aux_d_v aux_q_v next_d_v next_q_v W_rad_s next_W_rad_s "
        "issue_d_v issue_q_v",
        observer,
        "DOB port, independent z and W before and after, issued for k+1. "
        "FL or PI aux means integrator. Port unused there. PI issue is internally limited.",
    )
    score.update(mode=mode, internal_caps=cuts, peak_W=max(z[8] for z in observer))
    if mode == "pi":
        return score, None
    receipt, cols, trace = replay(root / ("model_" + key), c.TEXT, src, spec, seq)
    np.savetxt(
        root / ("model_" + key) / "independent.csv",
        history,
        delimiter=",",
        comments="",
        header="time_s,ud_v,uq_v,zd_v,zq_v,W_per_s,du_v,dz_v,dW_per_s",
    )
    output = np.asarray(trace)[:, [cols.index("output." + k) for k in ("ud", "uq")]]
    if not np.array_equal(output, np.asarray(rows)[:, 10:12]):
        raise ValueError("control replay mismatch")
    return score, dict(
        receipt=receipt,
        mode=mode,
        max_error_u_z_W=np.max(np.array(history)[:, -3:], axis=0).tolist(),
    )


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    src = reviewed(c.TEXT, c.DOI, c.SHA)
    runs, streams, cases = {}, {}, {}
    for rpm, scene, mode in product((1450, 2250), a.SCENES, MODES):
        key = f"{mode}_{rpm}_{scene}"
        cases[key], record = drive(root, key, src, streams, mode, rpm, scene)
        if record:
            runs["model_" + key] = record
    # Isolate port effects using the exact common prefix before the first actuator discrepancy.
    port = {}
    for rpm, scene in product((1450, 2250), a.SCENES):
        label = f"{rpm}_{scene}"
        term, latch, req = [
            np.loadtxt(root / streams[m + "_" + label]["csv"], delimiter=",", skiprows=1, ndmin=2)
            for m in ("terminal", "latch", "request")
        ]
        k = np.flatnonzero(np.linalg.norm(term[:, 12:14] - term[:, 17:19], axis=1) > 1e-10)
        cut = int(k[0]) if len(k) else len(term)
        m = min(cut + 1, len(term), len(latch))
        port[label] = dict(
            first_external_change=None if cut == len(term) else cut,
            common_command_max_v=float(np.max(abs(term[:m, 10:12] - latch[:m, 10:12]))),
            matched_prefix=m,
            request_gap_tick1_v=float(np.linalg.norm(term[1, 10:12] - req[1, 10:12])),
            identity_error_v=float(
                np.linalg.norm(
                    term[m, 10:12]
                    - latch[m, 10:12]
                    - c.T * P.ELL * (term[m - 1, 17:19] - term[m - 1, 12:14])
                )
            )
            if m < min(len(term), len(latch))
            else None,
            following_gap_v=float(np.linalg.norm(term[m, 10:12] - latch[m, 10:12]))
            if m < min(len(term), len(latch))
            else None,
        )
    checks = dict(
        printed_stop=all(
            x["status"] == "norm_stop" for x in cases.values() if x["mode"] == "printed"
        ),
        independent=all(max(x["max_error_u_z_W"]) < 1e-7 for x in runs.values()),
        port=all(
            x["common_command_max_v"] < 1e-8
            and x["request_gap_tick1_v"] > 1e-4
            and (x["identity_error_v"] or 0) < 1e-9
            for x in port.values()
        )
        and any((x["following_gap_v"] or 0) > 1e-5 for x in port.values()),
        baseline=all(
            cases[f"{m}_1450_clean"]["status"] == "complete" for m in ("terminal", "pi", "fl")
        ),
    )
    return a.finish(
        root,
        __file__,
        c.DOI,
        B,
        runs,
        streams,
        cases,
        dict(
            source="Sci Rep 14,28985 PMC HTML Eqs8–16,20,22,30–31.",
            motor=asdict(P.ACT),
            signs=MODES,
            delay_samples=1,
            ports=port,
            pi="Kp=W0 L0, Ki=W0 R0, nominal coupling, integral first, back calculation W0. "
            "FL uses old integral per Eqs30–31. Zero initial currents, observer and queue.",
            timing="DOB uses old W and nominal flux. terminal=applied[k], latch=issued[k−1], "
            "request=issued[k]. Request sampled at k for actuation k+1. Fixed actual speed.",
        ),
        [
            "The positive Eq11 sign is an independent interpretation. No author-side sign change.",
            "The artificial pulse, held speed, ADC and one-tick delay do not identify a real DOB "
            "input port. A stopped trajectory has no full-window tracking score.",
        ],
        checks,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    raise SystemExit(run(p.parse_args().output))
