"""Read-only projections. Use the existing Track F layout and OEAL's P6 chart."""

import json
from html import escape
from pathlib import Path

from oeal.agent_tools import record_ledger_object
from oeal.model_view import _node, _signal

HERE = Path(__file__).resolve().parent
STYLE = HERE.parent/"track_f/followup/style.css"


def epoch(key, col):
    if key == "yan":
        return "instantaneous operating point"
    if key == "wrobel":
        if col.startswith(("pred", "speed_margin", "shaft_margin", "second_", "forecast_")):
            return "forecast at k for k+1..k+3"
        if col.startswith(("post_", "actual_", "next_", "native_")):
            return "k+1 with load[k]"
        if col == "observer_pu":
            return "u[k] or u[k-1] by delayed flag"
        return "k"
    if col.startswith("power_"):
        return "held on [k,k+1)"
    return "k+1" if col.startswith(("next_", "tnn_", "oltem_")) else "k"


def project(ledger, record):
    digest = record_ledger_object(ledger, record, verify_existing=True)
    info, key = record["profile"], record["key"]
    nodes = [_node("experiment", None, info["label"], info["sources"][0], info["clock"], [], [])]
    signals = []
    for file, descriptor in record["streams"].items():
        node = _node(file, "experiment", file, descriptor["origin"],
                     descriptor["sample_semantics"], [], [])
        nodes.append(node)
        for col, unit in zip(descriptor["columns"], descriptor["units"], strict=True):
            if ((key == "sheng" and col.startswith("tnn_"))
                    or (key == "thermal" and col.startswith("oltem_"))):
                continue
            sid = file+"."+col
            signals.append(_signal(sid, file, col, unit, epoch(key, col))
                           | {"stream": file, "column": col, "origin": descriptor["origin"]})
            node["signals"].append(sid)
    return {k: record[k] for k in ("doi", "key", "raw_sha256", "scientific_acceptance",
                                    "closed_loop_admission", "evidence_level")} | {
        "schema": "oeal.track-f-supplement-view/1", "ledger_object_sha256": digest,
        "nodes": nodes, "edges": [], "signals": signals,
    }


def _page(title, nav, body):
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} | OEAL</title><style>{STYLE.read_text(encoding="utf-8")}
table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}
td,th{{text-align:right;padding:6px;border-bottom:1px solid var(--line)}}
li{{overflow-wrap:anywhere}}.plot{{overflow:auto}}</style>
<main><div class="bar">OEAL / TRACK F　·　合成补充实验 {nav}</div>
<h1>{escape(title)}</h1>{body}
<footer>仅核查合成算子与物理边界。未验收论文结果，未开放控制器准入。</footer></main></html>"""


def index(data, scope):
    cards = ""
    for doi, row in data["by_doi"].items():
        info = scope[row["key"]]
        cards += (f'<a class="lab" href="{row["html"]}"><small>{doi}</small>'
                  f'<h2>{escape(info["label"])}</h2><p>{escape(info["boundary"])}</p>'
                  f'<b>{row["sample_count"]} 行主记录　→</b></a>')
    nav = '<a href="index.json">逐 DOI 索引</a><a href="provenance.json">来源与环境</a>'
    body = (f'<p class="intro">运行提交 <code>{data["actual_head"][:12]}</code>，'
            f'证据基线 <code>{data["base_commit"][:12]}</code>。'
            '两项热实验使用同一份校准与留出记录，分别投影两个算子的信号。</p>'
            f'<section class="grid">{cards}</section><p class="stamp">'
            f'历史参照 {data["archive"]}<code>{data["archive_sha256"]}</code></p>')
    return _page("补充实验与独立复算", nav, body)


def _plot(key, cols, array):
    if key == "yan":
        lines = "".join("<tr>"+"".join(f"<td>{r[k]:.6g}</td>" for k in (0, 1, 2, 3, 15, 21, 23))
                        +"</tr>" for r in array)
        return ('<h2>独立工作点</h2><div class="plot"><table><thead><tr><th>α</th>'
                '<th>id / A</th><th>iq / A</th><th>ωm / rad·s⁻¹</th><th>最小特征值 / H</th>'
                '<th>导数差 / A·s⁻¹</th><th>冻结功率残差 / W</th></tr></thead>'
                f'<tbody>{lines}</tbody></table></div>')
    # The time-series probes already require SciPy. The static view remains usable without it.
    from experiments.track_f.report import _chart

    if key == "wrobel":
        names = ["单观测器", "单观测器延迟", "融合", "融合延迟"]
        groups = [array[(array[:, 0] == a) & (array[:, 1] == b)][:21]
                  for a in (0, 1) for b in (0, 1)]
        times = groups[0][:, cols.index("next_time_s")]
        values = [g[:, cols.index("post_est_load_pu")] for g in groups]
        title, unit = "共同完成的 21 拍 · 更新后负载估计", "p.u."
    else:
        op = "tnn" if key == "thermal" else "oltem"
        names = ["原生保持", "测量初值", "环境温度初值"]
        times = array[:, cols.index("next_time_s")]
        values = [array[:, cols.index(k+"_junction_c")]
                  for k in ("next", op+"_measured", op+"_target_free")]
        title, unit = "留出序列 · 合成结温", "°C"
    payload = dict(t=times.tolist(), names=names, unit=unit, y=[v.tolist() for v in values])
    return f"""<h2>{title}</h2><div class="plot"><svg id="chart" viewBox="0 0 960 310"
role="img" aria-label="{title}"></svg></div>
<label>区间结束时刻<input type="range" id="cursor" min="0" max="{len(times)-1}" value="0"></label>
<output id="reading"></output><div id="values"></div>
<script>
const el=id=>document.getElementById(id),colors=["#006f69","#ac4c0b","#5754ae","#9e285b"];
{_chart()}
const d={json.dumps(payload, ensure_ascii=False, allow_nan=False)};
const lines=d.y.map((v,i)=>({{data:v.map((y,k)=>[d.t[k],y]),dash:i%2===1}}));
function draw(){{
  const k=+el("cursor").value;
  chart("chart",lines,"s",d.unit,d.t[k]);
  el("reading").textContent="t = "+Number(d.t[k].toPrecision(8))+" s";
  el("values").replaceChildren(...d.y.map((v,i)=>{{
    const box=document.createElement("div"), val=document.createElement("b");
    box.style.borderColor=colors[i];box.textContent=d.names[i];
    val.textContent=Number(v[k].toPrecision(7))+" "+d.unit;box.append(val);return box;
  }}));
}}
el("cursor").oninput=draw;draw();
</script>"""


def detail(result, info, report, streams, tables):
    key, doi = result["key"], result["doi"]
    if key == "wrobel":
        values = [("同拍完成步数", report["cases"]["classic_same"]["steps"]),
                  ("延迟闭环停止拍", report["matched_steps"]),
                  ("拒绝候选", streams["infeasible.csv"]["sample_count"])]
    elif key == "yan":
        m = report["metrics"]
        values = [("导数最大偏差 / A·s⁻¹", f'{m["frozen_rate_gap_a_s"]:.3f}'),
                  ("转矩最大偏差 / N·m", f'{m["torque_error_nm"]:.2e}'),
                  ("冻结功率偏差 / W", f'{m["frozen_power_error_w"]:.3f}')]
    else:
        m = report["papers"][doi]
        values = [("测量初值 RMSE / K", f'{m["measured_rmse_k"]:.3f}'),
                  ("目标盲启动 RMSE / K", f'{m["target_free_start_rmse_k"]:.3f}'),
                  ("校准 / 留出矩阵秩", f'{report["calibration_rank"]} / '
                   f'{report["constant_profile_rank"]}')]
    stats = "".join(f"<div><small>{k}</small><b>{v}</b></div>" for k, v in values)
    links = "".join(f'<a href="../{d["origin"]}">{file}</a>' for file, d in streams.items())
    sources = "".join(f'<li><a href="{escape(s)}">{escape(s)}</a></li>' for s in info["sources"])
    gaps = "".join(f"<li>{escape(s)}</li>" for s in info["missing"])
    nav = f'<a href="../index.html">返回工作台</a><a href="https://doi.org/{doi}">{doi}</a>'
    chart = _plot(key, *tables[info["primary"]])
    audit = escape(json.dumps(result["csv_recheck"], indent=2))
    body = f"""<p class="intro">{escape(info["boundary"])}</p>
<section class="stats">{stats}</section><section class="panel">{chart}
<p>{escape(info["clock"])}</p><div class="links">{links}</div></section>
<section class="notes"><h2>论文对照仍缺少的证据</h2>
<p>{escape(info["availability"])}</p><ul>{gaps}</ul></section>
<section class="panel"><h2>复算路径</h2><div class="stamp">
<code>Ledger　{result["ledger_object_sha256"]}</code>
<code>CSV　{result["native_trace_sha256"]}</code></div>
<details><summary>独立数值核查</summary><pre>{audit}</pre></details>
<details><summary>原始来源与版本</summary><ol>{sources}</ol></details>
<div class="links"><a href="result.json">结果</a><a href="view.json">信号视图</a>
<a href="../{result["report"]}">算子记录</a><a href="../{result["ledger"]}">账本</a>
<a href="../provenance.json">运行来源</a></div></section>"""
    return _page(info["label"], nav, body)
