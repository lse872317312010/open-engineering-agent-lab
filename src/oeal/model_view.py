"""Read-only projection of one frozen native FOC run; not an execution graph."""

import csv
import hashlib
import io
import json
import math
import re
from dataclasses import asdict
from pathlib import Path

from oeal.foc import FOCConfig
from oeal.foc_io import COLUMNS, validate_native_voltage_epochs
from oeal.metrics import b1_passes, current_step_metrics
from oeal.models import MotorParameters, PMSMState


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _param(name, value, unit, role="configured"):
    return {"name": name, "value": value, "unit": unit, "role": role}


def _node(id_, parent, label, source, equation, parameters, signals):
    return dict(id=id_, parent=parent, label=label, source=source, equation=equation,
                parameters=parameters, signals=signals)


def _signal(id_, node_id, label, unit, epoch, recorded=True):
    return dict(id=id_, node_id=node_id, label=label, unit=unit,
                column=id_ if recorded else None,
                status="recorded" if recorded else "unrecorded", epoch=epoch)


def _graph(motor, c, delay):
    ctl = "src/oeal/current_control.py:current_control_step"
    foc = "src/oeal/foc.py:simulate_foc"
    plant = "src/oeal/models/pmsm.py:state_derivative"
    plants = [
        _param("Rs", motor.stator_resistance_ohm, "ohm", "plant=nominal"),
        _param("Ld", motor.d_inductance_h, "H", "plant=nominal"),
        _param("Lq", motor.q_inductance_h, "H", "plant=nominal"),
        _param("psi_f", motor.flux_linkage_wb, "Wb", "plant=nominal"),
        _param("pole_pairs", motor.pole_pairs, "1", "plant=nominal"),
    ]
    nodes = [
        _node("system", None, "原生 FOC / PMSM", foc, "平均逆变器 + dq 电机；无开关波形", [],
              ["time_s"]),
        _node("controller", "system", "dq 电流控制", ctl, "直接读取 dq 状态，无 ADC/Clarke", [
            _param("Ts", c.control_period_s, "s")], []),
        _node("ref_limit", "controller", "参考电流向量限幅", ctl, "radial_limit(id*, iq*, Imax)",
              [_param("Imax", c.current_limit_a, "A")],
              ["id_reference_a", "iq_reference_a"]),
        _node("d_pi", "controller", "d 轴 PI", ctl, "zd=zd_prev+Ki_d Ts ed; ud=Kp_d ed+zd+fd",
              [_param("Kp_d", motor.d_inductance_h*c.bandwidth_per_s, "V/A", "derived"),
               _param("Ki_d", motor.stator_resistance_ohm*c.bandwidth_per_s,
                      "V/(A s)", "derived")], ["id_a", "d_integral", "d_prelimit"]),
        _node("q_pi", "controller", "q 轴 PI", ctl, "zq=zq_prev+Ki_q Ts eq; uq=Kp_q eq+zq+fq",
              [_param("Kp_q", motor.q_inductance_h*c.bandwidth_per_s, "V/A", "derived"),
               _param("Ki_q", motor.stator_resistance_ohm*c.bandwidth_per_s,
                      "V/(A s)", "derived")], ["iq_a", "q_integral", "q_prelimit"]),
        _node("feedforward", "controller", "dq 解耦前馈", "src/oeal/foc.py:decoupling_voltage",
              "fd=-omega_e Lq iq; fq=omega_e(Ld id+psi_f)", [],
              ["fd_v", "fq_v"]),
        _node("dq_limit", "controller", "dq 电压向量限幅 / 回算", ctl,
              "v=radial_limit(u,Vdc/sqrt(3)); z_next=z+(1-exp(-rate*Ts))*(v-u)",
              [_param("Vmax", c.vdc_v/math.sqrt(3), "V", "derived"),
               _param("tracking_rate", c.tracking_rate_per_s, "1/s")],
              ["voltage_limited", "vd_command", "vq_command"]),
        _node("modulation", "system", "逆 Park / 平均 SVPWM", "src/oeal/foc.py:average_svpwm",
              "inverse_park(d,q,theta_e); center common-mode duties", [
                  _param("Vdc", c.vdc_v, "V")], ["alpha_v", "beta_v"]),
        _node("hold", "system", "静止坐标保持", foc,
              "old hold for delay; pending hold for Ts-delay; Park at rotor angle", [
                  _param("delay", delay, "s")],
              ["vd_v", "vq_v", "duty_a", "duty_b", "duty_c"]),
        _node("plant", "system", "PMSM / 机械状态", plant, "RK4; dq voltage at current angle",
              plants + [_param("max_integration_step", c.integration_step_s, "s")],
              ["id_a", "iq_a", "mechanical_speed_rad_s", "mechanical_angle_rad"]),
    ]
    signals = [
        _signal("time_s", "system", "记录时间", "s", "row"),
        _signal("id_a", "plant", "d 电流", "A", "plant_state"),
        _signal("iq_a", "plant", "q 电流", "A", "plant_state"),
        _signal("mechanical_speed_rad_s", "plant", "机械转速", "rad/s", "plant_state"),
        _signal("mechanical_angle_rad", "plant", "机械角", "rad", "plant_state"),
        _signal("vd_v", "hold", "记录保持 d 电压", "V", "applied_epoch"),
        _signal("vq_v", "hold", "记录保持 q 电压", "V", "applied_epoch"),
        *[_signal(f"duty_{axis}", "hold", f"保持占空比 {axis}", "1", "applied_epoch")
          for axis in "abc"],
        _signal("id_reference_a", "ref_limit", "限幅后 d 参考", "A", "command_epoch"),
        _signal("iq_reference_a", "ref_limit", "限幅后 q 参考", "A", "command_epoch"),
        _signal("voltage_limited", "dq_limit", "指令限幅标志", "1", "command_epoch"),
        *[_signal(f"{axis}_integral", f"{axis}_pi", "积分状态", "V", "not_recorded", False)
          for axis in "dq"],
        *[_signal(f"{axis}_prelimit", f"{axis}_pi", "限幅前电压", "V", "not_recorded", False)
          for axis in "dq"],
        *[_signal(f"f{axis}_v", "feedforward", "前馈电压", "V", "not_recorded", False)
          for axis in "dq"],
        *[_signal(f"v{axis}_command", "dq_limit", "限幅后计算指令", "V",
                  "not_recorded", False) for axis in "dq"],
        *[_signal(f"{axis}_v", "modulation", "静止坐标电压", "V", "not_recorded", False)
          for axis in ("alpha", "beta")],
    ]
    edges = [
        dict(source=s, target=t, signal=f, unit=next(x["unit"] for x in signals if x["id"] == f))
        for s, t, f in (
            ("plant", "d_pi", "id_a"), ("plant", "q_pi", "iq_a"),
            ("ref_limit", "d_pi", "id_reference_a"), ("ref_limit", "q_pi", "iq_reference_a"),
            ("feedforward", "d_pi", "fd_v"), ("feedforward", "q_pi", "fq_v"),
            ("d_pi", "dq_limit", "d_prelimit"), ("q_pi", "dq_limit", "q_prelimit"),
            ("dq_limit", "modulation", "vd_command"), ("dq_limit", "modulation", "vq_command"),
            ("modulation", "hold", "alpha_v"), ("modulation", "hold", "beta_v"),
            ("hold", "plant", "vd_v"), ("hold", "plant", "vq_v"),
        )
    ]
    return nodes, edges, signals


_RECORDED_UNITS = dict(zip(COLUMNS, (
    "s", "A", "A", "rad/s", "rad", "V", "V", "1", "1", "1", "A", "A", "1",
), strict=True))
_INTERNAL_UNITS = {f"{axis}_{kind}": "V" for axis in "dq"
                   for kind in ("integral", "prelimit")}
_INTERNAL_UNITS.update({f"f{axis}_v": "V" for axis in "dq"})
_INTERNAL_UNITS.update({f"v{axis}_command": "V" for axis in "dq"})
_INTERNAL_UNITS.update({"alpha_v": "V", "beta_v": "V"})


def _validate_graph(nodes, edges, signals):
    ids = {n["id"]: n for n in nodes}
    sig = {s["id"]: s for s in signals}
    if len(ids) != len(nodes) or len(sig) != len(signals):
        raise ValueError("duplicate graph IDs")
    for n in nodes:
        seen = {n["id"]}
        parent = n["parent"]
        while parent is not None:
            if parent in seen or parent not in ids:
                raise ValueError("cyclic or dangling hierarchy")
            seen.add(parent)
            parent = ids[parent]["parent"]
        if (len(set(n["signals"])) != len(n["signals"])
                or any(s not in sig for s in n["signals"])):
            raise ValueError("dangling node signal")
    for s in signals:
        if s["node_id"] not in ids or s["id"] not in ids[s["node_id"]]["signals"]:
            raise ValueError("dangling signal owner")
        if s["id"] in _RECORDED_UNITS:
            expected = ("recorded", s["id"], _RECORDED_UNITS[s["id"]])
        elif s["id"] in _INTERNAL_UNITS:
            expected = ("unrecorded", None, _INTERNAL_UNITS[s["id"]])
        else:
            raise ValueError("unknown native signal")
        if (s["status"], s["column"], s["unit"]) != expected:
            raise ValueError("invalid signal recording claim or unit")
    if set(sig) != set(_RECORDED_UNITS) | set(_INTERNAL_UNITS):
        raise ValueError("native signal set mismatch")
    seen_edges = set()
    for e in edges:
        key = (e["source"], e["target"], e["signal"])
        if key in seen_edges:
            raise ValueError("duplicate edge")
        seen_edges.add(key)
        if e["source"] not in ids or e["target"] not in ids or e["signal"] not in sig:
            raise ValueError("dangling edge")
        if sig[e["signal"]]["node_id"] != e["source"]:
            raise ValueError("edge source identity mismatch")
        if e["unit"] != sig[e["signal"]]["unit"]:
            raise ValueError("edge unit mismatch")


def project_native_foc(config_path: Path, trace_path: Path, summary_path: Path, *,
                       source_revision: str) -> dict:
    """Bind the graph to actual CLI evidence, preserving B1 without a simulator rerun.

    Source revision is caller supplied: old run_foc summaries do not embed it.
    """
    if not re.fullmatch(r"[0-9a-f]{40}", source_revision):
        raise ValueError("expected full lowercase Git source revision")
    cfg_raw, trace_raw, sum_raw = (p.read_bytes() for p in (config_path, trace_path, summary_path))
    cfg, summary = json.loads(cfg_raw), json.loads(sum_raw)
    if set(cfg) - {"model", "control", "initial_state", "load_torque_nm", "actuation_delay_s"}:
        raise ValueError("unknown FOC config fields")
    motor, c = MotorParameters(**cfg["model"]), FOCConfig(**cfg["control"])
    PMSMState(**cfg.get("initial_state", {}))
    meta = summary["run_metadata"]
    if (meta["config_sha256"] != _digest(cfg_raw) or meta["trace_sha256"] != _digest(trace_raw)):
        raise ValueError("FOC evidence hash mismatch")
    if (summary["evidence_level"] != "model_simulated"
            or meta["integrator"] != "rk4_stationary_voltage_hold"
            or summary["model"] != asdict(motor) or summary["control"] != asdict(c)):
        raise ValueError("FOC evidence profile/config mismatch")
    explicit = cfg.get("actuation_delay_s")
    if explicit != meta.get("actuation_delay_s"):
        raise ValueError("FOC actuation delay mismatch")
    delay = c.delay_samples*c.control_period_s if explicit is None else explicit
    if (isinstance(delay, bool) or not math.isfinite(delay)
            or not 0 <= delay <= c.control_period_s or
            explicit is not None and c.delay_samples):
        raise ValueError("invalid FOC delay")
    reader = csv.reader(io.StringIO(trace_raw.decode("utf-8")))
    if next(reader, None) != COLUMNS:
        raise ValueError("native FOC trace columns mismatch")
    rows = [[float(v) for v in row] for row in reader]
    ticks = round(c.duration_s/c.control_period_s)
    if ticks < 1 or len(rows) != ticks+1 or not all(
        len(row) == len(COLUMNS) and all(map(math.isfinite, row)) for row in rows
    ):
        raise ValueError("FOC row shape or finite values mismatch")
    if any(row[0] != k*c.control_period_s for k, row in enumerate(rows[:-1])):
        raise ValueError("FOC control clock mismatch")
    if rows[-1][0] != c.duration_s or any(row[12] not in (0, 1) for row in rows):
        raise ValueError("FOC endpoint or limiter flag mismatch")
    fractional = 0 < delay < c.control_period_s
    carry_from = 10 if fractional else 5
    if rows[-1][carry_from:] != rows[-2][carry_from:]:
        raise ValueError("FOC endpoint carry mismatch")
    validate_native_voltage_epochs(rows, motor, c, delay)
    # Recompute existing metrics, never invent a new acceptance criterion.
    metrics = current_step_metrics(rows, c.step_time_s, c.iq_reference_a,
                                   c.vdc_v/math.sqrt(3))
    declared = summary["metrics"]
    if declared.keys() != metrics.keys() or any(
        (declared[k] != v if v is None or declared[k] is None
         else not math.isclose(declared[k], v, rel_tol=1e-12, abs_tol=1e-14))
        for k, v in metrics.items()
    ) or summary["b1_acceptance_passed"] is not b1_passes(metrics):
        raise ValueError("FOC existing metrics/gate mismatch")
    row_meta = []
    for k in range(ticks):
        row_meta.append(dict(kind="control_tick", command_epoch=k, plant_epoch=k,
                             command_is_new=True, voltage_angle_epoch=k,
                             applied_epoch=k if not delay else (k-1 if k else None),
                             voltage_kind="at_tick" if k or not delay else "initial_hold"))
    row_meta.append(dict(kind="endpoint", command_epoch=ticks-1, plant_epoch=ticks,
                         command_is_new=False, voltage_angle_epoch=ticks if fractional else ticks-1,
                         applied_epoch=ticks-1 if fractional else row_meta[-1]["applied_epoch"],
                         voltage_kind="reexpressed_endpoint" if fractional else "carried_prior"))
    nodes, edges, signals = _graph(motor, c, delay)
    _validate_graph(nodes, edges, signals)
    return dict(schema_version="0.1", profile="native_foc_v1",
                provenance=dict(config_sha256=_digest(cfg_raw), trace_sha256=_digest(trace_raw),
                                summary_sha256=_digest(sum_raw), source_revision=source_revision,
                                producer="oeal.foc_io.run_foc",
                                source_revision_evidence="caller_supplied_not_embedded"),
                nodes=nodes, edges=edges, signals=signals,
                samples=dict(columns=COLUMNS, rows=rows, row_meta=row_meta),
                gate=dict(passed=summary["b1_acceptance_passed"], metrics=declared),
                limitations=summary["limitations"])
