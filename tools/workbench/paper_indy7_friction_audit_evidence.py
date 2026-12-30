"""Indy7 derived local evidence, with source table and synthetic holds separated."""

import json
import math
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = "10.3390/s22249708"
ENTRY = "benchmarks/frontier_indy7_friction_audit.py"
MODULE = "benchmarks.frontier_indy7_friction_audit"
CODE_SHA = "258e4bab60c6fdb51cf4f1201a05d456e22d66a9b84c0d50d0d55d4f1e0f6984"
RESULT_SHA = "21435ecf4840529d99c45e2c7d724bc6375c136e6676f4c8e0aa4d811c5c8e81"
PDF_SHA = "5ef1c473926367a753b0c381c8a22fb392dc570d21c8675c17b68e742c23468b"
SOURCE_SHA = "c9f3b4f6abb2dbcb98076fe9b90f3751778a1aed0ff25d717d7aa1e03e23eeb1"
RATIO_SHA = "504e036b28788703bd766799a2c45c7c034d8b239aa0a31b53d5d165197ce3f7"
BRISTLE_SHA = "a04c0b6dbc9ccef97bea1e409cb3648a720e9e119d5ff2a1f916ddb8b94f0c4c"
ROOT = Path(__file__).resolve().parents[2]
PINS = {
    ENTRY: CODE_SHA,
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
SIGMA0 = [16804, 12930, 1820, 1649, 1106, 985]
SIGMA1 = [270, 233, 105, 81, 72, 68]


def _num(v):
    return type(v) in (int, float) and math.isfinite(v)


def _bind(row):
    e = row.get("entrypoint")
    require(row.get("doi") == DOI and row.get("source_status") == "exact_source_pdf_required"
            and row.get("input_policy") == "operator_local"
            and row.get("intake_cohort") == "frontier_dec30" and row.get("cohort_ref") is None
            and isinstance(e, dict) and e.get("path") == ENTRY and e.get("module") == MODULE
            and e.get("sha256") == CODE_SHA, "reviewed Indy7 canonical entry differs")


def _validate(r):
    require(r["paper_doi"] == DOI
            and r["publisher_url"] == "https://www.mdpi.com/1424-8220/22/24/9708"
            and r["source_pdf_url"] == (
                "https://mdpi-res.com/d_attachment/sensors/sensors-22-09708/"
                "article_deploy/sensors-22-09708.pdf")
            and r["source_pdf_sha256"] == PDF_SHA and r["source_pages"] == 21
            and r["source_transcription_sha256"] == SOURCE_SHA
            and r["ratio_model_sha256"] == RATIO_SHA and r["bristle_model_sha256"] == BRISTLE_SHA
            and r["source_a2_rows"] == 58 and r["source_rmse_cases"] == 36
            and r["native_ratio_evaluations"] == 152 and r["source_raw_measurement_rows"] == 0
            and r["source_sample_period_s"] == .00025
            and r["source_sigma0"] == SIGMA0 and r["source_sigma1"] == SIGMA1
            and all(r[k] is False for k in (
                "source_full_dynamics_rerun", "source_temperature_viscous_coefficients_complete",
                "full_paper_acceptance", "hardware_acceptance")),
            "Indy7 source or scope differs")
    a = r["source_table_a2_audit"]
    methods = a["methods"]
    require(len(methods) == 2
            and [v["method"] for v in methods] == ["conventional", "proposed"]
            and [v["displayed_pair_count"] for v in methods] == [58, 58]
            and [v["central_over20"] for v in methods] == [39, 1]
            and [v["definite_over20"] for v in methods] == [39, 1]
            and [v["possible_over20"] for v in methods] == [39, 1]
            and [v["printed_over20"] for v in methods] == [38, 0]
            and [v["percentage_rounding_compatible_nonfloor"] for v in methods] == [54, 53]
            and 31 < methods[0]["median_abs_percent"] < 32
            and 4 < methods[1]["median_abs_percent"] < 5
            and 0 <= a["native_table_reference_max_pp"] < 1e-10
            and 0 <= r["native_rmse_reference_max_pp"] < 1e-10,
            "Indy7 percentage audit inventory differs")
    anomalies = a["rounding_incompatible"]
    require([(v["method"], v["row"], v["display_percent"]) for v in anomalies] == [
        ("conventional", 1, 5.3), ("conventional", 4, 18.04),
        ("conventional", 27, 160.03), ("proposed", 18, .81)],
        "Indy7 anomaly identity differs")
    for v in anomalies:
        lo, hi = v["rounding_interval"]
        mid = v["recomputed_abs_percent"]
        printed = v["display_percent"]
        require(all(_num(x) for x in (lo, hi, mid, printed))
                and 0 <= lo <= mid <= hi and not lo <= printed <= hi,
                "Indy7 anomaly interval differs")
    require(a["direction_incompatible"] == [
        dict(method="proposed", row=18, source_arrow="↓"),
        dict(method="proposed", row=37, source_arrow="↓")]
        and a["displayed_symbolic_equal_pairs"] == [
            ["conventional",22],["proposed",2],["proposed",13],["proposed",22],["proposed",45]],
        "Indy7 direction or symbolic equality inventory differs")
    tab = r["source_table34_audit"]
    require(len(tab) == 2 and [v["temperature"] for v in tab] == ["cold", "hot"]
            and [v["printed_max_percent"] for v in tab] == [78.37,61.64]
            and all(v["all_improved"] is True and v["cases"] == 18
                    and v["rounding_incompatible"] == []
                    and 0 < v["recomputed_min_percent"] <= v["recomputed_max_percent"] < 100
                    and abs(v["recomputed_max_percent"]-v["printed_max_percent"]) < .1
                    for v in tab),
            "Indy7 displayed RMSE comparison differs")
    b = r["conditional_bristle"]
    require(b["native_bristle_hold_ticks"] == 5400
            and b["native_direction_evaluations"] == 216
            and 0 <= b["independent_z_max_rad"] < 1e-12
            and 0 <= b["independent_bristle_torque_max_Nm"] < 1e-10
            and b["euler_unstable_conditional_cases"] == 8
            and abs(b["euler_max_absolute_pole"]-7.402) < 1e-12
            and b["literal_negative_power_cases"] == 54
            and b["odd_extension_negative_power_cases"] == 0
            and b["literal_min_synthetic_power_W"] == -20.,
            "Indy7 synthetic bristle or negative witness differs")
    return r


def load_indy7_projection(result_path, result_sha, source_pdf, catalog_row):
    _bind(catalog_row)
    require(result_sha == RESULT_SHA, "reviewed Indy7 result digest required")
    p = Path(result_path).absolute()
    raw = _file(p.parent,p.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Indy7 derived bytes differ")

    def unique(items):
        out = {}
        for k,v in items:
            require(k not in out, "duplicate Indy7 JSON key")
            out[k] = v
        return out

    r = json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and
            (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode() == raw,
            "noncanonical Indy7 aggregate")
    _validate(r)
    pdf = Path(source_pdf).absolute()
    p = _file(pdf.parent,pdf.name)
    require(p.stat().st_size == 2136116 and _digest(p.read_bytes()) == PDF_SHA,
            "Indy7 PDF bytes differ")
    for name,digest in PINS.items():
        require(_digest(_file(ROOT,name).read_bytes()) == digest,
                "Indy7 implementation bytes differ")
    return dict(report=r,result_sha=RESULT_SHA,code_sha=CODE_SHA)


def render_local_indy7(p):
    r = p["report"]
    a = r["source_table_a2_audit"]
    b = r["conditional_bristle"]
    graph = [
        '<svg viewBox="0 0 580 225" role="img" aria-label="Indy7 温度基参数变化计数">',
        '<text x="8" y="15" font-size="12">变化幅值超过20%（每方法58项；符号相等项仅展示）</text>',
    ]

    def y(v):
        return 180-150*v/40

    for v in (0,10,20,30,40):
        graph.append(f'<text x="4" y="{y(v)+3:.2f}" font-size="10">{v}</text>'
                     f'<line x1="36" x2="574" y1="{y(v)}" y2="{y(v)}" stroke="#ddd"/>')
    for j,v in enumerate(a["methods"]):
        for k,(name,color) in enumerate((("printed_over20","#999"),("central_over20","#2878b5"))):
            count=v[name]
            x=85+260*j+83*k
            graph.append(f'<rect x="{x}" y="{y(count):.2f}" width="65" '
                         f'height="{180-y(count):.2f}" fill="{color}"/>'
                         f'<text x="{x+23}" y="{y(count)-4:.2f}" font-size="11">{count}</text>')
        graph.append(f'<text x="{120+260*j}" y="203" font-size="11">{v["method"]}</text>')
    graph.append('</svg>')
    parts = [
        '<div class="panel" data-local-evidence="indy7-derived">',
        '<h4>Tadese 2022 · Indy7 温度摩擦与动力学参数：原论文表格核对及条件化鬃毛模型</h4>',
        '<p>准确固定21页开放出版原件，解析表2/3/4/A2。仅显示派生汇总、少量核对'
        '异常和源表2的模型参数；未分发原PDF、完整表A2或原始记录。</p>',
        f'<p>源PDF <code>{PDF_SHA}</code><br>审核代码 <code>{_h(p["code_sha"])}</code><br>'
        f'派生结果 <code>{_h(p["result_sha"])}</code><br>比率模型 <code>{RATIO_SHA}</code><br>'
        f'鬃毛模型 <code>{BRISTLE_SHA}</code></p>',
        '<h5>原论文表A2 · 温度变化比例，不是另行辨识</h5>',
        f'<p>冷19–22°C、热40–46°C；每方法58组基参数，连同表3/4共执行152次'
        f'原生比例计算，与 Decimal 最大差 {a["native_table_reference_max_pp"]:.3e} 百分点。'
        '按显示数值算过20%相对变化幅度；四舍五入区间为独立核对假设，不排除截断。</p>',
        "".join(graph),
        '<p>灰＝印刷比例，蓝＝由显示的冷/热参数重新计算。对显示参数采用最近舍入区间，'
        '确定超过20%的计数仍分别为39和1；并非全部低于20%。5组显示同为1e−6的符号值'
        '仅算显示相等，不推断真实参数完全不变。</p>',
        '<table><thead><tr><th>方法</th><th>参数</th><th>印刷幅度 (%)</th>'
        '<th>重算幅度 (%)</th><th>最近舍入可达区间 (%)</th></tr></thead><tbody>',
    ]
    for v in a["rounding_incompatible"]:
        lo,hi=v["rounding_interval"]
        parts.append(f'<tr><td>{v["method"]}</td><td>B{v["row"]}</td>'
                     f'<td>{v["display_percent"]:.2f}</td>'
                     f'<td>{v["recomputed_abs_percent"]:.3f}</td>'
                     f'<td>{lo:.3f}–{hi:.3f}</td></tr>')
    parts += [
        '</tbody></table>',
        '<p>B1 的5.3%与5.382%不符最近舍入，但可能是截断；其余差异也保留，'
        '不推断作者意图或代码错误。拟议方法 B18、B37 的印刷箭头与显示数值方向不符。'
        '拟议方法整体显示计数和中位变化仍较低。</p>',
        '<h5>表3/4 · 原作者报告的实验 RMSE 比较</h5>',
        '<p>36组实验汇总（两温区、各6关节和3轨迹）均改善，所有印刷改善比例'
        '与显示 RMSE 舍入区间相容；作者报告低温最大78.37%，高温61.64%。'
        '这是论文实验汇总，未获得原始力矩轨迹；不是 OEAL 复现的硬件指标。</p>',
        '<h5>表2源参数与条件化原生鬃毛保持</h5>',
        '<table><thead><tr><th>关节</th><th>σ0</th><th>σ1</th></tr></thead><tbody>',
    ]
    for j,(s0,s1) in enumerate(zip(r["source_sigma0"],r["source_sigma1"],strict=True),1):
        parts.append(f'<tr><td>J{j}</td><td>{s0}</td><td>{s1}</td></tr>')
    parts += [
        '</tbody></table>',
        f'<p>采用源表2的6关节参数和0.25 ms间隔；g=1、5、10 N·m、速度±0.2、±1、'
        f'±2 rad/s 均为人为条件。108组各50保持，共 {b["native_bristle_hold_ticks"]:,} '
        f'原生步；独立状态最大差 {b["independent_z_max_rad"]:.3e} rad，力矩差 '
        f'{b["independent_bristle_torque_max_Nm"]:.3e} N·m。'
        '未实现完整温度系数和六关节动力学。</p>',
        '<p>源式12的显式 Euler 反例在8个人为条件下发生极点模大于1，'
        f'最大 {b["euler_max_absolute_pole"]:.3f}；并未认定作者采用 Euler 或实际不稳定。</p>',
        '<p>式14按印刷形式只依赖速度绝对值，式16直接加该项。'
        '人为取黏性幅度2g，对108组稳态速度条件，字面偶函数得到54个负耗散功率，'
        f'最低 {b["literal_min_synthetic_power_W"]:.1f} W；'
        '方向一致奇延拓得到0个。式19拟合的是幅度，不能据此推断作者实际实现。'
        '这不是作者硬件实验，也不是修正原论文的声明。</p>',
        '<p>没有原始测量行、不宣称完整论文或硬件验收。</p>',
        '</div>',
    ]
    return "".join(parts)
