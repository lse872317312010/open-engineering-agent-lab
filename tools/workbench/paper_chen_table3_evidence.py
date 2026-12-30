# ruff: noqa: E501
"""Private additive Chen Table3 source-bound aggregate; never executes the simulation."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/act15090495"
MANIFEST_SHA = "e7abaa72a37779e37bcc0fe59bf683ca20ae2ce39fdc3064ad1684b06da34b27"
CATALOG_SHA = "b95cc608163cb9c00b26bf2b15a7bb465e13afb19db3d05c5afe1aa0c160fbe5"
PDF_SHA = "db0205c622f38e200e6bc45a1e5f9240a4309661074d3b4bbef22f117bd0f3c9"
PDF_SIZE = 9401737
RESULT_SHA = "19a282ae6b002e15f0b50a0c4aab9b6a81f72b2c87c02abf07cced7ae450df96"
RESULT_SIZE = 9471
RUNNER_SHA = "ab36edda2805679dcd59ca08f772c13365d00302ba7b285eeab0921c00f4b52e"
PINS = {
    "benchmarks/chen_idv_affrls_loop.py": "d95cedd82f615d65e466966b7212a83a4635e20f8e6ffd47d72a024bc76398b4",
    "benchmarks/frontier_chen_idv.py": "1d6e2c93b7a1bb0ad21776d08d136db0a8918f54784db33a26e5dc055cbc4e1e",
    "src/oeal/algorithm_model.py": "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
METRICS = (
    ("torque_peak_to_peak_Nm", "转矩纹波 Nm"),
    ("q_current_peak_to_peak_A", "q 轴电流 A"),
    ("thd_percent", "A 相 THD %"),
    ("d_current_peak_to_peak_A", "d 轴电流 A"),
)
NEGATIVES = (
    ("different_angle_epoch", "不同电角度时刻", 35),
    ("one_queued_tick_then_candidate", "先保持上一矢量再预测候选", 496),
    ("salient_model", "电感各向异性", 242),
    ("weighted_d_cost", "d 轴代价乘4", 220),
)


def load_chen_table3_projection(result_path, result_sha, pdf_path, manifest_row, catalog_row):
    require(
        isinstance(manifest_row, dict)
        and manifest_row.get("doi") == DOI
        and document_hash(manifest_row) == MANIFEST_SHA
        and isinstance(catalog_row, dict)
        and catalog_row.get("doi") == DOI
        and document_hash(catalog_row) == CATALOG_SHA,
        "Chen Table3 canonical manifest/catalog identity differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Chen Table3 aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(
        len(raw) == RESULT_SIZE and _digest(raw) == RESULT_SHA,
        "Chen Table3 aggregate identity differs",
    )
    for name, digest in (("benchmarks/chen_table3_cost_identity.py", RUNNER_SHA), *PINS.items()):
        require(
            _digest(_file(ROOT, name).read_bytes()) == digest, "Chen Table3 reviewed code differs"
        )
    p = Path(pdf_path).absolute()
    require(
        p.resolve() == p and p.is_file() and p.stat().st_size == PDF_SIZE,
        "exact unlinked Chen VOR required",
    )
    pdf = p.read_bytes()
    require(
        len(pdf) == PDF_SIZE and pdf.startswith(b"%PDF-") and _digest(pdf) == PDF_SHA,
        "Chen Table3 VOR bytes differ",
    )
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["schema"] == "oeal-chen-table3-cost/1"
        and r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["source_bytes"] == PDF_SIZE
        and r["source_kind"] == "publisher VOR"
        and r["source_license"] == "CC BY 4.0"
        and r["code_sha256"] == RUNNER_SHA
        and r["core_sha256"] == PINS
        and r["source_original_MPCC_policy_known"] is False
        and r["source_speed_loop_gains_known"] is False
        and r["source_sampling_PWM_epoch_known"] is False
        and r["source_raw_current_and_THD_window_known"] is False
        and r["scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Chen Table3 reviewed source or scope differs",
    )
    n = r["native"]
    require(
        n["holds"] == 3120
        and n["native_rk4_substeps"] == 12480
        and n["all_eight_cost_comparisons"] == 12480
        and n["pairwise_cost_comparisons"] == 43680
        and n["strict_pairwise_inversions"] == 0
        and n["max_paired_state_difference_A"] == 0
        and n["max_native_exact_endpoint_error_A"] < 1e-7
        and n["max_scaled_cost_identity_error_V2"] < 1e-8
        and n["max_compiled_eq4_error_V"] == 0
        and n["max_compiled_eq5_error_V2"] < 1e-8
        and n["tied_winner_ticks"] == 709
        and r["tie_fixture"] == {"zero": [0, 13], "zero_active_midpoint": [0, 1, 13]},
        "Chen Table3 same-policy cost/native witness differs",
    )
    for key, _, count in NEGATIVES:
        row = n["negatives"][key]
        require(
            row["winner_sets_disjoint"] == count
            and row["stable_selected_physical_vector_changed"] == count
            and row["strict_pairwise_inversions"] > 0,
            "Chen Table3 negative physical-vector witness differs",
        )
    require(
        r["metrics"]["MPCC"] == r["metrics"]["MPVC"]
        and r["metrics"]["MPCC"]["samples"] == 960
        and r["metrics"]["MPCC"]["independent_qr_max_coefficient_error_A"] < 1e-9,
        "Chen Table3 same-policy metric/harmonic reference differs",
    )
    for side, values in r["table3_comparisons"].items():
        require(
            side in ("MPCC", "MPVC")
            and values["printed_torque_consistent_with_q_ripple_same_metric"] is True
            and all(
                not v["overlap"] and v["half_peak_to_peak_overlap"] is not True
                for v in values["metrics"].values()
            ),
            "Chen Table3 adverse source comparison differs",
        )
    require(
        r["source_printed_intervals_disjoint"]
        == {
            "d_current_peak_to_peak_A": False,
            "q_current_peak_to_peak_A": True,
            "thd_percent": True,
            "torque_peak_to_peak_Nm": False,
        },
        "Chen Table3 printed intervals differ",
    )
    return {
        "native": n,
        "metrics": r["metrics"],
        "comparison": r["table3_comparisons"],
        "aperture": r["metric_aperture"],
        "result_sha": RESULT_SHA,
    }


def _interval(v):
    return f"[{v[0]:.3f}, {v[1]:.3f}]"


def render_local_chen_table3(p):
    n = p["native"]
    m = p["metrics"]["MPCC"]
    parts = [
        '<section class="paper-local-evidence" data-local-evidence="selected-artifact-binding">'
        "<h4>Chen Table3 常规 MPCC/MPVC 同条件代价恒等与原文指标不匹配（本地）</h4>",
        "<p>精确 CC BY 4.0 出版全文，§5.1 表2/3：24V、5极对、R=.17Ω、Ld=Lq=.27mH、"
        "ψ=.00735Wb、1500rpm、.5Nm、Ts=66.67µs。固定机械速度，条件电流参考 id=0、"
        "iq=9.070295A（Eq.2），初始电流同参考、电角度0。非作者原始速度闭环。</p>",
        "<p>Eq.1/3/4/5：相同状态、参考、电角度、时序与各向同性 L 时，"
        "无权平方电流 MPCC 代价乘 (L/Ts)² 等于 MPVC 电压平方代价。"
        "8个物理开关标签，双零矢量同值，最小并列集合一致并以最低标签确定。"
        "实际12480项代价、43680对严格排序0反转，709拍并列；"
        "双原生轨迹3120次保持、12480 RK4子步；配对状态差0 A，"
        f"独立复数 RL 端点最大差 {n['max_native_exact_endpoint_error_A']:.3e} A。"
        f"Eq.4 编译差0 V，Eq.5 {n['max_compiled_eq5_error_V2']:.3e} V²；"
        f"代价恒等差 {n['max_scaled_cost_identity_error_V2']:.3e} V²。编译器端口声明 unit1，此为 SI 数值代数检查，不是形式化量纲证明。</p>",
        "<table><thead><tr><th>区别于同条件的负例</th><th>最小集合不交/1560</th>"
        "<th>稳定选中物理矢量改变</th><th>严格成对反转</th></tr></thead><tbody>",
    ]
    for key, label, _ in NEGATIVES:
        v = n["negatives"][key]
        parts.append(
            f"<tr><td>{label}</td><td>{v['winner_sets_disjoint']}/1560</td>"
            f"<td>{v['stable_selected_physical_vector_changed']}</td>"
            f"<td>{v['strict_pairwise_inversions']}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>四个负例只测试恒等成立的边界，不推断作者使用何种策略。</p>"
        "<table><thead><tr><th>指标</th><th>原文 MPCC（印刷区间）</th>"
        "<th>原文 MPVC（印刷区间）</th><th>条件原生两者相同</th><th>重合</th></tr></thead><tbody>"
    )
    for key, label in METRICS:
        a, b = (p["comparison"][k]["metrics"][key] for k in ("MPCC", "MPVC"))
        parts.append(
            f"<tr><td>{label}</td><td>{a['printed']} {_interval(a['printed_rounding_interval'])}</td>"
            f"<td>{b['printed']} {_interval(b['printed_rounding_interval'])}</td>"
            f"<td>{m[key]:.6f}</td><td>0/2</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p><strong>0/8 印刷区间重合。</strong>端点峰峰纹波除以2后，6项纹波仍不重合。"
            "原文 q纹波和THD 两组印刷精度区间不交；转矩和 d纹波印刷区间重合。"
            "两组原文转矩区间分别与 q纹波×Kt=.055125Nm/A 相容（同一纹波指标约定才成立）。"
            "这不是论文错误判决：原文常规 MPCC 权重/预测范围/时序/角度/并列逻辑、实际电流参考轨迹、"
            "速度环和指标窗口未明确。</p>",
            "<p>条件谐波指标：125Hz 基波，固定 [0.040,0.104)s 八周期窗口；"
            "按原印刷66.67µs 时钟取960个端点（0.040002–0.10393853s）；960×66.67µs=64.0032ms，非理想64ms。"
            "A相由 dq 反旋转得到，联合拟合 DC 和精确频率1–40次正余弦，"
            "THD=100×sqrt(2–40次幅值平方和)/基波幅值；非谐波残差另列。"
            f"基波 {m['fundamental_peak_A']:.6f} A，未解释残差 RMS {m['unexplained_residual_rms_A']:.6f} A，"
            f"独立 QR 系数差 {m['independent_qr_max_coefficient_error_A']:.3e} A。"
            "不把此条件定义、峰峰端点纹波当作作者 FFT 或测量定义。</p>",
            "<p>无调参匹配、无重复旧 IDV/AFFRLS 分支、无渲染时重跑模型。"
            "保留原文数值未复现及原生条件等价这两个独立结论；整体作者控制回路、原论文科学验收、"
            "真实硬件验收均未确认。</p>",
            f"<p>已审查聚合 SHA-256 <code>{p['result_sha']}</code>；"
            "精确原文、程序及依赖摘要核对，不公开原文、波形、采样表或来源路径。</p></section>",
        ]
    )
    return "".join(parts)
