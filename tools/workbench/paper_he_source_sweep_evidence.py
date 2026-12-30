"""Private He signed source sweep/table diagnostics, distinct from the existing FFRLS gates."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.3390/s26031072"
ENTRY = "benchmarks/he_source_sweep.py"
CODE_SHA = "be05b3225b17e0b2b90cf88d0d8168ae8707a9600492b1c56376329ca4003c34"
RESULT_SHA = "a7ba02cac6ba2fe66b54fc6a58c076c58c33db4721d81837f61e22e48b518862"
PDF_SHA = "f0116f04b08066bb0f9ff0f844ec847cb3f33cb7b68a8c79c46ee2d2f843591e"
MODEL_SHA = "f0d7f626699bfa43f8f1dcf6e393d9241b9701379d1b66fed9d71149cbde2c0f"
TEXT_SHA = "fce8e1a414acb3a24b7579910440b89f9c42dc41dbfb8e5813963109626ecb95"
CORE_SHA = "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"
ROW_SHA = "e7b47a701b69641b90a686da15c1bf4221c5c9bab181f9858c24af84c79c505a"
MANIFEST_SHA = "156a4100ccb6b8e9dc0e6032c16467e48cdd4fb6dbfd3c59d599dd681c9e25ec"
ROOT = Path(__file__).resolve().parents[2]
PINS = {
    ENTRY: CODE_SHA,
    "benchmarks/he_source_activation.py":
        "1fd88bfa53b35506fcec950729db1444403a575e4dcb31ea496655047df01aad",
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/ir.py": "cd48428285886634162285207235cc74f1ee97beb807a164664359f28302f54b",
    "src/oeal/models/pmsm.py": CORE_SHA,
}
NAMES=("resistance_ohm","inductance_mH","flux_Wb")
SWEEPS={"speed_rpm": [500,1000,1500,2000,2500,3000],
        "load_Nm": [0,1,2,3,4,5], "injection_A": [.5,1,1.5,2,2.5,3]}
LABELS=dict(zip(NAMES,("电阻","电感","磁链"),strict=True))
AXES={"speed_rpm":"转速 rpm","load_Nm":"负载 Nm","injection_A":"注入 A"}


def _bind(historical, manifest):
    # The caller must pass the raw bundled manifest row from load_manifest(),
    # not its public catalog projection with appended gate/queue metadata.
    require(type(historical) is dict and historical.get("doi")==DOI
            and historical.get("in_fixed_24")==1 and historical.get("group")=="C"
            and document_hash(historical)==ROW_SHA,"reviewed He fixed24 row differs")
    require(type(manifest) is dict and manifest.get("doi")==DOI
            and manifest.get("intake_cohort")=="fixed24"
            and document_hash(manifest)==MANIFEST_SHA,"reviewed He activation manifest row differs")


def _num(x):
    return type(x) in (float,int) and math.isfinite(x)


def _validate(r):
    require(r["paper_doi"]==DOI and r["source_pdf_sha256"]==PDF_SHA and r["source_pages"]==23
            and r["source_nominal_R_ohm"]==.64 and r["source_nominal_L_mH"]==5.50
            and r["source_nominal_flux_Wb"]==.142 and r["source_pole_pairs"]==4
            and r["native_pmsm_core_sha256"]==CORE_SHA and r["native_model_sha256"]==MODEL_SHA
            and r["source_transcription_sha256"]==TEXT_SHA and r["source_raw_measurement_rows"]==0
            and all(r[k] is False for k in ("source_FFRLS_replay","full_paper_acceptance",
                                            "hardware_acceptance")),"He source/scope differs")
    methods=r["source_methods"]
    require([(v["rpm"],v["parameter"]) for v in methods]==[
        (rpm,k) for rpm in (2000,500) for k in NAMES]
        and all(v["proposed_absolute_smallest"] is True
                and abs(v["proposed_percent"])<min(abs(v["zoh_no_comp_percent"]),
                                                     abs(v["euler_comp_percent"]))
                for v in methods)
        and methods[2]["euler_comp_percent"]==-11.20
        and r["proposed_absolute_smallest_count"]==6
        and r["table2_flux_methods_with_abs_error_below_3"]==2,
        "He method table comparisons differ")
    rows=r["source_sweeps"]
    require([(v["sweep"],v["condition"]) for v in rows]==[
        (key,x) for key,vals in SWEEPS.items() for x in vals],"He source sweep inventory differs")
    bad={"fixed_nominal":[],"rounded_nominal":[]}
    for row in rows:
        require(set(row["parameters"])==set(NAMES),"He parameter inventory differs")
        for name,b in zip(NAMES,(.64,5.5,.142),strict=True):
            v=row["parameters"][name]
            require(all(_num(v[k]) for k in ("value","native_percent","printed_percent",
                                             "reference_gap_pp"))
                    and abs(v["native_percent"]-100*(v["value"]-b)/b)<1e-10
                    and 0<=v["reference_gap_pp"]<1e-10,"He signed relative error differs")
            for branch in bad:
                lo,hi=v[branch+"_percent_interval"]
                pp=v["printed_percent"]
                require(_num(lo) and _num(hi) and lo<=v["native_percent"]<=hi
                        and v[branch+"_compatible"] is (max(lo,pp-.005)<=min(hi,pp+.005)),
                        "He rounding compatibility differs")
                if not v[branch+"_compatible"]:
                    bad[branch].append(dict(sweep=row["sweep"],condition=row["condition"],
                                             parameter=name,**v))
    for branch, items in bad.items():
        require(items==r[branch+"_incompatible"]
                and [(v["sweep"],v["condition"],v["parameter"],v["printed_percent"])
                     for v in items]==[
                         ("speed_rpm",2500.,"flux_Wb",4.08),("speed_rpm",3000.,"flux_Wb",4.71)]
                and all(v[branch+"_percent_interval"][1]<0 for v in items),
                "He two signed flux mismatches differ")
    require(r["native_ratio_evaluations"]==54 and 0<=r["native_ratio_reference_max_pp"]<1e-10,
            "He source ratio inventory differs")
    dq=r["representative_dq_cases_summary"]
    require([(v["sweep"],v["condition"],v["synthetic_id_A"],v["synthetic_iq_A"]) for v in dq]==[
        (row["sweep"],row["condition"],id_,iq) for row in rows
        for id_,iq in ((0.,3.),(.5,3.),(-.5,-3.))]
        and all(v["rpm"]==(v["condition"] if v["sweep"]=="speed_rpm" else 1500)
                and 0<=v["native_gap_A_per_s"]<1e-8
                and all(_num(v[k]) for k in ("voltage_d_error_V","voltage_q_error_V",
                         "derivative_error_d_A_per_s","derivative_error_q_A_per_s")) for v in dq)
        and r["representative_dq_cases"]==54
        and 0<=r["native_dq_reference_max_A_per_s"]<1e-8,"He conditional dq scopes differ")
    return r


def load_he_sweep_projection(result_path,result_sha,source_pdf,historical_row,manifest_row):
    _bind(historical_row,manifest_row)
    require(result_sha==RESULT_SHA,"reviewed He sweep digest required")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(_digest(raw)==RESULT_SHA,"He sweep result bytes differ")

    def unique(items):
        out={}
        for k,v in items:
            require(k not in out,"duplicate He sweep JSON key")
            out[k]=v
        return out

    r=json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and
            (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==raw,
            "noncanonical He sweep aggregate")
    _validate(r)
    pdf=Path(source_pdf).absolute()
    p=_file(pdf.parent,pdf.name)
    require(p.stat().st_size==3526564 and _digest(p.read_bytes())==PDF_SHA,
            "He reviewed exact publisher PDF differs")
    for name,digest in PINS.items():
        require(_digest(_file(ROOT,name).read_bytes())==digest,"He reviewed code differs")
    return dict(report=r,result_sha=RESULT_SHA,code_sha=CODE_SHA)


def render_local_he_sweep(p):
    r=p["report"]
    parts=[
        '<section class="local-paper-evidence" data-local-evidence="he-signed-sweep">',
        '<h4>He 2026 · 表4/5/6 参数有符号误差与原生dq条件灵敏度核对</h4>',
        '<p>精确23页出版PDF；独立于既有Fig.11–14激活、FFRLS模型确认和条件闭环。'
        '源表是作者实验汇总，不是本项目实测或原始ADC/PWM数据。</p>',
        f'<p>源PDF <code>{PDF_SHA}</code><br>审核代码 <code>{CODE_SHA}</code><br>'
        f'原生模型 <code>{MODEL_SHA}</code><br>结果 <code>{RESULT_SHA}</code></p>',
        '<h5>原论文表4/5/6：52/54印刷有符号百分比相容</h5>',
        '<p>标称R=0.64Ω、L=5.50mH、ψ=0.142Wb、4极对。'
        '转速扫描500–3000 rpm（3 Nm、0.5 A），负载扫描0–5 Nm（1500 rpm），'
        '注入扫描0.5–3 A（1500 rpm, 10 Hz）。'
        f'54项原生比率计算与Decimal参考最大差 {r["native_ratio_reference_max_pp"]:.3e} 个百分点。'
        '固定标称或标称同时最近舍入，两种假设均仅两项不相容。</p>',
        '<table><thead><tr><th>转速 rpm</th><th>磁链 Wb</th><th>印刷 (%)</th>'
        '<th>重算 (%)</th><th>固定标称范围 (%)</th><th>标称也舍入 (%)</th>'
        '</tr></thead><tbody>',
    ]
    for v in r["fixed_nominal_incompatible"]:
        a,b=v["fixed_nominal_percent_interval"]
        c,d=v["rounded_nominal_percent_interval"]
        parts.append(f'<tr><td>{v["condition"]:.0f}</td><td>{v["value"]:.4f}</td>'
                     f'<td>{v["printed_percent"]:+.2f}</td><td>{v["native_percent"]:+.4f}</td>'
                     f'<td>{a:.3f}–{b:.3f}</td><td>{c:.3f}–{d:.3f}</td></tr>')
    parts += [
        '</tbody></table>',
        '<p>2500/3000 rpm 两个磁链估计都低于标称值；印刷幅值大致一致而符号相反。'
        '可能是符号格式、数据条件等差异，不推断作者实际算法错误。'
        '源文误差幅值小于5%的中心值描述并非最坏界约束。'
        '不同扫描工况不混用；表4与表5同转速和负载但其他条件未确定。</p>',
        '<h5>表2/3 三种方案：报告的相对误差（%）</h5>',
        '<table><thead><tr><th>转速 rpm</th><th>参数</th><th>ZOH+补偿</th>'
        '<th>ZOH未补偿</th><th>Euler+补偿</th></tr></thead><tbody>',
    ]
    for v in r["source_methods"]:
        parts.append(f'<tr><td>{v["rpm"]}</td><td>{LABELS[v["parameter"]]}</td>'
                     f'<td>{v["proposed_percent"]:.2f}</td><td>{v["zoh_no_comp_percent"]:.2f}</td>'
                     f'<td>{v["euler_comp_percent"]:.2f}</td></tr>')
    parts += [
        '</tbody></table>',
        '<p>两转速均为4 Nm，提出方案6/6绝对误差最小。'
        '2000 rpm 时磁链只有两个方法绝对误差小于3%，Euler为−11.20%，'
        '故不能将原文一般性小误差描述扩展到所有方法。</p>',
        '<h5>54个条件化原生dq端口数值点（非原论文FFRLS）</h5>',
        '<p>18组显示估计参数，各采用人为指定三组dq电流与导数；'
        '使用标称电压施加到候选各向同性模型，对照独立电压差代数。'
        '机械惯量仅占位，不使用机械导数，也未重放真实电压或电流采样。</p>',
        '<table><thead><tr><th>扫描</th><th>候选参数组数</th><th>最大绝对d电压差 V</th>'
        '<th>最大绝对q电压差 V</th></tr></thead><tbody>',
    ]
    for k in SWEEPS:
        vals=[v for v in r["representative_dq_cases_summary"] if v["sweep"]==k]
        vd=max(abs(v["voltage_d_error_V"]) for v in vals)
        vq=max(abs(v["voltage_q_error_V"]) for v in vals)
        parts.append(f'<tr><td>{AXES[k]}</td><td>{len(vals)//3}</td>'
                     f'<td>{vd:.6f}</td><td>{vq:.6f}</td></tr>')
    parts += [
        '</tbody></table>',
        f'<p>独立原生电流导数最大差 {r["native_dq_reference_max_A_per_s"]:.3e} A/s。'
        '显示参数引起的电压差为本条件人为推导量，不是作者实际电压误差、'
        '控制器失配或硬件限幅需求。0行原始测量；不宣称完整论文或硬件验收。</p>',
        '</section>',
    ]
    return "".join(parts)
