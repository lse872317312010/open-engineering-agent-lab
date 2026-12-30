"""Operator-local exact LO-DPCC VOR algebra and native-port projection."""

# ruff: noqa: E501
import json
from pathlib import Path

from benchmarks import lo_dpcc_source_lock as m
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import require

DOI = m.DOI
CODE_SHA = "94c5ee88d71b556df1fbc4f19154d6950b3ea460ec6f13e4e075c771d7ece61f"
RESULT_SHA = "d9c22456a522785c3d08b77b9af740a1db39b95cbb1b9e2525aea99c96661b63"
ROW_SHA = "971c259cac1a6359f3ef84bd800072548592a7235916cbca365b0178d700f526"
MODEL_SHA = "fd33f3b554832d188a9b16c5acf4cc44959e7353978cb64ada77cdb12de063bd"


def load_lo_dpcc_source_lock_projection(result_path, result_sha, pdf_path, catalog_row):
    require(
        isinstance(catalog_row, dict) and document_hash(catalog_row) == ROW_SHA,
        "canonical LO-DPCC frontier row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed LO-DPCC result required")
    require(m.sha(Path(m.__file__).read_bytes()) == CODE_SHA, "reviewed runner differs")
    src = m.source(pdf_path)
    p = Path(result_path).absolute()
    require(
        p.resolve() == p and p.is_file() and p.stat().st_size == 50936,
        "exact unlinked result required",
    )
    data = p.read_bytes()
    require(m.sha(data) == RESULT_SHA, "reviewed result digest differs")
    r = json.loads(data)
    require(
        m.encode(r) == data
        and r["schema"] == "oeal.lo-dpcc-source-lock/1"
        and r["doi"] == DOI
        and r["source"] == src
        and r["benchmark_sha256"] == CODE_SHA
        and r["runtime_pins"] == m.PINS
        and r["prior_compiled_model_description_sha256"] == MODEL_SHA
        and r["source_printed_eq3_both_cross_voltage_signs_negative"] is True
        and r["source_eq5b_prose_previous_vs_eq28_next_interval_conflict"] is True
        and all(
            r[k] is False
            for k in (
                "source_author_actual_cross_sign_known",
                "source_author_actual_observer_gain_known",
                "source_actual_reference_boundary_known",
                "source_raw_samples_available",
                "old_dynamic_trajectories_rerun",
                "scientific_acceptance",
                "hardware_acceptance",
            )
        ),
        "reviewed sign/timing evidence scope differs",
    )
    o = r["observer_and_reachable_step"]
    p = r["isolated_native_power_port"]
    rating = r["conditional_rating"]
    require(
        len(o) == 6
        and all(len(x["compiled_cases"]) == 4 for x in o)
        and len(p) == 24
        and r["actual_native_holds"] == 24
        and r["native_substeps"] == 192
        and [x["feasible"] for x in rating["conditional_cases"]] == [True, False] * 3
        and rating["source_current_peak_or_rms_known"] is False
        and rating["source_Ke_line_vs_phase_known"] is False
        and rating["source_joint_rated_point_verified"] is False,
        "reviewed evidence inventory differs",
    )
    return r


def render_local_lo_dpcc_source_lock(r):
    o = r["observer_and_reachable_step"]
    p = r["isolated_native_power_port"]
    c = [v for x in o for v in x["compiled_cases"]]
    out = [
        '<section class="local-paper-evidence" data-local-evidence="lo-dpcc-source-lock">',
        "<h4>LO-DPCC · 原文 Eq3 交叉项符号、观测器映射及可达步源锁</h4>",
        "<p>19页出版原文；公开免费阅读，未确认具体CC许可，不分发原PDF或原始波形。保留已有21条固定速历史轨迹和导出规格不变，本次未重复闭环。</p>",
        f"<p>PDF <code>{m.PDF_SHA}</code><br>提取 <code>{m.TEXT_SHA}</code><br>代码 <code>{CODE_SHA}</code><br>聚合 <code>{RESULT_SHA}</code><br>现有IR描述 <code>{MODEL_SHA}</code></p>",
        "<p>源 Eq3 两个交叉电压项均为负；物理幅值不变dq候选为d负/q正。按相同转矩约定，静态字面端口功率残差−3ωeL·id·iq；不代表作者实际代码。3速度、4电流点、两符号共24个100µs固定dq电压原生保持/192 RK4子步，各在24V理想SVM电压圈内。</p>",
        "<table><thead><tr><th>rpm / 支路</th><th>id,iq A</th><th>假定稳态残差 W</th><th>原生100µs端点Δiq A</th></tr></thead><tbody>",
    ]
    for x in p:
        if x["rpm"] in (800, 3000) and abs(x["initial_dq_A"][0]) == 1 and x["initial_dq_A"][1] == 2:
            label = "字面" if x["sign"] == "literal_eq3" else "物理"
            out.append(
                f"<tr><td>{x['rpm']}/{label}</td><td>{x['initial_dq_A'][0]:g},{x['initial_dq_A'][1]:g}</td><td>{x['claimed_steady_energy_residual_W']:+.6f}</td><td>{x['native_endpoint_change_A'][1]:+.6f}</td></tr>"
            )
    out += [
        "</tbody></table>",
        f"<p>原生功率恒等式最大残差{max(abs(x['actual_native_energy_residual_W']) for x in p):.3e} W；独立复数保持终点误差{max(x['native_independent_endpoint_error_A'] for x in p):.3e} A。非作者非零id工况或真实硬件。</p>",
        f"<p>源zo={r['source_zo']:.9f}，λ={r['source_lambda']:.9f}。Eq6的 A−L=zoI 为加法预测映射；按Eq5a先校正、Eq5b再传播实际 A(I−L)，不等于同一映射。G=I−zoA⁻¹是候选，不是作者增益。</p>",
        "<table><thead><tr><th>rpm / A</th><th>字面校正谱半径</th><th>与zoI最大元素差</th></tr></thead><tbody>",
    ]
    for x in o:
        label = "字面" if x["sign"] == "literal_eq3" else "物理"
        out.append(
            f"<tr><td>{x['rpm']}/{label}</td><td>{x['literal_spectral_radius']:.9f}</td><td>{x['literal_departure_from_zoI']:.9f}</td></tr>"
        )
    out += [
        "</tbody></table>",
        "<p>三个速度的字面校正谱半径仍低于1，不证明作者不稳定。Eq5b文字叙述电压在(k−1)→k，Eq28/32则u(k)先影响k+2；本次按后者做已明确的条件端口，实际固件时序未知。</p>",
        f"<p>24个既有生成IR代数用例，错误即时施加最大{max(x['wrong_immediate_command_error_A'] for x in c):.6f} A；把端电压送入净电压模型误差{max(x['terminal_in_net_model_error_A'] for x in c):.6f} A。假设1kHz慢参考边沿前后差.2A且未来参考由oracle提供，单一保持参考相对Eq32双参考误差{max(x['held_reference_boundary_error_A'] for x in c):.6f} A / {max(x['two_reference_voltage_difference_V'] for x in c):.6f} V，严格deadbeat反例为零，不推断作者能预知参考。</p>",
        "<p>额定4A未注明峰值或RMS；Ke 4.3Vrms/krpm未注明线/相口径。仅明确条件分支，额定量同时工况不确认；下列id=0、24V为理想SVM条件，非真实电机限压实验。</p>",
        "<table><thead><tr><th>假设</th><th>rpm</th><th>转矩 Nm</th><th>所需相峰值 V</th><th>可达</th></tr></thead><tbody>",
    ]
    for x in r["conditional_rating"]["conditional_cases"]:
        label = {
            "4A_as_peak_amplitude": "4A作峰值",
            "4A_as_RMS_then_peak": "4A作RMS转峰值",
            "0.20Nm_eq17": "Eq17 0.20Nm",
        }[x["convention"]]
        out.append(
            f"<tr><td>{label}</td><td>{x['rpm']}</td><td>{x['torque_Nm']:.5f}</td><td>{x['voltage_peak_V']:.5f}</td><td>{'是' if x['feasible'] else '否'}</td></tr>"
        )
    out += [
        "</tbody></table><p>理想限幅13.85641V；源实际观测器增益、逆变器、时钟、原始波形与完整车辆/电机控制器均未知。保留全部负例，不认定作者错误、不改变科学或硬件验收。</p></section>"
    ]
    return "".join(out)
