"""Source Fig9(c) pole arc supplement, not original field simulation."""

import json
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/60.900501"
ENTRY = "benchmarks/classic_zhu_source_skew.py"
ENTRY_SHA = "63c0e6f06d53451d4bfeba2ae15fc5fbbe3905c627cb6d2db8539910b37b88e4"
CODE = "benchmarks/classic_zhu_pole_arc.py"
CODE_SHA = "a39203dab7eac3a846faa7cb959b25db704dbf9f41454c27b69573d48509befa"
RESULT_SHA = "323496dbe01af70c8fe0f10fc765c4ad5e776b05ece0915437821fff54ff3b23"
PDF_SHA = "0b0d96cee6828b13c12757af3fca65808f3d6fafd069be89e3a1683adfde95db"


def load_zhu_pole_arc_projection(result_path, result_sha, pdf_path, catalog_row):
    ref, entry = catalog_row.get("cohort_ref"), catalog_row.get("entrypoint")
    require(
        catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "classic36"
        and catalog_row.get("input_policy") == "operator_local"
        and isinstance(ref, dict)
        and ref.get("id") == "4.4"
        and ref.get("group") == "classic"
        and isinstance(entry, dict)
        and entry.get("path") == ENTRY
        and entry.get("module") == "benchmarks.classic_zhu_source_skew",
        "Zhu canonical skew identity differs",
    )
    require(
        _digest(_file(ROOT, ENTRY).read_bytes()) == ENTRY_SHA == entry.get("sha256"),
        "Zhu canonical skew implementation differs",
    )
    require(_digest(_file(ROOT, CODE).read_bytes()) == CODE_SHA, "Zhu pole arc benchmark differs")
    require(result_sha == RESULT_SHA, "reviewed Zhu pole arc aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Zhu pole arc aggregate identity differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["source"] == "Eq4/5 TableIII Fig9(c) 9/8, first quarter"
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Zhu pole arc source scope differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "Zhu exact original PDF differs",
    )
    rows = r["rows"]
    require(
        len(rows) == 2
        and len(r["source_display"]) == 7
        and sum(a["generated_samples"] for row in rows for a in row["records"]) == 2814
        and [a["interval_overlap"] for a in rows[0]["records"]] == [True] * 5 + [False] * 2
        and [a["interval_overlap"] for a in rows[1]["records"]] == [True] + [False] * 6,
        "Zhu reviewed displayed cases differ",
    )
    return dict(
        report=r, pdf_sha=PDF_SHA, entry_sha=ENTRY_SHA, code_sha=CODE_SHA, result_sha=result_sha
    )


def render_local_zhu_pole_arc(p):
    r = p["report"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Zhu/Howe 2000 经典4.4 · Fig.9(c) 极弧系数补充</h4>",
        "<p>原 Fig.10/11 斜槽斜极审计及目录入口不变。核验同一原文 PDF p.409–410 "
        "Eq.4/5、Table III、Fig.9(c) 的9槽8极七条分析显示曲线，"
        "不是作者原始磁场有限元计算或硬件数据。</p><dl>",
        f"<dt>原始 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>原斜极入口 SHA-256</dt><dd><code>{_h(p['entry_sha'])}</code></dd>",
        f"<dt>补充代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<p>Eq.4 理想最优 α=(N−k₁)/N，N=lcm(槽,极)/极数；"
        "原 Table III 9/8、6/4、12/4 分别有8、2、2个内部最优点。"
        "Fig.9(c) α=.913近零曲线对应原 Eq.5 的 k₂=.024111，位于原文典型.01–.03。"
        "此处仅用该近零标签冻结移位，再用 α=.86 单个四分之一周期扭矩拟合增益，"
        "并独立拟合无边缘磁通修正的比较分支。"
        "候选窗函数 −sin(πN(α−k₂)) 是理想矩形有限谐波幅值，"
        "不是作者二维边缘磁通模型。</p>",
        "<table><thead><tr><th>原文极弧</th><th>源显示四分之一扭矩 Nm</th>"
        "<th>读图区间 Nm</th><th>移位模型 Nm/匹配</th><th>零移位 Nm/匹配</th>"
        "<th>移位分支用途</th></tr></thead><tbody>",
    ]
    for left, right in zip(r["rows"][0]["records"], r["rows"][1]["records"], strict=True):
        lo, hi = left["source_interval_Nm"]
        use = {"calibration": "标定", "crossing_anchor": "近零锚点", "held": "留出"}[
            left["purpose"]
        ]
        a = "是" if left["interval_overlap"] else "否"
        b = "是" if right["interval_overlap"] else "否"
        parts.append(
            f"<tr><td>{left['alpha']:.3f}</td><td>{left['source_torque_Nm']:.6f}</td>"
            f"<td>{lo:.6f}…{hi:.6f}</td><td>{left['predicted_quarter_Nm']:.6f} / {a}</td>"
            f"<td>{right['predicted_quarter_Nm']:.6f} / {b}</td><td>{use}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>显示区间为原图墨迹中位数±0.025Nm，"
            "只针对约1.25°四分之一周期位置、不可解释为全波形或测量置信区间。"
            "移位模型五个留出中3个区间匹配，.97与全极弧仍失败；"
            "全极弧源显示−0.512174Nm，而候选仅−0.264799Nm。"
            "零移位六个留出均不匹配，.89相位方向错误，α=1错误地预测为零。"
            "证明此条件近似幅值不够，并非对作者结论错误的判定。</p>",
            "<h4>严格区分实际编译执行与原始场模型</h4>",
            "<p>2×7×201=2814个OEAL编译 Eq.1 单谐波计算点，"
            "零其他谐波、零斜极；源槽极确定5°周期。"
            "编译输出与独立正弦计算最大差"
            f"{max(a['max_compiler_difference_Nm'] for a in r['rows']):.3e}Nm，"
            "矩形窗口独立积分最大差"
            f"{max(a['independent_integral_max_Nm'] for a in r['rows']):.3e}Nm。"
            "这些只确认候选数学映射，不能替代未知磁路几何、磁通分布和原场解。"
            "<strong>完整原文科学与硬件验证均未通过。</strong></p></div>",
        ]
    )
    return "".join(parts)
