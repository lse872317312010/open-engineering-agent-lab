"""Local original Fig2 measured display comparison; no reconstructed raw records."""

import json
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/60.900501"
ENTRY = "benchmarks/classic_zhu_source_skew.py"
ENTRY_SHA = "63c0e6f06d53451d4bfeba2ae15fc5fbbe3905c627cb6d2db8539910b37b88e4"
CODE = "benchmarks/classic_zhu_measured_fig2.py"
CODE_SHA = "4157756f19ba9f4c8c25c3be13296c3721735536616e7b03f07098a18d319b3b"
RESULT_SHA = "a6f0c70bf145dbfdeb35d39c342cc47a7de12975dd9e0f997686fd382c4a9e64"
PDF_SHA = "0b0d96cee6828b13c12757af3fca65808f3d6fafd069be89e3a1683adfde95db"


def load_zhu_measured_fig2_projection(result_path, result_sha, pdf_path, catalog_row):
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
        "Zhu canonical historical skew identity differs",
    )
    require(
        _digest(_file(ROOT, ENTRY).read_bytes()) == ENTRY_SHA == entry.get("sha256"),
        "Zhu canonical historical code differs",
    )
    require(_digest(_file(ROOT, CODE).read_bytes()) == CODE_SHA, "Zhu measured benchmark differs")
    require(result_sha == RESULT_SHA, "reviewed Zhu measured aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Zhu measured aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["source"] == "Fig2 p408 original measured/FE/analytical visible display"
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Zhu measured source/acceptance identity differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "Zhu original source PDF differs",
    )
    require(
        r["generated_samples"] == 31
        and r["train_rank"] == 3
        and [len(r[k]) for k in ("training", "held_analytical", "held_measured", "held_FE")]
        == [4, 5, 11, 11]
        and len(r["measured_FE_pairs"]) == 11
        and sum(a["source_box_overlap"] for a in r["measured_FE_pairs"]) == 1,
        "Zhu reviewed measured comparison differs",
    )
    return dict(
        report=r, pdf_sha=PDF_SHA, entry_sha=ENTRY_SHA, code_sha=CODE_SHA, result_sha=result_sha
    )


def _span(values):
    return "…".join(f"{v:.3f}" for v in values)


def render_local_zhu_measured_fig2(p):
    r = p["report"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Zhu/Howe 2000 经典4.4 · Fig.2 原文实测显示补充</h4>",
        "<p>绑定原 Fig.10/11 斜极目录入口；原斜极及 Fig.9 极弧补充不作替换。"
        "核验 p.408 Fig.2 原始分析实线、实测黑圆和有限元空方块，"
        "只读图示位置与区间，不重构原始测量记录。</p><dl>",
        f"<dt>原始 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>原斜极入口 SHA-256</dt><dd><code>{_h(p['entry_sha'])}</code></dd>",
        f"<dt>补充代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<p>可见10°周期仅形成条件 Nc=36，原图明确槽极对仍未知。"
        "人工选择可分辨墨迹锚点，并核验局部可见性；重叠标记不填补。"
        "分析图示误差箱±0.12Nm、实测/有限元标记±0.25Nm，"
        "留出预测另加±0.03°角度误差导数界；不是传感器误差或统计置信区间。"
        "只用4个分析实线点、固定周期和3个正弦谐波标定，不用实测或有限元拟合。"
        "条件预测箱传播固定x的标定纵坐标误差，未重新优化标定角度。</p>",
        "<table><thead><tr><th>选点组</th><th>数量</th><th>中心落入源箱</th>"
        "<th>传播预测箱交叠</th></tr></thead><tbody>",
    ]
    for name, key in (
        ("分析标定", "training"),
        ("分析留出", "held_analytical"),
        ("原实测显示", "held_measured"),
        ("原有限元显示", "held_FE"),
    ):
        rows = r[key]
        parts.append(
            f"<tr><td>{name}</td><td>{len(rows)}</td>"
            f"<td>{sum(a['center_in_source_box'] for a in rows)}/{len(rows)}</td>"
            f"<td>{sum(a['propagated_box_overlap'] for a in rows)}/{len(rows)}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><h4>选取的源显示区间 · 11个实测与有限元配对位置</h4>",
            "<table><thead><tr><th>角位置 °</th><th>原实测图示箱 Nm</th><th>原FE图示箱 Nm</th>"
            "<th>条件预测箱 Nm</th><th>实测/FE源箱交叠</th><th>预测交叠实测/FE</th>"
            "</tr></thead><tbody>",
        ]
    )
    for a, b, c in zip(r["held_measured"], r["held_FE"], r["measured_FE_pairs"], strict=True):
        parts.append(
            f"<tr><td>{a['angle_deg']:.3f}</td><td>{_span(a['source_interval_nm'])}</td>"
            f"<td>{_span(b['source_interval_nm'])}</td><td>{_span(a['prediction_box_nm'])}</td>"
            f"<td>{'是' if c['source_box_overlap'] else '否'}</td>"
            f"<td>{'是' if a['propagated_box_overlap'] else '否'} / "
            f"{'是' if b['propagated_box_overlap'] else '否'}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>原作者实测与有限元图示箱只有1/11选取位置交叠，"
            "不代表整体波形准确率或作者错误。条件预测与实测7/11、FE9/11交叠，"
            "差异保留，未用这些留出标记再标定。</p>",
            "<h4>实际独立数学计算</h4>",
            "<p>31个选取显示位置复用OEAL编译 Eq.1，条件三谐波系数"
            f"{', '.join(f'{a:.6f}' for a in r['harmonic_amplitudes_nm'])}Nm。"
            f"标定秩{r['train_rank']}、条件数{r['condition_number']:.3f}；"
            f"编译直接算式最大差{r['max_compiler_difference_nm']:.3e}Nm；"
            f"独立最小二乘系数差{r['independent_fit_coefficient_max_nm']:.3e}Nm。"
            "无法替代完整磁路、原有限元求解和真实硬件测试。"
            "<strong>完整原文科学及独立硬件验证未通过。</strong></p></div>",
        ]
    )
    return "".join(parts)
