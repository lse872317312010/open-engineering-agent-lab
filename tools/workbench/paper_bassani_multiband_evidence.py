"""Private exact Bassani multiband aggregate; processed data and static checks only."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/electronics13173442"
ROW_SHA = "d70edda5f6d4cd248f7eaa0ff1369ab98c733e7b995e8389634b2bb18e710f97"
MANIFEST_SHA = "6d71ba45d3313410fd15b3e26f73b1e93d06793db06f19f73bfd7301adb6d2ce"
RESULT_SHA = "26859e8d980ae5362fecfaa0e7ae9dd1d487f7ab2ac7267f7c34b8a190885540"
RESULT_BYTES = 22705
CODE_SHA = "7fbaf76aea70349b210ba4c19ec1649843562dab10bc941929d3ee3569fc1297"
ENTRY = "benchmarks/bassani_multiband_scope.py"
ASSETS = {
    "Data_analysis_650-rpm.xlsx": (
        "f0890718f19ad62d2f73367a67d5f94152d2d7f09daf9df997026d975c1c2d90"
    ),
    "paper.pdf": "b50bfb1c7a6e2b1faad74115fca61be30ceee5571e071b0c400fdb8f46a0e27a",
}
PINS = {
    "benchmarks/frontier_bassani_avc.py": (
        "87c9f6528968d72a1964501503535eca7ae1655e4d52ba519e1ae7e5cc1a5db6"
    ),
    "benchmarks/frontier_qu_double_position.py": (
        "f5d2995dd5b9b3b5ddc3bcdfc32d18fefea69aa83a62ffd43e4429d413b79917"
    ),
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}


def _aggregate(r):
    s = r["multiband_selection"]
    require(
        r["doi"] == DOI
        and r["source_asset_sha256"] == ASSETS
        and r["code_dependencies"] == PINS
        and r["runner_sha256"] == CODE_SHA
        and r["runtime"] == {"numpy": "2.3.5", "pymupdf": "1.26.6"}
        and r["paired_grid_conditions"] == 25
        and r["workbook_measured_processed_cells"] == 75
        and r["workbook_band_labels_Hz"] == [771, 782, 793]
        and r["workbook_axis_label"] == "Vd"
        and r["display_margin_db"] == 0.25
        and r["source_same_recording_sideband_ids_verified"] is False
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Bassani reviewed source or scope differs",
    )
    require(
        s["center_best_record_ids"] == s["equal_baseline_best_record_ids"] == [38]
        and s["minimax_record_ids"] == [39]
        and s["pareto_record_ids"] == [48, 38, 39, 55, 44, 45]
        and len(s["not_definitely_dominated_with_margin_record_ids"]) == 13
        and s["guaranteed_all_three_with_margin"] == 9
        and s["possible_worsening_with_margin"] == 16
        and s["weight_lattice_points"] == 231
        and s["native_static_mixture_evaluations"] == 5775
        and s["independent_power_ratio_error"] < 1e-12
        and [a["record_id"] for a in r["selected_source_conditions"]] == [38, 39]
        and len(r["derived_grid"]) == 25
        and [(a["rpm"], a["order"]) for a in r["figure11_selected_peak_windows"]]
        == [(rpm, order) for rpm in (650, 800) for order in (71, 72, 73)]
        and [a["rpm"] for a in r["table6"]] == [650, 800]
        and [a["printed_target_in_peak_delta_display_box"] for a in r["table6"]] == [False, True]
        and all(
            a["printed_target_in_fixed_off_peak_sensitivity"]
            and not a["directly_calibrated_peak_or_rms_compatible"]
            for a in r["table6"]
        ),
        "Bassani selection or negative evidence differs",
    )
    return {
        "selection": s,
        "selected": r["selected_source_conditions"],
        "windows": r["figure11_selected_peak_windows"],
        "tables": r["table6"],
    }


def load_bassani_multiband_projection(
    result_path, result_sha, source_root, catalog_row, manifest_row
):
    require(
        type(catalog_row) is dict
        and document_hash(catalog_row) == ROW_SHA
        and type(manifest_row) is dict
        and document_hash(manifest_row) == MANIFEST_SHA,
        "canonical Bassani catalog or manifest row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Bassani multiband aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(
        len(raw) == RESULT_BYTES and _digest(raw) == RESULT_SHA, "Bassani aggregate bytes differ"
    )
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Bassani aggregate",
    )
    root = Path(source_root).absolute()
    require(root.resolve() == root and root.is_dir(), "canonical private Bassani source required")
    for name, size in (("paper.pdf", 4485997), ("Data_analysis_650-rpm.xlsx", 28708)):
        f = root / name
        require(
            f.is_file()
            and f.resolve() == f
            and f.stat().st_size == size
            and _digest(f.read_bytes()) == ASSETS[name],
            "Bassani source asset differs",
        )
    for name, digest in (PINS | {ENTRY: CODE_SHA}).items():
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Bassani exact code pin differs")
    return _aggregate(r)


def render_local_bassani_multiband(p):
    s = p["selection"]
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="bassani-multiband">',
        "<h4>Bassani · Fig11 / Table6 多频带原始处理结果与条件功率比较</h4>",
        "<p>精确论文PDF及650 rpm原作者处理工作簿；25组参数网格配对、75个处理单元，"
        "中心频带记录编号明确，侧带同一记录编号和共同原始基线未核实。"
        "工作簿标771/782/793 Hz，名义71/72/73阶769.167/780/790.833 Hz；"
        "工作簿Vd与论文Eq16 q轴不同，未裁定。"
        "仅展示选择性聚合，不展示工作簿全表、原始WAV或图线。</p>",
        f"<p>运行器 <code>{CODE_SHA}</code><br>冻结聚合 <code>{RESULT_SHA}</code></p>",
        "<p>功率比10^(dB/10)，幅值/RMS比10^(dB/20)。"
        "条件假设互不重叠的可比频带功率及非负归一化基线权重。"
        "中心/等权功率最佳38，最小最坏频带39；6个精确Pareto，"
        "±0.25dB独立显示敏感度下13个不确定支配、9个保证三带同时下降、"
        "16个可能有增加；显示容差不是统计置信区间。"
        "231个假设权重点×25组＝5,775次原生静态算术，"
        f"独立误差{s['independent_power_ratio_error']:.3e}；"
        "权重点获胜次数不是概率，真实权重不可辨识。非物理动力学仿真。</p>",
        "<table><thead><tr><th>候选编号</th><th>K / 相位rad</th><th>三带dB</th>"
        "<th>最坏dB</th><th>等权功率dB</th><th>假设权重获胜次数</th></tr></thead><tbody>",
    ]
    for a in p["selected"]:
        levels = " / ".join(f"{x:.1f}" for x in a["displayed_db"])
        parts.append(
            f"<tr><td>{a['record_id']}</td><td>{a['k']:.2f} / {a['phase_rad']:.2f}</td>"
            f"<td>{levels}</td><td>{a['worst_db']:.1f}</td>"
            f"<td>{a['equal_baseline_power_db']:.6f}</td>"
            f"<td>{a['hypothetical_simplex_winner_count']}</td></tr>"
        )
    parts.append(
        "</tbody></table><h5>Fig11 源图条件读数</h5><p>六个±0.4转频窗口，"
        "对数频轴、刻度线性替代及±0.5pt显示敏感度；分别取峰与固定频率并非同一指标。"
        "Hann 2^16点、75%重叠、48kHz，频率分辨率0.732422Hz；"
        "未恢复原始FFT、全谱或采样相位。</p>"
        "<table><thead><tr><th>rpm/阶</th><th>分别峰值差dB</th><th>显示区间dB</th>"
        "<th>固定名义频率差dB</th><th>固定off峰频率差dB</th></tr></thead><tbody>"
    )
    for a in p["windows"]:
        lo, hi = a["peak_delta_display_box_db"]
        parts.append(
            f"<tr><td>{a['rpm']} / {a['order']}</td>"
            f"<td>{a['peak_to_peak_delta_db']:.3f}</td><td>[{lo:.3f}, {hi:.3f}]</td>"
            f"<td>{a['fixed_nominal_coordinate_delta_db']:.3f}</td>"
            f"<td>{a['fixed_off_peak_coordinate_delta_db']:.3f}</td></tr>"
        )
    parts.append(
        "</tbody></table><h5>Table6 8Hz–1kHz整体RMS条件能量账</h5>"
        "<p>650 rpm印刷目标−13.5dB不在分别峰值差区间，但在固定off峰频率"
        "显示区间[-13.793, -9.167]dB内；800 rpm印刷−29dB在分别峰值差区间。"
        "在共同参考与幅值口径且谐波包含于整体频带的条件下，图线绝对标度直接"
        "解释为谱峰或RMS均不兼容；标度未识别，不判论文错误。</p>"
        "<table><thead><tr><th>rpm</th><th>整体off/on dB</th>"
        "<th>整体功率比/RMS比</th><th>其余功率不变时目标基线份额</th>"
        "</tr></thead><tbody>"
    )
    for a in p["tables"]:
        parts.append(
            f"<tr><td>{a['rpm']}</td><td>{a['overall_off_db']:.1f}/{a['overall_on_db']:.1f}</td>"
            f"<td>{a['overall_power_ratio']:.6f}/{a['overall_RMS_ratio']:.6f}</td>"
            f"<td>{a['unchanged_remainder_conditional_target_baseline_fraction']:.6f}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>条件份额依赖其余频带功率不变，非实测目标份额；"
        "改变其余功率可由多个份额得到相同整体RMS。无800rpm工作簿、原始WAV、"
        "机械传递函数、完整控制器或硬件重新验证。不改原目录状态。</p></section>"
    )
    return "".join(parts)
