"""Read-only operator-local projection of the actual Liu CTA Test1 native receipt."""

import argparse
import json
import math
import os
from pathlib import Path

from benchmarks import liu_source_test1 as source
from benchmarks.track_e import liu
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = source.DOI
RECEIPT_SHA = "d7df90f4794c900c5c02b26ab8d6c9aa3c76bf5ca53023c2a4e6502722439d6b"
ARCHIVE_SHA = "5162c5e33587da430c0e743a57dec24387cb7f5b86fc2967dbea449d36d387d3"
CASES = ("cta", "standard", "modified", "modified_fig2")
LABELS = {
    "cta": ("CTA-PC", "#18685c"),
    "standard": ("CTA + 标准 STA", "#3b70bd"),
    "modified": ("CTA + 改进 STA（Eq.8 实测 iq）", "#b64a1a"),
    "modified_fig2": ("CTA + 改进 STA（Fig.2 指令 iq 分支）", "#7f51ad"),
}


def _json(raw):
    def unique(items):
        result = {}
        for k, v in items:
            require(k not in result, "duplicate Liu CTA JSON key")
            result[k] = v
        return result

    obj = json.loads(raw, object_pairs_hook=unique)
    require(type(obj) is dict and source.encoded(obj) == raw, "noncanonical Liu CTA JSON")
    return obj


def load_liu_cta_projection(root, receipt_sha=RECEIPT_SHA):
    """Verify the four pinned local artifacts without executing native simulation."""
    require(receipt_sha == RECEIPT_SHA, "untrusted Liu CTA receipt identity")
    root = Path(os.path.abspath(root))
    raw = _file(root, "receipt.json").read_bytes()
    require(_digest(raw) == receipt_sha, "Liu CTA receipt hash differs")
    receipt = _json(raw)
    require(
        receipt["schema"] == "oeal.liu-test1-source-native/1"
        and receipt["doi"] == DOI
        and receipt["source_pdf_sha256"] == source.PDF_SHA
        and receipt["source_pdf_bytes"] == source.PDF_BYTES
        and receipt["source_test"] == "Test1, Fig3/Table4"
        and receipt["native_ticks"] == 8_000_000
        and set(receipt["cases"]) == set(CASES)
        and receipt["averaged_not_switching"] is True
        and receipt["original_numerical_reproduction"] is False
        and receipt["independent_hardware_validation"] is False,
        "Liu CTA source or evidence scope differs",
    )
    require(
        set(receipt["core_sha256"]) == set(source.CORE)
        and all(
            _digest(_file(source.ROOT, p).read_bytes()) == digest
            for p, digest in receipt["core_sha256"].items()
        ),
        "Liu CTA core identity differs",
    )
    series = {}
    table = []
    for name in CASES:
        item = receipt["cases"][name]
        raw = _file(root, name + ".json").read_bytes()
        require(_digest(raw) == item["record_sha256"], "Liu CTA branch record hash differs")
        obj = _json(raw)
        run = obj["native"]
        expected_port = (
            "Fig 2 command"
            if name == "modified_fig2"
            else ("bypass (inactive zero estimate columns)" if name == "cta" else "Eq 8 measured")
        )
        require(
            obj["branch"] == name
            and run["case"] == 1
            and run["controller"] == ("modified" if name == "modified_fig2" else name)
            and run["observer_iq"] == expected_port
            and run["ticks"] == item["ticks"] == 2_000_000
            and run["full_samples_f64le_sha256"] == item["full_grid_digest"]
            and obj["independent_retained_trace"] == source.audit_saved(run),
            "Liu CTA branch or retained trace audit differs",
        )
        expected_peak, expected_settle = liu.TABLES[0][
            ("cta", "standard", "modified").index(run["controller"])
        ]
        require(
            item["published_peak_deg"] == run["published_peak_deg"] == expected_peak
            and item["published_settling_s"] == run["published_settling_s"] == expected_settle
            and item["peak_deg"] == run["post_event_peak_deg"]
            and item["settling_s"] == run["settling_s"]
            and item["peak_current_a"] == run["peak_current_a"]
            and item["peak_abs_q_ref_a"] == run["peak_abs_q_ref_a"]
            and item["above_nominal_current_ticks"] == run["above_nominal_current_ticks"]
            and item["voltage_limited_ticks"] == run["voltage_limited_ticks"]
            and item["peak_error_deg"] == run["peak_diff_deg"]
            and item["settling_error_s"] == run["settling_diff_s"],
            "Liu CTA source versus native metrics differ",
        )
        trace = run["trace"]
        cols = trace["columns"]
        indices = [cols.index(k) for k in ("time_s", "position_error_rad", "id_a", "iq_a")]
        pts = []
        for row in trace["samples"]:
            t, e, d, q = (row[k] for k in indices)
            pts.append((t, abs(math.degrees(e)), math.hypot(d, q)))
        require(
            len(pts) == obj["independent_retained_trace"]["retained_rows"] == 743,
            "Liu CTA sparse trace inventory differs",
        )
        series[name] = pts
        table.append(
            {
                "branch": name,
                "metrics": item,
                "rows": len(pts),
                "audit": obj["independent_retained_trace"],
            }
        )
    return {
        "source_sha": source.PDF_SHA,
        "receipt_sha": receipt_sha,
        "archive_sha": ARCHIVE_SHA,
        "table": table,
        "series": series,
        "native_ticks": receipt["native_ticks"],
        "core_sha256": receipt["core_sha256"],
    }


def _plot(series, index, begin, end, high, ticks, label, limit):
    width, height = 720, 278
    left, right, top, bottom = 62, 704, 20, 235
    out = [
        f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" '
        f'aria-label="{_h(label)}"><title>{_h(label)}</title>'
    ]

    def xy(t, v):
        return left + (right - left) * (t - begin) / (end - begin), bottom - (
            bottom - top
        ) * v / high

    for v in ticks:
        x, y = xy(begin, v)
        out.append(
            f'<line x1="{x:.2f}" x2="{right}" y1="{y:.2f}" y2="{y:.2f}" '
            'stroke="#c8d5de" stroke-dasharray="3 4"/>'
        )
        out.append(
            f'<text x="{left - 7}" y="{y + 4:.2f}" text-anchor="end" font-size="11">{v:g}</text>'
        )
    for t in (begin, (begin + end) / 2, end):
        x, y = xy(t, 0)
        out.append(
            f'<text x="{x:.2f}" y="{y + 17:.2f}" text-anchor="middle" font-size="11">{t:g}s</text>'
        )
    x, _ = xy(8, 0)
    out.append(
        f'<line x1="{x:.2f}" x2="{x:.2f}" y1="{top}" y2="{bottom}" '
        'stroke="#7b8490" stroke-dasharray="5 4"/>'
    )
    out.append(
        f'<text x="{x - 4:.2f}" y="{top + 12}" font-size="11" text-anchor="end">8 s 负载阶跃</text>'
    )
    _, y = xy(begin, limit)
    out.append(
        f'<line x1="{left}" x2="{right}" y1="{y:.2f}" y2="{y:.2f}" '
        'stroke="#a51c30" stroke-dasharray="3 3"/>'
    )
    out.append(
        f'<text x="{right - 4}" y="{max(top + 12, y - 5):.2f}" text-anchor="end" '
        f'font-size="11" fill="#a51c30">{limit:g}</text>'
    )
    for name in CASES:
        color = LABELS[name][1]
        out.append(f'<g data-branch="{name}" fill="{color}">')
        for row in series[name]:
            t, value = row[0], row[index]
            if begin <= t <= end:
                require(0 <= value <= high, "Liu CTA retained sample outside chart bounds")
                x, y = xy(t, value)
                out.append(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="1.35"/>')
        out.append("</g>")
    out.append(f'<line x1="{left}" x2="{right}" y1="{bottom}" y2="{bottom}" stroke="#526879"/>')
    out.append(
        f'<text x="{left}" y="{height - 5}" font-size="11">{_h(label)} · '
        "只显示保留样本点，未连线/未插值</text></svg>"
    )
    return "".join(out)


def render_local_liu_cta(p):
    total = sum(row["rows"] for row in p["table"])
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Liu CTA/STA 位置控制 Test 1</h4>",
        "<p><strong>实际完成 800 万原生计算拍</strong>：四个分支各 200 万拍，"
        "从零状态连续运行 0–10 s，非仅负载局部见证。"
        "本页只核验先前生成的本地凭证及保留样本，未重新执行原生仿真。</p>",
        "<p>原文工况：360°/5 s 正弦位置指令，8 s 负载 0→3 N·m；"
        "J×1.5，磁链×0.9，摩擦×2；采样 5 μs，300 V，500 Hz 电流环。"
        "论文逆变器 10 kHz 开关；本实验采用平均 SVPWM、直接速度、"
        "名义解耦及电压限幅/反算，不是原开关仿真、完整原论文复现或独立硬件验证。</p>",
        "<dl>",
    ]
    for label, key in (
        ("原 PDF SHA-256", "source_sha"),
        ("可信本地运行凭证 SHA-256", "receipt_sha"),
        ("生成结果归档 SHA-256", "archive_sha"),
    ):
        parts.append(f"<dt>{label}</dt><dd><code>{_h(p[key])}</code></dd>")
    parts.extend(
        [
            "</dl><h4>原 Table 4 与 OEAL 全时程计算对照</h4>",
            '<div class="scroll"><table><thead><tr><th>结构/分支</th><th>原峰值 (°)</th>'
            "<th>原生峰值 (°)</th><th>差值 (°)</th><th>原稳定时间 (s)</th>"
            "<th>原生稳定时间 (s)</th><th>差值 (s)</th><th>最大电流 (A)</th>"
            "<th>电压限幅拍</th><th>超过 4 A 拍</th></tr></thead><tbody>",
        ]
    )
    for row in p["table"]:
        m = row["metrics"]
        n = row["branch"]
        values = (
            m["published_peak_deg"],
            m["peak_deg"],
            m["peak_error_deg"],
            m["published_settling_s"],
            m["settling_s"],
            m["settling_error_s"],
            m["peak_current_a"],
            m["voltage_limited_ticks"],
            m["above_nominal_current_ticks"],
        )
        parts.append(
            f'<tr><th><span style="color:{LABELS[n][1]}">●</span> '
            f"{_h(LABELS[n][0])}</th>"
            + "".join(
                f"<td>{v:.5f}</td>" if isinstance(v, float) else f"<td>{_h(v)}</td>" for v in values
            )
            + "</tr>"
        )
    parts.extend(
        [
            "</tbody></table></div>",
            "<p>Fig.2 指令 iq 分支与 Eq.8 实测 iq 分支独立，其原文参照仍是相同 proposed "
            "Table 4 项，并非原文独立的第四组试验。现有 OEAL 三主分支排名与原文相同，"
            "但改进分支峰值和稳定时间差异保留。4 A 是名义额定值，未假定实际保护或限流阈值。</p>",
            f"<h4>实际保留点波形（{total:,} / {p['native_ticks']:,} 拍）</h4>",
            "<p>所有拍参与原生指标与全样本摘要；每分支仅保留 20 ms 网格、"
            "8 s 负载附近连续样本、峰值、最后离开及恢复窗口的证据点和终拍。"
            "点之间未插值，不是原作者波形或完整原生时序；未保留拍的极值不能由本页单独证明。"
            "全样本摘要须重新执行才能再生。</p>",
        ]
    )
    parts.append(
        '<div class="legend">'
        + " ".join(f'<span style="color:{LABELS[n][1]}">● {_h(LABELS[n][0])}</span>' for n in CASES)
        + "</div>"
    )
    parts.append(
        _plot(
            p["series"],
            1,
            7.8,
            10.0,
            14.0,
            (0, 3, 6, 9, 12),
            "位置误差绝对值 (°)，红虚线 ±0.1° 稳定带幅值",
            0.1,
        )
    )
    parts.append(
        _plot(
            p["series"], 2, 0.0, 10.0, 4.25, (0, 1, 2, 3, 4), "dq 电流幅值 (A)，红虚线名义 4 A", 4.0
        )
    )
    parts.extend(
        [
            "<details><summary>逐分支摘要与独立局部残差</summary><dl>",
        ]
    )
    for row in p["table"]:
        m, audit = row["metrics"], row["audit"]
        parts.append(
            f"<dt>{_h(LABELS[row['branch']][0])}</dt><dd>"
            f"全拍摘要 <code>{_h(m['full_grid_digest'])}</code><br>"
            f"保留结果摘要 <code>{_h(m['record_sha256'])}</code><br>"
            f"连续样本对 {audit['contiguous_pairs']}；"
            "各物理量残差独立检查，不能混合作为无量纲综合误差。<ul>"
        )
        for key, val in audit["residual_maxima"].items():
            parts.append(f"<li>{_h(key)}：{val:.3g}</li>")
        parts.append("</ul></dd>")
    parts.extend(
        [
            "</dl></details>",
            "<p>理论门槛：Table 3 a4=50，小于 Eq.10 必要下界 2a2²=1800；"
            "负载阶跃的扰动导数条件亦不成立。故不宣称有限时间收敛证明、原论文科学验收或真机验收。</p>",
            "</div>",
        ]
    )
    return "".join(parts)


def render_page(p):
    return (
        '<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>OEAL · Liu CTA Test 1 原生证据</title><style>"
        "body{font:15px/1.6 system-ui,sans-serif;color:#163042;background:#f3f6f9;margin:0;}"
        "main{max-width:1050px;margin:0 auto;padding:16px;}"
        ".panel{background:white;padding:20px;border:1px solid #cdd9e1;border-radius:12px;}"
        "h4{font-size:1.15em;margin:1.3em 0 .5em;}"
        "dd{margin:0 0 .5em;overflow-wrap:anywhere;}dt{font-weight:600;}"
        ".scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:13px}"
        "td,th{padding:7px;text-align:right;border-bottom:1px solid #c8d5de;white-space:nowrap}"
        "th:first-child{text-align:left}"
        ".legend{display:flex;flex-wrap:wrap;gap:12px;font-size:13px}"
        "svg{display:block;margin:12px 0;border:1px solid #d5dfe7;background:white;}"
        "</style><main><h1>OEAL · Liu CTA Test 1</h1>"
        + render_local_liu_cta(p)
        + "</main></html>\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--receipt-sha", default=RECEIPT_SHA)
    parser.add_argument("--out", type=Path, required=True)
    a = parser.parse_args()
    result = render_page(load_liu_cta_projection(a.root, a.receipt_sha))
    with a.out.open("x", encoding="utf-8") as f:
        f.write(result)


if __name__ == "__main__":
    main()
