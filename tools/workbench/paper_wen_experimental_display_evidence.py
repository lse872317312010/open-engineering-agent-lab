"""Private numerical-only projection of existing Wen Fig10–16 display evidence."""

import hashlib
import json
import math
from pathlib import Path

from benchmarks import wen_experimental_display as w
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = w.DOI
ENTRY = "benchmarks/frontier_wen_rls.py"
ENTRY_SHA = "c86b6ca675e336d2c1b120f535d44351b3f6585232c5f72a81fe25da67c6e862"
DISPLAY_ENTRY = "benchmarks/wen_experimental_display.py"
CODE_SHA = "b9500ba87c9042b5dcd33f9ea5d58f1cb6d3a3196c3705996787b4baa3e706bd"
RESULT_SHA = "7e1462e4a1e97c604851ba8c060e714cdec9d53cb99c8d30a4f150ba91e757c2"
ROOT = Path(w.__file__).resolve().parents[1]


def _json(raw):
    def unique(items):
        d={}
        for key,v in items:
            require(key not in d,"duplicate Wen display aggregate key")
            d[key]=v
        return d
    r=json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)
                                +"\n").encode()==raw,"noncanonical Wen display aggregate")
    return r


def _source_pin(pdf_path):
    # Dedicated exact-size PDF verification. No change to shared artifact cap.
    p=Path(pdf_path).absolute()
    require(p.resolve()==p and p.is_file() and p.stat().st_size==w.SOURCE_BYTES,
            "wrong exact Wen PDF path/size")
    h=hashlib.sha256()
    count=0
    with p.open("rb") as f:
        while count<w.SOURCE_BYTES:
            chunk=f.read(min(1024*1024,w.SOURCE_BYTES-count))
            require(bool(chunk),"truncated Wen PDF")
            if not count:
                require(chunk.startswith(b"%PDF-"),"wrong exact Wen PDF identity")
            h.update(chunk)
            count+=len(chunk)
        require(not f.read(1),"oversized Wen PDF")
    require(count==w.SOURCE_BYTES and h.hexdigest()==w.SOURCE_SHA,"wrong exact Wen PDF identity")


def load_wen_experimental_display_projection(result_path,result_sha,pdf_path,catalog_row):
    require(result_sha==RESULT_SHA,"reviewed Wen display result identity required")
    require(type(catalog_row) is dict and catalog_row.get("doi")==DOI
            and catalog_row.get("input_policy")=="bundled"
            and catalog_row.get("source_status")=="source_equations_transcription"
            and catalog_row.get("intake_cohort")=="frontier_dec30",
            "Wen display canonical catalog identity differs")
    e=catalog_row.get("entrypoint")
    require(type(e) is dict and e.get("path")==ENTRY
            and e.get("module")=="benchmarks.frontier_wen_rls"
            and e.get("sha256")==ENTRY_SHA,"Wen display existing canonical entrypoint differs")
    require(_digest(_file(ROOT,ENTRY).read_bytes())==ENTRY_SHA
            and _digest(_file(ROOT,DISPLAY_ENTRY).read_bytes())==CODE_SHA,
            "Wen display existing canonical/display code differs")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(_digest(raw)==RESULT_SHA,"Wen display aggregate identity differs")
    _source_pin(pdf_path)
    r=_json(raw)
    require(r["doi"]==DOI and r["source_sha256"]==w.SOURCE_SHA
            and r["source_url"]==w.SOURCE_URL and r["source_bytes"]==w.SOURCE_BYTES
            and r["source_kind"]=="publisher VOR" and r["source_license"]=="CC BY 4.0"
            and r["raster_sha256"]=={str(k):v for k,v in w.RASTERS.items()}
            and r["code_sha256"]==CODE_SHA and r["display_only"] is True
            and r["raw_data_available"] is False and r["raw_rows"]==0
            and r["source_ripple_definition_known"] is False
            and r["source_adc_synchronous_voltage_and_pi_gains_known"] is False
            and r["scientific_acceptance"] is False and r["hardware_acceptance"] is False,
            "Wen display source/scope differs")
    s=r["source_conditions"]
    require(s["mechanical_speed_rpm"]==600. and s["load_nm"]==75. and s["pole_pairs"]==5
            and s["electrical_frequency_hz"]==50.
            and s["true_delta_mH"]==list(w.TRUE_DELTA_MH)
            and s["fig14_a_time_ms_div"]==40. and s["fig14_b_time_ms_div"]==10.
            and s["half_flux_in_algorithm_only"] is True and s["half_R_in_algorithm_only"] is True
            and r["source_fig13_caption_direction"]=="0 to 10"
            and r["source_fig13_body_direction"]=="10 to 0"
            and r["source_fig13_display_has_both"] is True
            and r["display_pixel_allowance"]==2. and r["wide_pixel_allowance"]==4.,
            "Wen source conditions differ")
    fft=r["source_fft"]
    require([f["figure"] for f in fft]==[10,11,12]
            and [f["body_thd_pct"] for f in fft]==list(w.BODY_THD)
            and [f["graphic_thd_pct"] for f in fft]==list(w.LABEL_THD)
            and [f["body_graphic_rounding_compatible"] for f in fft]==[True,False,True]
            and [f["fundamental_label_A"] for f in fft]==list(w.FUNDAMENTAL_A)
            and fft[1]["partial_display_rss_interval_pct"][0]>
                fft[0]["partial_display_rss_interval_pct"][1],
            "Wen FFT original label/partial-band scope differs")
    for f in fft:
        lo,hi=f["partial_display_rss_interval_pct"]
        midpoint=f["visible_100_to_1950Hz_rss_pct"]
        require(f["visible_harmonic_count"]==38 and f["complete_thd_from_display"] is False
                and 0<=lo<=midpoint<=hi
                and f["independent_difference_pct"]<1e-12
                and all(math.isclose(x,y) for x,y in zip(
                    f["conditional_unshown_rss_pct_interval"],
                    [math.sqrt(max(0.,f["graphic_thd_pct"]**2-hi**2)),
                     math.sqrt(max(0.,f["graphic_thd_pct"]**2-lo**2))],strict=True)),
                "Wen FFT partial interval arithmetic differs")
    for rows,specs in ((r["steady_display"],w.STEADY),(r["transient_display"],w.TRANSIENT)):
        require(set(rows)==set(specs),"Wen source scope inventory differs")
        for name,q in rows.items():
            page,_,_,_,span,scale,unit=specs[name]
            v=q["center"]
            pp=q["visible_peak_to_peak"]
            require(q["page"]==page and q["unit"]==unit and .3<=q["column_coverage"]<=1.
                    and q["pixel_count"]>0 and q["visible_min"]<=v<=q["visible_max"]
                    and math.isclose(pp,q["visible_max"]-q["visible_min"])
                    and all(math.isclose(a,b) for a,b in zip(
                        q["center_interval"],w.interval(v*span/scale,scale,span),strict=True))
                    and all(math.isclose(a,b) for a,b in zip(
                        q["wide_center_interval"],w.interval(v*span/scale,scale,span,4.),
                        strict=True))
                    and all(math.isclose(a,max(0.,b)) for a,b in zip(
                        q["peak_to_peak_interval"],w.interval(pp*span/scale,scale,span),
                        strict=True))
                    and all(math.isclose(a,max(0.,b)) for a,b in zip(
                        q["wide_peak_to_peak_interval"],w.interval(pp*span/scale,scale,span,4.),
                        strict=True)),"Wen displayed scope calibration differs")
    for n in range(10,13):
        q=r["steady_display"][f"fig{n}_torque"]
        require(q["body_ripple_pct"]==w.TORQUE_RIPPLE_PCT[n-10]
                and math.isclose(q["conditional_pp_over_75Nm_pct"],
                                 100*q["visible_peak_to_peak"]/75)
                and q["conditional_pp_over_75Nm_interval_pct"]==[
                    100*x/75 for x in q["peak_to_peak_interval"]]
                and q["conditional_wide_pp_over_75Nm_interval_pct"]==[
                    100*x/75 for x in q["wide_peak_to_peak_interval"]],
                "Wen conditional torque normalization differs")
    t=r["transient_display"]
    for window in ("before","middle","after"):
        f=t[f"fig15_iq_{window}"]
        rr=t[f"fig16_iq_{window}"]
        require(math.isclose(r["flux_half_minus_R_half_center_A"][window],
                             f["center"]-rr["center"])
                and r["flux_vs_R_display_intervals_overlap"][window] is True
                and max(f["center_interval"][0],rr["center_interval"][0])<=
                    min(f["center_interval"][1],rr["center_interval"][1]),
                "Wen flux-vs-R source display comparison differs")
    return dict(report=r,result_sha=RESULT_SHA,code_sha=CODE_SHA,pdf_sha=w.SOURCE_SHA,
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


def _interval(a):
    return f"[{a[0]:.7g}, {a[1]:.7g}]"


def render_local_wen_experimental_display(projection):
    r=projection["report"]
    f=r["source_fft"]
    s,t=r["steady_display"],r["transient_display"]
    out=['<div class="panel" data-local-evidence="selected-artifact-binding">',
         "<h4>Wen 2026 Fig10–16：原作者硬件实验显示证据（现有论文）</h4>",
         f"<dl><dt>DOI</dt><dd>{_h(DOI)}</dd>",
         f"<dt>原始期刊 PDF SHA-256</dt><dd><code>{_h(projection['pdf_sha'])}</code></dd>",
         f"<dt>审核结果 SHA-256</dt><dd><code>{_h(projection['result_sha'])}</code></dd>",
         f"<dt>显示审核代码 SHA-256</dt><dd><code>{_h(projection['code_sha'])}</code></dd>",
         f"<dt>既有目录代码 SHA-256</dt><dd><code>{_h(projection['canonical_code_sha'])}</code>"
         "</dd></dl>",
         "<p>公共期刊正式版本 21 页，CC BY 4.0；五页 1203×1700 RGB PPM 仅用于本地"
         "哈希及固定坐标数值审核，不输出图形。既有 Eq11、6 条轨迹/3600 个保持与 54 个"
         "RLS 条件的 OEAL 条目保留，不把本次显示审核替代为新仿真或新论文。</p>",
         "<h5>作者工况与原始 FFT 标签冲突</h5>",
         "<p>600 rpm（机械）、5 极对、75 N·m 负载，50 Hz 电角基波。100 µs 控制周期；"
         "作者称 RLS 更新约 32 µs。名义机械功率 4.7124 kW，不是测量功率。"
         "原图 0–2 kHz；去掉 DC 与截断的 50 Hz 基波，只比较 100–1950 Hz 的"
         "114 个可见谐波柱。显示 RSS 不是完整 THD。</p>",
         _table(["图号","正文 THD %","图中 THD %","基波标签 A","可见频带 RSS %",
                 "主区间 %","条件未显示 RSS %"],
                [(q["figure"],q["body_thd_pct"],q["graphic_thd_pct"],
                  q["fundamental_label_A"],q["visible_100_to_1950Hz_rss_pct"],
                  _interval(q["partial_display_rss_interval_pct"]),
                  _interval(q["conditional_unshown_rss_pct_interval"])) for q in f]),
         "<p>Fig11 的 8.21% 图中标签与正文 8.61% 相差 0.40 个百分点，非两位小数"
         "舍入可解释。Fig11 可见频带主区间严格大于 Fig10，尽管全 THD 标签下降。"
         "未显示 RSS 仅在同一归一化及不相交频带平方和假设下成立，未获得原始 FFT 或确认"
         "完整频域能量；不能由此判定作者方法失效。</p>",
         "<h5>稳态误差、电感及转矩图线（不是 ADC）</h5>",
         "<p>主 ±2 px、宽 ±4 px 是描线/标尺坐标敏感区间，不是测量不确定度或统计置信区间。"
         "以下中心与峰峰值为可见笔画，不是原始时域采样 RMS。</p>",
         _table(["图线","单位","中心","主中心区间","宽中心区间","可见峰峰值",
                 "主峰峰区间","宽峰峰区间"],
                [(k,q["unit"],q["center"],_interval(q["center_interval"]),
                  _interval(q["wide_center_interval"]),q["visible_peak_to_peak"],
                  _interval(q["peak_to_peak_interval"]),
                  _interval(q["wide_peak_to_peak_interval"])) for k,q in s.items()]),
         _table(["转矩图","作者纹波 %","条件峰峰值 / 75 N·m %",
                 "条件主区间 %","条件宽区间 %"],
                [(n,s[f"fig{n}_torque"]["body_ripple_pct"],
                  s[f"fig{n}_torque"]["conditional_pp_over_75Nm_pct"],
                  _interval(s[f"fig{n}_torque"]["conditional_pp_over_75Nm_interval_pct"]),
                  _interval(s[f"fig{n}_torque"]["conditional_wide_pp_over_75Nm_interval_pct"]))
                 for n in (10,11,12)]),
         "<p>作者转矩纹波定义不明；不能把条件峰峰值/75 N·m 等同原值。Fig10 "
         "主区间与报告 15% 不相交，宽区间覆盖报告值，不推断作者测量错误。"
         "名义电感偏差 −10.8/+19.85 mH，保留 Fig11/12 显示区间。</p>",
         "<h5>瞬态、参数扰动与时钟边界</h5>",
         "<p>Fig13 标题 0→10 A，正文 10→0 A；图中两步皆有。Fig14a 为 40 ms/div，"
         "Fig14b 为 10 ms/div，不跨图同步、不从图形推断 ADC 时标。Fig15/16 是算法内"
         "磁链或电阻各减半，不是实体参数变化。</p>",
         _table(["图线","单位","中心","主区间","宽区间","峰峰值"],
                [(k,q["unit"],q["center"],_interval(q["center_interval"]),
                  _interval(q["wide_center_interval"]),q["visible_peak_to_peak"])
                 for k,q in t.items()]),
         _table(["窗口","磁链减半 iq A","电阻减半 iq A","显示中心差 A",
                 "主区间比较"],
                [(window,t[f"fig15_iq_{window}"]["center"],t[f"fig16_iq_{window}"]["center"],
                  r["flux_half_minus_R_half_center_A"][window],
                  "重叠" if r["flux_vs_R_display_intervals_overlap"][window] else "分离")
                 for window in ("before","middle","after")]),
         "<p>全部三个配对主区间重叠，不能确认定量敏感性或因果。作者原始数据仅依请求，"
         "原数据 0 行，无实测同步 ADC/电压、原始转矩/FFT 数据或完整 PI 参数。"
         "本节显示源证据，不宣布原作者闭环复现、科学验收或硬件验收。</p></div>"]
    return "".join(out)
