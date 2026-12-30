"""Private source-confirmed Hinkkanen design evidence, recorded streams only."""

import csv
import io
import math
from pathlib import Path

from benchmarks import paper_study_hinkkanen as h
from tools.workbench.paper_lc_evidence import SHA, _digest, _file, _h, require

DOI = h.DOI
ENTRY = "benchmarks/reproduce_hinkkanen.py"
ENTRY_SHA = "3dc8b4f7d663060b778ab0bf6c809beb006173f8f361d34ce8e44af4261866e3"
ADAPTER = "benchmarks/paper_study_hinkkanen.py"
ADAPTER_SHA = "2c01ee49630b8f019692fe22ae8d903e86c2425be26fecab93a2e14db4417917"
ROOT = Path(__file__).resolve().parents[2]
LABELS = {
    "nominal": "标称推导",
    "printed": "附录舍入参数",
    "half": "Lq ×0.5",
    "double": "Lq ×2",
    "old_angle": "错误旧角度",
    "no_delay": "错误无延迟",
    "target": "Eq32 解析目标",
}
COLORS = {
    "nominal": "#176e67",
    "printed": "#8a6396",
    "half": "#185baf",
    "double": "#b76816",
    "old_angle": "#ad312f",
    "no_delay": "#7b4196",
    "target": "#565f6a",
    "reference": "#606c75",
}


def _checked(root, relative, tree):
    require(relative in tree, "unbound Hinkkanen view artifact")
    raw = _file(root, relative).read_bytes()
    identity = tree[relative]
    require(
        _digest(raw) == identity["sha256"] and len(raw) == identity["bytes"],
        "Hinkkanen evidence changed during selected projection",
    )
    return raw


def _stream(root, prefix, key, info, tree):
    name = prefix + "streams/" + key + ".csv"
    raw = _checked(root, name, tree)
    require(_digest(raw) == info["csv_sha256"], "Hinkkanen native trace identity differs")
    reader = csv.reader(io.StringIO(raw.decode(), newline=""), strict=True)
    columns = next(reader, None)
    require(columns == info["columns"], "Hinkkanen recorded stream fields differ")
    data = [[float(x) for x in row] for row in reader]
    require(
        len(data) == info["rows"]
        and all(len(row) == len(columns) and all(math.isfinite(x) for x in row) for row in data)
        and all(row[0] == k * 0.0005 for k, row in enumerate(data)),
        "Hinkkanen native sample count/clock differs",
    )
    idx = {name: i for i, name in enumerate(columns)}
    names = (
        ("time_s", "id_a", "iq_a")
        if key == "target"
        else (
            "time_s",
            "rd_a",
            "rq_a",
            "id_a",
            "iq_a",
            "cmd_d_v",
            "cmd_q_v",
            "sum_d_a",
            "sum_q_a",
            "held_alpha_v",
            "held_beta_v",
            "applied_d_v",
            "applied_q_v",
        )
    )
    require(set(names) <= idx.keys(), "Hinkkanen recorded plot ports missing")
    return [dict((name, row[idx[name]]) for name in names) for row in data]


def load_hinkkanen_projection(root, ledger_sha, design, catalog_row, *, port_case=None):
    """Verify actual model confirmations, ledger, source and raw streams without new native run."""
    require(
        isinstance(ledger_sha, str) and SHA.fullmatch(ledger_sha),
        "previously trusted lowercase Hinkkanen ledger SHA-256 required",
    )
    require(design in h.CASES, "unknown Hinkkanen design")
    require(type(catalog_row) is dict, "canonical Hinkkanen catalog row required")
    entry = catalog_row.get("entrypoint")
    require(
        catalog_row.get("doi") == DOI
        and catalog_row.get("input_policy") == "bundled"
        and type(entry) is dict
        and entry.get("path") == ENTRY
        and entry.get("sha256") == ENTRY_SHA,
        "catalog does not bind reviewed Hinkkanen entrypoint",
    )
    require(
        Path(h.__file__).resolve() == ROOT / ADAPTER
        and _digest(_file(ROOT, ADAPTER).read_bytes()) == ADAPTER_SHA,
        "reviewed Hinkkanen verification adapter differs",
    )
    # Existing independent review imports SciPy; do not silently substitute
    # an alternate waveform/ledger verifier in its absence.
    try:
        from benchmarks import hinkkanen_review as review
        from benchmarks import reproduce_hinkkanen as bench
    except ImportError as exc:
        raise ValueError(
            "Hinkkanen existing evidence review dependencies required (SciPy)"
        ) from exc

    h._pin_sources(bench, review)
    root = Path(root).absolute()
    require(root.resolve() == root and root.is_dir(), "linked or invalid Hinkkanen evidence root")
    number = int(design[-1])
    summary, tree = h._evidence(root, number, review, ledger_sha)
    prefix = f"d{number}/"
    import json

    evidence = json.loads(_checked(root, prefix + "evidence.json", tree))
    view = json.loads(_checked(root, prefix + "view.json", tree))
    desired = ("nominal", "printed", "half", "double") if number == 4 else ("nominal", "printed")
    traces = {key: _stream(root, prefix, key, evidence["streams"][key], tree) for key in desired}
    negatives = {}
    if number == 4:
        for key in ("old_angle", "no_delay", "target"):
            negatives[key] = _stream(root, prefix, key, evidence["streams"][key], tree)
        require(
            all(len(negatives[key]) == 45 for key in ("old_angle", "no_delay"))
            and len(negatives["target"]) == 321,
            "Hinkkanen negative/analytic target clock differs",
        )
    require(
        all(len(trace) == 321 and trace[-1]["time_s"] == 0.16 for trace in traces.values()),
        "Hinkkanen actual endpoint sample differs",
    )
    refs = bench.requests()
    for data in (
        *traces.values(),
        *(negatives[k] for k in ("old_angle", "no_delay") if k in negatives),
    ):
        require(
            all((r["rd_a"], r["rq_a"]) == tuple(refs[k]) for k, r in enumerate(data)),
            "Hinkkanen source reference schedule differs",
        )
    if number == 4:
        expected_target = bench.desired(refs)
        require(
            all(
                (r["id_a"], r["iq_a"]) == tuple(expected_target[k])
                for k, r in enumerate(negatives["target"])
            ),
            "Hinkkanen recorded analytical target differs",
        )
    projection = dict(
        design=design,
        ledger_sha=ledger_sha,
        code_sha=ENTRY_SHA,
        adapter_sha=ADAPTER_SHA,
        source_sha=h.SOURCE,
        source_queue_sha=h.QUEUE_SHA,
        summary=summary,
        models=view["models"],
        traces=traces,
        timing_negatives=negatives,
    )

    if port_case is not None:
        from tools.workbench.paper_hinkkanen_port_links import CASES, build_port_links

        require(port_case in CASES[design], "unreviewed Hinkkanen link case")
        model = json.loads(_checked(root, prefix + port_case + "/model.json", tree))
        projection["port_links"] = build_port_links(
            projection, port_case, model, evidence["streams"][port_case]
        )
    return projection


def _chart(series, *, label, axis, unit="A"):
    """Derived SVG geometry of actual recorded samples, not embedded raw CSV."""
    low = min(r[1] for _, _, values in series for r in values)
    high = max(r[1] for _, _, values in series for r in values)
    end = max(r[0] for _, _, values in series for r in values)
    span = high - low or 1.0
    parts = [
        f'<svg viewBox="0 0 600 160" width="100%" role="img" aria-label="{_h(label)}">',
        '<rect x="20" y="20" width="560" height="120" fill="none" stroke="#c7d8d7"/>',
    ]
    for key, _, values in series:
        points = " ".join(
            f"{20 + 560 * t / end:.3f},{140 - 120 * (v - low) / span:.3f}" for t, v in values
        )
        dash = ' stroke-dasharray="4 3"' if key in ("reference", "target") else ""
        parts.append(
            f'<polyline points="{points}" fill="none" stroke="{COLORS[key]}" '
            f'stroke-width="1.7"{dash}/>'
        )
    parts.append("</svg>")
    legend = "；".join(
        f'<span style="color:{COLORS[key]}">{_h(name)}</span>' for key, name, _ in series
    )
    parts.append(
        f"<p>{legend}。{_h(axis)} 采样值，0–{end:.4f} s，"
        f"纵向范围 {low:.4f}–{high:.4f} {_h(unit)}。</p>"
    )
    return "".join(parts)


def render_local_hinkkanen(p):
    s = p["summary"]
    design = p["design"]
    pieces = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        f"<h4>操作者本地证据 · Hinkkanen {_h(design)}</h4>",
        "<p>核对实际已存档的来源转写、控制模型确认账本、原生工况账本及信号。"
        "重新检查现有控制器方程/采样记录，不重新积分原生电机。"
        "来源为已审核 Aalto 手稿的转写，不是本次核验原始论文 PDF。"
        "固定速、零永磁磁链、未饱和 SyRM 电气投影；200 Hz 电气转动、2 kHz 采样、"
        "100 Hz 为设计带宽而非实际扫频结果。"
        "无真实母线限幅、PWM、自由机械动态或硬件验证。原论文与历史验收状态不变。</p>",
        "<dl>",
    ]
    for label, key in (
        ("实际原生账本", "ledger_sha"),
        ("审核执行代码", "code_sha"),
        ("审核核验适配器", "adapter_sha"),
        ("来源转写", "source_sha"),
        ("元数据队列", "source_queue_sha"),
    ):
        pieces.append(f"<dt>{label}摘要</dt><dd><code>{_h(p[key])}</code></dd>")
    pieces.append(
        f"<dt>工况与状态</dt><dd>{s['actual_case_count']} 个主工况；"
        f"{s['native_interval_count']} 个原生区间；{_h(s['status'])}</dd>"
        f"<dt>原生文件集合</dt><dd>{s['artifact_count']} 文件；"
        f"<code>{_h(s['artifact_inventory_sha256'])}</code></dd>"
        f"<dt>附录 B 最大参数偏差</dt><dd>{s['appendix_b_max_discrepancy_pu']:.9f} pu</dd>"
        "</dl>"
    )
    if design == "design2":
        pieces.append(
            "<p><strong>保留失败：</strong>原生递推可独立复核，但附录 B 舍入参数与"
            "公式设计存在差异。1.258217 pu 量级差异不是硬件误差或已修正论文。"
            "核验该失败账本不意味着论文通过。</p>"
        )
    else:
        pieces.append(
            "<p>主工况局部组件核验通过；保留半倍/双倍 Lq 与两种错误时序见证，"
            "不等同正式闭环准入。</p>"
        )
    pieces.append("<h5>实际控制结构与确认账本</h5><dl>")
    for name, value in s["confirmations"].items():
        pieces.append(
            f"<dt>{_h(name)} · {_h(value['model_confirmation'])}</dt>"
            f"<dd>生成模型 <code>{_h(value['model_sha256'])}</code><br>"
            f"确认账本 <code>{_h(value['ledger_object_sha256'])}</code></dd>"
        )
    pieces.append("</dl><details><summary>已确认的 Eq24 实际方程节点</summary>")
    for key, desc in sorted(p["models"].items()):
        pieces.append(f"<p><code>{_h(key)}</code>；{_h(desc['state_update'])}</p><ul>")
        for eq in desc["equations"]:
            pieces.append(
                f"<li><code>{_h(eq['name'])} = {_h(eq['expr'])}</code> ({_h(eq['unit'])})</li>"
            )
        pieces.append("</ul>")
    pieces.append(
        "</details><h5>主工况 · 实际 321 行采样 / 320 个区间</h5>"
        "<table><thead><tr><th>工况</th><th>实际 Lq (H)</th>"
        "<th>独立参考最大电流差 (A)</th><th>细分积分最大差 (A)</th>"
        "</tr></thead><tbody>"
    )
    for c in s["cases"]:
        pieces.append(
            f'<tr><th scope="row">{_h(LABELS[c["case"]])}</th>'
            f"<td>{c['lq_actual_h']:.7f}</td><td>{c['max_current_error_a']:.3e}</td>"
            f"<td>{c['fine_error_a']:.3e}</td></tr>"
        )
    pieces.append("</tbody></table>")
    for axis in ("d", "q"):
        cols = ("r" + axis + "_a", "i" + axis + "_a")
        reference = [(r["time_s"], r[cols[0]]) for r in p["traces"]["nominal"]]
        series = [("reference", "输入参考", reference)]
        series += [
            (key, LABELS[key], [(r["time_s"], r[cols[1]]) for r in data])
            for key, data in p["traces"].items()
        ]
        pieces.append(
            _chart(series, label=f"actual {axis}-axis recorded current", axis=axis + " 轴电流")
        )
    pieces.append(
        "<h5>采样与加载时序 · 0.5 ms</h5>"
        "<p>主工况第 k 行采样电流和旧积分和，施加 k−1 的 αβ 保持电压，"
        "本行所发 dq 命令在 k+1 施加。第320行是0.160 s观察端点，"
        "没有随后一个物理区间。以下为标称实际记录，而非重建占空比。</p>"
        "<table><thead><tr><th>k / t(ms)</th><th>rd (A)</th><th>id (A)</th>"
        "<th>旧积分 d (A)</th><th>保持 α / β (V)</th><th>发出 d / q (V)</th>"
        "</tr></thead><tbody>"
    )
    for k in (40, 41, 42, 320):
        r = p["traces"]["nominal"][k]
        pieces.append(
            f"<tr><th>{k} / {r['time_s'] * 1000:.1f}</th><td>{r['rd_a']:.6f}</td>"
            f"<td>{r['id_a']:.6f}</td><td>{r['sum_d_a']:.6f}</td>"
            f"<td>{r['held_alpha_v']:.6f} / {r['held_beta_v']:.6f}</td>"
            f"<td>{r['cmd_d_v']:.6f} / {r['cmd_q_v']:.6f}</td></tr>"
        )
    pieces.append("</tbody></table>")
    if design == "design4":
        pieces.append(
            "<h5>负例 · 45 行早期采样（不扩充至完整工况）</h5>"
            "<p>错误旧角度与错误无延迟实际记录止于 k=44 / 22 ms。"
            "Eq32 为已记录的分析目标，非测量电流；仅显示同一早期窗口。</p>"
        )
        for fault in s["timing_negative_streams"]:
            pieces.append(
                f"<p>{_h(LABELS[fault['case']])}：{fault['recorded_samples']} 行，"
                f"对 Eq32 最大差 {fault['independent_eq32_error_a']:.6f} A。</p>"
            )
        for axis in ("d", "q"):
            col = "i" + axis + "_a"
            series = [
                (
                    "target",
                    LABELS["target"],
                    [(r["time_s"], r[col]) for r in p["timing_negatives"]["target"][:45]],
                )
            ]
            series.append(
                (
                    "nominal",
                    LABELS["nominal"],
                    [(r["time_s"], r[col]) for r in p["traces"]["nominal"][:45]],
                )
            )
            for key in ("old_angle", "no_delay"):
                series.append(
                    (key, LABELS[key], [(r["time_s"], r[col]) for r in p["timing_negatives"][key]])
                )
            pieces.append(
                _chart(
                    series, label=f"actual early {axis}-axis timing negative", axis=axis + " 轴电流"
                )
            )
    if "port_links" in p:
        from tools.workbench.paper_hinkkanen_port_links import render_port_links

        pieces.append(render_port_links(p["port_links"], _chart))
    pieces.append("</div>")
    return "".join(pieces)
