"""Offline instrument panels from the exact recorded columns, with OEAL P6 plots."""

import json
from html import escape

from experiments.track_f.report import _chart
from experiments.track_f_supplement.view import STYLE
from oeal.model_view import _node, _signal

STREAMS = {
    "heat_native": ("六节点能量账", "每区间每节点。起止温度、区间平均温度、功率和热量。"),
    "heat_port": ("四状态热端口", "按 k 的原生状态单步更新，比较 k+1。"),
    "heat_edges": ("热流与方向", "每拍七条支路。热量由 source 流向 sink 为正，−1 代表环境。"),
    "heat_cut": ("冷组必要条件", "每个观测片段一行，时间指见证的左端。"),
    "oltem_controls": ("四组工程对照", "仅对照和反例，时刻 k 的四状态、两边界。"),
    "local": ("单步可行性", "各组独立。逐步从原参考状态重置。"),
    "floor": ("全段误差下界", "各组独立。起止时间标记支持下界的区间。"),
    "cut": ("互易约束反例", "每组首对冲突。时间为相邻差分左端。"),
    "shaft_seed": ("迁移轨迹", "决策前 k，拒绝时 issued_pu 仅占位。"),
    "shaft_reach": ("分层枚举", "每一层含固定前缀。时长为 holds × 5 ms。"),
    "shaft_native": ("机械轴原生回放", "施加与下发在 k，状态在 k+1，峰值覆盖整个保持区间。"),
    "shaft_sensing": ("测速余量", "回看至 k 的三次转速和两个已执行指令。真值仅用于事后比较。"),
    "shaft_encoder": ("计数相位", "共同相位左闭右开。每次按过去三段相邻计数差反演。"),
    "flux": ("电流矩形", "规定路径积分节点，角点各记左右导数。电压限幅前计算场功。"),
    "work": ("闭合功与电压", "每条完整矩形一行，连续包络与采样峰值分列。"),
}


def project(result, desc):
    nodes = [_node("root", None, result["title"], result["sources"][0], result["scope"], [], [])]
    signals = []
    for name, stream in desc.items():
        label, epoch = STREAMS[name]
        node = _node(name, "root", label, stream["origin"], epoch, [], [])
        nodes.append(node)
        for col, unit in zip(stream["columns"], stream["units"], strict=True):
            sid = name+"."+col
            node["signals"].append(sid)
            signals.append(_signal(sid, name, col, unit, epoch) | dict(
                stream=name, column=col, origin=stream["origin"]))
    return dict(schema="oeal.track-f-closure-view/1", doi=result["doi"], nodes=nodes,
                ledger_object_sha256=result["ledger_object_sha256"], edges=[], signals=signals,
                scientific_acceptance=result["scientific_acceptance"])


def findings(key, report):
    m = report["metrics"]
    if key == "thermal":
        return [["区间数", str(m["holds"])],
                ["节点残差峰值", f'{m["node_closure_j"]:.3g} J'],
                ["均温首拍降温", f'{1e3*m["uniform_hot_drop_k"]:.4f} mK']]
    if key == "sheng":
        if "input_intervals" in m:
            return [["观测区间", str(m["input_intervals"])],
                    ["最低温符号冲突", str(m["input_sign_failures"])],
                    ["单调混合下界¹", f'{1e3*m["input_peak_after_display_lower_k"]:.5g} mK']]
        return [["对照区间", str(m["control_intervals"])],
                ["构造组互易冲突", str(m["control_cut_conflicts"])], ["实测输入", "未启用"]]
    if key == "wrobel":
        b = m["branches"]
        return [["原生保持区间", str(m["native_holds"])],
                ["k14 立即动作", f'{b["k14_immediate"]["half_holds"]} 拍'],
                ["k14 指令在途", f'{b["k14_queued"]["half_holds"]} 拍']]
    return [["闭合路径", str(m["loops"])],
            ["互易图圆限幅通过", f'{m["feasible_reciprocal_loops"]} / 16'],
            ["共同圆通过转矩差", f'{m["paired_torque_gap_nm"]:.5f} N·m']]


def _stats(result):
    return '<div class="stats">'+''.join(
        f'<div><small>{escape(k)}</small><b>{escape(v)}</b></div>'
        for k, v in result["findings"])+'</div>'


def _page(title, nav, body):
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · OEAL</title><style>{STYLE.read_text(encoding="utf-8")}
table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}}
th,td{{padding:7px;text-align:right;white-space:nowrap;border-bottom:1px solid var(--line)}}
td:first-child,th:first-child{{text-align:left}} .plot,.scroll{{overflow:auto}}
small,li,code,a,td{{overflow-wrap:anywhere}}.legend{{display:flex;gap:16px;flex-wrap:wrap}}
.legend b{{border-left:4px solid;padding-left:7px}} .fields{{display:grid;gap:5px;
grid-template-columns:repeat(auto-fit,minmax(min(210px,100%),1fr))}}
.fields div{{background:#f2f6f4;padding:7px 11px}}.fields code{{display:block}}
nav a{{margin-left:14px}}h1,h2{{text-wrap:balance}}footer{{margin-top:24px}}
</style><main><div class="bar">OEAL　/　TRACK F　·　04　 <nav>{nav}</nav></div>
<h1>{escape(title)}</h1>{body}
<footer>组件级数值证据　·　原论文实验未复现　·　科学验收未评定　·　未开放闭环或硬件准入</footer>
</main></html>"""


def index(index):
    intro = {
        "display": "作者打印的两段各十行，分别重置。未读取完整 CSV。",
        "csv": "已核验完整 CSV。只用 4、60、62、74 四组做约束诊断，未拟合。",
        "none": "仅运行工程对照。未读取外部温度记录。",
    }[index["input"]["mode"]]
    cards = ""
    for row in index["by_doi"].values():
        cards += (f'<a class="lab" href="{row["html"]}"><small>{row["doi"]}</small>'
                  f'<h2>{escape(row["title"])}</h2><p>{escape(row["scope"])}</p>'
                  f'{_stats(row)}<b>查看工况、限制与逐行记录　→</b></a>')
    body = (f'<p class="intro">选取论文查看问题和模型，再展开原生信号。{intro}</p>'
            f'<section class="grid">{cards}</section><p class="stamp">'
            f'<small>可复算版本　{index["actual_head"]}</small></p>')
    if "10.3390/ai6080173" in index["by_doi"] and index["input"]["mode"] != "none":
        body += "<small>¹ 各片段下界的最大值，允许初态与边界移动，已扣除适用的显示余量。</small>"
    nav = ('<a href="index.json">逐篇索引</a><a href="provenance.json">来源</a>'
           '<a href="manifest.json">文件校验</a>')
    return _page("热平衡与控制约束", nav, body)


def _table(titles, rows):
    head = "".join(f"<th>{escape(k)}</th>" for k in titles)
    content = "".join("<tr>"+"".join(f"<td>{escape(str(x))}</td>" for x in r)+"</tr>"
                      for r in rows)
    return f'<div class="scroll"><table><tr>{head}</tr>{content}</table></div>'


def _details(key, report, rows):
    m = report["metrics"]
    if key == "thermal":
        probes = [x for x in rows["heat_native"] if x["case"] == 0 and x["node"] == 3]
        plot = [["储热", [[x["next_time_s"], x["storage_j"]] for x in probes]],
                ["按左端热流积分", [[x["next_time_s"], x["storage_j"]-x["left_defect_j"]]
                                    for x in probes]]]
        text = (f'<p>结温节点每 0.5 s 的储热变化与左端热流估算。全系统左端近似的最大单节点偏差为'
                f' {m["left_defect_j"]:.5g} J。区间积分的全网残差峰值为'
                f' {m["net_closure_j"]:.4g} J，四个内部节点合计为'
                f' {m["four_node_closure_j"]:.4g} J。</p>'
                '<p>均温热启动时，四状态和两边界之间没有温差。外部空气仍可经壳体和散热器吸热。'
                f'显式补回这个热库项后，单步最大误差为 {m["corrected_error_k"]:.3g} K。</p>')
        if "heat_cut" in rows:
            text += _table(["组", "候选区间", "左端 / s", "齿 / 轭热容比下界",
                            "等容量误差下界 / mK"],
                           [[int(x["profile"]), int(x["candidates"]),
                             x["time_s"] if x["candidates"] else "—",
                             f'{x["numerator_uk"]:.0f}/{x["denominator_uk"]:.0f}'
                             if x["candidates"] else "—", x["equal_linf_lower_uk"]/1000]
                            for x in rows["heat_cut"]])
            text += "<small>只查冷组净储热。没有候选区间时，零下界不保证可行。</small>"
        return text, plot, "J"
    if key == "sheng":
        pulse = [x for x in rows["oltem_controls"] if x["profile"] == 1]
        plot = [[label, [[x["time_s"], x[c]] for x in pulse]]
                for label, c in (("脉冲后的结温", "x2_c"), ("电路板", "x3_c"), ("边界", "b0_c"))]
        text = ("<p>原生参数下的显式脉冲。结温自权重为 −0.25，出现 2.5 K 下冲。"
                "这组转移能满足原更新，无法满足附加的非负自权重限制。</p>")
        text += _table(["组", "区间", "符号冲突", "热源不唯一行", "固定下最小最大误差 / K",
                        "允许扰动下界¹ / K", "MSE 下界 / K²", "取等"],
                       [[int(x["profile"]), int(x["intervals"]), int(x["sign_failures"]),
                         int(x["ambiguous_rows"]), f'{f["fixed_minimax_k"]:.6g}',
                         f'{f["after_display_lower_k"]:.6g}', f'{f["mse_lower_k2"]:.7g}',
                         "是" if f["mse_attained"] else "未证"]
                        for x, f in zip(rows["local"], rows["floor"], strict=True)])
        text += ("<small>0 为原生网络，1 为显式脉冲，2、3 为构造反例。热源歧义按四状态逐行计。"
                 "¹ 在单调混合限制下允许六通道含初态移动，扣除适用的显示余量。"
                 "固定列和 MSE 列保持初态与边界不变。取等仅指自由有向系数的 MSE 界。</small>")
        return text, plot, "°C"
    if key == "yan":
        ab = report["precision_gate"]["completions"]
        pair = [[x for x in rows["flux"] if x["case_id"] == c] for c in (11, 12)]
        plot = [[label, [[r["time_s"], r["required_v"]] for r in series]]
                for label, series in zip(("补全 A", "补全 B"), pair, strict=True)]
        plot.append(["圆形电压上限", [[r["time_s"], r["limit_v"]] for r in pair[0]]])
        text = ("<p>电机 1，800 rpm。边 0 终点取左导数，电流 (−6, 6) A，"
                "变化率 (−500, 0) A/s。七个参数各允许印数末位半单位。"
                "两条完整轨迹均有其他圆限幅超限点。圆上限不是六边形的必要条件。图中仅连结积分节点。</p>")
        text += _table(["补全", "需求区间 / V", "圆门槛母线 / V", "200 V 圆形判定"],
                       [[k, " – ".join(f"{v:.6f}" for v in rec["required_v"]),
                         " – ".join(f"{v:.6f}" for v in rec["critical_dc_v"]), rec["status"]]
                        for k, rec in ab.items()])
        if all("ideal_hexagon_local" in rec for rec in ab.values()):
            text += _table(["补全", "电角 / rad", "六边形需母线 / V", "印数盒上界 / V",
                            "200 V 理想瞬时判定"],
                           [[k, f'{h["theta_e_rad"]:.6f}', f'{h["required_dc_v"]:.6f}',
                             f'{h["max_required_dc_v_over_print_box"]:.6f}',
                             "通过" if h["feasible"] else "拒绝"]
                            for k, rec in ab.items() for h in [rec["ideal_hexagon_local"]]])
            text += ("<p>允许共模平移时，理想平均两电平逆变器的未限幅相电压跨度 "
                     "max(abc)−min(abc) 不大于母线电压即瞬时可行；不代表实际闭环跟踪。</p>")
        a, b = m["naive_abs_field_work_j"]
        text += (f'<p>两台电机朴素延拓的闭合场功模值分别为 {a:.6g}、{b:.6g} J。'
                 f'互易图闭合残差峰值为 {m["reciprocal_work_residual_j"]:.3g} J。</p>')
        return text, plot, "V"
    branch = [x for x in rows["shaft_native"] if x["start_tick"] == 14 and x["mode"] == 1]
    plot = [[label, [[r["next_time_s"], r[col]] for r in branch]]
            for label, col in (("轴矩", "shaft_pu"), ("余振半径", "coast_radius_pu"))]
    plot.append(["半限值", [[x["next_time_s"], .3] for x in branch]])
    layer = next(x for x in rows["shaft_reach"]
                 if (x["start_tick"], x["mode"], x["holds"]) == (14, 1, 3))
    text = (f'<p>k14 在途分支，三拍内有 {layer["sampled"]:.0f} 条序列满足端点限制，'
            f'{layer["safe"]:.0f} 条全程满足。首条漏检序列峰值 {layer["hidden_peak_pu"]:.6f} pu。'
            '若保留原本还要下发的第二个 +0.5 pu，第二拍必然越限。</p>')
    text += _table(["分支", "保持拍数", "融合估计误差 / pu", "三点反演误差 / pu",
                    "单读数充分界 / pu", "重选同序列"],
                   [[f'k{int(x["start_tick"])} · '+("仅在途" if x["mode"] == 1 else "保留原指令"),
                     int(x["holds"]), f'{x["legacy_r_pu"]:.6g}', f'{x["causal_r_pu"]:.6g}',
                     f'{x["noise_bound_pu"]:.6g}', "是" if x["same_word"] else "否"]
                    for x in rows["shaft_sensing"]])
    text += ("<small>误差为旋转坐标半径。读数界保证所列固定序列的安全余量。"
             "OEAL 轴矩限值 0.6 pu，附加余振目标 0.3 pu。只检查零负载段。</small>")
    enc = m["encoder"]
    text += ("<h3>换用区间计数测速</h3>"
             f'<p>将平均转速当端点，最大反演误差为 {enc["max_naive_r_pu"]:.5g} pu。'
             f'改用平均量测方程后，无量化时为 {enc["max_mean_r_pu"]:.4g} pu。'
             f'按每转 36,000 计数加入量化后为 {enc["max_encoder_r_pu"]:.4g} pu。</p>')
    text += _table(["分支", "八拍内选中", "真值满足限制", "真值达到半限"],
                   [[k, *[f"{x[c]:.6f}" for c in ("selected_width", "safe_width", "half_width")]]
                    for k, x in enc["branches"].items()])
    text += ("<small>各列为所覆盖的计数相位长度，单位区间全长为 1，未假设相位分布。"
             "无解只针对估计状态和本轮限定范围。只在选中序列后检验真值。</small>")
    return text, plot, "pu"


def _script(data):
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    return ("<script>const panel="+payload.replace("<", r"\u003c")+";\n"+_chart()+"""
const el=id=>document.getElementById(id), colors=['#006f69','#ac4c0b','#5754ae'];
chart('plot',panel.plot.map(([name,data])=>({name,data})),'时间 / s',panel.unit);
const sel=el('stream'),at=el('pos'),grid=el('fields');
function draw(){
 const {data,desc}=panel.tables[sel.value],i=Number(at.value);
 el('row').textContent=(i+1)+' / '+data.length;
 el('clock').textContent=desc.sample_semantics;
 el('csv').href='../'+desc.origin;
 grid.replaceChildren(...desc.columns.map((col,j)=>{
   const box=document.createElement('div'),key=document.createElement('code');
   key.textContent=col;
   box.append(key,String(data[i][j])+' '+(desc.units[j]=='1'?'':desc.units[j]));
   return box;
 }));
}
function pick(){at.max=panel.tables[sel.value].data.length-1;at.value=0;draw()}
sel.onchange=pick; at.oninput=draw; pick();
</script>""")


def page(result, report, desc, rows):
    body, plot, unit = _details(result["key"], report, rows)
    legend = "".join(f'<b style="border-color:var(--{c})">{escape(name)}</b>'
                     for c, (name, _) in zip("abc", plot, strict=False))
    nav = ('<a href="../index.html">全部实验</a><a href="#signals">逐行核查</a>'
           '<a href="result.json">结果</a><a href="view.json">端口</a>')
    table, options = {}, ""
    for k, d in desc.items():
        table[k] = {"data": [list(row.values()) for row in rows[k]], "desc": d}
        options += f'<option value="{k}">{escape(STREAMS[k][0])} · {k}</option>'
    limits = "".join(f"<li>{escape(v)}</li>" for v in report["limitations"])
    links = "".join(f'<a href="../{escape(d["origin"])}">{k}.csv</a>' for k, d in desc.items())
    needed = "".join(f"<li>{escape(x)}</li>" for x in result["missing"])
    observed = result["observation_source"] or {}
    source = ""
    if observed.get("notice"):
        which = ("作者笔记本的两段打印值，未核对完整 CSV。"
                 if observed["mode"] == "display" else "已核对完整 CSV，采用独立分组。")
        if not observed["temperature_anchors"]["matches_display"]:
            which += "注意，首尾片段按打印精度的温度摘要不匹配。"
        source = f'<p>{which}</p><small>{escape(observed["notice"])}</small>'
    blocks = f"""
<p class="intro">{escape(result["scope"])}</p>{_stats(result)}
<section class="panel"><h2>01　原文与实现</h2>
<a href="{escape(result["sources"][0])}">{result["doi"]}</a>
<p>{escape(result["published"])}</p><p>{escape(result["executable"])}</p>{source}</section>
<section class="panel"><h2>02　数值结果与反例</h2><div class="legend">{legend}</div>
<div class="plot"><svg id="plot" role="img" aria-label="工况曲线" viewBox="0 0 900 265"></svg></div>
{body}<details><summary>时间、参数与约束</summary><p>{escape(report["protocol"])}</p>
<pre>{escape(json.dumps(report["parameters"], indent=2, ensure_ascii=False))}</pre>
</details></section><section class="panel" id="signals"><h2>03　逐行核查</h2>
<div class="controls"><label>选择信号表<select id="stream">{options}</select></label>
<output id="row"></output><a id="csv">查看完整 CSV</a></div>
<p id="clock"></p><input type="range" aria-label="记录序号" id="pos" min="0" step="1">
<div class="fields" id="fields"></div><div class="links">{links}</div>
<p class="stamp"><a href="../{result["report"]}">参数与指标</a>
<a href="../{result["ledger"]}">证据账本</a><code>{result["ledger_object_sha256"]}</code></p>
</section><h2>适用范围</h2><ul class="notes">{limits}</ul>
<p><b>下一项可检验条件</b>　{escape(result["next_gate"])}</p>
<details><summary>复现原始实验尚需的记录</summary><ul>{needed}</ul></details>"""
    return _page(result["title"], nav, blocks+_script(dict(plot=plot, tables=table, unit=unit)))
