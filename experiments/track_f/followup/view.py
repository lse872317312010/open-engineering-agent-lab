"""A read-only OEAL model-view projection. Each graph is bound to recorded fields."""

from experiments.track_f.followup.audit import TIMING
from oeal.agent_tools import record_ledger_object
from oeal.model_view import _node, _param, _signal

# Source and equation text always refer to a real native or adapter entry point.
BLOCKS = {
    "wrobel": [
        ("plant", "OEAL 直连柔性轴", "src/oeal/multiphysics.py:joint_rhs,rk4",
         "T1 w1' = me − ms, T2 w2' = ms − mL, Tc ms' = w1 − w2"),
        ("component", "独立观测器与预测约束", "wrobel/native.py:native_loop,constraints",
         "x̂[k+1] = x̂[k] + h(A x̂[k] + B u[k] + K(w1[k] − ŵ1[k]))"),
    ],
    "yan": [
        ("plant", "OEAL 电流环与固定磁参数电机", "src/oeal/foc.py:simulate_foc",
         "FOC · 100 µs · stationary αβ voltage hold · RK4"),
        ("component", "转矩和电流增量复算", "yan/native.py:_case",
         "Te = 1.5 p iq (ψ + (Ld − Lq) id)"),
    ],
    "thermal": [
        ("plant", "OEAL 六节点热网络", "src/oeal/refined_thermal.py:ThermalNetwork",
         "Six-node ZOH · 5 × 0.1 s"),
        ("component", "四种初始化与读出时点", "thermal/alignment.py:native_alignment",
         "ΔT = 0.5 (P + Σ g ΔTneighbor) / C"),
    ],
    "sheng": [
        ("plant", "OEAL 原生关节驱动", "src/oeal/studies.py:run_study",
         "Sampled copper and device W · trapezoidal energy over 50 intervals"),
        ("component", "热网络与式 (4)", "sheng/native_drive.py:_windows",
         "T[k+1] = T[k] + Δt κ (π + Σ γ ΔTneighbor)"),
    ],
}
LINKS = {"wrobel": "w1_pu", "yan": "iq_a", "thermal": "native_case_c", "sheng": "copper_w"}
STEP = {"wrobel": .0005, "yan": .0001, "thermal": .5, "sheng": .0025}
ANCHORS = {
    "wrobel": "Native plant, timing and constraints",
    "yan": "Synthetic native current-loop experiment",
    "thermal": "Native timing and scale controls",
    "sheng": "Synthetic native drive and heat windows",
}


def _origin(key, col):
    if key == "wrobel":
        return ("component" if col.startswith(("low_", "single_", "high_", "stale_"))
                else "plant")
    if key == "yan":
        return ("component" if col.startswith(("wrong_", "torque_", "d_residual", "q_residual"))
                else "plant")
    if key == "thermal":
        return "plant" if col.startswith(("native_", "power_", "ambient")) else "component"
    return "plant" if col.startswith(("copper_", "device_")) else "component"


def epoch(key, c):
    if key == "thermal":
        if c.startswith(("native_next_", "torch_next_", "measured_", "matlab_", "blind_")):
            return "k+1"
        if c.endswith("_k") or c in ("next_time_s", "target_row"):
            return "k+1"
    if key == "sheng":
        if c in ("descriptor_state_gap_k", "junction_to_board_w", "cut_local_junction_delta_w",
                 "cut_local_board_delta_w", "cut_local_error_w"):
            return "k"
        if c.startswith(("native_", "eq4_", "cut_")) and c.endswith("_c"):
            return "k+1"
        if c in ("next_time_s", "end_tick") or c.endswith("_k"):
            return "k+1"
        if c.endswith(("_w", "_j", "_k_s")):
            return "window k"
    if key == "yan" and c.startswith(("wrong_", "d_residual", "q_residual")):
        return "interval ending at k"
    return "k"


def project(ledger, record):
    digest = record_ledger_object(ledger, record, verify_existing=True)
    key, profile, report = record["key"], record["profile"], record["implementation"]
    top = _node("experiment", None, profile["title"], profile["public_text"], TIMING[key],
                [_param("Δt", STEP[key], "s", "native stream interval")], [])
    nodes = [top]
    for name, label, source, text in BLOCKS[key]:
        source = source if source.startswith("src/") else "experiments/track_f/followup/"+source
        node = _node(name, "experiment", label, source, text, [], [])
        nodes.append(node | {"anchor": profile["anchors"][ANCHORS[key]]})
    nodes.append(_node("additional", "experiment", "独立的补充实验",
                       f"experiments/track_f/followup/{key}/model.py:run",
                       report["time_semantics"], [], []))
    owners = {n["id"]: n["signals"] for n in nodes}
    signals = []
    for group in ("native", "primary"):
        raw = record["streams"][group]
        for col, unit in zip(raw["columns"], raw["units"], strict=True):
            sid = group+"."+col
            owner = _origin(key, col) if group == "native" else "additional"
            timing = epoch(key, col) if group == "native" else raw["sample_semantics"]
            signals.append(_signal(sid, owner, col, unit, timing) |
                           {"column": col, "stream": group, "origin": raw["origin"]})
            owners[owner].append(sid)
    name = LINKS[key]
    if "native."+name not in owners["plant"]:
        raise ValueError("plant observation not bound")
    link = dict(source="plant", target="component", signal="native."+name,
                unit=report["native_units"][name])
    return {
        "schema": "oeal.track-f-native-view/1", "ledger_object_sha256": digest, "key": key,
        "doi": profile["doi"], "nodes": nodes, "signals": signals, "edges": [link],
        "raw_sha256": record["raw_sha256"], "evidence_level": record["evidence_level"],
        "scientific_acceptance": record["scientific_acceptance"],
        "closed_loop_admission": record["closed_loop_admission"],
    }
