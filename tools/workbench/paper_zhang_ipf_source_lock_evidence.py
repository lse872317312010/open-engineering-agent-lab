"""Opt-in fixed24 Zhang IPF historical panel; no V1 catalog dependency."""
# ruff: noqa: E501

import json
from pathlib import Path

from benchmarks import zhang_ipf_source_lock as m
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import require

DOI = "10.3390/machines13070573"
HISTORICAL_ROW = "fff65f2dccbe94bc662087a8848a558fe399e85375b91afe7d2104b2e3cea81c"
RESULT_SHA = "411c5340094846fb4955c746f3cec41756c29ad9da504dc01877a38e72c9cf13"
CODE_SHA = "a2afb7bb23564d2d6a3c2ea426e6fc8d837bd231b321212a48e9769f1d37d99a"


def load_zhang_ipf_source_lock_projection(
    result_path, result_sha, pdf_path, correction_path, historical_row
):
    require(
        isinstance(historical_row, dict)
        and historical_row.get("doi") == DOI
        and historical_row.get("group") == "E"
        and historical_row.get("in_fixed_24") == 1
        and document_hash(historical_row) == HISTORICAL_ROW,
        "Zhang IPF canonical historical fixed24 row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Zhang IPF source-lock result required")
    require(m.sha(Path(m.__file__).read_bytes()) == CODE_SHA, "reviewed source-lock runner differs")
    m.verify_source(pdf_path, correction_path)
    guard = m.verify_runtime()
    raw = m.exact(result_path, 9642, RESULT_SHA)
    r = json.loads(raw)
    require(
        m.encode(r) == raw
        and r["schema"] == "oeal.zhang-ipf-source-lock/1"
        and r["doi"] == DOI
        and r["source_pdf_sha256"] == m.SOURCE[0]
        and r["correction_pdf_sha256"] == m.CORRECTION[0]
        and r["correction_doi"] == "10.3390/machines14121507"
        and r["text_pins"] == [m.SOURCE[2], m.CORRECTION[2]]
        and r["runtime_pins"] == m.PINS
        and r["reviewed_base"] == m.BASE
        and r["runner_sha256"] == CODE_SHA
        and r["old_guard"] == guard
        and guard["old_archive_guard_rejected"] is True
        and guard["old_archive_revalidated"] is False
        and r["original_static_pdf_eq8_missing_s"] is True
        and r["separate_correction_applied_in_design"] is True
        and r["table3_literal_gain_conflict_retained"] is True
        and all(
            r[k] is False
            for k in (
                "source_author_electrical_and_load_amplitude_recovered",
                "full_old_history_rerun",
                "source_full_numeric_acceptance",
                "scientific_acceptance",
                "hardware_acceptance",
            )
        ),
        "Zhang IPF source-lock scope differs",
    )
    p = r["bounded_native_prefixes"]
    require(
        [(q["label"], q["law"], q["control_ticks"]) for q in p]
        == [
            ("equal", "ip", 16),
            ("equal", "ipf", 16),
            ("current", "ip", 64),
            ("undervoltage", "ipf", 630),
        ]
        and sum(q["plant_substeps"] for q in p) == 7260
        and all(
            q["no_settling_metric"] and max(q["independent_max_abs"].values()) < 1e-10 for q in p
        )
        and [q["first_active_indices"]["iq_request_a"] for q in p] == [1, 2, 1, 2]
        and p[2]["first_active_indices"]["current_limited"] == 50
        and p[3]["first_active_indices"]["voltage_limited"] == 620
        and len(r["design_witness"]["rejected_designs"]) == 4
        and all(
            q["literal_table3_residual"] > 0.9 and q["coefficient_residual"] < 1e-10
            for q in r["design_witness"]["table3"]
        ),
        "Zhang IPF bounded native or negative witness differs",
    )
    return r


def render_local_zhang_ipf_source_lock(r):
    out = [
        '<section class="local-paper-evidence" data-local-evidence="zhang-ipf-source-lock">',
        "<h4>Zhang 双惯量 IP/IPF · 原文与勘误源锁、现版本原生短前缀（固定24）</h4>",
        "<p>原文 DOI 10.3390/machines13070573 与更正 DOI 10.3390/machines14121507 独立锁定；取得的17页静态原PDF仍缺 Eq8 两个s，2026-12-18单独更正明确恢复。既有Track E按更正多项式设计；Table3仍印刷0.521，对照 Eq30 的1.521523052。</p>",
        f"<p>原文 <code>{m.SOURCE[0]}</code><br>更正 <code>{m.CORRECTION[0]}</code><br>代码 <code>{CODE_SHA}</code><br>聚合 <code>{RESULT_SHA}</code></p>",
        "<p>原Track E旧全历史原生哈希检查仍明确拒绝现运行时，不更改旧guard、不复验旧归档。此独立源锁仅锁定现版原有IP/IPF驱动与依赖，不增V1目录条目；保留之前历史证据。同名frontier Zhang论文不是此DOI。</p>",
        "<table><thead><tr><th>ζ1</th><th>Eq30 Kp/Jm</th><th>Table3字面系数残差</th><th>更正设计系数残差</th></tr></thead><tbody>",
    ]
    for q in r["design_witness"]["table3"]:
        out.append(
            f"<tr><td>{q['zeta1']}</td><td>{q['equation_gains']['kp_nms_per_rad']:.9f}</td><td>{q['literal_table3_residual']:.6f}</td><td>{q['coefficient_residual']:.3e}</td></tr>"
        )
    out += [
        "</tbody></table>",
        "<p>只运行现版本原有合成驱动的4段短前缀，726控制周期/7260积分步。50µs控制、5µs积分，独立检查角差分、积分、滞后、q电流指令、限幅及一拍逆变器延迟；0.75A电流指令限幅和12V欠压保留，不是物理过载试验。无完整恢复指标。</p>",
        "<table><thead><tr><th>条件/算法</th><th>控制周期</th><th>iq指令/施加电压/实际iq首拍</th><th>电流指令/电压限幅首拍</th><th>独立递推最大误差</th></tr></thead><tbody>",
    ]

    def fmt(v):
        return "无" if v is None else str(v)

    for q in r["bounded_native_prefixes"]:
        v = q["first_active_indices"]
        out.append(
            f"<tr><td>{q['label']}/{q['law']}</td><td>{q['control_ticks']}</td><td>{v['iq_request_a']}/{v['held_beta_v']}/{v['iq_a']}</td><td>{fmt(v['current_limited'])}/{fmt(v['voltage_limited'])}</td><td>{max(q['independent_max_abs'].values()):.3e}</td></tr>"
        )
    out += [
        "</tbody></table><p>Table6机械参数、Table7源指标以及0.3s负载事件已确认；原始负载幅值、控制器电气实现、实际时钟和测量原始记录未知。4个无效设计及反号负载反例保留；未重复旧完整历史，不提升论文数值、科学或独立硬件验收。</p></section>"
    ]
    return "".join(out)
