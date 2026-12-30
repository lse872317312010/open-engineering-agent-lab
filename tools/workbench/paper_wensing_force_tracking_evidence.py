"""Original Wensing force-display tracking aggregates; not raw acquisitions."""

import json
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/tro.2016.2640183"
ENTRY = "benchmarks/classic_wensing_unilateral.py"
ENTRY_SHA = "515a0cd0ebf72a907bda3f2aee70bad6aa40593b59a81067203919f51bb5d3bc"
CODE = "benchmarks/classic_wensing_force_tracking.py"
CODE_SHA = "a99717fb9ab534af72a5c86229c12e95d09c79b1d32aec259d963c44abb8901e"
RESULT_SHA = "edb29b2a4e2de965f03518a31270120fd8feb2941b0dbce53ce045abc148b54b"
PDF_SHA = "839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4"
PDF_BYTES = 4871537
ALL_METRICS = (
    "abs_error_over_abs_measured_percent",
    "abs_error_over_abs_proprioceptive_percent",
    "rms_over_rms_measured_percent",
    "rms_over_rms_proprioceptive_percent",
)


def load_wensing_force_tracking_projection(result_path, result_sha, pdf_path, catalog_row):
    ref, entry = catalog_row.get("cohort_ref"), catalog_row.get("entrypoint")
    require(
        catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "classic36"
        and catalog_row.get("input_policy") == "operator_local"
        and isinstance(ref, dict)
        and ref.get("id") == "8.2"
        and ref.get("group") == "classic"
        and isinstance(entry, dict)
        and entry.get("path") == ENTRY
        and entry.get("module") == "benchmarks.classic_wensing_unilateral",
        "Wensing prior canonical identity differs",
    )
    require(
        _digest(_file(ROOT, ENTRY).read_bytes()) == ENTRY_SHA == entry.get("sha256"),
        "Wensing prior unilateral code differs",
    )
    require(
        _digest(_file(ROOT, CODE).read_bytes()) == CODE_SHA, "Wensing tracking benchmark differs"
    )
    require(result_sha == RESULT_SHA, "reviewed Wensing force display aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Wensing tracking aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == "10.1109/TRO.2016.2640183"
        and r["source_sha256"] == PDF_SHA
        and r["source"] == "Fig13-15 Table II original author proof page11 visible vector graphics"
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Wensing force display source/acceptance differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf
        and pdf.is_file()
        and pdf.stat().st_size == PDF_BYTES
        and _digest(pdf.read_bytes()) == PDF_SHA,
        "Wensing exact author proof differs",
    )
    rows = r["rows"]
    require(
        len(rows) == 6
        and sum(a["common_piecewise_segments"] for a in rows) == 1748
        and sum(a["native_display_integrator_steps"] for a in rows) == 2042
        and [a["source_table_percent"] for a in rows] == [24.35, 18.20, 27.54, 14.19, 33.52, 22.91]
        and len(r["metric_comparisons"]) == 8,
        "Wensing reviewed tracking conditions differ",
    )
    return dict(
        report=r, pdf_sha=PDF_SHA, entry_sha=ENTRY_SHA, code_sha=CODE_SHA, result_sha=result_sha
    )


def render_local_wensing_force_tracking(p):
    r = p["report"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Wensing 2017 经典8.2 · Fig.13–15 力跟踪显示</h4>",
        "<p>保留原单边接触实验入口及证据；本次分别核验原作者校样 p.11 "
        "三个占空比的蓝色本体力、红色外部测力及灰色评价窗口。"
        "读取原图可见矢量路径与轴刻度，不重构原始采样、不补齐裁剪或空缺。</p><dl>",
        f"<dt>原始 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>既有单边接触代码 SHA-256</dt><dd><code>{_h(p['entry_sha'])}</code></dd>",
        f"<dt>补充代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<h4>真实源图的有限可见区间</h4>",
        "<p>灰色窗口是原文定义的碰撞瞬态后评价阶段。"
        "只有两条路径同时可见且位于灰色窗口才计算，垂向力裁剪缺口不桥接。"
        "以下显示原图的分段线性积分，不是实际传感器同步记录或整步态误差。</p>",
        "<table><thead><tr><th>占空比 / 轴</th><th>共同区间 ms</th><th>两窗口覆盖 %</th>"
        "<th>MAE N</th><th>RMSE N</th><th>原 Table II %</th></tr></thead><tbody>",
    ]
    for a in r["rows"]:
        cov = "/".join(f"{100 * h['visible_coverage']:.3f}" for h in a["hops"])
        s = a["pooled"]
        parts.append(
            f"<tr><td>{a['duty_ratio']:.3f}/{a['axis']}</td><td>{s['common_ms']:.3f}</td>"
            f"<td>{cov}</td><td>{s['MAE_N']:.3f}</td><td>{s['RMSE_N']:.3f}</td>"
            f"<td>{a['source_table_percent']:.2f}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><h4>八种候选归一化与原文百分比的区别</h4>",
            "<p>每个候选取绝对误差积分/对应平均绝对力，或 RMS误差/对应 RMS力，"
            "分母为外部实测或本体估计，汇总为两窗口合并或两窗口百分比等权均值。"
            "这些是检验的候选定义，不是已确认的原作者定义。</p>",
            "<table><thead><tr><th>占空比 / 轴</th><th>原 Table II %</th>"
            "<th>合并 MAE/实测 %</th><th>合并 MAE/本体 %</th>"
            "<th>合并 RMS/实测 %</th><th>合并 RMS/本体 %</th></tr></thead><tbody>",
        ]
    )
    for a in r["rows"]:
        values = "".join(f"<td>{a['pooled'][k]:.3f}</td>" for k in ALL_METRICS)
        parts.append(
            f"<tr><td>{a['duty_ratio']:.3f}/{a['axis']}</td>"
            f"<td>{a['source_table_percent']:.2f}</td>{values}</tr>"
        )
    parts.extend(
        [
            "</tbody></table><table><thead><tr><th>候选</th><th>≤0.5个百分点的比较数/6</th>"
            "<th>最大百分点差</th></tr></thead><tbody>",
        ]
    )
    labels = ("MAE/实测绝对力", "MAE/本体绝对力", "RMS/实测RMS力", "RMS/本体RMS力")
    for agg in ("pooled", "equal_hop_percent"):
        for key, name in zip(ALL_METRICS, labels, strict=True):
            a = r["metric_comparisons"][f"{agg}:{key}"]
            label = ("合并" if agg == "pooled" else "窗口等权") + name
            parts.append(
                f"<tr><td>{label}</td><td>{a['count_within_half_percentage_point']}/6</td>"
                f"<td>{a['max_abs_percentage_point']:.3f}</td></tr>"
            )
    parts.extend(
        [
            "</tbody></table><p>八种候选均无法使全部六项在0.5个百分点内匹配，最多2/6。"
            "原文分母、原始采样权重及绘图裁剪策略未知；0.5个百分点仅是描述比较阈值，"
            "不据此判定作者错误。</p>",
            "<h4>实际数值执行</h4>",
            "<p>1748个共同分段区间，2042个OEAL RK4显示误差累计步。"
            "零交叉切分与独立数值积分核对，不是机器人的动力学模型或控制器运行。"
            "绝对误差积分独立差≤2.843e−14 N·ms；"
            "平方误差原生积分差≤7.276e−12 N²·ms。"
            "<strong>完整原文科学与独立硬件验证未通过。</strong></p></div>",
        ]
    )
    return "".join(parts)
