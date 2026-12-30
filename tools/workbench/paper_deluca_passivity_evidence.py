"""Original classic8.5 supplemental scalar storage evidence, not safety verification."""

import json
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
TITLE = "Collision Detection and Safe Reaction with the DLR-III Lightweight Manipulator Arm"
URL = "https://www.diag.uniroma1.it/~deluca/pHRI_elective/IROS06_ADL_etal_CollisionDetectionReaction_DLRIII.pdf"
PDF_SHA = "af39f2424cf90ab87cebc397d0f8c6c6954b5feb2f98eac0bb3d4f08b3f424db"
CODE = "benchmarks/classic_deluca_passivity.py"
CODE_SHA = "a96c4fcf9168ca8516d04cc0713579dcbd3867083733a6b1aa2cc6ea02506883"
RESULT_SHA = "4dee78f863b6d67216d0b687cc0752b0a6b23525217c11b3b15e29eae4db0ad3"


def load_deluca_passivity_projection(result_path, result_sha, pdf_path, historical_row):
    """Bind actual classic8.5 historical identity, not a fabricated catalog entry."""
    require(
        historical_row.get("id") == "8.5"
        and historical_row.get("title") == TITLE
        and historical_row.get("source_pointer") == URL
        and historical_row.get("source_artifact_sha256") == PDF_SHA
        and "examples/paper/classic_deluca.json" in historical_row.get("model_specs", []),
        "De Luca historical source identity differs",
    )
    require(result_sha == RESULT_SHA, "reviewed De Luca storage result required")
    require(_digest(_file(ROOT, CODE).read_bytes()) == CODE_SHA, "De Luca benchmark bytes differ")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "De Luca reviewed result bytes differ")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw
        and r["source_sha256"] == PDF_SHA
        and r["source"] == "De Luca 2006 p1627 Eq20-25 and printed passivity condition"
        and r["source_K_range_Nm_per_rad"] == [10000, 15000]
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "De Luca exact evidence scope differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "De Luca original source PDF differs",
    )
    rows = r["rows"]
    require(
        len(rows) == 6
        and sum(a["native_steps"] for a in rows) == 30000
        and [(a["printed_numeric_pass"], a["storage_psd"]) for a in rows]
        == [(True, False), (False, True), (True, True)] * 2,
        "De Luca reviewed conditional results differ",
    )
    return dict(report=r, pdf_sha=PDF_SHA, code_sha=CODE_SHA, result_sha=result_sha)


def render_local_deluca_passivity(p):
    r = p["report"]
    rows = r["rows"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · De Luca 2006 经典8.5 · 标量储能条件补充</h4>",
        "<p>绑定原经典8.5 条目，原残差模型/实验记录不作替换。"
        "已核验作者公开 PDF p.1627 Eq.20–25 与补充代码、实际聚合结果；"
        "无真实碰撞或安全认证。</p><dl>",
        f"<dt>原始 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>补充代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<h4>原文排印条件与独立储能推导</h4>",
        "<p>原 PDF Eq.24 后可见条件为 D ≥ (Ds−D)ᵀ Dθ (Ds−D)/4。"
        "按原文显示，不将逆矩阵自行补入。独立地，在零重力、零参考、标量双惯量模型中，"
        "令 v=θ̇、z=θ̇−q̇，储能 E=(Bθv²+Mq̇²+K(θ−q)²+Kθθ²)/2。"
        "由 Eq.20/21/23/24 得 Ė=−Dθv²−(Ds−D)vz−Dz²。"
        "该特定储能的耗散二次型半正定条件为 DDθ≥(Ds−D)²/4。"
        "原排印式的乘积量纲与此不同，因此下表“原式算术”只比较 SI 数值，"
        "并非有效物理判据；不据此认定作者错误。</p>",
        "<p>原文 K 范围10–15 kNm/rad；条件模型假定 B=.04、Bθ=.02、M=.2 kg·m²、"
        "Kθ=20 Nm/rad，初速坐标范数0.1 rad/s，10µs RK4、每组50ms。"
        "实际原机器人惯量、阻尼、反馈时钟、外部接触与非线性不同且未知。</p>",
        "<table><thead><tr><th>K Nm/rad</th><th>D</th><th>Ds</th><th>Dθ</th>"
        "<th>原式算术</th><th>储能PSD</th><th>初始 Ė mW</th><th>峰增量 µJ</th>"
        "<th>最终 E mJ</th><th>Ė>0 步数</th></tr></thead><tbody>",
    ]
    for a in rows:
        parts.append(
            f"<tr><td>{a['K']:.0f}</td><td>{a['D']:.1f}</td><td>{a['Ds']:.1f}</td>"
            f"<td>{a['Dtheta']:.1f}</td>"
            f"<td>{'满足' if a['printed_numeric_pass'] else '不满足'}</td>"
            f"<td>{'是' if a['storage_psd'] else '否'}</td>"
            f"<td>{1e3 * a['initial_energy_rate_W']:.3f}</td>"
            f"<td>{1e6 * a['peak_energy_increase_J']:.3f}</td>"
            f"<td>{1e3 * a['final_energy_J']:.6f}</td>"
            f"<td>{a['positive_energy_rate_steps']}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>两组原式数值满足但耗散矩阵非PSD的工况均出现有限初始储能增长，"
            f"峰增量分别 {1e6 * rows[0]['peak_energy_increase_J']:.3f} 和 "
            f"{1e6 * rows[3]['peak_energy_increase_J']:.3f} µJ，"
            "最终储能低于初值。此结果不等于轨迹不稳定，更不等于否定所有可选储能函数。"
            "相反数值分支及匹配阻尼分支在这些测试中单调耗散。</p>",
            "<h4>实际独立数值核对 · 30000 原生步</h4><dl>",
            "<dt>储能平衡最大残差</dt>"
            f"<dd>{max(a['max_energy_balance_J'] for a in rows):.3e} J</dd>",
            "<dt>Eq.23 代入最大状态导数差（分量原单位）</dt>"
            f"<dd>{max(a['max_eq23_substitution_error'] for a in rows):.3e}</dd>",
            "<dt>独立矩阵指数最大速度差</dt>"
            f"<dd>{max(max(a['max_native_reference_error'][2:]) for a in rows):.3e} rad/s</dd>",
            "</dl><p>该零重力无接触单轴例只审计特定连续模型储能，不是原七轴机器人数据、"
            "碰撞反应控制或安全认证。<strong>完整原文科学及独立硬件门槛未通过。</strong></p></div>",
        ]
    )
    return "".join(parts)
