"""Private Lisiński PVVS source and native aggregate projection."""
import hashlib
import json
import math
from pathlib import Path

from benchmarks import frontier_lisinski_pvvs as p
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = p.DOI
ENTRY = "benchmarks/frontier_lisinski_pvvs.py"
CODE_SHA = "1cc84c3bab93e444ea2018401f17c8699309a84d14c2b3e01250c372379d7dd5"
RESULT_SHA = "70b06cacbe5871e009d073544b46b83ef548516cea675cf29c2486037c4c604b"
CORE_SHA = "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"
ROOT = Path(p.__file__).resolve().parents[1]


def _json(raw):
    def unique(items):
        d={}
        for k,v in items:
            require(k not in d,"duplicate PVVS aggregate key")
            d[k]=v
        return d
    r=json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)
                                 +"\n").encode()==raw,"noncanonical PVVS aggregate")
    return r


def _num(x):
    return type(x) in (float,int) and math.isfinite(x)


def load_lisinski_pvvs_projection(result_path,result_sha,pdf_path,catalog_row):
    require(result_sha==RESULT_SHA,"reviewed PVVS result identity required")
    require(type(catalog_row) is dict and catalog_row.get("doi")==DOI
            and catalog_row.get("input_policy")=="operator_local"
            and catalog_row.get("intake_cohort")=="frontier_dec30",
            "PVVS canonical catalog identity differs")
    e=catalog_row.get("entrypoint")
    require(type(e) is dict and e.get("path")==ENTRY
            and e.get("module")=="benchmarks.frontier_lisinski_pvvs"
            and e.get("sha256")==CODE_SHA,"PVVS canonical catalog entrypoint differs")
    require(_digest(_file(ROOT,ENTRY).read_bytes())==CODE_SHA
            and _digest(_file(ROOT,"src/oeal/models/pmsm.py").read_bytes())==CORE_SHA,
            "PVVS benchmark/native code identity differs")
    path=Path(result_path).absolute()
    raw=_file(path.parent,path.name).read_bytes()
    require(_digest(raw)==RESULT_SHA,"PVVS aggregate identity differs")
    path=Path(pdf_path).absolute()
    require(path.resolve()==path and path.is_file() and path.stat().st_size==p.PDF_BYTES,
            "wrong exact PVVS PDF size/path")
    # This reviewed source exceeds the generic local artifact limit. Read
    # only this exact size through bounded 1 MiB chunks, never raw render.
    h=hashlib.sha256()
    count=0
    with path.open("rb") as f:
        while count<p.PDF_BYTES:
            chunk=f.read(min(1024*1024,p.PDF_BYTES-count))
            require(bool(chunk),"truncated PVVS PDF")
            if count==0:
                require(chunk.startswith(b"%PDF-"),"wrong exact PVVS PDF identity")
            count+=len(chunk)
            h.update(chunk)
        require(not f.read(1),"oversized PVVS PDF")
    require(count==p.PDF_BYTES and h.hexdigest()==p.PDF_SHA,"wrong exact PVVS PDF identity")
    r=_json(raw)
    require(r["doi"]==DOI and r["source_pdf_sha256"]==p.PDF_SHA
            and r["source_license"]=="CC BY 4.0" and r["code_sha256"]==CODE_SHA
            and r["transcription_sha256"]==_digest(p.TEXT.encode())
            and r["source_raw_rows"]==0 and r["source_closed_loop_reproduced"] is False
            and r["scientific_acceptance"] is False and r["hardware_acceptance"] is False,
            "PVVS source/scope differs")
    s=r["source_tables"]
    require(s["table3_nominal"]==[[.36,.36,.42,.42],[1.8,.7,2.1,.7],[2.89,.55,.19,.09],
            [.25,.29,.40,.31],[.24,.32,.63,.23]]
            and s["table4_inductance_plus50"]==[[.36,.42,.42,.36],[2.3,.7,2.2,.7],
            [2.96,.91,.24,.15],[.25,.29,.47,.31],[.24,.38,.83,.23]]
            and s["table5_timing_us"]==[[27.22,24.83,28.33],[30.02,26.91,31.26]]
            and s["controller_sampling_hz"]==10000 and s["scope_sampling_hz"]==800000
            and s["source_fft_periods"]==5 and s["source_harmonic_limit"]==50
            and s["source_worst_runtime_period_percent"]==31.26
            and s["reported_zeta"]==161.29,"PVVS source metric/clock identity differs")
    a=r["math"]
    z=a["zero_error_rows"]
    require(math.isclose(a["zeta"],161.29)
            and math.isclose(a["delta_is_a"],p.TS*p.KPP/p.L)
            and math.isclose(a["unclipped_two_axis_voltage_v"],math.sqrt(2)*p.KPP)
            and a["clipped_two_axis_voltage_v"]==p.KPP
            and [x["wm_rad_s"] for x in z]==[0.,25.,100.,-25.]
            and all(x["zero_error_candidate_max_v"]==0 for x in z)
            and all(math.isclose(x["required_zero_current_voltage_v"],abs(p.P*x["wm_rad_s"]*p.PSI))
                    for x in z)
            and all(x["literal_rhoq_a"]<0 for x in z)
            and z[0]["correct_delta_iq_a"]==0.
            and z[0]["native_exact_zero_hold_iq_a"]==0.
            and z[2]["correct_delta_iq_a"]<-.6 and z[2]["native_exact_zero_hold_iq_a"]<-.59
            and z[3]["correct_delta_iq_a"]>0 and z[3]["native_exact_zero_hold_iq_a"]>0,
            "PVVS zero-error/sign/circle scope differs")
    n=r["native"]
    rows=n["rows"]
    require(n["holds"]==9600 and n["substeps"]==38400
            and [(x["speed_rad_s"],x["controller_l_ratio"],x["scale_l_ratio"],x["epoch"])
                 for x in rows]==[(wm,lr,z,e) for wm in (0.,25.,100.,-10.)
                    for lr,z in ((1.,1.),(1.5,1.5),(1.5,1.))
                    for e in ("measured_k","predicted_k1")]
            and all(x["accepted_holds"]==400 and
                    all(_num(x[k]) for k in ("peak_current_a","terminal_id_mean_a",
                        "terminal_iq_mean_a","terminal_q_bias_a","terminal_iq_pp_a",
                        "terminal_id_pp_a","independent_exact_max_a","compiler_reference_max"))
                    and 0<=x["independent_exact_max_a"]<6e-11
                    and 0<=x["compiler_reference_max"]<1e-12
                    and x["terminal_iq_pp_a"]>=0 and x["terminal_id_pp_a"]>=0
                    and math.isclose(x["terminal_q_bias_a"],-2-x["terminal_iq_mean_a"])
                    for x in rows),"PVVS native evidence scope differs")
    require(rows[2]["terminal_iq_pp_a"]>1.
            and rows[3]["terminal_iq_pp_a"]<1e-10 and rows[4]["terminal_iq_pp_a"]<1e-10
            and rows[5]["terminal_iq_pp_a"]<1e-10
            and rows[13]["terminal_q_bias_a"]>.6 and rows[13]["terminal_iq_pp_a"]<1e-10,
            "PVVS retained timing/gain/bias counterexample differs")
    return dict(report=r,result_sha=RESULT_SHA,code_sha=CODE_SHA,pdf_sha=p.PDF_SHA)


def _table(headers,rows):
    parts=["<table><thead><tr>"]
    parts.extend(f"<th>{_h(x)}</th>" for x in headers)
    parts.append("</tr></thead><tbody>")
    for row in rows:
        parts.append("<tr>")
        parts.extend(f"<td>{_h(f'{x:.7g}' if type(x) in (int,float) else x)}</td>" for x in row)
        parts.append("</tr>")
    return "".join(parts)+"</tbody></table>"


def render_local_lisinski_pvvs(view):
    r=view["report"]
    s=r["source_tables"]
    a=r["math"]
    n=r["native"]
    labels=["速度波动 p-p rad/s","q轴上升时间 ms","q轴超调 A","q轴波动 p-p A","d轴波动 p-p A"]
    parts=[
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Lisiński/Tarczewski 2026 PVVS-MPCC</h4>",
        "<p>Electronics 15(17)3814，17页精确出版PDF，CC BY 4.0；"
        "原始PDF只在本地核验，不分发源图、波形或作者代码。</p><dl>",
        f"<dt>DOI</dt><dd>{_h(DOI)}</dd>",
        f"<dt>审核 PDF SHA-256</dt><dd><code>{_h(view['pdf_sha'])}</code></dd>",
        f"<dt>审核结果 SHA-256</dt><dd><code>{_h(view['result_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(view['code_sha'])}</code></dd></dl>",
        "<h5>作者表3/4/5真实统计 · 非本地原始测量</h5>",
        "<p>表3为标称，表4为控制模型电感+50%；四种方案保持作者列顺序。</p>",
        _table(["标称指标","CCS 1","CCS 2","死拍","PVVS"],
               [(label,*v) for label,v in zip(labels,s["table3_nominal"],strict=True)]),
        _table(["电感+50%指标","CCS 1","CCS 2","死拍","PVVS"],
               [(label,*v) for label,v in zip(labels,s["table4_inductance_plus50"],strict=True)]),
        "<p>两表PVVS d轴波动0.23 A最低；q轴0.31 A高于CCS 1的0.25 A及"
        "CCS 2的0.29 A，不能称所有指标均最优。</p>",
        _table(["作者执行时间 µs","CCS 1","死拍","PVVS"],
               [(label,*v) for label,v in zip(["平均","最大"],s["table5_timing_us"],strict=True)]),
        "<p>10 kHz控制采样（100 µs）；作者执行时间最大31.26 µs占周期31.26%，"
        "不等同完整环路WCET。示波器800 kHz、5个基波周期、50次谐波统计"
        "是不同测量定义，不从表格重构源FFT。</p>",
        "<h5>独立数学 · 四候选绝对电压、圆限与符号</h5>",
        f'<p>源参数 R=1.05 Ω、L=12.7 mH、磁链.2544 Wb、3极对、VSI增益100。'
        f'Eq.9 ζ={a["zeta"]:.7g}；单轴起动Δis={a["delta_is_a"]:.7g} A；'
        f'双轴同时请求{a["unclipped_two_axis_voltage_v"]:.7g} V，'
        f'圆限后{a["clipped_two_axis_voltage_v"]:.7g} V。'
        'Eq.4/5绝对候选在零跟踪误差时全部为零；非零速度仍需抵偿反电动势。'
        '不排除作者外环PI通过改变电流参考维持速度控制。'
        'Eq.7下ρq印刷的永磁项缺少速度，与Eq.2/11对照；保留差异，'
        '不判断作者固件或硬件错误。</p>',
        _table(["机械速度 rad/s","零电流所需电压 V","零误差候选最大 V",
                "印刷ρq A","Eq.2增量 A","独立精确零电压保持 iq A"],
               [(x["wm_rad_s"],x["required_zero_current_voltage_v"],x["zero_error_candidate_max_v"],
                 x["literal_rhoq_a"],x["correct_delta_iq_a"],x["native_exact_zero_hold_iq_a"])
                for x in a["zero_error_rows"]]),
        "<h5>OEAL 原生条件闭环 · 机械转速固定，不是作者速度闭环</h5>",
        f'<p>{n["holds"]} 个原生保持周期，{n["substeps"]} 个RK4子步；'
        '四种固定转速，d参考0、q参考0→+2→−2 A，上一拍已选电压实际保持，'
        '两步代价。候选幅值取实测k或预测k+1；电感+50%分别重算ζ和冻结标称ζ，'
        '不擅自选择作者未绑定的失配增益策略。'
        '末段60周期统计，q偏差为−2A减均值，低波动不等于零偏差。</p>',
        _table(["速度 rad/s","控制L比","ζ计算L比","候选时刻","周期","末段d均值 A",
                "末段q均值 A","q偏差 A","q波动 p-p A","d波动 p-p A",
                "峰值电流 A","独立精确误差 A","编译器参考最大差"],
               [(x["speed_rad_s"],x["controller_l_ratio"],x["scale_l_ratio"],x["epoch"],
                 x["accepted_holds"],x["terminal_id_mean_a"],x["terminal_iq_mean_a"],
                 x["terminal_q_bias_a"],x["terminal_iq_pp_a"],x["terminal_id_pp_a"],
                 x["peak_current_a"],x["independent_exact_max_a"],x["compiler_reference_max"])
                for x in n["rows"]]),
        "<p>零速+50% L重算ζ，实测k候选q波动1.664447 A，预测k+1为0 A；"
        "冻结ζ两分支均0 A。100 rad/s标称预测k+1 q偏差0.6707766 A但波动近零。"
        "条件结果不可直接比较作者速度阶跃或相电流FFT。作者速度PI/Luenberger"
        "实现、PWM时序、原始数据未绑定，无原作者完整闭环、科学或独立硬件验收。</p></div>",
    ]
    return "".join(parts)
