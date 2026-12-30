"""Private local supplement of exact Kircanski Fig11/12 display comparison."""

import json
from pathlib import Path

from tools.workbench.paper_kircanski_free_current_evidence import DOI, ENTRY, ENTRY_SHA, PDF_SHA
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
CODE = "benchmarks/classic_kircanski_stiffness_display.py"
CODE_SHA = "30e5f5b769afb47312fc739f3fe20d0de196f3c04752a56c82316191f5b830ac"
RESULT_SHA = "3877356b9953cf10bbf948c5da2e737e553072896e73535ec37211d8afe43236"


def load_kircanski_stiffness_display_projection(result_path, result_sha, pdf_path, catalog_row):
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
    require(_digest(_file(ROOT, CODE).read_bytes()) == CODE_SHA, "Kircanski stiffness code differs")
    require(result_sha == RESULT_SHA, "reviewed Kircanski stiffness aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Kircanski stiffness aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["source"]
        == "Fig11 measured stiffness and Fig12 held hysteresis display; Eq11-13, sec5.3"
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Kircanski source/acceptance differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "Kircanski exact source differs",
    )
    rows = r["held_rows"]
    require(
        len(r["stiffness_rows"]) == 8
        and len(rows) == 6
        and r["compiled_literal_checks"] == 12
        and sum(a["literal_envelope_overlap"] for a in rows) == 0
        and sum(a["tangent_proxy_both_inside"] for a in rows) == 0
        and sum(a["tangent_proxy_envelope_overlap"] for a in rows) == 3
        and [a["tangent_proxy_graphical_overlap"] for a in rows]
        == [False, True, True, True, True, False],
        "Kircanski reviewed conditions differ",
    )
    return dict(
        report=r, pdf_sha=PDF_SHA, entry_sha=ENTRY_SHA, code_sha=CODE_SHA, result_sha=result_sha
    )


def _box(x):
    return "…".join(f"{v:.3f}" for v in x)


def render_local_kircanski_stiffness_display(p):
    r = p["report"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Kircanski 经典7.4 · Fig.11/12 刚度与滞回交叉核对</h4>",
        "<p>保留原 Fig.14 频响与 Fig.15/16自由运动证据。原 Fig.11 八个实测标记，"
        "不是虚线多项式拟合；首个标记靠近坐标轴，条件性设其平均扭矩为0。"
        "显示坐标容差 ±0.08 Nm、±0.35 Nm/deg，非传感器误差。"
        "Fig.12六个非主网格列取局部可见线条包络及4像素裕量，不区分原采样时序与滞回方向。</p><dl>",
        f"<dt>原 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>原 Fig.14入口 SHA-256</dt><dd><code>{_h(p['entry_sha'])}</code></dd>",
        f"<dt>补充代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<h4>Fig.11 显示刚度标记</h4><table><thead><tr><th>平均扭矩 (Nm)</th>"
        "<th>实测刚度中心 (Nm/deg)</th></tr></thead><tbody>",
    ]
    for a in r["stiffness_rows"]:
        parts.append(f"<tr><td>{a['torque_Nm']:.3f}</td><td>{a['stiffness_Nm_deg']:.3f}</td></tr>")
    parts.extend(
        [
            "</tbody></table><p>原文以有限振幅的扭矩/角位移比定义刚度；条件候选将正向图示刚度"
            "按单调折线作为切线刚度，积分其倒数并反解，负侧采用奇对称。"
            "声明转子角/50与方向摩擦±0.4 Nm。"
            "不从Fig.12进行拟合。另一分支保留原 Eq.13 及原印SI参数的字面计算。</p>",
            "<h4>Fig.12 留出显示包络 (Nm)</h4><table><thead><tr><th>转子角 (deg)</th>"
            "<th>原显示范围</th><th>切线候选方向范围</th><th>传播图形容差</th>"
            "<th>传播后重叠</th><th>字面SI模型方向值</th></tr></thead><tbody>",
        ]
    )
    for a in r["held_rows"]:
        parts.append(
            f"<tr><td>{a['rotor_angle_deg']:.3f}</td><td>{_box(a['source_torque_box_Nm'])}</td>"
            f"<td>{_box(a['tangent_proxy_directional_Nm'])}</td>"
            f"<td>{_box(a['tangent_proxy_graphical_envelope_Nm'])}</td>"
            f"<td>{'是' if a['tangent_proxy_graphical_overlap'] else '否'}</td>"
            f"<td>{_box(a['literal_compiled_SI_Nm'])}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>字面SI模型0/6重叠；切线候选两方向同时在箱内0/6、"
        "中心方向包络重叠3/6；单调折线图形容差传播后4/6，最外两列仍不交叠。"
        "此传播仅覆盖明示单调插值家庭，不覆盖真实机械模型或未知传感器串联顺应性。"
        f"OEAL现有编译模型12次，独立代数最大差{r['max_compiler_torque_error_Nm']:.3e} Nm；"
        f"独立积分反解最大差{r['max_independent_inverse_error_deg']:.3e}°。"
        "原图有限幅激励、传感器刚度、齿啮合和方向时序未完整获知。"
        "不据此认定作者错误，不是独立动态测试或原始数据重建。"
        "<strong>完整原文科学与独立硬件验证未通过。</strong></p></div>"
    )
    return "".join(parts)
