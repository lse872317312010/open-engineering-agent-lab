"""Private exact-source Maré frequency evidence; aggregate crossing points only."""

import json
from pathlib import Path

from benchmarks import mare_frequency_contract as m
from tools.workbench.paper_lc_evidence import SHA, _digest, _file, _h, require

DOI = m.DOI
ENTRY = "benchmarks/mare_frequency_contract.py"
ENTRY_SHA = "e73c6fe3aa58cbf09bbc3fe524ca64850218b445bf78a19855334e6f7541a323"
ROOT = Path(__file__).resolve().parents[2]
CASES = (
    ("ip_1p3_chart_ratio", "图4比值相乘 · 条件解释"),
    ("ip_1p3_literal_divide", "第7页文字相除 · 负例"),
    ("text_pair_conditional", "第5页分立数值组合 · 诊断"),
    ("chart_gain_candidate", "图形近似候选 · 非勘误"),
)


def load_mare_projection(result_path, result_sha, source_pdf, catalog_row):
    """Bind expected source/benchmark/aggregate result, then independently re-evaluate Eq5/10."""
    require(
        isinstance(result_sha, str) and SHA.fullmatch(result_sha),
        "previously trusted Maré result SHA-256 required",
    )
    require(type(catalog_row) is dict, "canonical Maré catalog row required")
    entry = catalog_row.get("entrypoint")
    require(
        catalog_row.get("doi") == DOI
        and catalog_row.get("input_policy") == "operator_local"
        and type(entry) is dict
        and entry.get("path") == ENTRY
        and entry.get("sha256") == ENTRY_SHA,
        "catalog does not bind reviewed Maré entrypoint",
    )
    code = _file(ROOT, ENTRY)
    require(
        Path(m.__file__).resolve() == code and _digest(code.read_bytes()) == ENTRY_SHA,
        "reviewed Maré benchmark bytes differ",
    )
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Maré result identity differs")
    # This is a bounded analytic check only (not a native solver, virtual
    # prototype, ADC sweep, or author benchmark). Exact canonical re-evaluation
    # rejects even a rehashed edited/duplicate/nonfinite JSON report.
    report = m.run(Path(source_pdf))
    expected = (json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    require(raw == expected, "Maré result differs from exact source analytic re-evaluation")
    require(
        report["doi"] == DOI
        and report["source_pdf_sha256"] == m.PDF_SHA
        and report["source_declared_phase_crossing"]["physical_clock_known"] is False
        and report["source_declared_phase_crossing"]["author_virtual_bench_reproduced"] is False
        and report["native_closed_loop"] is False
        and report["scientific_acceptance"] is False
        and report["hardware_acceptance"] is False,
        "Maré source/run/clock scope differs",
    )
    rows = []
    for key, label in CASES:
        item = report["crossings"][key]
        require(
            item["source_axis"] == m.AXIS
            and item["source_clock"] == m.CLOCK
            and item["physical_frequency_hz"] is None
            and item["source_declared_phase_definition_eligible"] is True
            and item["source_operating_point_identity"] == "conditional_not_exact_author_case"
            and item["phase_crossing_is_half_power"] is False,
            "Maré frequency measure identity differs",
        )
        rows.append((label, item))
    return dict(
        result_sha=result_sha,
        code_sha=ENTRY_SHA,
        source_sha=m.PDF_SHA,
        crossing_code_sha=report["existing_oeal_magnitude_crossing_sha256"],
        cases=rows,
        source_conflict=report["source_conflict"],
        sample_lag=report["sample_lag"],
    )


def _mark(value):
    return "满足" if value else "不满足"


def render_local_mare(p):
    """Aggregate analytic metrics, never a fake time curve or measured frequency sweep."""
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Maré 归一化频域与采样相位</h4>",
        "<p>已核对实际开源出版 PDF、审核代码及可信结果摘要，并重新计算其 "
        "Eq5 与 Eq10 解析量。仅为理想、零扰动、未饱和的 I-P 位置追踪模型；"
        "没有原作者虚拟样机、真实采样时钟、硬件或原论文整体验收。"
        "频率为无量纲 ω/ωₙ，不是 Hz。未记录实际频率扫频曲线，不补造波形。</p>",
        "<dl>",
    ]
    for label, key in (
        ("可信结果", "result_sha"),
        ("原文 PDF", "source_sha"),
        ("审核代码", "code_sha"),
        ("现有 OEAL 幅频交越代码", "crossing_code_sha"),
    ):
        parts.append(f"<dt>{label}摘要</dt><dd><code>{_h(p[key])}</code></dd>")
    parts.append(
        "</dl><h5>三个不可互相代替的频率指标</h5>"
        "<p>原文明确允许用闭环追踪相位 −45° 指标；"
        "该定义可用不代表任一条件工况等同原作者精确实验。"
        "开环单位增益交越才对应本解析模型的相位裕度。</p>"
        '<table><thead><tr><th scope="col">解释</th><th scope="col">ζ / k̄</th>'
        '<th scope="col">闭环 −45°</th><th scope="col">该点幅值 (dB)</th>'
        '<th scope="col">闭环 −3.0103 dB</th>'
        '<th scope="col">开环 0 dB</th><th scope="col">相位裕度 (°)</th>'
        "</tr></thead><tbody>"
    )
    for label, x in p["cases"]:
        parts.append(
            f'<tr><th scope="row">{_h(label)}</th>'
            f"<td>{x['damping']:.3f} / {x['normalized_gain']:.6f}</td>"
            f"<td>{x['tracking_phase_45_omega_bar']:.6f}</td>"
            f"<td>{x['tracking_magnitude_at_phase_45_db']:.6f}</td>"
            f"<td>{x['tracking_half_power_omega_bar']:.6f}</td>"
            f"<td>{x['open_loop_unity_omega_bar']:.6f}</td>"
            f"<td>{x['open_loop_phase_margin_deg']:.3f}</td></tr>"
        )
    c = p["source_conflict"]
    maximum = max(x["existing_grid_max_crossing_difference"] for _, x in p["cases"])
    parts.append(
        "</tbody></table>"
        f"<p>现有 OEAL 幅频交越和独立实多项式根的最大交越差 {maximum:.3e}。"
        f"第7页报告的相位及幅值归一化交越为 {c['reported_ip_1p3_phase']:.4f} / "
        f"{c['reported_ip_1p3_half_power']:.4f}；图4比值相乘获得条件增益 "
        f"{c['page7_chart_gain_product']:.6f}，文字相除则获得 "
        f"{c['page7_literal_gain_division_by_ratio']:.6f}。"
        f"第5页印刷增益 {c['printed_page5_gain_bar']:.3f} 超出图4的增益轴 "
        f"{c['figure4_gain_axis_upper']:.1f} / {c['figure4d_gain_axis_upper']:.1f}。"
        "保留原文冲突和分别标识的候选解释，不擅自更正为作者工况。</p>"
    )
    lag = p["sample_lag"]
    parts.append(
        "<h5>采样与滤波相位预算 · Eq10 / Eq12 / Eq17</h5>"
        "<p>n = fₛ/f 是无量纲采样频率比；下表处理延迟为零。"
        "印刷 Eq17 采用上界 ≤，但由 Eq10 相位随 n 降低可得相反约束。"
        "本表只是原文相位关系验证，不是数字控制器实测时钟。</p>"
        '<table><thead><tr><th scope="col">n</th>'
        '<th scope="col">Eq10 相位滞后 (°)</th><th scope="col">Eq12 近似 (°)</th>'
        '<th scope="col">实际二阶滤波模型幅值 (dB)</th>'
        '<th scope="col">印刷 Eq17</th><th scope="col">推导近似下界</th>'
        '<th scope="col">Eq10 ≤10°</th></tr></thead><tbody>'
    )
    for x in lag["rows"]:
        parts.append(
            f'<tr><th scope="row">{x["sample_ratio"]:.2f}</th>'
            f"<td>{x['printed_eq10_deg']:.6f}</td><td>{x['approx_eq12_deg']:.6f}</td>"
            f"<td>{x['filter_magnitude_db']:.6f}</td>"
            f"<td>{_mark(x['literal_eq17_eligible'])}</td>"
            f"<td>{_mark(x['derived_approx_lower_bound_eligible'])}</td>"
            f"<td>{_mark(x['printed_eq10_within_10deg'])}</td></tr>"
        )
    parts.append(
        "</tbody></table>"
        f"<p>10° 情形：Eq12 近似下界 n≥{lag['derived_eq12_min_ratio']:.2f}，"
        f"但精确印刷 Eq10 下界 n≥{lag['printed_eq10_min_ratio']:.6f}。"
        f"二阶 Butterworth 幅值误差 ≤0.003 dB 的独立计算需 "
        f"n≥{lag['filter_abs_0p003db_min_ratio']:.6f}。"
        "n=17.02 满足印刷 Eq17 却违反10°预算，n=68.08 反之。"
        "不把错误上界作为控制器采样选型证据。</p></div>"
    )
    return "".join(parts)
