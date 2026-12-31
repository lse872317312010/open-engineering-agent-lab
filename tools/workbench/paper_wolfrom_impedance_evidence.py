"""Private exact-source aggregate for the Wolfrom §5.2 ideal impedance probe."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require
from tools.workbench.paper_wolfrom_bandwidth_evidence import (
    DOI,
    NATIVE_SHA,
    PDF_SHA,
    ROOT,
)

ROW_SHA = "b8934aeccf9b902e5e564b461bc7911c453ed88c5340d44041123da9e3b1d6f7"
RESULT_SHA = "4b13df2373f4d097b907a1dd587c346ab84b12201e73c69039e32038b8e07817"
CODE_SHA = "a8f3f4c5187123892084a43a7e9d018a0fa8cef8fe19f8e408facc640e046a0e"
ENTRY = "benchmarks/wolfrom_virtual_impedance.py"
PINS = {ENTRY: CODE_SHA, "src/oeal/multiphysics.py": NATIVE_SHA}


def _close(a, b):
    return type(a) in (int, float) and math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-12)


def _validate(r):
    require(
        r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["source_bytes"] == 1838339
        and r["native_sha256"] == NATIVE_SHA
        and r["runner_sha256"] == CODE_SHA
        and r["scientific_full_acceptance"] is False
        and r["independent_hardware"] is False
        and r["source_scope"]
        == (
            "CC BY4 VOR Eq6/16/17/21/23/24 and section5.2 printed values; no raw experimental trace"
        ),
        "Wolfrom impedance source identity or acceptance differs",
    )
    a, f, g = r["algebra"], r["free_release"], r["forced_ideal"]
    require(
        a["native_momentum_projection_probes"] == 54
        and 0 <= a["max_acceleration_difference_rad_s2"] < 1e-10
        and a["adverse_nonzero_difference_counts_of_6"]
        == {
            "missing_friction_reflection": 4,
            "missing_observer_disturbance": 3,
            "wrong_gear": 6,
            "wrong_load_sign": 6,
        }
        and a["observer_disturbance_cancels_at_Jd_equal_J_expected"] is True
        and a["zero_friction_at_zero_speed_expected"] is True,
        "Wolfrom impedance algebra witness differs",
    )
    period = 2 * math.pi * math.sqrt(1.2445 / 3.2)
    require(
        f["actual_free_release_Cd_unknown"] is True
        and f["degrees_as_radians_refused"] is True
        and _close(f["Jhat_kg_m2"], 1.2445)
        and _close(f["Kd_Nm_per_rad"], 3.2)
        and _close(f["q0_rad"], math.pi / 2)
        and _close(f["ideal_period_s"], period)
        and _close(f["source_theory_printed_s"], 3.92)
        and _close(f["source_measured_printed_s"], 4.00)
        and _close(f["measured_minus_ideal_s"], 4.00 - period)
        and f["theory_rounding_interval_s"] == [3.915, 3.925]
        and f["measured_rounding_interval_s"] == [3.995, 4.005],
        "Wolfrom impedance release scope differs",
    )
    ideal = f["ideal_continuous"]
    hold, wrong = f["conditional_hold_net_command_1ms"], f["wrong_collision_Cd"]
    require(
        len(ideal) == 2
        and [(v["step_s"], v["steps"]) for v in ideal] == [(0.002, 5000), (0.001, 10000)]
        and all(
            v["held_net_torque"] is False
            and v["Cd_Nms_per_rad"] == 0
            and v["positive_zero_crossings"] == 2
            and abs(v["first_two_crossing_period_s"] - period) < 1e-7
            and 0 <= v["native_reference_max_state_abs"] < 1e-9
            for v in ideal
        )
        and hold["held_net_torque"] is True
        and hold["step_s"] == 0.001
        and hold["Cd_Nms_per_rad"] == 0
        and hold["positive_zero_crossings"] == 2
        and 0.012 < hold["relative_virtual_energy_change"] < 0.013
        and wrong["held_net_torque"] is False
        and wrong["Cd_Nms_per_rad"] == 3.4
        and wrong["positive_zero_crossings"] == 1
        and wrong["first_two_crossing_period_s"] is None,
        "Wolfrom impedance release condition or negative differs",
    )
    for v in [*ideal, hold, wrong]:
        times = v["first_two_rising_crossing_times_s"]
        require(
            len(times) == v["positive_zero_crossings"]
            and all(type(t) in (int, float) and 0 < t < 10 for t in times)
            and (len(times) == 1 or _close(times[1] - times[0], v["first_two_crossing_period_s"])),
            "Wolfrom corrected crossing timestamps differ",
        )
    require(
        all(abs(v["first_two_rising_crossing_times_s"][0] - 0.75 * period) < 1e-7 for v in ideal),
        "Wolfrom ideal crossing epoch differs",
    )
    rows = g["rows"]
    require(
        g["source_mismatch_metrics_not_reproduced"] is True
        and len(rows) == 2
        and [(v["step_s"], v["steps"]) for v in rows] == [(0.002, 5000), (0.001, 10000)]
        and all(
            v["zero_initial_state_hypothesis"] is True
            and v["angle_speed_excursions_not_hardware_feasibility"] is True
            and 0 <= v["native_reference_max_state_abs"] < 2e-9
            and v["max_angle_rad_unlimited_oracle"] > math.pi
            and v["max_motor_speed_rpm_ideal_rigid_ratio"] > 50000
            for v in rows
        ),
        "Wolfrom impedance forced result or feasibility scope differs",
    )


def load_wolfrom_impedance_projection(result_path, result_sha, source_pdf, catalog_row):
    require(
        type(catalog_row) is dict and document_hash(catalog_row) == ROW_SHA,
        "canonical Wolfrom impedance row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Wolfrom impedance digest required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 5742 and _digest(raw) == RESULT_SHA, "Wolfrom impedance bytes differ")
    r = json.loads(raw)
    require(
        type(r) is dict
        and (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Wolfrom impedance aggregate",
    )
    _validate(r)
    pdf = Path(source_pdf).absolute()
    raw_pdf = _file(pdf.parent, pdf.name).read_bytes()
    require(
        len(raw_pdf) == 1838339 and raw_pdf.startswith(b"%PDF-") and _digest(raw_pdf) == PDF_SHA,
        "Wolfrom impedance source PDF differs",
    )
    for name, digest in PINS.items():
        require(
            _digest(_file(ROOT, name).read_bytes()) == digest,
            "Wolfrom impedance implementation bytes differ",
        )
    return r


def render_local_wolfrom_impedance(r):
    a, f, g = r["algebra"], r["free_release"], r["forced_ideal"]
    parts = [
        '<div class="panel" data-local-evidence="wolfrom-impedance-derived">',
        "<h4>Borremans 2026 · 刚性虚拟阻抗（§5.2 条件原生复验）</h4>",
        "<p>精确源PDF，式6/16/17/21/23/24及源§5.2打印值；"
        "只展示派生汇总，不重建作者测量波形、不分发PDF或原始数据。</p>",
        f"<p>源PDF <code>{PDF_SHA}</code><br>审核代码 <code>{CODE_SHA}</code><br>"
        f"派生结果 <code>{RESULT_SHA}</code><br>原生机械核心 <code>{NATIVE_SHA}</code></p>",
        "<h5>理想刚性反射与代数负例</h5>",
        f"<p>{a['native_momentum_projection_probes']} 次原生动量投影；"
        f"与独立式23最大加速度差 {a['max_acceleration_difference_rad_s2']:.3e} rad/s²。"
        "内部弹簧转矩在刚性投影中抵消，并非有限刚度实物。"
        "错误减速比、负载符号、摩擦反射、缺少扰动估计分别有 6/6、6/6、4/6、3/6 "
        "个非零差异；零速摩擦及 Jd=J 的抵消是合法等值。</p>",
        "<h5>90° 自由释放：打印标量与理想周期</h5>",
        f"<p>Jd=Jhat={f['Jhat_kg_m2']} kg·m²，Kd={f['Kd_Nm_per_rad']} N·m/rad；"
        "理想零虚拟阻尼 Cd=0 假设，作者实际 Cd 未知。"
        f"理想周期 {f['ideal_period_s']:.8f} s，原文理论 {f['source_theory_printed_s']:.2f} s，"
        f"原文测量 {f['source_measured_printed_s']:.2f} s，差 "
        f"{f['measured_minus_ideal_s'] * 1000:.3f} ms；未取得原测量轨迹。"
        "原文打印理论和测量舍入区间不重叠，不归因于作者错误。</p>",
        "<table><thead><tr><th>条件</th><th>步长 (ms)</th><th>上升过零数</th>"
        "<th>上升过零时刻 (s)</th><th>前两次过零周期 (s)</th>"
        "<th>虚拟能量相对变化 (%)</th></tr></thead><tbody>",
    ]
    cases = [("理想连续", v) for v in f["ideal_continuous"]] + [
        ("条件净力矩保持", f["conditional_hold_net_command_1ms"]),
        ("误用碰撞 Cd=3.4", f["wrong_collision_Cd"]),
    ]
    for name, v in cases:
        measured = v["first_two_crossing_period_s"]
        period = "不足两次，无法计算" if measured is None else f"{measured:.8f}"
        times = ", ".join(f"{t:.8f}" for t in v["first_two_rising_crossing_times_s"])
        parts.append(
            f"<tr><td>{name}</td><td>{v['step_s'] * 1000:g}</td>"
            f"<td>{v['positive_zero_crossings']}</td><td>{times}</td><td>{period}</td>"
            f"<td>{100 * v['relative_virtual_energy_change']:.6g}</td></tr>"
        )
    parts += [
        "</tbody></table>",
        "<p>条件 1ms 净力矩保持仍假设实际摩擦理想补偿，10 s能量增长约 1.2692%；"
        "不能当作作者固件或失稳证明。碰撞 Cd=3.4 不属于自由释放。</p>",
        "<h5>1 Hz / 100 N·m 正弦阻力：无约束理想参考</h5>",
        "<p>§5.2 J/Jd=2、Kd=5、Cd=3.5，静止零参考，初始零状态是假设；"
        "理想连续已知扰动和瞬时转矩，非 HOSM/DOB 实现。</p>",
        "<table><thead><tr><th>步长 (ms)</th><th>稳态角幅 (rad)</th>"
        "<th>最大角位移 (rad)</th><th>理想电机速度峰 (rpm)</th>"
        "<th>请求电机转矩峰 (N·m)</th><th>相位 (deg)</th><th>原生参考差</th>"
        "</tr></thead><tbody>",
    ]
    for v in g["rows"]:
        parts.append(
            f"<tr><td>{1000 * v['step_s']:g}</td><td>{v['steady_q_amplitude_rad']:.6f}</td>"
            f"<td>{v['max_angle_rad_unlimited_oracle']:.6f}</td>"
            f"<td>{v['max_motor_speed_rpm_ideal_rigid_ratio']:.2f}</td>"
            f"<td>{v['max_requested_motor_torque_Nm_not_measured']:.6f}</td>"
            f"<td>{v['q_relative_to_resisting_torque_phase_deg']:.4f}</td>"
            f"<td>{v['native_reference_max_state_abs']:.3e}</td></tr>"
        )
    parts += [
        "</tbody></table>",
        "<p>相对阻力转矩相位；以上角度、速度和转矩为无约束理想量，"
        "速度超过 50,000 rpm，不是实测或硬件可达性。"
        "未复现作者 HOSM/Simple DOB 动态、式25估计误差、失配失稳或碰撞安全性。"
        "科学完整验收与独立硬件验证均未获得验收。</p></div>",
    ]
    return "".join(parts)
