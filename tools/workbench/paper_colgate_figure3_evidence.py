"""Additive private Colgate/Brown classic8.7 Fig3 numerical source display."""

import json
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/robot.1994.351077"
HISTORICAL_SHA = "9e0080aebafe987f1573fa719aebe4c757b75df5ec565e270b4a303185a1ec9a"
ENTRY = "benchmarks/classic_colgate_figure4.py"
ENTRY_SHA = "a7778bad00d25bf6dddbaecc15e2fd81e3c7a82a3389fa874fedaa7a3972b5d5"
ENTRYPOINT_SHA = "daa3eba15e326f032f864756ad7325384a1b1230614e7e2960da467900bb3465"
CODE = "benchmarks/classic_colgate_figure3.py"
CODE_SHA = "6aa714bed5ad1853481cb07678c631f80b21a1005397074214c29590043953a4"
CORE = "src/oeal/multiphysics.py"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
PDF_SHA = "7d49a321b762d768ce32530d3a62813fcbbdb9b18e31ae7631dbcf0d050c0ee2"
RESULT_SHA = "db802cbaf489ed39a6de87bf303ea93d3db03b12adb6273a1337b5cc835fbb39"


def load_colgate_figure3_projection(result_path, result_sha, pdf_path, catalog_row):
    require(isinstance(catalog_row, dict), "Colgate canonical row required")
    e, ref = catalog_row.get("entrypoint"), catalog_row.get("cohort_ref")
    require(
        catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "classic36"
        and catalog_row.get("input_policy") == "operator_local"
        and catalog_row.get("entrypoint_sha256") == ENTRYPOINT_SHA
        and catalog_row.get("gates")
        == dict.fromkeys(
            ("algorithm", "native", "publication", "hardware"), "not_evaluated_by_catalog"
        )
        and catalog_row.get("scientific_acceptance") == "not_evaluated"
        and isinstance(ref, dict)
        and ref.get("id") == "8.7"
        and ref.get("group") == "classic"
        and isinstance(e, dict)
        and e.get("path") == ENTRY
        and e.get("module") == "benchmarks.classic_colgate_figure4"
        and e.get("sha256") == ENTRY_SHA
        and document_hash(e) == ENTRYPOINT_SHA,
        "Colgate canonical Fig4 identity differs",
    )
    history = [a for a in classic_inventory()[0] if a.get("id") == "8.7"]
    require(
        len(history) == 1
        and history[0]["source_artifact_sha256"] == PDF_SHA
        and document_hash(history[0]) == HISTORICAL_SHA,
        "Colgate historical source row differs",
    )
    for name, sha in ((ENTRY, ENTRY_SHA), (CODE, CODE_SHA), (CORE, CORE_SHA)):
        require(
            _digest(_file(ROOT, name).read_bytes()) == sha, "Colgate reviewed code/core differs"
        )
    require(result_sha == RESULT_SHA, "exact reviewed Colgate Fig3 aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Colgate Fig3 result differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["doi"].lower() == DOI
        and r["source_sha256"] == PDF_SHA
        and r["core_sha256"] == CORE_SHA
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Colgate Fig3 reviewed result scope differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf
        and pdf.is_file()
        and pdf.stat().st_size == 65606
        and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "Colgate exact original source PDF differs",
    )
    p, q, s = [r[k] for k in ("peak_rows", "trough_rows", "stable_rows")]
    held = [a for a in p + q if not a["calibration"]]
    require(
        (len(p), len(q), len(s)) == (6, 5, 6)
        and [a["calibration"] for a in p] == [True, True, False, False, False, False]
        and [a["calibration"] for a in q] == [True, False, False, False, False]
        and r["held_count"] == len(held) == 8
        and r["held_time_matches"] == sum(a["time_center_in_box"] for a in held) == 5
        and r["held_position_matches"] == sum(a["position_center_in_box"] for a in held) == 0
        and all(a["position_box_rad"][0] > 0 for a in p + s)
        and all(a["position_box_rad"][1] < 0 for a in q)
        and [a["steps"] for a in r["native"]] == [400, 800]
        and q[1]["extremum_column_px"] == 477
        and q[1]["extremum_row_px"] == 245
        and q[1]["threshold_extremum_rows_px"] == [245] * 3
        and q[1]["position_center_in_box"] is False,
        "Colgate held comparison differs",
    )
    return dict(
        report=r,
        pdf_sha=PDF_SHA,
        entry_sha=ENTRY_SHA,
        code_sha=CODE_SHA,
        core_sha=CORE_SHA,
        historical_sha=HISTORICAL_SHA,
        result_sha=result_sha,
    )


def render_local_colgate_figure3(p):
    r = p["report"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Colgate/Brown 1994 经典8.7 · Fig.3 原始位移图形</h4>",
        "<p>新增数值证据，保留原 Fig.4 阻抗范围及单边接触条件仿真。"
        "Fig.3 原文标记稳定/不稳定例子；仅读可分辨晚段位移图形，未取得仪器原始记录。"
        "300dpi固定坐标轴，预定±10px窗口、三阈值80/150/200与两侧退离检验，"
        "检验真峰谷，排除仅侧坡墨迹；时间和位移±3px盒。"
        "此盒不是统计置信区间，未统一传播轴标定不确定性。</p><dl>",
        f"<dt>原PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>历史条目 SHA-256</dt><dd><code>{_h(p['historical_sha'])}</code></dd>",
        f"<dt>原 Fig.4 入口 SHA-256</dt><dd><code>{_h(p['entry_sha'])}</code></dd>",
        f"<dt>补充代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>原生核心 SHA-256</dt><dd><code>{_h(p['core_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        f"<p>两峰时间中心与首峰/谷位移中心标定周期 {r['calibrated_period_s']:.8f}s、"
        f"频率 {r['calibrated_frequency_Hz']:.5f}Hz、"
        f"偏置 {r['calibrated_center_rad']:.8f}rad、幅值 {r['calibrated_amplitude_rad']:.8f}rad。"
        "其余极值不参与标定。第二标定峰只贡献时间，不拟合其幅值。"
        "单谐波只拟合显示特征，而非原完整触觉系统。</p>",
        "<table><thead><tr><th>极值/用途</th><th>源时间秒（中心/盒）</th>"
        "<th>预测时间秒</th><th>源位置rad（中心/盒）</th><th>预测位置rad</th>"
        "</tr></thead><tbody>",
    ]
    for label, key in (("峰", "peak_rows"), ("谷", "trough_rows")):
        for i, a in enumerate(r[key], 1):
            t0, t1 = a["time_box_s"]
            x0, x1 = a["position_box_rad"]
            role = "标定" if a["calibration"] else "留出"
            gt = "盒内" if a["time_center_in_box"] else "未匹配"
            gx = "盒内" if a["position_center_in_box"] else "未匹配"
            parts.append(
                f"<tr><td>{label}{i}/{role}</td><td>{a['time_s']:.5f} [{t0:.5f}, {t1:.5f}]</td>"
                f"<td>{a['predicted_time_s']:.5f} · {gt}</td>"
                f"<td>{a['position_rad']:.6f} [{x0:.6f}, {x1:.6f}]</td>"
                f"<td>{a['predicted_position_rad']:.6f} · {gx}</td></tr>"
            )
    lo, hi = min(r["held_successive_peak_periods_s"]), max(r["held_successive_peak_periods_s"])
    parts.extend(
        [
            "</tbody></table>",
            f"<p>留出时间中心5/8、位移中心0/8；"
            f"后续峰间周期 {lo:.8f}…{hi:.8f}s。"
            "固定单一振荡参考无法覆盖所有源极值，未进行留出重拟合。"
            "六个振荡峰盒均为正位移、五个谷盒均为负位移，"
            "故恒定同侧位置假设不覆盖这些显示点。实际接触门控、力和能量均未知。</p>",
            "<table><thead><tr><th>稳定标注曲线点</th><th>时间 s</th>"
            "<th>源位置 rad（中心/盒）</th></tr></thead><tbody>",
        ]
    )
    for i, a in enumerate(r["stable_rows"], 1):
        lo, hi = a["position_box_rad"]
        parts.append(
            f"<tr><td>{i}</td><td>{a['time_s']:.5f}</td>"
            f"<td>{a['position_rad']:.6f} [{lo:.6f}, {hi:.6f}]</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>稳定标注的六点位移盒亦在正侧；"
            "不证明收敛到零，也不由有限图段证明无限时间不稳定。</p>",
            "<table><thead><tr><th>条件步长</th><th>原生 RK4 步数</th>"
            "<th>独立解析位置误差 rad</th></tr></thead><tbody>",
        ]
    )
    for a in r["native"]:
        parts.append(
            f"<tr><td>{a['step_s'] * 1000:.2f}ms</td><td>{a['steps']}</td>"
            f"<td>{a['position_error_rad']:.6e}</td></tr>"
        )
    q0, q1 = r["source_encoder_quantum_rad"]
    n0, n1 = r["source_candidate_samples_per_calibrated_cycle"]
    parts.extend(
        [
            "</tbody></table>",
            f"<p>1200步条件单谐波参考；源图角度像素 {r['source_graph_pixel_rad']:.8f}rad，"
            f"原文候选8000/900000cpr量化步长 {q0:.8f}/{q1:.8f}rad，"
            f"候选100/1000Hz每拟合周期 {n0:.2f}/{n1:.2f} 点。"
            "未确认Fig.3具体编码器、采样率、握持力、惯量、阻尼和墙刚度。"
            "没有实际接触力、碰撞功、被动性或安全证明，以及真实硬件/科学验收。</p></div>",
        ]
    )
    return "".join(parts)
