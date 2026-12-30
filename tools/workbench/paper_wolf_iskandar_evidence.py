"""Local, derived-only Wolf/Iskandar motor and reducer evidence display."""

import json
import math
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = "10.1109/icra.2018.8460613"
SOURCE_DOI = "10.1109/ICRA.2018.8460613"
ENTRY = "benchmarks/frontier_wolf_iskandar_friction.py"
MODULE = "benchmarks.frontier_wolf_iskandar_friction"
CODE_SHA = "c46b4dc29d7d694fb81e059165d0b7fe4b5aba3ca80e34c73d3bb200f9e7ad6c"
RESULT_SHA = "27c7be3a3f2fce8bbfc8772ae4802e55a4b801085eb828855e3e15dde152823d"
SOURCE_SHA = "64937dd9a91d42d9fcf4546bdc5801dd3ba5f25d921b6dc321aa27727ee1f408"
MODEL_SHA = "089edd99ee7184c083288e841164f279a8c993fcf40d7f93ed1d457837845dd9"
TRACE_SHA = "64e4e404c698737af14b74a8ee7ccc8ac25bba67fce16619a8f64a204e73afd7"
ROOT = Path(__file__).resolve().parents[2]
PINS = {
    ENTRY: CODE_SHA,
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e"
        "1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
MODES = ("closed_static", "open_endpoint", "history_dependent", "manufacturer_kt")
LABELS = ("闭合静态", "端点未闭合", "方向历史项", "厂商 Kt")


def _finite(x):
    return type(x) in (int, float) and math.isfinite(x)


def _bind(row):
    e = row.get("entrypoint")
    require(
        row.get("doi") == DOI
        and row.get("intake_cohort") == "frontier_dec30"
        and row.get("input_policy") == "bundled"
        and row.get("cohort_ref") is None
        and row.get("source_status") == "indexed_exact_text_transcription"
        and isinstance(e, dict)
        and e.get("path") == ENTRY
        and e.get("module") == MODULE
        and e.get("sha256") == CODE_SHA,
        "reviewed Wolf/Iskandar canonical entry differs",
    )


def _interval(b):
    require(
        isinstance(b, list) and len(b) == 2 and all(_finite(x) for x in b) and b[0] <= b[1],
        "Wolf/Iskandar interval differs",
    )
    return b


def _validate(r):
    require(
        r["paper_doi"] == SOURCE_DOI
        and r["source_url"] == "https://elib.dlr.de/120472/1/dynamic_friction_model.pdf"
        and r["source_status"]
        == "institutional paper PDF visually reviewed online; local bytes unavailable"
        and r["source_transcription_sha256"] == SOURCE_SHA
        and r["model_description_sha256"] == MODEL_SHA
        and r["trace_sha256"] == TRACE_SHA
        and r["native_static_count"] == 1659
        and _finite(r["max_reference_error_Nm"])
        and 0 <= r["max_reference_error_Nm"] < 1e-14
        and r["measured_raw_rows"] == 0
        and r["original_numeric_MSE_reproduced"] is False
        and r["full_dynamic_model_reproduced"] is False
        and r["hardware_acceptance"] is False,
        "Wolf/Iskandar reviewed source or scope differs",
    )
    s = r["source_conditions"]
    require(
        s["motor"] == "ILM85"
        and s["motor_temperature_C"] == 30
        and s["motor_J_kgm2"] == 7.70919e-5
        and s["kt_Nm_per_A"] == 0.1223
        and s["manufacturer_kt_Nm_per_A"] == 0.13
        and s["reducer"] == "CSD25"
        and s["reducer_ratio"] == 80
        and s["reducer_rated_Nm"] == 75
        and s["reducer_temperature_C"] == [24, 27, 30, 35, 40, 45, 50]
        and s["experiments_per_temperature"] == 30
        and s["printed_MSE"] == [1434, 81, 73, 54]
        and s["MSE_units_not_given_in_table"] is True,
        "Wolf/Iskandar source conditions differ",
    )
    cases = r["static_cases"]
    require(len(cases) == 3, "Wolf/Iskandar case inventory differs")
    base_boxes = None
    for i, c in enumerate(cases, 1):
        require(
            c["case"] == i
            and len(c["source_parameters"]) == i + 3
            and len(c["directional_spreads"]) == i + 3
            and all(_finite(v) for v in c["source_parameters"] + c["directional_spreads"])
            and len(c["display_checks"]) == 8
            and c["corner_count"] == (8, 32, 64)[i - 1],
            "Wolf/Iskandar case parameters differ",
        )
        boxes = []
        for d in c["display_checks"]:
            vx = _interval(d["velocity_display"])
            m = _interval(d["measured_display"])
            a = _interval(d["central_sampled_range"])
            b = _interval(d["corner_sampled_range"])
            boxes.append((vx, m))
            # Numeric intersection is a visual compatibility test only.
            require(
                d["central_intersects_display"] is (max(a[0], m[0]) <= min(a[1], m[1]))
                and d["corner_intersects_display"] is (max(b[0], m[0]) <= min(b[1], m[1])),
                "Wolf/Iskandar marker intersection differs",
            )
        if base_boxes is None:
            base_boxes = boxes
        require(boxes == base_boxes, "mismatched marker coordinates")
        require(
            sum(d["central_intersects_display"] for d in c["display_checks"]) == (5, 8, 4)[i - 1]
            and sum(d["corner_intersects_display"] for d in c["display_checks"])
            == (5, 8, 8)[i - 1],
            "Wolf/Iskandar retained matches differ",
        )
    corr = r["synthetic_correlation"]
    require(
        corr["native_products_per_case"] == 8000 and len(corr["cases"]) == 12,
        "Wolf/Iskandar synthetic correlation inventory differs",
    )
    for k, c in enumerate(corr["cases"]):
        expected = MODES[k % 4]
        e, j = c["relative_error"], c["estimated_J"]
        require(
            c["case"] == k // 4 + 1
            and c["mode"] == expected
            and _finite(e)
            and _finite(j)
            and math.isclose(e, j / s["motor_J_kgm2"] - 1.0, abs_tol=1e-14),
            "Wolf/Iskandar correlation identity differs",
        )
        if expected == "closed_static":
            require(abs(e) < 1e-12, "closed static correlation differs")
        elif expected == "open_endpoint":
            require(0.344 < e < 0.346, "endpoint negative differs")
        elif expected == "history_dependent":
            require(0.648 < e < 0.649, "history negative differs")
        else:
            require(math.isclose(e, 0.13 / 0.1223 - 1.0), "motor torque gain negative differs")
    d = r["reducer_display"]
    require(
        d["motor_side"] is True
        and d["near_275rad_s_not_an_exact_shared_velocity"] is True
        and _interval(d["measured_display_24C"]) == [0.243, 0.263]
        and _interval(d["measured_display_50C"]) == [0.103, 0.113]
        and _interval(d["visually_implied_ratio_range"]) == [0.103 / 0.263, 0.113 / 0.243]
        and d["source_reported_ratio"] == 0.42
        and d["ratio_compatible"] is True
        and d["figure10_reported_drop_over_10C_at_100rad_s"] == 0.18
        and d["figure10_holdout_duration_min"] == 23
        and d["no_author_NN_weights_or_measured_arrays"] is True,
        "Wolf/Iskandar reducer display scope differs",
    )
    z = r["printed_eq8_signed_denominator_witness"]
    require(
        z["not_author_dynamic_reproduction"] is True
        and z["sigma0_assumed"] == 1000
        and z["v"] == -10
        and z["dt"] == 1e-5
        and _finite(z["negative_velocity_literal_growth"])
        and _finite(z["magnitude_denominator_relaxation"])
        and math.isclose(z["negative_velocity_literal_growth"], 164.3569871014214)
        and math.isclose(z["magnitude_denominator_relaxation"], 0.006084316934958902),
        "Wolf/Iskandar assumed sign witness differs",
    )
    return r


def load_wolf_iskandar_projection(result_path, result_sha, catalog_row):
    _bind(catalog_row)
    require(result_sha == RESULT_SHA, "reviewed Wolf/Iskandar result digest required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Wolf/Iskandar result bytes differ")

    def unique(items):
        out = {}
        for key, value in items:
            require(key not in out, "duplicate Wolf/Iskandar JSON key")
            out[key] = value
        return out

    value = json.loads(raw, object_pairs_hook=unique)
    require(
        type(value) is dict
        and (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Wolf/Iskandar result",
    )
    _validate(value)
    for name, digest in PINS.items():
        require(
            _digest(_file(ROOT, name).read_bytes()) == digest,
            "reviewed Wolf/Iskandar implementation bytes differ",
        )
    return dict(report=value, result_sha=RESULT_SHA, code_sha=CODE_SHA)


def render_local_wolf_iskandar(p):
    r = p["report"]
    colors = ("#c44d37", "#2679ba", "#358a56")

    def x(v):
        return 48 + 530 * v / 300

    def y(v):
        return 194 - 160 * (v - 0.01) / 0.05

    graph = [
        '<svg viewBox="0 0 620 224" role="img" aria-label="论文图3可见标记区间及条件中心模型">',
        '<text x="8" y="14" font-size="12">ILM85 / 30°C · '
        '灰框＝源图可见读数，彩线＝条件模型区间</text>',
    ]
    for n in (0.02, 0.03, 0.04, 0.05):
        graph.append(
            f'<text x="4" y="{y(n) + 3:.2f}" font-size="10">{n:.2f}</text>'
            f'<line x1="47" y1="{y(n):.2f}" x2="581" y2="{y(n):.2f}" stroke="#ddd"/>'
        )
    for v in (0, 50, 100, 150, 200, 250, 300):
        graph.append(f'<text x="{x(v) - 8:.2f}" y="211" font-size="10">{v}</text>')
    for d in r["static_cases"][0]["display_checks"]:
        lo, hi = d["velocity_display"]
        a, b = d["measured_display"]
        graph.append(
            f'<rect x="{x(lo):.2f}" y="{y(b):.2f}" width="{x(hi) - x(lo):.2f}" '
            f'height="{y(a) - y(b):.2f}" fill="#bbb" fill-opacity=".48" stroke="#888"/>'
        )
    for c, color in zip(r["static_cases"], colors, strict=True):
        for d in c["display_checks"]:
            lo, hi = d["velocity_display"]
            a, b = d["central_sampled_range"]
            xx = x((lo + hi) / 2) + (c["case"] - 2) * 4
            graph.append(
                f'<line x1="{xx:.2f}" x2="{xx:.2f}" y1="{y(a):.2f}" y2="{y(b):.2f}" '
                f'stroke="{color}" stroke-width="3"/>'
            )
    graph.append("</svg>")
    parts = [
        '<div class="panel" data-local-evidence="wolf-iskandar-derived">',
        "<h4>Wolf / Iskandar 2018 · 电机摩擦与减速器温度的独立审计</h4>",
        "<p>已目视核查 DLR 公开论文 PDF、Table II 和图3/9/10，未取得本地原始 PDF "
        "字节与实际时序。源数据展示、静态模型及条件性反例是不同证据层级，不是硬件验收。</p>",
        f"<p>审核代码 <code>{_h(p['code_sha'])}</code><br>"
        f"派生结果 <code>{_h(p['result_sha'])}</code><br>"
        f"方程模型 <code>{MODEL_SHA}</code><br>条件序列 <code>{TRACE_SHA}</code></p>",
        f"<p>ILM85 电机 30°C，1,659 个原生方程计算，独立算术参考最大差 "
        f"{r['max_reference_error_Nm']:.3e} N·m。指数、符号与分数幂为显式外部算术特征；"
        "未实现完整动态摩擦模型。</p>",
        "".join(graph),
        "<p>红色 Case 1；蓝色 Case 2；绿色 Case 3。灰框为目视读数宽区间，"
        "不是原始测量点或仪器置信区间。彩线仅表示相同速度窗中21个采样点的中心模型范围。</p>",
        "<table><thead><tr><th>模型</th><th>中心区间交叠</th><th>参数角点敏感性</th>"
        "<th>原文动态 MSE</th></tr></thead><tbody>",
    ]
    for c, mse in zip(r["static_cases"], r["source_conditions"]["printed_MSE"][1:], strict=True):
        d = c["display_checks"]
        parts.append(
            f"<tr><td>Case {c['case']}</td><td>{sum(v['central_intersects_display'] for v in d)}/8"
            f"</td><td>{sum(v['corner_intersects_display'] for v in d)}/8</td><td>{mse}</td></tr>"
        )
    parts += [
        "</tbody></table><p>原文纯粘性对照 MSE 1434；表中未注明单位。参数跨度是方向差，"
        "并非统计置信区间。图框的静态一致性不能重现或替代原文动态 MSE。</p>",
        "<h5>Eq.6 条件性惯量辨识：96,000 次原生相关乘积</h5>",
        "<p>使用源电机惯量与 Kt 作为合成真值，非原始测量重新辨识。"
        "闭合端点且仅有速度依赖摩擦时抵消成立；比较端点未闭合、方向历史项与 Kt 替换。</p>",
        "<table><thead><tr><th>条件</th><th>Case 1 偏差</th><th>Case 2 偏差</th>"
        "<th>Case 3 偏差</th></tr></thead><tbody>",
    ]
    corr = r["synthetic_correlation"]["cases"]
    for k, label in enumerate(LABELS):
        values = [corr[k + 4 * i]["relative_error"] * 100 for i in range(3)]
        parts.append(
            f"<tr><td>{label}</td>" + "".join(f"<td>{v:.3f}%</td>" for v in values) + "</tr>"
        )
    d, z = r["reducer_display"], r["printed_eq8_signed_denominator_witness"]
    lo, hi = d["visually_implied_ratio_range"]
    parts += [
        "</tbody></table>",
        f"<p>Eq.8 负速度下打印的有符号分母与正幅值分母产生不同局部扰动："
        f"增长 {z['negative_velocity_literal_growth']:.3g} 对衰减 "
        f"{z['magnitude_denominator_relaxation']:.5g}。假设微刚度，不代表作者真实参数"
        "或实现错误；零速度动态分支未纳入。</p>",
        "<h5>CSD25 减速器：独立于电机参数的源图证据</h5>",
        "<p>80:1，额定 75 N·m。图9为电机输入侧摩擦，7个温度点各30次试验。"
        f"24°C 与50°C邻近高速可见实测标记宽区间折算比值 {lo:.3f}–{hi:.3f}，"
        "原文报告42%，区间相容但不是严格同速实测配对。图10另报告约100 rad/s、"
        "23分钟独立实验，10°C温升约18%摩擦下降。缺失原始曲线、减速器拟合系数与神经网络权重；"
        "不将电机 Table II 参数误作减速器参数，不声明原始数值或硬件复现。</p></div>",
    ]
    return "".join(parts)
