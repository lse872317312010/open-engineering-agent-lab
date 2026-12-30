"""Operator-local projection of Kahsay original simulation difference balances."""

import json
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/en18081914"
ENTRY = "benchmarks/kahsay_source_fig12.py"
ENTRY_SHA = "8d8197a71cecd1847ab29b6b4c4a56aea35715325a8d162a70d3a485c0716ad8"
CODE = "benchmarks/kahsay_sim_difference_balance.py"
CODE_SHA = "a92930b33f7ee579c3dd96ad709d097f401613e077a7786aad1485e7f6639cb0"
RESULT_SHA = "f1c63edfc62377cbdfe5e800b79f95cb47776b97e0d11b0ca38c45b458225feb"
PDF_SHA = "26914bffd78daa5ec7837e430ae8458cb72184c2aea5be4de000261f25fc17a2"
PDF_BYTES = 5005851


def load_kahsay_sim_difference_projection(result_path, result_sha, pdf_path, catalog_row):
    ref, entry = catalog_row.get("cohort_ref"), catalog_row.get("entrypoint")
    require(
        catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "fixed24"
        and catalog_row.get("input_policy") == "operator_local"
        and isinstance(ref, dict)
        and ref.get("id") == DOI
        and ref.get("group") == "fixed24"
        and isinstance(entry, dict)
        and entry.get("path") == ENTRY
        and entry.get("module") == "benchmarks.kahsay_source_fig12",
        "Kahsay canonical experimental Fig12 identity differs",
    )
    require(
        _digest(_file(ROOT, ENTRY).read_bytes()) == ENTRY_SHA == entry.get("sha256"),
        "Kahsay prior Fig12 entry differs",
    )
    require(_digest(_file(ROOT, CODE).read_bytes()) == CODE_SHA, "Kahsay difference code differs")
    require(result_sha == RESULT_SHA, "reviewed Kahsay difference aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Kahsay difference aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["source"] == "Fig9e/f Fig10e/f original simulation difference rasters, Eq1 Table6"
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Kahsay source/scope differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf
        and pdf.is_file()
        and pdf.stat().st_size == PDF_BYTES
        and _digest(pdf.read_bytes()) == PDF_SHA,
        "Kahsay exact source PDF differs",
    )
    rows = r["rows"]
    require(
        r["snapshot_checks"] == 404
        and len(rows) == 4
        and all(a["support"] == [101] * 4 for a in rows)
        and all(a["status"] == "conditional_display_balance" for a in rows)
        and sum(sum(a["overlap"]) for a in rows) == 12
        and [a["wrong_load_port_sign_overlap"] for a in rows] == [False, False, False, True]
        and all(a["swapped_inertia_overlap"] for a in rows),
        "Kahsay reviewed conditions differ",
    )
    return dict(
        report=r, pdf_sha=PDF_SHA, entry_sha=ENTRY_SHA, code_sha=CODE_SHA, result_sha=result_sha
    )


def _box(values):
    return "…".join(f"{x:.5f}" for x in values)


def render_local_kahsay_sim_difference(p):
    r = p["report"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Kahsay 固定24 · Fig.9/10 仿真差值端口平衡</h4>",
        "<p>补充既有 Fig.12实验显示与合成闭环证据，不替代。原文 Fig.9(e,f)、Fig.10(e,f)"
        "比较两种算法仿真输出之差，并非独立硬件测量。按 Eq.1与Table6，假定相同负载输入、"
        "全部差值采用同一方向、轴扭矩曲线代表物理量，则差值满足线性两惯量机械端口关系。"
        "T₁=.203s，T꜀=.0026s，T₂=.285/.855s；整体反转四个差值符号仍满足该关系。"
        "四种颜色/时间窗组合全部101列可见；红色三倍惯量、蓝色标称，黑色与标注/坐标轴"
        "无法靠颜色区分而未评价。局部图形容差为横纵2px及纵轴刻度1px；"
        "横轴校准固定为图示端点，不是原设备时钟误差。不能覆盖未见高频动态。</p><dl>",
        f"<dt>原 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>原 Fig.12入口 SHA-256</dt><dd><code>{_h(p['entry_sha'])}</code></dd>",
        f"<dt>补充代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<h4>源图端点差值 vs. 端口积分区间（p.u.）</h4>",
        "<table><thead><tr><th>惯量 / 时间窗 (s)</th><th>端口状态</th>"
        "<th>原图端点差</th><th>端口积分</th><th>重叠</th></tr></thead><tbody>",
    ]
    for a in r["rows"]:
        label = f"{a['t2_s']:.3f} / {a['window_s'][0]:.3f}…{a['window_s'][1]:.3f}"
        for k, name in enumerate(("Δω₁", "Δω₂", "Δmₛ")):
            parts.append(
                f"<tr><td>{label}</td><td>{name}</td>"
                f"<td>{_box(a['observed_change_box'][k])}</td>"
                f"<td>{_box(a['integrated_rhs_box'][k])}</td>"
                f"<td>{'是' if a['overlap'][k] else '否'}</td></tr>"
            )
    parts.extend(
        [
            "</tbody></table><p>12/12 条件图形区间重叠。图形区间较宽，不证明方程唯一。"
            "仅反转负载方程中的轴扭矩端口符号（非整体反转）排除3/4；交换标称/三倍惯量"
            "仍4/4重叠，不能凭这些图识别T₂。</p>",
            "<table><thead><tr><th>惯量 / 时间窗 (s)</th><th>错误轴端口符号重叠</th>"
            "<th>交换惯量重叠</th></tr></thead><tbody>",
        ]
    )
    for a in r["rows"]:
        parts.append(
            f"<tr><td>{a['t2_s']:.3f} / {a['window_s'][0]:.3f}…{a['window_s'][1]:.3f}</td>"
            f"<td>{'是' if a['wrong_load_port_sign_overlap'] else '否'}</td>"
            f"<td>{'是' if a['swapped_inertia_overlap'] else '否'}</td></tr>"
        )
    parts.append(
        "</tbody></table>"
        f"<p>OEAL原生理想关节 RHS 在{r['snapshot_checks']}个显示中心快照对照独立代数，"
        f"最大差{max(a['max_native_rhs_error'] for a in r['rows']):.3e}，"
        f"数值积分最大差{max(a['max_native_integral_error'] for a in r['rows']):.3e}。"
        "这不是演进仿真、原作者控制器复现、原始记录重建或独立的物理轴扭矩验证。"
        "轴扭矩曲线的物理量解释仍是前提，不据此判断作者错误。"
        "<strong>完整原文科学及独立硬件验证未通过。</strong></p></div>"
    )
    return "".join(parts)
