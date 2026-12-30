"""Private Ortatepe SRLS reviewed source/conditional estimator aggregate."""
import json
import math
from pathlib import Path

from benchmarks import frontier_ortatepe_srls as s
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI=s.DOI
ENTRY="benchmarks/frontier_ortatepe_srls.py"
CODE_SHA="fe336c23be426ac24c54a60d5fd93a3acb27f8f9fc88190244a1f91d472bf373"
RESULT_SHA="87b73976344ae803e9c95e45889c9f5ecd5e4f6e3c83d87d70b310f9b7f390a8"
CORE_SHA="494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"
ROOT=Path(s.__file__).resolve().parents[1]


def _json(raw):
    def unique(items):
        d={}
        for key,value in items:
            require(key not in d,"duplicate SRLS aggregate key")
            d[key]=value
        return d
    r=json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)
                                 +"\n").encode()==raw,"noncanonical SRLS aggregate")
    return r


def _num(x):
    return type(x) in (float,int) and math.isfinite(x)


def load_ortatepe_srls_projection(result_path,result_sha,pdf_path,catalog_row):
    require(result_sha==RESULT_SHA,"reviewed SRLS result identity required")
    require(type(catalog_row) is dict and catalog_row.get("doi")==DOI
            and catalog_row.get("input_policy")=="operator_local"
            and catalog_row.get("intake_cohort")=="frontier_dec30",
            "SRLS canonical catalog identity differs")
    e=catalog_row.get("entrypoint")
    require(type(e) is dict and e.get("path")==ENTRY
            and e.get("module")=="benchmarks.frontier_ortatepe_srls"
            and e.get("sha256")==CODE_SHA,"SRLS canonical catalog entrypoint differs")
    require(_digest(_file(ROOT,ENTRY).read_bytes())==CODE_SHA
            and _digest(_file(ROOT,"src/oeal/models/pmsm.py").read_bytes())==CORE_SHA,
            "SRLS benchmark/native code identity differs")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(_digest(raw)==RESULT_SHA,"SRLS aggregate identity differs")
    p=Path(pdf_path).absolute()
    require(p.resolve()==p and p.is_file() and p.stat().st_size==s.PDF_BYTES,
            "wrong exact SRLS PDF path/size")
    raw_pdf=_file(p.parent,p.name).read_bytes()
    require(raw_pdf.startswith(b"%PDF-") and len(raw_pdf)==s.PDF_BYTES
            and _digest(raw_pdf)==s.PDF_SHA,"wrong exact SRLS PDF identity")
    r=_json(raw)
    require(r["doi"]==DOI and r["source_pdf_sha256"]==s.PDF_SHA
            and r["source_license"]=="CC BY-SA 4.0" and r["code_sha256"]==CODE_SHA
            and r["source_raw_rows"]==0 and r["source_experiment_reproduced"] is False
            and r["scientific_acceptance"] is False and r["hardware_acceptance"] is False,
            "SRLS source/scope differs")
    t=r["source_tables"]
    require(t["table3_timing_us_percent"]==[[25.2,50.4],[14.4,28.8]]
            and t["abstract_timing_us_percent"]==[26.5,53.]
            and math.isclose(t["table3_reduction_percent"],100*(1-14.4/25.2))
            and t["table4_reference_estimate_abs_relative"]==
                [[.154,.158,.004,2.59],[270.,258.,12.,4.44],[270.,260.,10.,3.70],
                 [.021,.0215,.0005,2.38]]
            and all(math.isclose(x,100*v[2]/v[0]) for x,v in
                    zip(t["recomputed_relative_percent"],
                        t["table4_reference_estimate_abs_relative"],strict=True))
            and t["table5_initial"]==list(s.INITIAL)
            and t["table5_lambda"]==.995 and t["table5_alpha"]==.9
            and t["body_example_alpha"]==.95
            and t["table5_initial_covariance_diagonal"]==.001
            and math.isclose(t["effective_memory_ms"],10.),
            "SRLS source tables/timing differ")
    a=r["math"]
    h=a["voltage_headroom"]
    require(a["d_zero_rank"]==0 and a["q_dynamic_rank"]==2
            and math.isclose(a["d_zero_covariance_after_2000"],.001/.995**2000)
            and math.isclose(a["q_derivative_witness_v"],.27)
            and [x["rpm"] for x in h]==[200.,500.,800.,1000.]
            and all(math.isclose(x["emf_v"],s.P*x["rpm"]*math.tau/60*s.PSI)
                    and math.isclose(x["linear_cap_v"],s.VDC/math.sqrt(3))
                    and math.isclose(x["margin_v"],x["linear_cap_v"]-x["emf_v"])
                    for x in h)
            and h[-1]["margin_v"]<-5, "SRLS rank/headroom scope differs")
    n=r["native"]
    traces=n["traces"]
    modes=("oracle_same_epoch","filtered_backward","filtered_interval_aligned")
    branches=("literal_d","voltage_q","oracle_nuisance")
    require(n["native_holds"]==12000 and n["native_substeps"]==48000
            and n["rejected_conditions"]==[
                {"rpm":1000.,"reason":"no-load EMF exceeds assumed linear cap"}]
            and [(x["rpm"],x["d_target_amplitude_a"]) for x in traces]==
            [(rpm,amp) for rpm in (200.,500.) for amp in (0.,.03,.5)]
            and all(x["native_holds"]==2000 and 0<=x["max_applied_v"]<=s.VDC/math.sqrt(3)+1e-12
                    and [(c["mode"],c["branch"]) for c in x["cases"]]==
                    [(m,b) for m in modes for b in branches] for x in traces),
            "SRLS native trace/mode identity differs")
    rows=[c for x in traces for c in x["cases"]]
    require(len(rows)==54 and sum(c["rejected_at"] is not None for c in rows)==39
            and all(c["rejected_at"] is not None for c in rows
                    if c["branch"]!="oracle_nuisance")
            and sum(c["rejected_at"] is None for c in rows
                    if c["branch"]=="oracle_nuisance")==15
            and all(c["joint_rank"]==4 and c["samples"]==(2000 if
                    c["mode"]=="oracle_same_epoch" else 1999)
                    and 0<=c["independent_batch_relative_max"]<1e-9
                    and 0<=c["compiler_label_gap_v"]<1e-10
                    and len(c["terminal_estimate"])==4 and len(c["joint_unweighted_ls"])==4
                    and all(_num(v) for v in c["terminal_estimate"]+c["joint_unweighted_ls"])
                    and (c["rejected_at"] is None and c["accepted_updates"]==c["samples"]
                         or c["rejected_at"]==c["attempted_updates"]==c["accepted_updates"]+1
                         and (min(c["terminal_estimate"])<=0
                              or max(abs(v/a) for v,a in zip(c["terminal_estimate"],
                                      (s.R,s.L,s.L,s.PSI),strict=True))>100))
                    for c in rows)
            and all(c["joint_max_relative_error"]<5e-13 for c in rows
                    if c["mode"]=="oracle_same_epoch"),
            "SRLS rejection/reference evidence differs")
    return dict(report=r,result_sha=RESULT_SHA,code_sha=CODE_SHA,pdf_sha=s.PDF_SHA)


def _table(headers,rows):
    parts=["<table><thead><tr>"]
    parts.extend(f"<th>{_h(x)}</th>" for x in headers)
    parts.append("</tr></thead><tbody>")
    for row in rows:
        parts.append("<tr>")
        parts.extend(f"<td>{_h(f'{x:.7g}' if type(x) in (int,float) else x)}</td>" for x in row)
        parts.append("</tr>")
    return "".join(parts)+"</tbody></table>"


def render_local_ortatepe_srls(view):
    r=view["report"]
    t=r["source_tables"]
    a=r["math"]
    n=r["native"]
    parts=[
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Ortatepe/Özlü 2026 顺序RLS</h4>",
        "<p>Gazi University Journal of Science Part A 13(1), 419–433，"
        "精确15页出版PDF，CC BY-SA 4.0。只在本地核验原文，无源图、原始数据或作者软件。</p><dl>",
        f"<dt>DOI</dt><dd>{_h(DOI)}</dd>",
        f"<dt>审核 PDF SHA-256</dt><dd><code>{_h(view['pdf_sha'])}</code></dd>",
        f"<dt>审核结果 SHA-256</dt><dd><code>{_h(view['result_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(view['code_sha'])}</code></dd></dl>",
        "<h5>作者表2/3/4/5 · 时间与精度不能混用</h5>",
        "<p>500 W、48 V、15极对，R=.154 Ω、Ld=Lq=270 µH、磁链=.021 Wb。"
        "20 kHz（50 µs）；表5 λ=.995、α=.9（正文例示.95），初值"
        "[.2 Ω,500 µH,500 µH,.01 Wb]，两2×2块P0=.001I。"
        "等效遗忘记忆200次/10 ms，不是实测收敛时间。</p>",
        _table(["来源/方案","执行时间 µs","CPU占周期 %"],
               [("表3 标准RLS",*t["table3_timing_us_percent"][0]),
                ("表3 顺序RLS",*t["table3_timing_us_percent"][1]),
                ("摘要/结论 顺序RLS",*t["abstract_timing_us_percent"])]),
        f'<p>源表3耗时减少 {t["table3_reduction_percent"]:.7g}%；'
        '摘要26.5 µs/53%不能与表3 14.4 µs/28.8%合为同一实测值。'
        '标准标量观测的4×4协方差RLS未必需要每次求4×4密集逆；'
        '不可用该实测推断所有实现的运算量或WCET。</p>',
        _table(["参数/单位","源参考","源估计","绝对误差","源相对误差 %","重算 %"],
               [(label,*v,recalc) for label,v,recalc in zip(
                   ("R Ω","Ld µH","Lq µH","磁链 Wb"),
                   t["table4_reference_estimate_abs_relative"],
                   t["recomputed_relative_percent"],strict=True)]),
        "<p>表4重算基于印刷舍入值，原始未舍入记录缺失。六小时升温仅作者背景，"
        "不宣称本地热试验或源曲线恢复。</p>",
        "<h5>独立数学 · rank、导数、线性电压边界</h5>",
        f'<p>Eq.7 理想id=0且did/dt=0时d块rank={a["d_zero_rank"]}；'
        f'动态q块rank={a["q_dynamic_rank"]}，q电流不能自动补足d块信息。'
        f'无激励2000次更新时假设协方差从.001增至{a["d_zero_covariance_after_2000"]:.7g}。'
        f'Eq.8印刷q回归量使用d电流导数，与Eq.1正确q导数在条件测试相差'
        f'{a["q_derivative_witness_v"]:.7g} V，不推断作者固件究竟哪一式。</p>',
        _table(["源速度 rpm","条件空载EMF V","假设线性SVPWM上限 V","余量 V"],
               [(x["rpm"],x["emf_v"],x["linear_cap_v"],x["margin_v"])
                for x in a["voltage_headroom"]]),
        "<p>1000 rpm只在假设相峰值磁链和线性调制下拒绝；实际磁链标度、"
        "弱磁/过调制不明，不能据此宣布源实验不可能。</p>",
        "<h5>OEAL 原生条件试验 · 先保留失败再判断</h5>",
        f'<p>{n["native_holds"]} 个原生保持，{n["native_substeps"]} 个RK4子步；'
        '6条固定200/500 rpm条件轨迹，d目标幅值0/.03/.5 A，q人为激励。'
        '三种处理：真实同拍原生导数；当前标签LPF后向差分；上一实际保持电压与'
        '同区间梯形平均电流、差分对齐再滤波。不是作者未知ADC/PWM采样时序。'
        '每种处理分别试Eq.8字面d导数、Eq.1一致q导数，以及真实交叉扰动参数'
        '已知的理想隔离（oracle nuisance，不是未知参数可部署估计器）。</p>',
        "<p>54组估计中39组触发我们设定的非正参数或超过100倍名义值保护；"
        "36组真实源初值的两个顺序分支全部拒绝，其余3组为同标签滤波的理想隔离。"
        "保留首个拒绝估计及尝试/接受次数，不再向控制器传播。15组理想隔离完成，"
        "不代表源顺序估计器通过。保护非作者固件；拒绝不等于作者系统不稳定。</p>",
    ]
    for x in n["traces"]:
        parts.append(f'<h6>{x["rpm"]:.7g} rpm, d目标幅值{x["d_target_amplitude_a"]:.7g} A; '
                     f'最大保持电压{x["max_applied_v"]:.7g} V</h6>')
        parts.append(_table(["处理","分支","尝试/接受/首次拒绝",
             "末次R Ω","末次Ld µH","末次Lq µH","末次磁链 Wb",
             "末次最大相对误差","d/q/全联合rank","独立联合拟合相对误差","递推/批参考相对差"],
             [(c["mode"],c["branch"],
               f'{c["attempted_updates"]}/{c["accepted_updates"]}/{c["rejected_at"] or "无"}',
               c["terminal_estimate"][0],1e6*c["terminal_estimate"][1],
               1e6*c["terminal_estimate"][2],c["terminal_estimate"][3],
               c["max_terminal_relative_error"],f'{c["d_rank"]}/{c["q_rank"]}/{c["joint_rank"]}',
               c["joint_max_relative_error"],c["independent_batch_relative_max"])
              for c in x["cases"]]))
    parts.append("<p>例：500 rpm、d目标.5 A，同标签滤波全联合误差.8072645，"
                 "区间对齐.0002089178；真实导数全联合rank4相对误差&lt;5e−13。"
                 "区间对齐改善独立联合拟合，但真实源初值顺序分支依然拒绝。"
                 "源测量记录、精确时标及作者FOC未绑定；无原作者完整实验、科学或独立硬件验收。"
                 "</p></div>")
    return "".join(parts)
