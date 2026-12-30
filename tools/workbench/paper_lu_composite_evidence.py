"""Private Lu composite numerical evidence; no source or derivative graphics."""
import json
import math
from pathlib import Path

from benchmarks import frontier_lu_composite as l
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI=l.DOI
ENTRY="benchmarks/frontier_lu_composite.py"
CODE_SHA="3182a6ae96f5f31c470028a38f5e677f43ebad1f13f2d147b4c39b345eec649b"
RESULT_SHA="4e938332ee7b3b129f12119425830f41dfa6c3706a50c05dfc69f10541da97cd"
CORE_PINS=l.CORE_PINS
ROOT=Path(l.__file__).resolve().parents[1]


def _json(raw):
    def unique(items):
        d={}
        for k,v in items:
            require(k not in d,"duplicate Lu aggregate key")
            d[k]=v
        return d
    r=json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)
                                 +"\n").encode()==raw,"noncanonical Lu aggregate")
    return r


def _interval(x):
    return (type(x) is list and len(x)==2 and all(type(v) in (int,float) and math.isfinite(v)
                                                 for v in x) and x[0]<=x[1])


def load_lu_composite_projection(result_path,result_sha,pdf_path,catalog_row):
    require(result_sha==RESULT_SHA,"reviewed Lu composite result identity required")
    require(type(catalog_row) is dict and catalog_row.get("doi")==DOI
            and catalog_row.get("input_policy")=="operator_local"
            and catalog_row.get("intake_cohort")=="frontier_dec30",
            "Lu canonical catalog identity differs")
    e=catalog_row.get("entrypoint")
    require(type(e) is dict and e.get("path")==ENTRY
            and e.get("module")=="benchmarks.frontier_lu_composite"
            and e.get("sha256")==CODE_SHA,"Lu canonical catalog entrypoint differs")
    require(_digest(_file(ROOT,ENTRY).read_bytes())==CODE_SHA
            and all(_digest(_file(ROOT,name).read_bytes())==digest
                    for name,digest in CORE_PINS.items()),
            "Lu benchmark/native code identity differs")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(_digest(raw)==RESULT_SHA,"Lu aggregate identity differs")
    p=Path(pdf_path).absolute()
    require(p.resolve()==p and p.is_file() and p.stat().st_size==l.PDF_BYTES,
            "wrong exact Lu PDF path/size")
    pdf=_file(p.parent,p.name).read_bytes()
    require(pdf.startswith(b"%PDF-") and len(pdf)==l.PDF_BYTES
            and _digest(pdf)==l.PDF_SHA,"wrong exact Lu PDF identity")
    r=_json(raw)
    require(r["doi"]==DOI and r["source_pdf_sha256"]==l.PDF_SHA
            and r["source_license"]=="CC BY-NC-ND 4.0"
            and r["code_sha256"]==CODE_SHA and r["core_sha256"]==CORE_PINS
            and r["source_raw_rows"]==0
            and r["source_speed_loop_reproduced"] is False
            and r["scientific_acceptance"] is False and r["hardware_acceptance"] is False,
            "Lu source/scope differs")
    s=r["source"]
    require(s["render3_sha"]==l.RENDER3_SHA and s["render4_sha"]==l.RENDER4_SHA
            and s["table1_manual"]==dict(rated_voltage_v=380.,r_ohm=l.R,l_h=l.L,
                pole_pairs=l.P,flux_wb=l.PSI,rated_rpm=2500,rated_torque_nm=15.)
            and s["source_speed_sequence_rpm"]==[200,400,600]
            and s["source_speed_fluctuation_rpm"]==[[-16,16],[-10,8]]
            and s["source_settling_s"]==[.6,.3] and s["source_q_ripple_a"]==[.7,.4]
            and s["source_load_step_nm"]==[0,6],"Lu source numerical identity differs")
    f=r["filter"]
    d=f["comparisons"]
    require([(x["column_px"],x["stroke"],x["k"]) for x in d]==[
        (col,color,k) for col in (950,1037,1165,1250) for color,k in
        (("red",2.),("blue",1.4),("green",.8))]
        and all(_interval(x["frequency_rad_s"]) and _interval(x["display_db"])
                and _interval(x["conditional_db"])
                and x["overlap"]==(max(x["display_db"][0],x["conditional_db"][0])<=
                    min(x["display_db"][1],x["conditional_db"][1]))
                for x in d)
        and sum(x["overlap"] for x in d)==5
        and math.isclose(f["assumed_omega_rad_s"],math.tau*50)
        and f["assumed_ts_s"]==.0001
        and f["finite_dc_gain_load_error_possible"] is True,
        "Lu display/frequency scope differs")
    checks=f["shared_shape_checks"]
    require([x["column_px"] for x in checks]==[950,1037,1165,1250]
            and all(len(x["shared_shape_intervals"])==3
                    and all(_interval(v) for v in x["shared_shape_intervals"])
                    and x["common_parameter_overlap"] is False
                    and max(v[0] for v in x["shared_shape_intervals"])>
                        min(v[1] for v in x["shared_shape_intervals"]) for x in checks),
            "Lu common shape witness differs")
    for col in checks:
        source=[x for x in d if x["column_px"]==col["column_px"]]
        expected=[[x["k"]*math.sqrt(10**(-x["display_db"][1]/10)-1),
                   x["k"]*math.sqrt(10**(-x["display_db"][0]/10)-1)] for x in source]
        require(all(math.isclose(a,b) for row,ref in
                    zip(col["shared_shape_intervals"],expected,strict=True)
                    for a,b in zip(row,ref,strict=True)), "Lu shared shape derivation differs")
    rows=f["rows"]
    require([x["k"] for x in rows]==[.5,.8,1.4,1.414,2.]
            and all(x["dc_gain"]==0. and math.isclose(x["peak_gain"],1.)
                    and x["max_pole"]<1. and x["transfer_reference_max"]<1e-12
                    and abs(x["step_terminal"])<1e-6 for x in rows),
            "Lu BPF recurrence scope differs")
    n=r["native"]
    a=n["rows"]
    require(n["native_holds"]==16 and n["native_substeps"]==128
            and [(x["rpm"],x["ts_s"],x["branch"]) for x in a]==[
                (rpm,ts,b) for rpm in (200.,400.,600.) for ts in (50e-6,100e-6,200e-6)
                for b in ("electrical_correct","double_p_literal")]
            and sum(x["rejected"] for x in a)==2
            and all(x["command_v"]>200 and x["branch"]=="double_p_literal" for x in a
                    if x["rejected"])
            and all(x["command_v"]<=200 and x["native_exact_reference_a"]<4e-10
                    and x["compiler_voltage_reference_v"]<1e-12
                    and x["missing_q_input_euler_error_a"]>0.
                    and math.isclose(x["stale_equilibrium_target_error_a"],math.hypot(.1,.25))
                    for x in a if not x["rejected"])
            and all(not x["rejected"] and x["euler_target_error_a"]<1e-12
                    and x["native_target_error_a"]<.012 for x in a
                    if x["branch"]=="electrical_correct")
            and max(x["native_target_error_a"] for x in a
                    if x["branch"]=="double_p_literal" and not x["rejected"])>3.,
            "Lu native branch scope differs")
    return dict(report=r,result_sha=RESULT_SHA,code_sha=CODE_SHA,pdf_sha=l.PDF_SHA)


def _table(headers,rows):
    parts=["<table><thead><tr>"]
    parts.extend(f"<th>{_h(x)}</th>" for x in headers)
    parts.append("</tr></thead><tbody>")
    for row in rows:
        parts.append("<tr>")
        parts.extend(f"<td>{_h(f'{x:.7g}' if type(x) in (int,float) else x)}</td>" for x in row)
        parts.append("</tr>")
    return "".join(parts)+"</tbody></table>"


def _band(x):
    return f"{x[0]:.7g}–{x[1]:.7g}"


def render_local_lu_composite(view):
    r=view["report"]
    s=r["source"]
    f=r["filter"]
    n=r["native"]
    parts=[
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Lu/Kang/Shen 2026 复合调节器与死拍电流</h4>",
        "<p>IEICE Electronics Express 23(13)20260124，6页精确出版PDF；"
        "CC BY-NC-ND 4.0。仅归属源数值事实和独立条件计算，"
        "不分发原文、原图、裁剪/衍生图或作者代码。</p><dl>",
        f"<dt>DOI</dt><dd>{_h(DOI)}</dd>",
        f"<dt>审核 PDF SHA-256</dt><dd><code>{_h(view['pdf_sha'])}</code></dd>",
        f"<dt>审核结果 SHA-256</dt><dd><code>{_h(view['result_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(view['code_sha'])}</code></dd>",
        f"<dt>本地页3渲染 SHA-256</dt><dd><code>{_h(s['render3_sha'])}</code></dd>",
        f"<dt>本地页4渲染 SHA-256</dt><dd><code>{_h(s['render4_sha'])}</code></dd></dl>",
        "<h5>作者数值事实 · 非复现硬件结果</h5>",
        "<p>表I原表人工核读：额定380 V（不是直流母线电压）、R2.857 Ω、"
        "L8.5 mH、4极对、磁链.175 Wb、额定2500 rpm/15 N·m。"
        "作者200→400→600 rpm、0→6 N·m负载；原始采样、整定判据和实际时钟未给。</p>",
        _table(["原文报告指标","传统PI","复合调节器"],
               [("速度波动 rpm",_band(s["source_speed_fluctuation_rpm"][0]),
                 _band(s["source_speed_fluctuation_rpm"][1])),
                ("约整定 s",*s["source_settling_s"]),("q轴波动 A",*s["source_q_ripple_a"])]),
        "<h5>作者Fig.3显示孔径数字 · 不分发图像</h5>",
        "<p>原文公开显示的K=2/1.4/.8三条线，4个共频列，以局部坐标校准、"
        "线宽和轴位置不确定度得到频率和dB区间，不恢复原始波形。"
        "条件50 Hz、100 µs（非作者参数）Eq.11仅5/12区间相容。</p>",
        _table(["共频列","K","显示频率 rad/s","可见dB区间","条件Eq.11 dB","区间相容"],
               [(x["column_px"],x["k"],_band(x["frequency_rad_s"]),_band(x["display_db"]),
                 _band(x["conditional_db"]),"是" if x["overlap"] else "否")
                for x in f["comparisons"]]),
        "<p>更弱假设：同一频率、共享ω和Ts的Eq.11应满足"
        "|H|²=1/(1+(X/K)²)，三条线反推X应相容；这个比较无需先猜作者滤波频率或Ts。</p>",
        _table(["共频列","K2 X区间","K1.4 X区间","K.8 X区间","共同交集"],
               [(x["column_px"],*[_band(b) for b in x["shared_shape_intervals"]],"无")
                for x in f["shared_shape_checks"]]),
        "<p>4/4共频列无三路共同X区间。仅构成共享参数模型与显示读数的"
        "条件不相容，作者可能采用不同归一化、参数、绘制方式；不据此断言实际固件错误。</p>",
        "<h5>独立Eq.11带通模型及Fig.4符号边界</h5>",
        "<p>假设ω=2π50 rad/s，Ts=100 µs，双线性离散；源Fig.4画减号，正文描述并联。"
        "无论加减，带通支路DC增益为0；有限比例支路本身不能保证恒定负载下"
        "零稳态误差，未绑定其他控制或前馈。孤立带通阶跃不是完整速度闭环超调。"
        "作者Kp、电压归一化、实际采样、母线、J/B均未知。</p>",
        _table(["K","离散峰频 rad/s","峰值增益","DC增益","最大极点模",
                "独立传函差","单带通阶跃峰值","2000拍末值"],
               [(x["k"],x["peak_frequency_rad_s"],x["peak_gain"],x["dc_gain"],x["max_pole"],
                 x["transfer_reference_max"],x["step_transient_peak"],x["step_terminal"])
                for x in f["rows"]]),
        "<h5>OEAL 原生电流单步条件证据</h5>",
        "<p>Eq.10用电气速度，Eq.1变量被称为电气速度却额外乘极对，"
        "Eq.4印刷q行省去q电压输入；保留两种乘极对解释及缺输入负例。"
        "测试仅固定200/400/600 rpm、假设50/100/200 µs、id0/iq2 A至"
        "id.1/iq2.25 A，一次dq电压保持；假设200 V圆限是本地保护，"
        "绝不是作者直流母线或电机额定电压。16个原生保持、128子步，"
        "两例字面额外乘极对在积分前拒绝。</p>",
        _table(["转速 rpm","假设Ts µs","分支","请求 V","条件状态","Euler目标误差 A",
                "原生目标误差 A","原生/精确保持差 A","省q电压误差 A","旧拍目标差 A"],
               [(x["rpm"],x["ts_s"]*1e6,x["branch"],x["command_v"],
                 "拒绝" if x["rejected"] else "积分",
                 *[x.get(k,"未运行") for k in ("euler_target_error_a","native_target_error_a",
                        "native_exact_reference_a","missing_q_input_euler_error_a",
                        "stale_equilibrium_target_error_a")]) for x in n["rows"]]),
        "<p>本地条件正确支路Euler目标误差0，原生有限步残差与理想Euler区别；"
        "额外乘极对条件产生约3 A误差及两项电压保护拒绝。"
        "无原作者完整速度闭环、科学或独立硬件验收。</p></div>",
    ]
    return "".join(parts)
