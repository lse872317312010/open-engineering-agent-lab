"""Static navigation over one already verified Hinkkanen generated case."""

import math

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import SHA, _h, require
from tools.workbench.paper_port_links import (
    CaseRef,
    PortRef,
    StreamRef,
    model_sections,
    validate_case,
    validate_local_html,
)

CASES = {"design4": ("nominal", "printed", "half", "double"), "design2": ("nominal", "printed")}
PERIOD = 0.0005
EPOCH = (
    "At tick k, sample i and old sum, apply held alpha/beta from k-1 and issue cmd for k+1. "
    "The last sample at 160 ms is observed, with no subsequent interval. "
    "ref columns use stationary flux integration. fine uses 64 RK4 substeps."
)
# Existing independent hinkkanen_review._replay field correspondence.
PORTS = (
    ("r_d", "rd_a", "A", "k 同行参考"),
    ("r_q", "rq_a", "A", "k 同行参考"),
    ("i_d", "id_a", "A", "k 同行采样"),
    ("i_q", "iq_a", "A", "k 同行采样"),
    ("x_d", "sum_d_a", "A", "k 本拍旧积分和"),
    ("x_q", "sum_q_a", "A", "k 本拍旧积分和"),
    ("held_d", "applied_d_v", "V", "k 所施上一拍电压"),
    ("held_q", "applied_q_v", "V", "k 所施上一拍电压"),
    ("cmd_d", "cmd_d_v", "V", "k 发出、下一拍生效"),
    ("cmd_q", "cmd_q_v", "V", "k 发出、下一拍生效"),
    ("next_d", "sum_d_a", "A", "仅 k+1 旧积分和；端点无后续物理区间"),
    ("next_q", "sum_q_a", "A", "仅 k+1 旧积分和；端点无后续物理区间"),
)


def _digest(x):
    return isinstance(x, str) and SHA.fullmatch(x)


def _validate_ports(ports, desc, units):
    names = [q[0] for q in ports]
    require(len(names) == len(set(names)), "duplicate port link")
    expected = {q[0]: q for q in PORTS}
    require(set(names) == set(expected), "dangling or missing port")
    symbols = {
        **desc["inputs"],
        **{k: v["unit"] for k, v in desc["states"].items()},
        **{q["name"]: q["unit"] for q in desc["equations"]},
    }
    require(set(symbols) == set(expected), "unreviewed model port")
    for q in ports:
        name, column, unit, _ = q
        require(
            column in units and symbols[name] == units[column] == unit,
            "port unit or column differs",
        )
        require(q == expected[name], "port epoch or field differs")


def build_port_links(p, case, model, stream):
    """Bind selected model/stream metadata from the existing verified loader."""
    design = p["design"]
    require(design in CASES and case in CASES[design], "unreviewed Hinkkanen link case")
    summary = p["summary"]
    require(
        _digest(p["ledger_sha"])
        and summary["receipt"]["sha256"] == p["ledger_sha"]
        and summary["design"] == int(design[-1]),
        "Hinkkanen link ledger or design differs",
    )
    matches = [q for q in summary["cases"] if q["case"] == case]
    require(len(matches) == 1 and case in p["traces"], "missing or duplicate selected case")
    run = matches[0]
    confirm = summary["confirmations"][
        "table_confirmation" if case == "printed" else "confirmation"
    ]
    desc = model["description"]
    expected_id = "hinkkanen_d" + design[-1] + ("_printed" if case == "printed" else "")
    require(
        desc["id"] == expected_id
        and p["models"].get(expected_id) == desc
        and desc["source_sha256"] == p["source_sha"] == summary["source_sha256"]
        and desc["source_manifest_sha256"] == confirm["source_manifest_sha256"]
        and document_hash(model) == run["generated_model_sha256"] == confirm["model_sha256"]
        and _digest(confirm["ledger_object_sha256"])
        and _digest(run["controller_trace_sha256"]),
        "selected model/source/receipt differs",
    )
    require(
        stream["csv_sha256"] == run["native_stream_sha256"]
        and _digest(run["native_stream_sha256"])
        and stream["rows"] == run["current_samples"] == 321
        and run["native_intervals"] == 320
        and stream["sample_semantics"] == run["sample_semantics"] == EPOCH
        and desc["period_s"] == run["source_clock_period_s"] == PERIOD,
        "selected stream identity or epoch differs",
    )
    columns = stream["columns"]
    require(len(set(columns)) == len(columns) == len(stream["units"]), "duplicate stream columns")
    units = dict(zip(columns, stream["units"], strict=True))
    _validate_ports(PORTS, desc, units)
    eqs = desc["equations"]
    require(
        len(eqs) == len({q["name"] for q in eqs}) == 4
        and desc["updates"]
        == {"x_d": "next_d", "x_q": "next_q", "held_d": "cmd_d", "held_q": "cmd_q"}
        and desc["outputs"] == {"cmd_d": "cmd_d", "cmd_q": "cmd_q"},
        "unreviewed generated output/state clock",
    )
    known = set(desc["parameters"]) | {q[0] for q in PORTS}
    for q in eqs:
        a = q["anchor"]
        require(
            set(q["dependencies"]) <= known
            and len(q["dependencies"]) == len(set(q["dependencies"]))
            and type(a["page"]) is int
            and a["page"] > 0
            and type(a["start"]) is int
            and type(a["end"]) is int
            and 0 <= a["start"] < a["end"]
            and _digest(a["sha256"]),
            "dangling equation dependency or source anchor",
        )
    trace = p["traces"][case]
    cols = {q[1] for q in PORTS} | {"time_s"}
    require(
        len(trace) == 321
        and all(
            cols <= r.keys()
            and r["time_s"] == k * PERIOD
            and all(math.isfinite(r[c]) for c in cols)
            for k, r in enumerate(trace)
        ),
        "selected case samples or clock differs",
    )
    native = StreamRef(
        "native",
        case,
        stream["csv_sha256"],
        tuple(units.items()),
        len(trace),
        PERIOD,
        "observation",
    )
    links = tuple(
        PortRef(
            name,
            "native",
            col,
            unit,
            "k+1" if name.startswith("next_") else "k",
            1 if name.startswith("next_") else 0,
            "next_observed"
            if name.startswith("next_")
            else "issued"
            if name.startswith("cmd_")
            else "native",
        )
        for name, col, unit, _ in PORTS
    )
    typed = CaseRef(
        case,
        run["generated_model_sha256"],
        desc["source_manifest_sha256"],
        p["ledger_sha"],
        confirm["ledger_object_sha256"],
        (native,),
        links,
    )
    validate_case(typed, typed, {name: unit for name, _, unit, _ in PORTS})
    return dict(
        typed=typed,
        case=case,
        design=design,
        desc=desc,
        run=run,
        confirm=confirm,
        trace=trace,
        ledger=p["ledger_sha"],
        ports=PORTS,
        units=units,
    )


def render_port_links(p, chart):
    """Only static local anchors and existing recorded samples; no new viewer."""
    case, design, desc, run, trace = (p[k] for k in ("case", "design", "desc", "run", "trace"))
    prefix = "hinkkanen-" + design + "-" + case + "-ports-"
    _validate_ports(p["ports"], desc, p["units"])
    target = {name: prefix + name for name, _, _, _ in p["ports"]}
    param = {k: prefix + "param-" + k for k in desc["parameters"]}
    target.update(param)
    out = [
        f'<section class="panel" id="{prefix}top"><h5>三层定位 · {_h(design)} / {_h(case)}</h5>',
        "<p>生成方程与已核验原生记录字段的导航，不是硬件连线或新拓扑。"
        "旧角度/无延迟负例保留原面板，不映射为主工况。</p>",
        f"<p>模型 <code>{_h(desc['id'])}</code>；"
        f"模型摘要 <code>{_h(run['generated_model_sha256'])}</code>；"
        f"来源转写 <code>{_h(desc['source_sha256'])}</code>；"
        f"确认账本 <code>{_h(p['confirm']['ledger_object_sha256'])}</code>；"
        f"原生账本 <code>{_h(p['ledger'])}</code>；"
        f"控制轨迹 <code>{_h(run['controller_trace_sha256'])}</code>；"
        f"原生流 <code>{_h(run['native_stream_sha256'])}</code>。</p>",
        f"<p>Ts={PERIOD} s；实际/名义 Lq={run['lq_actual_h']} / {run['lq_estimate_h']} H；"
        "321行/320物理区间；端点无后续区间。未记录内部代数量不绘制。</p>",
    ]
    out.extend(model_sections(desc, target, param))
    out.append(
        "</dl><h6>3. 端口 · 同工况实际记录</h6><table><thead><tr>"
        "<th>生成端口</th><th>记录列</th><th>单位</th><th>时序</th></tr></thead><tbody>"
    )
    for name, col, unit, epoch in p["ports"]:
        out.append(
            f'<tr id="{target[name]}"><td>{_h(name)}</td>'
            f'<td><a href="#{prefix}curve-{unit}">{_h(col)}</a></td>'
            f"<td>{unit}</td><td>{_h(epoch)}</td></tr>"
        )
    out.append(
        "</tbody></table><p>next_d/q 仅通过下一行旧积分和定位，不把端点后的状态画作物理记录。"
        "命令与生效电压分别保留；无实际PWM、母线限幅或隐藏内部状态。</p>"
    )
    for unit in ("A", "V"):
        cols = list(dict.fromkeys(col for _, col, u, _ in p["ports"] if u == unit))
        colors = ("nominal", "printed", "half", "double", "old_angle", "no_delay")
        series = [
            (color, col, [(r["time_s"], r[col]) for r in trace])
            for color, col in zip(colors[: len(cols)], cols, strict=True)
        ]
        out.append(f'<div id="{prefix}curve-{unit}"><h6>{_h(case)} · {unit} 记录列</h6>')
        out.append(chart(series, label=f"{case} recorded {unit} ports", axis=unit, unit=unit))
        back = " · ".join(
            f'<a href="#{target[name]}">{_h(col)} → {_h(name)}</a>'
            for name, col, u, _ in p["ports"]
            if u == unit
        )
        out.append(f"<p>曲线反查：{back}</p>")
        out.append(f'<p><a href="#{prefix}top">回到同工况模型</a></p></div>')
    return validate_local_html("".join(out) + "</section>")
