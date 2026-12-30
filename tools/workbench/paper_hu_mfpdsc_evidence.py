"""Private Hu MFPDSC source display/conditional native aggregate only."""
import hashlib
import json
import math
from pathlib import Path

from benchmarks import frontier_hu_mfpdsc as hu
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI=hu.DOI
ENTRY="benchmarks/frontier_hu_mfpdsc.py"
ROOT=Path(hu.__file__).resolve().parents[1]
CODE_SHA="df8bc38988f74eb901ea8056d3f511ecea0ccd51770aeb319195d496d490d98a"
RESULT_SHA="242e14e44ba03fb27824cc5d34a0d3193f68b2eafe4e1bb7a037b17e4da4f569"


def _json(raw):
    def unique(items):
        out={}
        for k,v in items:
            require(k not in out,"duplicate Hu MFPDSC JSON key")
            out[k]=v
        return out

    out=json.loads(raw,object_pairs_hook=unique)
    require(type(out) is dict and
            (json.dumps(out,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==raw,
            "noncanonical Hu MFPDSC aggregate")
    return out


def _num(x):
    return type(x) in (float,int) and math.isfinite(x)


def _interval(x):
    return type(x) is list and len(x)==2 and all(_num(a) for a in x) and x[0]<=x[1]


def _source_sha(path):
    # Exact source exceeds the generic aggregate size cap. Strict file identity,
    # resolved path, bounded chunk reads and exact total bytes; no PDF decoding.
    p=Path(path).absolute()
    require(p.resolve()==p and p.is_file() and p.stat().st_size==hu.PDF_BYTES,
            "wrong exact Hu MFPDSC PDF size/path")
    h=hashlib.sha256()
    count=0
    with p.open("rb") as f:
        while count<hu.PDF_BYTES:
            chunk=f.read(min(1024*1024,hu.PDF_BYTES-count))
            require(bool(chunk),"truncated Hu MFPDSC PDF")
            count+=len(chunk)
            h.update(chunk)
        require(not f.read(1),"oversized Hu MFPDSC PDF")
    require(count==hu.PDF_BYTES and h.hexdigest()==hu.PDF_SHA,
            "wrong exact Hu MFPDSC PDF identity")
    return h.hexdigest()


def load_hu_mfpdsc_projection(result_path,result_sha,pdf_path,catalog_row):
    require(result_sha==RESULT_SHA,"reviewed Hu MFPDSC result identity required")
    e=catalog_row["entrypoint"]
    require(catalog_row["doi"]==DOI and catalog_row["input_policy"]=="operator_local"
            and catalog_row["intake_cohort"]=="frontier_dec30" and e is not None
            and e["path"]==ENTRY,"catalog does not bind reviewed Hu MFPDSC entrypoint")
    code_sha=_digest(_file(ROOT,ENTRY).read_bytes())
    require(e["sha256"]==code_sha==CODE_SHA,"reviewed Hu MFPDSC entrypoint bytes differ")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(_digest(raw)==result_sha,"Hu MFPDSC aggregate result identity differs")
    pdf_sha=_source_sha(pdf_path)
    r=_json(raw)
    require(r["doi"]==DOI and r["source_url"]==hu.URL and r["source_pdf_sha"]==pdf_sha
            and r["source_render_sha"]=={str(n):q[-1] for n,q in hu.RENDERS.items()}
            and r["model_sha"]==hu.MODEL_SHA and r["license"]=="CC BY 4.0"
            and r["source_sampling_s"]==hu.TS
            and r["full_publication_acceptance"] is False and r["hardware_acceptance"] is False,
            "Hu MFPDSC source/scope identity differs")
    s=r["source_display"]
    require([a["method"] for a in s["troughs"]]==["PI","MFPCC","MFPDSC"]
            and [a["printed_trough_rpm"] for a in s["troughs"]]==[728.5,681.2,797.1]
            and all(_interval(a["display_trough_rpm"]) and a["printed_overlap"] is True
                    and a["display_trough_rpm"][0]<=a["printed_trough_rpm"]
                    <=a["display_trough_rpm"][1] for a in s["troughs"])
            and len(s["barrows"])==24 and s["bar_overlap_count"]==24
            and {(a["condition"],a["channel"],a["method"]) for a in s["barrows"]}
            =={(x,y,z) for x in ("half","double") for y in ("speed","id","iq","ia")
               for z in ("PI","MFPCC","MFPDSC")}
            and all(_interval(a["display_pct"]) and a["printed_overlap"] is True
                    and a["display_pct"][0]<=a["printed_pct"]<=a["display_pct"][1]
                    for a in s["barrows"])
            and s["narrative_half_mfpdsc_iq_change_pct"]==4.7
            and s["displayed_half_mfpdsc_iq_change_pct"]==7.8
            and s["source_figs_are_display_only"] is True,
            "Hu MFPDSC source display coverage differs")
    c=r["compiler"]
    p=r["scalar"]
    require(c["probes"]==27 and 0<=c["max_error"]<1e-14
            and math.isclose(c["max_endpoint_minus_hold"],1.)
            and [a["k"] for a in p["cases"]]==[.25,.5,1.,1.5,1.9,2.,2.5,3.,3.9,4.]
            and all(a["source_strict"]==(0<a["k"]<4)
                    and a["delay_strict"]==(0<a["k"]<2)
                    and math.isclose(a["source_radius"],abs(1-a["k"]/2))
                    and _num(a["actual_delay_radius"]) and a["actual_delay_radius"]>=0
                    for a in p["cases"])
            and p["cases"][6]["actual_delay_radius"]>1.
            and p["hidden_current_ideal_hold_radius"]>1.47,
            "Hu MFPDSC scalar/hidden-state counterexample differs")
    native=r["native_conditional"]
    require(len(native)==6 and [(a["assumed_flux_Wb"],a["actuation_delay_ticks"]) for a in native]
            ==[(psi,delay) for psi in (.015,.03,.06) for delay in (0,1)]
            and sum(a["accepted_holds"] for a in native)==143
            and sum(a["native_substeps"] for a in native)==1144
            and all(a["accepted_holds"]==a["rejected_prefix_at"]
                    and a["native_substeps"]==a["accepted_holds"]*8
                    and a["assumed_voltage_guard_V"]==20.
                    and a["source_gain_confirmed"] is False
                    and 0<=a["matrix_max_abs_error"]<1e-8
                    and 0<=a["max_same_hold_reference_error"]<2e-8
                    and a["physical_augmented_radius"]>1.45
                    and all(_num(a[k]) for k in ("final_speed_rad_s","final_scaled_current"))
                    for a in native),
            "Hu MFPDSC native prefix/guard scope differs")
    return dict(result_sha=result_sha,pdf_sha=pdf_sha,code_sha=code_sha,report=r)


def render_local_hu_mfpdsc(p):
    r=p["report"]
    s=r["source_display"]
    parts=[
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Hu MFPDSC 直接预测速度控制</h4>",
        "<p>Actuators 2026 15(10)549，精确出版 PDF 51,605,533 字节，CC BY 4.0。"
        "核对 Fig.4/7 源页剪裁渲染、非嵌入图像原始 RGB 字节；"
        "不分发源图、实际原始采样或作者实现。</p><dl>",
        f"<dt>DOI</dt><dd>{_h(DOI)}</dd>",
        f"<dt>审核 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>审核结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
    ]
    for key,name in ((377,"Fig.4"),(395,"Fig.7")):
        parts.append(f"<dt>{name} 源页剪裁 RGB SHA-256</dt><dd>"
                     f"<code>{_h(r['source_render_sha'][str(key)])}</code></dd>")
    parts += [
        "</dl><h5>作者真实源图显示 · 不是原始采样或整篇复现</h5>",
        "<p>Fig.4 1000 rpm、80%额定负载突加。可见红线极值区间（3px显示孔径）"
        "与三条图中标注相容；不是从原始数据独立计算的峰值或置信区间。</p>",
        "<table><thead><tr><th>方法</th><th>显示最低转速 rpm</th>"
        "<th>图中标注 rpm</th><th>标注转速下降 rpm</th></tr></thead><tbody>",
    ]
    for a in s["troughs"]:
        lo,hi=a["display_trough_rpm"]
        parts.append(f"<tr><td>{_h(a['method'])}</td><td>{lo:.6g}–{hi:.6g}</td>"
                     f"<td>{a['printed_trough_rpm']:.6g}</td>"
                     f"<td>{a['reported_drop_rpm']:.6g}</td></tr>")
    parts += [
        "</tbody></table><p>原文报告 PI/MFPCC/MFPDSC 恢复 "
        "1.223/.737/.304 s；600→1200 rpm 调节时间 .365/.303/.226 s，"
        "1200→600 rpm .541/.351/.232 s。未从原始日志独立验证其时间。</p>",
        f"<p>Fig.7 图示全部{s['bar_overlap_count']}/24柱标注与读取长度区间相容。"
        "作者改变控制内部估计的电感而非实际物理电感，"
        "无载条件；柱为幅度变化大小，不能推断增减方向。"
        "MFPDSC 半电感 iq 图标注7.8% vs 正文4.7%，保留差异，不认定作者错误。</p>",
        "<table><thead><tr><th>电感</th><th>通道</th><th>方法</th>"
        "<th>显示区间 %</th><th>图示标注 %</th></tr></thead><tbody>",
    ]
    for a in s["barrows"]:
        lo,hi=a["display_pct"]
        name="0.5×" if a["condition"]=="half" else "2×"
        parts.append(f"<tr><td>{name}</td><td>{_h(a['channel'])}</td><td>{_h(a['method'])}</td>"
                     f"<td>{lo:.6g}–{hi:.6g}</td><td>{a['printed_pct']:.6g}</td></tr>")
    c=r["compiler"]
    z=r["scalar"]
    parts += [
        "</tbody></table><h5>独立条件数学 · 端点积分、真实命令队列与内部电流</h5>",
        f"<p>{c['probes']}个编译探针，独立核验最大差 {c['max_error']:.6g}。"
        "归一化 y=速度、x=电流贡献、u=电压增量，恒定电流斜率时端点 y+x+u "
        "与连续保持 y+x+u/2 不同；双拍同一命令 y+2f+2u "
        "不等于一拍实际队列 y+2f+u_prev+u。"
        "论文标量无延迟 z=1−Kz/2 稳定范围0&lt;Kz&lt;4；"
        "实际一拍命令延迟的独立标量条件特征 z²−z+Kz/2，范围0&lt;Kz&lt;2。"
        "这不证明作者实际 PWM 队列语义。</p>",
        f"<p>保留理想恒定电流斜率物理状态及 Eq35 前差分估计时，"
        f"假设统一增益的三状态谱半径 {z['hidden_current_ideal_hold_radius']:.9g}；"
        "它是条件内部状态反例，不认定作者实际控制器不稳定。</p>",
        "<table><thead><tr><th>Kz</th><th>无延迟标量半径</th>"
        "<th>一拍延迟半径</th><th>无延迟/延迟严格稳定</th></tr></thead><tbody>",
    ]
    for a in z["cases"]:
        flags="/".join("是" if a[k] else "否" for k in ("source_strict","delay_strict"))
        parts.append(f"<tr><td>{a['k']:.6g}</td><td>{a['source_radius']:.6g}</td>"
                     f"<td>{a['actual_delay_radius']:.6g}</td><td>{flags}</td></tr>")
    parts += [
        "</tbody></table><h5>条件 OEAL 原生 q/机械端口 · 六个电压保护拒绝前缀</h5>",
        "<p>源表1 R=.165Ω、L=.45mH、J=1.89e−5kg·m²、p=4、"
        "电流采样/PWM 20kHz；磁链 .015/.03/.06Wb为假设，id理想钳位、无负载，"
        "非原作者 RESO/d轴/物理速度控制。实际 αz/αq、磁链、限幅、滤波与电压装载时标未确认。"
        "20V 命令保护阈值只是合成边界，不是作者物理限幅。"
        "143个已接受保持周期、1144原生子步；独立相同实际发出保持电压矩阵指数参考。</p>",
        "<table><thead><tr><th>假设磁链 Wb</th><th>实际延迟拍</th>"
        "<th>增广谱半径</th><th>已接受保持/拒绝索引</th>"
        "<th>同保持参考最大差（归一化）</th></tr></thead><tbody>",
    ]
    for a in r["native_conditional"]:
        parts.append(f"<tr><td>{a['assumed_flux_Wb']:.6g}</td>"
                     f"<td>{a['actuation_delay_ticks']}</td><td>{a['physical_augmented_radius']:.6g}</td>"
                     f"<td>{a['accepted_holds']}/{a['rejected_prefix_at']}</td>"
                     f"<td>{a['max_same_hold_reference_error']:.6g}</td></tr>")
    parts += [
        "</tbody></table><p>全部条件保护拒绝均保留；原文报告稳定实验和本地假设反例严格分开。"
        "不得据本反例认定作者实际控制器不稳定，不宣称原控制器完整复现或独立硬件验证。</p></div>",
    ]
    return "".join(parts)
