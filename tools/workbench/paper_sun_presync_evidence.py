"""Private Sun HFI/active-flux pre-synchronization aggregate only."""
import hashlib
import json
import math
from pathlib import Path

from benchmarks import frontier_sun_presync as sun
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI=sun.DOI
ENTRY="benchmarks/frontier_sun_presync.py"
ROOT=Path(sun.__file__).resolve().parents[1]
CODE_SHA="3e0314d8ff38fa95e5166e1e585ebfa8a7aa66ea837c95aa9e6fe8eb520aec50"
RESULT_SHA="51aeb0dac33a4f05045016857fb3183493ff4d33f71c32947721ac53f9bc3c2d"


def _json(raw):
    def unique(items):
        out={}
        for k,v in items:
            require(k not in out,"duplicate Sun presync JSON key")
            out[k]=v
        return out

    out=json.loads(raw,object_pairs_hook=unique)
    require(type(out) is dict and
            (json.dumps(out,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==raw,
            "noncanonical Sun presync aggregate")
    return out


def _num(x):
    return type(x) in (float,int) and math.isfinite(x)


def _interval(x):
    return type(x) is list and len(x)==2 and all(_num(a) for a in x) and x[0]<=x[1]


def load_sun_presync_projection(result_path,result_sha,pdf_path,catalog_row):
    require(result_sha==RESULT_SHA,"reviewed Sun presync result identity required")
    e=catalog_row["entrypoint"]
    require(catalog_row["doi"]==DOI and catalog_row["input_policy"]=="operator_local"
            and catalog_row["intake_cohort"]=="frontier_dec30" and e is not None
            and e["path"]==ENTRY,"catalog does not bind reviewed Sun presync entrypoint")
    code_sha=_digest(_file(ROOT,ENTRY).read_bytes())
    require(e["sha256"]==code_sha==CODE_SHA,"reviewed Sun presync entrypoint bytes differ")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(_digest(raw)==result_sha,"Sun presync aggregate result identity differs")
    p=Path(pdf_path).absolute()
    require(p.resolve()==p and p.is_file() and p.stat().st_size==sun.PDF_BYTES,
            "wrong exact Sun presync PDF size/path")
    digest=hashlib.sha256()
    count=0
    with p.open("rb") as f:
        while count<sun.PDF_BYTES:
            chunk=f.read(min(1024*1024,sun.PDF_BYTES-count))
            require(bool(chunk),"truncated Sun presync PDF")
            count+=len(chunk)
            digest.update(chunk)
        require(not f.read(1),"oversized Sun presync PDF")
    require(count==sun.PDF_BYTES and digest.hexdigest()==sun.PDF_SHA,
            "wrong exact Sun presync PDF identity")
    r=_json(raw)
    require(r["doi"]==DOI and r["source_url"]==sun.URL
            and r["source_pdf_sha"]==sun.PDF_SHA
            and r["source_render_sha"]=={n:q[-1] for n,q in sun.RENDERS.items()}
            and r["model_sha"]==sun.MODEL_SHA and r["license"]=="CC BY 4.0"
            and r["full_publication_acceptance"] is False and r["hardware_acceptance"] is False,
            "Sun presync source/scope differs")
    s=r["source_display"]
    require([a["case"] for a in s["wrap_rows"]]==["without","with"]
            and [a["reported_deg"] for a in s["wrap_rows"]]==[18.,3.]
            and [a["visible_hfi_observer_offset_px"] for a in s["wrap_rows"]]==[64.,1.5]
            and all(_interval(a["angular_display_deg"]) and a["printed_overlap"] is True
                    and a["angular_display_deg"][0]<=a["reported_deg"]<=a["angular_display_deg"][1]
                    for a in s["wrap_rows"])
            and [a["case"] for a in s["weight_windows"]]==["accel","decel"]
            and [a["visible_10_90_width_px"] for a in s["weight_windows"]]==[15,29]
            and [a["reported_full_region_ms"] for a in s["weight_windows"]]==[8.,12.]
            and all(_interval(a["visible_10_90_ms"])
                    and a["visible_10_90_ms"][1]<a["reported_full_region_ms"]
                    for a in s["weight_windows"])
            and s["source_scope_zoom_ms_div"]==[5.,20.]
            and s["source_region_rpm"]==[120,180]
            and s["source_fig14_15_narrative_only"] is True,
            "Sun presync source display coverage differs")
    c=r["component"]
    require(c["probes"]==63 and 0<=c["max_error"]<1e-12
            and c["antipodal_rejected"] is True
            and c["literal_negative_upper_branch_rejected"] is True
            and math.isclose(abs(c["wrap_vector_deg"]),180.)
            and c["wrap_scalar_deg"]==0.
            and c["inside_edge_dW_per_rpm"]<0
            and c["outside_edge_dW_per_rpm"]==0.
            and c["midpoint_dW_per_rpm"]<c["inside_edge_dW_per_rpm"]
            and [a["angle_difference_deg"] for a in c["midpoint_cases"]]
                ==[-179.,-90.,-3.,0.,3.,90.,179.]
            and all(_num(a["norm"]) and 0<a["norm"]<=1
                    and _num(a["phase_deg"]) for a in c["midpoint_cases"])
            and c["midpoint_cases"][0]["norm"]<.009
            and c["nyquist_hfi_alternating_sample_signs"]==[1,-1,1,-1]
            and c["one_tick_stale_demodulated_sign"]==-1,
            "Sun presync boundary/vector negative differs")
    n=r["native_conditional"]
    a=n["cases"]
    require(n["unique_native_holds"]==1600 and n["unique_native_substeps"]==6400
            and n["source_hfi_estimator_reproduced"] is False
            and n["source_pll_reproduced"] is False
            and [x["case"] for x in a]==["no_presync","conditional_presync","reversed_tangent",
                                        "biased_hfi","stale_hfi","field_weakening_nominal_magnitude"]
            and all(x["accepted_holds"]==800 and x["rejected_prefix_at"] is None
                    and x["source_pi_units_confirmed"] is False
                    and x["assumed_continuous_gain_not_author"] is True
                    and 0<=x["native_port_reference_max"]<1e-12
                    and 0<=x["compiled_correction_reference_max"]<1e-12
                    and x["local_fine_compare_count"]==20 and 0<=x["local_fine_max_Wb"]<4e-6
                    and all(_num(x[k]) and x[k]>=0 for k in (
                        "pretransition_observer_error_deg","fused_transition_max_deg",
                        "minimum_blend_norm","terminal_active_flux_Wb","hfi_epoch_only_max_deg"))
                    for x in a)
            and a[1]["fused_transition_max_deg"]<a[0]["fused_transition_max_deg"]
            and a[2]["fused_transition_max_deg"]>130.
            and a[3]["fused_transition_max_deg"]>2.9
            and math.isclose(a[4]["hfi_epoch_only_max_deg"],.54)
            and a[4]["fused_transition_max_deg"]<a[1]["fused_transition_max_deg"]
            and a[5]["fused_transition_max_deg"]>6.,
            "Sun presync native conditional/negative scope differs")
    return dict(result_sha=result_sha,pdf_sha=sun.PDF_SHA,code_sha=code_sha,report=r)


def render_local_sun_presync(p):
    r=p["report"]
    s=r["source_display"]
    c=r["component"]
    n=r["native_conditional"]
    parts=[
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Sun HFI 与主动磁链预同步</h4>",
        "<p>Electronics 2026 15(16)3526，8月11日更新版精确出版 PDF，CC BY 4.0。"
        "Fig.12/13 原始 PDF 页剪裁渲染字节，不是嵌入源图 RGB；"
        "不分发原图、源波形或作者实现。仅独立数值摘要和条件验证。</p><dl>",
        f"<dt>DOI</dt><dd>{_h(DOI)}</dd>",
        f"<dt>审核 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>审核结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
    ]
    for key,label in (("fig12","Fig.12"),("fig13","Fig.13")):
        parts.append(f"<dt>{label} 源页剪裁 RGB SHA-256</dt><dd>"
                     f"<code>{_h(r['source_render_sha'][key])}</code></dd>")
    parts += [
        "</dl><h5>作者源图显示时间/角度孔径 · 不等于原始采样</h5>",
        "<p>Fig.12 120rpm、5极对，红色 HFI 与蓝色主动磁链估计的可见绕回时间差；"
        "放大时基5ms/div、约69px/div。每条绕回中心允许±5像素，网格±1像素，"
        "与真实角度误差的原始采样统计不同；紫色参考轨迹偏移单列。</p>",
        "<table><thead><tr><th>条件</th><th>红/蓝偏移 px</th><th>紫/蓝偏移 px</th>"
        "<th>条件角度显示区间 °</th><th>正文角度 °</th></tr></thead><tbody>",
    ]
    for a in s["wrap_rows"]:
        lo,hi=a["angular_display_deg"]
        name="未预同步" if a["case"]=="without" else "预同步"
        parts.append(f"<tr><td>{name}</td><td>{a['visible_hfi_observer_offset_px']:.6g}</td>"
                     f"<td>{a['visible_reference_observer_offset_px']:.6g}</td>"
                     f"<td>{lo:.6g}–{hi:.6g}</td><td>{a['reported_deg']:.6g}</td></tr>")
    parts += [
        "</tbody></table><p>Fig.13 蓝色权重放大20ms/div，读取可见10–90%过渡，"
        "每阈值±3像素、网格65–69px/div。与作者120–180rpm全过程的8/12ms定义分开，"
        "不推断实际恒加速度或采样时标。</p>",
        "<table><thead><tr><th>方向</th><th>10–90% 可见宽度 px</th>"
        "<th>10–90% 区间 ms</th><th>正文全过渡 ms</th></tr></thead><tbody>",
    ]
    for a in s["weight_windows"]:
        lo,hi=a["visible_10_90_ms"]
        name="加速" if a["case"]=="accel" else "减速"
        parts.append(f"<tr><td>{name}</td><td>{a['visible_10_90_width_px']}</td>"
                     f"<td>{lo:.6g}–{hi:.6g}</td><td>{a['reported_full_region_ms']:.6g}</td></tr>")
    parts += [
        "</tbody></table><p>Fig.14/15正文报告传统角度台阶39°/95°，"
        "加速估计速度110→70 rpm，减速100→70 rpm；仅来源叙述，不宣称原实验。</p>",
        "<h5>独立数学 · 矢量融合、归一化与时标边界</h5>",
        " <p>源表1 R=3.69Ω Ld=9.141mH Lq=13.742mH ψ=.034Wb p=5，"
        "控制/采样10kHz、速度环1kHz、HFI5kHz，20V方波注入。"
        "Eq38 速度基值1200rpm、λ200。按绝对速度的条件延拓，"
        "末支原文 n≥nhigh 未写绝对值；严格字面负向末支拒绝。</p>",
        f"<p>{c['probes']}个编译矢量探针与独立复数参考最大差 {c['max_error']:.6g}。"
        f"归一化内侧权重导数 {c['inside_edge_dW_per_rpm']:.6g}/rpm、外侧0，"
        f"中点 {c['midpoint_dW_per_rpm']:.6g}/rpm；连续并不保证 C1。"
        f"179°↔−179° 的矢量中点 {c['wrap_vector_deg']:.6g}°（等价180°）"
        "而标量中点0°，精确180°反向、权重.5的零向量明确拒绝。"
        "5kHz载波对10kHz采样的声明相位产生交替符号；失配一拍可翻转同步解调符号，"
        "不代表原 HFI 解调实现。</p>",
        "<table><thead><tr><th>中点角差 °</th><th>融合向量范数</th>"
        "<th>融合角 °</th></tr></thead><tbody>",
    ]
    for a in c["midpoint_cases"]:
        parts.append(f"<tr><td>{a['angle_difference_deg']:.6g}</td><td>{a['norm']:.6g}</td>"
                     f"<td>{a['phase_deg']:.6g}</td></tr>")
    parts += [
        "</tbody></table><h5>条件 OEAL 原生端口与观测器 · 非作者闭环</h5>",
        "<p>两条规定速度轨迹、合成 iq=1 A，id=0/-1 A；"
        f"{n['unique_native_holds']}个原生保持、{n['unique_native_substeps']}个原生 RK4 子步，"
        "独立旋转磁链积分差与独立复数校正、120个局部细积分比较。"
        "初始相差18°，500拍120rpm后80拍上升、100拍180rpm、120拍下降。"
        "源表2的PI是归一化离散实现系数；此处明确假设连续60/s、200/s²，"
        "非作者增益换算，限幅/抗饱和未取得。HFI 用理想角度代理，原 PLL/HFI 未复现。</p>",
        "<table><thead><tr><th>条件分支</th><th>预过渡观测误差 °</th>"
        "<th>融合过渡最大误差 °</th><th>纯HFI时标误差 °</th>"
        "<th>物理主动磁链 Wb</th><th>末端估计磁链 Wb</th>"
        "<th>局部细积分最大差 Wb</th></tr></thead><tbody>",
    ]
    names=("未预同步","条件预同步","切向反号","HFI偏置3°","HFI末端标签旧一拍",
           "弱磁id=-1A、名义磁链")
    for name,a in zip(names,n["cases"],strict=True):
        parts.append(f"<tr><td>{_h(name)}</td><td>{a['pretransition_observer_error_deg']:.6g}</td>"
                     f"<td>{a['fused_transition_max_deg']:.6g}</td>"
                     f"<td>{a['hfi_epoch_only_max_deg']:.6g}</td>"
                     f"<td>{a['physical_active_flux_Wb']:.6g}</td>"
                     f"<td>{a['terminal_active_flux_Wb']:.6g}</td>"
                     f"<td>{a['local_fine_max_Wb']:.6g}</td></tr>")
    parts += [
        "</tbody></table><p>反号失败、近反向病态和弱磁名义幅值错配保留；"
        "旧一拍末端 HFI 最大纯时标误差0.54°，然而本条件轨迹融合最大误差"
        f" {n['cases'][4]['fused_transition_max_deg']:.6g}° &lt; "
        f"{n['cases'][1]['fused_transition_max_deg']:.6g}°，"
        "不能声称旧一拍总是更差。",
        "源文原始采样、实际PI归一化/限幅/抗积分饱和和观测器/HFI/PLL实现仍未知；"
        "不宣称原作者完整控制器、科学或独立硬件验证。</p></div>",
    ]
    return "".join(parts)
