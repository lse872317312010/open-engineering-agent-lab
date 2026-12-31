"""Private calibrated Zhang Hall Fig24 and conditional aperture summaries."""
import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.1109/tie.2025.3645483"
ROW_SHA = "4762350d27c88ee7dd7f89c9be95f67970bcf9e6f3c2b3ec46e5b92a5f4ff015"
MANIFEST_SHA = "e47992bb401d55b0af767c3d8d5607454846b8fb6a061c57159af313bb3d1f85"
RESULT_SHA = "960410127e4a0f7471067066d6b555e2db8173685736774d5938d60c226aefcc"
CODE_SHA = "2f80d94e030fa65799285f36a70fc20f769eb53ca9f34c5e612721713002f9b9"
PDF_SHA = "4828b92f6dfb0cc33aafbe6964921b5b5bd46b68420465b31eeafe2806344273"
ROOT = Path(__file__).resolve().parents[2]
ENTRY = "benchmarks/zhang_hall_dynamic_aperture.py"
PINS = {
    "benchmarks/frontier_zhang_hall.py":
        "3cf26a2c7f976a7649894ebaf2adb61afb8cd1d608d15f421383e0dcfc8bc831",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
RGB = {
    "q": "270b2b428735afff3b870c929d89403eee5011b31d8a3c2a4a573c03b5bd85ff",
    "d": "c8cf6c71a998d64a2ad676b354ed733157e637120786071e930726aeffa819db",
}


def validate(r):
    require(r["doi"] == DOI and r["source_sha256"] == PDF_SHA
            and r["runner_sha256"] == CODE_SHA and r["core_sha256"] == PINS
            and r["source_rpm"] == 600 and r["source_pole_pairs"] == 5
            and r["conditional_interrupt_period_s"] == .0001
            and r["original_scientific_acceptance"] is False
            and r["independent_hardware_acceptance"] is False,
            "Zhang Hall Fig24 identity or acceptance differs")
    display=r["display"]
    require([(d["axis"],d["nominal_samples"],d["target_a"],d["source_response_ms"])
             for d in display] == [("q",46,7.5,4.6),("d",48,-6.,4.8)],
            "Zhang Hall Fig24 display condition differs")
    for d in display:
        require(d["source_rgb_sha256"]==RGB[d["axis"]]
                and d["printed_cursor_interval_overlap"] is True
                and d["cursor_interval_ms"][0]<=d["source_response_ms"]<=d["cursor_interval_ms"][1]
                and [x["ink_registration_px"] for x in d["interval_cases"]]==[1,2]
                and all(x["own_relation"]==x["reference_relation"]=="includes_90_percent"
                        and x["command_amplitude_in_reference_interval"]
                        and x["command_amplitude_in_plateau_interval"]
                        for x in d["interval_cases"]),
                "Zhang Hall Fig24 display uncertainty differs")
    rows=r["conditional_native"]
    require([(a["axis"],a["rpm"],a["variant"]) for a in rows] ==
            [(ax,rpm,mode) for ax in ("q","d") for rpm,mode in (
                (600.,"ideal"),(600.,"dc_offset"),(600.,"anti_previous"),
                (600.,"both_previous"),(0.,"ideal"))],
            "Zhang Hall Fig24 conditional case inventory differs")
    require(sum(a["rejected_temporal_windows"] for a in rows)==284
            and sum(a["methods"]["causal_temporal_fit"]["computed_samples"] for a in rows)==1136
            and all(a["spatial_reference_max_signal"]<1e-12
                    and a["source_inverse_reference_max_a"]<1e-10 for a in rows),
            "Zhang Hall Fig24 native scope differs")
    for a in rows:
        i=a["methods"]["instant"]
        t=a["methods"]["causal_temporal_fit"]
        if a["rpm"]==0:
            require(a["min_temporal_rank"]==1 and t["status"]=="rank_rejected"
                    and i["max_abs_current_error_a"]<1e-10,
                    "Zhang Hall zero-speed rejection differs")
        else:
            require(a["min_temporal_rank"]==3 and a["temporal_reference_max_signal"]<1e-12
                    and t["max_directed_progress"]>1.8 and t["max_abs_current_error_a"]>10,
                    "Zhang Hall temporal fit overshoot differs")
            if a["variant"]=="anti_previous":
                require(i["max_abs_current_error_a"]>3.7,"Zhang Hall epoch negative differs")
            if a["variant"]=="both_previous":
                require(i["max_abs_current_error_a"]<1e-10,"Zhang Hall common epoch differs")


def load_zhang_hall_dynamic_projection(result_path,result_sha,pdf_path,row,manifest):
    require(type(row) is dict and document_hash(row)==ROW_SHA
            and type(manifest) is dict and document_hash(manifest)==MANIFEST_SHA,
            "canonical Zhang Hall Fig24 catalog or manifest differs")
    require(result_sha==RESULT_SHA,"reviewed Zhang Hall Fig24 result required")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(len(raw)==30003 and _digest(raw)==RESULT_SHA,"Zhang Hall Fig24 aggregate differs")
    r=json.loads(raw)
    require((json.dumps(r,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()==raw,
            "noncanonical Zhang Hall Fig24 result")
    validate(r)
    p=Path(pdf_path).absolute()
    require(p.is_file() and p.resolve()==p and p.stat().st_size==1647863,
            "missing, linked or changed Zhang Hall accepted manuscript")
    pdf=p.read_bytes()
    require(len(pdf)==1647863 and pdf.startswith(b"%PDF-") and _digest(pdf)==PDF_SHA,
            "Zhang Hall accepted manuscript identity differs")
    for rel,digest in (PINS|{ENTRY:CODE_SHA}).items():
        require(_digest(_file(ROOT,rel).read_bytes())==digest,
                "Zhang Hall runner/core identity differs")
    return r


def band(x):
    return f"[{x[0]:.3f}, {x[1]:.3f}]"


def render_local_zhang_hall_dynamic(r):
    validate(r)
    parts=[
        '<section class="local-paper-evidence" data-local-evidence="zhang-hall-dynamic-aperture">',
        "<h4>Zhang · Fig.24 霍尔电流估计动态显示与因果窗口</h4>",
        "<p>Bath机构库精确接收稿（非正式版）；补充此前Fig.23静态估计证据。"
        "只展示审阅数值汇总，不重跑模型、不在此读图或解码原始波形。</p>",
        f"<p>源PDF <code>{PDF_SHA}</code><br>运行器 <code>{CODE_SHA}</code><br>"
        f"派生汇总 <code>{RESULT_SHA}</code></p>",
        "<p>原文条件600rpm、5极对（50Hz电气频率）、10kHz中断，"
        "分别 q=0→7.5A、d=0→−6A。图中2ms/div游标（源图嵌入坐标已纠正"
        "垂直翻转）；±0.5pt游标、±1px图框为确定性显示容差，不是ADC精度。"
        "4.6/4.8ms均落在独立游标区间。90%须区分以指令幅度还是以显示终值为分母；"
        "颜色全像素范围加1/2px容差下，两种定义均包含90%，无法独立确认精确交叉点。"
        "不能据此认定作者错误。</p>",
        "<table><thead><tr><th>轴</th><th>游标中心/区间 ms</th>"
        "<th>90%终值/指令进度中心</th><th>全墨迹+1px终值/指令区间</th></tr>"
        "</thead><tbody>",
    ]
    for d in r["display"]:
        g=d["interval_cases"][0]
        parts.append(f'<tr><td>{d["axis"]}</td><td>{d["cursor_center_ms"]:.5f} / '
                     f'{band(d["cursor_interval_ms"])}</td>'
                     f'<td>{d["center_own_plateau_progress"]:.3f}/'
                     f'{d["center_reference_step_progress"]:.3f}</td>'
                     f'<td>{band(g["own_plateau_progress"])} / '
                     f'{band(g["reference_step_progress"])}</td></tr>')
    parts += [
        "</tbody></table>",
        "<p>正向幅值（d轴负阶跃按方向换算）命令7.5/6A在源参考及估计终值"
        "的两个容差区间内。图中标记时间不等于实际采样记录。</p>",
        "<h5>10组条件原生估计与因果孔径</h5>",
        "<p>46/48名义样本仅取自响应标记时间，"
        "不是作者滤波器长度。首末样本相隔4.5/4.7ms（81°/84.6°电角度）。"
        "沿用条件化归一霍尔幅值、相位和系数，不是实测信号单位。"
        "原生Clarke/Park及编译Eq10/11/23与独立复数投影、去直流后中心化2×2拟合比较；"
        "原生瞬时、因果滑动空间均值各1420个估计，1136个有效时间拟合、"
        "284个零速秩1窗口拒绝。时间拟合首90%更快，却因阶跃违反恒定相量假设而大幅超调。"
        "时间戳从首阶跃样本n=0算起，仅条件孔径比较。</p>",
        "<table><thead><tr><th>轴/条件</th><th>时间拟合秩/条件数</th>"
        "<th>均值/拟合首90% ms</th><th>拟合峰值/最大误差 A</th>"
        "<th>瞬时终值 d,q A</th></tr></thead><tbody>",
    ]
    names={"ideal":"理想","dc_offset":"直流偏置","anti_previous":"仅反相通道上一拍角度",
           "both_previous":"双通道共同上一拍角度"}
    for a in r["conditional_native"]:
        method=a["methods"]
        mean=method["trailing_spatial_mean"]
        fit=method["causal_temporal_fit"]
        i=method["instant"]
        zero=a["rpm"]==0
        title="零速" if zero else names[a["variant"]]
        cond="—" if zero else f'{a["max_temporal_condition"]:.2f}'
        fm="拒绝" if zero else f'{fit["first_90_sample_ms"]:.1f}'
        fe="拒绝" if zero else (
            f'{100*fit["max_directed_progress"]:.1f}%/{fit["max_abs_current_error_a"]:.3f}')
        x,y=i["terminal_current_a"]
        parts.append(f'<tr><td>{a["axis"]}/{title}</td><td>{a["min_temporal_rank"]}/{cond}</td>'
                     f'<td>{mean["first_90_sample_ms"]:.1f}/{fm}</td>'
                     f'<td>{fe}</td><td>{x:.4f}, {y:.4f}</td></tr>')
    parts += [
        "</tbody></table>",
        "<p>理想瞬时已知角度同拍正确；均值首90% 4.1/4.3ms，"
        "时间拟合2.5/2.6ms，却有197.0%/185.7%峰值和14.775/11.141A最大误差，"
        "交轴误差8.835/6.736A。直流偏置稳态可由拟合消除，瞬态超调仍在。"
        "仅反相通道偏移一拍 q终值11.2246A（目标7.5A），d阶跃伪q=3.9167A；"
        "两通道共同相位偏移可相消。零速已知角度空间预言机仍可算，"
        "时间直流分离拟合秩1拒绝，非普遍算法零速不可能性。</p>",
        "<p>未取得作者实际MCCF/PLL参数、FOC及电机闭环、Hall/ADC时序或原始数据；"
        "绝非原文控制器动态复现或硬件验收。</p></section>",
    ]
    return "".join(parts)
