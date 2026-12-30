"""Private numerical Zhou DP-CZD source and conditional native evidence."""
import hashlib
import json
import math
from pathlib import Path

from benchmarks import frontier_zhou_dp_czd as z
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI=z.DOI
ENTRY="benchmarks/frontier_zhou_dp_czd.py"
CODE_SHA="82b718d429fde899e720d8da93fc19bf76e6f5b47dadc53fbbac7b91e17e2c3d"
RESULT_SHA="9eca4092e52d5ae0bd17869b7350ed5087e01020b3bbbd17954db77750f70a4f"
CORE_PINS=z.CORE_PINS
ROOT=Path(z.__file__).resolve().parents[1]


def _json(raw):
    def unique(items):
        d={}
        for key,v in items:
            require(key not in d,"duplicate Zhou CZD aggregate key")
            d[key]=v
        return d
    r=json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and type(r.get("source")) is dict,
            "noncanonical Zhou CZD aggregate")
    # Reviewed generator emits page maps with integer keys, so sort_keys
    # sorts them numerically before JSON converts them to strings.
    # Rebuild only these two exactly defined maps for identity serialization.
    original=r["source"]
    rebuilt=original.copy()
    for field,pins in (("source_page_sha256",z.PAGE_PINS),("render_sha256",z.RENDER_PINS)):
        require(original.get(field)=={str(n):v for n,v in pins.items()},
                "noncanonical Zhou CZD page map")
        rebuilt[field]=pins
    canonical=r|dict(source=rebuilt)
    require((json.dumps(canonical,sort_keys=True,indent=2,allow_nan=False)
             +"\n").encode()==raw,"noncanonical Zhou CZD aggregate")
    return r


def _source_pin(pdf_path):
    # This exact source exceeds the panel artifact cap, not generic ingestion limit.
    p=Path(pdf_path).absolute()
    require(p.resolve()==p and p.is_file() and p.stat().st_size==z.PDF_BYTES,
            "wrong exact Zhou CZD PDF path/size")
    h=hashlib.sha256()
    count=0
    with p.open("rb") as f:
        while count<z.PDF_BYTES:
            chunk=f.read(min(1024*1024,z.PDF_BYTES-count))
            require(bool(chunk),"truncated Zhou CZD PDF")
            if not count:
                require(chunk.startswith(b"%PDF-"),"wrong exact Zhou CZD PDF identity")
            h.update(chunk)
            count+=len(chunk)
        require(not f.read(1),"oversized Zhou CZD PDF")
    require(count==z.PDF_BYTES and h.hexdigest()==z.PDF_SHA,
            "wrong exact Zhou CZD PDF identity")


def load_zhou_dp_czd_projection(result_path,result_sha,pdf_path,catalog_row):
    require(result_sha==RESULT_SHA,"reviewed Zhou CZD result identity required")
    require(type(catalog_row) is dict and catalog_row.get("doi")==DOI
            and catalog_row.get("input_policy")=="operator_local"
            and catalog_row.get("intake_cohort")=="frontier_dec30",
            "Zhou CZD canonical catalog identity differs")
    e=catalog_row.get("entrypoint")
    require(type(e) is dict and e.get("path")==ENTRY
            and e.get("module")=="benchmarks.frontier_zhou_dp_czd"
            and e.get("sha256")==CODE_SHA,"Zhou CZD canonical entrypoint differs")
    require(_digest(_file(ROOT,ENTRY).read_bytes())==CODE_SHA
            and all(_digest(_file(ROOT,name).read_bytes())==digest
                    for name,digest in CORE_PINS.items()),
            "Zhou CZD benchmark/core identity differs")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(_digest(raw)==RESULT_SHA,"Zhou CZD aggregate identity differs")
    _source_pin(pdf_path)
    r=_json(raw)
    require(r["doi"]==DOI and r["source_pdf_sha256"]==z.PDF_SHA
            and r["source_license"]=="CC BY 4.0" and r["code_sha256"]==CODE_SHA
            and r["core_sha256"]==CORE_PINS
            and r["source_closed_loop_reproduced"] is False
            and r["scientific_acceptance"] is False and r["hardware_acceptance"] is False,
            "Zhou CZD source/scope differs")
    s=r["source"]
    require(s["source_generic_ingest"] is True and s["source_raw_rows"]==0
            and s["source_page_sha256"]=={str(n):v for n,v in z.PAGE_PINS.items()}
            and s["render_sha256"]=={str(n):v for n,v in z.RENDER_PINS.items()}
            and s["motor"]==dict(r_ohm=z.R,ld_h=z.L,lq_h=z.L,flux_wb=z.PSI,pole_pairs=z.P,
                                 dc_bus_v=z.VDC,rated_rpm=600.,rated_current_a=3.)
            and s["inverter"]==dict(td_s=z.TD,ton_s=z.TON,toff_s=z.TOFF,ts_s=z.TS,
                vsat_max_v=z.VSAT,vd_max_v=z.VD,
                origin="datasheet at 25 C; not measured operating-point voltage drop")
            and s["source_rpm"]==150. and s["source_load_nm"]==1.
            and s["source_threshold_a"] is None
            and s["source_observed_zero_crossing_fluctuation_a"]==.1
            and s["source_mismatch_ratios"]==[.5,1.5],"Zhou CZD source conditions differ")
    f=s["source_figure12"]
    require([(x["controller"],x["method"],x["thd_percent"],x["h5_percent"],x["h7_percent"])
             for x in f]==[("FOC","DM",3.72,1.093,.4549),("FOC","DP",2.02,.5484,.174),
                           ("predictive","DM",3.32,.9503,.2826),
                           ("predictive","DP",2.07,.4532,.06049)]
            and all(math.isclose(x["h5_h7_rss_percent"],math.hypot(x["h5_percent"],
                                                                 x["h7_percent"]))
                    and math.isclose(x["conditional_remaining_thd_rss_percent"],
                        math.sqrt(x["thd_percent"]**2-x["h5_h7_rss_percent"]**2)) for x in f)
            and [x["controller"] for x in s["source_figure12_reductions"]]==["FOC","predictive"]
            and all(math.isclose(q["thd_absolute_pp"],f[i]["thd_percent"]-f[i+1]["thd_percent"])
                    and math.isclose(q["thd_relative_reduction_percent"],
                        100*q["thd_absolute_pp"]/f[i]["thd_percent"])
                    for i,q in zip((0,2),s["source_figure12_reductions"],strict=True))
            and s["source_prose_dp_harmonics_percent"]==[[.54,.17],[.45,.06]]
            and s["source_reported_current_pulsation_a"]==[[.28,.07],[.2,.08]]
            and s["source_figure19_21_thd_approx_percent"]==[2.1,2.,2.1],
            "Zhou CZD displayed source experiment labels differ")
    a=r["audit"]
    require(a["transform_cases"]==40 and a["transform_max_error"]<3e-15
            and math.isclose(a["vdead_datasheet_v"],(z.TD+z.TON-z.TOFF)/(3*z.TS)*
                              (z.VDC-z.VSAT+z.VD)+(z.VSAT+z.VD)/6)
            and [(q["w_rad_s"],q["model_l_ratio"],q["id_a"]) for q in a["eq12"]]==[
                (w,lr,i) for w in (0.,z.W,-z.W) for lr in (.5,1.,1.5) for i in (0.,.8)]
            and max(q["corrected_error_a"] for q in a["eq12"])<1e-12
            and max(q["literal_error_a"] for q in a["eq12"])>.004
            and max(q["literal_error_a"] for q in a["eq12"] if q["id_a"]==0.)<1e-12
            and a["source_actual_lms_gain_known"] is False
            and [q["branch"] for q in a["lms"]]==["literal","appendix"]
            and all(q["assumed_eta"]==.001 and q["steps"]==240
                    and math.isclose(q["final_error_v"],abs(q["final_v"]-a["lms_target_v"]))
                    for q in a["lms"])
            and a["lms"][0]["final_error_v"]>1000. and a["lms"][1]["final_error_v"]<.002,
            "Zhou CZD algebra/LMS scope differs")
    n=r["native"]
    rows=n["rows"]
    scenarios=(("nominal",1.,1.,1.),("r_half",.5,1.,1.),("r_high",1.5,1.,1.),
               ("l_half",1.,.5,1.),("l_high",1.,1.5,1.),
               ("psi_half",1.,1.,.5),("psi_high",1.,1.,1.5))
    branches=("DM_held","DP_held","DP_oracle_voltage","DP_stale_angle")
    expected=[]
    for label,rr,lr,pr in scenarios:
        choices=[(b,.1) for b in branches]
        if label=="nominal":
            choices.extend([("DP_held",.05),("DP_held",.2)])
        expected.extend((label,rr,lr,pr,b,h) for b,h in choices)
    require([(q["scenario"],q["r_ratio"],q["l_ratio"],q["psi_ratio"],q["branch"],q["threshold_a"])
             for q in rows]==expected
            and n["holds"]==36000 and n["substeps"]==288000
            and n["source_thd_reproduced"] is False
            and n["source_vdead_lms_closed_loop_reproduced"] is False
            and n["source_threshold_unknown"] is True and n["held_dq_average_voltage"] is True
            and n["conditional_near_zero_noise_a"]==.08 and n["assumed_noise_aperture_a"]==.1
            and n["conditional_current_abort_a"]==10.
            and math.isclose(n["conditional_voltage_cap_v"],z.VDC/math.sqrt(3))
            and math.isclose(n["conditional_iq_target_a"],1/(1.5*z.P*z.PSI))
            and all(q["holds"]==1200 and q["rejected"] is False and q["voltage_cap_events"]==0
                    and q["tail_count"]==600 and 0<=q["tail_wrong_signs"]<=1800
                    and q["peak_current_a"]<10 and q["native_exact_max_a"]<1e-11
                    and q["compiler_voltage_max_v"]<1e-12 and q["compiler_current_max_a"]<1e-12
                    and all(math.isfinite(q[key]) and q[key]>=0 for key in
                            ("tail_tracking_rms_a","tail_residual_rms_v")) for q in rows)
            and [q["tail_wrong_signs"] for q in rows[:6]]==[13,14,0,14,12,18]
            and rows[1]["tail_tracking_rms_a"]>rows[0]["tail_tracking_rms_a"]
            and rows[2]["tail_tracking_rms_a"]<1e-12
            and rows[3]["tail_tracking_rms_a"]==rows[1]["tail_tracking_rms_a"],
            "Zhou CZD conditional native/port/threshold identity differs")
    return dict(report=r,result_sha=RESULT_SHA,code_sha=CODE_SHA,pdf_sha=z.PDF_SHA)


def _table(headers,rows):
    out=["<table><thead><tr>"]
    out.extend(f"<th>{_h(h)}</th>" for h in headers)
    out.append("</tr></thead><tbody>")
    for row in rows:
        out.append("<tr>")
        out.extend(f"<td>{_h(f'{v:.7g}' if type(v) in (float,int) else v)}</td>" for v in row)
        out.append("</tr>")
    return "".join(out)+"</tbody></table>"


def render_local_zhou_dp_czd(projection):
    r=projection["report"]
    s=r["source"]
    a=r["audit"]
    n=r["native"]
    out=['<div class="panel" data-local-evidence="selected-artifact-binding">',
         "<h4>Zhou/Kan Liu DP-CZD：过零极性预测与逆变器补偿</h4>",
         f"<dl><dt>DOI</dt><dd>{_h(DOI)}</dd>",
         f"<dt>审核 PDF SHA-256</dt><dd><code>{_h(projection['pdf_sha'])}</code></dd>",
         f"<dt>审核结果 SHA-256</dt><dd><code>{_h(projection['result_sha'])}</code></dd>",
         f"<dt>审核代码 SHA-256</dt><dd><code>{_h(projection['code_sha'])}</code></dd></dl>",
         "<p>原版 22 页，CC BY 4.0；通用 OEAL 源导入通过，六个公式/FFT 页"
         "精确局部渲染身份已核验。仅展示原论文显示数值及独立条件结果，不输出原图或波形。</p>",
         "<p>原文 SPMSM 60 V 母线，600 rpm 额定，3 A 额定（峰/RMS 未确认），"
         "4 极对，Ld=Lq=2.8 mH，R=1.86 Ω，磁链 0.1091 Wb。原实验 150 rpm、1 N·m。"
         "83.3 µs 周期，4 µs 死区，0.49/0.86 µs 开通/关断，2.75/2.4 V 最大压降"
         "来自 25°C 数据手册，不是本实验实测器件压降。</p>",
         "<h5>原论文 Fig12 实验 FFT 显示标签（不是本地仿真 THD）</h5>",
         _table(["控制器","极性策略","THD %","h5 %","h7 %","h5/h7 RSS %","条件剩余 RSS %"],
                [(q["controller"],q["method"],q["thd_percent"],q["h5_percent"],q["h7_percent"],
                  q["h5_h7_rss_percent"],q["conditional_remaining_thd_rss_percent"])
                 for q in s["source_figure12"]]),
         _table(["控制器","THD 绝对下降 pp","THD 相对下降 %"],
                [(q["controller"],q["thd_absolute_pp"],q["thd_relative_reduction_percent"])
                 for q in s["source_figure12_reductions"]]),
         "<p>正文近似 h5/h7 与图标签同时保留（FOC DP 0.54/0.17%，"
         "预测 DP 0.45/0.06%）；两条谐波不能重建完整 THD。"
         "正文 Fig14 电流脉动为 0.28→0.07 A、0.20→0.08 A。"
         "Fig19–21 对 R/磁链/L ±50% 失配报告约 2.1/2.0/2.1% THD。"
         "原始实验波形与控制器增益未提供给本地。</p>",
         "<h5>源公式确认与不利条件</h5>",
         _table(["核验","值"],
                [("Eq3 数据手册条件 Vdead / V",a["vdead_datasheet_v"]),
                 ("Eq5 40 组原生 Clarke/Park 最大差",a["transform_max_error"]),
                 ("Eq12/17 q 交叉项字面最大误差 / A",
                  max(q["literal_error_a"] for q in a["eq12"])),
                 ("同源独立修正最大误差 / A",
                  max(q["corrected_error_a"] for q in a["eq12"])),
                 ("id=0 时字面最大误差 / A",
                  max(q["literal_error_a"] for q in a["eq12"] if q["id_a"]==0.))]),
         _table(["LMS 条件分支","假设 η","240 次末值 V","末误差 V"],
                [(q["branch"],q["assumed_eta"],q["final_v"],q["final_error_v"]) for q in a["lms"]]),
         "<p>Eq5 第三相正弦等价标准 Park，非源错误。Eq12/17 的 q 交叉项字面"
         "与 Eq9–11 代入符号不同，id=0 隐藏差异。Eq7 与 Appendix A1 的 LMS"
         "符号在给定 X=−Dd、e=d−O 条件下不同；η=.001 是明确假设，不证明作者代码"
         "错误或不稳定，未知作者实际自适应增益/限幅。</p>",
         "<h5>独立条件原生电流闭环：30 组，不生成 FFT/THD</h5>",
         "<p>36,000 周期、288,000 次 RK4 子步；固定 150 rpm，1 N·m"
         "理想电磁转矩对应的 iq（非实际机械负载闭环）。"
         "采用字面 Eq2 正向畸变与反向补偿，固定 Vdead，前拍 dq 平均电压持有，"
         "未实现原作者 LMS 在线估计或速度环/PWM。条件电流中止 10 A，"
         "60/√3 V 线性命令圆限制；均未触发。"
         "仅在 |i|<0.1 A 的符号检测通道注入 ±0.08 A 合成扰动；"
         "原作者实际替换阈值未知（原文只报告过零波动约 ±0.1 A）。"
         "DP_oracle_voltage 使用理想已知实际施加电压，非可部署条件；"
         "DP_held 仅用前拍发出电压。本地末 600 拍 RMS 是 A/V，不是 THD。</p>",
         _table(["参数场景","R/L/ψ 比例","策略","阈值 A","预测替换次数",
                 "末段符号错误","跟踪 RMS A","补偿残差 RMS V"],
                [(q["scenario"],f'{q["r_ratio"]}/{q["l_ratio"]}/{q["psi_ratio"]}',
                  q["branch"],q["threshold_a"],q["selected_predicted_phase"],q["tail_wrong_signs"],
                  q["tail_tracking_rms_a"],q["tail_residual_rms_v"]) for q in n["rows"]]),
         _table(["独立参考最大误差","数值"],
                [("原生精确 dq 持有 / A",max(q["native_exact_max_a"] for q in n["rows"])),
                 ("编译电压指令 / V",max(q["compiler_voltage_max_v"] for q in n["rows"])),
                 ("编译电流预测 / A",max(q["compiler_current_max_a"] for q in n["rows"]))]),
         "<p>标称 DP_held 14 次符号错误、DM_held 13 次，DP 未优于 DM；"
         "理想已知实际电压 oracle 近零，但不能据此宣称原作者系统复现。"
         "0.05/0.1/0.2 A 条件阈值为 12/14/18 次错误，"
         "标称 DP_stale_angle 和 DP_held 相同，保留等值及全部失配不利结果。"
         "原作者实际过零判定时刻、观测器增益、电压端口、PWM 及波形未确认。"
         "无原作者完整闭环、源论文 THD 复现或本项目硬件/科学验收。</p></div>"]
    return "".join(out)
