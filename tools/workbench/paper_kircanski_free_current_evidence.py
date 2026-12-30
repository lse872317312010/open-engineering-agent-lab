"""Original Kircanski Fig15/16 local current/velocity supplement."""

import json
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1177/027836499701600207"
ENTRY = "benchmarks/classic_kircanski_fig14.py"
ENTRY_SHA = "011bcbec7be13540cb98e83b7734b252df46139aef5c5e6ceb5c4b34d6042eea"
CODE = "benchmarks/classic_kircanski_free_current.py"
CODE_SHA = "d511d83db35859700cc658dcd95f4765d2873e24968939cb2d1063818591a0a3"
RESULT_SHA = "dbade06dfc096b374eb91424d40c2e118add848adb881136ee1f817f6dab26cd"
PDF_SHA = "8c6b837c727dfae9ad005ba7f00b4d56cf3e84de5b38713d5d15921b99de76c6"


def load_kircanski_free_current_projection(result_path, result_sha, pdf_path, catalog_row):
    ref, entry = catalog_row.get("cohort_ref"), catalog_row.get("entrypoint")
    require(
        catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "classic36"
        and catalog_row.get("input_policy") == "operator_local"
        and isinstance(ref, dict)
        and ref.get("id") == "7.4"
        and ref.get("group") == "classic"
        and isinstance(entry, dict)
        and entry.get("path") == ENTRY
        and entry.get("module") == "benchmarks.classic_kircanski_fig14",
        "Kircanski canonical Fig14 identity differs",
    )
    require(
        _digest(_file(ROOT, ENTRY).read_bytes()) == ENTRY_SHA == entry.get("sha256"),
        "Kircanski prior Fig14 code differs",
    )
    require(
        _digest(_file(ROOT, CODE).read_bytes()) == CODE_SHA, "Kircanski current supplement differs"
    )
    require(result_sha == RESULT_SHA, "reviewed Kircanski current aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Kircanski aggregate bytes differ")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw
        and r["source_sha256"] == PDF_SHA
        and r["source"] == "Kircanski 1997 Fig15/16 Eq1/2 p225,p231-232,p235"
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Kircanski source/acceptance differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "Kircanski exact source differs",
    )
    rows = r["rows"]
    require(
        len(rows) == 5
        and sum(a["native_steps"] for a in rows) == 120000
        and [a["calibration"] for a in rows] == [True] * 3 + [False] * 2
        and [a["interval_overlap"] for a in rows] == [True] * 3 + [False] * 2
        and rows[3]["training_corner_sampled_range_overlaps"] is True
        and rows[4]["training_corner_sampled_range_overlaps"] is False
        and len(r["voltage_ratio_nonidentifiability"]) == 3,
        "Kircanski reviewed conditions differ",
    )
    return dict(
        report=r, pdf_sha=PDF_SHA, entry_sha=ENTRY_SHA, code_sha=CODE_SHA, result_sha=result_sha
    )


def render_local_kircanski_free_current(p):
    r = p["report"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Kircanski 1997 经典7.4 · Fig.15/16 电流与自由速度补充</h4>",
        "<p>绑定原 Fig.14 频响审计及原刚度证据，不替换它们。原文 Fig.15 的位置曲线双列斜率"
        "与 Fig.16 电流大段中位数分开读图；不是同步原始数据。"
        "图示误差箱为±3°/s与±0.06A，不是传感器误差，也不包含尖峰波形精度。</p><dl>",
        f"<dt>原始 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>原 Fig.14 入口 SHA-256</dt><dd><code>{_h(p['entry_sha'])}</code></dd>",
        f"<dt>补充代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<p>源参数 Bmw=.00064 Nm/(rad/s)、Jmw=8e−6 kg·m²、Jc=.013 kg·m²、N=50。"
        "刚性自由等效模型忽略真实谐波传动弹性，用 J=Jmw+Jc/(N+1)²，图示速度为转子/N。"
        "只用低三组拟合有效 Kt=.08597 Nm/A、正向等效摩擦=.04556 Nm，"
        "不是原电机参数。原波发生器正向摩擦=.008 Nm 单独比较。"
        "条件实验使用常值读图电流而非原阶跃电流时序。</p>",
        "<table><thead><tr><th>命令 A</th><th>源电流 A</th><th>源电流区间 A</th>"
        "<th>源速度 °/s</th><th>源速度区间 °/s</th><th>原生预测 °/s</th>"
        "<th>固定拟合区间 °/s</th><th>用途/交叠</th></tr></thead><tbody>",
    ]

    def span(values, precision=3):
        return "–".join(f"{v:.{precision}f}" for v in values)

    for a in r["rows"]:
        parts.append(
            f"<tr><td>{a['command_A']:.1f}</td><td>{a['source_current_A']:.4f}</td>"
            f"<td>{span(a['source_current_interval_A'], 4)}</td>"
            f"<td>{a['source_speed_deg_s']:.3f}</td><td>{span(a['source_speed_interval_deg_s'])}</td>"
            f"<td>{a['native_speed_deg_s']:.3f}</td><td>{span(a['native_speed_interval_deg_s'])}</td>"
            f"<td>{'标定' if a['calibration'] else '留出'} / "
            f"{'有交叠' if a['interval_overlap'] else '无交叠'}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>固定拟合两组高电流留出均无交叠。"
            "再取低三组误差箱64组角点及留出电流两端，共128种离散组合/组，"
            "不是完整连续区间优化。不能由固定拟合的失败直接断言源模型错误。</p>",
            "<table><thead><tr><th>留出命令 A</th><th>训练角点预测范围 °/s</th>"
            "<th>源速度箱 °/s</th><th>结果</th></tr></thead><tbody>",
        ]
    )
    for a in r["rows"][3:]:
        label = (
            "采样范围有交叠，歧义"
            if a["training_corner_sampled_range_overlaps"]
            else "采样范围无交叠"
        )
        parts.append(
            f"<tr><td>{a['command_A']:.1f}</td>"
            f"<td>{span(a['training_corner_sampled_speed_range_deg_s'])}</td>"
            f"<td>{span(a['source_speed_interval_deg_s'])}</td>"
            f"<td>{label}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><h4>Eq.1 电压限制参数不可唯一辨识</h4>",
            "<p>源文字3A→约2.6A（超过250°/s）。三个正比值假设都匹配同一读图饱和值，"
            "但不同的限流起点和空载速度说明不能从此点唯一恢复 Us、Kb、Rm。"
            "在各自构造的超速条件，原式绝对值限制为负，无可行电流；"
            "独立的理想有符号稳态电压约束仍允许负电流。非实际再生控制器或真机超速实验。</p>",
            "<table><thead><tr><th>Us/Rm A</th><th>Kb/Rm A/(rad/s)</th><th>同一点电流 A</th>"
            "<th>限流起点 °/s</th><th>空载 °/s</th><th>字面上限 A</th>"
            "<th>理想有符号区间 A</th></tr></thead><tbody>",
        ]
    )
    for a in r["voltage_ratio_nonidentifiability"]:
        parts.append(
            f"<tr><td>{a['Us_over_R_A']:.3f}</td><td>{a['Kb_over_R_A_per_rad_s']:.3f}</td>"
            f"<td>{a['source_point_cap_A']:.3f}</td>"
            f"<td>{a['saturation_start_output_deg_s']:.3f}</td><td>{a['no_load_output_deg_s']:.3f}</td>"
            f"<td>{a['literal_abs_cap_A']:.3f}</td><td>{span(a['signed_feasible_A'])}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>120000 原生RK4步（每点4个常值电流分支），"
            f"独立指数响应最大差 {max(a['native_exact_max_rad_s'] for a in r['rows']):.3e} rad/s。"
            "真实电流、速度同步原件、参数及耦合传动/再生限制未识别；"
            "<strong>完整原文科学及独立硬件门槛未通过。</strong></p></div>",
        ]
    )
    return "".join(parts)
