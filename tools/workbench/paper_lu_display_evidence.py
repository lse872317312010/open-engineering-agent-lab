"""Private Lu reviewed numerical display and static torque-port projection."""
import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI="10.1587/elex.23.20260124"
ROW_SHA="caa525f945dc8582afab56544b636563c63a692bec53e26ea903f147fd3cc398"
MANIFEST_SHA="00daf1452c7c4e524bb489fabe921391c78b17ae1906694a29e318e4c8be16b7"
RESULT_SHA="5108db7fd0b9a46017afe707dfa02b0265a39ccf063571629ec9d41aabfc0333"
CODE_SHA="d4e0bcb8dd33dab9df4c35cb97bedf501eba51fafe232e1af51e4309e91f3935"
PDF_SHA="f2b8ce09094c5f723f27f030af0c07c84e6c5ee876ffaf722c3a71a78b864de9"
ROOT=Path(__file__).resolve().parents[2]
ENTRY="benchmarks/lu_display_torque_scope.py"
PINS={
    "benchmarks/frontier_lu_composite.py":
        "3182a6ae96f5f31c470028a38f5e677f43ebad1f13f2d147b4c39b345eec649b",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
    "src/oeal/models/pmsm.py":
        "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
PIXELS=[
    "b315cd18df4c4a4d55cbd0a13d2f29b39843d4d2d12c76d8908afc6d5c4f84da",
    "649e1bb05fefda070cdded935a36db0275d47e457817b9cf2850658657bdd74e",
    "559684c4c643bfb11e40b9f980da53bbbe197e2990b4abb9ccd25babcd74499c",
    "144dcf72bd74691a4c24da7d3b8d173b79cbd9a4b92caaba53a1cb1f35d8e228",
]


def validate(r):
    require(r["doi"]==DOI and r["source_pdf_sha256"]==PDF_SHA
            and r["runner_sha256"]==CODE_SHA and r["core_pins"]==PINS
            and r["source_license"]=="CC BY-NC-ND 4.0" and r["decoded_RGB_hashes"]==PIXELS
            and r["page2_png_sha256"]==
            "ca56a7e69cf177888dc6447cf4464032611c304fd6ff61864e485078320fc5e0"
            and r["page5_png_sha256"]==
            "049ecaa90c66e88cfecee2f698d8f2d3fa4770fff567e8846c9e7ddc8378168d"
            and r["source_eq2_first_line_differs_from_second_at_nonzero_iq"] is True
            and r["source_torque_measurement_or_computation_unknown"] is True
            and r["original_settling_threshold_unknown"] is True
            and all(r[k] is False for k in ("original_current_torque_sampling_synchronized",
                    "source_original_controller_reproduced","source_scientific_acceptance",
                    "independent_hardware")),
            "Lu display source/scope differs")
    src=r["source_table"]
    require(src["source_speed_sequence_rpm"]==[200,400,600]
            and src["source_speed_fluctuation_rpm"]==[[-16,16],[-10,8]]
            and src["source_settling_s"]==[.6,.3]
            and src["source_q_ripple_a"]==[.7,.4] and src["source_load_step_nm"]==[0,6]
            and src["table1_manual"]["pole_pairs"]==4 and src["table1_manual"]["flux_wb"]==.175
            and math.isclose(r["ideal_torque_coefficient_Nm_A"],1.05),
            "Lu source displayed conditions differ")
    insets=r["insets"]
    require([(x["figure"],x["method"]) for x in insets]==
            [(f,m) for f in (7,8,9) for m in ("PI","composite")]
            and all([z["threshold"] for z in x["variants"]]==[15,30,45]
                    and set(x["bounds"])=={"4","8"} for x in insets),
            "Lu visible source aperture inventory differs")
    for x,claim in zip(insets[2:4],(.7,.4),strict=True):
        for aperture in ("4","8"):
            a=x["bounds"][aperture]
            require(a["half_peak_to_peak"][0]<=claim<=a["half_peak_to_peak"][1]
                    and not a["peak_to_peak"][0]<=claim<=a["peak_to_peak"][1],
                    "Lu q ripple half/full span scope differs")
    require(insets[4]["bounds"]["8"]["peak_to_peak"][0]>
            insets[5]["bounds"]["8"]["peak_to_peak"][1],
            "Lu torque display spans differ")
    require([(a["method"],a["target_rpm"]) for a in r["speed_steps"]]==
            [(m,s) for m in ("PI","composite") for s in (400,600)]
            and all(a["time_origin_is_visible_response_not_command"]
                    for a in r["speed_steps"]),"Lu conditional settling epochs differ")
    require([a["method"] for a in r["ideal_torque_ports"]]==["PI","composite"]
            and all(a["peak_overlap"] is False and a["hypothetical_RMS_overlap"] is False
                    and a["independent_native_torque_max_Nm"]<1e-12
                    for a in r["ideal_torque_ports"]),"Lu static torque port scope differs")


def load_lu_display_projection(result_path,result_sha,pdf_path,row,manifest):
    require(type(row) is dict and document_hash(row)==ROW_SHA and type(manifest) is dict
            and document_hash(manifest)==MANIFEST_SHA,"canonical Lu catalog/manifest differs")
    require(result_sha==RESULT_SHA,"reviewed Lu display result required")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(len(raw)==31682 and _digest(raw)==RESULT_SHA,"Lu display aggregate bytes differ")
    r=json.loads(raw)
    require((json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==raw,
            "noncanonical Lu display aggregate")
    validate(r)
    p=Path(pdf_path).absolute()
    pdf=_file(p.parent,p.name).read_bytes()
    require(len(pdf)==974061 and pdf.startswith(b"%PDF-") and _digest(pdf)==PDF_SHA,
            "exact Lu publisher PDF identity differs")
    for rel,digest in (PINS|{ENTRY:CODE_SHA}).items():
        require(_digest(_file(ROOT,rel).read_bytes())==digest,"Lu runner/core identity differs")
    return r


def render_local_lu_display(r):
    validate(r)
    parts=[
        '<section class="local-paper-evidence" data-local-evidence="lu-display-torque">',
        "<h4>Lu · Fig.7–9显示幅值、时序与条件理想静态转矩组件</h4>",
        "<p>正式版CC BY-NC-ND 4.0，仅私有数值事实和独立功能诊断；"
        "不输出原图、图像派生品、原始轨迹或授予来源再利用许可。"
        "本次核对PDF/代码/聚合字节，不解码原图或重跑。</p>",
        f"<p>源PDF <code>{PDF_SHA}</code><br>运行器 <code>{CODE_SHA}</code><br>"
        f"聚合 <code>{RESULT_SHA}</code></p>",
        "<p>原图Fig.7速度200→400→600rpm，Fig.8电流、Fig.9转矩分别显示"
        "载荷变化。选定放大窗RGB三阈值、±2px轴及±4/8px色迹显示区间；"
        "以下8px区间并非原始采样或统计置信区间。</p>",
        "<table><thead><tr><th>图/方法</th><th>可见低/高</th><th>中位区间</th>"
        "<th>峰峰值</th><th>峰峰值一半</th></tr></thead><tbody>",
    ]
    def it(x):
        return f"[{x[0]:.4g},{x[1]:.4g}]"
    for x in r["insets"]:
        a=x["bounds"]["8"]
        parts.append(f"<tr><td>{x['figure']}/{x['method']}</td>"
                     f"<td>{it(a['visible_low'])}/{it(a['visible_high'])}</td>"
                     f"<td>{it(a['median'])}</td><td>{it(a['peak_to_peak'])}</td>"
                     f"<td>{it(a['half_peak_to_peak'])}</td></tr>")
    parts += [
        "</tbody></table><p>Fig.7单位rpm，Fig.8单位A，Fig.9单位Nm。速度宽区间包含原文"
        "PI±16及复合−10/+8；原文电流.7/.4A与峰峰值一半相容，"
        "与峰峰值不相容，实际定义未知。Fig.9选窗复合转矩峰峰值范围较窄。</p>",
        "<table><thead><tr><th>方法/目标rpm</th><th>可见超调rpm区间</th>"
        "<th>条件可见中心线时序s</th></tr></thead><tbody>",
    ]
    for x in r["speed_steps"]:
        times=[a["first_halfsecond_within_10rpm_s"] for a in x["conditional_centerline_timing"]
               if a["first_halfsecond_within_10rpm_s"] is not None]
        parts.append(f"<tr><td>{x['method']}/{x['target_rpm']}</td>"
                     f"<td>{it(x['bounds']['8']['overshoot_above_target'])}</td>"
                     f"<td>{it([min(times),max(times)]) if times else '不可读'}</td></tr>")
    parts += [
        "</tbody></table><p>条件时序从首个可见10%响应至首次连续0.5s落入±10rpm；"
        "原文.6/.3s的实际命令边缘/稳定判据未获，不能视为复现。</p>",
        "<p>源表p=4、ψ=.175Wb，Eq2第二行理想幅值不变dq转矩1.05Nm/A；"
        "第一行含idL−iqL，按id=0字面式也给出不同数值。未推断作者程序或真实测量。</p>",
        "<table><thead><tr><th>方法</th><th>分图电流中位A</th><th>分图转矩中位Nm</th>"
        "<th>条件峰值dq计算Nm</th><th>假设RMS换算Nm</th><th>字面Eq2首行Nm</th>"
        "</tr></thead><tbody>",
    ]
    for x in r["ideal_torque_ports"]:
        parts.append(f"<tr><td>{x['method']}</td><td>{it(x['current_display_median_A'])}</td>"
                     f"<td>{it(x['torque_display_median_Nm'])}</td>"
                     f"<td>{it(x['conditional_peak_convention_torque_Nm'])}</td>"
                     f"<td>{it(x['hypothetical_RMS_current_torque_Nm'])}</td>"
                     f"<td>{it(x['printed_eq2_first_line_conditional_id0_Nm'])}</td></tr>")
    parts += [
        "</tbody></table><p>峰值及假设RMS两种计算与各自分图显示中位区间均不交叠；"
        "但是电流/转矩分图不同步，原始测量或计算方式、缩放均未知，不能认定真实转矩"
        "不一致或作者错误。独立原生静态转矩组件误差≤8.88e−16Nm；"
        "无原生动力学、完整原文或独立硬件验收。</p></section>",
    ]
    return "".join(parts)
