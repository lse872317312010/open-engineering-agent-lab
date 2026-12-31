"""Authenticated private Wensing Fig4 aggregate; no raw curves or replay."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/TRO.2016.2640183"
HISTORICAL_SHA = "07fe9cee06e9f8b3ebbd8b302a2a5d3b32c7838984768f822fa6560870291bcd"
ROW_SHA = "b771e2c91c78086c6f475040fcff8d985d55509001cca8d72a167e6014875504"
MANIFEST_SHA = "fb05408573f9ebfde85ef81f85fbeb3a5c3d0c45bd456567005cac0637de6c69"
PDF_SHA = "839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4"
PDF_BYTES = 4871537
RESULT_SHA = "c9facfdad91b92cd8105d2b693f0c9e18ee27f3e0d4f5acb94b5149f985e8459"
RESULT_BYTES = 29589
CODE_SHA = "6bc5ee90777c25ff10ecffbbd895ef8345980165d39361f757686d1a9c53ae27"
ENTRY = "benchmarks/wensing_fig4_modes.py"
PINS = {
    "benchmarks/classic_paper_components.py": (
        "a5cd8b637eccf37aba84153a74f0935a707f84413219dcc3807fe430ae2199aa"
    ),
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
    "examples/paper/classic_wensing.json": (
        "1b061ec36bddd9466c3b07f4a06e56d83b8d03afd90427dce3ef4fbd118cf160"
    ),
    "examples/paper/classic_wensing.md": (
        "b735dfff64c112323e7531914f79ee33a5abaa0d78c14e62117494ee63d2e041"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": (
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078"
    ),
}
LABELS = {
    "lower_mode": "低模态",
    "upper_mode": "高模态",
    "rigid": "刚性极限",
    "lower_asymptote": "低刚度渐近式",
    "upper_asymptote": "高刚度渐近式",
}


def _aggregate(r):
    require(
        r["doi"] == DOI
        and r["source_pdf_sha256"] == PDF_SHA
        and r["runner_sha256"] == CODE_SHA
        and r["code_dependencies"] == PINS
        and r["runtime"] == {"numpy": "2.3.5", "pymupdf": "1.26.6"}
        and r["source_page"] == 4
        and r["dashed_legend_equation_disagreement"] is True
        and r["dashed_legend_text"] == {"red": "omega_tilde_1", "blue": "omega_tilde_2"}
        and r["dashed_geometry_equation"] == {"red": "upper_Eq22", "blue": "lower_Eq21"}
        and r["parameters"]
        == {"mb_kg": 32.0, "ml_kg": 3.0, "I_kg_m2": 0.01, "r_m": 0.1, "ki_N_m": 1e6}
        and r["samples_ks_Nm_per_rad"] == [10 ** (1 + k / 2) for k in range(9)]
        and r["margin_pt"] == [0.5, 1.0]
        and r["native_static_model_evaluations"] == 9
        and r["source_aggregate_comparisons"] == 45
        and len(r["comparisons"]) == 45
        and r["independent_mode_parity_max_Hz"] < 1e-8
        and r["source_log_axis_max_tick_residual_pt"] < 0.001
        and r["rigid_printed_Hz"] == 79.7
        and r["rigid_printed_abs_difference_Hz"] > 0.1
        and r["historical_strict_point1_Hz_gate"] == "not_passed"
        and r["source_figure_has_sample_clock"] is False
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Wensing Fig4 source or reviewed scope differs",
    )
    require(
        set(r["summary"]) == set(LABELS)
        and all(
            v["within_display_intervals"] == [9, 9] and v["wrong_rad_s_within"] == [0, 0]
            for v in r["summary"].values()
        ),
        "Wensing Fig4 display and negative evidence differs",
    )
    return dict(
        summary=r["summary"],
        parity=r["independent_mode_parity_max_Hz"],
        rigid=r["rigid_native_Hz"],
        discrepancy=r["rigid_printed_abs_difference_Hz"],
        selected=[x for x in r["comparisons"] if x["ks_Nm_per_rad"] in (10, 1000, 100000)],
    )


def load_wensing_fig4_projection(
    result_path, result_sha, pdf, historical_row, manifest_row, catalog_row
):
    require(
        type(historical_row) is dict
        and document_hash(historical_row) == HISTORICAL_SHA
        and type(catalog_row) is dict
        and document_hash(catalog_row) == ROW_SHA
        and type(manifest_row) is dict
        and document_hash(manifest_row) == MANIFEST_SHA,
        "canonical Wensing catalog or manifest row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Wensing Fig4 aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(
        len(raw) == RESULT_BYTES and _digest(raw) == RESULT_SHA, "Wensing aggregate bytes differ"
    )
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Wensing aggregate",
    )
    p = Path(pdf).absolute()
    require(
        p.resolve() == p
        and p.is_file()
        and p.stat().st_size == PDF_BYTES
        and _digest(p.read_bytes()) == PDF_SHA,
        "exact private Wensing source PDF required",
    )
    for name, digest in (PINS | {ENTRY: CODE_SHA}).items():
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Wensing reviewed code differs")
    return _aggregate(r)


def render_local_wensing_fig4(p):
    parts = [
        '<section class="paper-local-evidence" data-local-evidence="wensing-fig4-modes">',
        "<h4>Wensing · Fig4 双模态固有频率及刚性极限</h4>",
        "<p>精确作者校样PDF第4页图4，参数mb=32kg、ml=3kg、I=0.010kg·m²、"
        "r=0.1m、ki=1e6N/m，ks=10–100000Nm/rad。"
        "五条几何矢量路径及图例颜色/虚实线认证，双对数刻度校准。"
        "红虚线图例印ω̃1、蓝虚线印ω̃2，图线与公式标注却对应红高刚度Eq22、"
        "蓝低刚度Eq21；以公式/几何对应比较，保留图例不一致，不裁定作者错误。"
        "九个预先固定的整/半 decade 位置。±0.5及±1 PDF点横纵显示敏感度，"
        "纵向另加半线宽，横向仅在图域边界截断；虚线间隙和可能的注释遮挡按路径几何，"
        "不是独立可见墨迹、原始作者取样或统计置信区间。</p>",
        f"<p>运行器 <code>{CODE_SHA}</code><br>冻结聚合 <code>{RESULT_SHA}</code></p>",
        f"<p>9次原生静态固有频率计算，独立广义特征值与刚性矩阵最大差{p['parity']:.3e}Hz。"
        "45/45在两档显示范围内；错误的不转换rad/s分支0/45。"
        "Eq21/22是低/高刚度渐近式，不是额外固有模态。</p>",
        "<table><thead><tr><th>曲线</th><th>中心最大相对差</th>"
        "<th>两档显示范围内</th><th>错误rad/s范围内</th></tr></thead><tbody>",
    ]
    for key, label in LABELS.items():
        a = p["summary"][key]
        parts.append(
            f"<tr><td>{label}</td><td>{a['max_abs_relative_difference'] * 100:.5f}%</td>"
            "<td>9/9，9/9</td><td>0/9，0/9</td></tr>"
        )
    parts.append(
        "</tbody></table><h5>三个刚度点代表性比较（Hz）</h5>"
        "<table><thead><tr><th>ks Nm/rad</th><th>曲线</th><th>图中心</th>"
        "<th>0.5pt显示范围</th><th>计算值</th></tr></thead><tbody>"
    )
    for a in p["selected"]:
        lo, hi = a["source_display_intervals_Hz"][0]
        parts.append(
            f"<tr><td>{a['ks_Nm_per_rad']:.0f}</td><td>{LABELS[a['series']]}</td>"
            f"<td>{a['source_center_Hz']:.6f}</td><td>[{lo:.6f}, {hi:.6f}]</td>"
            f"<td>{a['comparison_Hz']:.6f}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>刚性源图中心79.705558Hz，正文79.7Hz；"
        f"原生{p['rigid']:.6f}Hz，差{p['discrepancy']:.6f}Hz。"
        "严格原0.1Hz门槛仍未通过，即使范围包含原生值。"
        "源参数仅约略近似实物，不裁定作者错误。静态图无原始时间采样钟，"
        "不重建曲线/原始记录、不重算闭环物理动力学、无独立硬件验证，"
        "不改变既有四维门槛。</p></section>"
    )
    return "".join(parts)
