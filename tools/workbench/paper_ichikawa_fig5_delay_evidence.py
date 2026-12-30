"""Private additive Ichikawa Fig5 source common-delay compatibility."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/TIE.2006.870875"
ROW_SHA = "421fdb3b2992f1cddf1fe4ff701abb259d25d6b2fb7edea44226b36db9a3266b"
CATALOG_SHA = "04616551e767efa95c82627830c31cdb357737467528867eb3e69a3785be4c79"
PDF_SHA = "3663a8ca10c4205bcb190a5ce27801d8eaab63f96e0fc63b595a482e44ebd998"
RESULT_SHA = "a7b9c0155e3dd3f97d049a7bad4f609009987d8ed5f22c3f53f913661463c9e2"
BENCH_SHA = "bde9dde1d7eaca1831b645615d000a9df1e04a4dd465d033f34316a8cb347f9c"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
PRIOR_SHA = "b86ce9647f1c914d7314f3bf179eaa12502ee0a3d7ebb1f7d8a24e2f6191a8e7"


def load_ichikawa_fig5_projection(result_path, result_sha, pdf_path, historical_row, catalog_row):
    require(
        isinstance(historical_row, dict)
        and historical_row.get("id") == "3.3"
        and document_hash(historical_row) == ROW_SHA
        and historical_row.get("source_artifact_sha256") == PDF_SHA
        and isinstance(catalog_row, dict)
        and document_hash(catalog_row) == CATALOG_SHA,
        "Ichikawa canonical classic3.3 identities differ",
    )
    require(result_sha == RESULT_SHA, "reviewed Ichikawa Fig5 aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Ichikawa aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["source_pdf_sha256"] == PDF_SHA
        and r["benchmark_sha256"] == BENCH_SHA
        and r["core_sha256"] == CORE_SHA
        and r["source_delay_s"] is None
        and r["source_error_sign_unknown"] is True
        and r["source_native_data_available"] is False
        and r["source_observer_implementation_reproduced"] is False
        and r["scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Ichikawa result scope differs",
    )
    for name, digest in (
        ("benchmarks/classic_ichikawa_fig5_delay.py", BENCH_SHA),
        ("benchmarks/classic_ichikawa_spm_fig10.py", PRIOR_SHA),
        ("src/oeal/multiphysics.py", CORE_SHA),
    ):
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Ichikawa code differs")
    p = Path(pdf_path).absolute()
    pdf = _file(p.parent, p.name).read_bytes()
    require(
        p.resolve() == p
        and len(pdf) == 274133
        and pdf.startswith(b"%PDF-")
        and _digest(pdf) == PDF_SHA,
        "Ichikawa exact unlinked source required",
    )
    return r


def _span(v):
    return "…".join(f"{x:.5f}".rstrip("0").rstrip(".") for x in v)


def render_local_ichikawa_fig5(r):
    labels = {
        "low_train": "低速标定",
        "rise": "升速留出",
        "high_first": "高速留出1",
        "high_second": "高速留出2",
        "fall": "降速留出",
        "low_held": "低速留出",
    }
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Ichikawa 2006 经典3.3 · Fig.5 速度/位置误差条件时延</h4>",
        "<p>保留既有 Fig.4 位置、Fig.6/7/10 SPM、Fig.8/9 IPM 与 Fig.11 滤波证据。"
        "原 Fig.5 为 SPMSM 500→1000→500rpm，Table II 极对数2、5kHz PWM、200µs采样。"
        "本补充不是作者 EEMF/PI 观察器重建。</p><dl>",
    ]
    for label, sha in (
        ("历史条目", ROW_SHA),
        ("既有目录项", CATALOG_SHA),
        ("机构PDF", PDF_SHA),
        ("补充代码", BENCH_SHA),
        ("原生核心", CORE_SHA),
        ("聚合结果", RESULT_SHA),
    ):
        parts.append(f"<dt>{label} SHA-256</dt><dd><code>{_h(sha)}</code></dd>")
    parts.append("</dl><p>估计速度绘图向下偏移 200rpm，不是实际估计误差；两稳态的图中间距分别为 ")
    parts.append(" / ".join(_span(x["pixel_difference"]) for x in r["source_display_offset"]))
    parts.append(
        " px；忽略偏移的 +200rpm 错误候选与误差显示重合 "
        f"{r['wrong_offset_speed_overlap_count']}/6。</p>"
    )
    parts.append(
        "<table><thead><tr><th>窗口</th><th>条件转速 rpm</th><th>源速度误差 rpm</th>"
        "<th>源电角误差 °</th></tr></thead><tbody>"
    )
    for row in r["rows"]:
        parts.append(
            f"<tr><td>{labels[row['window']]}</td>"
            f"<td>{_span(row['conditional_speed_rpm'])}</td>"
            f"<td>{_span(row['speed_error_rpm'])}</td>"
            f"<td>{_span(row['electrical_angle_error_deg'])}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>图形墨迹与刻度各±2px，不是传感器置信区间。"
        "条件纯机械时延 τ、名义线性 ±250rpm/s、恒定电角偏差可能存在；"
        "符号未知。以首个低速窗口标定偏差，其他五窗口留出。"
        "条件名义稳态对比给出 |τ|≤"
        f"{r['nominal_common_delay_upper_s_with_constant_bias'] * 1000:.5f}ms，"
        "不是实际源时延估计。</p>"
    )
    parts.append(
        "<table><thead><tr><th>200µs 拍数</th><th>符号</th>"
        "<th>速度重合</th><th>无偏差电角重合</th>"
        "<th>逐窗口留出重合</th><th>全部窗口同一偏差 °</th></tr></thead><tbody>"
    )
    for c in r["cases"]:
        checks = c["checks"]
        joint = c["common_bias_all_windows_deg"]
        parts.append(
            f"<tr><td>{c['delay_ticks']}</td><td>{c['sign']:+d}</td>"
            f"<td>{sum(x['speed_overlap'] for x in checks)}/6</td>"
            f"<td>{sum(x['uncompensated_angle_overlap'] for x in checks)}/6</td>"
            f"<td>{sum(x['calibrated_angle_overlap'] for x in checks[1:])}/5</td>"
            f"<td>{_span(joint) if joint is not None else '无公共偏差（失败）'}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>正号 10 拍逐窗口留出 5/5，但无同一个偏差满足全部窗口。"
        "两符号 10/25/50 拍均失败；0/1/3/5 拍仅为条件兼容，不识别真实时延。"
        f"两网格原生 RK4 {r['native_steps']} 步；独立二次积分最大电角误差 "
        f"{r['native_independent_angle_error_deg']:.6g}°，速度残差 "
        f"{r['native_independent_speed_error_rpm']:.6g}rpm。"
        "源观察器内部实现、同步原始数据、电角初始偏差与符号未知；"
        "无完整科学/硬件验收。</p></div>"
    )
    return "".join(parts)
