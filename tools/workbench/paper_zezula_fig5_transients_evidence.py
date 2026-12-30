"""Private numerical projection of Zezula Fig.5 transient display evidence."""

import hashlib
import json
import math
from pathlib import Path

from benchmarks import zezula_fig5_transients as z
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI=z.DOI.lower()
ENTRY="benchmarks/frontier_zezula_isc_dtm.py"
ENTRY_SHA="b348094deffaa7390ef70a6ff9fe127c2eeb9b33256614d50222d4edd3f660c7"
DISPLAY_ENTRY="benchmarks/zezula_fig5_transients.py"
CODE_SHA="ed202095d3d8c4d1232643ab2aff9513c07cfb271552bf99f1aeea46ba3539bb"
RESULT_SHA="d310d4432cc1f0128340ccf975720396bd9643727956450cafd12c54d39f3d77"
ROOT=Path(z.__file__).resolve().parents[1]


def _json(raw):
    def unique(items):
        d={}
        for key,v in items:
            require(key not in d,"duplicate Zezula Fig5 aggregate key")
            d[key]=v
        return d
    r=json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)
                                +"\n").encode()==raw,"noncanonical Zezula Fig5 aggregate")
    return r


def _source_pin(pdf_path):
    # Dedicated exact-size source VOR/preprint identity, not wider artifact cap.
    p=Path(pdf_path).absolute()
    require(p.resolve()==p and p.is_file() and p.stat().st_size==z.SOURCE_BYTES,
            "wrong exact Zezula Fig5 PDF path/size")
    h=hashlib.sha256()
    count=0
    with p.open("rb") as f:
        while count<z.SOURCE_BYTES:
            chunk=f.read(min(1024*1024,z.SOURCE_BYTES-count))
            require(bool(chunk),"truncated Zezula Fig5 PDF")
            if not count:
                require(chunk.startswith(b"%PDF-"),"wrong exact Zezula Fig5 PDF identity")
            h.update(chunk)
            count+=len(chunk)
        require(not f.read(1),"oversized Zezula Fig5 PDF")
    require(count==z.SOURCE_BYTES and h.hexdigest()==z.SOURCE_SHA,
            "wrong exact Zezula Fig5 PDF identity")


def load_zezula_fig5_transients_projection(result_path,result_sha,pdf_path,catalog_row):
    require(result_sha==RESULT_SHA,"reviewed Zezula Fig5 result identity required")
    require(type(catalog_row) is dict and catalog_row.get("doi")==DOI
            and catalog_row.get("input_policy")=="operator_local"
            and catalog_row.get("intake_cohort")=="frontier_dec30",
            "Zezula Fig5 canonical catalog identity differs")
    e=catalog_row.get("entrypoint")
    require(type(e) is dict and e.get("path")==ENTRY
            and e.get("module")=="benchmarks.frontier_zezula_isc_dtm"
            and e.get("sha256")==ENTRY_SHA,"Zezula Fig5 existing canonical entrypoint differs")
    require(_digest(_file(ROOT,ENTRY).read_bytes())==ENTRY_SHA
            and _digest(_file(ROOT,DISPLAY_ENTRY).read_bytes())==CODE_SHA,
            "Zezula Fig5 existing canonical/display code differs")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(_digest(raw)==RESULT_SHA,"Zezula Fig5 aggregate identity differs")
    _source_pin(pdf_path)
    r=_json(raw)
    require(r["doi"]==z.DOI and r["source_pdf_sha256"]==z.SOURCE_SHA
            and r["source_kind"]=="arXiv v1 author preprint" and r["source_license"]=="CC BY 4.0"
            and r["decoder"]==z.FITZ_VERSION and r["page"]==8 and r["code_sha256"]==CODE_SHA
            and r["source_data_pending"]==z.SOURCE_DATA_PENDING
            and r["source_data_raw_rows"]==0 and r["display_only"] is True
            and r["actual_speed_signal_available"] is False
            and r["actual_voltage_signal_available"] is False
            and r["source_torque_processed"] is True
            and r["scientific_acceptance"] is False and r["hardware_acceptance"] is False,
            "Zezula Fig5 source/scope differs")
    require(r["source_conditions"]==dict(load_transient=dict(electrical_speed_rad_s=1400.,
                load_nm=[1.,3.],load_rate_nm_s=50.),
            velocity_transient=dict(electrical_speed_rad_s=[1200.,1600.],
                electrical_accel_rad_s2=10000.,load_nm=2.),
            turns_fraction="10/25",r_fiu_ohm=.00174,r_sc_ohm=.01614),
            "Zezula Fig5 source condition differs")
    inventories=r["inventories"]
    require([(q["condition"],q["port"],q["unit"]) for q in inventories]==[
                (cond,port,unit) for cond,port,unit,*_ in z.PANELS]
            and sum(q["paths"] for p in inventories for q in p["paths"])==25
            and all([q["items"] for q in p["paths"]]==list(spec[-1])
                    and all(q["vertical_items"]+q["positive_width_segments"]==q["items"]
                            for q in p["paths"])
                    for p,spec in zip(inventories,z.PANELS,strict=True)),
            "Zezula Fig5 display path inventory differs")
    spec={(cond,port):lim for cond,port,_,_,_,lim,_ in z.PANELS}
    scales={(q["condition"],q["port"]):q["scale_per_pdf_point"] for q in inventories}
    rows=r["rows"]
    require([(q["condition"],q["port"],q["unit"],q["window"],q["display_interval_ms"])
             for q in rows]==[(cond,port,unit,label,[start,end])
                for cond,port,unit,*_ in z.PANELS for label,start,end in z.WINDOWS]
            and r["primary_stroke_allowance_pt"]==1.25 and r["wide_stroke_allowance_pt"]==2.
            and sum(q["primary_derived_lower"] for q in rows)==16
            and sum(q["wide_derived_lower"] for q in rows)==14
            and .989<min(q["common_coverage"] for q in rows)<.991,
            "Zezula Fig5 display window scope differs")
    for q in rows:
        key=(q["condition"],q["port"])
        scale=scales[key]
        num=spec[key][1]-spec[key][0]
        span=num/scale
        e=q["comparisons"]
        require([x["model"] for x in e]==["Euler","Derived"]
                and .989<=q["common_coverage"]<=1.000001,
                "Zezula Fig5 common source support differs")
        for a in e:
            require(math.isfinite(a["center_rms"]) and a["center_rms"]>=0
                    and math.isfinite(a["center_bias"])
                    and a["independent_quadrature_difference"]<1e-14
                    and all(math.isclose(x,y) for x,y in zip(a["primary_interval"],
                        z.bound(a["center_rms"]/scale,num,span,1.25),strict=True))
                    and all(math.isclose(x,y) for x,y in zip(a["wide_interval"],
                        z.bound(a["center_rms"]/scale,num,span,2.),strict=True)),
                    "Zezula Fig5 display allowance arithmetic differs")
        require(q["primary_derived_lower"]==(e[1]["primary_interval"][1]<e[0]["primary_interval"][0])
                and q["wide_derived_lower"]==(e[1]["wide_interval"][1]<e[0]["wide_interval"][0]),
                "Zezula Fig5 bound comparison differs")
    return dict(report=r,result_sha=RESULT_SHA,code_sha=CODE_SHA,pdf_sha=z.SOURCE_SHA,
                canonical_code_sha=ENTRY_SHA)


def _table(headers,rows):
    out=["<table><thead><tr>"]
    out.extend(f"<th>{_h(h)}</th>" for h in headers)
    out.append("</tr></thead><tbody>")
    for row in rows:
        out.append("<tr>")
        out.extend(f"<td>{_h(f'{v:.7g}' if type(v) is float else v)}</td>" for v in row)
        out.append("</tr>")
    return "".join(out)+"</tbody></table>"


def render_local_zezula_fig5_transients(projection):
    r=projection["report"]
    s=r["source_data_pending"]
    rows=r["rows"]
    range_text=f'{s["velocity_member_range"][0]}–{s["velocity_member_range"][1]}'
    max_quad=max(v["independent_quadrature_difference"] for q in rows for v in q["comparisons"])
    def interval(a):
        return f"[{a[0]:.7g}, {a[1]:.7g}]"
    out=['<div class="panel" data-local-evidence="selected-artifact-binding">',
         "<h4>Zezula 2025 Fig5：负载/速度瞬态源图独立数值核验（现有论文）</h4>",
         f"<dl><dt>DOI</dt><dd>{_h(DOI)}</dd>",
         f"<dt>审核 PDF SHA-256</dt><dd><code>{_h(projection['pdf_sha'])}</code></dd>",
         f"<dt>审核结果 SHA-256</dt><dd><code>{_h(projection['result_sha'])}</code></dd>",
         f"<dt>图形校验代码 SHA-256</dt><dd><code>{_h(projection['code_sha'])}</code></dd>",
         f"<dt>既有目录代码 SHA-256</dt><dd><code>{_h(projection['canonical_code_sha'])}</code>"
         "</dd></dl>",
         "<p>arXiv v1 作者预印本，非已取得最终期刊 PDF；CC BY 4.0。"
         "既有 1 N·m 稳态 MAT 实验结果保留，本节不替代该记录，仅审核 Fig5 中/右列。</p>",
         "<h5>原始速度瞬态数据暂未获取</h5>",
         "<p>公开 Zenodo 10.5281/zenodo.15233529；官方 ZIP 目录确认 "
         "velocity_transient.mat，未获取数据。普通 Range 请求 HTTP 429 "
         "（2026-12-30 17:18:45 UTC，无 Retry-After），未改用端点或绕过限制。"
         "原数据 0 行，不把图形当作 ADC/真实时钟、实际转速或电压信号。</p>",
         _table(["归档信息","值"],
                [("ZIP bytes",s["archive_bytes"]),("成员未压缩 bytes",s["velocity_member_size"]),
                 ("成员 CRC32",s["velocity_member_crc32"]),
                 ("官方 ZIP range",range_text)]),
         "<h5>原图条件及可见曲线支持</h5>",
         "<p>10/25 匝，RFIU=1.74 mΩ，Rsc=16.14 mΩ。负载 1→3 N·m（50 N·m/s），"
         "固定电角速度 1400 rad/s；速度 1200→1600 电角 rad/s（10000 rad/s²），"
         "负载 2 N·m。图中 Te 是作者滤波后处理计算的电磁转矩，不是独立原始传感器值。"
         "故障 t_f 为图形相对时标，绝对事件/真实角速度/电压未取得。</p>",
         _table(["条件","端口","单位","测量图线段","Euler 图线段","Derived 图线段"],
                [(q["condition"],q["port"],q["unit"],*(v["positive_width_segments"]
                  for v in q["paths"])) for q in r["inventories"]]),
         "<p>同一横坐标对齐蓝/绿/红源图矢量。阶梯/线性图形的共同支持积分，"
         "不按矢量点推断 ADC 采样周期。负载 iq Euler 有 2 段缺失，"
         "后段共同支持约 99%，不填补缺段、不跨缺口插值。"
         "原图 25 条矢量路径、8 个端口图、32 个重叠窗口（不是独立实验次数）。</p>",
         "<h5>全部原图残差 RMS 与坐标敏感区间</h5>",
         "<p>同图测量/预测中心线比较；每条源线主 ±1.25 pt、宽 ±2 pt，"
         "刻度跨度 ±0.5 pt，均只是图形坐标容差而非物理或统计置信区间。"
         "同窗共同支持，不同采样语义与真实时钟未绑定。</p>",
         _table(["条件","端口/单位","故障相对 ms","支持 %","Euler RMS","Derived RMS",
                 "Euler 主区间","Derived 主区间","Euler 宽区间","Derived 宽区间","宽界分离"],
                [(q["condition"],q["port"]+"/"+q["unit"],str(q["display_interval_ms"]),
                  q["common_coverage"]*100,q["comparisons"][0]["center_rms"],
                  q["comparisons"][1]["center_rms"],
                  interval(q["comparisons"][0]["primary_interval"]),
                  interval(q["comparisons"][1]["primary_interval"]),
                  interval(q["comparisons"][0]["wide_interval"]),
                  interval(q["comparisons"][1]["wide_interval"]),
                  "Derived 较小" if q["wide_derived_lower"] else "区间重叠")
                 for q in rows]),
         "<p>独立二节点 Gauss-Legendre 与精确分段平方积分最大 RMS 差 "
         f"{max_quad:.7g}。"
         "主界 16/32、宽界 14/32 确认 Derived 区间严格较低。速度后段 id/iq/处理后 Te"
         "宽界分离；if 主/宽区间重叠，不能判为确认改善。"
         "负载后段仅 id 宽界分离；故障前 if 两条模型中心误差相同。"
         "源文将速度瞬态额外误差归于 ATO，但图形与轴尺度本身不足以验证因果，"
         "不推断真实速度、测量/电压时标、物理故障或硬件。"
         "无原始 ADC、原作者动态实验复现或本项目科学/硬件验收。</p></div>"]
    return "".join(out)
