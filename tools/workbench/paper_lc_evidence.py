"""Read-only projection of one existing, source-bound synthetic LC case.

Nothing executes a benchmark or reads an external paper. The operator supplies
a previously trusted ledger digest, not a digest discovered from the input.
Only selected run files are verified; the rest of the ledger is not a claim
that every unselected local file is intact.
"""

from __future__ import annotations

import csv
import hashlib
import io
import math
import re
from dataclasses import asdict
from html import escape
from pathlib import Path

from benchmarks import li_lc_adrc, li_lc_native, paper_replay_evidence
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.model_view import _node, _param, _signal
from oeal.models import lc_spmsm
from oeal.paper_pipeline import generate_algorithm
from oeal.paper_source import read_json, verify_source
from oeal.studies import stream

DOI = "10.3390/en18112894"
ENTRY = "benchmarks/li_lc_native.py"
MAX_ARTIFACT_BYTES = 4 * 1024**2
SHA = re.compile(r"[0-9a-f]{64}\Z")
RECEIPT_FIELDS = {
    "schema",
    "generated_model_sha256",
    "source_manifest_sha256",
    "input_sequence_sha256",
    "ticks",
    "period_s",
    "time_semantics",
    "scientific_acceptance",
    "trace_sha256",
}
RECORD_FIELDS = {
    "doi",
    "evidence_level",
    "scientific_acceptance",
    "closed_loop_admission",
    "full_paper_admission",
    "blockers",
    "status",
    "binding_sha256",
    "replay_binding_sha256",
    "python",
    "numpy",
    "settings",
    "checks",
    "runs",
    "streams",
    "models",
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _file(root, relative):
    path = root / relative
    require(
        path.is_file() and path.resolve() == path and path.is_relative_to(root),
        "linked, escaped or missing evidence file",
    )
    require(path.stat().st_size <= MAX_ARTIFACT_BYTES, "oversized evidence file")
    return path


def _json(root, relative):
    return read_json(_file(root, relative))


def _bytes(root, relative, expected):
    raw = _file(root, relative).read_bytes()
    require(
        isinstance(expected, str) and SHA.fullmatch(expected) and _digest(raw) == expected,
        "evidence byte digest differs",
    )
    return raw


def _index(items):
    require(isinstance(items, list), "invalid view node/signal list")
    result = {}
    for item in items:
        require(
            type(item) is dict and isinstance(item.get("id"), str) and item["id"] not in result,
            "duplicate or invalid view identity",
        )
        result[item["id"]] = item
    return result


def _check_view(view, record, ledger_sha):
    require(
        set(view)
        == {"ledger_object_sha256", "nodes", "signals", "settings", "models", "experiment"},
        "invalid view fields",
    )
    require(
        view["ledger_object_sha256"] == ledger_sha
        and view["settings"] == record["settings"]
        and view["models"] == record["models"],
        "view differs from ledger identity",
    )
    expected_experiment = {
        k: record[k]
        for k in (
            "streams",
            "runs",
            "checks",
            "blockers",
            "scientific_acceptance",
            "closed_loop_admission",
        )
    }
    require(view["experiment"] == expected_experiment, "view experiment differs from ledger")
    nodes, signals = [], []
    for key, desc in record["models"].items():
        require(desc["id"] == key, "model identifier differs from ledger key")
        params = [_param(k, v["value"], v["unit"]) for k, v in desc["parameters"].items()]
        nodes.append(_node(key, None, key, desc["source_sha256"], desc["state_update"], params, []))
        nodes.extend(
            _node(key + "." + eq["name"], key, eq["name"], eq["anchor"], eq["expr"], [], [])
            for eq in desc["equations"]
        )
    for name, s in record["streams"].items():
        owner = _node(name, None, name, s["csv"], s["sample_semantics"], [], [])
        nodes.append(owner)
        for col, unit in zip(s["columns"], s["units"], strict=True):
            key = name + "." + col
            owner["signals"].append(key)
            signals.append(
                _signal(key, name, col, unit, s["sample_semantics"]) | {"column": col, "run": name}
            )
    # Model parameters retain their generated order; graph collection ordering
    # itself does not confer identity.
    require(
        _index(view["nodes"]) == _index(nodes) and _index(view["signals"]) == _index(signals),
        "view graph differs from ledger",
    )


def _csv(raw, count):
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True))
    require(
        len(rows) == count + 1
        and rows
        and len(rows[0]) <= 128
        and len(set(rows[0])) == len(rows[0]),
        "invalid evidence CSV shape",
    )
    columns = rows[0]
    require(all(len(row) == len(columns) for row in rows[1:]), "ragged evidence CSV")
    values = [[float(v) for v in row] for row in rows[1:]]
    require(all(math.isfinite(v) for row in values for v in row), "nonfinite trace sample")
    return columns, values


def load_lc_projection(root, ledger_sha, case, catalog_row, *, port_confirmation=None):
    """Validate exact selected case files and return derived local display data."""
    require(
        isinstance(ledger_sha, str) and SHA.fullmatch(ledger_sha),
        "previously trusted lowercase ledger SHA-256 required",
    )
    require(case in li_lc_native.cases(), "unknown LC case")
    if port_confirmation is not None:
        require(case == "table_zp", "LC links require exact confirmed table_zp case")
    root = Path(root).absolute()
    require(root.is_dir() and root.resolve() == root, "linked or invalid evidence root")
    entry = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and entry is not None
        and catalog_row["input_policy"] == "bundled"
        and entry["path"] == ENTRY,
        "catalog does not bind the reviewed LC entrypoint",
    )
    entry_sha = _digest(Path(li_lc_native.__file__).read_bytes())
    require(entry["sha256"] == entry_sha, "reviewed LC entrypoint bytes differ")
    evidence = _json(root, "evidence.json")
    require(
        set(evidence) == RECORD_FIELDS | {"ledger_object_sha256"}, "invalid LC ledger record fields"
    )
    record = {k: v for k, v in evidence.items() if k != "ledger_object_sha256"}
    require(
        evidence["ledger_object_sha256"] == ledger_sha and document_hash(record) == ledger_sha,
        "evidence ledger identity differs",
    )
    _file(root, "ledger/" + ledger_sha + ".json")
    require(
        record_ledger_object(root / "ledger", record, verify_existing=True) == ledger_sha,
        "ledger verification differs",
    )
    require(
        record["doi"] == DOI
        and record["binding_sha256"] == entry_sha
        and record["replay_binding_sha256"]
        == _digest(Path(paper_replay_evidence.__file__).read_bytes()),
        "wrong benchmark or replay binding",
    )
    for key, value in (
        ("evidence_level", "model_simulated"),
        ("scientific_acceptance", "not_evaluated"),
        ("closed_loop_admission", "blocked"),
        ("full_paper_admission", "blocked"),
    ):
        require(record[key] == value, "unexpected evidence admission status")
    require(
        record["settings"]["plant_sha256"] == _digest(Path(lc_spmsm.__file__).read_bytes())
        and record["settings"]["controller_sha256"]
        == _digest(Path(li_lc_adrc.__file__).read_bytes()),
        "LC dependency digest differs",
    )
    _check_view(_json(root, "view.json"), record, ledger_sha)
    require(case in record["runs"] and case in record["streams"], "selected case absent")
    run, s = record["runs"][case], record["streams"][case]
    require(
        run["protocol"] == asdict(li_lc_native.cases()[case])
        and s["csv"] == "streams/" + case + ".csv",
        "wrong LC case binding",
    )
    receipt = _json(root, case + "/run/receipt.json")
    require(
        receipt == run["receipt"]
        and set(receipt) == RECEIPT_FIELDS
        and receipt["schema"] == "oeal.algorithm-run/1"
        and receipt["scientific_acceptance"] == "not_evaluated",
        "run receipt differs",
    )
    model = _json(root, case + "/model.json")
    source = verify_source(_json(root, case + "/source.json"), li_lc_adrc.PAPER_FILE)
    require(source == li_lc_adrc.source(), "reviewed LC transcription differs")
    sequence = _json(root, case + "/sequence.json")
    require(
        _json(root, case + "/spec.json") == model["specification"]
        and generate_algorithm(model["specification"], source) == model,
        "generated LC model differs from source-bound compilation",
    )
    for key, value in (
        ("generated_model_sha256", model),
        ("source_manifest_sha256", source),
        ("input_sequence_sha256", sequence),
    ):
        require(receipt[key] == document_hash(value), "run model/source/input hash differs")
    desc = model["description"]
    require(
        desc["id"] == "li-lc-" + case and record["models"].get(desc["id"]) == desc,
        "selected model differs from ledger or case",
    )
    count, period = receipt["ticks"], receipt["period_s"]
    require(
        type(count) is int
        and 1 <= count <= li_lc_native.N
        and count == s["rows"] == run["ticks"] == len(sequence["inputs"])
        and period == desc["period_s"] == li_lc_native.T,
        "run clock or row count differs",
    )
    ccols, cr = _csv(_bytes(root, case + "/run/trace.csv", receipt["trace_sha256"]), count)
    ncols, nr = _csv(_bytes(root, s["csv"], s["csv_sha256"]), count)
    _bytes(root, case + "/independent.csv", run["independent_sha256"])
    require(ncols == s["columns"] == li_lc_native.COLUMNS.split(), "native stream ports differ")
    native = stream(ncols, nr, s["sample_semantics"])
    require(
        native["units"] == s["units"] and document_hash(native) == s["raw_sha256"],
        "native stream canonical identity differs",
    )
    ci, ni = {k: i for i, k in enumerate(ccols)}, {k: i for i, k in enumerate(ncols)}
    pairs = (
        ("input.refd", "ref_d_a"),
        ("input.refq", "ref_q_a"),
        ("input.outd", "adc_d_a"),
        ("input.outq", "adc_q_a"),
        ("input.upd", "observer_d_v"),
        ("input.upq", "observer_q_v"),
        ("output.ucd", "issued_d_v"),
        ("output.ucq", "issued_q_v"),
    )
    require(
        {"tick", "time_s", *(key for key, _ in pairs)} <= ci.keys(),
        "controller trace ports missing",
    )
    for tick, (c, n, inp) in enumerate(zip(cr, nr, sequence["inputs"], strict=True)):
        require(
            c[ci["tick"]] == tick
            and c[ci["time_s"]] == n[ni["time_s"]] == tick * period
            and all(c[ci[a]] == n[ni[b]] for a, b in pairs)
            and all(c[ci["input." + k]] == val for k, val in inp.items()),
            "controller/native case epoch or port mismatch",
        )
    trips = [row[ni["tripped"]] for row in nr]
    require(all(v == 0 for v in trips[:-1]), "native trace continues after trip")
    if run["status"] == "complete":
        require(count == li_lc_native.N and trips[-1] == 0, "complete case trace differs")
    else:
        require(
            run["status"] in ("stop_command", "stop_electrical") and trips[-1] == 1,
            "stopped case trace differs",
        )
    # The actual recorded beginning-of-interval q current and target share
    # the same clock. Do not plot endpoint data at the previous sample time.
    series = [(row[ni["time_s"]], row[ni["iq_a"]], row[ni["ref_q_a"]]) for row in nr]
    projection = dict(
        ledger_sha=ledger_sha,
        case=case,
        status=run["status"],
        desc=desc,
        count=count,
        period=period,
        semantics=s["sample_semantics"],
        units=dict(zip(ncols, s["units"], strict=True)),
        series=series,
        final_q_end=nr[-1][ni["end_iq_a"]],
        final_q_sample=series[-1][1],
        model_sha=receipt["generated_model_sha256"],
        controller_trace_sha=receipt["trace_sha256"],
        native_stream_sha=s["csv_sha256"],
    )

    if port_confirmation is not None:
        projection["port_links"] = _lc_links(
            projection, port_confirmation, catalog_row, run, receipt, ccols, cr, ncols, nr, pairs
        )
    return projection


def _lc_links(p, confirmation_root, catalog_row, run, receipt, ccols, cr, ncols, nr, pairs):
    """Selected exact table_zp; existing loader verified both streams before this call."""
    import json

    from tools.workbench.paper_confirmation_evidence import PROFILES, load_confirmation_projection
    from tools.workbench.paper_port_links import CaseRef, PortRef, StreamRef, validate_case

    pin = PROFILES["lc"]
    require(
        p["case"] == "table_zp"
        and p["status"] == "complete"
        and p["ledger_sha"] == "df7a94896e1a080919da930b250a79a140ec9280edc25d7222d4684869a816f8"
        and p["model_sha"] == "5168cf60eced987bc9442b1a6cdc7b692d2de7b20447aabbdf62eea3a8328ea9"
        and p["native_stream_sha"]
        == "80f7b67c8cc4db941b94c547f5f9743317025a1dc6e1203d7a47be5b5d6750aa"
        and p["controller_trace_sha"]
        == "395cf0b6756f5e18c66f2878679fce6b7c01b4dd356543fa331d7930812763ef"
        and p["count"] == 240
        and p["period"] == 0.0001
        and run["protocol"]["delay"] == 1
        and run["protocol"]["port"] == "applied",
        "exact confirmed LC main-case scope differs",
    )
    conf_root, conf_sha = confirmation_root
    confirmation = load_confirmation_projection(conf_root, conf_sha, "lc", catalog_row)
    report = json.loads(_bytes(Path(conf_root).absolute(), "confirmation.json", pin["report_sha"]))
    d = p["desc"]
    require(
        confirmation["model_sha"] == p["model_sha"] == report["model_sha256"]
        and report["source_manifest_sha256"]
        == receipt["source_manifest_sha256"]
        == d["source_manifest_sha256"]
        and report["source_sha256"] == d["source_sha256"]
        and confirmation["ledger_sha"] == conf_sha == pin["ledger"],
        "LC exact confirmation/model/source differs",
    )
    native = dict(zip(ncols, p["units"].values(), strict=True))
    require(native == p["units"], "native LC unit order differs")
    symbols = {
        **d["inputs"],
        **{k: v["unit"] for k, v in d["states"].items()},
        **{q["name"]: q["unit"] for q in d["equations"]},
    }
    cu = {"time_s": "s", "tick": "1"}
    for k, unit in d["inputs"].items():
        cu["input." + k] = unit
    for k, unit in d["outputs"].items():
        cu["output." + k] = symbols[unit]
    for k, v in d["states"].items():
        for epoch in ("state_before.", "state_after."):
            cu[epoch + k] = v["unit"]
    for q in d["equations"]:
        cu["equation." + q["name"]] = q["unit"]
    require(set(ccols) == set(cu) and len(ccols) == len(cu), "LC digital columns differ")
    ci, ni = {k: i for i, k in enumerate(ccols)}, {k: i for i, k in enumerate(ncols)}
    expected_pairs = (
        ("input.refd", "ref_d_a"),
        ("input.refq", "ref_q_a"),
        ("input.outd", "adc_d_a"),
        ("input.outq", "adc_q_a"),
        ("input.upd", "observer_d_v"),
        ("input.upq", "observer_q_v"),
        ("output.ucd", "issued_d_v"),
        ("output.ucq", "issued_q_v"),
    )
    require(pairs == expected_pairs, "LC cross-stream binding differs")
    links = [
        PortRef(
            k.split(".")[1],
            "native",
            col,
            cu[k],
            "k",
            0,
            "issued" if k.startswith("output.") else "native",
        )
        for k, col in pairs
    ]
    for k, v in d["states"].items():
        links.append(
            PortRef(
                k,
                "controller",
                "state_before." + k,
                v["unit"],
                "before_execution",
                0,
                "digital_before",
            )
        )
    updates = {v: k for k, v in d["updates"].items()}
    for q in d["equations"]:
        k = q["name"]
        if k in ("ucd", "ucq"):
            continue
        if k in updates:
            links.append(
                PortRef(
                    k,
                    "controller",
                    "state_after." + updates[k],
                    q["unit"],
                    "after_execution",
                    0,
                    "digital_after",
                )
            )
        else:
            links.append(
                PortRef(
                    k, "controller", "equation." + k, q["unit"], "execution", 0, "digital_equation"
                )
            )
    # Already verified raw fields. Check digital before/after semantics explicitly:
    # these are sampled execution records, never physical plant state or endpoints.
    for k, row in enumerate(cr):
        require(
            all(
                row[ci["state_after." + name]] == row[ci["equation." + eq]]
                and row[ci["state_before." + name]]
                == (cr[k - 1][ci["state_after." + name]] if k else d["states"][name]["initial"])
                for name, eq in d["updates"].items()
            )
            and all(row[ci[a]] == nr[k][ni[b]] for a, b in pairs)
            and nr[k][ni["tripped"]] == 0
            and all(
                nr[k][ni["observer_" + ax + "_v"]] == nr[k][ni["applied_" + ax + "_v"]]
                for ax in "dq"
            ),
            "LC digital state/physical source epoch or stop differs",
        )
    streams = (
        StreamRef(
            "native",
            p["case"],
            p["native_stream_sha"],
            tuple(native.items()),
            240,
            p["period"],
            "interval_end",
        ),
        StreamRef(
            "controller",
            p["case"],
            p["controller_trace_sha"],
            tuple(cu.items()),
            240,
            p["period"],
            "digital_execution",
        ),
    )
    ref = CaseRef(
        p["case"],
        p["model_sha"],
        receipt["source_manifest_sha256"],
        p["ledger_sha"],
        conf_sha,
        streams,
        tuple(links),
    )
    validate_case(ref, ref, symbols)
    # Use already loaded rows. No extra source/raw acquisition, no path in output.
    return dict(
        ref=ref,
        desc=d,
        native=[dict(zip(ncols, row, strict=True)) for row in nr],
        controller=[dict(zip(ccols, row, strict=True)) for row in cr],
    )


def _render_lc_links(p):
    from tools.workbench.paper_hinkkanen_evidence import _chart
    from tools.workbench.paper_port_links import model_sections, validate_local_html

    ref, desc = p["ref"], p["desc"]
    prefix = "lc-table-zp-ports-"
    target = {q.symbol: prefix + q.symbol for q in ref.ports}
    param = {k: prefix + "param-" + k for k in desc["parameters"]}
    target.update(param)
    out = [
        f'<section class="panel" id="{prefix}top"><h5>三层定位 · LC table_zp</h5>',
        "<p>限定同一经确认生成模型的已记录工况。源转写与原论文不等同；"
        "不推断真实物理拓扑。数字状态与原生物理电流分开。</p>",
        f"<p>模型 <code>{_h(ref.model)}</code>；源清单 <code>{_h(ref.source_manifest)}</code>；"
        f"原生账本 <code>{_h(ref.ledger)}</code>；"
        f"确认账本 <code>{_h(ref.confirmation)}</code>。</p>",
        "<p>240 行/240 物理区间，Ts=100µs；末原生采样 23.9ms，"
        "末区间终点 24ms 不当作 23.9ms 样本。数字 before/after 是同次执行，"
        "after 不是物理 k+1 传感器。发出命令下一拍 FIFO 加载，限幅后才施加；"
        "独立 digital equations 并非测量。停止/两拍/其他case不能承接此确认。</p>",
    ]
    for stream_ref in ref.streams:
        out.append(f"<p>{_h(stream_ref.id)} 记录摘要 <code>{_h(stream_ref.digest)}</code>。</p>")
    out.extend(model_sections(desc, target, param))
    groups = {}
    for q in ref.ports:
        key = (q.stream, q.epoch, q.unit)
        groups.setdefault(key, []).append(q)
    ids = {}
    charts = []
    colors = ("nominal", "printed", "half", "double", "old_angle", "no_delay")
    for key, values in groups.items():
        stream, epoch, unit = key
        for offset in range(0, len(values), len(colors)):
            subset = values[offset : offset + len(colors)]
            ident = prefix + f"curve-{len(charts)}"
            charts.append((ident, stream, epoch, unit, subset))
            for q in subset:
                ids[q.symbol] = ident
    out.append("</dl><h6>3. 端口 · 同工况记录字段、单位与执行时序</h6><table><tbody>")
    for q in ref.ports:
        out.append(
            f'<tr id="{target[q.symbol]}"><td>{_h(q.symbol)}</td>'
            f'<td><a href="#{ids[q.symbol]}">{_h(q.stream)}.{_h(q.column)}</a></td>'
            f"<td>{_h(q.unit)}</td><td>{_h(q.role)} / {_h(q.epoch)}</td></tr>"
        )
    out.append("</tbody></table>")
    for ident, stream, epoch, unit, values in charts:
        series = [
            (color, q.column, [(r["time_s"], r[q.column]) for r in p[stream]])
            for color, q in zip(colors[: len(values)], values, strict=True)
        ]
        out.append(f'<div id="{ident}"><h6>{_h(stream)} · {_h(epoch)} · {_h(unit)}</h6>')
        out.append(
            _chart(series, label=f"LC {stream} {epoch} {unit}", axis=f"{stream} {epoch}", unit=unit)
        )
        back = " · ".join(f'<a href="#{target[q.symbol]}">{_h(q.symbol)}</a>' for q in values)
        out.append(f'<p>曲线反查：{back} · <a href="#{prefix}top">回到模型</a></p></div>')
    return validate_local_html("".join(out) + "</section>")


def _h(value):
    return escape(str(value), quote=True)


def render_local_lc(p):
    """Derived geometry and bounded model metadata; no raw source or CSV embedding."""
    desc, series = p["desc"], p["series"]
    low = min(min(q, r) for _, q, r in series)
    high = max(max(q, r) for _, q, r in series)
    span = high - low or 1.0
    time_span = series[-1][0] - series[0][0] or 1.0

    def points(column):
        return " ".join(
            f"{20 + 560 * (r[0] - series[0][0]) / time_span:.3f},"
            f"{130 - 110 * (r[column] - low) / span:.3f}"
            for r in series
        )

    rows = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · 已核对选定工况文件</h4>",
        "<p>仅核对已记录的合成 LC 工况；未执行实验或验证其他工况文件。"
        "原论文、历史四门槛及硬件状态不变。此页仅供授权本地查看。</p>",
        "<dl>",
        f"<dt>工况</dt><dd>{_h(p['case'])} · {_h(p['status'])}</dd>",
        f"<dt>实际记录</dt><dd>{p['count']} ticks · {_h(p['period'])} s</dd>",
        f"<dt>账本摘要</dt><dd><code>{_h(p['ledger_sha'])}</code></dd>",
        f"<dt>模型摘要</dt><dd><code>{_h(p['model_sha'])}</code></dd>",
        f"<dt>控制轨迹摘要</dt><dd><code>{_h(p['controller_trace_sha'])}</code></dd>",
        f"<dt>原生流摘要</dt><dd><code>{_h(p['native_stream_sha'])}</code></dd>",
        "</dl>",
        "<h4>结构 · 已记录的控制器 → 方程子节点</h4>",
        f"<p><code>{_h(desc['id'])}</code> · {_h(desc['state_update'])}</p>",
        "<p>原生流是单独记录节点，不推断未验证的连线。</p><details>",
        "<summary>控制方程与参数（来源绑定的生成模型）</summary><ul>",
    ]
    for eq in desc["equations"]:
        rows.append(f"<li><code>{_h(eq['name'])} = {_h(eq['expr'])}</code> ({_h(eq['unit'])})</li>")
    rows.append("</ul><dl>")
    for name, value in desc["parameters"].items():
        rows.append(f"<dt>{_h(name)}</dt><dd>{_h(value['value'])} {_h(value['unit'])}</dd>")
    rows.extend(
        [
            "</dl></details><h4>实验 · 同一采样时刻的 q 电流与参考</h4>",
            f"<p>{_h(p['semantics'])}</p>",
            '<svg viewBox="0 0 600 150" width="100%" role="img" '
            'aria-label="recorded q current and reference; derived chart only">',
            '<rect x="20" y="20" width="560" height="110" fill="none" stroke="#c7d8d7"/>',
            f'<polyline points="{points(2)}" fill="none" stroke="#a65b18" '
            'stroke-width="2" stroke-dasharray="4 3"/>',
            f'<polyline points="{points(1)}" fill="none" stroke="#175f59" stroke-width="2"/>',
            "</svg>",
            f"<p>绿线 iq_a，橙虚线 ref_q_a。采样时间范围 "
            f"{_h(series[0][0])}–{_h(series[-1][0])} s，"
            f"显示纵向范围 {_h(low)}–{_h(high)} A。</p>",
            f"<p>末行采样 q 电流 {_h(p['final_q_sample'])} A；"
            f"同一末行的区间末端 q 电流 {_h(p['final_q_end'])} A（不同时间平面）。</p>",
            "<details><summary>实际记录信号与单位</summary><dl>",
        ]
    )
    for col, unit in p["units"].items():
        rows.append(f"<dt>{_h(col)}</dt><dd>{_h(unit)}</dd>")
    rows.append("</dl></details>")
    if "port_links" in p:
        rows.append(_render_lc_links(p["port_links"]))
    rows.append("</div>")
    return "".join(rows)
