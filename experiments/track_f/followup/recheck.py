"""Read the exported native streams back. Independent references use no learned coefficients."""

from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from experiments.track_f.audit import ROOT, bound_inputs, numeric_csv
from oeal.foc_io import COLUMNS, run_foc
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json
from oeal.refined_thermal import AMBIENT_LINKS, CAPACITIES, LINKS, NAMES, ThermalNetwork
from oeal.studies import run_study

ACTIVE = [0, 1, 3, 4]
BOUNDARIES = [2, 5]
HERE = Path(__file__).resolve().parent


def columns(path):
    names, samples = numeric_csv(path)
    return dict(zip(names, samples.T, strict=True))


def close(a, b, name, tolerance=0.):
    a, b = np.asarray(a), np.asarray(b)
    if a.shape != b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError(f"{name} dimensions or finite domain")
    peak = float(np.max(np.abs(a-b)))
    if peak > tolerance:
        raise ValueError(f"{name} differs, peak {peak}")
    return peak


def _states(raw, prefix, nodes=ACTIVE):
    return np.column_stack([raw[prefix+"_"+NAMES[i]+"_c"] for i in nodes])


def _flow(t, power, h, *, cut=False):
    """Signed SI heat rates. Only returned active ports are integrated below."""
    q = np.array(power, dtype=float)
    for i, j, r in LINKS:
        if cut and (i, j) == (3, 4):
            continue
        flux = (t[j]-t[i])/r
        q[i] += flux
        q[j] -= flux
    return t[ACTIVE]+h*q[ACTIVE]/CAPACITIES[ACTIVE]


def thermal(out, raw, report):
    # One ZOH advance per interval vs five shorter advances. Supply boundaries from
    # this independent history, never from the recording undergoing validation.
    case = bound_inputs("thermal")[2]["native_component"]
    h, n = .5, 200
    power, ambient = case["powers_w"], case["ambient_c"]
    system = ThermalNetwork(h, ambient)
    system.temperatures = np.array(case["initial_c"], dtype=float)
    t = np.vstack([system.temperatures.copy(), *[system.advance(power) for _ in range(n)]])
    close(raw["ambient_c"], np.full(n, ambient), "thermal ambient")
    close(np.column_stack([raw[f"power_{key}_w"] for key in NAMES]),
          np.tile(power, (n, 1)), "thermal port power")
    close(raw["next_time_s"], h*np.arange(1, n+1), "thermal right clock")
    close(raw["input_row"], np.arange(1, n+1), "thermal raw input")
    close(raw["target_row"], np.arange(2, n+2), "thermal raw target")
    zoh = max(close(_states(raw, p, range(6)), q, "thermal boundary and state", 1e-9)
              for p, q in (("native", t[:-1]), ("native_next", t[1:])))
    epochs = []
    for i, seed in enumerate([1, 2, 1, 0]):
        offset = int(i != 0)
        for k in range(1, n+2-offset):
            epochs.append([i, int(i >= 2), seed, offset, k, k+offset])
    header, actual = numeric_csv(out/"epochs.csv")
    if header != ["mode", "train_only", "seed_target_row", "post", "input_row", "target_row"]:
        raise ValueError("thermal epoch columns")
    close(actual, epochs, "thermal epoch pairs")
    errors = {}
    for mode, seed in [("measured_post", t[0]), ("matlab_post", t[1]),
                       ("blind_post", np.full(6, ambient, dtype=float))]:
        state, values = seed.copy(), []
        for current in t[:-1]:
            state[BOUNDARIES] = current[BOUNDARIES]
            state[ACTIVE] = _flow(state, power, h)
            values.append(state[ACTIVE].copy())
        errors[mode] = close(_states(raw, mode), values, mode, 1e-9)
    measured = _states(raw, "measured_post")
    close(_states(raw, "torch_pre"), np.vstack([t[0, ACTIVE], measured[:-1]]),
          "thermal pre-alignment", 1e-10)
    close(_states(raw, "torch_next_pre"), measured, "thermal next alignment", 1e-10)
    changes = [float(np.max(abs(_states(raw, mode)-measured)))
               for mode in ("matlab_post", "blind_post")]
    for col, mode in (("seed_effect_k", "matlab_post"), ("blind_effect_k", "blind_post"),
                      ("shift_error_k", "torch_next_pre")):
        close(raw[col], np.max(abs(_states(raw, mode)-measured), axis=1), col)
    scalers = columns(out/"scalers.csv")
    # Rebuild the entire training profile independently with single 500 ms holds.
    # A positive ratio alone would also be consistent with leaked or invented maxima.
    from_ambient = ThermalNetwork(h, ambient)
    train = np.vstack([np.full(6, ambient), *[from_ambient.advance(power) for _ in range(n)]])
    close(scalers["node"], [j for j, _ in AMBIENT_LINKS], "scaler ports")
    for col, hist in (("all_max_w", np.vstack([t, train])), ("train_max_w", train)):
        peak = [np.max(np.abs(hist[:, i]-ambient))/r for i, r in AMBIENT_LINKS]
        close(scalers[col], peak, col, 1e-9)
    close(scalers["all_over_train"], scalers["all_max_w"]/scalers["train_max_w"], "scaler")
    if (min(changes) <= 1 or not np.all(scalers["all_over_train"] > 1)
            or report["metrics"]["native_intervals"] != n):
        raise ValueError("thermal initialization or scaler control lost")
    return {"epoch_pairs": len(epochs), "native_zoh_max_k": zoh, "signed_port_max_k": errors,
            "shifted_and_blind_peak_k": changes,
            "scaler_ratios": scalers["all_over_train"].tolist()}


def sheng(out, raw, report):
    cfg = read_json(HERE/"sheng/input.json")["native"]
    source = ROOT/cfg["fixture"]
    if source != ROOT/"examples/studies/native_joint_v1.json":
        raise ValueError("unexpected native drive")
    study = run_study(read_json(source))
    control = columns(out/"native_control.csv")
    expected = study["streams"]["control"]
    csv = np.column_stack([control[name] for name in expected["columns"]])
    close(csv, expected["samples"], "re-executed OEAL joint")
    if (document_hash({"control": expected | {"samples": csv.tolist()}}) !=
            report["native_raw_sha256"] or
            study["experiment_sha256"] != report["native_experiment_sha256"]):
        raise ValueError("native study receipt")
    ref = ThermalNetwork(.0025, study["context"]["thermal"]["ambient_c"])
    values = {"native": [], "eq4": [], "cut": []}
    states = {p: ref.temperatures.astype(float) for p in ("eq4", "cut")}
    totals = np.zeros(2)
    for k in range(8):
        start = 50*k
        block = slice(start, start+51)
        times = control["time_s"][block]
        close([raw["time_s"][k], raw["next_time_s"][k]], times[[0, -1]], "thermal window")
        close([raw["start_tick"][k], raw["end_tick"][k]], [start, start+50], "thermal ticks")
        close([raw["case_start_c"][k], raw["sink_start_c"][k]], ref.temperatures[BOUNDARIES],
              "sampled boundary", 1e-10)
        powers = np.column_stack([control[c][block] for c in ("copper_w", "board_loss_w")])
        integrated = np.diff(times)@((powers[:-1]+powers[1:])/2)
        close([raw["copper_j"][k], raw["device_j"][k]], integrated, "sampled energy", 1e-13)
        totals += integrated
        heat = np.zeros(6)
        heat[[0, 3]] = integrated/(times[-1]-times[0])
        close(heat[[0, 3]], [raw["copper_w"][k], raw["device_w"][k]], "window watts", 1e-10)
        close([raw["descriptor_copper_w"][k], raw["descriptor_device_w"][k]], heat[[0, 3]],
              "channel means", 1e-10)
        gap = np.max(abs(states["eq4"]-states["cut"]))
        close(raw["descriptor_state_gap_k"][k], gap, "prior descriptor state", 1e-10)
        g = next(1/r for i, j, r in LINKS if (i, j) == (3, 4))
        flow = g*(ref.temperatures[3]-ref.temperatures[4])
        close([raw["junction_to_board_w"][k], raw["cut_local_junction_delta_w"][k],
               raw["cut_local_board_delta_w"][k]], [flow, flow, -flow], "cut heat flow", 1e-9)
        for name, state in states.items():
            state[BOUNDARIES] = ref.temperatures[BOUNDARIES]
            state[ACTIVE] = _flow(state, heat, .0025, cut=name == "cut")
            values[name].append(state[ACTIVE].copy())
        values["native"].append(ref.advance(heat))
    errors = {k: close(_states(raw, k, range(6) if k == "native" else ACTIVE),
                       v, "Sheng "+k, 1e-10) for k, v in values.items()}
    change = np.array(values["cut"][-1])-values["eq4"][-1]
    if change[2] <= 0 or change[3] >= 0:
        raise ValueError("thermal cut direction")
    return {"control_fields_matched": int(csv.size), "signed_port_max_k": errors,
            "sampled_copper_and_device_j": totals.tolist(),
            "junction_board_cut_change_k": change[2:].tolist()}


def yan(out, raw, report):
    configs = read_json(out/"native_configs.json")
    if set(configs) != {str(i) for i in range(1, 19)}:
        raise ValueError("FOC configuration coverage")
    cases = columns(out/"native_cases.csv")
    fields, counts, final, peak = 0, [], [], 0.
    with TemporaryDirectory() as directory:
        for i in range(1, 19):
            cfg = configs[str(i)]
            path = Path(directory)/f"{i}.json"
            _write_json(path, cfg)
            trace, summary = run_foc(path, Path(directory)/str(i))
            header, ref = numeric_csv(trace)
            if header != COLUMNS or read_json(summary)["evidence_level"] != "model_simulated":
                raise ValueError("native FOC receipt")
            sel = raw["case_id"] == i
            block = np.column_stack([raw[c][sel] for c in COLUMNS])
            close(block, ref, "independent FOC file interface")
            fields += int(block.size)
            # Terminal command data are repeats. Integrate flags over intervals only.
            counts.append(int(np.sum(raw["voltage_limited"][sel][:-1])))
            end = ref[-1, 1:3]-ref[-1, 10:12]
            final.append(float(np.linalg.norm(end)))
            motor = cfg["model"]
            d, q = ref[:, 1], ref[:, 2]
            torque = 1.5*motor["pole_pairs"]*q*(motor["flux_linkage_wb"]+
                d*(motor["d_inductance_h"]-motor["q_inductance_h"]))
            peak = max(peak, close(raw["torque_nm"][sel], torque, "frozen torque", 1e-10))
    close(counts, cases["saturated_ticks"], "FOC limitation intervals")
    close(final, cases["final_error_a"], "FOC vector error", 1e-10)
    if (report["metrics"]["native_cases"] != len(counts)
            or not counts[0] > counts[3] or counts[6] != 0):
        raise ValueError("FOC sensitivity lost")
    return {"native_foc_fields_matched": fields, "limited_ticks_by_case": counts,
            "final_error_a_by_case": final, "max_frozen_torque_error_nm": peak}


def verify(key, out, report):
    group, cases, count, step = {
        "wrobel": ("test", 3, 2000, .0005), "yan": ("case_id", 18, 201, .0001),
        "thermal": (None, 1, 200, .5), "sheng": (None, 1, 8, .0025),
    }[key]
    raw = columns(out/report["native_trace"])
    close(raw["time_s"], np.tile(np.arange(count)*step, cases), "native timebase", 1e-14)
    if group:
        close(raw[group], np.repeat(np.arange(1, cases+1), count), "native case order")
        close(raw["tick"], np.tile(np.arange(count), cases), "native ticks")
    if key == "wrobel":
        from experiments.track_f.followup.wrobel.independent import verify as independent

        return independent(out)
    return {"yan": yan, "thermal": thermal, "sheng": sheng}[key](out, raw, report)
