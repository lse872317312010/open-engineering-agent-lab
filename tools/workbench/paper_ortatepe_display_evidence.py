"""Private Ortatepe reviewed display and conditional resistance hold aggregate."""
import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI="10.54287/gujsa.1891854"
ROW_SHA="85f764e218c0f5d8d2aa6b42f4a2d84f8f4bc4ad588862fef512e35bf90384ea"
MANIFEST_SHA="f187f6ed8ea6d55636253d12afaacdc6e49b7444d62722394b1747c6770d1d12"
RESULT_SHA="fe367470fff1404197c66f06a7cb68964572022a6fbddaa7dffc8089b8382f02"
CODE_SHA="16430e27a3d8eb1a1bef10d1d56fa3e69eeb7e6e865949208619443b5d3424fe"
PDF_SHA="e338e383ab02d7a530d97a627b9429b270d0fd7cafcec9a7248fe6627aa42ab6"
ROOT=Path(__file__).resolve().parents[2]
ENTRY="benchmarks/ortatepe_resistance_display.py"
PINS={
    "benchmarks/frontier_ortatepe_srls.py":
        "fe336c23be426ac24c54a60d5fd93a3acb27f8f9fc88190244a1f91d472bf373",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
    "src/oeal/models/pmsm.py":
        "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
PIXELS=[
    "2031cd8ad5b2f28898199e900e7184f7f28f98eb4d9dcc05401009d8e3783bbb",
    "d5df3c8a6de312db1dada447ebebb254a525754f9b2dfd29e32228d81bc53e8e",
    "73cac67449e1f08702c2423a1694bf2e5afd90d44723a9f15d504d206db28340",
    "db2ba8f02ed696b8f75cc201a802b4deb2ccca7ee7cdae57da73ab386dbd595b",
    "b76b502838625d9dc002b192662c2c9ad9a9cb940c5033c5d27fdb81bd6498ea",
]


def validate(r):
    require(r["doi"]==DOI and r["source_pdf_sha256"]==PDF_SHA
            and r["source_license"]=="CC BY-SA 4.0" and r["decoded_RGB_hashes"]==PIXELS
            and r["runner_sha256"]==CODE_SHA and r["runner_entry"]==ENTRY and r["core_pins"]==PINS
            and r["conditional_fixed_speed_no_thermal_model"] is True
            and r["source_temperature_unknown"] is True
            and all(r[k] is False for k in ("source_original_RLS_trajectory_reproduced",
                                            "source_scientific_acceptance","independent_hardware")),
            "Ortatepe display source/scope differs")
    require(r["source_table"]["table4_reference_estimate_abs_relative"]==
            [[.154,.158,.004,2.59],[270.,258.,12.,4.44],[270.,260.,10.,3.7],
             [.021,.0215,.0005,2.38]],"Ortatepe Table4 differs")
    scopes=r["scope_displays"]
    require([x["parameter"] for x in scopes]==
            ["resistance","d_inductance","q_inductance","flux"]
            and all(x["absolute_parameter_scale_unknown"] and x["trigger_time_origin_unknown"]
                    and x["horizontal_s_per_div"]==.5 and x["displayed_channel_V_per_div"]==.5
                    and x["view_duration_s"]==6 for x in scopes)
            and scopes[-1]["channels"]["blue_reference"]["late_minus_early_display_divisions"]
            is None,
            "Ortatepe scope display limits differ")
    t=r["thermal_display"]
    rows=t["rows"]
    require(t["caption_conflicts_with_resistance_axis"] is True
            and t["source_narrative_R_Ohm"]==[.154,.234] and t["source_minutes"]==360
            and [x["minutes"] for x in rows]==list(range(0,361,30))
            and t["paired_readable_centers"]==6
            and [x["minutes"] for x in rows if x["delta"] is not None]==[0,30,210,240,270,360]
            and all(x["orange_estimate"]["status"]=="readable_center" for x in rows)
            and sum(x["blue_reference"]["status"]=="partial_visible_ink_not_center"
                    for x in rows)==6
            and rows[11]["blue_reference"]["status"]=="color_occluded_or_missing"
            and rows[11]["delta"] is None,
            "Ortatepe resistance visible marker inventory differs")
    for item,target in ((rows[0],.154),(rows[-1],.234)):
        lo,hi=item["blue_reference"]["interval_Ohm"]
        require(lo<=target<=hi,"Ortatepe narrative endpoint aperture differs")
    require(rows[9]["delta"]["interval_Ohm"][0]>0 and rows[-1]["delta"]["interval_Ohm"][1]<0,
            "Ortatepe signed display discrepancy differs")
    a=r["conditional_native_rows"]
    require([(x["rpm"],x["reference_q_A"],x["actual_R_Ohm"],x["command_R_Ohm"]) for x in a]
            ==[(rpm,iq,y,z) for rpm in (200,500) for iq in (1.,2.,4.)
               for y in (.154,.234) for z in (.154,.234)]
            and all(x["holds"]==600 and x["native_RK4_steps"]==2400
                    and x["independent_local_error_A"]<1e-8 for x in a)
            and all(x["terminal_error_A"]<1e-9 for x in a
                    if x["actual_R_Ohm"]==x["command_R_Ohm"])
            and all(x["terminal_error_A"]>1. for x in a if x["reference_q_A"]==4.
                    and x["actual_R_Ohm"]==.234 and x["command_R_Ohm"]==.154),
            "Ortatepe conditional native resistance scope differs")


def load_ortatepe_display_projection(result_path,result_sha,pdf_path,row,manifest):
    require(type(row) is dict and document_hash(row)==ROW_SHA
            and type(manifest) is dict and document_hash(manifest)==MANIFEST_SHA,
            "canonical Ortatepe catalog/manifest differs")
    require(result_sha==RESULT_SHA,"reviewed Ortatepe display result required")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(len(raw)==54105 and _digest(raw)==RESULT_SHA,"Ortatepe aggregate bytes differ")
    r=json.loads(raw)
    require((json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==raw,
            "noncanonical Ortatepe display aggregate")
    validate(r)
    p=Path(pdf_path).absolute()
    pdf=_file(p.parent,p.name).read_bytes()
    require(len(pdf)==1423002 and pdf.startswith(b"%PDF-") and _digest(pdf)==PDF_SHA,
            "exact Ortatepe VOR identity differs")
    for rel,digest in (PINS|{ENTRY:CODE_SHA}).items():
        require(_digest(_file(ROOT,rel).read_bytes())==digest,
                "Ortatepe runner/core identity differs")
    return r


def render_local_ortatepe_display(r):
    validate(r)
    rows=r["thermal_display"]["rows"]
    native=r["conditional_native_rows"]
    parts=[
        '<section class="local-paper-evidence" data-local-evidence="ortatepe-display-thermal">',
        "<h4>Ortatepe · Fig.4–8显示核验与条件电阻端点电压敏感性</h4>",
        "<p>正式版CC BY-SA 4.0源PDF锁定，本次只校验源/运行器/聚合字节，"
        "不解码原图、不重跑。Table4 LCR参考与SRLS估值：R .154/.158Ω，"
        "Ld 270/258µH，Lq270/260µH，磁链.021/.0215Wb。不是原始测量数据。</p>",
        f"<p>源PDF <code>{PDF_SHA}</code><br>运行器 <code>{CODE_SHA}</code><br>"
        f"聚合 <code>{RESULT_SHA}</code></p>",
        "<p>Fig.4–7示波屏均0.5s/div、0.5V/div，12格可视窗；无DAC物理量换算、"
        "通道绝对偏置或真实触发时间。仅比较同一通道窗口可见色迹位移，"
        "正值向下；不能给出物理参数误差或实际收敛时间。</p>",
        "<table><thead><tr><th>参数标签</th><th>红色估计后−前格数</th>"
        "<th>蓝色参考后−前格数</th></tr></thead><tbody>",
    ]
    def interval(x):
        return "不可读" if x is None else f"[{x[0]:.4g}, {x[1]:.4g}]"
    for x in r["scope_displays"]:
        a=x["channels"]
        parts.append(f"<tr><td>{x['parameter']}</td>"
                     f"<td>{interval(a['red_estimate']['late_minus_early_display_divisions'])}</td>"
                     f"<td>{interval(a['blue_reference']['late_minus_early_display_divisions'])}</td>"
                     "</tr>")
    parts += [
        "</tbody></table><p>Fig.8题注为磁链，轴/图例与正文为电阻；保留冲突。"
        "0–360min每30min十三位置，蓝6可读/6部分遮挡/330min不可见，橙13可读。"
        "部分遮挡不估中心。仅六个配对中心；不是连续轨迹或实验置信区间。</p>",
        "<table><thead><tr><th>分钟</th><th>蓝参考Ω</th><th>橙估计Ω</th>"
        "<th>估计−参考Ω显示区间</th></tr></thead><tbody>",
    ]
    def center(x):
        if x["status"]=="readable_center":
            return f"{x['center_Ohm']:.6f} {interval(x['interval_Ohm'])}"
        return "部分遮挡，未估中心" if x["status"]=="partial_visible_ink_not_center" else "不可见"
    for x in rows:
        delta=x["delta"]
        parts.append(f"<tr><td>{x['minutes']}</td><td>{center(x['blue_reference'])}</td>"
                     f"<td>{center(x['orange_estimate'])}</td>"
                     f"<td>{interval(delta['interval_Ohm'] if delta else None)}</td></tr>")
    parts += [
        "</tbody></table><p>正文R=.154→.234Ω均落入蓝端点可见区间（约52%变化）。"
        "270min正差最大读数约+.006136Ω，360min负差约−.004318Ω；"
        "不证明原文真实连续误差或温度，未恢复同步参考仪器。</p>",
        "<p>条件保持dq电压：实际/指令R各.154/.234Ω、固定200/500rpm、"
        "初始q电流1/2/4A，24工况共14400原生保持/57600 RK4子步；"
        "50µs周期，不是原文PWM/真实热负载或RLS运行。"
        f"独立精确电气参考最大差{max(x['independent_local_error_A'] for x in native):.3g}A。</p>",
        "<table><thead><tr><th>rpm/qA</th><th>实际R/指令R Ω</th>"
        "<th>末端电流偏差 A</th><th>电阻电压差 V</th></tr></thead><tbody>",
    ]
    for x in native:
        parts.append(f"<tr><td>{x['rpm']}/{x['reference_q_A']:g}</td>"
                     f"<td>{x['actual_R_Ohm']:.3f}/{x['command_R_Ohm']:.3f}</td>"
                     f"<td>{x['terminal_error_A']:.6g}</td>"
                     f"<td>{x['voltage_resistive_mismatch_V']:.4g}</td></tr>")
    parts += [
        "</tbody></table><p>暖R旧指令4A末端偏差200/500rpm为1.28566/1.01333A，"
        "不推断作者闭环实际误差。无热方程、温度、作者估计器轨迹或硬件验收。"
        "本次仅核验已审核条件聚合及代码、未核验逐拍账本。</p></section>",
    ]
    return "".join(parts)
