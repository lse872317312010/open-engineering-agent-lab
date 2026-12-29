"""Choi: mismatched nominal model, sign, tuner epoch and constrained DOB input."""

import argparse
import math
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from benchmarks import cd_dq
from benchmarks import choi_sign_witness as c
from benchmarks.paper_replay_evidence import (
    PAPER,
    archive_stream,
    digest,
    equation,
    publish,
    replay,
    reviewed,
)
from oeal.current_control import radial_limit
from oeal.models import PMSMInput, PMSMState, state_derivative

TEXT = PAPER / "cd_choi.md"
SHA = "fa0a7b8141208cfde049fa519a720248f35aa1a56c01015ce16e1f557c40e0ff"
DOI = "10.1038/s41598-024-77701-2"
T, N = c.TS, 2000
MATCHED = replace(
    c.ACT,
    stator_resistance_ohm=c.R0,
    d_inductance_h=float(c.L0[0]),
    q_inductance_h=float(c.L0[1]),
    flux_linkage_wb=c.PSI0,
)
COLS = (
    "time_s omega_rad_s target_q_a id_a iq_a old_rad_s new_rad_s aux_d_v aux_q_v "
    "request_d_v request_q_v port_d_v port_q_v bus_v latched_d_v latched_q_v "
    "applied_d_v applied_q_v end_d_a end_q_a exact_d_a exact_q_a "
    "ideal_q_a next_ideal_q_a voltage_limited tripped"
)


def spec(src, sign, early, actual_flux=False):
    parameters = {
        k: dict(unit=unit, value=value)
        for k, unit, value in (
            ("R", "V/A", c.R0),
            ("Ld", "V*s/A", float(c.L0[0])),
            ("Lq", "V*s/A", float(c.L0[1])),
            ("psi", "V*s", c.ACT.flux_linkage_wb if actual_flux else c.PSI0),
            ("ell", "1/s", c.ELL),
            ("W0", "1/s", c.W0),
            ("T", "s", T),
            ("gamma", "1/(s**2*A**2)", c.G),
            ("rho", "s*A**2", c.RHO),
            ("sign", "1", sign),
        )
    }
    inputs = dict(id="A", iq="A", omega="1/s", ref="A", vd="V", vq="V")
    states = dict(W=dict(initial=c.W0, unit="1/s"))
    updates = dict(W="nextW")
    eqs = []

    def add(name, expr, label, unit="V"):
        eqs.append(equation(src, label, name, expr, unit))

    add("ed", "-id", "Error", "A")
    add("eq", "ref-iq", "Error", "A")
    add("cd", "omega*Lq*iq", "Coupling")
    add("cq", "-omega*(Ld*id+psi)", "Coupling")
    if sign:
        add("nextW", "W+T*gamma*(ed**2+eq**2+rho*(W0-W))", "Bandwidth", "1/s")
    else:
        add("nextW", "W0", "Comparator", "1/s")
    gain = "nextW" if early else "W"
    for x in "dq":
        states["z" + x] = dict(initial=0.0, unit="V")
        updates["z" + x] = "next" + x
        if not sign:
            add("u" + x, f"L{x}*W0*e{x}+z{x}-c{x}", "Comparator")
            add("next" + x, f"z{x}+T*R*W0*e{x}", "Comparator")
            continue
        add("dist" + x, f"z{x}+ell*L{x}*i{x}", "Estimate")
        add("u" + x, f"sign*L{x}*{gain}*e{x}+R*i{x}-c{x}-dist{x}", "Command")
        add("next" + x, f"z{x}+T*ell*(R*i{x}-c{x}-v{x}-dist{x})", "Observer")
    return dict(
        schema="oeal.algorithm-spec/1",
        id=f"choi-s{sign}-early{int(early)}-flux{int(actual_flux)}",
        source_sha256=SHA,
        period_s=T,
        parameters=parameters,
        inputs=inputs,
        states=states,
        updates=updates,
        equations=eqs,
        outputs=dict(ud="ud", uq="uq", nextW="nextW"),
        assumptions=[
            "Offline, two feedback signs. Host supplies actual or requested DOB port.",
            "Euler observer from PMC HTML Eqs13 and 14. For FL use z as integral voltage.",
        ],
    )


def simulate(
    freq, sign, early=False, delay=0, requested=False, matched=False, ticks=N, actual_flux=False
):
    if (
        freq not in (0, 20, 40, 60, -1, -2)
        or sign not in (-1, 0, 1)
        or (not sign and (early or actual_flux or requested))
        or (actual_flux and matched)
        or delay not in (0, 1)
        or not 1 <= ticks <= N
    ):
        raise ValueError("outside Choi study")
    motor = MATCHED if matched else c.ACT
    x = np.zeros(2)
    z = np.zeros(2)
    pending = np.zeros(2)
    W = c.W0
    ideal = 0.0
    trace, seq = [], []
    err = 0.0
    for k in range(ticks):
        t = k * T
        rpm = (
            1200 + 70 * math.sin(math.tau * 10 * t) if freq >= 0 else (2000 if freq == -1 else 3000)
        )
        q = (15 + 10 * math.sin(math.tau * freq * t)) if freq > 0 else (20 if not freq else 8.0)
        bus = 9.0 if freq == -1 and 1000 <= k < 1015 else 15.0
        omega = rpm * math.tau * 3 / 60
        e = np.array([0.0, q]) - x
        dh = z + c.ELL * c.L0 * x
        couple = c.nominal_coupling(x, omega)
        if actual_flux:
            couple[1] -= omega * (motor.flux_linkage_wb - c.PSI0)
        W1 = W + T * c.G * (e @ e + c.RHO * (c.W0 - W))
        u = sign * c.L0 * (W1 if early else W) * e + c.R0 * x - couple - dh
        if not sign:
            W1 = c.W0
            u = c.L0 * c.W0 * e + z - couple
        nxt = q + (ideal - q) * math.exp(-T * (W1 if early else W))
        # Delay stores the unbounded request. The actual bus is sampled at actuation.
        latched = pending if delay else u
        v = np.array(radial_limit(*latched, bus / math.sqrt(3)))
        port = u if requested else v
        z1 = z + T * (-c.ELL * z - c.ELL**2 * c.L0 * x + c.ELL * (c.R0 * x - couple - port))
        if not sign:
            z1 = z + T * c.R0 * c.W0 * e
        end = cd_dq.advance(motor, omega, x, v, T, 4)
        exact = cd_dq.matrix(motor, omega, T) @ np.r_[x, v, 1.0]
        err = max(err, float(np.linalg.norm(end - exact)))
        clipped = np.linalg.norm(v - latched) > 1e-10
        trip = np.linalg.norm(end) > 30.0
        trace.append(
            [
                t,
                omega,
                q,
                *x,
                W,
                W1,
                *z,
                *u,
                *port,
                bus,
                *latched,
                *v,
                *end,
                *exact,
                ideal,
                nxt,
                int(clipped),
                int(trip),
            ]
        )
        seq.append(
            dict(
                id=float(x[0]),
                iq=float(x[1]),
                omega=omega,
                ref=float(q),
                vd=float(port[0]),
                vq=float(port[1]),
            )
        )
        if trip:
            break
        x, z, W, pending, ideal = end, z1, W1, u, nxt
    a = np.array(trace)
    result = dict(
        freq_hz=freq if freq >= 0 else None,
        stress={-1: "sag", -2: "rated_voltage_deficit"}.get(freq),
        sign=sign,
        controller="FL30" if not sign else "DOB",
        actual_flux=actual_flux,
        use_updated_W=early,
        delay=delay,
        matched=matched,
        requested_DOB=requested,
        status="norm_stop" if a[-1, -1] else "complete",
        ticks=len(a),
        max_plant_error_a=err,
        peak_endpoint_a=float(max(np.linalg.norm(a[:, 18:20], axis=1))),
        limited=int(sum(a[:, -2])),
        min_W=float(a[:, 5:7].min()),
        max_W=float(a[:, 5:7].max()),
        min_bus_margin_v=float(min(a[:, 13] / math.sqrt(3) - np.linalg.norm(a[:, 16:18], axis=1))),
    )
    if len(a) == N and not a[-1, -1]:
        b = a[N // 2 :]
        error = b[:, 3] ** 2 + (b[:, 4] - b[:, 2]) ** 2
        result.update(
            rms_a=float(np.sqrt(np.mean(error))),
            ideal_rms_a=float(np.sqrt(np.mean(b[:, 3] ** 2 + (b[:, 4] - b[:, 22]) ** 2))),
            root_energy_a_sqrt_s=float(np.sqrt(T * np.sum(error))),
        )
        if freq > 0:
            v = np.fft.rfft(b[:, 4])[freq // 10] / np.fft.rfft(b[:, 2])[freq // 10]
            result.update(magnitude=float(abs(v)), lag_rad=float(-np.angle(v)))
    return seq, a, result


def initial_witness():
    """Sign test with no disturbance, matching parameters, zero speed and no constraints."""
    out = {}
    for sign in (-1, 1):
        voltage = sign * MATCHED.q_inductance_h * c.W0
        slope = state_derivative(PMSMState(0.0, 0.0), PMSMInput(0.0, voltage), MATCHED)
        out[str(sign)] = dict(
            voltage_v=voltage,
            slope_a_s=slope.iq_a,
            err_slope_a_s=-slope.iq_a,
            eq15_gap_a_s=slope.iq_a - c.W0,
        )
    return out


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    src = reviewed(TEXT, f"Choi {DOI}, PMC HTML Eqs6,8–16,20,22,30–31", SHA)
    runs, streams = {}, {}
    conditions = []
    for f in (0, 20, 40, 60):
        for sign in (-1, 1):
            conditions.append((f"f{f}_s{sign}", f, sign, False, 0, False, False))
    conditions.extend(
        [
            ("matched", 60, 1, False, 0, False, True),
            ("early", 60, 1, True, 0, False, False),
            ("delayed", 60, 1, False, 1, False, False),
            ("delayed_early", 60, 1, True, 1, False, False),
            ("sag", -1, 1, False, 1, False, False),
            ("sag_request", -1, 1, False, 1, True, False),
            ("rated", -2, 1, False, 0, False, False),
        ]
    )
    conditions = [(*row, False) for row in conditions]
    for f in (0, 20, 40, 60):
        conditions.append((f"fl_{f}", f, 0, False, 0, False, False, False))
        for sign in (-1, 1):
            conditions.append((f"flux_{f}_s{sign}", f, sign, False, 0, False, False, True))
    for name, f, sign, early, delay, requested, matched, actual_flux in conditions:
        seq, a, result = simulate(
            f, sign, early, delay, requested, matched, actual_flux=actual_flux
        )
        receipt, cols, rows = replay(
            root / name, TEXT, src, spec(src, sign, early, actual_flux), seq
        )
        generated = np.array(rows)[
            :,
            [
                cols.index(col)
                for col in (
                    "state_before.W",
                    "state_after.W",
                    "state_before.zd",
                    "state_before.zq",
                    "output.ud",
                    "output.uq",
                )
            ],
        ]
        delta = abs(generated - a[:, 5:11])
        result.update(
            receipt=receipt,
            max_W_difference=float(delta[:, :2].max()),
            max_voltage_difference=float(delta[:, 2:].max()),
        )
        np.savetxt(
            root / name / "independent.csv",
            a[:, [0, 5, 6, 7, 8, 9, 10, 20, 21]],
            delimiter=",",
            comments="",
            header="t,W,W1,aux_d,aux_q,ud,uq,exact_d,exact_q",
        )
        runs[name] = result
        streams[name] = archive_stream(
            root,
            name,
            COLS,
            a.tolist(),
            "Current sampled at start. Old and updated bandwidth. Applied after delay and limit. "
            "Endpoint and expm check after 100 us. aux=z for DOB and J for FL. "
            "Ideal is exact held-W target from Eq6.",
        )
    witness = initial_witness()
    checks = dict(
        eq15=abs(witness["1"]["eq15_gap_a_s"]) < 1e-10 and witness["-1"]["err_slope_a_s"] > 0,
        flux_ambiguity=all(
            runs[f"flux_{f}_s-1"]["status"] == "norm_stop"
            and runs[f"flux_{f}_s1"]["status"] == "complete"
            for f in (0, 20, 40, 60)
        ),
        comparator=all(runs[f"fl_{f}"]["status"] == "complete" for f in (0, 20, 40, 60)),
        sign=all(
            runs[f"f{f}_s-1"]["status"] == "norm_stop" and runs[f"f{f}_s1"]["status"] == "complete"
            for f in (0, 20, 40, 60)
        ),
        physical=all(
            r["max_plant_error_a"] < 1e-7 and r["min_bus_margin_v"] > -1e-12 for r in runs.values()
        ),
        state=all(
            r["max_W_difference"] < 1e-7
            and r["max_voltage_difference"] < 1e-7
            and r["min_W"] >= c.W0
            for r in runs.values()
        ),
        saturation=runs["rated"]["limited"] > N * 0.95 and runs["rated"]["rms_a"] > 8,
        port=abs(runs["sag"]["rms_a"] - runs["sag_request"]["rms_a"]) > 0.01,
        epoch=abs(runs["early"]["rms_a"] - runs["f60_s1"]["rms_a"]) > 1e-5,
    )
    return publish(
        root,
        __file__,
        DOI,
        runs,
        streams,
        dict(
            motor=asdict(c.ACT),
            initial_sign_test=witness,
            sign_setup="Matched, zero speed, i=z=0, step ref=[0,1] A at W0.",
            nominal=asdict(MATCHED),
            gain=c.G,
            rho=c.RHO,
            ell=c.ELL,
            W0=c.W0,
            sample_s=T,
            ticks=N,
            substeps=4,
            witness_stop_a=30.0,
            bus_v=15.0,
            conditions="Speed 1200+70 sin(2π10t) rpm. iq=15+10 sin(2πft) A or 20 A for f0. "
            "External motion sampled and held. Stress 8 A at 2000 rpm with bus 9 V "
            "for ticks [1000,1015) or 3000 rpm at 15 V. Initial i,z and FIFO zero.",
            time="Delayed experiments queue raw request one tick. Limit applied at bus epoch. "
            "DOB consumes applied voltage unless explicitly switched to pre-limit request. "
            "Euler controller. Actual flux in Eq10 definition only for flux_* runs. "
            "FL uses J(k), J(0)=0. Eq6 target starts at zero.",
            window="Second 0.1 s only. RMS and finite square root error integral kept distinct.",
            dq_binding=digest(cd_dq.__file__),
            witness_binding=digest(c.__file__),
        ),
        [
            "Eqs13–14 resolved in PMC HTML. Eq11 sign, Eq9 ud, Eq10 flux and timing remain.",
            "Author Fig.7 normalization and raw measurements unavailable. No replication of 39%.",
            "A completed run may be voltage-infeasible. Limits and failed transients retained.",
        ],
        checks,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    raise SystemExit(run(parser.parse_args().output))
