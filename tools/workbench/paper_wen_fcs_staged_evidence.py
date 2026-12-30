"""Private numeric projection of existing Wen staged conditional FCS/RLS replay."""

import hashlib
import json
import math
from pathlib import Path

from benchmarks import wen_fcs_staged as w
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI=w.DOI
ENTRY="benchmarks/frontier_wen_rls.py"
ENTRY_SHA="c86b6ca675e336d2c1b120f535d44351b3f6585232c5f72a81fe25da67c6e862"
NATIVE_ENTRY="benchmarks/wen_fcs_staged.py"
CODE_SHA="c237abb728b354724e3a80abce4b2a2c8e887746ae545591644882fea066bdf9"
RESULT_SHA="f5e319438f353ac0ec8a7d43af142f3eb9ad58ea1aca085184639786d874c1aa"
ROOT=Path(w.__file__).resolve().parents[1]


def _json(raw):
    def unique(items):
        d={}
        for key,v in items:
            require(key not in d,"duplicate Wen staged aggregate key")
            d[key]=v
        return d
    r=json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)
                                +"\n").encode()==raw,"noncanonical Wen staged aggregate")
    return r


def _source_pin(pdf_path):
    p=Path(pdf_path).absolute()
    require(p.resolve()==p and p.is_file() and p.stat().st_size==w.SOURCE_BYTES,
            "wrong exact Wen staged PDF path/size")
    h=hashlib.sha256()
    count=0
    with p.open("rb") as f:
        while count<w.SOURCE_BYTES:
            chunk=f.read(min(1024*1024,w.SOURCE_BYTES-count))
            require(bool(chunk),"truncated Wen staged PDF")
            if not count:
                require(chunk.startswith(b"%PDF-"),"wrong exact Wen staged PDF identity")
            h.update(chunk)
            count+=len(chunk)
        require(not f.read(1),"oversized Wen staged PDF")
    require(count==w.SOURCE_BYTES and h.hexdigest()==w.SOURCE_SHA,
            "wrong exact Wen staged PDF identity")


def load_wen_fcs_staged_projection(result_path,result_sha,pdf_path,catalog_row):
    require(result_sha==RESULT_SHA,"reviewed Wen staged result identity required")
    require(type(catalog_row) is dict and catalog_row.get("doi")==DOI
            and catalog_row.get("input_policy")=="bundled"
            and catalog_row.get("source_status")=="source_equations_transcription"
            and catalog_row.get("intake_cohort")=="frontier_dec30",
            "Wen staged canonical catalog identity differs")
    e=catalog_row.get("entrypoint")
    require(type(e) is dict and e.get("path")==ENTRY
            and e.get("module")=="benchmarks.frontier_wen_rls"
            and e.get("sha256")==ENTRY_SHA,"Wen staged canonical entrypoint differs")
    require(_digest(_file(ROOT,NATIVE_ENTRY).read_bytes())==CODE_SHA
            and w.CORE[ENTRY]==ENTRY_SHA,"Wen staged code identity differs")
    for name,digest in w.CORE.items():
        require(_digest(_file(ROOT,name).read_bytes())==digest,
                "Wen staged native core identity differs")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(_digest(raw)==RESULT_SHA,"Wen staged aggregate identity differs")
    _source_pin(pdf_path)
    r=_json(raw)
    require(r["doi"]==DOI and r["source_sha256"]==w.SOURCE_SHA
            and r["source_url"]==w.SOURCE_URL and r["source_bytes"]==w.SOURCE_BYTES
            and r["source_kind"]=="publisher VOR" and r["source_license"]=="CC BY 4.0"
            and r["code_sha256"]==CODE_SHA and r["core_sha256"]==w.CORE
            and r["native_closed_loop_conditional"] is True
            and r["original_reproduction"] is False and r["actual_raw_data"] is False
            and r["author_R_Vbus_deadtime_known"] is False
            and r["scientific_acceptance"] is False and r["hardware_acceptance"] is False,
            "Wen staged source/scope differs")
    require(r["cycle_s"]==w.TS and r["mechanical_rpm"]==200.
            and r["reference_dq_A"]==list(w.REF)
            and r["source_switches_s"]==[1.,1.2] and r["display_horizon_s"]==[.8,1.4]
            and r["stage_tick_windows"]==[list(x) for x in w.STAGES]
            and r["model_initial_H"]=={k:list(v) for k,v in w.MODELS.items()}
            and r["source_plant_H"]==[w.LD,w.LQ] and r["source_P0"]==1e4
            and r["source_lambda"]==w.LAMBDA and r["source_PI_kp"]==1.
            and r["source_PI_ki_per_s"]==1000. and r["source_conflicts"]==w.source_conflicts(),
            "Wen staged source condition differs")
    cases=r["cases"]
    require([(q["model"],q["branch"],q["conditional_resistance_ohm"],q["conditional_bus_V"])
             for q in cases]==list(w.CASES)
            and r["total_holds"]==160002==sum(q["holds"] for q in cases)
            and r["total_RLS_updates"]==32002==sum(q["rls_updates"] for q in cases),
            "Wen staged case inventory differs")
    for q in cases:
        require(0<=q["clipped_updates"]<=q["rls_updates"]
                and q["max_native_exact_A"]<1e-8 and q["max_cost_error_A2"]<1e-8
                and q["max_independent_regret_A2"]<1e-8 and q["max_rls_reference_H"]<1e-8,
                "Wen staged independent witness differs")
        if q["failure"]:
            require(q["failure"]==dict(tick=10001,reason="nonpositive/nonfinite active inductance")
                    and q["holds"]==10001 and q["rls_updates"]==1,
                    "Wen staged failure receipt differs")
        else:
            require(q["holds"]==14000 and q["rls_updates"]==
                    (0 if q["branch"]=="fixed" else 4000),"Wen staged completed counts differ")
        require(len(q["stage_metrics"])==3,"Wen staged stage inventory differs")
        for (lo,hi),stage in zip(w.STAGES,q["stage_metrics"],strict=True):
            if q["holds"]<=lo:
                require(stage is None,"unexpected metrics after guard")
            else:
                require(type(stage) is dict and stage["samples"]==min(hi,q["holds"])-lo,
                        "Wen staged stage support differs")
                for name in ("prediction_rms_A","prediction_peak_A","tracking_rms_A",
                             "estimate_mean_mH","estimate_end_mH","active_model_end_mH"):
                    require(len(stage[name])==2 and all(math.isfinite(x) for x in stage[name]),
                            "Wen staged finite paired metric differs")
                require(all(0<=a<=b for a,b in zip(stage["prediction_rms_A"],
                            stage["prediction_peak_A"],strict=True))
                        and all(x>=0 for x in stage["tracking_rms_A"])
                        and all(x>0 for x in stage["active_model_end_mH"]),
                        "Wen staged metric domain differs")
    failed=[(q["model"],q["branch"]) for q in cases if q["failure"]]
    require(failed==[("fig6","literal_pi_diagonal"),("fig6","opposed_update_sign")],
            "Wen staged rejected branch inventory differs")
    index={(q["model"],q["branch"],q["conditional_resistance_ohm"],q["conditional_bus_V"]):q
           for q in cases}
    adverse=index["fig7","literal_pi_diagonal",.3,300.]
    limited=index["fig6","direct_increment",.3,150.]
    rebased=index["fig6","rebased_increment",.3,300.]
    require(adverse["clipped_updates"]==4000
            and adverse["stage_metrics"][2]["prediction_rms_A"][1]>
                adverse["stage_metrics"][0]["prediction_rms_A"][1]
            and limited["stage_metrics"][2]["prediction_rms_A"][1]<
                limited["stage_metrics"][0]["prediction_rms_A"][1]
            and limited["stage_metrics"][2]["tracking_rms_A"][1]>
                limited["stage_metrics"][0]["tracking_rms_A"][1]
            and rebased["stage_metrics"][2]["prediction_rms_A"][1]>
                rebased["stage_metrics"][1]["prediction_rms_A"][1],
            "Wen staged adverse witness differs")
    return dict(report=r,result_sha=RESULT_SHA,code_sha=CODE_SHA,pdf_sha=w.SOURCE_SHA,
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


def render_local_wen_fcs_staged(projection):
    r=projection["report"]
    c=r["source_conflicts"]
    cases=r["cases"]
    max_native=max(q["max_native_exact_A"] for q in cases)
    max_cost=max(q["max_cost_error_A2"] for q in cases)
    max_regret=max(q["max_independent_regret_A2"] for q in cases)
    max_rls=max(q["max_rls_reference_H"] for q in cases)
    metrics=[]
    for q in cases:
        for name,stage in zip(("0.8001–1.0","1.1001–1.2","1.3001–1.4"),
                              q["stage_metrics"],strict=True):
            key=(q["model"],q["branch"],q["conditional_resistance_ohm"],q["conditional_bus_V"],
                 name)
            metrics.append((*key,stage["samples"],_pair(stage["prediction_rms_A"]),
                            _pair(stage["tracking_rms_A"]),_pair(stage["estimate_mean_mH"]),
                            _pair(stage["active_model_end_mH"])) if stage else
                           (*key,0,"拒绝后缺失","拒绝后缺失","拒绝后缺失","拒绝后缺失"))
    out=['<div class="panel" data-local-evidence="selected-artifact-binding">',
         "<h4>Wen 2026 Fig6/7：分阶段 FCS-MPCC 在线 RLS 闭环条件实验（现有论文）</h4>",
         f"<dl><dt>DOI</dt><dd>{_h(DOI)}</dd>",
         f"<dt>原始期刊 PDF SHA-256</dt><dd><code>{_h(projection['pdf_sha'])}</code></dd>",
         f"<dt>审核结果 SHA-256</dt><dd><code>{_h(projection['result_sha'])}</code></dd>",
         f"<dt>原生实验代码 SHA-256</dt><dd><code>{_h(projection['code_sha'])}</code></dd>",
         f"<dt>既有目录代码 SHA-256</dt><dd><code>{_h(projection['canonical_code_sha'])}</code>"
         "</dd></dl>",
         "<p>公共期刊正式版本 21 页，CC BY 4.0；五个既有核心文件哈希固定。旧 Eq11 "
         "离线 RLS 和 Fig10–16 显示审核各自保留；新增的是有实际开关向量队列的条件原生"
         "闭环，不是另一个 DOI，也不是原作者完整复现。</p>",
         "<h5>源条件、端口及待核实模型</h5>",
         "<p>200 rpm 机械，5 极对，id/iq 参考 −5/+10 A，100 µs，真实表值 Ld/Lq "
         "21.6/39.7 mH、0.92 Wb，0–1 s 固定、1–1.2 s RLS、1.2 s 后 PI/RLS。"
         "P0=10000 I，λ=.995，Kp=1，Ki=1000 s−1。R、母线和死区未知；"
         "条件 R=.3/.6 Ω，母线 300/150 V，理想零死区，机械速度固定，非原作者实测参数。"
         "k+1 以已持有向量预测，k+2 以待发送向量和新角度选代价最小者。"
         "两行 RLS 每周期遗忘一次、PI 旧状态积分、名义 ±50% 投影都是声明的实现条件。</p>",
         "<p>直接总量目标 e = X(ΔL−θ) 与再基准 e+Xθ 分开；无 PI 时直接目标"
         "可能给出半失配平衡，而非原作者代码已解明。Eq18 字面预报误差对角与 Eq11 "
         "实际电流增量分开，另保留 ID 角时标滞后和相反参数更新方向。</p>",
         _table(["源图条件","模型−真实 mH","图/正文近似最终 d/q mH",
                 "另一条件解释"],
                [("Fig6",_pair(c["fig6"]["model_minus_plant_mH"]),
                  _pair(c["fig6"]["source_final_dq_mH_approx"]),
                  "中段正文 d≈+5 mH，显示 d≈−5 mH"),
                 ("Fig7",_pair(c["fig7"]["model_minus_plant_mH"]),
                  _pair(c["fig7"]["source_final_literal_dq_mH_approx"]),
                  "标签互换假设 "+_pair(
                      c["fig7"]["source_final_if_display_labels_swapped_mH_approx"]))]),
         "<p>Fig7 声明模型−真实是 +10.8/−19.85 mH；正文和图例为 d≈−20/q≈+10 mH。"
         "交换标签仅为候选解释，未断言作者写错。源式特征多项式根 0/.9 与文述 0.9048"
         "（exp(−.1)）不同；条件一阶前向 Euler Nyquist 增益 .05263 与文述 &lt;0.001 "
         "不可直接核对，噪声端口未绑定。无作者稳定性或噪声结论。</p>",
         "<h5>原生计算及独立参考</h5>",
         "<p>12 个条件，160002 个保持、320004 个 RK4 子步、32002 个 RLS 更新。"
         f"最大原生/矩阵指数差 {_h(f'{max_native:.7g}')} A，独立候选代价差 "
         f"{_h(f'{max_cost:.7g}')} A²、选择 regret {_h(f'{max_regret:.7g}')} A²，"
         f"信息形式 RLS 更新差 {_h(f'{max_rls:.7g}')} H。条件数值参考不是硬件证据。</p>",
         _table(["图","分支","条件 R Ω","条件 Vbus V","保持数","更新数","裁剪数",
                 "故障停止 tick"],
                [(q["model"],q["branch"],q["conditional_resistance_ohm"],
                  q["conditional_bus_V"],q["holds"],q["rls_updates"],q["clipped_updates"],
                  q["failure"]["tick"] if q["failure"] else "未触发") for q in cases]),
         "<p>Fig6 字面 Eq18 对角和相反更新方向均在 tick10001 命中非正电感保护，"
         "缺失后续窗口。Fig7 字面对角 4000/4000 次裁剪且 q 预测 RMS 变差，"
         "不是原作者不稳定的证明。</p>",
         "<h5>全部保留原生阶段数值</h5>",
         "<p>窗口是源图阶段后半段，端点 t=(k+1)Ts. 估计为更新后均值，最后保持模型为"
         "更新前使用的值。预测误差与实际跟踪误差为不同端口，不与源图峰值或硬件 THD 混用。</p>",
         _table(["图","分支","条件 R Ω","条件 Vbus V","端点窗口 s","样本数",
                 "预测 RMS d/q A","跟踪 RMS d/q A","平均估计 d/q mH",
                 "最后保持模型 d/q mH"],metrics),
         "<p>300 V/.3 Ω 条件 Fig6 直接目标中段 −5.431/+9.796 mH，后段 "
         "−7.644/+19.462 mH；再基准中段已接近实际失配，PI 后 q 预测误差反而增加。"
         "150 V 条件 q 预测 RMS .0162→.0015 A，跟踪 RMS 3.1081→3.24 A，"
         "预测精度改善并不等于跟踪改善。源 Fig6/7 图中近似峰值及估计量只用于方向"
         "与条件比较，R/母线/死区及原始数据未知，未确认原作者数值。原数据 0 行，"
         "无原始硬件/科学验收。</p></div>"]
    return "".join(out)
