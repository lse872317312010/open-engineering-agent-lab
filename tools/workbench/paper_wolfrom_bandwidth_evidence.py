"""Private local Wolfrom mechanical frequency and conditional workload display."""

import json
import math
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = "10.3389/frobt.2026.1793978"
ENTRY = "benchmarks/frontier_wolfrom_bandwidth.py"
MODULE = "benchmarks.frontier_wolfrom_bandwidth"
CODE_SHA = "57bb7b3f84451c049560ef66fed3fcb89f0234d0e1e3b13620ded70024eee81d"
RESULT_SHA = "f392870d81f2d1c68205647559e0b0d7658127fe199712159cc1c9b5e37902f9"
PDF_SHA = "05742eb7844e30ad05a354fc09d39b0346e6081d3fd43cf32a1ecdace5aa3439"
NATIVE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
ROOT = Path(__file__).resolve().parents[2]
PINS = {ENTRY: CODE_SHA, "src/oeal/multiphysics.py": NATIVE_SHA}
GEARS = [50,100,222]
ALPHAS = [1,10,50,100,222,300]


def _num(v):
    return type(v) in (int,float) and math.isfinite(v)


def _close(a,b,rtol=1e-10,atol=1e-12):
    return _num(a) and _num(b) and math.isclose(a,b,rel_tol=rtol,abs_tol=atol)


def _bind(row):
    e=row.get("entrypoint")
    require(row.get("doi")==DOI and row.get("source_status")=="exact_source_pdf_required"
            and row.get("input_policy")=="operator_local"
            and row.get("intake_cohort")=="frontier_dec30" and row.get("cohort_ref") is None
            and isinstance(e,dict) and e.get("path")==ENTRY and e.get("module")==MODULE
            and e.get("sha256")==CODE_SHA, "reviewed Wolfrom canonical entry differs")


def _validate(r):
    require(r["paper_doi"]==DOI
            and r["source_pdf_url"]==(
                "https://www.frontiersin.org/journals/robotics-and-ai/articles/"
                "10.3389/frobt.2026.1793978/pdf")
            and r["source_pdf_sha256"]==PDF_SHA and r["source_pages"]==12
            and r["native_joint_rhs_code_sha256"]==NATIVE_SHA
            and r["source_figure3_gear_ratios"]==GEARS and r["conditional_alpha_grid"]==ALPHAS
            and r["source_figure3_JL_kg_m2"]==1. and r["source_figure3_K_Nm_per_rad"]==10000.
            and r["source_figure3_y_axes_dimensionless_no_numeric_ticks"] is True
            and r["native_frequency_input_evaluations"]==432
            and r["native_time_domain_ticks"]==6144
            and r["undamped_singular_resonance_rejected"] is True
            and r["source_table2_reflected_total_inertia_kg_m2"]==1.2445
            and r["actual_source_measurement_rows"]==0
            and all(r[k] is False for k in (
                "source_table2_actual_individual_inertias_confirmed","source_observer_rerun",
                "source_dynamic_hardware_rerun","full_paper_acceptance","hardware_acceptance",
                "safety_certification_claim")),
            "Wolfrom source identity or acceptance scope differs")
    require(0<=r["native_frequency_relative_reference_max"]<1e-6
            and 0<=r["native_crossing_max_rad_s"]<1e-5,"Wolfrom native reference differs")
    cases=r["frequency_cases"]
    require(len(cases)==18 and [(v["gear_ratio"],v["alpha"]) for v in cases]==
            [(i,a) for i in GEARS for a in ALPHAS],"Wolfrom case inventory differs")
    q=1/math.sqrt(2)
    for v in cases:
        i,a=v["gear_ratio"],v["alpha"]
        jm=1/a**2
        ratio=a*a/i**2
        pole=100*math.sqrt(1+ratio)
        fw=100*math.sqrt((1-q)/(1-q/(1+ratio)))
        bw=pole*math.sqrt(1+math.sqrt(2))
        require(_close(v["conditional_JM_kg_m2"],jm)
                and _close(v["antiresonance_rad_s"],100.)
                and _close(v["undamped_pole_rad_s"],pole)
                and _close(v["forward_first_down_cross_rad_s"],fw)
                and _close(v["backward_high_side_down_cross_rad_s"],bw)
                and _close(v["absolute_backward_dc_gain_rad_s2_per_Nm"],i/(i*i*jm+1))
                and fw<100<pole<bw
                and v["sampled_near_pole_backward_normalized_peak"]>40,
                "Wolfrom source formula or pole crossing differs")
    time=r["time_domain_cases"]
    require(len(time)==6 and [v["gear_ratio"] for v in time]==[50,50,100,100,222,222]
            and all(v["gear_ratio"]==v["alpha"] and v["ticks"]==1024
                    and 0<=v["relative_peak_error"]<1e-5
                    and v["ref_motor_acceleration_amplitude_rad_s2"]>0 for v in time),
            "Wolfrom native time-domain inventory differs")
    for j,v in enumerate(time):
        want=100*math.sqrt(2)*(.5 if j%2==0 else math.sqrt(1+math.sqrt(2)))
        require(_close(v["speed_frequency_rad_s"],want),"Wolfrom forcing frequency differs")
    damp=r["damped_conditional_cases"]
    require([x["conditional_damping_ratio"] for x in damp]==[.02,.2,.7]
            and all(x["shaft_damping_Nms"]>0 for x in damp)
            and damp[0]["normalized_response_at_undamped_pole"]>
            damp[1]["normalized_response_at_undamped_pole"]>
            damp[2]["normalized_response_at_undamped_pole"]>1.
            and .707<damp[0]["normalized_response_at_lossless_bw"]<
            damp[1]["normalized_response_at_lossless_bw"]<
            damp[2]["normalized_response_at_lossless_bw"]<1.,
            "Wolfrom synthetic damping comparison differs")
    split=r["synthetic_same_total_inertia_split"]
    require([v["load_fraction"] for v in split]==[.01,.1,.5,.9,.99],
            "Wolfrom synthetic inertia split inventory differs")
    for v in split:
        jl,jm=v["load_inertia_kg_m2"],v["motor_inertia_kg_m2"]
        require(jl>0 and jm>0 and _close(jl+222**2*jm,1.2445)
                and _close(jl/1.2445,v["load_fraction"])
                and _close(v["conditional_backward_bw_rad_s"],
                           math.sqrt((1+math.sqrt(2))*1e4*(1/jl+1/(222**2*jm)))),
                "Wolfrom synthetic same-inertia split differs")
    high=r["synthetic_fixed_inertia_high_ratio"]
    require([v["gear_ratio"] for v in high]==[50,100,222,1000,10000],
            "Wolfrom synthetic high-ratio inventory differs")
    for v in high:
        i=v["gear_ratio"]
        require(_close(v["backward_dc_gain"],i/(i*i*1e-4+1))
                and _close(v["backward_high_side_rad_s"],
                           math.sqrt((1+math.sqrt(2))*1e4*(1+1/(i*i*1e-4)))),
                "Wolfrom high-ratio sensitivity witness differs")
    return r


def load_wolfrom_projection(result_path,result_sha,source_pdf,catalog_row):
    _bind(catalog_row)
    require(result_sha==RESULT_SHA,"reviewed Wolfrom result digest required")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(_digest(raw)==RESULT_SHA,"Wolfrom derived bytes differ")

    def unique(items):
        out={}
        for k,v in items:
            require(k not in out,"duplicate Wolfrom JSON key")
            out[k]=v
        return out

    r=json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and
            (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==raw,
            "noncanonical Wolfrom aggregate")
    _validate(r)
    pdf=Path(source_pdf).absolute()
    p=_file(pdf.parent,pdf.name)
    require(p.stat().st_size==1838339 and _digest(p.read_bytes())==PDF_SHA,
            "Wolfrom source PDF bytes differ")
    for name,digest in PINS.items():
        require(_digest(_file(ROOT,name).read_bytes())==digest,
                "Wolfrom implementation bytes differ")
    return dict(report=r,result_sha=RESULT_SHA,code_sha=CODE_SHA)


def render_local_wolfrom(p):
    r=p["report"]
    cases=r["frequency_cases"]
    svg=[
        '<svg viewBox="0 0 650 250" role="img" '
        'aria-label="Wolfrom 不同惯量比的条件带宽与弹性极点">',
        '<text x="8" y="15" font-size="12">条件计算：反向高侧 −3 dB '
        '与无阻尼弹性极点 (rad/s)</text>',
    ]

    def x(a):
        return 46+550*a/300

    def y(v):
        return 210-170*v/1000

    for v in (0,250,500,750,1000):
        svg.append(f'<text x="4" y="{y(v)+4:.2f}" font-size="10">{v}</text>'
                   f'<line x1="40" x2="640" y1="{y(v)}" y2="{y(v)}" stroke="#ddd"/>')
    for a in (0,50,100,200,300):
        svg.append(f'<text x="{x(a)-5:.2f}" y="228" font-size="10">{a}</text>')
    for i,color in zip(GEARS,("#2878b5","#d65b45","#4c995d"),strict=True):
        group=[v for v in cases if v["gear_ratio"]==i]
        for field,dash in (("backward_high_side_down_cross_rad_s",""),
                           ("undamped_pole_rad_s",' stroke-dasharray="4 4"')):
            pts=" ".join(f'{x(v["alpha"]):.2f},{y(v[field]):.2f}' for v in group)
            svg.append(f'<polyline points="{pts}" fill="none" stroke="{color}"'
                       f' stroke-width="2"{dash}/>')
    svg.append('</svg>')
    parts=[
        '<div class="panel" data-local-evidence="wolfrom-derived">',
        '<h4>Borremans 2026 · Wolfrom 高减速比机器人关节的反向感知带宽</h4>',
        '<p>精确核查12页公开源PDF，式4a–c、11–15、图3和表2。'
        '本面板只展示条件化计算结果，不分发原图、原PDF或原始测量记录。</p>',
        f'<p>源PDF <code>{PDF_SHA}</code><br>审核代码 <code>{_h(p["code_sha"])}</code><br>'
        f'派生结果 <code>{_h(p["result_sha"])}</code><br>'
        f'原生机械核心 <code>{NATIVE_SHA}</code></p>',
        '<h5>原生机械频率响应 · 条件仿真而非作者闭环</h5>',
        f'<p>采用源图3的 K=10000 N·m/rad、JL=1 kg·m²、减速比50/100/222，'
        '独立取6个惯量比 α 值。18个条件、432次频域输入评估，通过已有 OEAL'
        ' joint_rhs 原生机械端口，去掉摩擦、重力、阻尼及传动误差。'
        '独立式12和角位移谐波求解的最大尺度误差 '
        f'{r["native_frequency_relative_reference_max"]:.3e}，'
        f'交点最大差 {r["native_crossing_max_rad_s"]:.3e} rad/s。</p>',
        "".join(svg),
        '<p>横轴 α=√(JL/JM)，蓝/红/绿分别为减速比50/100/222；'
        '实线为反向高侧下降交点，虚线为无阻尼极点。由独立条件计算生成，'
        '原图3纵轴无数值刻度，不能声称原图数值复现。</p>',
        '<p>式15高侧 −3 dB 交点恒为无阻尼弹性极点的1.55377倍。'
        '极点以前反向幅值上升；精确极点没有有界稳态频率响应，已拒绝计算。'
        '这是高侧下降交点，并非连续低通带宽或保证传感器可检测。'
        '正向第一个下降交点位于反共振之前。</p>',
        '<table><thead><tr><th>减速比</th><th>α</th><th>正向首交点</th>'
        '<th>弹性极点</th><th>反向高侧交点</th><th>反向DC绝对增益</th></tr></thead><tbody>',
    ]
    for v in cases:
        parts.append(f'<tr><td>{v["gear_ratio"]}</td><td>{v["alpha"]}</td>'
                     f'<td>{v["forward_first_down_cross_rad_s"]:.3f}</td>'
                     f'<td>{v["undamped_pole_rad_s"]:.3f}</td>'
                     f'<td>{v["backward_high_side_down_cross_rad_s"]:.3f}</td>'
                     f'<td>{v["absolute_backward_dc_gain_rad_s2_per_Nm"]:.5f}</td></tr>')
    parts += [
        '</tbody></table>',
        '<p>交点和极点均为 rad/s；绝对增益单位为 (rad/s²)/(N·m)。</p>',
        '<h5>实际原生机械正弦负载积分</h5>',
        f'<p>6组条件，初始化为独立周期解，每组4周期，{r["native_time_domain_ticks"]:,} '
        '步原生 RK4 积分；不是控制器或作者实验轨迹。'
        f'电机加速度峰值参考最大相对差 '
        f'{max(v["relative_peak_error"] for v in r["time_domain_cases"]):.3e}。</p>',
        '<h5>阻尼条件负例 · 非实物参数</h5>',
        '<table><thead><tr><th>合成阻尼比</th><th>原无阻尼极点处归一化增益</th>'
        '<th>原无阻尼反向交点处归一化增益</th></tr></thead><tbody>',
    ]
    for v in r["damped_conditional_cases"]:
        parts.append(f'<tr><td>{v["conditional_damping_ratio"]:.2f}</td>'
                     f'<td>{v["normalized_response_at_undamped_pole"]:.5f}</td>'
                     f'<td>{v["normalized_response_at_lossless_bw"]:.5f}</td></tr>')
    parts += [
        '</tbody></table>',
        '<p>合成阻尼改变相对频率响应，原无阻尼交点不一定仍然为 −3 dB；'
        '没有确定作者实物阻尼。</p>',
        '<h5>源表2的总折算惯量与人为不可辨识性</h5>',
        '<p>源表2减速比222:1，总折算惯量1.2445 kg·m²；未确认电机与负载的单独惯量。'
        '保持总量不变，采用源图3刚度1e4的5个人为分配，'
        '反向高侧交点可从278.56到1399.82 rad/s。不是实机范围。</p>',
        '<table><thead><tr><th>负载惯量占比</th><th>合成JM (kg·m²)</th>'
        '<th>合成JL (kg·m²)</th><th>反向高侧交点 (rad/s)</th></tr></thead><tbody>',
    ]
    for v in r["synthetic_same_total_inertia_split"]:
        parts.append(f'<tr><td>{v["load_fraction"]:.2f}</td>'
                     f'<td>{v["motor_inertia_kg_m2"]:.3e}</td>'
                     f'<td>{v["load_inertia_kg_m2"]:.6f}</td>'
                     f'<td>{v["conditional_backward_bw_rad_s"]:.3f}</td></tr>')
    parts += [
        '</tbody></table>',
        '<h5>绝对感知增益与归一化带宽不可混同</h5>',
        '<p>固定合成 JL=1、JM=1e−4 kg·m²，不同减速比条件：</p>',
        '<table><thead><tr><th>减速比</th><th>反向高侧交点 (rad/s)</th>'
        '<th>绝对DC增益 (rad/s²)/N·m</th></tr></thead><tbody>',
    ]
    for v in r["synthetic_fixed_inertia_high_ratio"]:
        parts.append(f'<tr><td>{v["gear_ratio"]}</td>'
                     f'<td>{v["backward_high_side_rad_s"]:.3f}</td>'
                     f'<td>{v["backward_dc_gain"]:.5f}</td></tr>')
    parts += [
        '</tbody></table>',
        '<p>减速比升高时归一化高侧交点趋于有限，但绝对负载力矩感知增益'
        '在这组条件下先升高至减速比100，再持续降低。'
        '探测能力还涉及传感器噪声、分辨率及其他设备参数。</p>',
        '<p>零条原始测量记录，未重跑作者观测器、阻抗控制、实物或接触实验；'
        '未宣称完整论文、硬件验收或安全认证。</p>',
        '</div>',
    ]
    return "".join(parts)
