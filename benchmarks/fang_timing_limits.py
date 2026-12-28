"""Fang MFCC: scope the PWM timing and saturation ambiguity using native OEAL."""

import argparse
import cmath
import hashlib
import math
from pathlib import Path

import numpy as np

from benchmarks.fang_binding import CONTROL, PAPER, PLANT
from benchmarks.reproduce_hu_fscd import Case, advance_electrical
from oeal.agent_tools import record_ledger_object
from oeal.algorithm_model import compile_model
from oeal.foc import average_svpwm
from oeal.paper_pipeline import _write_json, generate_algorithm, run_generated
from oeal.paper_source import ingest_source, read_json
from oeal.studies import stream

DOI = "10.3390/en17112649"
W = 500.
H = CONTROL.control_period_s
RS, L, PSI = PLANT.stator_resistance_ohm, PLANT.d_inductance_h, PLANT.flux_linkage_wb
G = H / L
B1, B2 = .85 - .15j, .9 + .7j
TICK_STEP, TICKS = 50, 300
MOTOR = PLANT
COLUMNS = (
    "time_s theta_e_rad ref_q_a measured_d_a measured_q_a "
    "issue_d_v issue_q_v issue_alpha_v issue_beta_v "
    "staged_alpha_v staged_beta_v applied_alpha_v applied_beta_v "
    "observer_prior_d_v observer_prior_q_v applied_d_v applied_q_v "
    "voltage_limited i_next_d_a i_next_q_a exact_d_a exact_q_a "
    "native_error_a command_error_v observer_f_d_v observer_f_q_v"
).split()


def simulate(projection, history, ref, bus):
    """Do not silently treat hypotheses about PWM projection/feedback as author facts."""
    if projection not in ("issue", "load") or history not in ("raw", "applied"):
        raise ValueError("unknown timing hypothesis")
    limit = bus / math.sqrt(3)
    if not (math.isfinite(bus) and bus > 0 and math.isfinite(ref) and abs(ref) <= 15):
        raise ValueError("invalid synthetic case")
    source = ingest_source(PAPER / "fang_mfcc.md", citation="Fang & Chen 2024; Eqs. 12–13",
                           source_kind="transcription")
    doc = generate_algorithm(read_json(PAPER / "fang_mfcc.json"), source)
    model = compile_model(doc["specification"], source)
    state = model.initial_state
    case = Case(RS, L, W / math.tau, H, 1, 0)
    current, held, previous = np.zeros(2), 0j, 0j
    prediction, f = 0j, 0j
    exact_current = 0j
    # Independent exact stationary-hold solution for the isotropic plant.
    a = cmath.exp(complex(-RS / L, -W) * H)
    b = -math.expm1(-RS / L * H) / RS * cmath.exp(-1j * W * H)
    c = -1j * W * PSI * (1 - a) / (RS + 1j * W * L)
    required = abs(c / b)
    settings = dict(projection=projection, history=history, reference_q_a=ref, bus_v=bus,
                    period_s=H, electrical_rad_s=W, limit_v=limit, equilibrium_v=required)
    base = dict(doi=DOI, source_manifest_sha256=doc["description"]["source_manifest_sha256"],
                source_sha256=source["source_sha256"], settings=settings,
                scientific_acceptance="not_evaluated",
                closed_loop_admission="blocked_hypothesis_only")
    if required >= limit:
        return base | dict(status="blocked_equilibrium", reason="zero-current hold infeasible")
    inputs, rows, commands = [], [], []
    status = "completed_hypothesis"
    for k in range(TICKS):
        t = k * H
        theta = W * t
        measured = complex(*current)
        if abs(measured) > CONTROL.current_limit_a:
            status = "blocked_current_envelope"
            break
        r = 1j * ref if k >= TICK_STEP else 0j
        applied = held * cmath.exp(-1j * theta)
        prior = previous if history == "raw" else applied
        sample = dict(i_d=measured.real, i_q=measured.imag, r_d=r.real, r_q=r.imag,
                      v_d=prior.real, v_q=prior.imag)
        out = model.step(sample, state)
        u = complex(out["outputs"]["u_d"], out["outputs"]["u_q"])
        # Independent complex Eq. 12–13 calculation; old state, not generated output.
        error = measured - prediction
        prediction = (1 - 1j * W * H) * measured + G * prior - G * f - B1 * error
        f -= B2 * error
        expected_u = (r - (1 - 1j * W * H) * prediction) / G + f
        state = out["state"]
        angle = theta + (W * H if projection == "load" else 0)
        stationary = u * cmath.exp(1j * angle)
        alpha, beta, _ = average_svpwm(stationary.real, stationary.imag, bus)
        staged = complex(alpha, beta)
        clipped = abs(stationary) > limit + 1e-10
        nxt = advance_electrical(case, MOTOR, current, t, held.real, held.imag, 32)
        exact_current = a * exact_current + b * applied + c
        rows.append([t, theta, r.imag, measured.real, measured.imag, u.real, u.imag,
                     stationary.real, stationary.imag, staged.real, staged.imag,
                     held.real, held.imag, prior.real, prior.imag, applied.real, applied.imag,
                     int(clipped), *nxt, exact_current.real, exact_current.imag,
                     abs(complex(*nxt) - exact_current), abs(u - expected_u), f.real, f.imag])
        inputs.append(sample)
        commands.append(u)
        current, previous, held = nxt, u, staged
        if not all(math.isfinite(float(v)) for v in rows[-1]):
            status = "blocked_nonfinite"
            break
        if abs(complex(*nxt)) > CONTROL.current_limit_a:
            status = "blocked_current_envelope"
            break
    cols, replay, receipt = run_generated(doc, source, {"inputs": inputs})
    d, q = (cols.index("output." + axis) for axis in ("u_d", "u_q"))
    metrics = dict(
        max_native_error_a=max(row[22] for row in rows),
        max_controller_error_v=max(row[23] for row in rows),
        max_replay_error_v=max(abs(complex(row[d], row[q]) - u)
                               for row, u in zip(replay, commands, strict=True)),
        max_terminal_tracking_error_a=max(
            abs(complex(row[18], row[19]) - 1j * ref) for row in rows[-10:]
        ),
        clipped_ticks=sum(row[17] for row in rows),
        max_prior_vs_applied_v=max(
            abs(complex(row[13], row[14]) - complex(row[15], row[16])) for row in rows
        ),
        max_f_v=max(abs(complex(row[24], row[25])) for row in rows),
        max_d_a=max(abs(row[18]) for row in rows),
    )
    return base | dict(status=status, metrics=metrics, pipeline_receipt=receipt,
                       sequence={"inputs": inputs},
                       trace=stream(COLUMNS, rows, "Sample at k; PWM issue at k; stage for k+1. "
                                    "Measured prior voltage applied during [k,k+1); "
                                    "next current k+1. Source model unchanged; "
                                    "timing and saturation policies are synthetic alternatives."))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    ledger = args.output / "ledger"
    ledger.mkdir()
    records = []
    for projection in ("issue", "load"):
        for history in ("raw", "applied"):
            for ref, bus in ((0., 48.), (.1, 48.), (2., 48.), (2., 24.)):
                r = simulate(projection, history, ref, bus)
                name = f"{projection}-{history}-{ref}-{bus}"
                digest = record_ledger_object(ledger, r)
                _write_json(args.output / (name + ".json"), r)
                records.append(dict(case=name, digest=digest, status=r["status"],
                                    metrics=r.get("metrics")))
    _write_json(args.output / "summary.json", records)
    print(hashlib.sha256((args.output / "summary.json").read_bytes()).hexdigest(), len(records))


if __name__ == "__main__":
    main()
