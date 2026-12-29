"""Read-only projection of the primary numeric stream, using OEAL's view vocabulary."""

from oeal.agent_tools import record_ledger_object
from oeal.model_view import _node, _param, _signal

# Label, implementation, mathematical role, local transcription section.
BLOCKS = {
    "wrobel": [
        ("bank", "Observer errors", "model.py:_errors",
         "e[k+1] = (I + h (A − K C)) e[k] + [0,0,0,ΔmL]ᵀ", "State and clock"),
        ("oracle", "Matrix reference", "reference.py:impulse_states",
         "Dual Ackermann gain and powers applied to initial and load impulses",
         "Checks fixed before implementation"),
        ("plant", "Separate free response", "src/oeal/multiphysics.py:joint_rhs,rk4",
         "Direct, undamped shaft. Sends measured w1 to the separate observer replay.",
         "Two layers and prediction boundary"),
    ],
    "yan": [
        ("law", "Current command", "model.py:current_pair",
         "id² + iq² = Is², A(iq) id² + B(iq) id + C(iq) = 0",
         "Static model and independent tests"),
        ("plant", "Static torque", "src/oeal/models/pmsm.py:electromagnetic_torque",
         "Te = 1.5 p iq (ψ + (Ld − Lq) id)", "Identification anchors"),
        ("oracle", "Independent checks", "model.py:_sweep",
         "Eq. (17) over the motoring half circle and Eq. (21) branch",
         "Static model and independent tests"),
    ],
    "thermal": [
        ("native", "Native held-power network", "src/oeal/refined_thermal.py:ThermalNetwork",
         "Six states, five 0.1 s steps per cell interval", "Separate inputs and limits"),
        ("cell", "Four thermal states", "model.py:step",
         "x′ = x + 0.5 × 10^θ (π + Σ γ ΔT)", "Primary sources and binding"),
        ("oracle", "Detuning and balances", "model.py:_native_trace",
         "δ[k+1] = (I + 0.5 A)^(k+1) δ[0] for frozen coefficients",
         "Additional predeclared check of initial-state sensitivity"),
    ],
    "sheng": [
        ("native", "Native held-power network", "src/oeal/refined_thermal.py:ThermalNetwork",
         "Six states and piecewise constant heat powers",
         "Independent inputs and checks fixed before implementation"),
        ("cell", "Local and recurrent Eq. (4)", "model.py:eq4",
         "T′ = T + Ts κ (π + Σ γ ΔT). Local restarts and free rollout are separate.",
         "Contract from the paper"),
        ("oracle", "Heat residuals", "model.py:_native_trace",
         "C ΔT/Ts minus net input", "Independent inputs and checks fixed before implementation"),
    ],
}
EDGES = {
    "wrobel": [("input", "bank", "load_pu"), ("input", "oracle", "load_pu")],
    "yan": [("input", "law", "phase_peak_a"), ("law", "plant", "id_a"),
            ("law", "plant", "iq_a"), ("input", "oracle", "phase_peak_a")],
    "thermal": [("native", "cell", "native_case_c"), ("native", "cell", "native_sink_c")],
    "sheng": [("native", "cell", "case_c"), ("native", "cell", "sink_c")],
}


def _owner(key, col):
    if key == "wrobel":
        if col in {"tick", "time_s", "load_pu"}:
            return "input"
        return "oracle" if col.startswith("oracle_") else "bank"
    if key == "yan":
        if col in {"motor", "scheme", "phase_peak_a"}:
            return "input"
        if col in {"id_a", "iq_a", "within_fit_overlap"}:
            return "law"
        if col in {"ld_h", "lq_h", "flux_wb", "torque_nm", "scheme_torque_nm"}:
            return "plant"
        return "oracle"
    if col in {"time_s", "next_time_s", "t_s", "end_s"} or col.endswith("_power_w"):
        return "input"
    if key == "thermal":
        if col.startswith(("cell_", "ambient_start_")):
            return "cell"
        return "native" if col.startswith("native_") else "oracle"
    if "_eq4_" in col or "_rollout" in col:
        return "cell"
    return "oracle" if "residual" in col else "native"


def _epoch(key, col):
    if key == "yan":
        return "static operating point"
    if ("next_" in col or col.startswith("predicted_delta_") or col == "end_s"
            or col in {"gap_k", "zoh_error_k", "detuning_identity_error_k"}):
        return "k+1"
    if col.endswith("_power_w") or "residual" in col or col in {"balance_w", "rate_error_k_s"}:
        return "[k, k+1)"
    return "k"


def _parameters(key, data):
    if key == "yan":
        return [_param(f"motor{i}.{field}", motor[field], unit, "identified")
                for i, motor in enumerate(data["motors"], start=1)
                for field, unit in (("ld_h", "H"), ("a_h_per_a2", "H/A²"), ("b_h_per_a", "H/A"),
                                    ("c_h", "H"), ("d_wb_per_a", "Wb/A"), ("e_wb", "Wb"))]
    if key == "wrobel":
        return [_param("Ts", data["period_s"], "s"), _param("a", data["test1"]["a"], "1"),
                _param("p", data["test1"]["p_per_s"], "1/s"),
                *[_param(k, data["stand"][k], "s", "stand") for k in ("t1_s", "t2_s", "tc_s")]]
    case = data["native_component" if key == "thermal" else "native_fixture"]
    h = data["period_s"] if key == "thermal" else case["period_s"]
    return [_param("Ts", h, "s"), _param("ambient", case["ambient_c"], "degC", "synthetic"),
            _param("T[0]", case["initial_c"], "degC", "synthetic")]


def project(ledger, record):
    digest = record_ledger_object(ledger, record, verify_existing=True)
    key, profile = record["key"], record["profile"]
    report = record["implementation"]
    nodes = [_node("input", None, profile["title"], profile["public_text"],
                   report["time_semantics"], _parameters(key, record["inputs"]), [])]
    for name, title, path, equation, anchor in BLOCKS[key]:
        source = path if path.startswith("src/") else f"experiments/track_f/{key}/"+path
        node = _node(name, "input", title, source, equation, [], [])
        nodes.append(node | {"anchor": profile["anchors"][anchor]})
    owners = {n["id"]: n for n in nodes}
    signals = []
    for stream in (["primary", "native_si"] if key == "wrobel" else ["primary"]):
        raw = record["streams"][stream]
        for col, unit in zip(raw["columns"], raw["units"], strict=True):
            owner = "plant" if stream == "native_si" else _owner(key, col)
            sid = f"{stream}.{col}"
            signal = _signal(sid, owner, col, unit, _epoch(key, col))
            signals.append(signal | {"column": col, "stream": stream, "origin": raw["origin"]})
            owners[owner]["signals"].append(sid)
    edges = []
    for start, end, col in EDGES[key]:
        signal = "primary."+col
        if signal not in owners[start]["signals"] or end not in owners:
            raise ValueError("edge binding mismatch")
        edges.append(dict(source=start, target=end, signal=signal, unit=report["units"][col]))
    return {
        "schema": "oeal.track-f-view/1", "ledger_object_sha256": digest,
        "key": key, "doi": record["doi"], "nodes": nodes, "edges": edges, "signals": signals,
        "settings": record["inputs"], "raw_sha256": record["raw_sha256"],
        "experiment": {k: record[k] for k in (
            "component_checks_passed", "scientific_acceptance", "closed_loop_admission",
            "implementation", "csv_recheck", "files", "lean_status", "lean_theorems",
        )},
    }
