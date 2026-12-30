"""Read-only private projection of reviewed MTPA Fig8/9 native standstill evidence."""

import argparse
import json
import math
import os
from html import escape
from pathlib import Path

import numpy as np

from benchmarks import mtpa_standstill_id as source
from tools.workbench.paper_lc_evidence import _digest, _file, require

RECEIPT_SHA = "ef635225983cc7d3ed20ff8c13e7a7c642d5f61f5fb9568c1ad4fb7fdbc6480d"
RESULT_SHA = "10a706766cde311625edf75838a2d66722d3474064e5fdfa74f2e21071548e7f"
ENTRY = "benchmarks/mtpa_standstill_id.py"
ENTRY_SHA = "dc33a3c72ad16b4b0bfffde59c07a999a64bd69c5737a46a46d3d5f7f55f3779"
CASES = (
    ("pulse", "identified", 1, 0, 0.5),
    ("pulse", "identified", -1, 0, 0.5),
    ("pulse", "nominal", -1, 0, 0.5),
    ("sine", "identified", 1, 0, 0.5),
    ("sine", "identified", -1, 0, 0.5),
    ("sine", "identified", -1, 1, 0.5),
    ("sine", "identified", -1, 0, 1.0),
    ("sine", "nominal", -1, 0, 0.5),
)
LABELS = (
    ("辨识 R/L；印刷正号", "#b64a1a"),
    ("辨识 R/L；反向符号", "#18685c"),
    ("标称 R/L；反向符号", "#365eb6"),
    ("辨识 R/L；印刷正号 0.5A", "#b64a1a"),
    ("辨识 R/L；反向符号 0.5A", "#18685c"),
    ("反向符号；指令延迟 1 拍", "#365eb6"),
    ("反向符号；图注 1A", "#7f51ad"),
    ("标称 R/L；反向符号 0.5A", "#75621d"),
)


def canonical(raw):
    def unique(items):
        obj = {}
        for k, v in items:
            require(k not in obj, "duplicate MTPA JSON key")
            obj[k] = v
        return obj

    x = json.loads(raw, object_pairs_hook=unique)
    require(type(x) is dict and source.encode(x) == raw, "noncanonical MTPA JSON")
    return x


def load_mtpa_standstill_projection(root, receipt_sha=RECEIPT_SHA):
    require(receipt_sha == RECEIPT_SHA, "untrusted MTPA receipt")
    root = Path(os.path.abspath(root))
    raw = _file(root, "receipt.json").read_bytes()
    require(_digest(raw) == receipt_sha, "MTPA receipt SHA mismatch")
    r = canonical(raw)
    require(
        r == {"bytes": 1001631, "pdf_sha256": source.PDF_SHA, "result_sha256": RESULT_SHA},
        "MTPA source/result receipt mismatch",
    )
    raw = _file(root, "result.json").read_bytes()
    require(len(raw) == r["bytes"] and _digest(raw) == RESULT_SHA, "MTPA result SHA/size mismatch")
    obj = canonical(raw)
    require(
        Path(source.__file__).resolve() == (source.ROOT / ENTRY).resolve()
        and _digest(_file(source.ROOT, ENTRY).read_bytes()) == ENTRY_SHA
        and obj["core_sha256"] == source.CORE
        and all(_digest(_file(source.ROOT, f).read_bytes()) == h for f, h in source.CORE.items()),
        "MTPA canonical entry/core identity differs",
    )
    require(
        obj["doi"] == source.DOI
        and obj["pdf_sha256"] == source.PDF_SHA
        and obj["pdf_bytes"] == source.PDF_BYTES
        and obj["clock_s"] == source.DT
        and obj["bus_v"] == source.BUS
        and obj["engineering_pi_bandwidth_rad_s"] == source.BW
        and obj["scientific_acceptance"] is False
        and obj["hardware_acceptance"] is False
        and obj["reported_crossing"] == source.reported_crossing(),
        "MTPA exact source/gate mismatch",
    )
    guards = obj["source_ink"]["plateaus"]
    for name in ("minus1", "minus2"):
        lo, hi = guards[name]["range_v"]
        require(lo < hi < 0 and len(guards[name]["variants"]) == 3, "MTPA source aperture mismatch")
    traces = {}
    summaries = {}
    require(len(obj["runs"]) == 8, "MTPA branch inventory differs")
    for n, (a, case) in enumerate(zip(obj["runs"], CASES, strict=True)):
        require(
            tuple(a[k] for k in ("case", "plant", "polarity", "command_delay_ticks", "amplitude_a"))
            == case,
            "MTPA case identity differs",
        )
        pulse = case[0] == "pulse"
        rows = a["trace"]["samples"]
        require(
            a["trace"]["columns"] == list(source.COLS)
            and a["retained_rows"] == len(rows) == (271 if pulse else 400)
            and a["ticks"] == (150000 if pulse else 2400),
            "MTPA retained trace shape differs",
        )
        prev = -1
        for row in rows:
            require(
                len(row) == len(source.COLS)
                and all(type(v) in (int, float) and math.isfinite(v) for v in row)
                and type(row[0]) is int
                and prev < row[0] < a["ticks"]
                and abs(row[1] - row[0] * source.DT) < 1e-13
                and row[7] in (-4.0, 0.0, 4.0)
                and row[11] in (0, 1),
                "MTPA retained clock/port differs",
            )
            prev = row[0]
        require(
            rows[0][0] == (0 if pulse else 2000) and rows[-1][0] == a["ticks"] - 1,
            "MTPA retained endpoint differs",
        )
        if pulse:
            expected = [
                guards[name]["range_v"][0] <= v <= guards[name]["range_v"][1]
                for name, v in zip(("minus1", "minus2"), a["plateau_command_v"], strict=True)
            ]
            require(
                expected == a["source_voltage_plateau_in_guard"], "MTPA aperture verdict differs"
            )
            er, ev = source.estimate_steady(
                a["plateau_id_a"][0],
                a["plateau_command_v"][0],
                a["plateau_id_a"][1],
                a["plateau_command_v"][1],
            )
            require(
                er == a["estimated_r_ohm"] and ev == a["estimated_signed_vdead_v"],
                "MTPA plateau estimator mismatch",
            )
        else:
            x = np.asarray(rows)
            theta = math.tau * 100 * x[:, 1]
            X = np.column_stack((np.sin(theta), np.cos(theta), np.ones(len(x))))
            c = np.linalg.lstsq(X, x[:, 3], rcond=None)[0]
            require(
                abs(float(np.hypot(*c[:2])) - a["measured_fundamental_a"]) < 1e-12
                and abs(
                    float(np.sqrt(np.mean((x[:, 3] - X @ c) ** 2)))
                    - a["harmonic_fit_residual_rms_a"]
                )
                < 1e-12,
                "MTPA independently recomputed retained sine metrics differ",
            )
            require(
                len(a["source_downward_zero_windows"]) == 4, "MTPA zero crossing inventory differs"
            )
        traces[n] = [(r[1], r[2], r[3], r[5], r[8]) for r in rows]
        summaries[n] = {k: v for k, v in a.items() if k != "trace"}
    require(
        sum(a["ticks"] for a in summaries.values()) == 462000
        and sum(len(r) for r in traces.values()) == 2813,
        "MTPA total evidence count differs",
    )
    return {
        "source_sha": source.PDF_SHA,
        "receipt_sha": RECEIPT_SHA,
        "result_sha": RESULT_SHA,
        "entry_sha": ENTRY_SHA,
        "ink": obj["source_ink"],
        "crossing": obj["reported_crossing"],
        "series": traces,
        "summaries": summaries,
    }


def _plot(p, indices, index, lo, hi, begin, end, title, events=()):
    left, right, top, bottom = 60, 704, 19, 238
    out = [
        f'<svg viewBox="0 0 720 275" width="100%" role="img" aria-label="{escape(title)}">'
        f"<title>{escape(title)}</title>"
    ]

    def xy(t, y):
        return left + (right - left) * (t - begin) / (end - begin), bottom - (bottom - top) * (
            y - lo
        ) / (hi - lo)

    for yv in (lo, 0.0, hi):
        _, y = xy(begin, yv)
        out.append(
            f'<line x1="{left}" x2="{right}" y1="{y:.2f}" y2="{y:.2f}" '
            'stroke="#d5dfe7" stroke-dasharray="3 4"/>'
        )
        out.append(
            f'<text x="{left - 5}" y="{y + 4:.2f}" text-anchor="end" font-size="11">{yv:g}</text>'
        )
    for t in (begin, (begin + end) / 2, end):
        x, _ = xy(t, lo)
        out.append(
            f'<text x="{x:.2f}" y="{bottom + 16}" text-anchor="middle" font-size="11">{t:g}s</text>'
        )
    for t in events:
        x, _ = xy(t, lo)
        out.append(
            f'<line x1="{x:.2f}" x2="{x:.2f}" y1="{top}" y2="{bottom}" '
            'stroke="#77838b" stroke-dasharray="5 4"/>'
        )
    for n in indices:
        color = LABELS[n][1]
        out.append(f'<g data-case="{n}" fill="{color}">')
        for row in p["series"][n]:
            t, v = row[0], row[index]
            require(begin <= t <= end and lo <= v <= hi, "MTPA plotted value out of frame")
            x, y = xy(t, v)
            out.append(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="1.1"/>')
        out.append("</g>")
    out.append(f'<line x1="{left}" x2="{right}" y1="{bottom}" y2="{bottom}" stroke="#526879"/>')
    out.append(
        f'<text x="{left}" y="270" font-size="11">{escape(title)} · '
        "仅保留样本点，未连线/未插值</text></svg>"
    )
    return "".join(out)


def _span(rows, key):
    vals = [r[key] for r in rows]
    return f"{min(vals):.3f}–{max(vals):.3f}"


def render_local_mtpa_standstill(p):
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Motor 1 Fig.8/9 静止参数辨识</h4>",
        "<p><strong>450,000 脉冲 + 12,000 正弦实际原生计算拍</strong>，"
        "8 个条件分支，保留 2,813 行。此页核验固定收据及本地结果，不重跑仿真或作者波形。</p>",
        "<p>原文图读脉冲 0–4 s 零、4–9 s −1 A、9–14 s −2 A、14–15 s 零，"
        "40 V、100 μs。辨识 R=.84 Ω / Ld=26.24 mH；标称 R=.78 Ω / Ld=24.1 mH。"
        "锁定速度与角度，工程 PI 带宽 500 Hz（未辨识作者增益）；"
        "正弦条件沿用 40 V 为假设，另比较 1 拍延迟。±.454 V 是乘 Dd 的有符号系数，"
        "不是已独立量测的逆变器模型。原文 PI/PWM/采样及通道符号未知。</p><dl>",
    ]
    for label, key in (
        ("源 PDF SHA-256", "source_sha"),
        ("可信收据 SHA-256", "receipt_sha"),
        ("结果 SHA-256", "result_sha"),
        ("基准代码 SHA-256", "entry_sha"),
    ):
        parts.append(f"<dt>{label}</dt><dd><code>{escape(p[key])}</code></dd>")
    guards = p["ink"]["plateaus"]
    parts.extend(
        [
            "</dl><h4>Fig.8 原图电压范围 vs 原生条件计算（V）</h4>",
            "<p>精确出版 PDF 第9页、300dpi、蓝色线迹 3 阈值与坐标/线迹 ±2 像素，"
            "只取 5–8 s 及 10–13 s 内部平台。以下为图读范围，非作者原始采样。</p>",
            '<div class="scroll"><table><thead><tr><th>分支</th><th>−1 A 指令</th>'
            "<th>−2 A 指令</th><th>两平台图读</th><th>估计 R Ω</th>"
            "<th>有符号 Vdead V</th><th>电压限幅拍</th></tr></thead><tbody>",
            f"<tr><th>Fig.8 显示范围</th><td>{guards['minus1']['range_v'][0]:.3f}–"
            f"{guards['minus1']['range_v'][1]:.3f}</td><td>{guards['minus2']['range_v'][0]:.3f}–"
            f"{guards['minus2']['range_v'][1]:.3f}</td><td>源图线迹</td><td>—</td><td>—</td><td>—</td></tr>",
        ]
    )
    for n in range(3):
        a = p["summaries"][n]
        guard = " / ".join("内" if b else "外" for b in a["source_voltage_plateau_in_guard"])
        parts.append(
            f"<tr><th>{LABELS[n][0]}</th><td>{a['plateau_command_v'][0]:.3f}</td>"
            f"<td>{a['plateau_command_v'][1]:.3f}</td><td>{guard}</td>"
            f"<td>{a['estimated_r_ohm']:.3f}</td><td>{a['estimated_signed_vdead_v']:.3f}</td>"
            f"<td>{a['clip_ticks']}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table></div>",
            "<p>印刷正号的两平台均排除；反向符号的辨识值和标称值均在范围内。"
            "原图不能单独辨识 R/L，且未确认原作者角度与通道极性；不能据此判定论文错误。</p>",
            '<div class="legend">',
        ]
    )
    for n in range(3):
        label, color = LABELS[n]
        parts.append(f'<span><i style="background:{color}"></i>{label}</span>')
    parts.extend(
        [
            "</div>",
            _plot(p, range(3), 2, -2.2, 0.3, 0.0, 15.0, "脉冲 id (A)", (4.0, 9.0, 14.0)),
            _plot(p, range(3), 3, -25.0, 25.0, 0.0, 15.0, "脉冲 PI 请求 ud (V)", (4.0, 9.0, 14.0)),
            "<p>15 s 连续执行，图仅显示100 ms网格、阶跃附近与终止保留行；"
            "不能从这些稀疏点核查省略行，完整逐拍摘要随结果保存。</p>",
            "<h4>Fig.9 零交叉点：源文符号、幅值与斜率</h4>",
        ]
    )
    c = p["crossing"]
    b = c["branches"]
    parts.extend(
        [
            "<p>原标记 t=.0148 s、id=+.0022 A、峰值 .4722 A、ud* = −9.598 V，下降零交叉；"
            "原文文字 0.5 A，图注 1 A，频率100 Hz。θ=0 的 Dd=+4；"
            "印刷计算用负斜率，3.14 近似。不同符号与幅值解释如下。</p>",
            '<div class="scroll"><table><thead><tr><th>同一源图点的计算解释</th><th>Ld mH</th>'
            "</tr></thead><tbody>",
            f"<tr><th>印刷计算（3.14）</th><td>{b['literal_source_3p14_mh']:.4f}</td></tr>",
            f"<tr><th>精确π及 R·id</th><td>{b['literal_with_resistance_mh']:.4f}</td></tr>",
            f"<tr><th>反向有符号系数</th><td>{b['opposing_signed_mh']:.4f}</td></tr>",
            f"<tr><th>省略畸变项</th><td>{b['omit_distortion_mh']:.4f}</td></tr>",
            f"<tr><th>图注 1A 代入</th><td>{b['caption_1A_literal_mh']:.4f}</td></tr>",
            "</tbody></table></div><h4>原生正弦分支：保留四周期的数值见证</h4>",
            '<div class="scroll"><table><thead><tr><th>分支</th><th>基波幅值 A</th>'
            "<th>正弦残差 RMS A</th><th>拟合斜率估计 mH</th><th>实际差分 mH</th>"
            "<th>错误 Dd mH</th><th>精确保持流逆算 mH</th></tr></thead><tbody>",
        ]
    )
    for n in range(3, 8):
        a = p["summaries"][n]
        w = a["source_downward_zero_windows"]
        parts.append(
            f"<tr><th>{LABELS[n][0]}</th><td>{a['measured_fundamental_a']:.5f}</td>"
            f"<td>{a['harmonic_fit_residual_rms_a']:.5f}</td>"
            f"<td>{_span(w, 'signed_loaded_corrected_mh')}</td>"
            f"<td>{_span(w, 'finite_difference_mh')}</td>"
            f"<td>{_span(w, 'wrong_dd_mh')}</td>"
            f"<td>{a['integral_hold_ld_mh']:.5f}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table></div>",
            "<p>条件反向符号 0.5 A 分支，正弦拟合斜率给出约 15.399 mH，"
            "实际电流差分约 26.282 mH，已知 R 和实际端电压的精确保持流逆算 26.240 mH。"
            "最后一项是条件模型内自洽检查，不是独立辨识真实电机。</p>",
            '<div class="legend">',
        ]
    )
    for n in range(3, 8):
        label, color = LABELS[n]
        parts.append(f'<span><i style="background:{color}"></i>{label}</span>')
    parts.extend(
        [
            "</div>",
            _plot(p, range(3, 8), 2, -1.1, 1.1, 0.2, 0.24, "最终四周期 id (A)"),
            _plot(p, range(3, 8), 4, -25.0, 25.0, 0.2, 0.24, "最终四周期条件实际端电压 ud (V)"),
            "<p>绘图为先前实际保留样本点，不填充省略段或作者曲线。"
            "作者原始数据、PI/PWM/通道极性未恢复；原论文科学复现与独立硬件验收均未完成。</p></div>",
        ]
    )
    return "".join(parts)


def render_page(p):
    return (
        '<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>OEAL · MTPA Fig.8/9</title><style>"
        "body{font:15px/1.6 system-ui,sans-serif;color:#163042;background:#f3f6f9;margin:0}"
        "main{max-width:1060px;margin:auto;padding:16px}.panel{background:white;padding:20px;"
        "border:1px solid #cdd9e1;border-radius:12px}dd{overflow-wrap:anywhere}"
        "dt{font-weight:600}.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;"
        "font-size:13px}td,th{padding:7px;text-align:right;border-bottom:1px solid #c8d5de;"
        "white-space:nowrap}th:first-child{text-align:left}"
        ".legend{display:flex;flex-wrap:wrap;gap:12px;font-size:13px}"
        ".legend i{display:inline-block;width:10px;height:10px;margin-right:5px;border-radius:50%}"
        "svg{display:block;margin:12px 0;border:1px solid #d5dfe7;background:white}"
        "</style><main><h1>OEAL · Motor 1 Fig.8/9</h1>"
        + render_local_mtpa_standstill(p)
        + "</main></html>\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--receipt-sha", default=RECEIPT_SHA)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    page = render_page(load_mtpa_standstill_projection(args.root, args.receipt_sha))
    with args.out.open("x", encoding="utf-8") as f:
        f.write(page)


if __name__ == "__main__":
    main()
