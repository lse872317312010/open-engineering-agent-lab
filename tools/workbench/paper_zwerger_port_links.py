"""Archived source-linked digital EKF navigation; no physical replay."""

from pathlib import Path

from benchmarks.confirm_zwerger_body import FIXTURE_SHA, PDF_BYTES, reviewed
from oeal.ir import document_hash
from oeal.paper_source import read_json
from tools.workbench.paper_hinkkanen_evidence import _chart
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require
from tools.workbench.paper_port_links import (
    CaseRef,
    PortRef,
    StreamRef,
    model_sections,
    validate_case,
    validate_local_html,
)
from tools.workbench.paper_zwerger_confirmation_evidence import (
    LEDGER,
    MODEL,
    PDF,
    SEQ,
    _rows,
    load_zwerger_confirmation_projection,
)

CASE = "body-full-tuned-d-150"
PERIOD = 0.0001
MANIFEST = "3110454a7b65545c2de12a536b1718c44b35a37c469ab4e4e0f16d2c847c00de"
TRACE = "16178b3a0319fe5a577b2a6cb61116d911672b2758ef9d68c6f90a703764e61f"


def load_zwerger_port_links(root, ledger_sha, pdf, case, historical_row):
    """Recompile archived source-bound specification, never run acquisition."""
    require(case == CASE and ledger_sha == LEDGER, "exact Zwerger case and ledger required")
    root = Path(root).absolute()
    load_zwerger_confirmation_projection(root, ledger_sha, historical_row)
    path = Path(pdf).absolute()
    require(
        path.resolve() == path and path.is_file() and path.stat().st_size == PDF_BYTES,
        "exact unlinked Zwerger PDF required",
    )
    raw = path.read_bytes()
    require(raw.startswith(b"%PDF-") and _digest(raw) == PDF, "reviewed Zwerger PDF differs")
    doc, source, seq, native, negative = reviewed()
    require(
        read_json(_file(root, "model.json")) == doc
        and document_hash(doc) == MODEL
        and document_hash(source) == MANIFEST
        and document_hash(seq) == SEQ
        and doc["source_manifest_sha256"] == MANIFEST
        and native["mode"] == "body"
        and native["curve_family"] == "full"
        and native["tuned"] is True
        and native["high_torque"] is True
        and native["lambda_per_s"] == -600.0
        and native["speed_rad_s"] == 150.0
        and native["status"] == "complete"
        and native["steps"] == 200
        and negative["status"] == "estimate_stop"
        and negative["steps"] == 18,
        "archived Zwerger source/case differs",
    )
    d = doc["description"]
    require(d["period_s"] == PERIOD and len(seq["inputs"]) == 200, "Zwerger fixture clock differs")
    rows = _rows(root, "trace.csv", TRACE, 200)
    symbols = {
        **d["inputs"],
        **{k: v["unit"] for k, v in d["states"].items()},
        **{q["name"]: q["unit"] for q in d["equations"]},
    }
    cu = {"time_s": "s", "tick": "1"}
    cu.update({"input." + k: unit for k, unit in d["inputs"].items()})
    cu.update({"output." + k: symbols[e] for k, e in d["outputs"].items()})
    for epoch in ("state_before.", "state_after."):
        cu.update({epoch + k: v["unit"] for k, v in d["states"].items()})
    cu.update({"equation." + q["name"]: q["unit"] for q in d["equations"]})
    old = {k: v["initial"] for k, v in d["states"].items()}
    samples = []
    for i, (r, inp) in enumerate(zip(rows, seq["inputs"], strict=True)):
        require(
            set(r) == set(cu)
            and set(inp) == set(d["inputs"])
            and r["tick"] == i
            and r["time_s"] == i * PERIOD
            and all(r["input." + k] == v for k, v in inp.items())
            and all(r["state_before." + k] == old[k] for k in old)
            and all(r["state_after." + k] == r["equation." + e] for k, e in d["updates"].items())
            and all(r["output." + k] == r["equation." + e] for k, e in d["outputs"].items()),
            "Zwerger archived input or digital execution epoch differs",
        )
        samples.append({"time_s": r["time_s"], **inp})
        old = {k: r["state_after." + k] for k in old}
    streams = (
        StreamRef(
            "archived_input", CASE, SEQ, tuple(d["inputs"].items()), 200, PERIOD, "observation"
        ),
        StreamRef("digital", CASE, TRACE, tuple(cu.items()), 200, PERIOD, "digital_execution"),
    )
    ports = [PortRef(k, "archived_input", k, u, "k", 0, "native") for k, u in d["inputs"].items()]
    ports.extend(
        PortRef(
            k, "digital", "state_before." + k, v["unit"], "before_execution", 0, "digital_before"
        )
        for k, v in d["states"].items()
    )
    updates = {e: k for k, e in d["updates"].items()}
    for q in d["equations"]:
        k, unit = q["name"], q["unit"]
        if k in updates:
            ports.append(
                PortRef(
                    k,
                    "digital",
                    "state_after." + updates[k],
                    unit,
                    "after_execution",
                    0,
                    "digital_after",
                )
            )
        else:
            ports.append(
                PortRef(k, "digital", "equation." + k, unit, "execution", 0, "digital_equation")
            )
    ref = CaseRef(CASE, MODEL, MANIFEST, LEDGER, LEDGER, streams, tuple(ports))
    validate_case(ref, ref, symbols)
    return dict(ref=ref, desc=d, archived_input=samples, digital=rows)


def render_zwerger_port_links(p):
    ref, desc = p["ref"], p["desc"]
    prefix = "zwerger-ekf-port-"
    target = {q.symbol: prefix + q.symbol for q in ref.ports}
    param = {k: prefix + "param-" + k for k in desc["parameters"]}
    target.update(param)
    out = [
        f'<section class="panel" id="{prefix}top">'
        "<h5>三层定位 · Zwerger 正文 d 轴 EKF 数字执行</h5>",
        "<p>正文 body/full、高转矩、调参 λ=−600 1/s、150 电角 rad/s。"
        "固定的历史合成原生输入样本 → 已确认数字递推；不是物理拓扑或真实传感器。</p>",
        f"<p>PDF <code>{PDF}</code>；转写清单 <code>{_h(ref.source_manifest)}</code>；"
        f"生成模型 <code>{_h(ref.model)}</code>；统一确认账本 <code>{_h(ref.ledger)}</code>；"
        f"合成输入夹具 <code>{FIXTURE_SHA}</code>。</p>",
        "<p>200 次数字执行，Ts=100µs，0–19.9ms。历史输入按同次数字执行 k 对齐；"
        "before/after 是同次数字状态更新，after 不是物理 k+1 传感器。"
        "末记录无已存档物理区间终点。meas 是合成输入，不是实际 ADC；"
        "物理采样/施加时序、物理轨迹、作者参数与硬件未确认。"
        "另一个450 rad/s未调参工况18步保护停止，不承接本图的确认。</p>",
    ]
    for s in ref.streams:
        out.append(f"<p>{_h(s.id)} 摘要 <code>{_h(s.digest)}</code>。</p>")
    out.extend(model_sections(desc, target, param))
    groups = {}
    for q in ref.ports:
        groups.setdefault((q.stream, q.epoch, q.unit), []).append(q)
    colors = ("nominal", "printed", "half", "double", "old_angle", "no_delay")
    ids, charts = {}, []
    for (stream, epoch, unit), values in groups.items():
        for i in range(0, len(values), len(colors)):
            subset = values[i : i + len(colors)]
            ident = prefix + f"curve-{len(charts)}"
            charts.append((ident, stream, epoch, unit, subset))
            for q in subset:
                ids[q.symbol] = ident
    out.append("</dl><h6>3. 端口 · 同工况记录字段与执行时序</h6><table><tbody>")
    for q in ref.ports:
        role = "合成输入样本" if q.stream == "archived_input" else q.role
        out.append(
            f'<tr id="{target[q.symbol]}"><td>{_h(q.symbol)}</td>'
            f'<td><a href="#{ids[q.symbol]}">{_h(q.stream)}.{_h(q.column)}</a></td>'
            f"<td>{_h(q.unit)}</td><td>{_h(role)} / {_h(q.epoch)}</td></tr>"
        )
    out.append("</tbody></table>")
    for ident, stream, epoch, unit, values in charts:
        series = [
            (color, q.column, [(r["time_s"], r[q.column]) for r in p[stream]])
            for color, q in zip(colors[: len(values)], values, strict=True)
        ]
        out.append(f'<div id="{ident}"><h6>{_h(stream)} · {_h(epoch)} · {_h(unit)}</h6>')
        out.append(
            _chart(
                series,
                label=f"Zwerger {stream} {epoch} {unit}",
                axis=f"{stream} {epoch}",
                unit=unit,
            )
        )
        # Preserve readable small covariance/inductance ranges despite common chart rounding.
        for _, name, vals in series:
            lo, hi = min(v for _, v in vals), max(v for _, v in vals)
            out.append(f"<p>{_h(name)} · {lo:.9g}–{hi:.9g} {_h(unit)}</p>")
        back = " · ".join(f'<a href="#{target[q.symbol]}">{_h(q.symbol)}</a>' for q in values)
        out.append(f'<p>曲线反查：{back} · <a href="#{prefix}top">回到模型</a></p></div>')
    return validate_local_html("".join(out) + "</section>")
