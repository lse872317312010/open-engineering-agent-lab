"""Exact-source private normalized observer-coordinate projection; no replay."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/tie.2006.870875"
ROW_SHA = "04616551e767efa95c82627830c31cdb357737467528867eb3e69a3785be4c79"
MANIFEST_SHA = "0a49226b21811ab1278f764779c2ddddfa8e236aefbfbc8022ec5d1eb893f835"
HISTORICAL_SHA = "421fdb3b2992f1cddf1fe4ff701abb259d25d6b2fb7edea44226b36db9a3266b"
PDF_SHA = "3663a8ca10c4205bcb190a5ce27801d8eaab63f96e0fc63b595a482e44ebd998"
RESULT_SHA = "2b52ace90e00abe6741e9a102b4f1f7f5e1766ec1a34321e36fd77738e89620f"
CODE_SHA = "14b7f3e8f1c8c037a3a63cd150db8b40701d2a1fcd0213b6bdb2faba18383bd3"
SOURCE_SHA = "3ed3d462aa06c73821fbe7c49d7ffe85eed75221cfbeb7c0ced514f1c78a0d3b"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
ENTRY = "benchmarks/classic_ichikawa_gain_coordinate.py"
PINS = {
    ENTRY:CODE_SHA,
    "benchmarks/classic_ichikawa_gain_coordinate.md":SOURCE_SHA,
    "src/oeal/multiphysics.py":CORE_SHA,
}


def validate(r):
    require(
        r["doi"].lower()==DOI and r["source_pdf_sha256"]==PDF_SHA
        and r["source_pdf_bytes"]==274133 and r["source_note_sha256"]==SOURCE_SHA
        and r["runner_sha256"]==CODE_SHA and r["core_sha256"]==CORE_SHA
        and r["scope"]==(
            "conditional normalized observer-coordinate identity; "
            "no author observer or motor replay"
        )
        and r["source_fig5_positive_speed_rpm"]==[500,1000,500],
        "Ichikawa coordinate source/scope differs",
    )
    cases=r["cases"]
    require(
        len(cases)==12
        and sum(x["steps"] for x in cases)==180000
        and [(x["start_rpm"],x["end_rpm"],x["nu_conditional"],x["clock_s"]) for x in cases]
        == [(a,b,v,h) for a,b in ((500,1000),(1000,500)) for v in (.25,1,2)
            for h in (.0002,.0001)]
        and all(x["native_reference_error_normalized_rad_s"]<1e-6
                and x["chain_rule_coordinate_error_per_HA_rad_s"]<1e-10
                and x["literal_gain_coordinate_error_per_HA_rad_s"]>.01
                and x["sample_update_with_remap_jump_per_HA_rad_s"]==0 for x in cases)
        and r["constant_speed_negative"]["steps"]==10000
        and r["constant_speed_negative"]["literal_gain_coordinate_error_per_HA_rad_s"]==0
        and len(r["frozen_pole_guards"])==9
        and sum(x["strict_damping"] for x in r["frozen_pole_guards"])==3,
        "Ichikawa coordinate native/negative scope differs",
    )
    return r


def load_ichikawa_gain_coordinate_projection(path, result_sha, pdf_path,
                                             row, manifest, historical):
    require(
        type(row) is dict and document_hash(row)==ROW_SHA
        and type(manifest) is dict and document_hash(manifest)==MANIFEST_SHA
        and type(historical) is dict and document_hash(historical)==HISTORICAL_SHA,
        "canonical Ichikawa classic3.3 differs",
    )
    require(result_sha==RESULT_SHA,"reviewed Ichikawa gain-coordinate aggregate required")
    p=Path(path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(len(raw)==13953 and _digest(raw)==RESULT_SHA,"Ichikawa aggregate differs")
    r=json.loads(raw)
    require(
        (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==raw,
        "noncanonical aggregate",
    )
    for rel,pin in PINS.items():
        require(_digest(_file(ROOT,rel).read_bytes())==pin,"Ichikawa source/runtime differs")
    p=Path(pdf_path).absolute()
    q=_file(p.parent,p.name)
    require(q.stat().st_size==274133,"Ichikawa source size differs")
    pdf=q.read_bytes()
    require(pdf.startswith(b"%PDF-") and _digest(pdf)==PDF_SHA,
            "Ichikawa exact source bytes differ")
    return validate(r)


def render_local_ichikawa_gain_coordinate(r):
    validate(r)
    cases=r["cases"]
    def maxof(key):
        return max(x[key] for x in cases)
    out=[
        '<section class="local-paper-evidence" data-local-evidence="ichikawa-gain-coordinate" '
        'data-evidence-scope="exact-source conditional-native diagnostic">',
        "<h4>Ichikawa 经典3.3 · 调度增益观测器坐标一致性</h4>",
        "<p>确切机构期刊PDF（2006，10页）pp365–366 Eq4–11、"
        "Fig5 p369、表II p368；不附原图/原始波形。"
        "不重复旧Fig5纯延时、Fig6–11参数与RLS诊断，不改四项历史状态。</p>",
        f"<p>原PDF <code>{PDF_SHA}</code><br>数值说明 <code>{SOURCE_SHA}</code>"
        f"<br>代码 <code>{CODE_SHA}</code><br>聚合 <code>{RESULT_SHA}</code></p>",
        "<p>源Fig5正向500→1000→500 rpm，2极对，源辨识/采样200µs（非确认观测器更新时钟）；"
        "分开取条件性2s线性升/降速（±250rpm/s，旧图读数非作者实测时序），"
        "ν=.25/1/2仅敏感性。Eq9 a=νωe,b=ωe；SPM固定L下 G=aLdI。"
        "Eq10固定G推导成立；若连续调度G，ξ=ê+Gi须加 Gdot·i；"
        "Eq11字面与链式修正候选对照。离散增益切换时需坐标重映射，"
        "不是确认作者真实代码或作者错误。</p>",
        "<p>归一化两基：PM正交分量幅值êq/ψ、d向独立电流基êd/(Ld·Id)，"
        "均单位s⁻¹（非实际电压或角误差）；源真实ν、Ld·Id/ψ比例、"
        "实际观测器更新时刻未知。源Eq6恒速SPM假设未包含加速度导致的EMF幅值变化；"
        "条件直接Eq7也有幅值滞后，不全部归因于坐标问题。</p>",
        f"<p>12条件/180,000个归一化ODE原生RK4步，200/100µs，"
        "独立积分因子Gauss8局部参考最大误差 "
        f"{maxof('native_reference_error_normalized_rad_s'):.3g} s⁻¹；"
        f"链式坐标基误差≤{maxof('chain_rule_coordinate_error_per_HA_rad_s'):.3g} s⁻¹，"
        "恒速10,000步字面/链式/直接幅值结果均精确零偏差。"
        "下表为200µs，未重映射增益更新的归一化瞬时跳变另列。</p>",
        "<table><thead><tr><th>速度 rpm</th><th>ν 条件</th>"
        "<th>直接幅值滞后/ψ s⁻¹</th><th>字面坐标峰/(Ld·Id) s⁻¹</th>"
        "<th>字面末值 s⁻¹</th><th>无重映射跳变 s⁻¹</th></tr></thead><tbody>",
    ]
    for x in cases:
        if x["clock_s"]!=.0002:
            continue
        out.append(
            f"<tr><td>{x['start_rpm']:g}→{x['end_rpm']:g}</td>"
            f"<td>{x['nu_conditional']:g}</td>"
            f"<td>{x['direct_EEMF_amplitude_lag_per_Wb_rad_s']:.6f}</td>"
            f"<td>{x['literal_gain_coordinate_error_per_HA_rad_s']:.6f}</td>"
            f"<td>{x['literal_end_signed_per_HA_rad_s']:.6f}</td>"
            f"<td>{x['sample_update_without_remap_signed_per_HA_rad_s']:.6f}</td></tr>"
        )
    out +=[
        "</tbody></table><p>重映射仅算术边界跳变精确为零，非真实离散观测器实现。"
        "源Eq9字面冻结极点实部−νω：反转产生正实部，零速无严格阻尼；"
        "反转/零速仅代数外推（非原试验），|ω|阻尼分支是独立候选。"
        "没有实际电机或作者观测器闭环、原图数值、真实电流注入或独立硬件验收。</p></section>",
    ]
    return "".join(out)
