"""Bassani derived aggregate display; never reads original archive, PDF or XLSX."""

from pathlib import Path

from tools.workbench.paper_lc_evidence import _h, require
from tools.workbench.paper_wave34_derived import bars, exact_result, near, number, pins

DOI = "10.3390/electronics13173442"
ROOT = Path(__file__).resolve().parents[2]
ENTRY = "benchmarks/frontier_bassani_avc.py"
CODE_SHA = "87c9f6528968d72a1964501503535eca7ae1655e4d52ba519e1ae7e5cc1a5db6"
REVIEWED_RESULT_SHA = "7434d033cd842237209b896cd2b2ea7bf3ab156f746a0ff32a49c7968abd9fb8"
ASSETS = {
    "paper.pdf": "b50bfb1c7a6e2b1faad74115fca61be30ceee5571e071b0c400fdb8f46a0e27a",
    "Data_analysis_650-rpm.xlsx": (
        "f0890718f19ad62d2f73367a67d5f94152d2d7f09daf9df997026d975c1c2d90"
    ),
}
PINS = {
    ENTRY: CODE_SHA,
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899"
        "f574b616df1c7a27f431df3e50542093"
    ),
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82"
        "e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
COMPILER = "3966040859d6253a1197a7d569bf592e5d96eabde1ceeabcbd37bf0e441f2d1c"


def _bind(row):
    e = row.get("entrypoint")
    require(
        row.get("doi") == DOI
        and row.get("input_policy") == "operator_local"
        and row.get("intake_cohort") == "frontier_dec30"
        and row.get("cohort_ref") is None
        and isinstance(e, dict)
        and e.get("path") == ENTRY
        and e.get("module") == "benchmarks.frontier_bassani_avc"
        and e.get("sha256") == CODE_SHA,
        "Bassani canonical DOI/entrypoint differs",
    )


def _validate(r):
    require(
        r["doi"] == DOI
        and r["dataset"] == "10.5281/zenodo.11221063"
        and r["source"]
        == (
            "https://mdpi-res.com/d_attachment/electronics/electronics-13-03442/"
            "article_deploy/electronics-13-03442.pdf"
        )
        and r["asset_sha256"] == ASSETS
        and r["pwm_Hz"] == 10000
        and r["current_bandwidth_Hz"] == 700
        and r["paper_table_label"] == "torque"
        and r["paper_measurement_body"] == "Y-axis acceleration level"
        and r["model_axis_intro"] == "d"
        and r["model_axis_eq16_fig3"] == "q"
        and r["original_closed_loop_acceptance"] is False
        and r["independent_hardware_acceptance"] is False,
        "Bassani source identity, discrepancy or acceptance differs",
    )
    require(
        r["archive"]
        == {
            "size": 821375634,
            "md5": "96e1a9a9c1afb959f34cded6f67512b3",
            "selected_member_crc32": "7ebf5ed8",
            "header_crc32": "07b57e5c",
            "decoded_header_crc32": "afa8f24a",
            "acquired_ranges": [[0, 31], [821310098, 821375633], [32, 262175]],
        },
        "Bassani partial archive provenance differs",
    )
    b = r["workbook"]
    require(
        b["measured_cells"] == 75
        and b["unique_recordings"] == 25
        and b["publisher_center_table_matches"] == 25
        and b["optimal_recording_id"] == 38
        and b["optimum_db_by_band"] == [-1.0, -13.5, -0.5]
        and b["positive_db_cells_by_band"] == [5, 4, 9]
        and b["workbook_axis_label"] == "Vd"
        and b["workbook_band_labels_Hz"] == [771, 782, 793]
        and b["nominal_harmonics_Hz"] == [769.1666666666666, 780.0, 790.8333333333334]
        and b["raw_waveform_replayed"] is False
        and b["workbook_is_processed_summary"] is True,
        "Bassani measured workbook scope differs",
    )
    require(set(r["measured"]) == {"650", "800"}, "Bassani speed inventory differs")
    for rpm, values, counts, best, negative in (
        ("650", [-7.5, -11.5, -13.5, -9, -5], (17, 4, 4), -13.5, 5),
        ("800", [-11, -17.5, -29, -13, -8], (17, 6, 2), -29.0, 1),
    ):
        m = r["measured"][rpm]
        require(
            m["measured_conditions"] == 25
            and m["training_conditions"] == 20
            and m["heldout_conditions"] == 5
            and m["measured_heldout_db"] == values
            and tuple(m[k] for k in ("improves", "unchanged", "worsens")) == counts
            and m["reported_best_db"] == best
            and m["reported_best_k"] == 0.07
            and m["reported_best_phase_rad"] == 0
            and m["unconstrained_holdout_negative_power"] == negative
            and near(m["amplitude_ratio"], 10 ** (best / 20))
            and near(m["wrong_db_as_amplitude_ratio"], 10 ** (best / 10))
            and number(m["closure_error"])
            and m["closure_error"] < 0,
            "Bassani measured fit/negative identity differs",
        )
        predicted = m["predicted_heldout_db"]
        require(
            len(predicted) == 5
            and all(number(v) for v in predicted)
            and all(len(m[k]) == 2 and all(number(v) for v in m[k]) for k in ("h_all", "h_train"))
            and number(m["full_fit_rmse_db"])
            and m["full_fit_rmse_db"] > 1
            and near(
                m["heldout_rmse_db"],
                (sum((a - b) ** 2 for a, b in zip(values, predicted, strict=True)) / 5) ** 0.5,
            ),
            "Bassani holdout error differs",
        )
    n = r["native"]
    require(
        n["compiler_sha"] == COMPILER
        and number(n["compiler_max_modulation"])
        and 0 <= n["compiler_max_modulation"] < 1e-12
        and len(n["rows"]) == 6,
        "Bassani generated controller identity differs",
    )
    for row, expected in zip(
        n["rows"],
        [
            (rpm, axis, order)
            for rpm in (650, 800)
            for axis, order in (("q", 72), ("d", 72), ("q", 288))
        ],
        strict=True,
    ):
        rpm, axis, order = expected
        require(
            (row["rpm"], row["axis"], row["mechanical_order"]) == expected
            and row["ticks"] == 1200
            and row["target_hz"] == rpm * 72 / 60
            and row["generated_hz"] == rpm * order / 60
            and all(
                number(row[k]) and row[k] >= 0
                for k in (
                    "native_exact_max_A",
                    "q_current_at_target_A_per_V",
                    "q_current_at_generated_A_per_V",
                    "exact_steady_q_A_per_V",
                    "steady_q_difference_A_per_V",
                )
            )
            and row["native_exact_max_A"] < 2e-9
            and near(
                row["steady_q_difference_A_per_V"],
                abs(row["q_current_at_generated_A_per_V"] - row["exact_steady_q_A_per_V"]),
            )
            and row["steady_q_difference_A_per_V"] < 1e-4,
            "Bassani native response or clock differs",
        )
    rows = n["rows"]
    for i in (0, 3):
        require(
            rows[i]["q_current_at_target_A_per_V"] > 10 * rows[i + 1]["q_current_at_target_A_per_V"]
            and rows[i + 2]["q_current_at_target_A_per_V"] < 2e-5,
            "Bassani wrong axis/order negative differs",
        )
    return r


def load_bassani_avc_projection(result_path, result_sha, catalog_row):
    _bind(catalog_row)
    r = _validate(exact_result(result_path, result_sha, REVIEWED_RESULT_SHA, indent=None))
    pins(ROOT, PINS)
    return {"report": r, "result_sha": result_sha, "code_sha": CODE_SHA}


def render_local_bassani_avc(p):
    r = p["report"]
    parts = [
        '<div class="panel" data-local-evidence="bassani-avc-derived">',
        "<h4>本地汇总 · Bassani 2024 主动振动抑制 Eq.16/17</h4>",
        "<p>经审核的派生 JSON，显示作者处理后的量测表、独立相量留出反例和原生固定转速"
        "电气扰动。未读取原始 PDF/XLSX/7z/WAV 或重放时域振动数据。</p>",
        f"<p>审核代码 <code>{_h(p['code_sha'])}</code><br>"
        f"审核汇总 <code>{_h(p['result_sha'])}</code><br>"
        f"原文身份 <code>{ASSETS['paper.pdf']}</code><br>"
        f"已核对 650 rpm 工作簿身份 <code>{ASSETS['Data_analysis_650-rpm.xlsx']}</code></p>",
        "<p>Zenodo 10.5281/zenodo.11221063：只获取三个字节范围并验证首个工作簿成员；"
        "821,375,634 B 全档案 MD5 仅来源记录、未重新计算。75 个处理后单元格、"
        "25 个录制编号，650 rpm 中心频带 25 值和 Table 5(a) 一致；800 rpm 只有"
        "出版表。未获取 WAV 或 800 rpm 工作簿。</p>",
        "<p>Vd 与 Eq.16/17、Fig.3 的 q 轴冲突；Sec.1.3 写 d 轴。工作簿频带"
        "771/782/793 Hz 与名义 769.17/780/790.83 Hz 不同。表头 torque、正文"
        "Y 轴加速度量测的歧义不被删除。</p>",
        "<h4>测量汇总与独立相量留出（20 训练 / 5 零相位留出）</h4>",
        "<table><thead><tr><th>rpm</th><th>改善/不变/恶化</th><th>最佳 dB</th>"
        "<th>幅值比</th><th>留出 RMSE dB</th><th>负功率反例</th></tr></thead><tbody>",
    ]
    for rpm, m in r["measured"].items():
        parts.append(
            f"<tr><th>{_h(rpm)}</th><td>{m['improves']}/{m['unchanged']}/{m['worsens']}</td>"
            f"<td>{m['reported_best_db']:g}</td><td>{m['amplitude_ratio']:.6g}</td>"
            f"<td>{m['heldout_rmse_db']:.6g}</td>"
            f"<td>{m['unconstrained_holdout_negative_power']}</td></tr>"
        )
    parts.append("</tbody></table>")
    for rpm, m in r["measured"].items():
        pairs = []
        for k, actual, predicted in zip(
            (0.05, 0.06, 0.07, 0.08, 0.09),
            m["measured_heldout_db"],
            m["predicted_heldout_db"],
            strict=True,
        ):
            pairs += [(f"K={k:.2f} measured", -actual), (f"K={k:.2f} predicted", -predicted)]
        parts.append(bars(f"{rpm} rpm 零相位留出，衰减量 −dB", pairs, "dB"))
    parts += [
        "<p>报告最优为 K=.07，φ=0；650 rpm 两侧频带只有 −1/−0.5 dB。"
        "功率比和幅值比不能混用。无约束拟合产生负功率，条件性相量模型并未"
        "证明原文控制器、真机或闭环稳定。</p>",
        "<h4>原生电气扰动 · 6×1200 保持 · 7200 生成调制样本</h4>",
        "<p>假设各向同性 L=32 μH，R=8.2 mΩ，4 极对数，1 V 条件扰动；"
        "固定转速，非作者调制器电压或实际扭矩。700 Hz 电流环是论文陈述。"
        "错轴/四倍机械阶次反例保留。</p>",
        "<table><thead><tr><th>rpm</th><th>轴/阶次</th><th>目标/生成 Hz</th>"
        "<th>目标 q A/V</th><th>生成 q A/V</th><th>独立保持差 A</th></tr></thead><tbody>",
    ]
    for row in r["native"]["rows"]:
        parts.append(
            f"<tr><th>{row['rpm']}</th><td>{_h(row['axis'])}/{row['mechanical_order']}</td>"
            f"<td>{row['target_hz']:g}/{row['generated_hz']:g}</td>"
            f"<td>{row['q_current_at_target_A_per_V']:.6g}</td>"
            f"<td>{row['q_current_at_generated_A_per_V']:.6g}</td>"
            f"<td>{row['native_exact_max_A']:.3e}</td></tr>"
        )
    parts += [
        "</tbody></table>",
        bars(
            "目标频率 q 电流，正确/错轴/错阶次",
            [
                (
                    f"{row['rpm']} {row['axis']}/{row['mechanical_order']}",
                    row["q_current_at_target_A_per_V"],
                )
                for row in r["native"]["rows"]
            ],
            "A/V",
        ),
        "<p>原论文结果、真实速度环、振动传递、闭环与独立硬件验收未完成。</p></div>",
    ]
    return "".join(parts)
