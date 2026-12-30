"""Pinned Liu Fig9/Table I supplemental series resistance aggregate."""

import json
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/tie.2010.2054055"
ENTRY = "benchmarks/classic_liu_error_fig56.py"
ENTRY_SHA = "e63ad0244bde8bfb07179053769f117e656f1377d500bd6941f749471cee74cc"
CODE = "benchmarks/classic_liu_series_resistor.py"
CODE_SHA = "dec8e0f00bb6b047c7b5129e676d53cca81205dde96a2765e49556447eeb328f"
RESULT_SHA = "8a859a8f807dbde6300e55a82975446364ef9ec3d7ac0ccc5d8137cfa2a60b86"
PDF_SHA = "e339efb216a6a3a749e80cbe289913ddb115b83257989a96976008460ff0d6a5"


def load_liu_series_resistor_projection(result_path, result_sha, pdf_path, catalog_row):
    """Bind canonical older Fig5/6 entry without replacing its evidence."""
    ref, entry = catalog_row.get("cohort_ref"), catalog_row.get("entrypoint")
    require(
        catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "classic36"
        and catalog_row.get("input_policy") == "operator_local"
        and isinstance(ref, dict)
        and ref.get("group") == "classic"
        and ref.get("id") == "3.2"
        and isinstance(entry, dict)
        and entry.get("path") == ENTRY
        and entry.get("module") == "benchmarks.classic_liu_error_fig56",
        "Liu historical Fig5/6 catalog identity differs",
    )
    require(
        _digest(_file(ROOT, ENTRY).read_bytes()) == ENTRY_SHA == entry.get("sha256"),
        "Liu older entry bytes differ",
    )
    require(
        _digest(_file(ROOT, CODE).read_bytes()) == CODE_SHA, "Liu series benchmark bytes differ"
    )
    require(result_sha == RESULT_SHA, "reviewed Liu series result required")
    result = Path(result_path).absolute()
    raw = _file(result.parent, result.name).read_bytes()
    require(_digest(raw) == result_sha, "Liu series aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == "10.1109/TIE.2010.2054055"
        and r["source_sha256"] == PDF_SHA
        and r["source"] == "Fig9/Table I"
        and r["hardware_acceptance"] is False
        and r["original_scientific_acceptance"] is False,
        "Liu series source or acceptance differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "Liu exact original accepted manuscript differs",
    )
    require(
        len(r["rows"]) == 3
        and sum(a["native_ticks"] for a in r["rows"]) == 5472
        and r["series_vs_winding_terminal_max"] == 0
        and r["source_table"]["R"] == [0.373, 0.370]
        and r["source_table"]["R_plus_Rp"] == [0.787, 0.792]
        and len(r["equilibrium_reference"]) == 2,
        "Liu series condition differs",
    )
    return dict(
        report=r, pdf_sha=PDF_SHA, entry_sha=ENTRY_SHA, code_sha=CODE_SHA, result_sha=result_sha
    )


def render_local_liu_series_resistor(p):
    r = p["report"]
    rows = r["rows"]
    table = r["source_table"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Liu 2011 经典3.2 · Fig.9/Table I 串联电阻边界</h4>",
        "<p>补充原 Fig.5/6 条目，不替换其命令、结果。核验作者接受稿和独立补充代码；"
        "原文在三相各串接0.414Ω后估计总电阻，不是单独测量绕组热损耗。</p><dl>",
        f"<dt>原始 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>目录原代码 SHA-256</dt><dd><code>{_h(p['entry_sha'])}</code></dd>",
        f"<dt>补充代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>聚合 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<h4>原作者 Table I（非本次仿真）</h4>",
        "<table><thead><tr><th>条件</th><th>标称 R Ω</th><th>原估计 R Ω</th>"
        "<th>标称磁链 mWb</th><th>原估计 mWb</th><th>标称 Ld mH</th>"
        "<th>原估计 mH</th></tr></thead><tbody>",
    ]
    for i, key in enumerate(("R", "R_plus_Rp")):
        f, ld = table["flux_mWb"], table["Ld_mH"]
        parts.append(
            f"<tr><td>{'初始' if i == 0 else '串接三相电阻'}</td>"
            f"<td>{table[key][0]:.3f}</td><td>{table[key][1]:.3f}</td>"
            f"<td>{f[2 * i]:.1f}</td><td>{f[2 * i + 1]:.1f}</td>"
            f"<td>{ld[2 * i]:.2f}</td><td>{ld[2 * i + 1]:.2f}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>独立条件实验采用12 kHz、−2 A d轴注入、"
            "配对各600点并排除脉冲前24拍；500 Hz PI、300 rpm初始速度、3.34 A q轴电流、"
            "PWM中点电压和逐拍理想负载平衡是明确假设，非作者真实控制器。"
            "三次模拟独立启动，不是物理电阻切换瞬态。</p>",
            "<h4>实际原生执行 · 3 × 1824 控制周期</h4>",
            "<table><thead><tr><th>假设工况</th><th>绕组 R Ω</th><th>外串 Ω</th>"
            "<th>总端口估计 Ω</th><th>理想去嵌估计 Ω</th><th>绕组热功率 W</th>"
            "<th>外部热功率 W</th><th>限幅拍数</th></tr></thead><tbody>",
        ]
    )
    for name, a in zip(("基线", "外串", "等值绕组增加"), rows, strict=True):
        parts.append(
            f"<tr><td>{name}</td><td>{a['winding_R']:.3f}</td><td>{a['external_R']:.3f}</td>"
            f"<td>{a['terminal_fit']['a10_R']:.6f}</td><td>{a['motor_fit']['a10_R']:.6f}</td>"
            f"<td>{a['winding_heat_W']:.3f}</td><td>{a['external_heat_W']:.3f}</td>"
            f"<td>{a['clips']}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>两种总 R=0.787Ω 的终端记录最大差为0，"
            "因此仅凭相同总端口记录无法知道热量是在绕组还是外部。"
            f"外串和绕组自身增阻分支的绕组热功率分别为 {rows[1]['winding_heat_W']:.3f} W 和 "
            f"{rows[2]['winding_heat_W']:.3f} W。"
            "为合成电气功率分配，并非温度或实测损耗。"
            "已知外串电阻的理想去嵌并非作者独立测量。</p>",
            "<p>理想稳态 Eq.5/A.10–13 参考恢复总电阻 "
            f"{r['equilibrium_reference'][0]['a10_R']:.3f}/"
            f"{r['equilibrium_reference'][1]['a10_R']:.3f}Ω；"
            f"原生条件实验估计 {rows[0]['terminal_fit']['a10_R']:.6f}/"
            f"{rows[1]['terminal_fit']['a10_R']:.6f}Ω 与作者0.370/0.792Ω不一致，"
            "保留为失败比较。"
            "独立同输入 DOP853 最大速度差 "
            f"{max(a['max_independent_state_error'][2] for a in rows):.3e} rad/s。"
            "缺作者同步电压/电流、真实负载、PI/LPF、时序和热记录，"
            "不能宣称作者错误或完整模型复现。<strong>原科学与硬件门槛均未通过。</strong></p></div>",
        ]
    )
    return "".join(parts)
