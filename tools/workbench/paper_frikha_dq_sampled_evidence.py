"""Private numerical projection of reviewed Frikha sampled dq-only results."""

import hashlib
import json
import math
from pathlib import Path

from benchmarks import frikha_dq_sampled as f
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI=f.DOI
ENTRY="benchmarks/frontier_frikha_table10.py"
ENTRY_SHA="e10903fe3b027c7bf92d1902484c20a0c0dc86d6d292f2d0140b8e4ab78a6ad1"
NATIVE_ENTRY="benchmarks/frikha_dq_sampled.py"
CODE_SHA="758e65a1c69d57a945f900c7ecd146bd253df2b13ef045f1de98270832f56f53"
RESULT_SHA="53ca134d89647351d45c339884a9063e01f7b7363c4ebca258ac99249124b30a"
ROOT=Path(f.__file__).resolve().parents[1]


def _json(raw):
    def unique(items):
        d={}
        for key,v in items:
            require(key not in d,"duplicate Frikha sampled aggregate key")
            d[key]=v
        return d
    r=json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)
                                +"\n").encode()==raw,"noncanonical Frikha sampled aggregate")
    return r


def _source_pin(pdf_path):
    # Dedicated exact-size pin, does not alter generic 20 MiB ingress cap.
    p=Path(pdf_path).absolute()
    require(p.resolve()==p and p.is_file() and p.stat().st_size==f.PDF_BYTES,
            "wrong exact Frikha PDF path/size")
    h=hashlib.sha256()
    count=0
    with p.open("rb") as stream:
        while count<f.PDF_BYTES:
            data=stream.read(min(1024*1024,f.PDF_BYTES-count))
            require(bool(data),"truncated Frikha PDF")
            if not count:
                require(data.startswith(b"%PDF-"),"wrong exact Frikha PDF identity")
            h.update(data)
            count+=len(data)
        require(not stream.read(1),"oversized Frikha PDF")
    require(count==f.PDF_BYTES and h.hexdigest()==f.PDF_SHA,"wrong exact Frikha PDF identity")


def load_frikha_dq_sampled_projection(result_path,result_sha,pdf_path,catalog_row):
    require(result_sha==RESULT_SHA,"reviewed Frikha sampled result identity required")
    require(type(catalog_row) is dict and catalog_row.get("doi")==DOI
            and catalog_row.get("input_policy")=="bundled"
            and catalog_row.get("source_status")=="source_equations_transcription"
            and catalog_row.get("intake_cohort")=="frontier_dec30",
            "Frikha sampled canonical catalog identity differs")
    e=catalog_row.get("entrypoint")
    require(type(e) is dict and e.get("path")==ENTRY
            and e.get("module")=="benchmarks.frontier_frikha_table10"
            and e.get("sha256")==ENTRY_SHA,"Frikha sampled canonical entrypoint differs")
    require(_digest(_file(ROOT,NATIVE_ENTRY).read_bytes())==CODE_SHA
            and f.CORE[ENTRY]==ENTRY_SHA,"Frikha sampled code identity differs")
    for name,digest in f.CORE.items():
        require(_digest(_file(ROOT,name).read_bytes())==digest,
                "Frikha sampled core identity differs")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(_digest(raw)==RESULT_SHA,"Frikha sampled aggregate identity differs")
    _source_pin(pdf_path)
    r=_json(raw)
    require(r["doi"]==DOI and r["source_sha256"]==f.PDF_SHA
            and r["source_bytes"]==f.PDF_BYTES and r["source_kind"]=="publisher VOR"
            and r["source_license"]=="CC BY 4.0"
            and r["generic_source_cap_bytes"]==20*1024*1024
            and r["generic_source_refusal"]=="empty or oversized input"
            and r["code_sha256"]==CODE_SHA and r["core_sha256"]==f.CORE
            and r["dq_subsystem_only"] is True
            and r["full_six_phase_normalization_resolved"] is False
            and r["raw_source_data"] is False and r["source_thd_reproduced"] is False
            and r["scientific_acceptance"] is False and r["hardware_acceptance"] is False,
            "Frikha sampled source/scope differs")
    require(r["source_control_hz"]==10000 and r["source_pwm_hz"]==20000
            and r["source_bus_V"]==48. and r["mechanical_rpm"]==500.
            and r["reference_R_map_temperature_C"]==32.3
            and r["conditional_voltage_limit_V"]==48/math.sqrt(3)
            and r["source_table8"]==f.TABLE8,"Frikha sampled source condition differs")
    ct=r["continuous"]
    require([q["branch"] for q in ct]==[
            "no_delay","exact_delay","pade1_hypothesis","pade2_hypothesis"]
            and ct[0]["gm_dB"] is None and ct[1]["overshoot_pct"] is None
            and all(math.isclose(q["fc_Hz"],ct[0]["fc_Hz"]) for q in ct)
            and abs(ct[3]["gm_dB"]-r["source_table8"]["gm_dB"])<.01
            and abs(ct[3]["overshoot_pct"]-r["source_table8"]["overshoot_pct"])<.01
            and abs(ct[3]["bw_Hz"]-r["source_table8"]["bw_Hz"])>2.,
            "Frikha continuous hypothesis scope differs")
    sc=r["sampled_scalar"]
    require([q["delay_fraction"] for q in sc]==[0.,.5,1.]
            and all(q["holds"]==300 and q["pole_radius"]<1.
                    and q["max_native_exact_A"]<1e-8 for q in sc)
            and sc[2]["sampled_overshoot_pct"]>sc[1]["sampled_overshoot_pct"]>
                sc[0]["sampled_overshoot_pct"]
            and sc[2]["sampled_bw_Hz"]>sc[1]["sampled_bw_Hz"]>sc[0]["sampled_bw_Hz"],
            "Frikha sampled scalar scope differs")
    rows=r["nonlinear_dq_cases"]
    require([(q["model"],q["feedforward"],q["delay_fraction"],
              tuple(q["start_dq_A"]),tuple(q["target_dq_A"])) for q in rows]==list(f.CASES)
            and r["dq_holds"]==1807==sum(q["holds"] for q in rows)
            and [q["failure"]["tick"] for q in rows if q["failure"]]==[3,1,1,1,1],
            "Frikha dq case inventory differs")
    for q in rows:
        require(q["max_independent_flux_state_A"]<2e-9
                and 0<=q["clipped_completed_holds"]<=q["holds"]
                and q["transient"]["max_completed_current_norm_A"]<=100.+1e-9
                and all(x>=0 for x in q["transient"]["peak_tracking_error_A"]),
                "Frikha dq domain/reference metric differs")
        if q["failure"]:
            require(q["failure"]["reason"]=="native: outside identified quadrant/current domain"
                    and q["holds"]==q["failure"]["tick"] and q["tail"] is None
                    and q["tail_is_completed_full_case"] is False,
                    "Frikha rejected domain receipt differs")
        else:
            require(q["holds"]==300 and q["tail_is_completed_full_case"] is True
                    and q["tail"] is not None
                    and all(x>=0 for x in q["tail"]["tracking_rms_A"]),
                    "Frikha completed domain receipt differs")
    require(rows[2]["tail"]["mean_voltage_V"][1]-rows[0]["tail"]["mean_voltage_V"][1]>.25
            and math.isclose(rows[2]["tail"]["conditional_balanced_phase_rms_A"],
                             rows[0]["tail"]["conditional_balanced_phase_rms_A"],abs_tol=1e-5),
            "Frikha tracking/voltage counterexample differs")
    for q,source in zip(r["source_table13_static"],f.TABLE13,strict=True):
        ref,analytic,dt,measured,athd,dthd,mthd,mdq=source
        require(q["reference_dq_A"]==list(ref)
                and q["source_analytic_phase_rms_A"]==analytic
                and q["source_dt_phase_rms_A"]==dt and q["source_measured_phase_rms_A"]==measured
                and q["source_analytic_thd_pct"]==athd and q["source_dt_thd_pct"]==dthd
                and q["source_measured_thd_pct"]==mthd and q["source_measured_mean_dq_A"]==list(mdq)
                and math.isclose(q["conditional_balanced_phase_rms_A"],
                                 math.hypot(*ref)/math.sqrt(2))
                and math.isclose(q["conditional_rms_minus_measured_A"],
                                 q["conditional_balanced_phase_rms_A"]-measured)
                and q["source_measured_mean_inside_map_domain"]==
                    (mdq[0]<=0 and mdq[1]>=0 and math.hypot(*mdq)<=100.)
                and set(q["map_steady_voltage_V"])=={"literal","reciprocal_candidate","nominal"},
                "Frikha source Table13 scope differs")
    return dict(report=r,result_sha=RESULT_SHA,code_sha=CODE_SHA,pdf_sha=f.PDF_SHA,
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


def _pair(v):
    return f"[{v[0]:.7g}, {v[1]:.7g}]"


def _missing(v):
    return "未评估" if v is None else v


def render_local_frikha_dq_sampled(projection):
    r=projection["report"]
    t=r["source_table8"]
    sc=r["sampled_scalar"]
    rows=r["nonlinear_dq_cases"]
    s13=r["source_table13_static"]
    out=['<div class="panel" data-local-evidence="selected-artifact-binding">',
         "<h4>Frikha 2026 Table8/10/13：采样电流环与非线性 dq 子系统条件实验（现有论文）</h4>",
         f"<dl><dt>DOI</dt><dd>{_h(DOI)}</dd>",
         f"<dt>原始期刊 PDF SHA-256</dt><dd><code>{_h(projection['pdf_sha'])}</code></dd>",
         f"<dt>审核结果 SHA-256</dt><dd><code>{_h(projection['result_sha'])}</code></dd>",
         f"<dt>原生实验代码 SHA-256</dt><dd><code>{_h(projection['code_sha'])}</code></dd>",
         f"<dt>既有目录代码 SHA-256</dt><dd><code>{_h(projection['canonical_code_sha'])}</code>"
         "</dd></dl>",
         "<p>期刊正式版 39 页，CC BY 4.0，28,935,658 bytes。原样超过通用 20 MiB "
         "入口上限，实际拒绝 empty or oversized input；本地专用精确哈希校验不改变通用"
         "上限、不重新打包源文件。既有 Table10 静态磁链模型保持不变。没有新增 DOI、"
         "公开源图或原始实验数据。</p>",
         "<h5>Table8 原文参数与连续候选</h5>",
         "<p>源电流环 10 kHz、PWM 20 kHz、速度环 4 kHz、母线 48 V。名义 R=3 mΩ、"
         "Ld=Lq=65 µH、磁链 .0234 Wb，dq Kp=.387、Ki=260，等效延迟半个采样周期。"
         "这里只核验 dq 电流子系统，原作者六相绕组变换归一化、xy 控制及逆变器未复现。</p>",
         _table(["连续解释","PM °","GM dB","交越 Hz","闭环 −3 dB Hz","OS %"],
                [("原文 Table8",t["pm_deg"],t["gm_dB"],t["fc_Hz"],t["bw_Hz"],t["overshoot_pct"])]
                +[(q["branch"],q["pm_deg"],_missing(q["gm_dB"]),q["fc_Hz"],q["bw_Hz"],
                   _missing(q["overshoot_pct"])) for q in r["continuous"]]),
         "<p>Padé2 候选 PM/GM/OS 接近原文，但带宽约 1578.56 Hz 并非原文 1575.60 Hz；"
         "不能据此确认作者采用 Padé2。精确指数延迟没有伪造有理阶跃；"
         "无延迟 GM 未出现有限交越。</p>",
         "<h5>实际采样等效标量 RL 对照</h5>",
         _table(["旧指令保持/周期","保持数","极点半径","采样带宽 Hz","采样 OS %",
                 "原生/精确最大差 A"],
                [(q["delay_fraction"],q["holds"],q["pole_radius"],q["sampled_bw_Hz"],
                  q["sampled_overshoot_pct"],q["max_native_exact_A"]) for q in sc]),
         "<p>0、半周期、一周期条件共 900 次保持，原生 OEAL PI/RK4 对独立 ZOH 状态"
         "递推。半/全周期超调 22.62%/61.07%，虽采样极点半径小于 1 且"
         "带宽增加，瞬态明显变差。不是原文连续等效延迟阶跃的直接比较。"
         "未推断真实 ADC/PWM 装载时标、原作者数字实现或硬件失稳。</p>",
         "<h5>Table10 非线性 dq 原生实验及定义域拒绝</h5>",
         "<p>500 rpm，5 极对；磁链表 R=.004997 Ω@32.3 °C，不使用文中其他"
         "速度温度修正/训练留出模型。条件 dq 保持、48/√3 V 电压限制、100 A 参考限制，"
         "非完整六相电压可行域。原生电流 Jacobian 与独立磁链状态积分、有限差分 Newton"
         "逆映射比较。id≤0、iq≥0、模长≤100 A 检查原生物理状态与收敛后的逆映射电流，"
         "包含积分中间状态。Newton 试迭代及有限差分可在域外评价多项式，"
         "不接纳域外物理状态。</p>",
         _table(["模型","前馈","旧指令比例","起始 d/q A","目标 d/q A","保持数",
                 "裁剪数","拒绝 tick","参考最大差 A"],
                [(q["model"],q["feedforward"],q["delay_fraction"],_pair(q["start_dq_A"]),
                  _pair(q["target_dq_A"]),q["holds"],q["clipped_completed_holds"],
                  q["failure"]["tick"] if q["failure"] else "未触发",
                  q["max_independent_flux_state_A"]) for q in rows]),
         "<p>11 个条件、1807 个已完成保持；五次原生定义域拒绝：一周期延迟内部工况"
         "在 tick3，两种磁链表的四个 100 A 边界阶跃均在 tick1。"
         "未输出缺失后段或假设实际硬件过流。独立磁链状态最大差约 1.58e−9 A。</p>",
         _table(["模型","前馈","旧指令比例","目标 d/q A","可见完成最大电流 A",
                 "方向超调 d/q A","尾段 RMS d/q A","尾段均值电压 V"],
                [(q["model"],q["feedforward"],q["delay_fraction"],_pair(q["target_dq_A"]),
                  q["transient"]["max_completed_current_norm_A"],
                  _pair(q["transient"]["directional_overshoot_A"]),
                  _pair(q["tail"]["tracking_rms_A"]) if q["tail"] else "拒绝后缺失",
                  _pair(q["tail"]["mean_voltage_V"]) if q["tail"] else "拒绝后缺失")
                 for q in rows]),
         "<p>内部 -50/+50 A 条件，字面/互易投影结果接近；已识别磁链表与名义参数"
         "都能跟踪约 50 A 条件相 RMS，但名义所需 q 电压约 5.425 V，磁链表约 5.123 V。"
         "电流跟踪不能单独证实参数辨识精度。</p>",
         "<h5>Table13 原作者实测汇总与条件平衡参考</h5>",
         _table(["参考 d/q A","原文解析 RMS A","DT RMS A","实测 RMS A","条件平衡 RMS A",
                 "条件−实测 A","实测 i_d/i_q 均值 A","均值表域内"],
                [(_pair(q["reference_dq_A"]),q["source_analytic_phase_rms_A"],
                  q["source_dt_phase_rms_A"],q["source_measured_phase_rms_A"],
                  q["conditional_balanced_phase_rms_A"],q["conditional_rms_minus_measured_A"],
                  _pair(q["source_measured_mean_dq_A"]),
                  "是" if q["source_measured_mean_inside_map_domain"] else "否") for q in s13]),
         _table(["参考 d/q A","原文解析 THD %","原文 DT THD %","原文实测 THD %",
                 "条件字面稳态电压 V","条件名义稳态电压 V"],
                [(_pair(q["reference_dq_A"]),q["source_analytic_thd_pct"],q["source_dt_thd_pct"],
                  q["source_measured_thd_pct"],_pair(q["map_steady_voltage_V"]["literal"]),
                  _pair(q["map_steady_voltage_V"]["nominal"])) for q in s13]),
         "<p>原文 0/+100 A 参考的实测均值 [0.85, 100.005] 越过拟合象限/半径，"
         "本次未将该均值当作模型输入，不是作者错误判断。条件 RMS=hypot(d,q)/√2 仅在"
         "规范化平衡零 xy 假设成立，不代替原始相电流。THD 为原文标签，未重建或计算"
         "原文 THD；静态电压是模型预测并非作者实测电压。原始数据未公开，原数据 0 行，"
         "无完整六相闭环、原作者数值复现、科学验收或硬件验收。</p></div>"]
    return "".join(out)
