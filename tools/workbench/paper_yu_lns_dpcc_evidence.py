"""Private numerical projection of Yu et al. LNS/DPCC source evidence."""
import hashlib
import json
import math
from pathlib import Path

from benchmarks import frontier_yu_lns_dpcc as y
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI=y.DOI
ENTRY="benchmarks/frontier_yu_lns_dpcc.py"
CODE_SHA="a2caaa83d3946ba93e43f777d5f2fef08e396525847ad57ba8c074cfb6f72420"
RESULT_SHA="6c2067d935fe7a0466134501018d19b709baf9a1d6480a67b6164d66228b58dc"
CORE_PINS=y.CORE_PINS
ROOT=Path(y.__file__).resolve().parents[1]


def _json(raw):
    def unique(items):
        d={}
        for k,v in items:
            require(k not in d,"duplicate Yu aggregate key")
            d[k]=v
        return d
    r=json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)
                                +"\n").encode()==raw,"noncanonical Yu aggregate")
    return r


def _finite(v):
    return type(v) in (float,int) and math.isfinite(v)


def _source_pin(pdf_path):
    # Keep the generic 20 MiB ingestion/artifact guards untouched. This
    # exact 29,005,427-byte operator-local VOR is only hashed, in bounded chunks.
    p=Path(pdf_path).absolute()
    require(p.resolve()==p and p.is_file() and p.stat().st_size==y.PDF_BYTES,
            "wrong exact Yu PDF path/size")
    h=hashlib.sha256()
    count=0
    with p.open("rb") as f:
        while count<y.PDF_BYTES:
            chunk=f.read(min(1024*1024,y.PDF_BYTES-count))
            require(bool(chunk),"truncated Yu PDF")
            if not count:
                require(chunk.startswith(b"%PDF-"),"wrong exact Yu PDF identity")
            h.update(chunk)
            count+=len(chunk)
        require(not f.read(1),"oversized Yu PDF")
    require(count==y.PDF_BYTES and h.hexdigest()==y.PDF_SHA,
            "wrong exact Yu PDF identity")


def load_yu_lns_dpcc_projection(result_path,result_sha,pdf_path,catalog_row):
    require(result_sha==RESULT_SHA,"reviewed Yu result identity required")
    require(type(catalog_row) is dict and catalog_row.get("doi")==DOI
            and catalog_row.get("input_policy")=="operator_local"
            and catalog_row.get("intake_cohort")=="frontier_dec30",
            "Yu canonical catalog identity differs")
    e=catalog_row.get("entrypoint")
    require(type(e) is dict and e.get("path")==ENTRY
            and e.get("module")=="benchmarks.frontier_yu_lns_dpcc"
            and e.get("sha256")==CODE_SHA,"Yu canonical entrypoint differs")
    require(_digest(_file(ROOT,ENTRY).read_bytes())==CODE_SHA
            and all(_digest(_file(ROOT,name).read_bytes())==digest
                    for name,digest in CORE_PINS.items()),"Yu benchmark/core identity differs")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(_digest(raw)==RESULT_SHA,"Yu aggregate identity differs")
    _source_pin(pdf_path)
    r=_json(raw)
    require(r["doi"]==DOI and r["source_pdf_sha256"]==y.PDF_SHA
            and r["source_license"]=="CC BY 4.0" and r["code_sha256"]==CODE_SHA
            and r["core_sha256"]==CORE_PINS
            and r["source_closed_loop_reproduced"] is False
            and r["scientific_acceptance"] is False and r["hardware_acceptance"] is False,
            "Yu source/scope differs")
    s=r["source"]
    require(s["table1"]==dict(r_ohm=y.R,l_h=y.L,flux_wb=y.PSI,pole_pairs=y.P,
                             inertia_kg_m2=y.J,rated_voltage_v=380.,rated_current_a=10.5,
                             rated_power_kw=5.5)
            and s["ratios"]==list(y.RATIOS) and s["raw_rows"]==0
            and s["source_current_hz"]==6000 and s["source_speed_hz"]==1000
            and s["source_speed_rpm"]==3000 and s["source_load_nm"]==.5
            and s["source_load_duration_s"]==4
            and s["observer_settings"]=={k:[list(a) for a in v] for k,v in y.SETTINGS.items()},
            "Yu source condition differs")
    thd=s["table2_thd_percent"]
    imp=s["table3_improvement_percentage_points"]
    require(thd==[[5.58,8.38,13.27],[5.11,7.95,12.91],[4.90,7.65,12.54],
                  [4.63,7.23,12.24],[4.55,7.13,12.15]]
            and imp==[[.47,.43,.36],[.68,.73,.73],[.95,1.15,1.02],[1.03,1.25,1.12]],
            "Yu measured source THD identity differs")
    calc=[[round(thd[0][j]-x[j],2) for j in range(3)] for x in thd[1:]]
    require(s["calculated_percentage_points"]==calc
            and s["table3_discrepancies"]==[dict(method="LNS1",ratio=.3,
                                                calculated=1.03,reported=1.02)]
            and all(math.isclose(v,100*(thd[0][j]-thd[i+1][j])/thd[0][j])
                for i,row in enumerate(s["independent_relative_reduction_percent"])
                for j,v in enumerate(row)),"Yu THD relative/absolute scope differs")
    a=r["audit"]
    require([(x["w"],x["delta_l"],x["next_delta"]) for x in a["eq12"]]==[
            (w,dl,dn) for w in (0.,y.W,-y.W) for dl in (0.,.0004,-.0004) for dn in (0.,.3)]
            and max(x["corrected_error_v"] for x in a["eq12"])<1e-12
            and max(x["literal_error_v"] for x in a["eq12"])>1.
            and math.isclose(a["eq15_flux_only_missing_term_v"],math.pi/2),
            "Yu equation epoch/flux scope differs")
    b=a["boundaries"]
    require([(x["method"],x["correction"],x["boundary_a"]) for x in b]==[
        (name,j,d) for name,j in (("LNS1",2),("LNS2",1),("LNS2",2)) for d in (4.,9.)]
        and all(math.isclose(x["left"],y.injection(x["boundary_a"],
                                                 y.SETTINGS[x["method"]][x["correction"]-1]))
                and math.isclose(x["right"],y.injection(math.nextafter(x["boundary_a"],math.inf),
                                                  y.SETTINGS[x["method"]][x["correction"]-1]))
                and math.isclose(x["jump"],x["right"]-x["left"])
                and x["odd_error"]==0 for x in b),"Yu switching boundary identity differs")
    t=a["sufficient_hypotheses"]
    require([x["method"] for x in t]==["LNS1","LNS2"]
            and [x["lhs_2m_beta22"] for x in t]==[160.,360.]
            and all(x["rhs_m_plus_n_beta23"]==540.
                    and math.isclose(x["left_delta2"],1/3)
                    and math.isclose(x["right_gain_ratio"],2/9)
                    and x["first_equality_met"] is False and x["second_equality_met"] is False
                    for x in t),"Yu sufficient theorem scope differs")
    n=r["native"]
    rows=n["rows"]
    require([(x["ratio"],x["method"],x["delayed"]) for x in rows]==[
        (ratio,method,delay) for ratio in y.RATIOS for method in y.NAMES for delay in (False,True)]
        and n["holds"]==18000 and n["substeps"]==144000
        and n["source_speed_loop_reproduced"] is False
        and n["duration_s"]==.1 and n["step_s"]==.02
        and n["conditional_voltage_cap_v"]==200. and n["conditional_current_abort_a"]==30.
        and math.isclose(n["conditional_q_target_a"],20/3)
        and n["conditional_tail_rms_threshold_a"]==.1
        and all(x["holds"]==600 and x["rejected"] is False and x["voltage_cap_events"]==0
                and x["native_exact_max_a"]<2e-10
                and x["compiler_command_max_v"]<1e-12 and x["compiler_observer_update_max"]<1e-12
                and x["peak_current_a"]<30
                and all(_finite(x[k]) and x[k]>=0 for k in
                        ("terminal_error_a","post_step_rms_a","tail_rms_a"))
                and x["conditional_tail_pass"]==(x["tail_rms_a"]<.1) for x in rows)
        and [(x["ratio"],x["method"],x["delayed"]) for x in rows if x["conditional_tail_pass"]]
            ==[(1.,"DPCC",False),(1.,"DPCC",True)],"Yu conditional native identity differs")
    return dict(report=r,result_sha=RESULT_SHA,code_sha=CODE_SHA,pdf_sha=y.PDF_SHA)


def _table(headers,rows):
    out=["<table><thead><tr>"]
    out.extend(f"<th>{_h(h)}</th>" for h in headers)
    out.append("</tr></thead><tbody>")
    for row in rows:
        out.append("<tr>")
        out.extend(f"<td>{_h(f'{v:.7g}' if type(v) in (float,int) else v)}</td>" for v in row)
        out.append("</tr>")
    return "".join(out)+"</tbody></table>"


def render_local_yu_lns_dpcc(projection):
    r=projection["report"]
    s=r["source"]
    a=r["audit"]
    n=r["native"]
    rows=n["rows"]
    out=['<div class="panel" data-local-evidence="selected-artifact-binding">',
         "<h4>Yu LNS-ESO / DPCC：原论文数值与独立条件对照</h4>",
         "<dl>",
         f"<dt>审核 PDF SHA-256</dt><dd><code>{_h(projection['pdf_sha'])}</code></dd>",
         f"<dt>审核结果 SHA-256</dt><dd><code>{_h(projection['result_sha'])}</code></dd>",
         f"<dt>审核代码 SHA-256</dt><dd><code>{_h(projection['code_sha'])}</code></dd></dl>",
         "<p>DOI 10.3390/s26144593；原版 PDF 30 页、29,005,427 字节，CC BY 4.0。"
         "本地精确摘要校验；通用 20 MiB 源输入限制仍拒绝该 PDF，专用有界读取不表示通用导入已通过。"
         "无原始数据行、图像、波形或完整作者闭环证据。</p>",
         "<p>原论文条件：5.5 kW，额定 380 V（非母线电压），10.5 A（峰/RMS 未确认），"
         "R=0.31 Ω，L=1.73 mH，磁链 0.05 Wb，1 极对，J=0.00016433 kg·m²；"
         "电流环 6 kHz，速度环 1 kHz，3000 rpm，0.5 N·m 负载持续 4 s。"
         "模型电感倍率 1、0.5、0.3。</p>",
         "<h5>原论文实验表 2：THD (%)，不是本地仿真 THD</h5>",
         _table(["算法","1.0 L","0.5 L","0.3 L"],
                [(name,*row) for name,row in zip(y.NAMES,s["table2_thd_percent"],strict=True)]),
         "<h5>原论文表 3：THD 下降，百分点（pp）</h5>",
         _table(["算法","1.0 L","0.5 L","0.3 L"],
                [(name,*row) for name,row in zip(y.NAMES[1:],
                    s["table3_improvement_percentage_points"],strict=True)]),
         "<p>0.3 L 的 LNS1 表 3 为 1.02 pp，表 2 显示值 13.27−12.24=1.03 pp；"
         "四舍五入区间可相容，不能据此认定作者错误。相对降幅另算，不与百分点混用。</p>",
         _table(["相对降幅（独立计算 %）","1.0 L","0.5 L","0.3 L"],
                [(name,*row) for name,row in zip(y.NAMES[1:],
                    s["independent_relative_reduction_percent"],strict=True)]),
         "<h5>原论文列出的观测器参数（字面值）</h5>",
         _table(["算法","第一注入项参数","第二注入项参数"],
                [(name,", ".join(map(str,values[0])),", ".join(map(str,values[1])))
                 for name,values in s["observer_settings"].items()]),
         "<p>参数次序：线性项 β；NESO β/α/δ1；切换项 β1/β2/β3/α/δ1/δ2。"
         "对增益按 SI 数值解释，作者实际归一化与离散实现未绑定。</p>",
         "<h5>模型确认：电流时间标签、磁链和切换边界</h5>",
         _table(["检验","数值"],
                [("18 组 Eq12 同 k 电流差最大误差 / V",
                  max(x["corrected_error_v"] for x in a["eq12"])),
                 ("字面 Eq13 k+1 标签最大误差 / V",
                  max(x["literal_error_v"] for x in a["eq12"])),
                 ("Eq15 孤立磁链差 0.005 Wb 的缺项 / V",
                  a["eq15_flux_only_missing_term_v"])]),
         _table(["算法","注入项","边界 / A","左值","右值","跳变"],
                [(x["method"],x["correction"],x["boundary_a"],x["left"],x["right"],x["jump"])
                 for x in a["boundaries"]]),
         _table(["附录充分条件代入","2mβ22","(m+n)β23","δ2^(α−1)","β21/β23"],
                [(x["method"],x["lhs_2m_beta22"],x["rhs_m_plus_n_beta23"],
                   x["left_delta2"],x["right_gain_ratio"]) for x in a["sufficient_hypotheses"]]),
         "<p>两个字面充分等式均不满足；附录采用速度环示例，并非必要条件。"
         "不证明作者代码错误或不稳定。负边界符号奇对称；切换项允许不连续。</p>",
         "<h5>独立条件 OEAL 电流闭环：不重现源论文 THD 或速度环</h5>",
         "<p>30 组 × 600 周期，共 18,000 次持有、144,000 次 RK4 子步；"
         "固定 3000 rpm，20 ms 电流指令从 0 到 6.6667 A，100 ms 总实验，"
         "并非原论文 4 秒实际负载试验。观测器零初始，前向 Euler，"
         "200 V 条件圆限幅、30 A 中止线，均非原作者硬件限制；未发生限幅或中止。"
         "本地指标为 dq 电流误差 RMS（A），不是 THD。</p>",
         _table(["L倍率","算法","电压时间标签","峰值 A","步阶后 RMS A",
                 "末20拍 RMS A","末20拍 <0.1 A（条件）"],
                [(x["ratio"],x["method"],"前一拍持有" if x["delayed"] else "本拍",
                  x["peak_current_a"],x["post_step_rms_a"],x["tail_rms_a"],
                  "满足" if x["conditional_tail_pass"] else "未满足") for x in rows]),
         _table(["独立参考最大误差","数值"],
                [("Native 精确 dq 持有 / A",max(x["native_exact_max_a"] for x in rows)),
                 ("编译电压指令 / V",max(x["compiler_command_max_v"] for x in rows)),
                 ("编译 ESO 状态更新",max(x["compiler_observer_update_max"] for x in rows))]),
         "<p>条件阈值仅 2/30 满足（额定参数下 DPCC 两时间标签）；"
         "保留所有 LNS/LESO/NESO 与参数失配的不利结果。"
         "原作者初始化、增益比例、观测器离散化、速度环和 PWM 端口未确认。"
         "无原作者完整闭环、源论文 THD、本项目硬件或科学验收。</p></div>"]
    return "".join(out)
