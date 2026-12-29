"""Liu §4 supplementary two-level simulation. Direct speed, Eq. 8, Fig. 5–6 inputs.

This module only schedules the existing OEAL plant and controller primitives.
The switch latch and ideal gates are conditional choices. No author waveforms
or controller tuning information are supplied by the paper.
"""
import argparse
import hashlib
import math
import struct
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from liu_pwm import BUS, COLUMNS, D, N, audit_schedule, balances, preflight, require, schedule

from benchmarks.track_e import liu
from benchmarks.track_e.evidence import _csv, provenance
from oeal.current_control import CurrentPIState, current_control_step
from oeal.foc import _advance_stationary, average_svpwm, decoupling_voltage
from oeal.ir import document_hash
from oeal.models import MotorParameters, PMSMState
from oeal.paper_pipeline import _write_json
from oeal.studies import stream
from oeal.transforms import inverse_park

HZ = liu.HZ
COLS = [*COLUMNS, "position_error_rad", "speed_error_rad_s", "rho_rad_s2", "voltage_limited"]
GATES = "time_s duration_s qa qb qc edge_alpha_v edge_beta_v".split()
PACK = struct.Struct(f"<{len(COLS)}d").pack
PACK_GATE = struct.Struct("<7d").pack
KEYS = tuple(f"t{i}_{law}" for i in range(1, 5) for law in liu.OBS)


def sources():
    files = {name: hashlib.sha256((Path(__file__).parent/name).read_bytes()).hexdigest()
             for name in ("liu_pwm.py", "liu_drive.py")}
    return dict(scripts=files, native_and_adapter=document_hash(provenance("liu")))


def inputs(key, run):
    require(key in KEYS and key == f"t{run['case']}_{run['controller']}", "wrong case")
    require(run["observer_iq"] in ("Eq 8 measured", "bypass (inactive zero estimate columns)"),
            "wrong current source")
    require(run["reference"] == ("sine" if run["case"] <= 2 else "5 s edge spacing"),
            "wrong command")
    return {k: run[k] for k in ("case", "controller", "observer_iq", "reference", "motor",
                                 "load_step_s", "published_table", "published_peak_deg",
                                 "published_settling_s")}


def simulate(config, *, short=False, progress=False):
    case, law, motor = config["case"], config["controller"], MotorParameters(**config["motor"])
    event = int(config["load_step_s"]*HZ)
    end = (10 if case <= 2 else 19)*HZ
    stop = 240 if short else end
    next_edge = min(end, 15*HZ)
    low, high = (0., 3.) if case <= 2 else (3., .5)
    changes = [event] if case <= 2 else [event, 5*HZ, 10*HZ, 15*HZ]
    require(event == (8 if case <= 2 else 13)*HZ and HZ == 200_000 and N == 20, "clock")
    state, pi, memories = PMSMState(), CurrentPIState(), (0., 0., 0.)
    digest, gate_digest = hashlib.sha256(), hashlib.sha256()
    samples, edges = {}, []
    peak = max_current = None
    upper, inside = [None, None], [None, None]
    max_voltage_err = max_flux = max_torque = 0.
    min_gate_s = math.inf
    stiff = nominal = n_edges = substeps = 0
    band = math.radians(.1)
    for k in range(stop):
        t = k/HZ
        phase = k % N
        load = low if k < event else high
        ref = liu.reference(case, k)
        angle, speed = state.mechanical_angle_rad, state.mechanical_speed_rad_s
        e, v = ref[0]-angle, ref[1]-speed
        iq, rates = liu.control(state, ref, memories, law)
        fd, fq = decoupling_voltage(liu.NOM, state)
        cmd = current_control_step(
            liu.PI, pi, reference_d_a=0., reference_q_a=iq, measured_d_a=state.id_a,
            measured_q_a=state.iq_a, period_s=D, feedforward_d_v=fd, feedforward_q_v=fq,
        )
        require(not cmd.current_reference_limited, "clipped iq")
        a, b, abc = average_svpwm(*inverse_park(cmd.vd_v, cmd.vq_v, 2*angle), BUS)
        if phase == 0:
            if progress and k % HZ == 0:
                print(f"t{case}_{law}  {k//HZ:2}/{end//HZ} s", flush=True)
            # Retain whole carriers for every reference transition and the load,
            # start, end and one carrier each 20 ms. Hash every carrier segment.
            save = (k < 240 or k >= stop-N or k % 4000 == 0
                    or any(-20 <= k-change < 220 for change in changes))
            latched, duties = (a, b), abc
            spans = schedule(duties)
            max_voltage_err = max(max_voltage_err, audit_schedule(duties, spans, latched))
            for lo, hi, gates, u, w in spans:
                gate = (t+lo*D, (hi-lo)*D, *gates, u, w)
                gate_digest.update(PACK_GATE(*gate))
                n_edges += 1
                min_gate_s = min(min_gate_s, gate[1])
                if save:
                    edges.append(gate)
        rho = ((3*motor.flux_linkage_wb*state.iq_a -
                motor.viscous_friction_nms*speed-load)/motor.inertia_kg_m2
               - liu.ALPHA*state.iq_a+liu.BETA*speed)
        row = (t, load, *ref, state.id_a, state.iq_a, speed, angle, speed, *memories, iq,
               pi.integral_d_v, pi.integral_q_v, cmd.vd_v, cmd.vq_v, a, b, *latched, *duties,
               e, v, rho, float(cmd.voltage_limited))
        digest.update(PACK(*row))
        if save and (not phase or k < 240 or k >= stop-N or
                     any(-20 <= k-change < 220 for change in changes)):
            samples[k] = row
        stiff += cmd.voltage_limited
        mag = math.hypot(state.id_a, state.iq_a)
        nominal += mag > 4.
        if max_current is None or mag > max_current[0]:
            max_current = mag, k, row
        if k >= event:
            if peak is None or abs(e) > peak[0]:
                peak = abs(e), k, row
            for idx in ((0, 1) if k < next_edge else (0,)):
                if abs(e) > band:
                    upper[idx], inside[idx] = (k, row), None
                elif upper[idx] is not None and inside[idx] is None:
                    inside[idx] = k, row
        duration = 0.
        for lo, hi, _, u, w in spans:
            if hi <= phase or lo >= phase+1:
                continue
            h = D*(min(hi, phase+1)-max(lo, phase))
            new = _advance_stationary(motor, state, u, w, load, h)
            flux, torque = balances(motor, state, new, complex(u, w), load, h)
            max_flux, max_torque = max(max_flux, flux), max(max_torque, torque)
            duration += h
            state = new
            substeps += 1
        require(abs(duration-D) < 1e-16, "incomplete tick")
        memories = tuple(x+D*dx for x, dx in zip(memories, rates, strict=True))
        pi = cmd.next_state
    require(max(max_flux, max_torque) < 1e-5, "integrated flux or momentum defect")
    require(all(math.isfinite(x) for x in (*memories, *state.as_array())), "bad endpoint")
    for pair in [max_current[1:], peak[1:] if peak else None, *upper, *inside]:
        if pair is not None:
            samples[pair[0]] = pair[1]
    trace = stream(COLS, [samples[i] for i in sorted(samples)], "solver_samples")
    gating = stream(GATES, edges, "solver_samples")
    if short:
        return trace, gating

    def settling(i):
        if upper[i] is None:
            return 0.
        return (inside[i][0]-event)/HZ if inside[i] else None

    return dict(
        **config, start_s=0., stop_exclusive_s=stop/HZ, ticks=stop, carrier_cycles=stop//N,
        gate_intervals=n_edges, native_substeps=substeps, min_gate_interval_s=min_gate_s,
        post_event_peak_deg=math.degrees(peak[0]), peak_time_s=peak[1]/HZ,
        peak_current_a=max_current[0], peak_current_time_s=max_current[1]/HZ,
        above_nominal_current_ticks=nominal, voltage_limited_ticks=stiff,
        settling_s=settling(0), settling_before_next_edge_s=settling(1),
        next_edge_or_stop_s=next_edge/HZ, max_carrier_voltage_error_v=max_voltage_err,
        max_normalized_flux_defect_v=max_flux, max_normalized_momentum_defect_nm=max_torque,
        full_samples_f64le_sha256=digest.hexdigest(),
        full_gates_f64le_sha256=gate_digest.hexdigest(), trace=trace, gates=gating)


def job(args):
    folder, key, config, fingerprint = args
    require(sources() == fingerprint, "code changed")
    record = simulate(config, progress=True)
    require(sources() == fingerprint, "code changed")
    for name in ("trace", "gates"):
        _csv(record[name])
    result = dict(key=key, sources=fingerprint, simulation=record)
    digest = document_hash(result)
    _write_json(folder/(key+".json"), result)
    print("complete", key, record["post_event_peak_deg"], record["settling_s"], digest, flush=True)
    return digest


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("work", type=Path)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--only", choices=KEYS, action="append")
    args = ap.parse_args()
    preflight()
    config = liu.probe()
    pin = sources()
    chosen = args.only or list(KEYS)
    require(len(set(chosen)) == len(chosen), "duplicate case")
    order = sorted(chosen, key=lambda s: config["runs"][s]["case"] <= 2)
    args.work.mkdir(parents=True, exist_ok=True)
    require(all(not (args.work/(k+".json")).exists() for k in chosen), "existing output")
    tasks = [(args.work, k, inputs(k, config["runs"][k]), pin) for k in order]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        receipts = dict(zip(order, pool.map(job, tasks), strict=True))
    print(receipts)
