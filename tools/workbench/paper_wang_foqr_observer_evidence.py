"""Private aggregate projection of conditional composed Wang FOQR observer evidence."""

import hashlib
import json
import math
from pathlib import Path

from benchmarks import wang_foqr_observer as w
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI=w.DOI
ENTRY="benchmarks/frontier_wang_foqr.py"
ENTRY_SHA="3022a04784e7be3321ec8203a2eee9581a0d97193be4ce084ecbcc1a9bccea92"
NATIVE_ENTRY="benchmarks/wang_foqr_observer.py"
CODE_SHA="0bce1aab1c239055e0f514b820adb52aacaf10183a683b9698cbd710a0f80dee"
RESULT_SHA="d801a6aee935df72c55df696cd5a6acda2ee03a653e1b7d215bd5c43fd8f820e"
ROOT=Path(w.__file__).resolve().parents[1]


def _json(raw):
    def unique(items):
        d={}
        for key,v in items:
            require(key not in d,"duplicate FOQR observer aggregate key")
            d[key]=v
        return d
    r=json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)
                                +"\n").encode()==raw,"noncanonical FOQR observer aggregate")
    return r


def _source_pin(pdf_path):
    # Dedicated exact-size source stream, no change to generic 20 MiB cap.
    p=Path(pdf_path).absolute()
    require(p.resolve()==p and p.is_file() and p.stat().st_size==w.PDF_BYTES,
            "wrong exact FOQR PDF path/size")
    h=hashlib.sha256()
    count=0
    with p.open("rb") as stream:
        while count<w.PDF_BYTES:
            data=stream.read(min(1024*1024,w.PDF_BYTES-count))
            require(bool(data),"truncated FOQR PDF")
            if not count:
                require(data.startswith(b"%PDF-"),"wrong exact FOQR PDF identity")
            h.update(data)
            count+=len(data)
        require(not stream.read(1),"oversized FOQR PDF")
    require(count==w.PDF_BYTES and h.hexdigest()==w.PDF_SHA,"wrong exact FOQR PDF identity")


def load_wang_foqr_observer_projection(result_path,result_sha,pdf_path,catalog_row):
    require(result_sha==RESULT_SHA,"reviewed FOQR observer result identity required")
    require(type(catalog_row) is dict and catalog_row.get("doi")==DOI
            and catalog_row.get("input_policy")=="operator_local"
            and catalog_row.get("source_status")=="publisher_text_and_data_required"
            and catalog_row.get("intake_cohort")=="frontier_dec30",
            "FOQR observer canonical catalog identity differs")
    e=catalog_row.get("entrypoint")
    require(type(e) is dict and e.get("path")==ENTRY
            and e.get("module")=="benchmarks.frontier_wang_foqr"
            and e.get("sha256")==ENTRY_SHA,"FOQR observer canonical entrypoint differs")
    require(_digest(_file(ROOT,NATIVE_ENTRY).read_bytes())==CODE_SHA
            and w.CORE[ENTRY]==ENTRY_SHA,"FOQR observer code identity differs")
    for name,digest in w.CORE.items():
        require(_digest(_file(ROOT,name).read_bytes())==digest,
                "FOQR observer core identity differs")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(_digest(raw)==RESULT_SHA,"FOQR observer aggregate identity differs")
    _source_pin(pdf_path)
    r=_json(raw)
    require(r["doi"]==DOI and r["source_sha256"]==w.PDF_SHA
            and r["source_bytes"]==w.PDF_BYTES and r["source_kind"]=="publisher VOR"
            and r["source_license"]=="CC BY 4.0"
            and r["generic_source_cap_bytes"]==20*1024*1024
            and r["generic_source_refusal"]=="empty or oversized input"
            and r["code_sha256"]==CODE_SHA and r["core_sha256"]==w.CORE
            and r["observer_only"] is True and r["full_sensorless_control"] is False
            and r["source_foqr_wc_exact_known"] is False
            and r["actual_source_disturbance_amplitude_known"] is False
            and r["raw_source_data"] is False
            and r["scientific_acceptance"] is False and r["hardware_acceptance"] is False,
            "FOQR observer source/scope differs")
    require(r["source_motor"]==dict(R_ohm=w.R,L_H=w.L,flux_Wb=w.FLUX,pole_pairs=w.POLES,
                                   pwm_hz=w.FS)
            and r["source_wo_rad_s"]==w.WO and r["source_kr"]==w.KR
            and r["source_mu"]==w.MU and r["source_ioqr_wc_ratio"]==.01
            and r["conditional_frame_offset_deg"]==10. and r["conditional_initial_iq_A"]==2.
            and r["conditional_disturbance_start_s"]==.1
            and r["conditional_sixth_disturbance_V"]==[.45,.22]
            and r["actual_source_deadtime_us"]==2.,"FOQR observer source conditions differ")
    traces=r["native_traces"]
    require([q["rpm"] for q in traces]==[300,600,2000]
            and all(q["holds"]==3200 and q["native_exact_max_A"]<3e-10 for q in traces),
            "FOQR observer native current trace inventory differs")
    cases=r["cases"]
    require([(q["rpm"],q["stability"]["branch"]) for q in cases]==[
                (rpm,branch) for rpm in (300,600,2000) for branch in w.BRANCHES]
            and sum(q["observer"] is None for q in cases)==12,
            "FOQR observer case inventory differs")
    for q in cases:
        s,o=q["stability"],q["observer"]
        require(s["stable_conditional"]==(s["isolated_discrete_pole_radius"]<1.
                                         and s["coupled_discrete_pole_radius"]<1.)
                and s["coupled_root_max_difference"]<2e-4
                and abs(s["coupled_polynomial_pole_radius"]-s["coupled_discrete_pole_radius"])<2e-4
                and s["continuous_coupled"]["stable"]==s["stable_conditional"],
                "FOQR observer coupled pole diagnostics differ")
        c=s["continuous_coupled"]
        if c["kind"]=="literal_continuous_IOQR":
            require(c["stable"]==(c["max_real_s_per_s"]<0)
                    and c["independent_root_diff_per_s"]<1e-5
                    and (c["unstable_count"]==0 if c["stable"] else
                         c["unstable_count"]==2 and c["min_unstable_normalized_numerator"]>0),
                    "FOQR integer continuous witness differs")
        if c["kind"]=="conditional_commensurate_mu_6_over_5":
            require(c["stability_boundary_deg"]==18.
                    and c["stable"]==(c["min_root_arg_deg"]>18.)
                    and c["root_residual"]<1e-8
                    and s["passband_matching"]["root_factor_max_difference"]<1e-4,
                    "FOQR commensurate conditional witness differs")
            m=s["passband_matching"]
            if s["branch"]!="foqr_equal_numeric_wc":
                require(math.isclose(m["target_span_rad_s"],m["candidate_span_rad_s"],
                                     abs_tol=1e-8),"FOQR cutoff matching differs")
        if o is None:
            require(not s["stable_conditional"] and
                    s["reject_reason"]=="unit-circle guard: branch or coupled poles",
                    "FOQR guard receipt differs")
        else:
            require(s["stable_conditional"] and s["reject_reason"] is None
                    and o["observer_ticks"]==3200 and o["max_history_vs_state_A"]<1e-8
                    and all(x>=0 for x in o["emf_tail_rms_V"]+o["emf_tail_sixth_harmonic_V"])
                    and 0<=o["angle_tail_RMS_deg"]<=o["angle_tail_peak_deg"]
                    and 0<=o["near_zero_denominator_skips"]<=3200
                    and 0<=o["angle_local_vs_atan2_quadrant_count"]<=3200,
                    "FOQR accepted observer numerical receipt differs")
    i={(q["rpm"],q["stability"]["branch"]):q for q in cases}
    require(i[300,"ioqr_tustin"]["stability"]["continuous_coupled"]["max_real_s_per_s"]>0
            and i[600,"ioqr_tustin"]["stability"]["continuous_coupled"]["max_real_s_per_s"]>0
            and i[2000,"ioqr_tustin"]["observer"]["emf_tail_sixth_harmonic_V"][0]<
                i[2000,"foqr_matched"]["observer"]["emf_tail_sixth_harmonic_V"][0]<
                i[2000,"eso"]["observer"]["emf_tail_sixth_harmonic_V"][0],
            "FOQR retained adverse comparison differs")
    return dict(report=r,result_sha=RESULT_SHA,code_sha=CODE_SHA,pdf_sha=w.PDF_SHA,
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


def _continuous_value(c):
    if c["kind"]=="conditional_commensurate_mu_6_over_5":
        return f'{c["min_root_arg_deg"]:.7g}° / 18°'
    return f'{c["max_real_s_per_s"]:.7g} s⁻¹'


def render_local_wang_foqr_observer(projection):
    r=projection["report"]
    cases=r["cases"]
    accepted=[q for q in cases if q["observer"]]
    matched=[q for q in cases if q["stability"]["branch"]=="foqr_matched"]
    maxerr=max(q["native_exact_max_A"] for q in r["native_traces"])
    maxobs=max(q["observer"]["max_history_vs_state_A"] for q in accepted)
    out=['<div class="panel" data-local-evidence="selected-artifact-binding">',
         "<h4>Wang 2026 FOQR-ESO：组合观测器稳定性与原生条件实验（现有论文）</h4>",
         f"<dl><dt>DOI</dt><dd>{_h(DOI)}</dd>",
         f"<dt>原始期刊 PDF SHA-256</dt><dd><code>{_h(projection['pdf_sha'])}</code></dd>",
         f"<dt>审核结果 SHA-256</dt><dd><code>{_h(projection['result_sha'])}</code></dd>",
         f"<dt>观测器实验代码 SHA-256</dt><dd><code>{_h(projection['code_sha'])}</code></dd>",
         f"<dt>既有 Eq56 代码 SHA-256</dt><dd><code>{_h(projection['canonical_code_sha'])}</code>"
         "</dd></dl>",
         "<p>期刊正式版本 24 页，CC BY 4.0，22,402,669 bytes。通用 20 MiB PDF "
         "入口实际拒绝 empty or oversized input；本地专用精确哈希检查不改通用限制。"
         "六个既有核心文件固定，既有 Eq56/图11 和原生电流端口实验保留。</p>",
         "<h5>源参数与未给定的分数阶截止条件</h5>",
         "<p>16 kHz，R=1.875 Ω，Ld=Lq=4.4 mH，磁链 .0733 Wb，4 极对，"
         "ωo=1000π rad/s，kr=2e5，μ=1.2。源 IOQR wc=.01ωr，ωr=6ωhat；FOQR "
         "仅说匹配通带、未给定精确 wc。条件以独立 R(s) 共振处 −3.01 dB "
         "两交越点的总带宽匹配；同数值 wc 和 +5% 失谐另列，不假定分数阶量纲等同。"
         "预畸变 Tustin 是额外比较，并非作者确认方案。</p>",
         _table(["rpm","条件匹配 wc","目标通带 rad/s","条件通带 rad/s",
                 "分解因子极点核对最大差"],
                [(q["rpm"],q["stability"]["wc_numeric"],
                  q["stability"]["passband_matching"]["target_span_rad_s"],
                  q["stability"]["passband_matching"]["candidate_span_rad_s"],
                  q["stability"]["passband_matching"]["root_factor_max_difference"])
                 for q in matched]),
         "<h5>先验证组合稳定性，再接入原生观测器</h5>",
         "<p>源 Eq31 的反馈特征不由独立 ESO/QR 稳定性自动保证。整数 IOQR "
         "源参数在 300/600 rpm 条件的耦合连续特征实部 +10.468/+24.135 s⁻¹，"
         "独立五状态矩阵核对且对应分子非零；2000 rpm −1431.752 s⁻¹。"
         "条件 FOQR μ=6/5，令 s=ωo·v⁵，阶次 1/5，判据 |arg(v)|&gt;18°。"
         "匹配 wc 的前两速度最小角 17.84983°/17.80280°，后者 22.03644°；"
         "该结论仅针对源式及假设 wc，不是实际作者固件不稳定。</p>",
         _table(["rpm","分支","连续实部/扇区边界","连续条件",
                 "独立离散 QR 半径","耦合离散半径","独立特征多项式半径",
                 "印刷支路 DC 增益","观测器资格"],
                [(q["rpm"],s["branch"],_continuous_value(s["continuous_coupled"]),
                  "稳定" if s["continuous_coupled"]["stable"] else "违反",
                  s["isolated_discrete_pole_radius"],s["coupled_discrete_pole_radius"],
                  s["coupled_polynomial_pole_radius"],s["branch_dc_gain"],
                  "通过条件门" if s["stable_conditional"] else "拒绝")
                 for q in cases for s in (q["stability"],)]),
         "<p>源印刷 Eq56 分子/分母直接组合 10 阶 R(z)，独立二个 q 因子与组合多项式"
         "核对。完整观测器采用条件旧状态 Euler；实际作者全精度 IRID 系数与更新时标未知。"
         "低速 IOQR 独立支路半径小于 1，但耦合半径大于 1。21 条条件中 12 条"
         "在观测器执行前拒绝，无后续误差指标；2000 rpm 通过所有七条。"
         "非法分支不呈现形式频率响应为实际稳定性能。</p>",
         "<h5>原生电流端口与条件观测器对照</h5>",
         "<p>原生三条固定速度电机电流轨迹，共 9600 个保持；独立旋转 EMF 精确保持"
         f"核对差 {_h(f'{maxerr:.7g}')} A。通过极点门的 9 条条件、28800 个双轴"
         f"观测器 tick；独立历史递推/状态矩阵最大归一化状态差 {_h(f'{maxobs:.7g}')} A。"
         "固定已知预估角偏差 +10°，条件初值 iq=2 A，0.1 s 起注入 .45/.22 V "
         "γ/δ 六次电压扰动。源死区 2 µs 但真扰动幅相未知，注入幅值不由死区推出；"
         "不是原作者负载/速度瞬态。尾段 800 tick 为条件相干谐波计算。</p>",
         _table(["rpm","分支","BEMF RMS γ/δ V","六次 BEMF γ/δ V","局部角误差 RMS °",
                 "角偏差 °","近零分母跳过","局部 atan/atan2 象限差"],
                [(q["rpm"],q["stability"]["branch"],_pair(o["emf_tail_rms_V"]),
                  _pair(o["emf_tail_sixth_harmonic_V"]),o["angle_tail_RMS_deg"],
                  o["angle_tail_mean_deg"],o["near_zero_denominator_skips"],
                  o["angle_local_vs_atan2_quadrant_count"])
                 for q in accepted for o in (q["observer"],)]),
         "<p>2000 rpm 条件六次 γ 轴：ESO .39628 V、IOQR Tustin .01630 V、"
         "匹配 FOQR .12274 V，FOQR 小于 ESO 但大于 IOQR。保留这一反例，"
         "不宣称作者实际观测器劣化。只比较固定已知角条件观测器，角度不是完整 "
         "PLL/磁链观测器/无感速度电流闭环的真实结果。原始源码和数据仅依请求，"
         "原数据 0 行，无完整原作者复现、科学验收或硬件验收。</p></div>"]
    return "".join(out)
