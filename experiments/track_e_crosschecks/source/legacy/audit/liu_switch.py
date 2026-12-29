"""Pack or check the conditional Liu two-level histories via OEAL evidence.project."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from liu_drive import COLS, GATES, HZ, KEYS, inputs, sources
from liu_pwm import BUS, COLUMNS, D, N, preflight, require, run_mode
from repeat import get_record

from benchmarks.track_e import evidence, liu
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.model_view import _node, _param
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json

PATH = Path(__file__).resolve()


def implementation():
    return {**sources(), "packer_sha256": hashlib.sha256(PATH.read_bytes()).hexdigest()}


def reference(parent):
    primary = get_record(parent, "liu")
    require(primary["provenance"] == evidence.provenance("liu")
            and primary["settings"]["paper_switching_hz"] == HZ/N
            and sum(r["ticks"] for r in primary["runs"].values()) == 65_600_000,
            "need full pinned primary replay")
    return primary


def fields(trace):
    return dict(zip(trace["columns"], np.asarray(trace["samples"]).T, strict=True))


def carrier_checks(x, ticks, g, carrier_starts):
    # Work in fractions of a period from the first duration, so machine-size
    # pulses about saturation are not rounded away by absolute time subtraction.
    u = g["edge_alpha_v"]+1j*g["edge_beta_v"]
    q = np.column_stack([g["q"+c] for c in "abc"])
    require(np.all((q == 0) | (q == 1)), "non-binary gate")
    weights = np.exp(2j*np.pi/3*np.arange(3))
    require(np.max(abs(q@weights*(2*BUS/3)-u)) < 1e-10, "wrong line voltages")
    widths = g["duration_s"]/(N*D)
    require(np.all(widths > 0), "bad gate duration")
    i = 0
    worst = 0.
    for tick in carrier_starts:
        z = np.searchsorted(ticks, tick)
        require(ticks[z] == tick, "missing latch")
        first = i
        elapsed = 0.
        while i < len(widths):
            require(abs(g["time_s"][i]-(tick/HZ+elapsed*N*D)) < 1e-13, "bad gate clock")
            elapsed += widths[i]
            i += 1
            # A complete symmetric pattern has 1, 3, 5 or 7 intervals. Use
            # the commanded duties to count distinct switching boundaries.
            if i-first == 1:
                abc = tuple(x["duty_"+c][z] for c in "abc")
                n = len({0., 20., *(10*(1+s*d) for s in (-1, 1) for d in abc)})-1
            if i-first == n:
                break
        require(abs(elapsed-1) < 1e-12 and i-first == n, "incomplete carrier")
        seg = slice(first, i)
        lengths = widths[seg]
        level = q[seg]
        centers = np.cumsum(lengths)-lengths/2
        require(np.max(abs(lengths@level-abc)) < 1e-12, "bad duty")
        require(np.max(abs((lengths*(centers-.5))@level)) < 1e-12, "unbalanced carrier")
        # Check a center-aligned triangular comparison independently, away from
        # roundoff at coincident times. A high leg is one contiguous interval.
        dist = abs(2*centers[:, None]-1)-abc
        require(np.all((abs(dist) < 1e-12) | (level == (dist < 0))), "gate misplaced")
        target = complex(x["alpha_request_v"][z], x["beta_request_v"][z])
        worst = max(worst, abs(lengths@u[seg]-target))
    require(i == len(widths) and worst < 1e-10, "extra gates or volt-second error")
    return worst


def commands(x, config):
    motor = config["motor"]
    theta, w = x["angle_rad"], x["speed_rad_s"]
    e, v = x["ref_rad"]-theta, x["ref_rad_s"]-w
    require(np.array_equal(e, x["position_error_rad"])
            and np.array_equal(v, x["speed_error_rad_s"])
            and np.array_equal(w, x["measured_speed_rad_s"]), "signal alignment")
    # Signed roots, nominal PI, decoupling and the radial limit independently
    # reconstructed with arrays and complex rotations.
    iq = (25*np.cbrt(400**2*e)+300*np.sign(v)*np.sqrt(abs(v))+x["z_rad_s2"]
          +x["ref_rad_s2"]+.3*w-x["rho_hat_rad_s2"])/314
    i = x["id_a"]+1j*x["iq_a"]
    err = 1j*x["iq_ref_a"]-i
    integral = x["integral_d_v"]+1j*x["integral_q_v"]
    demand = integral+1000*np.pi*(.05+1.5*D)*err+2j*w*(.05*i+.314)
    dq = demand/np.maximum(1., abs(demand)*np.sqrt(3)/BUS)
    stationary = x["alpha_request_v"]+1j*x["beta_request_v"]
    rho = ((3*motor["flux_linkage_wb"]*i.imag-motor["viscous_friction_nms"]*w-x["load_nm"])
           /motor["inertia_kg_m2"]-314*i.imag+.3*w)
    maxima = {
        "current_cmd_a": float(np.max(abs(iq-x["iq_ref_a"]))),
        "stationary_v": float(np.max(abs(dq*np.exp(2j*theta)-stationary))),
        "rho_rad_s2": float(np.max(abs(rho-x["rho_rad_s2"]))),
    }
    require(max(maxima.values()) < 1e-9, "wrong controller, voltage or disturbance")
    return maxima


def inspect(sim, gates, config):
    tr = sim["trace"]
    require(all(sim[k] == v for k, v in config.items())
            and tr["columns"] == COLS and gates["columns"] == GATES, "wrong selection")
    x, g = fields(tr), fields(gates)
    ticks = np.rint(x["time_s"]*HZ).astype(int)
    case = config["case"]
    event = int(config["load_step_s"]*HZ)
    stop = (10 if case < 3 else 19)*HZ
    changes = [event] if case <= 2 else [event, 5*HZ, 10*HZ, 15*HZ]
    starts = [0, *(p-20 for p in changes)]
    require(ticks[0] == 0 and ticks[-1] == stop-1 and sim["ticks"] == stop
            and sim["carrier_cycles"] == stop//N
            and np.array_equal(x["time_s"], ticks/HZ), "wrong sample clock")
    require(np.array_equal(x["load_nm"], np.where(ticks >= event,
            3. if case < 3 else .5, 0. if case < 3 else 3.)), "load change")
    known = np.asarray([liu.reference(case, int(t)) for t in ticks])
    require(np.array_equal(known, np.column_stack([x[k] for k in
            ("ref_rad", "ref_rad_s", "ref_rad_s2")])), "wrong reference")
    require(all(x[col][0] == 0 for col in ("id_a", "iq_a", "speed_rad_s", "angle_rad",
            "integral_d_v", "integral_q_v", "speed_hat_rad_s", "rho_hat_rad_s2", "z_rad_s2")),
            "non-zero initialization")
    err = abs(x["position_error_rad"])
    post = ticks >= event
    peak = np.flatnonzero(post)[np.argmax(err[post])]
    require(ticks[peak]/HZ == sim["peak_time_s"]
            and abs(math.degrees(err[peak])-sim["post_event_peak_deg"]) < 1e-12, "bad peak")
    mag = np.hypot(x["id_a"], x["iq_a"])
    require(abs(float(max(mag))-sim["peak_current_a"]) < 1e-12, "bad current")
    for cap, label in ((stop, "settling_s"),
                       (min(stop, 15*HZ), "settling_before_next_edge_s")):
        out = ticks[post & (ticks < cap) & (err > math.radians(.1))]
        recover = int(out[-1])+1 if len(out) else event
        if recover >= cap:
            require(sim[label] is None, "unsettled")
        else:
            require(recover in ticks and (recover-event)/HZ == sim[label], "bad return witness")
    cmd = commands(x, config)
    carriers = sorted({*range(0, stop, 4000), stop-N}
                      | {t for s in starts for t in range(s, s+240, N)})
    v_err = carrier_checks(x, ticks, g, carriers)
    # Recreate every saved dense region, restarting only at that region's
    # first state. Use the earlier independent short-window driver.
    for start in starts:
        selection = (ticks >= start) & (ticks < start+240)
        require(np.array_equal(ticks[selection], np.arange(start, start+240)), "missing window")
        raw = {k: v[selection].tolist() for k, v in x.items()}
        other, states = run_mode(config, raw, "pulse")
        require(all(np.array_equal(states[k], raw[k]) for k in COLUMNS), "state recheck")
        first = np.searchsorted(g["time_s"], start/HZ)
        compare = other["gates"]["samples"]
        require(gates["samples"][first:first+len(compare)] == compare, "pulse recheck")
    return dict(max_carrier_mean_error_v=v_err, saved_carriers=len(carriers),
                exact_window_replays=len(starts), **cmd)


def make_record(primary, jobs):
    doc = evidence.execute("liu")
    doc["checks"]["gate_fixture"] = preflight()
    doc["scope"] = ("Ideal centered two-level gates, 10 kHz latching, full-history primary "
                    "sensitivity. 12 pairs of state and gate streams.")
    doc["limitations"] = [
        "Control and PI memory update every 5 us with direct speed. Eq. 8 uses measured iq. "
        "Latch the centered duties on 100 us boundaries from t=0. These are replay choices.",
        "Ideal switches and exact computed pulse edges. No bus dynamics, deadtime or losses. "
        "Very short segments near saturation can reflect binary64 roundoff.",
        "The paper does not supply timing code or raw PWM traces. See the averaged study "
        "for ambiguity in Fig. 2, the alternate period and the conflicts in Eqs. 10 and 13.",
        "Controller values and full-history digests use 5 us samples. Maxima between ticks "
        "are not tested. Direct speed and no current clipping, as in the primary replay.",
    ]
    doc["settings"].update(
        parent_averaged_sha256=document_hash(primary),
        implementation=implementation(), initial="all states and memories zero",
        integration_step_s=D, integration="OEAL _advance_stationary at every tick and gate edge",
        carrier_period_s=D*N, inverter="two-level, centered, ideal, duty latched every 20 ticks",
        metrics="Post-load absolute peak and first permanent return into ±0.1 deg, full "
                "horizon and before 15 s for tests 3/4. All reported times relative to the load.",
        trace="20 ms grid, 240 samples at start and at every change [-20,+220), final carrier, "
              "peak current, peak position error and settling witnesses.",
        gates="All edges in each retained carrier, one whole carrier at each 20 ms grid point, "
              "at startup, around events and at the end. No edges for isolated extra witnesses.",
        epoch="Read states and memories at tick start. Latched duty and average voltage refer "
              "to the whole current carrier. Gates apply only for the given duration.",
        sample_digest="Separate SHA-256 of all sample and gate rows, little-endian binary64, "
                      "as listed by each stream's columns. Recompute to audit omitted rows.",
    )
    doc["nodes"][-1] = _node("hold", None, "Centered duty latch", "oeal.foc.average_svpwm",
                             "100 us latch", [_param("Vdc", BUS, "V")], [])
    doc["nodes"].append(_node("inverter", None, "Two-level gates", "oeal.transforms.clarke",
                              "ideal switches, duration-tagged segments", [], []))
    owners = {k: v for k, v in liu.OWNERS.items() if k in COLS}
    owners.update({k: "hold" for k in COLS if k not in owners})
    owners["measured_speed_rad_s"] = "motor"
    gate_owners = {k: ("schedule" if k == "time_s" else "inverter") for k in GATES}
    doc.update(owners={**owners, **gate_owners}, targets={}, runs={})
    for key in KEYS:
        key_data = read_json(jobs/(key+".json"))
        require(key_data["sources"] == sources() and key_data["key"] == key, "wrong job")
        result = key_data["simulation"]
        gate_trace = result.pop("gates")
        edges = liu._targets(result["controller"], False)
        del edges["alpha_v"], edges["beta_v"]
        edges["measured_speed_rad_s"] = edges.pop("speed_rad_s")
        edges.update({f"duty_{c}": ["inverter"] for c in "abc"})
        doc["runs"][key] = dict(result, owners=owners, targets=edges)
        doc["runs"][key+"_gates"] = dict(
            trace=gate_trace, primary=key, owners=gate_owners,
            targets={"edge_alpha_v": ["motor"], "edge_beta_v": ["motor"]},
        )
    doc["settings_sha256"] = document_hash(doc["settings"])
    doc["raw_sha256"] = document_hash({k: r["trace"] for k, r in doc["runs"].items()})
    return doc


def validate(primary, doc):
    require(doc["settings"]["parent_averaged_sha256"] == document_hash(primary)
            and doc["settings"]["implementation"] == implementation(), "upstream pin or code")
    runs = doc["runs"]
    require(set(runs) == {*KEYS, *(k+"_gates" for k in KEYS)}, "missing or extra streams")
    checks = {k: inspect(runs[k], runs[k+"_gates"]["trace"], inputs(k, primary["runs"][k]))
              for k in KEYS}
    ticks = sum(runs[k]["ticks"] for k in KEYS)
    require(ticks == 34_800_000, "wrong switched tick count")
    return dict(ledger_object_sha256=document_hash(doc), ticks=ticks, cases=checks,
                gate_intervals=sum(runs[k]["gate_intervals"] for k in KEYS),
                rk4_substeps=sum(runs[k]["native_substeps"] for k in KEYS),
                carrier_cycles=ticks//N, sha256=doc["raw_sha256"],
                scope="Checks cover retained windows, traces and metrics witnesses. "
                      "Rerun liu_drive.py for the full binary64 hashes.")


def pack(primary, folder, jobs):
    doc = make_record(primary, jobs)
    receipt = validate(primary, doc)
    folder.mkdir(parents=True, exist_ok=False)
    (folder/"ledger").mkdir()
    record_ledger_object(folder/"ledger", doc)
    index = {liu.DOI: evidence.project(folder, doc)}
    _write_json(folder/"results.json", index)
    digest = hashlib.sha256((folder/"results.json").read_bytes()).hexdigest()
    _write_json(folder/"manifest.json", dict(bindings=["liu"], base=evidence.BASE,
                                            index_sha256=digest))
    return receipt


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("parent", type=Path)
    ap.add_argument("folder", type=Path)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--pack", type=Path)
    group.add_argument("--verify", action="store_true")
    opts = ap.parse_args()
    ancestor = reference(opts.parent)
    if opts.pack:
        checked = pack(ancestor, opts.folder, opts.pack)
    else:
        evidence.verify_bundle(opts.folder)
        checked = validate(ancestor, get_record(opts.folder, "liu"))
    print(json.dumps(checked, indent=2, sort_keys=True, allow_nan=False))
