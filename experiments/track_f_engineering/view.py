"""Read-only projection of the actual recorded ports, using OEAL model view and P6."""

import json
from collections import defaultdict
from html import escape
from pathlib import Path

from experiments.track_f_supplement.view import STYLE
from oeal.model_view import _node, _param, _signal

LABEL = {"wrobel": "Wróbel · 同轴 PI 与观测器 MPC", "yan": "Yan · 电流与电压可行域",
         "thermal": "Kirchgässner · TNN 热参数留出", "sheng": "Sheng · OLTEM 热参数留出"}
HEAT = ("同一合成六节点网络，定标后冻结。测量初温与目标盲启均观察两个边界。"
        "TNN 与 OLTEM 共享热平衡，缺少作者权重，不能排名。")
INPUTS = {
    "wrobel": "§6、表 3 的台架时间常数、惯量和额定转速。控制律与激励为 OEAL 合成配置。",
    "yan": "表 1 的额定量、直流电压和电阻，§4 的辨识 Ld 与拟合系数。标称 Lq、磁链仅列作对照。",
    "thermal": "式 (8)–(9) 的温度端口。无作者网络参数。六节点合成端口不对应原电机传感器。",
    "sheng": "式 (4) 的热平衡端口。无作者损耗、热容、热导输出头。功率由合成工况直接给定。",
}
SCOPE = {
    "wrobel": "同一柔性轴、限幅和延迟。控制周期 5 ms，先用名义轴，再将冻结控制器迁移到"
              "论文台架参数模型。保留端点越限与无解。原文显式 MPC 与台架结果仍未复现。",
    "yan": "两台电机的论文静态拟合与工程运行点。仅在共同可行时比较同电流转矩。"
           "不含动态磁链雅可比、逆变器损耗或实测转矩。",
    "thermal": HEAT, "sheng": HEAT,
}
BENCH = "benchmarks/track_f_synthetic.py:"
LOCAL = "experiments/track_f_engineering/"


def _blocks(name, op, config):
    # Each block owns its actual CSV columns. Edges are representative directed ports.
    source = LOCAL + name + ".py"
    if name == "drive":
        p = config["parameters"]
        blocks = [
            ("pi", "PI 速度环", source + ":_trial", "e = r − ω₁[k]，请求 Kp·e + I[k]",
             [_param("Kp", p["pi_kp"], "1"), _param("Ki", p["pi_ki_per_s"], "1/s")]),
            ("integral", "条件积分", source + ":_trial",
             "请求越限且与误差同向时保持。否则 I[k+1] = I[k] + h·Ki·e。", []),
            ("observer", "三路观测器", source + ":_trial",
             "按旧代价倒数融合。新残差用 ω₁[k]，更新使用实际施加转矩。", []),
            ("mpc", "预测与筛选", BENCH+"select_move",
             "先预测已入队量，再选 (u,v,v)。检查速度及轴矩，零可行对时停止。", []),
            ("queue", "量化与保持", source + ":_trial",
             "PI 最近邻量化，MPC 同五级。施加 u[k−d]，初始队列为 0。", []),
            ("plant", "两份相同轴系", source+":_trial",
             "T₁ω̇₁ = u − mₛ，T₂ω̇₂ = mₛ − mₗ，Tᶜ·dmₛ/dt = ω₁ − ω₂。端点反馈至下一拍。",
             [_param("T₁ / T₂ / Tᶜ", p["T1_T2_Tc_s"], "s", "nominal")]),
        ]
        links = [("target_pu", "pi"), ("target_pu", "mpc"), ("load_pu", "plant"),
                 ("pi_i_old_pu", "pi"), ("pi_raw_pu", "integral"), ("pi_command_pu", "queue"),
                 ("mpc_est_load_pu", "mpc"), ("mpc_command_pu", "queue"),
                 ("pi_applied_pu", "plant"), ("mpc_applied_pu", "plant"),
                 ("mpc_applied_pu", "observer"), ("mpc_w1_pu", "observer"), ("pi_w1_pu", "pi")]
    elif name == "magnet":
        blocks = [
            ("choice", "定电流圆", source+":_points",
             "id² + iq² = I²。零 d 轴、式 (21) 或受约束角度。仅搜索 id ≤ 0，iq ≥ 0。", []),
            ("torque", "静态转矩", "src/oeal/models/pmsm.py:electromagnetic_torque",
             "T = 1.5p·iq [ψ(iq) + (Ld − Lq(iq)) id]。拒绝点只显示需求。", []),
            ("voltage", "稳态电压", "src/oeal/foc.py:decoupling_voltage",
             "vd = R·id − ωe·Lq·iq，vq = R·iq + ωe (ψ + Ld·id)，ωe = 2πp·rpm/60。", []),
            ("gate", "可行域", source+":_points",
             "同时检查电流、拟合支撑和 ‖v‖ ≤ Vdc/√3。半母线另列。限幅量仅作诊断。", []),
        ]
        links = [("command_a", "choice"), ("id_a", "torque"), ("iq_a", "torque"),
                 ("id_a", "voltage"), ("iq_a", "voltage"), ("rpm", "voltage"),
                 ("required_v", "gate"), ("iq_a", "gate"), ("current_limit_a", "gate")]
    else:
        blocks = [
            ("truth", "六节点热网络", "src/oeal/refined_thermal.py:ThermalNetwork",
             "cC·Ṫ = P − gG(T − Ta)。原生保持解用 Δt·g/c 与 P/g，含两条环境支路。",
             [_param("Ta", config["ambient_c"], "°C", "plant=nominal")]),
            ("boundary", "观测与初始化", source + ":_predictions",
             "每拍给定壳体及散热器温度。仅在开始时给定目标测量或 25 °C。", []),
            ("cell", op.upper()+" 冻结端口",
             BENCH+("tnn_euler" if op == "tnn" else "thermal_euler"),
             "T⁺ = T + 0.5·C⁻¹[P + Σ Gij(Tj − Ti)]，" +
             ("温度与功率各除以 100，输出还原为 °C。" if op == "tnn" else "使用 SI 热参数。"), []),
            ("control", "诊断对照", source + ":_predictions",
             "known 只提供真实 c、g 倍数，保持 Euler。hold 保持初值。均不使用后续目标。", []),
        ]
        links = [("power_junction_w", "truth"), ("power_junction_w", "cell"),
                 ("next_case_c", "boundary"), ("next_sink_c", "boundary"),
                 ("power_junction_w", "control"), ("start_case_c", "cell"),
                 ("start_sink_c", "cell"), ("start_case_c", "control"), ("start_sink_c", "control")]
    return blocks, links


def _port(name, col):
    if name == "magnet":
        owner = ("choice" if col in {"branch", "id_a", "iq_a"} else
                 "torque" if col == "torque_nm" else
                 "voltage" if col in {"vd_v", "vq_v", "required_v"} else
                 "system" if col in {"case_id", "motor", "nominal", "rpm", "command_a",
                                     "current_limit_a", "ld_h", "dc_v"} else "gate")
        return owner, "静态工作点 · 无时间轴"
    if name == "heat":
        if col.startswith("power_"):
            return "system", "[k,k+1)"
        if col.startswith("start_"):
            return ("boundary" if col in {"start_case_c", "start_sink_c"} else "truth"), "k"
        for prefix, role in (("next_", "truth"), ("tnn_", "cell"), ("oltem_", "cell"),
                             ("known_", "control"), ("hold_", "control")):
            if col.startswith(prefix):
                return role, "k+1"
        return "system", "k"
    if col.startswith("pi_i_"):
        return "integral", "k+1" if col == "pi_i_next_pu" else "k"
    if col.startswith("mpc_est_"):
        return "observer", "k · 旧融合状态"
    if col.endswith("_applied_pu"):
        return "queue", "[k,k+1)"
    if col in {"pi_raw_pu", "pi_command_pu"}:
        return "pi", "k"
    if col.startswith(("mpc_pred_", "mpc_feasible")):
        return "mpc", "k · 三步预测，延迟时另查在途量"
    if col in {"mpc_command_pu", "mpc_second_pu", "mpc_cost"}:
        return "mpc", "k · 求解 (u,v,v)，仅下发 u"
    if col.startswith(("pi_", "mpc_")):
        return "plant", "k+1"
    if col == "rejected_at_next_tick":
        return "mpc", "k+1 · 下一拍无解标记"
    return "system", "k+1" if col == "next_time_s" else "k"

def _cases(name, op, rows, config):
    grouped = defaultdict(list)
    fields = {"magnet": ("motor", "nominal", "command_a", "current_limit_a"),
              "heat": ("profile",), "drive": ("stand", "case", "delay")}[name]
    for i, row in enumerate(rows):
        grouped[tuple(int(row[k]) for k in fields)].append(i)
    for selection, indices in grouped.items():
        selected = [rows[i] for i in indices]
        if name == "drive":
            stand, n, delay = selection
            label = ("台架参数轴" if stand else "名义轴") + " · "
            label += ("小阶跃", "压力工况", "大阶跃")[n] + f" · 延迟 {delay} 拍"
            p = config["parameters"]
            tag = ("stand_" if stand else "") + p["case_order"][n]
            actual = p["stand_plant"] if stand else {k: p[k] for k in (
                "inertias_kg_m2", "shaft_stiffness_nm_per_rad", "speed_base_rad_s",
                "torque_base_nm", "T1_T2_Tc_s")}
            data = config["metrics"][f"{tag}_d{delay}"] | {
                "actual_plant": actual, "delay_ticks": delay,
                "plant_source": ("experiments/track_f/wrobel/model.py:Mechanics.advance" if stand
                                 else BENCH+"native_advance")}
            status = ("完整配对" if data["complete"] else
                      f"第 {data['rejection']['tick']} 拍无可行对，仅报告共同前缀")
            stats = [(t, " / ".join(f"{data[k][v]:.4g}" for k in ("pi", "mpc"))) for t, v in (
                ("负载速度 MAE / pu", "load_speed_mae_pu"), ("峰值轴矩 / pu", "peak_shaft_pu"),
                ("轴矩越限拍数", "shaft_violations"))]
            status += " · 指标次序为 PI / MPC"
            default = selection == (1, 1, 1)
        elif name == "heat":
            data = config["profiles"][str(selection[0])]
            label = data["label"]
            status = "留出 · 四目标 RMSE" if data["scored"] else "仅用于定标，排除评分"
            stats = [(t+" / K", f"{data['rmse_k'][k]:.4g}") for k, t in (
                (op+"_measured", "测量初值"), (op+"_blind", "目标盲启"),
                ("known_measured", "已知倍数与测量初值"))] if data["scored"] else []
            default = selection == (8,)
        else:
            motor, nominal, amp, cap = selection
            kind = "标称" if nominal else "辨识"
            label = f"电机 {motor} · {kind} Ld · 请求 {amp} A · 上限 {cap} A"
            data = config["parameters"]["motors"][motor-1] | {
                "used_ld_h": selected[0]["ld_h"], "command_a": amp, "current_limit_a": cap}
            yan = [r for r in selected if r["branch"] == 1]
            stats = [(t, f"{sum(int(r[k]) for r in yan)} / {len(yan)}") for t, k in (
                ("式 (21) 可行", "accepted"), ("与零 d 轴可比", "paired"),
                ("同电流圆上有解", "domain_ok"))]
            status = "独立静态点 · 分母为本组转速数。拒绝点的转矩仅是请求值。"
            default = selection == (1, 0, 12, 12)
        yield dict(label=label, status=status, stats=stats, detail=data, rows=indices,
                   default=default)


def project(result, report, rows):
    name, key = result["study"], result["key"]
    op = {"thermal": "tnn", "sheng": "oltem"}.get(key)
    blocks, links = _blocks(name, op, report)
    protocol = report["protocol"] + report.get("scope", "")
    root = _node("system", None, LABEL[key], LOCAL+name+".py:run", protocol, [], [])
    nodes = {"system": root}
    for id_, label, source, equation, params in blocks:
        nodes[id_] = _node(id_, "pi" if id_ == "integral" else "system", label,
                           source, equation, params, [])
    signals, edges = {}, []
    for col, unit in report["units"].items():
        if (op == "tnn" and col.startswith("oltem_")) or (op == "oltem" and col.startswith("tnn_")):
            continue
        owner, epoch = _port(name, col)
        signals[col] = _signal(col, owner, col, unit, epoch) | {"stream": name}
        nodes[owner]["signals"].append(col)
    for col, target in links:
        s = signals[col]
        edges.append(dict(signal=col, source=s["node_id"], target=target, unit=s["unit"]))
    cases = list(_cases(name, op, rows, report))
    if (len(nodes) != len(blocks)+1 or any(e["target"] not in nodes for e in edges)
            or sorted(i for c in cases for i in c["rows"]) != list(range(len(rows)))
            or sum(c["default"] for c in cases) != 1):
        raise ValueError("unbound graph or cross-case trace")
    params = report.get("parameters") or {k: report[k] for k in (
        "ambient_c", "node_order", "train_power_max_w", "capacities_j_per_k",
        "conductance_w_per_k")}
    return {k: result[k] for k in ("doi", "key", "study", "actual_head", "ledger_object_sha256",
                                    "native_trace_sha256", "native_csv", "scientific_acceptance",
                                    "closed_loop_admission", "report_sha256")} | dict(
        schema="oeal.track-f-engineering-view/1", nodes=list(nodes.values()), edges=edges,
        signals=list(signals.values()), cases=cases, parameters=params, operator=op,
        focus={"drive": "mpc_shaft_margin_pu", "magnet": "required_v",
               "heat": f"{op}_measured_junction_c"}[name],
    )


def _page(title, nav, body):
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} | OEAL</title><style>{STYLE.read_text(encoding="utf-8")}
h1{{text-wrap:balance}}main,button,code,output,a{{overflow-wrap:anywhere}}.panel,.grid>*{{min-width:0}}
.bar a{{letter-spacing:0}}.links button,#nodes button,#values button{{margin:0}}
button{{background:#f5faf8;color:var(--ink)}}button[aria-pressed=true]{{background:#075954;color:white}}
#nodes{{display:flex;gap:7px;flex-wrap:wrap}}#values button{{text-align:left;border-left-width:4px}}
#values b{{display:block}}.controls label{{flex:1}}.controls select{{width:100%;min-width:0}}
output{{display:block;color:var(--deep)}}pre{{white-space:pre-wrap;overflow-wrap:anywhere}}
.stat{{color:var(--accent);font-weight:600}}#flags{{border-left:3px solid #b75b26;padding-left:9px}}
.plot{{overflow:auto}}.plot svg{{min-width:0}}
@media(max-width:620px){{.plot svg text{{font-size:16px}}}}
@media(max-width:620px){{.controls{{grid-template-columns:minmax(0,1fr)}}}}</style>
<main><div class="bar">OEAL　/　TRACK F　·　工程验证 {nav}</div>
<h1>{escape(title)}</h1>{body}
<footer>离线预计算 · 合成与静态工程检查 · 论文结果未验收 · 控制器准入关闭 · 未验证硬件</footer>
</main></html>"""


def index(data):
    cards = ""
    for doi, row in data["by_doi"].items():
        key = row["key"]
        cards += (f'<a class="lab" href="{row["html"]}"><small>{doi}</small>'
                  f'<h2>{LABEL[key]}</h2><p>{escape(row["scope"])}</p>'
                  f'<b>{row["sample_count"]} 行 · 查看结构、参数与实验 →</b></a>')
    nav = '<a href="index.json">逐 DOI 索引</a><a href="provenance.json">来源与环境</a>'
    return _page("同工况下的控制与辨识", nav, f"""
<p class="intro">运行提交 <code>{data["actual_head"][:12]}</code>　·　历史证据基线
<code>{data["base_commit"][:12]}</code>。两篇热模型共享一份信号，单独记录各自端口。</p>
<section class="grid">{cards}</section>
<p><a href="manifest.json">逐文件 SHA-256</a></p>""")


def detail(result, graph, rows):
    from experiments.track_f.report import _chart

    doi, key = result["doi"], result["key"]
    cols = [s["column"] for s in graph["signals"]]
    payload = graph | {"values": [[r[k] for k in cols] for r in rows]}
    js = json.dumps(payload, allow_nan=False, ensure_ascii=False, separators=(",", ":"))
    js = js.replace("<", "\\u003c")
    gaps = "".join(f"<li>{escape(t)}</li>" for t in result["missing"])
    links = "".join(f'<a href="../{result[k]}">{v}</a>' for k, v in (
        ("native_csv", "原始 CSV"), ("view", "信号视图"), ("result", "结果"),
        ("report", "全部工况"), ("ledger", "原生账本")))
    source = '<a href="../provenance.json">源码摘要</a>'
    nav = f'<a href="../index.html">返回工作台</a><a href="https://doi.org/{doi}">{doi}</a>'
    return _page(LABEL[key], nav, f"""
<p class="intro">{escape(result["scope"])}</p>
<div class="controls"><label>工况<select id="case"></select></label>
<label>原始信号<select id="signal"></select></label></div>
<p class="stat" id="status"></p><section class="stats" id="stats"></section>
<section class="panel"><h2>01　结构与信号流</h2><div id="nodes"></div>
<div id="ports" class="links"></div></section>
<section class="panel"><h2>02　参数与方程</h2><strong id="block"></strong>
<p id="formula"></p><code id="source"></code><p>{escape(result["published_inputs"])}</p>
<details><summary>当前工况与模型参数</summary><pre id="params"></pre></details>
<details><summary>时序与比较范围</summary>{escape(graph["nodes"][0]["equation"])}</details></section>
<section class="panel"><h2>03　实验与原始采样</h2><output id="clock"></output>
<div class="plot"><svg id="chart" viewBox="0 0 960 305"
role="img" aria-label="原始记录"></svg></div>
<label>原始行游标<input id="cursor" type="range" min="0" value="0"></label>
<output id="reading"></output><div id="values"></div><p id="flags"></p>
<details><summary>当前行全部已记录字段</summary><pre id="raw"></pre></details></section>
<section class="notes"><h2>原论文仍缺少的证据</h2><ul>{gaps}</ul></section>
<section class="panel"><h2>复算与证据</h2><div class="stamp">
<code>Ledger　{result["ledger_object_sha256"]}</code>
<code>CSV　{result["native_trace_sha256"]}</code></div>
<details><summary>独立数值参考</summary>
<pre>{escape(json.dumps(result["csv_recheck"], indent=2))}</pre></details>
<div class="links">{links}{source}</div></section>
<script>const V={js};
{_chart()}
{Path(__file__).with_name("panel.js").read_text(encoding="utf-8")}</script>""")
