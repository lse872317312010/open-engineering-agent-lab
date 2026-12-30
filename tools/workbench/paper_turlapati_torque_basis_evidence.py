"""Derived-only local Turlapati torque-basis identifiability panel."""

import json
import math
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = "10.3390/s24237465"
ENTRY = "benchmarks/frontier_turlapati_torque_basis.py"
MODULE = "benchmarks.frontier_turlapati_torque_basis"
CODE_SHA = "834c6341ec8a9c5ea53c0896e7b5bce78dcb5371215d5fcd219813e76a8ed695"
RESULT_SHA = "9aaa05f041a49690b081c8c8f20b1d143b85c68677cffc9f00d98ea7cafc02c4"
SOURCE_SHA = "f0d47a9f73e55a1c79cafc7cd7b374888927d104a7ea7aaca84d0febdaff252d"
MODEL_SHA = "ce552c36a92e2c37004b953db2568b786c0761ddffc3fd36700b3028cf52ba6e"
TRACE_SHA = "352936abed7ce49b2a34d617cf4d91ea3cb89f627bdcb0f4d8d6dee999425356"
ROOT = Path(__file__).resolve().parents[2]
PINS = {
    ENTRY: CODE_SHA,
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
FAMILIES = ("constant_positive", "alternating", "rest_and_alternating")
FAMILY_LABELS = ("恒定正速度", "交变速度", "交变＋静止")
MODES = ("literal_sum", "piecewise_gated")
ALPHAS = (1.5,6.,100.)


def _num(x):
    return type(x) in (float,int) and math.isfinite(x)


def _bind(row):
    e=row.get("entrypoint")
    require(row.get("doi")==DOI and row.get("input_policy")=="bundled"
            and row.get("source_status")=="indexed_exact_text_transcription"
            and row.get("intake_cohort")=="frontier_dec30" and row.get("cohort_ref") is None
            and isinstance(e,dict) and e.get("path")==ENTRY and e.get("module")==MODULE
            and e.get("sha256")==CODE_SHA,
            "reviewed Turlapati canonical entry differs")


def _validate(r):
    require(r["paper_doi"]==DOI and r["source_url"]=="https://www.mdpi.com/1424-8220/24/23/7465"
            and r["source_status"]==(
                "publisher exact full text reviewed; no local PDF or author dataset bytes")
            and r["source_transcription_sha256"]==SOURCE_SHA
            and r["model_description_sha256"]==MODEL_SHA and r["synthetic_trace_sha256"]==TRACE_SHA
            and r["author_basis_count_alpha_and_gate_unverified"] is True
            and r["source_measured_raw_rows"]==0 and r["full_paper_acceptance"] is False
            and r["hardware_acceptance"] is False and r["native_holdout_evaluations"]==6002,
            "Turlapati source identity or acceptance differs")
    s=r["source_reported"]
    require(s["robot"]=="Kinova Gen3 joint7" and s["no_load_duration_s"]==30
            and s["command_torque_range_Nm"]==[1,3] and s["no_load_filter_Hz"]==1
            and s["reported_offset_Nm"]==-.1189 and s["reported_ripple_amplitude_Nm"]==.2
            and s["reported_friction_extrema_Nm"]==[-.3,.1]
            and s["benchmark_RMS_before_percent"]==27 and s["benchmark_RMS_after_percent"]==11
            and s["source_data_code"]==(
                "publisher link points to institutional private URL; CAPTCHA blocked"),
            "Turlapati source measurement labels differ")
    a=r["assumptions"]
    require(a["two_harmonics"] is True
            and a["synthetic_weights"]==[.02,.1,-.3,.001,.15,-.04,.03,.02,-.1189]
            and a["basis_names"]==["viscous","coulomb_plus","coulomb_minus","inertia",
                                   "cos1","cos2","sin1","sin2","offset"]
            and a["gauge_vector"]==[0.,1.,1.,0.,0.,0.,0.,0.,-1.]
            and a["synthetic_alpha"]==list(ALPHAS),
            "Turlapati synthetic witness assumptions differ")
    labels=[(f,a,m) for f in FAMILIES for a in ALPHAS for m in MODES]
    cases=r["cases"]
    require(len(cases)==len(labels)==18,"Turlapati design inventory differs")
    for row,(family,alpha,mode) in zip(cases,labels,strict=True):
        want=5 if family==FAMILIES[0] else (8 if mode==MODES[0] else 9)
        sv=row["singular_values"]
        require((row["state_family"],row["alpha"],row["mode"])==(family,alpha,mode)
                and row["samples"]==(3101 if family==FAMILIES[2] else 3001)
                and row["rank"]==want and len(sv)==9
                and all(_num(x) and x>=0 for x in sv)
                and all(a>=b for a,b in zip(sv[:-1],sv[1:],strict=True))
                and _num(row["gauge_max"]) and row["gauge_max"]>=0
                and _num(row["residual_rms_Nm"]) and 0<=row["residual_rms_Nm"]<1e-12
                and _num(row["synthetic_fit_offset_Nm"]),
                "Turlapati rank witness differs")
        if mode==MODES[0]:
            require(row["gauge_max"]<1e-12,"literal complementary null differs")
        elif family!=FAMILIES[0]:
            require(sv[-1]>.8,"piecewise alternative rank differs")
    for key in ("max_native_vs_reference_Nm","max_gauge_prediction_difference_Nm",
                "max_external_residual_Nm","synthetic_load_contamination_residual_max_Nm"):
        require(_num(r[key]) and 0<=r[key]<1e-12,"Turlapati residual differs")
    require(math.isclose(r["fitted_offset_Nm"],-.1459333333333332)
            and math.isclose(r["fitted_offset_Nm"]-r["shifted_offset_Nm"],.7)
            and r["synthetic_load_contamination_Nm"]==.15
            and math.isclose(r["zero_velocity_literal_coulomb_Nm"],-.1)
            and r["zero_velocity_piecewise_coulomb_Nm"]==0.,
            "Turlapati gauge/load/zero-speed witnesses differ")
    return r


def load_turlapati_projection(result_path,result_sha,catalog_row):
    _bind(catalog_row)
    require(result_sha==RESULT_SHA,"reviewed Turlapati result digest required")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(_digest(raw)==RESULT_SHA,"Turlapati derived bytes differ")

    def unique(items):
        out={}
        for k,v in items:
            require(k not in out,"duplicate Turlapati JSON key")
            out[k]=v
        return out

    r=json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and
            (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==raw,
            "noncanonical Turlapati result")
    _validate(r)
    for name,digest in PINS.items():
        require(_digest(_file(ROOT,name).read_bytes())==digest,
                "Turlapati implementation bytes differ")
    return dict(report=r,result_sha=RESULT_SHA,code_sha=CODE_SHA)


def render_local_turlapati(p):
    r=p["report"]
    c=r["cases"]
    s=r["source_reported"]
    selected=[v for v in c if v["state_family"]=="alternating" and v["alpha"]==6.]
    graph=[
        '<svg viewBox="0 0 620 234" role="img" aria-label="合成设计矩阵奇异值对比">',
        '<text x="8" y="15" font-size="12">交变速度 / α=6：归一化奇异值（对数轴）</text>',
    ]
    def xx(i):
        return 60+65*i

    def yy(x):
        return 38+160*max(0.,min(16.,-math.log10(max(x,1e-16))))/16.
    for exponent in (0,4,8,12,16):
        y=yy(10.**(-exponent))
        graph.append(f'<text x="6" y="{y+3:.2f}" font-size="10">1e−{exponent}</text>'
                     f'<line x1="50" x2="588" y1="{y:.2f}" y2="{y:.2f}" stroke="#ddd"/>')
    for i in range(9):
        graph.append(f'<text x="{xx(i)-4}" y="217" font-size="10">{i+1}</text>')
    for v,color in zip(selected,("#d15642","#267bb7"),strict=True):
        vals=v["singular_values"]
        points=" ".join(f"{xx(i):.2f},{yy(x/vals[0]):.2f}" for i,x in enumerate(vals))
        graph.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2"/>')
        for i,x in enumerate(vals):
            graph.append(f'<circle cx="{xx(i):.2f}" cy="{yy(x/vals[0]):.2f}" '
                         f'r="3" fill="{color}"/>')
    graph.append('</svg>')
    parts=[
        '<div class="panel" data-local-evidence="turlapati-derived">',
        '<h4>Turlapati / Nguyen 2024 · 关节内在力矩补偿的基函数可辨识性</h4>',
        '<p>核对出版方 Eq.2/7/8/9/14/16；原始数据/代码入口出现 CAPTCHA，'
        '未取得作者数据或 PDF 字节。以下是明确的合成回归实验，不是原作者力矩测量、'
        '闭环或独立硬件验收。</p>',
        f'<p>审核代码 <code>{_h(p["code_sha"])}</code><br>'
        f'派生结果 <code>{_h(p["result_sha"])}</code><br>'
        f'方程描述 <code>{MODEL_SHA}</code><br>合成序列 <code>{TRACE_SHA}</code></p>',
        '<h5>两个互补 sigmoid 与常量偏移存在结构冗余</h5>',
        '<p>Eq.9 的两列满足 φ₊+φ₋=1，Eq.14 又包含常量项。'
        '如果按 Eq.16 字面相加，w₊、w₋ 同加 c，offset 减 c，'
        '所有预测保持不变。因此无论激励多丰富，此字面分解都不具有唯一物理参数。'
        'Eq.8 的速度门控是另一种解释；这里分别计算，不推断作者究竟使用哪一分支。</p>',
        ''.join(graph),
        '<p>红：字面相加；蓝：速度门控。两条曲线各归一化到自己的最大奇异值，'
        '1e−16 为显示下限；数值秩依赖合成激励和数值库，解析零方向不依赖。</p>',
        '<table><thead><tr><th>合成激励</th><th>α</th><th>字面秩 / 9</th>'
        '<th>门控秩 / 9</th></tr></thead><tbody>',
    ]
    for i,label in enumerate(FAMILY_LABELS):
        for j,alpha in enumerate(ALPHAS):
            a,b=c[6*i+2*j:6*i+2*j+2]
            parts.append(f'<tr><td>{label}</td><td>{alpha:g}</td><td>{a["rank"]}/9</td>'
                         f'<td>{b["rank"]}/9</td></tr>')
    parts += [
        '</tbody></table><h5>独立合成轨迹的原生算术及两个反例</h5>',
        f'<p>6,002 次原生权重求和与扣除计算，独立参考最大差 '
        f'{r["max_native_vs_reference_Nm"]:.3e} N·m；两组等价回归参数中偏移 '
        f'{r["fitted_offset_Nm"]:.6f} 改为 {r["shifted_offset_Nm"]:.6f} N·m，'
        f'预测差最大 {r["max_gauge_prediction_difference_Nm"]:.3e} N·m。'
        f'另在所谓“空载”训练信号中加入合成外载 {r["synthetic_load_contamination_Nm"]:.2f} N·m，'
        '该外载被模型完全吞掉，残差最大 '
        f'{r["synthetic_load_contamination_residual_max_Nm"]:.3e} N·m。'
        '这不是作者实测，而是校准数据污染的不可辨识反例。</p>',
        f'<p>合成不等权重在零速度时，字面 Coulomb 项 '
        f'{r["zero_velocity_literal_coulomb_Nm"]:.1f} N·m，速度门控为 '
        f'{r["zero_velocity_piecewise_coulomb_Nm"]:.1f} N·m。两种解释不能混同。'
        '谐波阶数 2、α、各回归权重均为本合成条件，非作者识别参数。</p>',
        '<h5>仅原文报告的真实测量</h5>',
        '<table><thead><tr><th>报告项目</th><th>数值</th></tr></thead><tbody>',
        f'<tr><td>实验对象</td><td>{_h(s["robot"])}</td></tr>',
        f'<tr><td>空载图示滤波截止频率</td><td>{s["no_load_filter_Hz"]} Hz</td></tr>',
        f'<tr><td>报告偏移</td><td>{s["reported_offset_Nm"]} N·m</td></tr>',
        f'<tr><td>轴承检测补偿前 RMS</td><td>{s["benchmark_RMS_before_percent"]}%</td></tr>',
        f'<tr><td>轴承检测补偿后 RMS</td><td>{s["benchmark_RMS_after_percent"]}%</td></tr>',
        '</tbody></table><p>上述真实测量来自论文报告，未获取可独立回放的实际波形。'
        '不能用合成可辨识性审计认定作者的测量结果、硬件精度或实际算法错误。</p></div>',
    ]
    return "".join(parts)
