"""Offline Fang binding probe. No registered study, Hu control law or admission."""

import argparse
import cmath
import hashlib
import math
from dataclasses import asdict
from pathlib import Path

import numpy as np

from benchmarks.reproduce_hu_fscd import Case, advance_electrical
from oeal.agent_tools import record_ledger_object
from oeal.algorithm_model import compile_model
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.foc import FOCConfig, average_svpwm, decoupling_voltage
from oeal.model_view import _node, _param, _signal
from oeal.models import MotorParameters, PMSMState
from oeal.paper_confirmation import confirm_generated
from oeal.paper_pipeline import _write_json, generate_algorithm
from oeal.paper_source import ingest_source, read_json
from oeal.studies import DEFAULT, MOTOR, stream
from oeal.transforms import inverse_park, park

PAPER = Path(__file__).resolve().parents[1] / "examples/paper"
PLANT = MotorParameters(**(MOTOR | dict(d_inductance_h=.009, q_inductance_h=.009)))
CONTROL = FOCConfig(**(DEFAULT | dict(control_period_s=.0001, iq_reference_a=.1)))
TOL_A = 2e-6  # existing fixed-speed benchmark integrator budget


def _simulate(model, motor, c, omega):
    # n=1 only selects the full-interval analytic propagator. No Hu command queue.
    case = Case(motor.stator_resistance_ohm, motor.d_inductance_h,
                omega / math.tau, c.control_period_s, 1, 0)
    g, h, emf = case.substep()
    limit = c.vdc_v / math.sqrt(3)
    kp = case.inductance * c.bandwidth_per_s
    ki = case.resistance * c.bandwidth_per_s
    pi = CurrentPIParameters(kp, ki, kp, ki, limit, c.current_limit_a, c.tracking_rate_per_s)
    state = model.initial_state if model else CurrentPIState()
    previous = exact = 0j
    held = (0., 0.)
    currents = np.zeros(2)
    rows = []
    peak = error = 0.
    steps = math.ceil(case.ts / c.integration_step_s)
    for k in range(round(c.duration_s / case.ts)):
        t = k * case.ts
        theta = omega * t
        ref = c.iq_reference_a if k >= round(c.step_time_s / case.ts) else 0.
        applied = complex(*park(*held, theta))
        expected = previous * cmath.exp(-1j * omega * case.ts)
        if not abs(applied - expected) < 1e-11:
            raise ValueError(f"hold angle epoch mismatch at tick {k}")
        d, q = map(float, currents)
        memory = []
        if model:
            sample = dict(i_d=d, i_q=q, r_d=0., r_q=ref, v_d=previous.real, v_q=previous.imag)
            result = model.step(sample, state)
            u = complex(result["outputs"]["u_d"], result["outputs"]["u_q"])
            for snapshot in (state, result["state"]):
                memory.extend(snapshot[key] for key in ("pd", "pq", "fd", "fq"))
            state = result["state"]
        else:
            x = PMSMState(d, q, omega / motor.pole_pairs, theta / motor.pole_pairs)
            fd, fq = decoupling_voltage(motor, x)
            out = current_control_step(
                pi, state, reference_d_a=0., reference_q_a=ref, measured_d_a=d, measured_q_a=q,
                period_s=case.ts, feedforward_d_v=fd, feedforward_q_v=fq,
            )
            if out.current_reference_limited or out.voltage_limited:
                raise ValueError(f"PI saturation at tick {k}")
            u = complex(out.vd_v, out.vq_v)
            state = out.next_state
        stationary = inverse_park(u.real, u.imag, theta)
        pending = average_svpwm(*stationary, c.vdc_v)[:2]
        if not abs(u) < limit or pending != stationary:
            raise ValueError(f"voltage saturation at tick {k}")
        peak = max(peak, abs(u))
        currents = advance_electrical(case, motor, currents, t, *held, steps)
        forcing = h * expected - emf * 1j * omega * motor.flux_linkage_wb
        exact = g * exact + forcing / case.inductance
        delta = abs(complex(*currents) - exact)
        if not delta <= TOL_A:
            raise ValueError(f"electrical reference mismatch at tick {k}")
        error = max(error, delta)
        rows.append([t, theta, d, q, ref, previous.real, previous.imag, *held,
                     applied.real, applied.imag, u.real, u.imag, *currents, exact.real, exact.imag,
                     *memory])
        previous, held = u, pending
    states = [f"{epoch}_{key}" for epoch in ("old", "new")
              for key in ("pd_a", "pq_a", "fd_v", "fq_v")] if model else []
    trace = stream(
        "time_s theta_e_rad id_a iq_a ref_q_a prior_d_v prior_q_v alpha_v beta_v "
        "applied_d_v applied_q_v command_d_v command_q_v next_d_a next_q_a "
        "exact_next_d_a exact_next_q_a".split() + states, rows,
        "row k samples i[k], issues u[k] at theta[k]. Prior is raw u[k-1] (zero seed). "
        "Hold alpha/beta projected at issue, applied dq at theta[k]. Next currents at k+1.",
    )
    return dict(trace=trace, peak_command_v=peak, max_reference_error_a=error)


def probe(motor=PLANT, control=CONTROL, omega=500.):
    source = ingest_source(PAPER / "fang_mfcc.md", citation="Fang & Chen 2024; Eqs. 12–13",
                           source_kind="transcription")
    document = generate_algorithm(read_json(PAPER / "fang_mfcc.json"), source)
    confirmation = confirm_generated(document, source)[0]
    scope = confirmation["scope"]
    record = dict(binding_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  confirmation=confirmation, description=document["description"],
                  motor=asdict(motor), control=asdict(control), electrical_rad_s=omega,
                  evidence_level="model_simulated", scientific_acceptance="not_evaluated",
                  closed_loop_admission="blocked_experimental_binding_only",
                  reference_tolerance_a=TOL_A, status="blocked")
    if (omega != scope["electrical_rad_s"] or control.control_period_s != scope["period_s"]
            or motor != PLANT or control.delay_samples != 1 or control.id_reference_a != 0
            or control.bandwidth_per_s != CONTROL.bandwidth_per_s
            or control.tracking_rate_per_s != CONTROL.tracking_rate_per_s
            or control.duration_s < control.control_period_s
            or abs(control.iq_reference_a) > control.current_limit_a):
        return record | dict(reason="outside fixed-speed SPMSM binding domain")
    model = compile_model(document["specification"], source)
    runs = {}
    for name, controller in (("mfcc", model), ("pi", None)):
        try:
            runs[name] = _simulate(controller, motor, control, omega)
        except ValueError as exc:
            return record | dict(reason=f"{name}: {exc}")
    return record | dict(status="simulated", runs=runs)


def project(ledger, record):
    """Read-only structure, settings and experiment from one verified ledger object."""
    digest = record_ledger_object(ledger, record, verify_existing=True)
    desc = record["description"]
    params = [_param(k, p["value"], p["unit"]) for k, p in desc["parameters"].items()]
    nodes = [
        _node("mfcc", None, desc["id"], desc["source_sha256"], desc["state_update"],
              params, []),
        *[_node(eq["name"], "mfcc", eq["name"], eq["anchor"], eq["expr"], [], [])
          for eq in desc["equations"]],
        _node("pi", None, "Fixed PI", "oeal.current_control.current_control_step",
              "Kp=L*bandwidth, Ki=R*bandwidth, dq decoupling", [], []),
        _node("hold", None, "One tick delay", "oeal.foc.average_svpwm",
              "inverse Park at issue, stationary hold from next tick", [], []),
        _node("plant", None, "Prescribed speed", "oeal.models.state_derivative",
              "electrical projection only", [], []),
    ]
    signals = []
    owners = {node["id"]: node for node in nodes}
    for name, run in record.get("runs", {}).items():
        trace = run["trace"]
        for col, unit in zip(trace["columns"], trace["units"], strict=True):
            owner = ("hold" if col.startswith(("alpha", "beta", "applied", "prior"))
                     else name if col.startswith(("command", "old", "new", "ref")) else "plant")
            epoch = "k+1" if col.startswith(("next", "exact", "new")) else (
                "k-1" if col.startswith("prior") else "k")
            signal = _signal(f"{name}.{col}", owner, col, unit, epoch)
            signal.update(column=col, run=name)
            signals.append(signal)
            owners[owner]["signals"].append(signal["id"])
    return dict(ledger_object_sha256=digest, nodes=nodes, signals=signals,
                dependencies={e["name"]: e["dependencies"] for e in desc["equations"]},
                updates=desc["updates"],
                outputs=desc["outputs"], states=desc["states"], inputs=desc["inputs"],
                settings={k: record[k] for k in ("motor", "control", "electrical_rad_s")},
                experiment={k: record[k] for k in ("status", "reason", "runs",
                            "closed_loop_admission", "scientific_acceptance") if k in record})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--view", type=Path, help="optional new projection JSON file")
    args = parser.parse_args()
    evidence = probe()
    args.ledger.mkdir(parents=True, exist_ok=True)
    digest = record_ledger_object(args.ledger, evidence)
    print(digest, evidence["status"], evidence.get("reason", ""))
    if args.view:
        _write_json(args.view, project(args.ledger, evidence))
    raise SystemExit(int(evidence["status"] == "blocked"))
