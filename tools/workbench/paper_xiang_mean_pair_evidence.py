"""Exact private Xiang Fig10/11 aggregate projection; no replay or source decode."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT=Path(__file__).resolve().parents[2]
DOI="10.3390/electronics15122722"
ROW_SHA="bdbe98952fdba2705a4acc71e680f21780ee365d63b2f612c5672611911d4dcc"
MANIFEST_SHA="0bd2db608b248b80554ce20d72707822be01457fb3d4d0b6f841178b295723d3"
HISTORICAL_SHA="8e1d74346a3ed5e22db251fd5f6b0c8094c3f8035599772c42775c712e7df938"
RESULT_SHA="c3709f53e7bb144058841473f3711d7ba8754dbcbb4885ede31a4e06232c490e"
RESULT_BYTES=8864
PDF_SHA="8ec57927f34a4438a2e17e6e24d6bc0b8de6c93401beae561e48d45f96099833"
PDF_BYTES=4649223
CODE_SHA="84e36fc8fa04a2cffe23c423472f8bf16f3e50a77f916ad581a15e065a93d8d0"
CODE="benchmarks/xiang_mean_pair_scope.py"
PINS={
    "benchmarks/xiang_vector_source_measurement.py": (
        "1c91f77571329fcc4e002cc1e4c52a911bd396ec2a8713ca26707c045bf006e4"
    ),
    "benchmarks/xiang_dft.py":"8c73bd3bc53eb24908d549df70639a4c9a391d7b8cc685fc5f02c6ee6caf1353",
    "src/oeal/models/pmsm.py":"494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py":"093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
}


def _aggregate(r):
    require(
        r["doi"]==DOI and r["source_pdf_sha256"]==PDF_SHA
        and r["source_license"]=="CC BY 4.0" and r["runner_sha256"]==CODE_SHA
        and r["dependencies"]==PINS and r["source_angle_usage_unknown"] is True
        and all(r[k] is False for k in ("raw_waveform_available","original_numerical_acceptance",
                                       "hardware_acceptance")),
        "Xiang reviewed source or scope differs",
    )
    display=r["display"]
    require(
        [x["series"] for x in display]==["observer_error_rad"]*2+["R_ohm"]*2+["L_mH"]*2
        and all(x["coverage"]>.9999999 for x in display)
        and [x["guards"]["0.5"]["printed_overlap"] for x in display]
        == [None,None,True,True,False,False]
        and [x["guards"]["1.0"]["printed_overlap"] for x in display]
        == [None,None,True,True,True,True],
        "Xiang display guard ambiguity differs",
    )
    cases=r["conditional_cross_axis"]
    pair=r["printed_mean_pair"]
    require(
        r["native_single_intervals"]==10 and r["native_substeps"]==160
        and [(x["theta_rad"],x["beta_d"],x["gamma_q"]) for x in cases]
        == [(t,b,g) for t in (0.,.3) for b,g in ((1,0),(1,1),(0,0),(-1,0),(0,1))]
        and all(x["native_endpoint_error_A"]<1e-8 for x in cases)
        and 0<pair["equivalent_timing_interval_us"][0]<pair["equivalent_timing_interval_us"][1]<100
        and pair["cycles"]==20.,
        "Xiang equivalent mean pair or conditional cases differ",
    )
    return dict(display=display,pair=pair,cases=cases,
                max_error=max(x["native_endpoint_error_A"] for x in cases),
                pm_voltage=r["conditional_PM_q_voltage_V"])


def load_xiang_mean_pair_projection(path,result_sha,pdf,historical,raw,row):
    require(
        type(historical) is dict and document_hash(historical)==HISTORICAL_SHA
        and type(raw) is dict and document_hash(raw)==MANIFEST_SHA
        and type(row) is dict and document_hash(row)==ROW_SHA,
        "canonical Xiang fixed24 identities differ",
    )
    require(result_sha==RESULT_SHA,"reviewed Xiang mean-pair aggregate required")
    p=Path(path).absolute()
    data=_file(p.parent,p.name).read_bytes()
    require(len(data)==RESULT_BYTES and _digest(data)==RESULT_SHA,"Xiang aggregate differs")
    r=json.loads(data)
    require(
        (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==data,
        "Xiang canonical aggregate differs",
    )
    src=Path(pdf).absolute()
    require(
        src.resolve()==src and src.is_file() and src.stat().st_size==PDF_BYTES
        and _digest(src.read_bytes())==PDF_SHA,
        "Xiang exact private PDF required",
    )
    for name,d in (PINS | {CODE:CODE_SHA}).items():
        require(_digest(_file(ROOT,name).read_bytes())==d,"Xiang reviewed code differs")
    return _aggregate(r)


def render_local_xiang_mean_pair(p):
    pair=p["pair"]
    parts=[
        '<section class="local-paper-evidence" data-local-evidence="xiang-mean-pair">',
        "<h4>Xiang · Fig10/11仿真显示均值与条件交轴辨识</h4>",
        "<p>正式版CC BY 4.0，p13。1000rpm、5V/200Hz、10kHz、1000点FIFO，"
        "0.1s首个辨识窗口（20周期）。源1.5–2s编码器和3.5–4s无感稳态平均；"
        "两段显示的观测角误差均约0.279rad，不是编码器阶段实际Park角。"
        "显示路径时间积分不是作者原始样本均值；1pt线宽，±0.5/1pt几何假设，不是统计置信区间。</p>",
        f"<p>PDF <code>{PDF_SHA}</code><br>聚合 <code>{RESULT_SHA}</code><br>"
        f"运行器 <code>{CODE_SHA}</code></p>",
        "<table><thead><tr><th>显示量</th><th>时段s</th><th>显示时间均值</th>"
        "<th>印刷均值</th><th>±0.5pt重叠</th><th>±1pt重叠</th></tr></thead><tbody>",
    ]
    for x in p["display"]:
        printed="未提供" if x["printed_mean"] is None else f"{x['printed_mean']:.3f}"
        label={"observer_error_rad":"角误差 rad","R_ohm":"R Ω","L_mH":"L mH"}[x["series"]]
        a,b=x["time_s"]
        vals=[]
        for g in ("0.5","1.0"):
            v=x["guards"][g]["printed_overlap"]
            vals.append("未提供" if v is None else ("是" if v else "否"))
        parts.append(
            f"<tr><td>{label}</td><td>{a:g}–{b:g}</td><td>{x['visible_mean']:.6f}</td>"
            f"<td>{printed}</td><td>{vals[0]}</td><td>{vals[1]}</td></tr>"
        )
    lo,hi=pair["equivalent_timing_interval_us"]
    parts.append(
        "</tbody></table><p>L两段窄守界不重叠，宽守界均重叠，不裁定作者错误。"
        "将印刷R/L均值仅作等效复量构造，不是原始或平均DFT相量；"
        f"等效模比{pair['gain_ratio']:.7f}，相位差{pair['phase_rad']:.7f}rad，"
        f"打印末位区间的等效时间{lo:.3f}–{hi:.3f}µs，"
        "与100µs采样周期不同。不估计实际延迟，不推定原因。</p>"
        "<p>常值角0/0.3rad，等感SPMSM，准确PM抵消，d/q交叉项"
        "系数β/γ为条件选择。Eq9/10共同比例仅在非零且相位不变时抵消；"
        f"印刷1.2Wb对应条件q反电势{p['pm_voltage']:.3f}V，母线可行性未知。</p>"
        "<table><thead><tr><th>角rad</th><th>β/γ</th><th>推算R Ω</th>"
        "<th>推算L mH</th><th>q幅值A</th></tr></thead><tbody>"
    )
    for x in p["cases"]:
        parts.append(
            f"<tr><td>{x['theta_rad']:g}</td><td>{x['beta_d']}/{x['gamma_q']}</td>"
            f"<td>{x['inferred_R_ohm']:.6f}</td><td>{x['inferred_L_mH']:.6f}</td>"
            f"<td>{x['q_amplitude_A']:.6f}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>10个新的连续正弦100µs原生单区间/160 RK4子步，"
        f"独立解析相量端点差≤{p['max_error']:.3e}A。"
        "省略或错号交轴补偿改变辨识，即使常值角不变。"
        "无时变角、实际PWM、FFNN权重或无感闭环复现；"
        "非原论文数值或硬件验收，保持历史四门槛。</p></section>"
    )
    return "".join(parts)
