"""Private Brescia source-indexed voltage-box witness; no author data or replay."""

import json
from pathlib import Path

from benchmarks import brescia_voltage_bounds as m
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = m.DOI.lower()
ROW_SHA = "0154882a0068ba62277dc44e02fe4ce2a4717407440d74990f670c02717aedaa"
MANIFEST_SHA = "41cef4eaa4a2957b1d3f52b7e3a8c11c61cce5d8630e8f4f97c9f8f747cdd997"
RESULT_SHA = "0e50e1389aaa4546028c752e916435c798a6a8bb3b408fee3505042670ebc281"
CODE_SHA = "c939fcbf072684e2b8e15b46b4424e1f50e58761d03f3d49c024597379b4a4b5"
SOURCE_SHA = "7a15fa849d8f414339a0a7075ae63397c45377d01c4e7d13b656d7eb5a2e53ae"
ENTRY = "benchmarks/brescia_voltage_bounds.py"


def validate(r):
    require(
        r["doi"].lower() == DOI
        and r["schema"] == "oeal.brescia-voltage-bounds/1"
        and r["runner_sha256"] == CODE_SHA
        and r["runtime_pins"] == m.PINS
        and r["source_indexed_vor"] is True
        and all(
            r[k] is False
            for k in (
                "source_pdf_binary_available",
                "source_raw_data_available",
                "original_AOC_selection_reproduced",
                "native_replayed",
                "original_numerical_acceptance",
                "hardware_acceptance",
            )
        ),
        "Brescia source scope differs",
    )
    require(
        r["source_reported_Ocs"] == 55
        and r["conditional_Ocs"] == 9
        and r["source_voltage_bound_V"] == 0.5
        and r["source_xR"] == 0.25
        and r["conditional_20C_R_fixed_ohm"] == 0.67
        and r["conditional_flux_fixed_Wb"] == 0.02682
        and r["source_ratio_thresholds"] == [0.9, 1.1]
        and len(r["rows"]) == 72
        and len(r["selections"]) == 9
        and r["full_rank_pairs"] == 68
        and r["ratio_allowed_pairs"] == 68
        and r["voltage_bound_accepted_pairs"] == 42
        and r["zero_voltage_false_admission_pairs"] == 26
        and r["mismatch_uncovered_accepted_pairs"] == 36
        and r["independent_corner_checks"] == 272
        and [x["r"] for x in r["boundary_cases"]] == [0.899, 0.9, 1.0, 1.1, 1.101]
        and [x["ratio_guard"] for x in r["boundary_cases"]] == [True, False, False, False, True]
        and all(not x["accepted"] for x in r["boundary_cases"]),
        "Brescia conditional pair/corner and strict domain differs",
    )
    return r


def load_brescia_voltage_bounds_projection(result_path, result_sha, catalog_row, manifest_row):
    require(
        type(catalog_row) is dict
        and document_hash(catalog_row) == ROW_SHA
        and type(manifest_row) is dict
        and document_hash(manifest_row) == MANIFEST_SHA,
        "canonical Brescia paper row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Brescia voltage bound aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 68658 and _digest(raw) == RESULT_SHA, "Brescia aggregate bytes differ")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical aggregate",
    )
    for rel, pin in (m.PINS | {ENTRY: CODE_SHA}).items():
        require(
            _digest(_file(ROOT, rel).read_bytes()) == pin, "Brescia reviewed source/code differs"
        )
    return validate(r)


def render_local_brescia_voltage_bounds(r):
    validate(r)
    out = [
        '<section class="local-paper-evidence" data-local-evidence="brescia-voltage-bounds">',
        "<h4>Brescia · 双工况电压误差包络与选择约束（条件）</h4>",
        "<p>IEEE JESTPE原文机构索引p.5199–5202（Eq16、29、表I及电压误差讨论）；"
        "未取得实际PDF字节、实验原始点、AC电阻查表或原控制器。"
        "保留之前200个原生周期和初始相位诊断，不重跑。</p>",
        f"<p>来源数值说明 <code>{SOURCE_SHA}</code><br>代码 <code>{CODE_SHA}</code>"
        f"<br>聚合 <code>{RESULT_SHA}</code></p>",
        "<p>仅条件同模型20°C、2极对、名义DC .67Ω替代恒定经修正AC R、"
        "磁链.02682Wb。原文55 OCs并非本网格9点：6/15/30krpm×−3.5/−7/−14A。"
        "独立矩阵求解对2个OC电压误差各±.5V的矩形4角，"
        "用Eq16电阻误差项与行列式独立通量界作交叉核验。"
        "0.25×已知名义R=.1675Ω作为条件阈值，而非作者估计值/总误差界。</p>",
        "<p>72有向双工况：68满秩/4比例退化，68通过严格比例守卫，"
        "42通过电压误差界，忽略电压误差会比该条件界多接纳26。"
        "272独立电压角点一致；精确r=.9、1.1拒绝；"
        ".899、1.101通过比例但未通过电压界；r=1拒绝。</p>",
        "<p>保留独立合成反例：仅辅助OC电阻±10%、磁链±.5mWb，"
        "非作者热或频率模型。电压+参数不确定性可同时取极值；42中36不再满足阈值。"
        "不能把纯电压界当作者 Eq29 总界或可靠辨识验收。</p>",
        "<table><thead><tr><th>主OC (krpm/A)</th><th>条件可选数</th>"
        "<th>最小纯电压界的辅助OC (krpm/A)</th><th>电阻误差界 Ω</th>"
        "</tr></thead><tbody>",
    ]
    for v in r["selections"]:
        a, b = v["a"], v["selected_b"]
        out.append(
            f"<tr><td>{a[0] / 1000:g}/{a[1]:g}</td>"
            f"<td>{v['accepted_aux_count']}</td>"
            f"<td>{b[0] / 1000:g}/{b[1]:g}</td>"
            f"<td>{v['selected_R_bound_ohm']:.6f}</td></tr>"
        )
    out += [
        "</tbody></table>",
        "<p>每主OC选择仅是条件纯电压最小界，保留同界候选"
        "（1e−14Ω数值容差）；不是作者真实工况选择或完整寻优。"
        "源温度/AC参数变化和总误差界未恢复，原生模型、作者结果、"
        "独立硬件和完整验收本次均未核验。</p></section>",
    ]
    return "".join(out)
