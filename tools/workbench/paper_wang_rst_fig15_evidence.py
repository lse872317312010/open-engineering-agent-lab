"""Read-only private projection of the pinned Wang RST Fig14/15 native replay."""

import argparse
import json
import math
import os
from html import escape
from pathlib import Path

import numpy as np

from benchmarks import wang_rst_fig15 as source
from tools.workbench.paper_lc_evidence import _digest, _file, require

RECEIPT_SHA = "215190fc2c88e06cc10605d1b17935bb85e01643f92aab5305120382d72510ac"
RESULT_SHA = "c13941f3bff621aa5876ece553aee8bd90945bcecc602284e8c1d49b481927b8"
RESULT_BYTES = 5544132
ENTRY = "benchmarks/wang_rst_fig15.py"
ENTRY_SHA = "c5ae99003f01cd5b93e1dfd552dec3329cce9e2a21b03ace8c9b924ab8ab52a5"
CASES = (
    (1, False, 360.0, True),
    (1, True, 360.0, True),
    (2, False, 360.0, True),
    (2, True, 360.0, True),
    (1, True, 235.0, True),
    (2, True, 235.0, True),
    (1, True, 360.0, False),
    (2, True, 360.0, False),
)
LABELS = (
    ("2DOF-1 标称", "#18685c"),
    ("2DOF-1 失配", "#b64a1a"),
    ("2DOF-2 标称", "#365eb6"),
    ("2DOF-2 失配", "#7f51ad"),
    ("2DOF-1 失配 235V", "#18685c"),
    ("2DOF-2 失配 235V", "#7f51ad"),
    ("2DOF-1 失配零记忆", "#b64a1a"),
    ("2DOF-2 失配零记忆", "#365eb6"),
)
PANELS = ("14b", "15a", "14c", "15b")
WINDOWS = {
    "q_first_delta_a": (150, 250, "q 15–25ms"),
    "q_late_delta_a": (250, 320, "q 25–32ms"),
    "q_12_delta_a": (400, 550, "q 40–55ms"),
    "phase_first_pp_a": (150, 300, "ia p-p 15–30ms"),
    "phase_12_pp_a": (400, 550, "ia p-p 40–55ms"),
}


def canonical(raw):
    def unique(items):
        obj = {}
        for k, v in items:
            require(k not in obj, "duplicate Wang RST JSON key")
            obj[k] = v
        return obj

    x = json.loads(raw, object_pairs_hook=unique)
    require(type(x) is dict and source.encode(x) == raw, "noncanonical Wang RST JSON")
    return x


def load_wang_rst_fig15_projection(root, receipt_sha=RECEIPT_SHA):
    """Authenticate exactly reviewed bytes, no simulation/source figure render."""
    require(receipt_sha == RECEIPT_SHA, "untrusted Wang RST receipt")
    root = Path(os.path.abspath(root))
    raw = _file(root, "receipt.json").read_bytes()
    require(_digest(raw) == receipt_sha, "Wang RST receipt SHA mismatch")
    r = canonical(raw)
    require(
        r == {"bytes": RESULT_BYTES, "pdf_sha256": source.PDF_SHA, "result_sha256": RESULT_SHA},
        "Wang RST source/receipt mismatch",
    )
    # Fixed 5.54 MB reviewed record intentionally exceeds generic evidence helper cap.
    path = root / "result.json"
    require(
        path.is_file() and path.resolve() == path and path.is_relative_to(root),
        "linked, escaped or missing Wang RST result",
    )
    require(path.stat().st_size == RESULT_BYTES, "Wang RST result SHA/size mismatch")
    raw = path.read_bytes()
    require(
        len(raw) == RESULT_BYTES and _digest(raw) == RESULT_SHA, "Wang RST result SHA/size mismatch"
    )
    obj = canonical(raw)
    require(
        Path(source.__file__).resolve() == (source.ROOT / ENTRY).resolve()
        and _digest(_file(source.ROOT, ENTRY).read_bytes()) == ENTRY_SHA
        and obj["core_sha256"] == source.CORE
        and all(_digest(_file(source.ROOT, f).read_bytes()) == h for f, h in source.CORE.items()),
        "Wang RST canonical entry/core identity mismatch",
    )
    require(
        obj["doi"] == source.DOI
        and obj["pdf_sha256"] == source.PDF_SHA
        and obj["pdf_bytes"] == source.PDF_BYTES
        and obj["clock_s"] == source.H
        and obj["source_step_epochs_ticks"] == list(source.STEPS)
        and obj["source_biased_controller_ratios"] == [0.7, 1.3]
        and obj["full_scientific_acceptance"] is False
        and obj["hardware_acceptance"] is False,
        "Wang RST source/gate mismatch",
    )
    figure = obj["source_figures"]
    require(
        figure["display_only"] is True
        and set(figure["panels"]) == set(PANELS)
        and set(figure["wide_panels"]) == set(PANELS),
        "Wang RST source aperture mismatch",
    )
    for panel in PANELS:
        a, b = figure["panels"][panel], figure["wide_panels"][panel]
        require(a["variants"] == b["variants"] == 9, "Wang RST aperture inventory mismatch")
        for key in WINDOWS:
            require(
                b[key][0] <= a[key][0] <= a[key][1] <= b[key][1],
                "Wang RST wide aperture not containing primary",
            )
    require(len(obj["runs"]) == 8, "Wang RST branches mismatch")
    traces = {}
    summaries = {}
    for n, (run, case) in enumerate(zip(obj["runs"], CASES, strict=True)):
        require(
            tuple(run[k] for k in ("design", "biased_controller", "bus_v", "equilibrium_preload"))
            == case,
            "Wang RST case identity differs",
        )
        rows = run["trace"]["samples"]
        require(
            run["trace"]["columns"] == list(source.COLS)
            and run["ticks"] == len(rows) == source.TICKS,
            "Wang RST row shape mismatch",
        )
        for k, r in enumerate(rows):
            require(
                len(r) == len(source.COLS)
                and all(type(v) in (int, float) and math.isfinite(v) for v in r)
                and r[0] == k
                and abs(r[1] - k * source.H) < 1e-13
                and r[2] == source.ref(k).imag
                and r[-1] in (0, 1),
                "Wang RST row clock/port differs",
            )
        a = np.asarray(rows)
        require(
            run["clips"] == int(a[:, -1].sum())
            and run["max_abs_id_a"] == float(max(abs(a[:, 3])))
            and run["full_sampled_id_pp_a"] == float(np.ptp(a[:, 3]))
            and run["max_local_flow_error_a"] == float(a[:, -4].max())
            and run["max_global_flow_error_a"] == float(a[:, -3].max())
            and run["max_ir_fig8_realization_error_v"] == float(a[:, -2].max())
            and abs(
                run["vector_rms_tracking_error_a"]
                - float(np.sqrt(np.mean(a[:, 3] ** 2 + (a[:, 4] - a[:, 2]) ** 2)))
            )
            < 1e-12,
            "Wang RST independently recomputed metric mismatch",
        )
        require(
            (n < 4 and run["clips"] == 0 and run["full_rational_error_a"] < 1e-7)
            or (n >= 4 and run["full_rational_error_a"] is None),
            "Wang RST rational gate mismatch",
        )
        y0 = float(np.median(a[20:70, 4]))
        for key, (begin, end, _) in WINDOWS.items():
            v = float(
                np.median(a[begin:end, 4]) - y0 if key.startswith("q") else np.ptp(a[begin:end, 5])
            )
            require(
                abs(v - run["source_window_metrics"][key]) < 1e-12, "Wang RST window metric differs"
            )
            if n < 4:
                panel = PANELS[n]
                require(run["source_panel"] == panel, "Wang RST source panel binding differs")
                for f, guard in (
                    ("panels", "source_display_guard_comparison"),
                    ("wide_panels", "wide_display_guard_comparison"),
                ):
                    lo, hi = figure[f][panel][key]
                    require(
                        bool(lo <= v <= hi) == run[guard][key], "Wang RST source verdict differs"
                    )
        traces[n] = [(r[1], r[2], r[3], r[4], r[5], math.hypot(r[12], r[13]), r[-1]) for r in rows]
        summaries[n] = {k: v for k, v in run.items() if k != "trace"}
    return {
        "source_sha": source.PDF_SHA,
        "receipt_sha": receipt_sha,
        "result_sha": RESULT_SHA,
        "entry_sha": ENTRY_SHA,
        "figure": figure,
        "series": traces,
        "summaries": summaries,
        "source_table2_id_pp_a": obj["source_table2_id_pp_a"],
    }


def _plot(p, ids, index, lo, hi, title, limit=None):
    left, right, top, bottom = 58, 704, 19, 235
    out = [
        f'<svg viewBox="0 0 720 274" width="100%" role="img" aria-label="{escape(title)}">'
        f"<title>{escape(title)}</title>"
    ]

    def xy(t, y):
        return left + (right - left) * t / 0.1, bottom - (bottom - top) * (y - lo) / (hi - lo)

    for v in (lo, (lo + hi) / 2, hi):
        _, y = xy(0, v)
        out.append(
            f'<line x1="{left}" x2="{right}" y1="{y:.2f}" y2="{y:.2f}" '
            'stroke="#d5dfe7" stroke-dasharray="3 4"/>'
        )
        out.append(
            f'<text x="{left - 6}" y="{y + 4:.2f}" text-anchor="end" font-size="11">{v:g}</text>'
        )
    for t in (0.0, 0.05, 0.1):
        x, _ = xy(t, lo)
        out.append(
            f'<text x="{x:.2f}" y="{bottom + 17}" text-anchor="middle" '
            f'font-size="11">{t * 1000:g}ms</text>'
        )
    for k in source.STEPS:
        x, _ = xy(k * source.H, lo)
        out.append(
            f'<line x1="{x:.2f}" x2="{x:.2f}" y1="{top}" y2="{bottom}" '
            'stroke="#77838b" stroke-dasharray="5 4"/>'
        )
    if limit is not None:
        _, y = xy(0, limit)
        out.append(
            f'<line x1="{left}" x2="{right}" y1="{y:.2f}" y2="{y:.2f}" '
            'stroke="#a51c30" stroke-dasharray="3 3"/>'
        )
    for n in ids:
        color = LABELS[n][1]
        out.append(f'<g data-case="{n}" fill="{color}">')
        for row in p["series"][n]:
            t, v = row[0], row[index]
            require(0 <= t < 0.1 and lo <= v <= hi, "Wang RST sample outside plotted bounds")
            x, y = xy(t, v)
            out.append(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="1.05"/>')
        out.append("</g>")
    out.append(f'<line x1="{left}" x2="{right}" y1="{bottom}" y2="{bottom}" stroke="#526879"/>')
    out.append(
        f'<text x="{left}" y="270" font-size="11">{escape(title)} · '
        "实际样本点，未连线/未插值</text></svg>"
    )
    return "".join(out)


def _legend(ids):
    out = ['<div class="legend">']
    for n in ids:
        label, color = LABELS[n]
        out.append(f'<span><i style="background:{color}"></i>{label}</span>')
    return "".join(out) + "</div>"


def render_local_wang_rst_fig15(p):
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Wang 2DOF RST Fig.14/15 参数失配</h4>",
        "<p><strong>8 个分支共 8,000 个真实 OEAL 原生计算周期。</strong>"
        "本页核验已生成的本地收据和保留数据，未重新执行控制器或原图提取。</p>",
        "<p>原文：Rs=.171 Ω、Ls=3.521 mH、ψ=.0913 Wb、p1=.5464（500 Hz 目标）、"
        "12,000 rpm/200 Hz、100 μs；图读 0→6→12→6→0 A，阶跃约在 10/35/60/85 ms。"
        "失配只在控制器参数 R̂×.7、L̂×1.3，实际厂机参数仍用 Table1。"
        "复用 OEAL 编译 RST、Eq.11 反电动势前馈、Fig.8 抗饱和及一拍固定电压保持。"
        "360/235 V 均为条件工程母线，不是源文给定值；实际母线、ADC/PWM相位、数字与DAC增益/偏置、"
        "噪声及初始记忆未知。理论配置 p1 已知，不把实验增益或波形测量链当作已知。</p><dl>",
    ]
    for label, key in (
        ("源 PDF SHA-256", "source_sha"),
        ("可信收据 SHA-256", "receipt_sha"),
        ("结果 SHA-256", "result_sha"),
        ("基准代码 SHA-256", "entry_sha"),
    ):
        parts.append(f"<dt>{label}</dt><dd><code>{escape(p[key])}</code></dd>")
    parts.extend(
        [
            "</dl><h4>控制器对照与条件限幅</h4>",
            '<div class="scroll"><table><thead><tr><th>实际分支</th><th>母线 V</th><th>限幅拍</th>'
            "<th>最大 |id| A</th><th>全窗口 id p-p A</th><th>dq RMS误差 A</th>"
            "<th>完整有理式误差 A</th><th>错误标称对照 A</th></tr></thead><tbody>",
        ]
    )

    def fmt(v):
        return "—" if v is None else f"{v:.6g}"

    for n, a in p["summaries"].items():
        parts.append(
            f"<tr><th>{LABELS[n][0]}</th><td>{a['bus_v']:g}</td><td>{a['clips']}</td>"
            f"<td>{a['max_abs_id_a']:.6g}</td><td>{a['full_sampled_id_pp_a']:.6g}</td>"
            f"<td>{a['vector_rms_tracking_error_a']:.6g}</td>"
            f"<td>{fmt(a['full_rational_error_a'])}</td>"
            f"<td>{fmt(a['matched_reduced_negative_error_a'])}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table></div>",
            "<p>360 V 条件失配下，2DOF-1 最大 |id|≈0.081 A，2DOF-2≈1.529 A。"
            "四个平衡预置且未限幅分支完整传递函数误差 &lt;5.6×10⁻¹⁰ A；"
            "全8分支独立电压保持累计差 &lt;1.4×10⁻⁹ A、Fig.8实现差 &lt;3×10⁻¹⁴ V。错误标称传递对照"
            "在两个失配分支分别约1.04/1.55 A。235 V 条件失配有24/21拍限幅；"
            "限幅或零记忆不报线性平衡有理式证据。原文 Table2 200 Hz 的两控制器"
            "实测 id p-p 为2.39/1.87 A，包含未建模波动且测量区间未知；"
            "本表全采样 id p-p 不是同一统计。</p>",
            _legend(range(4)),
            _plot(p, range(4), 2, -2.0, 2.0, "360 V 条件 id (A)"),
            _plot(p, range(4), 3, -1.0, 14.0, "360 V 条件 iq (A)"),
            _plot(p, range(4), 4, -14.0, 14.0, "360 V 条件 ia (A)"),
            "<h4>较低母线与零记忆对照</h4>",
            _legend(range(4, 8)),
            _plot(p, range(4, 8), 2, -2.0, 2.0, "失配条件 id (A)"),
            _plot(
                p, range(4, 6), 5, 0.0, 140.0, "235 V 条件已限制电压幅值 (V)", 235.0 / math.sqrt(3)
            ),
            "<h4>原图显示窗口：逐项对照与尺度敏感性</h4>",
            "<p>精确 PDF 第11页，300 dpi；蓝色线迹相对 2–7 ms 基线的中位中心变化（12 A标记），"
            "青色相电流可见峰峰值（24 A标记）。9 个颜色阈值/横向偏移组合，"
            "主要 ±3 像素端点及比例标记，宽范围 ±5 像素。以下是原图显示范围，非作者原始波形；"
            "保留每项匹配/未匹配，不拟合源图。</p>",
            '<div class="scroll"><table><thead><tr><th>原图 / 条件分支</th><th>窗口</th>'
            "<th>±3 px A</th><th>±5 px A</th><th>原生 A</th><th>主要 / 宽</th></tr></thead><tbody>",
        ]
    )
    for n, panel in enumerate(PANELS):
        a = p["summaries"][n]
        for key, (_, _, label) in WINDOWS.items():
            lo, hi = p["figure"]["panels"][panel][key]
            wl, wh = p["figure"]["wide_panels"][panel][key]
            m = a["source_display_guard_comparison"][key]
            v = a["wide_display_guard_comparison"][key]
            parts.append(
                f"<tr><th>Fig.{panel} · {LABELS[n][0]}</th><td>{label}</td>"
                f"<td>{lo:.3f}–{hi:.3f}</td><td>{wl:.3f}–{wh:.3f}</td>"
                f"<td>{a['source_window_metrics'][key]:.3f}</td>"
                f'<td class="{"ok" if m and v else "fail"}">'
                f"{'内' if m else '外'} / {'内' if v else '外'}</td></tr>"
            )
    parts.extend(
        [
            "</tbody></table></div>",
            "<p>主要→宽图读范围内数量：Fig.14b 5/5→5/5，15a 3/5→5/5，"
            "14c 1/5→4/5，15b 1/5→3/5。2DOF-2 早期 q 变化量在加宽后仍不符，"
            "失配后较晚 q 窗口亦不符；宽范围相电流 p-p 均落入。"
            "未确认作者图像标定、实测母线/电压限制及采样偏置，不能判定论文错误。</p>",
            "<p>所有绘图使用先前实际保留的控制周期起点，未生成作者波形、不连线或插值；"
            "源图片未嵌入。原论文科学复现与独立硬件验收均未完成。</p></div>",
        ]
    )
    return "".join(parts)


def render_page(p):
    return (
        '<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>OEAL · Wang 2DOF Fig14/15</title><style>"
        "body{font:15px/1.6 system-ui,sans-serif;color:#163042;background:#f3f6f9;margin:0}"
        "main{max-width:1060px;margin:auto;padding:16px}.panel{background:white;padding:20px;"
        "border:1px solid #cdd9e1;border-radius:12px}dd{overflow-wrap:anywhere}"
        "dt{font-weight:600}.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;"
        "font-size:13px}td,th{padding:7px;text-align:right;border-bottom:1px solid #c8d5de;"
        "white-space:nowrap}th:first-child{text-align:left}.fail{color:#a51c30}.ok{color:#18685c}"
        ".legend{display:flex;flex-wrap:wrap;gap:12px;font-size:13px}"
        ".legend i{display:inline-block;width:10px;height:10px;margin-right:5px;border-radius:50%}"
        "svg{display:block;margin:12px 0;border:1px solid #d5dfe7;background:white}"
        "</style><main><h1>OEAL · Wang 2DOF Fig14/15</h1>"
        + render_local_wang_rst_fig15(p)
        + "</main></html>\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--receipt-sha", default=RECEIPT_SHA)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    page = render_page(load_wang_rst_fig15_projection(args.root, args.receipt_sha))
    with args.out.open("x", encoding="utf-8") as f:
        f.write(page)


if __name__ == "__main__":
    main()
