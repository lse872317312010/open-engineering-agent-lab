"""Wróbel et al. observer bank, matched-error replay and native mechanical probes."""

import csv
import hashlib
import math
from dataclasses import dataclass
from itertools import product
from pathlib import Path

import numpy as np

from experiments.track_f.wrobel.bounds import certificate
from experiments.track_f.wrobel.reference import ackermann, impulse_states, mechanical
from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.multiphysics import JointParameters, joint_rhs, joint_terms, rk4
from oeal.paper_pipeline import _write_json, generate_algorithm, run_generated
from oeal.paper_source import ingest_source, read_json

DOI = "10.3390/en18236113"
HERE = Path(__file__).parent
FIELDS = ("w1", "w2", "ms", "ml")


def as_state(values):
    return dict(zip(FIELDS, map(float, values), strict=True))


def vector(state):
    return np.array([state[k] for k in FIELDS])


def specification(source, stand, case, h, *, error=False):
    """Use OEAL's anchored scalar compiler. Errors have a load jump, observers do not."""
    page = source["pages"][0]["text"]
    equations = []

    def equation(name, expr, line, unit="1"):
        start = page.index(line)
        end = page.index("\n", start)
        sha = hashlib.sha256(page[start:end].encode()).hexdigest()
        equations.append(dict(name=name, expr=expr, unit=unit,
                              anchor=dict(page=1, start=start, end=end, sha256=sha)))

    equation("q1", "4*a*p*T1", "Eq. (15)")
    equation("q2", "T1/T2+1-T1*Tc*(4*a**2+2)*p**2", "Eq. (16)")
    equation("q3", "4*a*p*T1*(Tc*T2*p**2-1)", "Eq. (17)")
    equation("q4", "-T1*T2*Tc*p**4", "Eq. (18)", "1/s")
    equation("innovation", "-w1" if error else "wm-w1",
             "Use innovation" if error else "Eq. (11a)")
    drive, jump = ("", "+jump") if error else ("me", "")
    role = "Error" if error else "Observer"
    equation("w1n", f"w1+period_s*({drive}-ms+q1*innovation)/T1", role+" drive")
    equation("w2n", "w2+period_s*(ms-ml+q3*innovation)/T2", role+" load speed")
    equation("msn", "ms+period_s*(w1-w2+q2*innovation)/Tc", role+" shaft")
    equation("mln", "ml+period_s*q4*innovation"+jump, role+" load torque")
    params = {"period_s": (h, "s"), "a": (case["a"], "1"), "p": (case["p_per_s"], "1/s")}
    for key in ("T1", "T2", "Tc"):
        params[key] = (stand[key.lower()+"_s"], "s")
    m = case["bank_initial_pairs_pu"][case["classic_index"]]
    initial = np.array([0, 0, m, m])
    if error:
        initial = case["initial_pu"] - initial
    mode = "error" if error else "observer"
    return {
        "schema": "oeal.algorithm-spec/1", "id": f"wrobel-{mode}-{case['p_per_s']}",
        "source_sha256": source["source_sha256"], "period_s": h,
        "assumptions": [
            "All speeds and torques per unit, fixed stand time constants, common forward Euler.",
            ("True minus estimate. Matched model and input, no noise, jump at right boundary."
             if error else "Motor speed sampled at k. No measured or injected load torque."),
        ],
        "inputs": {"jump": "1"} if error else {"me": "1", "wm": "1"},
        "parameters": {k: dict(value=v, unit=u) for k, (v, u) in params.items()},
        "states": {k: dict(initial=v, unit="1") for k, v in as_state(initial).items()},
        "equations": equations,
        "outputs": {k+"_next": k+"n" for k in FIELDS},
        "updates": {k: k+"n" for k in FIELDS},
    }


def fuse(states, costs, power):
    """Eqs. 19–22 given actual positive Eq. 20 denominators. No invented zero guard."""
    x, d = np.asarray(states, dtype=float), np.asarray(costs, dtype=float)
    if (x.shape != (3, 4) or d.shape != (3,) or not np.isfinite(x).all()
            or not np.isfinite(d).all() or np.any(d <= 0)
            or type(power) not in (int, float) or not math.isfinite(power) or power <= 0):
        raise ValueError("three states, three positive costs and positive power required")
    log_d = np.log(d)
    weights = np.exp(-power*(log_d-log_d.min()))
    alpha = weights/weights.sum()
    return alpha, alpha @ x


@dataclass(frozen=True)
class Rotor:
    """Only the two mechanical fields actually consumed by joint_rhs."""

    inertia_kg_m2: float
    viscous_friction_nms: float = 0.0


class Mechanics:
    """SI adapter for the nondissipative, direct shaft specialization of P6."""

    def __init__(self, stand):
        self.speed = stand["speed_rpm"] * math.tau / 60
        self.rotor = Rotor(stand["j_kg_m2"])
        self.torque = self.rotor.inertia_kg_m2 * self.speed / stand["t1_s"]
        self.joint = JointParameters(
            ratio=1, load_inertia_kg_m2=stand["t2_s"]*self.torque/self.speed,
            stiffness_nm_per_rad=self.torque/(self.speed*stand["tc_s"]),
            damping_nms=0, transmission_error_rad=0, motor_coulomb_nm=0,
            load_viscous_nms=0, load_coulomb_nm=0,
        )

    def to_si(self, state):
        w1, w2, ms, _ = state
        twist = ms*self.torque/self.joint.stiffness_nm_per_rad
        return np.array([twist, self.speed*w1, 0, self.speed*w2])

    def from_si(self, si, load):
        torque = joint_terms(si, self.joint)[3]
        return np.array([si[1]/self.speed, si[3]/self.speed, torque/self.torque, load])

    def rate(self, si, me, ml):
        rhs = joint_rhs(si, self.rotor, self.joint, me*self.torque, ml*self.torque)
        return self.from_si(rhs, 0)[:3]  # joint_terms is linear for this specialization

    def advance(self, si, me, ml, duration):
        def rhs(_time, x):
            return joint_rhs(x, self.rotor, self.joint, me*self.torque, ml*self.torque)

        return rk4(rhs, 0, si, duration)


def _csv(path, columns, rows):
    with path.open("x", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        writer.writerows(rows)


def _native(output, stand, case, h, probe, spec, source, plant, prefix):
    """Feed OEAL joint measurements to a generated observer, separately from Fig. 4."""
    initial = case["initial_pu"]
    si = plant.to_si(initial)
    fine = si.copy()
    ml, me = initial[-1], probe["drive_pu"]
    ticks = probe["native_ticks"]
    matrix, gain, closed = ackermann(stand, case)
    samples, rows = [], []
    peak = dict(rate=0., analytic=0., half_step=0., observer=0.)
    for k in range(ticks+1):
        pu = plant.from_si(si, ml)
        exact = mechanical(stand, initial, me, k*h)
        fine_pu = plant.from_si(fine, ml)
        rows.append([k, k*h, *si, *pu, *exact, *fine_pu])
        peak["analytic"] = max(peak["analytic"], max(abs(pu-exact)))
        peak["half_step"] = max(peak["half_step"], max(abs(fine_pu-exact)))
        if k == ticks:
            break
        ref = matrix[:3] @ pu + [me/stand["t1_s"], 0, 0]
        peak["rate"] = max(peak["rate"], max(abs(plant.rate(si, me, ml)-ref)))
        samples.append(dict(wm=float(pu[0]), me=me))
        si = plant.advance(si, me, ml, h)
        for _ in range(2):
            fine = plant.advance(fine, me, ml, h/2)
    columns = ["tick", "time_s", "theta1_rad", "omega1_rad_s", "theta2_rad", "omega2_rad_s"]
    columns += [f"{p}_{s}_pu" for p in ("oeal", "analytic", "half_step") for s in FIELDS]
    _csv(output/f"{prefix}_plant.csv", columns, rows)
    # Independent production replay via paper_pipeline including raw old/new states.
    document = generate_algorithm(spec, source)
    sequence = {"inputs": samples}
    names, values, receipt = run_generated(document, source, sequence)
    path = output/f"{prefix}_observer.csv"
    _csv(path, names, values)
    receipt["trace_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    for label, obj in (("model", document), ("inputs", sequence), ("receipt", receipt)):
        _write_json(output/f"{prefix}_{label}.json", obj)
    state = np.array([spec["states"][key]["initial"] for key in FIELDS])
    for sample, row in zip(samples, values, strict=True):
        state = state + h*(closed @ state + gain*sample["wm"] + [me/stand["t1_s"], 0, 0, 0])
        for group, suffix in (("state_after", ""), ("output", "_next")):
            observed = [row[names.index(f"{group}.{s}{suffix}")] for s in FIELDS]
            peak["observer"] = max(peak["observer"], max(abs(state-observed)))
    return peak


def _forecast(output, stand, case, h, probe, plant):
    """Check feasible move probes against (1), no controller or assumed cost weights."""
    rows, peak = [], 0.
    for test, (limit, shaft) in enumerate(case["torque_bounds_tests_1_to_3_pu"], start=1):
        moves = [limit*x for x in probe["forecast_moves_in_limit_fractions"]]
        for pair in product(moves, repeat=case["Nc"]):
            state = case["initial_pu"]
            si = plant.to_si(state)
            for k in range(case["N"]+1):
                pu = plant.from_si(si, state[-1])
                peak = max(peak, max(abs(pu-state)))
                valid = max(abs(pu[:2])) <= case["speed_bound_pu"] and abs(pu[2]) <= shaft
                rows.append([test, *pair, k, k*h, *pu, *state, int(valid)])
                if k < case["N"]:
                    me = pair[min(k, len(pair)-1)]
                    si = plant.advance(si, me, state[-1], h)
                    state = mechanical(stand, state, me, h)
    columns = ["test", "move0_pu", "move1_pu", "k", "time_s"]
    columns += [f"{p}_{s}_pu" for p in ("oeal", "analytic") for s in FIELDS]
    _csv(output/"forecast.csv", [*columns, "within_limits"], rows)
    return float(peak)


def _graphical(single, h, graph):
    """Post-hoc pixel diagnostic on only the visible green edge of Fig. 5."""
    data = single[:round(graph["window_s"]/h)]
    extents = np.stack([data.max(axis=0), data.min(axis=0)], axis=1)
    frame = np.array(graph["frames_left_right_top_bottom_px"])
    top, bottom = frame[:, 2:3], frame[:, 3:4]
    half = np.array(graph["symmetric_limits_pu"])[:, None]
    pixels = (bottom+top)/2 - extents*(bottom-top)/(2*half)
    return {
        "scope": "Post-hoc 0–60 ms. Visible green edges, no acceptance threshold.",
        "estimated_top_bottom_px": graph["green_top_bottom_px"],
        "replay_top_bottom_px": pixels.tolist(),
        "max_edge_distance_px": float(np.max(abs(pixels-graph["green_top_bottom_px"]))),
    }


def _errors(output, stand, case, h, probe, source, prefix):
    spec = specification(source, stand, case, h, error=True)
    model = compile_model(spec, source)
    _write_json(output/f"{prefix}_error_model.json", generate_algorithm(spec, source))
    y = case["initial_pu"]
    initial = np.array([y-np.array([0, 0, m, m]) for m in case["bank_initial_pairs_pu"]])
    states = [as_state(row) for row in initial]
    count, boundary, jump = probe["native_ticks"], None, 0.
    if "fig4_reading" in case:
        pattern = case["fig4_reading"]
        count, boundary = round(pattern["duration_s"]/h), round(pattern["jump_s"]/h)
        jump = pattern["post_load_pu"] - y[-1]
    matrix, gain, closed = ackermann(stand, case)
    reference = impulse_states(closed, h, initial, count, boundary, jump)
    signals = model.step({"jump": 0})["signals"]
    scales = [stand["t1_s"], stand["t2_s"], stand["tc_s"], 1.]
    actual_gain = np.array([signals[q] for q in ("q1", "q3", "q2", "q4")])/scales
    wrong = matrix.copy()
    wrong[:, 0] -= actual_gain[[0, 2, 1, 3]]
    report = {
        "gain_per_s": actual_gain.tolist(), "dual_ackermann_per_s": gain.tolist(),
        "gain_error_per_s": float(max(abs(actual_gain-gain))),
        "spectral_radius": float(max(abs(np.linalg.eigvals(np.eye(4)+h*closed)))),
        "swapped_radius": float(max(abs(np.linalg.eigvals(np.eye(4)+h*wrong)))),
    }
    costs, fusion_rows, rows = np.zeros(3), [], []
    peak, fusion_peak = 0., 0.
    for k in range(count+1):
        errors = np.stack([vector(s) for s in states])
        peak = max(peak, float(np.max(abs(errors-reference[k]))))
        if k == count:
            break
        load = y[-1] + (jump if boundary is not None and k >= boundary else 0)
        rows.append([k, k*h, load, *errors.flat, *reference[k].flat])
        # Left rectangles over earlier intervals. Eq. 21 makes error combination linear.
        if np.all(costs > 0):
            alpha, value = fuse(errors, costs, probe["fusion_power"])
            direct = (errors/costs[:, None]).sum(axis=0)/(1/costs).sum()
            fusion_peak = max(fusion_peak, abs(alpha.sum()-1), max(abs(value-direct)))
            fusion_rows.append([k, k*h, *costs, *alpha, *value])
        costs += h*abs(errors[:, 0])
        sample = {"jump": jump if k+1 == boundary else 0}
        states = [model.step(sample, s)["state"] for s in states]
    cols = ["tick", "time_s", "load_pu"]
    cols += [f"{ref}{name}_{s}_pu" for ref in ("", "oracle_")
             for name in ("bank1", "single", "bank3") for s in FIELDS]
    _csv(output/("trace.csv" if prefix == "test1" else "stand_errors.csv"), cols, rows)
    _csv(output/f"{prefix}_synthetic_fusion.csv",
         ["tick", "time_s", "d1_s", "d2_s", "d3_s", "a1", "a2", "a3",
          *(f"error_{s}_pu" for s in FIELDS)], fusion_rows)
    report.update(error_max_pu=peak, fusion_error=float(fusion_peak),
                  fusion_samples=len(fusion_rows),
                  fusion_skipped_zero_cost_ticks=count-len(fusion_rows))
    if "fig4_reading" in case:
        single = np.asarray(rows)[:, 7:11]
        mae = np.abs(single).mean(axis=0)
        delta = mae - case["table2_single_mae_pu"]
        report["source_comparison"] = {
            "fig5": _graphical(single, h, case["fig5_green_initial"]),
            "state_order": list(FIELDS), "single_mae_pu": mae.tolist(),
            "table2_pu": case["table2_single_mae_pu"], "difference_pu": delta.tolist(),
            "inside_printed_intervals": (abs(delta) <= case["table2_single_half_ulp_pu"]).tolist(),
            "single_min_pu": single.min(axis=0).tolist(),
            "single_max_pu": single.max(axis=0).tolist(),
            "scope": "Conditional noiseless error replay. No Table 2 two-layer scores inferred.",
        }
    return report, {col: {"time_s": "s", "tick": "1"}.get(col, "p.u.") for col in cols}


def run(inputs, output):
    if document_hash(inputs) != document_hash(read_json(HERE/"input.json")):
        raise ValueError("outside fixed observer profile")
    source = ingest_source(HERE/"source.md", citation=DOI, source_kind="transcription")
    stand, h, probe = inputs["stand"], inputs["period_s"], inputs["synthetic_component_only"]
    plant = Mechanics(stand)
    cases, metrics, checks = {}, {}, {}
    for name in ("test1", "stand_simulation"):
        case = inputs[name]
        report, units = _errors(output, stand, case, h, probe, source, name)
        spec = specification(source, stand, case, h)
        native = _native(output, stand, case, h, probe, spec, source, plant, name)
        cases[name] = report
        metrics.update({f"{name}_peak_{k}": float(v) for k, v in native.items()})
        metrics[f"{name}_peak_error_recurrence_pu"] = report["error_max_pu"]
        checks.update({
            f"{name}_poles_and_swap": report["spectral_radius"] < 1 < report["swapped_radius"],
            f"{name}_dual_ackermann": report["gain_error_per_s"] <= 1e-9,
            f"{name}_generated_steps": max(report["error_max_pu"], native["observer"]) <= 1e-10,
            f"{name}_fusion_port": report["fusion_samples"] > 0 and report["fusion_error"] <= 1e-12,
            f"{name}_joint_rhs": native["rate"] <= 1e-11,
            f"{name}_rk4": native["half_step"] <= native["analytic"] <= 1e-7,
        })
    metrics["forecast_peak_pu"] = _forecast(output, stand, inputs["test1"], h, probe, plant)
    checks["forecasts"] = metrics["forecast_peak_pu"] <= 1e-8
    sampled = np.loadtxt(output/"trace.csv", delimiter=",", skiprows=1, usecols=(6, 10, 14))
    bounds = certificate(inputs, output, sampled)
    cases["test1"]["source_comparison"]["convex_ml_bounds"] = bounds
    checks["exact_bounds_vs_generated_bank"] = bounds["floating_bank_max_violation_pu"] <= 1e-10
    return {
        "scope": "Generated first-layer observers and conditional matched-error dynamics. "
                 "Native mechanics and illustrative fusion/forecast probes only.",
        "time_semantics": "trace.csv has 2000 old-state error samples, true minus estimate. "
                          "500 us, [0,1) s, load jump before sample 1000. No drive waveform. "
                          "Separate native RK4 free-response probes end at 0.1 s.",
        "missing": [
            "Confirmation of Fig. 4 constants, raw load transition, sampling and noise.",
            "Eq. 20 parameters, forgetting window and zero handling.",
            "Exact Q, R, prediction discretization, explicit region data and drive commands.",
        ],
        "checks": {k: bool(v) for k, v in checks.items()}, "metrics": metrics, "units": units,
        "source_comparison": cases["test1"].pop("source_comparison"),
        "diagnostics": cases,
        "derived": {"speed_rad_s": plant.speed, "torque_nm": plant.torque,
                    "stiffness_nm_per_rad": plant.joint.stiffness_nm_per_rad},
    }
