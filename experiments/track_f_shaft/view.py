"""Offline, read-only view of the stress history, feasible sets and closed-loop trials."""

import json
from html import escape
from pathlib import Path

from experiments.track_f.report import _chart
from experiments.track_f_supplement.view import STYLE
from oeal.model_view import _node, _signal

from .control import MODES

SCOPE = ("论文第 6 节和表 3 的台架参数，OEAL 合成压力工况。精确参数、无噪声、"
         "无阻尼双惯量轴，直接施加转矩。未复现作者显式 MPC，未做硬件或科学验收。")
PROTOCOL = (
    "零初态、零队列。5 ms 控制，十个 0.5 ms 原生 RK4 子步。已发量下一拍生效，"
    "仅 legacy_d0 同拍施加。先查在途量，再查 u、v、v，后三步计分。"
    "目标和负载在每拍开始切换。旧估计先融合再用本拍电机速度更新。"
    "truth 读当前真状态与当前负载，后续负载按常值预测，无未来预知。"
    "guard 和 handover 只用三次电机转速和两次已施加量重建状态，过去两拍及未来四拍"
    "负载独立属于 ±0.2 pu，取自合成工况族的最大幅值。接管前还检查旧控制器的提议。"
    "有延迟时只执行在途量，窗口中尚未执行的动作均为计划。"
    "连续峰值按实际已施加序列解析复算。k 为零起始拍号。拒绝拍没有后状态。")
LABELS = ("旧控制器 · 一拍", "旧控制器 · 同拍", "仅匹配预测模型", "真状态 · 标称模型",
          "真状态 · 台架模型", "观测器和预测均匹配", "三次测速 · 中心预测",
          "三次测速 · 保守筛选", "保守接管旧控制器", "PI · 独立续跑")
STUDIES = {
    "native": ("原生轴系", "control.py", "输入在 k 保持，状态在 k+1 读取"),
    "decisions": ("控制决策", "control.py", "估计和命令在 k，next 为 k+1 预测，余量取全窗口"),
    "monitor": ("接管判断", "control.py", "在 k 检查旧指令是否还有保守可行的第二步"),
    "contrasts": ("单步归因", "cause.py", "已知 k 时刻条件，交换模型、估计和指令"),
    "feasibility": ("独立可行域", "bounds.py", "只检查 k 后的离散端点，按行对应对偶见证"),
    "windows": ("保守窗口", "reference.py", "第 j 段为 k+j−1 至 k+j，峰值覆盖整段"),
}


def project(result, descriptors):
    nodes = [_node("shaft", None, "双惯量轴", result["sources"][0], SCOPE, [], [])]
    signals = []
    for name, (label, source, epoch) in STUDIES.items():
        desc = descriptors[name]
        node = _node(name, "shaft", label, "experiments/track_f_shaft/"+source, epoch, [], [])
        nodes.append(node)
        for col, unit in zip(desc["columns"], desc["units"], strict=True):
            sid = name+"."+col
            signals.append(_signal(sid, name, col, unit, epoch)
                           | dict(stream=name, column=col, origin=desc["origin"]))
            node["signals"].append(sid)
    return dict(schema="oeal.track-f-shaft-view/1", doi=result["doi"],
                ledger_object_sha256=result["ledger_object_sha256"], modes=list(MODES),
                scientific_acceptance=result["scientific_acceptance"], nodes=nodes,
                signals=signals, edges=[])


def page(result, report, traces):
    metrics = report["metrics"]
    peaks = report["independent"]["continuous"]
    hand = traces["monitor"][-1]
    signed = []
    for r in traces["contrasts"][14:]:
        cells = [r[f"queued_{model}_{state}_pu"] for model in ("nominal", "stand")
                 for state in ("estimate", "truth")]
        detail = cells+[r["state_pu"], r["model_pu"], r["interaction_pu"]]
        values = "".join(f"<td>{v:+.6f}</td>" for v in detail)
        native = f'{r["native_shaft_pu"]:+.6f}' if r["completed"] else "未执行"
        signed.append(f'<tr><th>{int(r["tick"])}</th>{values}<td>{native}</td></tr>')
    runs = []
    data = []
    for i, (name, label) in enumerate(zip(MODES, LABELS, strict=True)):
        m, c = metrics[name], peaks[name]
        duration = "240" if m["complete"] else f'{m["ticks"]} 后停止'
        error = f'{m["load_mae_pu"]:.6f}' if m["complete"] else "—"
        flag = "bad" if c["violated_intervals"] else "good"
        runs.append(f'<tr><th>{i} · {label}</th><td>{duration}</td>'
                    f'<td>{m["peak_shaft_pu"]:.6f}</td><td class="{flag}">'
                    f'{c["peak_shaft_pu"]:.6f}</td><td>{m["shaft_violations"]}</td>'
                    f'<td>{c["violated_intervals"]}</td><td>{error}</td></tr>')
        data.append([[r["next_time_s"], r["shaft_pu"], r["w2_pu"], r["target_pu"]]
                     for r in traces["native"] if r["mode"] == i])
    viz = dict(rows=data, labels=LABELS,
               legacy=[[r["forecast_time_s"], r["queued_nominal_estimate_pu"]]
                       for r in traces["contrasts"] if r["completed"]],
               grid=[r for r in traces["feasibility"] if not r["mode"]])
    payload = json.dumps(viz, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    files = [f"data/{name}.csv" for name in STUDIES]+[
        "data/report.json", "data/witnesses.json", "result.json", "view.json",
        "provenance.json", "manifest.json", result["ledger"]]
    links = "".join(f'<a href="{path}">{Path(path).name if "ledger/" not in path else "ledger"}'
                    '</a>' for path in files)
    missing = "".join(f"<li>{escape(v)}</li>" for v in result["missing"])
    guard, switched = metrics["guard"], metrics["handover"]
    witness = report["independent"]["reachability"]["handover"]
    panel = Path(__file__).with_name("panel.js").read_text(encoding="utf-8")
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>双惯量轴 · 三拍越限的来源 | OEAL</title><style>{STYLE.read_text(encoding="utf-8")}
table{{border-collapse:collapse;width:100%;white-space:nowrap;font-variant-numeric:tabular-nums}}
td,th{{padding:5px 9px;text-align:right;border-bottom:1px solid var(--line)}}
th:first-child{{text-align:left}} .good{{color:#00645e}} .bad{{color:#a52749;font-weight:700}}
.scroll,.plot{{overflow:auto}} .mark td,.mark th{{text-align:center;min-width:38px}}
.ok{{background:#d2efe4;color:#00645e}}.no{{background:#fbefec;color:#8e3b33}}
caption{{text-align:left;font-weight:600;margin-bottom:8px}}
@media(max-width:600px){{td,th{{padding:5px}}}} </style>
<main><div class="bar">OEAL / TRACK F　·　WRÓBEL　·　10.3390/en18236113
<nav><a href="#cause">归因</a>　<a href="#grid">可行域</a>　<a href="#loop">闭环</a></nav></div>
<h1>轴矩连续三拍越限，哪一拍还能干预？</h1>
<p class="intro">{SCOPE} 所有拍号从 0 开始，轴矩限值为 ±0.6 pu。</p>
<div class="stats"><div><small>实轴模型首次穿越</small>
<b>{1000*peaks["legacy_d1"]["first_violation_s"]:.3f} ms</b></div>
<div><small>原轨迹解析峰值</small><b>{peaks["legacy_d1"]["peak_shaft_pu"]:.6f} pu</b></div>
<div><small>工程接管后解析峰值</small><b>{peaks["handover"]["peak_shaft_pu"]:.6f} pu</b></div></div>
<section class="panel" id="cause"><h2>01　旧估计与标称模型组合低估轴矩</h2>
<p>第 15 至 17 拍的原预测均通过。三拍中新发和在途指令都是 +0.5 pu，局部换拍差为零。
从零开始把同一串指令提前一拍施加，会让首次端点越限从第 15 拍移到第 14 拍。</p>
<div class="plot"><svg id="prefixPlot" viewBox="0 0 940 250" aria-label="前段轴矩"></svg></div>
<p><b class="good">旧控制器实轴模型</b>　<span style="color:var(--b)">原单步预测</span>　
<span style="color:var(--c)">工程接管</span>　虚线为上限，横轴取 k+1 时刻。</p>
<div class="scroll"><table><caption>在途量固定，预测 k+1 轴矩（pu）</caption>
<tr><th>k</th><th>A 旧估计</th><th>B 真状态</th><th>C 仅换模型</th><th>D 两者均换</th>
<th>B−A</th><th>C−A</th><th>D−B−C+A</th><th>原生端点</th></tr>{"".join(signed)}</table></div>
<small>A 和 B 用标称模型，C 和 D 用台架参数。第 15 拍只有两者均换才识别越限。
按标称映射拆分该拍 B−A，单独纠正轴矩估计的贡献是
{traces["contrasts"][15]["state_from_shaft_pu"]:+.6f} pu，其余三项合计为
{traces["contrasts"][15]["state_pu"]-traces["contrasts"][15]["state_from_shaft_pu"]:+.6f} pu。
第 17 拍真状态下 B 略高于 D，单项效应取决于另一项。原生端点与 D 的差为积分误差。
局部时序差单列。第 18 拍仅列拒绝时已知条件下的预测。</small></section>
<section class="panel" id="grid"><h2>02　检查五档指令的 25 种组合</h2>
<p>第 14 拍还有 12 对可行，但都不能以旧指令 +0.5 开头。第 15 拍该指令已在途，
从同一真状态预测到同一终点，固定在途量有 0 对可行，若允许立即改发则有 12 对可行。
第 16、17 拍即使立即施加 −1，下一端点仍越限。第 18 拍旧模型在第 2 个端点筛空，
台架真状态在第 1 个端点已筛空。比较相同终点可选择立即施加四拍方案。</p>
<div class="controls"><label>决策拍<select id="tick"></select></label>
<label>预状态、模型和执行时序<select id="basis"></select></label></div>
<div class="grid"><div class="scroll"><table class="mark" id="mask"></table></div>
<div><p id="maskInfo" aria-live="polite"></p><small>只考核未来端点，起点不在判定内。
连续幅值松弛仍限于 [−1,1]，时序和保持方式固定。上界为负说明该窗口内连续幅值也无解。
页面显示近似值，完整界值见 feasibility.csv。这里不判断任意未来策略的可行性。
</small></div></div></section>
<section class="panel" id="loop"><h2>03　相同负载与限值下的闭环复核</h2>
<p>只换预测器或只提供真状态均会停止。匹配观测器和预测器的支路用原合成整定。
真状态支路使用当前真实负载，只作诊断。PI 前 18 拍与原同步对照相同，之后单独续跑。</p>
<div class="controls"><label>查看原生端点<select id="which"></select></label>
<label>信号<select id="signal"><option value="1">轴矩与上下限</option>
<option value="2">负载转速与目标</option></select></label></div>
<div class="plot"><svg id="trialPlot" viewBox="0 0 940 240" aria-label="原生端点"></svg></div>
<p id="description" aria-live="polite"></p>
<div class="scroll"><table><caption>同一工况，峰值与误差单位均为 pu</caption>
<tr><th>控制支路</th><th>完成拍数</th><th>端点峰值</th><th>解析峰值</th>
<th>越限端点</th><th>越限区间</th><th>全程转速 MAE</th></tr>{"".join(runs)}</table></div>
<p>第 11、12 拍仍有 3、1 种后续指令可保住旧首令。第 {int(hand["tick"])} 拍，
考虑未知负载和拍内峰值后，旧指令的最佳保守余量为
{hand["best_same_u_pu"]:.6f} pu，改发 −1，下一拍才生效。其后持续使用保守预测。</p>
<p>为何早一拍接管？从第 13 拍原状态出发，依次施加在途 +0.5、旧首令 +0.5 和最大制动 −1，
80 ms 时轴矩在原零负载下为 {witness["original_load_forecast_pu"]:.6f} pu。
若三拍负载均为 +0.2，则为 {witness["box_load_forecast_pu"]:.6f} pu。
末步指令越大轴矩越高。这是负载不确定性下的反例，未作为实际执行记录。</p><p>
两个保守方案各检查 240 个窗口，每个窗口有 64 种负载顶点和四个保持区间。</p>
<p>从零启用筛选时，最坏顶点峰值 {guard["vertex_peak_pu"]:.6f}，保守上界
{guard["envelope_peak_pu"]:.6f}。筛掉 {guard["filtered_pairs"]} 对候选，所发指令与中心预测相同。
接管方案最坏顶点峰值 {switched["vertex_peak_pu"]:.6f}，上界
{switched["envelope_peak_pu"]:.6f}。界限仅对当时选定的计划成立。</p>
<details><summary>测速误差还剩多少余量？</summary>
<p>固定已记录的读数和所选计划，允许最近三次读数各有独立加性误差。
接管支路全部窗口的保守充分界约为 {switched["sensor_sufficient_pu"]["sensor_sufficient_pu"]:.3g} pu，
按 1450 rpm 折算为 {1450*switched["sensor_sufficient_pu"]["sensor_sufficient_pu"]:.4f} rpm。
若只使用这三次读数、不限制更早状态，存在负载和测速误差组合能在
{switched["sensor_contact_pu"]["sensor_contact_pu"]:.3g} pu 误差幅值下使一个计划端点恰好触限。
这些是给定窗口的数值界，不代表实测噪声、传感器要求或加噪后闭环性能。</p></details></section>
<section class="notes"><h2>证据边界</h2><p>{PROTOCOL}</p>
<p>未证明递归可行性。反演会放大测速误差，仍需传感器噪声、参数偏差、时间戳、
转矩执行器和硬件保护数据。论文结果还缺以下材料。</p><ul>{missing}</ul></section>
<div class="links">{links}</div><footer>原生后端 OEAL ·
<a href="{escape(result['sources'][0])}">论文来源</a> ·
<code>{result["ledger_object_sha256"]}</code></footer></main>
<script>const V={payload}, el=id=>document.getElementById(id);
{_chart()}
{panel}</script></html>"""
