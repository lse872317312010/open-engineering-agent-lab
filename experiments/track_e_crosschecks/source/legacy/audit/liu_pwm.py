"""Conditional pulse and speed-readout sensitivity of the Liu event windows.

Uses the retained *full-run* native states and memories. Reuse OEAL's existing
motor step at subinterval boundaries, with a two-level gate schedule obtained
from its own centered SVPWM duties. This script never integrates its own plant.
The paper's modulation latch and differentiator are unresolved.
"""
import argparse
import cmath
import hashlib
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
from repeat import get_record

from benchmarks.track_e import liu
from benchmarks.track_e.evidence import BOUNDARY, _csv, provenance
from oeal.agent_tools import record_ledger_object
from oeal.current_control import CurrentPIState, current_control_step
from oeal.foc import _advance_stationary, average_svpwm, decoupling_voltage
from oeal.ir import document_hash
from oeal.models import MotorParameters, PMSMState
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json
from oeal.studies import stream
from oeal.transforms import clarke, inverse_park

D = liu.DT
BUS = liu.VDC
N = 20  # 100 us / 5 us
COLUMNS = (
    "time_s load_nm ref_rad ref_rad_s ref_rad_s2 id_a iq_a speed_rad_s angle_rad "
    "measured_speed_rad_s z_rad_s2 speed_hat_rad_s rho_hat_rad_s2 iq_ref_a "
    "integral_d_v integral_q_v vd_v vq_v alpha_request_v beta_request_v "
    "average_alpha_v average_beta_v duty_a duty_b duty_c"
).split()
SWITCH = "time_s duration_s qa qb qc alpha_v beta_v".split()
MODES = ("hold", "pulse", "pulse_secant", "average_secant")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def schedule(duties):
    """Within a carrier period give each phase one centered high pulse.

    Return exact boundaries in units of control ticks (0..20), three gates
    and physical stationary voltages. Coincident edges are coalesced.
    """
    require(len(duties) == 3 and all(0 <= d <= 1 for d in duties), "not three legal duties")
    edges = {0., float(N)} | {N*(1+sign*d)/2 for sign in (-1, 1) for d in duties}
    intervals = []
    for lo, hi in zip(sorted(edges)[:-1], sorted(edges)[1:], strict=True):
        gates = tuple(int(abs((lo+hi)/N-1) < d) for d in duties)
        a, b, _ = clarke(*(BUS*q for q in gates))
        intervals.append((lo, hi, gates, a, b))
    return intervals


def audit_schedule(duties, spans, demand):
    # Space vector evaluated independently from complex 120-degree phase axes.
    weight = cmath.exp(2j*math.pi/3)
    integral = 0j
    charge = np.zeros(3)
    centroid = np.zeros(3)
    last = 0.
    for lo, hi, gates, alpha, beta in spans:
        require(lo == last and hi > lo, "noncontiguous switching intervals")
        q0, q1, q2 = gates
        known = (2*BUS/3)*(q0+q1*weight+q2*weight**2)
        require(abs(known-complex(alpha, beta)) < 1e-10, "phase order or gate mismatch")
        integral += known*(hi-lo)/N
        charge += np.array(gates)*(hi-lo)/N
        centroid += np.array(gates)*(hi**2-lo**2)/(2*N*N)
        last = hi
    require(last == N and np.max(abs(charge-duties)) < 1e-12, "wrong pulse widths")
    require(np.max(abs(centroid-charge/2)) < 1e-12, "pulses are not centered")
    defect = abs(integral-complex(*demand))
    require(defect < 1e-10, "mean voltage different from latched voltage")
    return defect


def preflight():
    duty = (.75, .5, .25)
    pattern = schedule(duty)
    require([i[2] for i in pattern] == [(0, 0, 0), (1, 0, 0), (1, 1, 0), (1, 1, 1),
                                        (1, 1, 0), (1, 0, 0), (0, 0, 0)], "wrong sequence")
    require([i[0] for i in pattern] == [0, 2.5, 5, 7.5, 12.5, 15, 17.5], "wrong edges")
    known = (75, 25*math.sqrt(3))
    audit_schedule(duty, pattern, known)
    for d in ((0., 0., 0.), (1., 1., 1.), (.5, .5, .5)):
        audit_schedule(d, schedule(d), (0, 0))
    changed = pattern.copy()
    lo, hi, gates, a, b = changed[2]
    changed[2] = lo, hi, (1, 0, 1), a, b
    try:
        audit_schedule(duty, changed, known)
    except ValueError as err:
        require("phase order" in str(err), "unexpected negative")
    else:
        raise ValueError("gate swap not detected")
    return dict(known_duty=list(duty), mean_v=list(known), phase_swap_rejected=True)


def balances(motor, old, new, voltage, load, h):
    # Independent integrated stationary flux and rotor momentum balances.
    # Divide by the 5 us tick, even for very short subintervals at a switch.
    i0, i1 = (complex(x.id_a, x.iq_a)*cmath.exp(2j*x.mechanical_angle_rad)
              for x in (old, new))
    psi0, psi1 = (motor.flux_linkage_wb*cmath.exp(2j*x.mechanical_angle_rad)
                  for x in (old, new))
    emf = .05*(i1-i0) + psi1-psi0 + h*(.75*(i1+i0)-voltage)
    w0, w1 = old.mechanical_speed_rad_s, new.mechanical_speed_rad_s
    momentum = (motor.inertia_kg_m2*(w1-w0) + h*(load +
                .5*motor.viscous_friction_nms*(w1+w0)
                - 1.5*motor.flux_linkage_wb*(old.iq_a+new.iq_a)))
    return abs(emf)/D, abs(momentum)/D


def window(run):
    raw = run["trace"]
    cols, rows = raw["columns"], np.asarray(raw["samples"])
    tick = np.rint(rows[:, 0]*200000).astype(int)
    event = int(run["load_step_s"]*200000)
    selected = (tick >= event-20) & (tick < event+220)
    require(np.array_equal(tick[selected], np.arange(event-20, event+220)), "missing event row")
    return dict(zip(cols, rows[selected].T.tolist(), strict=True))


def run_mode(run, x, mode):
    motor = MotorParameters(**run["motor"])
    state = PMSMState(*(x[k][0] for k in ("id_a", "iq_a", "speed_rad_s", "angle_rad")))
    pi = CurrentPIState(x["integral_d_v"][0], x["integral_q_v"][0])
    memory = tuple(x[k][0] for k in ("z_rad_s2", "speed_hat_rad_s", "rho_hat_rad_s2"))
    rows, switches = [], []
    pulse = mode.startswith("pulse")
    secant = mode.endswith("secant")
    previous = None
    worst_voltage = worst_flux = worst_mechanical = 0.
    for i, t in enumerate(x["time_s"]):
        load = x["load_nm"][i]
        ref = tuple(x[k][i] for k in ("ref_rad", "ref_rad_s", "ref_rad_s2"))
        theta = state.mechanical_angle_rad
        measured = ((theta-previous)/D if secant and previous is not None else
                    state.mechanical_speed_rad_s)
        sensed = replace(state, mechanical_speed_rad_s=measured)
        previous = theta
        iq, rates = liu.control(sensed, ref, memory, run["controller"],
                                run["observer_iq"] == "Fig 2 command")
        fd, fq = decoupling_voltage(liu.NOM, sensed)
        cmd = current_control_step(
            liu.PI, pi, reference_d_a=0., reference_q_a=iq, measured_d_a=state.id_a,
            measured_q_a=state.iq_a, period_s=D, feedforward_d_v=fd, feedforward_q_v=fq)
        require(not cmd.current_reference_limited, "reference clipped")
        request = inverse_park(cmd.vd_v, cmd.vq_v, 2*theta)
        a, b, requested_duty = average_svpwm(*request, BUS)
        phase = i % N
        if mode.startswith("average") or phase == 0:
            latched = a, b
            duties = requested_duty
            if pulse:
                spans = schedule(duties)
                defect = audit_schedule(duties, spans, latched)
                worst_voltage = max(worst_voltage, defect)
                switches.extend([t+lo*D, (hi-lo)*D, *gates, u, v]
                                for lo, hi, gates, u, v in spans)
        if pulse:
            segments = [(u, v, D*(min(hi, phase+1)-max(lo, phase)))
                        for lo, hi, _, u, v in spans if hi > phase and lo < phase+1]
        else:
            segments = [(*latched, D)]
        rows.append([t, load, *ref, *state.as_array(), measured, *memory, iq, pi.integral_d_v,
                     pi.integral_q_v, cmd.vd_v, cmd.vq_v, a, b, *latched, *duties])
        require(abs(sum(h for _, _, h in segments)-D) < 1e-16, "incomplete tick")
        for u, v, h in segments:
            new = _advance_stationary(motor, state, u, v, load, h)
            flux, mechanical = balances(motor, state, new, complex(u, v), load, h)
            worst_flux = max(flux, worst_flux)
            worst_mechanical = max(mechanical, worst_mechanical)
            state = new
        pi = cmd.next_state
        memory = tuple(v+D*dv for v, dv in zip(memory, rates, strict=True))
    require(max(worst_flux, worst_mechanical) < 1e-5, "flux or torque residual")
    trace = stream(COLUMNS, rows, "solver_samples")
    arrays = dict(zip(COLUMNS, np.asarray(rows).T, strict=True))
    if mode == "average":
        # Recreate the exact trajectory from the saved first tick, without resets.
        for k in arrays.keys() & x.keys():
            require(np.array_equal(arrays[k], x[k]), f"seed did not reproduce {k}")
        for request_col, parent in (("alpha_request_v", "alpha_v"), ("beta_request_v", "beta_v")):
            require(np.array_equal(arrays[request_col], x[parent]), "hold mismatch")
    obj = dict(trace=trace, max_mean_voltage_error_v=worst_voltage,
               max_normalized_flux_defect_v=worst_flux,
               max_normalized_momentum_defect_nm=worst_mechanical)
    if pulse:
        obj["gates"] = stream(SWITCH, switches, "solver_samples")
    return obj, arrays


def exercise(record):
    witness = preflight()
    settings = record["settings"]
    require(settings["integration_step_s"] == D and settings["vdc_v"] == BUS == 300.
            and settings["paper_switching_hz"]*N == 200000, "clock or bus mismatch")
    cases = {}
    for key, run in record["runs"].items():
        data = window(run)
        _, average = run_mode(run, data, "average")
        refs = {"average": average}
        for mode in MODES:
            obj, arrays = run_mode(run, data, mode)
            ref_key = {"hold": "average", "pulse": "hold", "pulse_secant": "pulse",
                       "average_secant": "average"}[mode]
            ref = refs[ref_key]
            refs[mode] = arrays
            delta = {k: float(np.max(abs(arrays[k]-ref[k]))) for k in
                     ("id_a", "iq_a", "angle_rad", "speed_rad_s", "iq_ref_a")}
            cases[f"{key}_{mode}"] = dict(parent=key, mode=mode, compared_to=ref_key,
                                           max_abs_delta=delta, **obj)
    require(len(cases) == 88, "expected 4 conditional traces for each of 22 runs")
    return dict(
        **BOUNDARY, source=record["doi"], url=record["url"], parent_ledger=document_hash(record),
        source_script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        scope="Conditional event-window PWM and angle readout sensitivity only. "
              "Not full-history switching, an author timing claim or a settling measurement.",
        inputs=dict(
            tick_s=D, carrier_cycles=12, ticks_per_cycle=N, carrier_hz=10000, vdc_v=BUS,
            window="240 consecutive samples, from 20 pre-event to 219 post-event ticks",
            initial="first saved sample including actual motor state, PI and observer memory",
            feedback="Every 5 us. Secant branches use backward angle difference, first row "
                     "uses actual speed. No encoder noise or quantization.",
            hold="Redetermine feedback every 5 us, refresh held average every 100 us.",
            pulse="Latch centered native duty at each 100 us period start, ideal two-level "
                  "gates. Split native 5 us integration at exact edges.",
            pulse_secant="Same pulse schedule rule, with measured speed from angle.",
            average_secant="Original average modulation and update rate, secant speed.",
            parent="Recreate the original average modulation, sample by sample, before variants.",
        ),
        checks=witness | dict(exact_average_replays=len(record["runs"])), cases=cases,
    )


def export(parent, output, verify=False, *, allow_windows=False):
    record = get_record(parent, "liu")
    require(record["provenance"] == provenance("liu"), "wrong upstream code")
    require(allow_windows or sum(r["ticks"] for r in record["runs"].values()) == 65_600_000,
            "full replay required for publication")
    receipt = exercise(record)
    if not verify:
        output.mkdir(parents=True, exist_ok=False)
        (output/"ledger").mkdir()
        (output/"csv").mkdir()
    ledger = record_ledger_object(output/"ledger", receipt, verify_existing=verify)
    proj = {k: v for k, v in receipt.items() if k != "cases"}
    proj.update(ledger=ledger, cases={})
    for key, obj in sorted(receipt["cases"].items()):
        meta = {k: v for k, v in obj.items() if k not in ("trace", "gates")}
        for label in ("trace", "gates"):
            if label not in obj:
                continue
            trace = obj[label]
            raw = _csv(trace)
            filename = "csv/"+key+"_"+label+".csv"
            if verify:
                require((output/filename).read_bytes() == raw, "unexpected CSV")
            else:
                with (output/filename).open("xb") as f:
                    f.write(raw)
            meta[label] = {k: v for k, v in trace.items() if k != "samples"}
            meta[label].update(rows=len(trace["samples"]), csv=filename,
                               csv_sha256=hashlib.sha256(raw).hexdigest())
        proj["cases"][key] = meta
    if verify:
        require(proj == read_json(output/"result.json"), "projection mismatch")
    else:
        _write_json(output/"result.json", proj)
    print(ledger, len(proj["cases"]), "conditional traces")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("full_parent", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    export(args.full_parent, args.output, args.verify)
