"""Read-only local projection of the pinned native Wróbel Fig7 conditional replay."""

import argparse
import json
import math
import os
from html import escape
from pathlib import Path

from benchmarks import wrobel_figure7 as source
from tools.workbench.paper_lc_evidence import _digest, _file, require

RECEIPT_SHA = "fa1396f3f23f1bc0f62f0aad663d5608e289d7b2f49e1bb11470ad3a414fec57"
RESULT_SHA = "b83cbc3e9ba3e494a4c3a9a6cbdcc43e6c306954da1c44b88cfbbde329f14d8c"
ENTRY = "benchmarks/wrobel_figure7.py"
ENTRY_SHA = "706da729c72b24e6ecd04a131ec0d7b5d084379cb392ae8b6edc163730dd92c4"
COUNTS = {
    ("euler", "ideal"): 2000,
    ("euler", "single"): 84,
    ("euler", "multi_memory"): 91,
    ("euler", "multi_equal"): 89,
    ("rk4", "ideal"): 2000,
    ("rk4", "single"): 84,
    ("rk4", "multi_memory"): 2000,
    ("rk4", "multi_equal"): 92,
}
LABELS = {
    "ideal": ("理想直接反馈", "#18685c"),
    "single": ("经典单观测器", "#b64a1a"),
    "multi_memory": ("三观测器遗忘记忆（假设）", "#365eb6"),
    "multi_equal": ("三观测器等权（假设）", "#7f51ad"),
}
SOLVERS = {"euler": "Euler（原文求解器）", "rk4": "OEAL RK4（对照）"}


def _canonical(raw):
    def unique(items):
        obj = {}
        for key, value in items:
            require(key not in obj, "duplicate Wrobel JSON key")
            obj[key] = value
        return obj

    obj = json.loads(raw, object_pairs_hook=unique)
    require(type(obj) is dict and source.encode(obj) == raw, "noncanonical Wrobel JSON")
    return obj


def load_wrobel_projection(root, receipt_sha=RECEIPT_SHA):
    """No simulation or solver execution; authenticate fixed receipt and retained rows."""
    require(receipt_sha == RECEIPT_SHA, "untrusted Wrobel receipt identity")
    root = Path(os.path.abspath(root))
    receipt_raw = _file(root, "receipt.json").read_bytes()
    require(_digest(receipt_raw) == receipt_sha, "Wrobel receipt SHA mismatch")
    receipt = _canonical(receipt_raw)
    require(
        receipt
        == {
            "bytes": 3976115,
            "result_sha256": RESULT_SHA,
            "source_pdf_sha256": source.PDF_SHA,
        },
        "Wrobel receipt source/result identity differs",
    )
    raw = _file(root, "result.json").read_bytes()
    require(
        len(raw) == receipt["bytes"] and _digest(raw) == RESULT_SHA,
        "Wrobel result SHA/size mismatch",
    )
    result = _canonical(raw)
    require(
        Path(source.__file__).resolve() == (source.ROOT / ENTRY).resolve()
        and _digest(_file(source.ROOT, ENTRY).read_bytes()) == ENTRY_SHA
        and result["core_sha256"] == source.CORE
        and all(
            _digest(_file(source.ROOT, p).read_bytes()) == digest
            for p, digest in source.CORE.items()
        ),
        "Wrobel canonical benchmark/core identity differs",
    )
    require(
        result["doi"] == source.DOI
        and result["source_pdf_sha256"] == source.PDF_SHA
        and result["source_pdf_bytes"] == source.PDF_BYTES
        and result["model_simulated"] is True
        and result["full_scientific_acceptance"] is False
        and result["hardware_acceptance"] is False
        and result["clock_s"] == source.DT
        and result["horizon"] == [source.N, source.NC]
        and result["plant_time_constants_s"] == [source.T1, source.T2, source.TC]
        and result["source_initial_observer"] == source.INITIAL.tolist()
        and result["source_observer_dynamic_parameters"] == [source.a, source.p],
        "Wrobel source/model/clock/gate mismatch",
    )
    traces = {}
    summaries = {}
    cols = source.COLS
    for run in result["runs"]:
        key = (run["plant_integrator"], run["mode"])
        require(key in COUNTS and key not in traces, "unexpected duplicate Wrobel branch")
        rows = run["trace"]["samples"]
        n = COUNTS[key]
        require(
            run["trace"]["columns"] == list(cols) and run["ticks"] == len(rows) == n,
            "Wrobel row/column count differs",
        )
        for k, row in enumerate(rows):
            require(
                len(row) == len(cols)
                and all(type(v) in (int, float) and math.isfinite(v) for v in row)
                and row[0] == k
                and abs(row[1] - k * source.DT) < 1e-13
                and row[5] == (source.LOAD if k >= source.EVENT else 0.0),
                "Wrobel trace clock/data/load epoch differs",
            )
        failure = run["failure"]
        require(
            (failure is None and n == source.TICKS)
            or (
                n < source.TICKS
                and failure["tick"] == n
                and failure["classification"] == "infeasible"
                and failure["independent_min_common_constraint_slack_pu"] > 1e-7
            ),
            "Wrobel failure status/slack differs",
        )
        if n == source.TICKS:
            for j, index in enumerate((2, 3)):
                pre = rows[: source.EVENT]
                exit_idx = [i for i, row in enumerate(pre) if row[index] < 0.9 * source.REF]
                last = exit_idx[-1] + 1 if exit_idx else 0
                expected = last * source.DT if last < len(pre) else None
                require(expected == run["rise_90_stay_until_load_s"][j], "rise metric differs")
        else:
            require(run["rise_90_stay_until_load_s"] == [None, None], "failed branch has rise time")
        require(
            run["peak_abs_sampled_shaft_pu"] == max(max(abs(row[4]), abs(row[13])) for row in rows)
            and run["peak_abs_sampled_command_pu"] == max(abs(row[10]) for row in rows)
            and run["shaft_limit_sampled_violations"]
            == sum(abs(v) > source.LIMIT + 1e-7 for v in [r[4] for r in rows] + [rows[-1][13]])
            and run["max_qp_kkt_gap"] == max(row[-1] for row in rows)
            and run["max_exact_local_gap"] == max(row[-3] for row in rows),
            "Wrobel independently recomputed metric mismatch",
        )
        # Accepted sample starts only. Endpoint is used in maxima, not repeated in plot.
        traces[key] = [(r[1], r[2], r[3], r[4], r[8], r[10]) for r in rows]
        summaries[key] = {k: v for k, v in run.items() if k != "trace"}
    require(
        set(traces) == set(COUNTS) and sum(len(v) for v in traces.values()) == 6440,
        "Wrobel trace inventory differs",
    )
    return {
        "receipt_sha": receipt_sha,
        "result_sha": RESULT_SHA,
        "source_sha": source.PDF_SHA,
        "entry_sha": ENTRY_SHA,
        "core_sha256": result["core_sha256"],
        "traces": traces,
        "summaries": summaries,
        "source_plot": result["source_plot_read_assumptions"],
        "engineering": result["engineering_only"],
        "observer_audit": result["observer_mode_audit"],
    }


def _plot(p, solver, index, title, ylow, yhigh, end=1.0):
    left, right, top, bottom = 58, 704, 18, 236
    out = [
        f'<svg viewBox="0 0 720 275" width="100%" role="img" aria-label="{escape(title)}">'
        f"<title>{escape(title)}</title>"
    ]

    def xy(t, y):
        return left + (right - left) * t / end, bottom - (bottom - top) * (y - ylow) / (
            yhigh - ylow
        )

    for v in (ylow, (ylow + yhigh) / 2, yhigh):
        _, y = xy(0, v)
        out.append(
            f'<line x1="{left}" x2="{right}" y1="{y:.2f}" y2="{y:.2f}" '
            'stroke="#d5dfe7" stroke-dasharray="3 4"/>'
        )
        out.append(
            f'<text x="{left - 6}" y="{y + 4:.2f}" font-size="11" text-anchor="end">{v:g}</text>'
        )
    for t in (0.0, end / 2, end):
        x, _ = xy(t, ylow)
        out.append(
            f'<text x="{x:.2f}" y="{bottom + 17}" font-size="11" text-anchor="middle">{t:g}s</text>'
        )
    for v in (source.REF,) if index in (1, 2) else (source.LIMIT, -source.LIMIT):
        if ylow <= v <= yhigh:
            _, y = xy(0, v)
            out.append(
                f'<line x1="{left}" x2="{right}" y1="{y:.2f}" y2="{y:.2f}" '
                'stroke="#a51c30" stroke-dasharray="3 3"/>'
            )
    if end >= source.EVENT * source.DT:
        x, _ = xy(source.EVENT * source.DT, ylow)
        out.append(
            f'<line x1="{x:.2f}" x2="{x:.2f}" y1="{top}" y2="{bottom}" '
            'stroke="#77838b" stroke-dasharray="5 4"/>'
        )
        out.append(
            f'<text x="{x - 5:.2f}" y="{top + 12}" font-size="11" '
            'text-anchor="end">0.5 s 条件负载阶跃</text>'
        )
    for mode in source.BRANCHES:
        key = (solver, mode)
        color = LABELS[mode][1]
        out.append(f'<g data-branch="{mode}" fill="{color}">')
        for row in p["traces"][key]:
            t, v = row[0], row[index]
            if t > end:
                continue
            require(ylow <= v <= yhigh, "Wrobel sample outside chart range")
            x, y = xy(t, v)
            out.append(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="1.05"/>')
        out.append("</g>")
        failure = p["summaries"][key]["failure"]
        if failure:
            t = failure["tick"] * source.DT
            if t <= end:
                x, _ = xy(t, ylow)
                out.append(
                    f'<line x1="{x:.3f}" x2="{x:.3f}" y1="{top}" y2="{bottom}" '
                    f'stroke="{color}" stroke-dasharray="2 3"><title>'
                    f"{escape(LABELS[mode][0])}：{t * 1000:g} ms 停止</title></line>"
                )
    out.append(f'<line x1="{left}" x2="{right}" y1="{bottom}" y2="{bottom}" stroke="#526879"/>')
    out.append(
        f'<text x="{left}" y="270" font-size="11">{escape(title)} · '
        "样本点，未连线/未插值</text></svg>"
    )
    return "".join(out)


def render_local_wrobel(p):
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Wróbel Fig.7 双层观测器 / MPC</h4>",
        "<p><strong>6,440 个实际 OEAL 原生计算周期，8 个分支，3 个完成、5 个经独立 LP "
        "确认条件约束不可行。</strong> 本页仅核验固定收据与保留样本，不重新运行求解器。</p>",
        "<p>原文 Fig.7 归一化条件：初始真实状态零；图读近似参考及负载均 0.75 p.u.，"
        "负载于 0.5 s 加入，仿真 1 s。源文仿真 Euler 500 μs，实验台时间常数 "
        "0.203 / 0.203 / 0.0026 s；两者用于本条件模型，非已确认真机采控时序。"
        "预测 N=10、控制 Nc=2，a=0.7,p=75。速度、轴转矩、指令限制 ±1.5 p.u. "
        "双直流电机归一化机械模型，非 PMSM 或实物 SI 模型。</p>",
        "<p>未披露原文 Q/R、显式 MPC 区域映射、不可行回退、融合式 γ/M/β/窗口、"
        "真机采样与原始数据。条件工程权重 Q=(3,6,.5)、R=.03；"
        "SLSQP 连续解、Euler 预测、三观测器记忆衰减 .995、分母正则 1e−5、指数 1。"
        "等权与记忆分支是对照假设，不代表作者实现。</p>",
        "<dl>",
    ]
    for label, key in (
        ("源 PDF SHA-256", "source_sha"),
        ("运行收据 SHA-256", "receipt_sha"),
        ("完整结果 SHA-256", "result_sha"),
        ("基准代码 SHA-256", "entry_sha"),
    ):
        parts.append(f"<dt>{label}</dt><dd><code>{escape(p[key])}</code></dd>")
    parts.extend(
        [
            "</dl><h4>分支结果（未完成不报上升时间）</h4>",
            '<div class="scroll"><table><thead><tr><th>求解器 / 反馈</th><th>实际拍</th>'
            "<th>状态 / 终止时刻</th><th>最小共同松弛 p.u.</th><th>电机 / 负载90%上升 s</th>"
            "<th>轴转矩峰值 p.u.</th><th>采样超限</th></tr></thead><tbody>",
        ]
    )
    for solver in SOLVERS:
        for mode in source.BRANCHES:
            r = p["summaries"][(solver, mode)]
            f = r["failure"]
            status = f"不可行，{f['tick'] * source.DT * 1000:g} ms" if f else "完成 1 s"
            slack = f"{f['independent_min_common_constraint_slack_pu']:.6g}" if f else "—"
            rise = " / ".join(
                "—" if v is None else f"{v:.4f}" for v in r["rise_90_stay_until_load_s"]
            )
            parts.append(
                f"<tr><th>{SOLVERS[solver]} · {LABELS[mode][0]}</th><td>{r['ticks']}</td>"
                f'<td class="{"fail" if f else "ok"}">{status}</td><td>{slack}</td>'
                f"<td>{rise}</td><td>{r['peak_abs_sampled_shaft_pu']:.6f}</td>"
                f"<td>{r['shaft_limit_sampled_violations']}</td></tr>"
            )
    parts.extend(
        [
            "</tbody></table></div>",
            "<p>上升时间定义为达到参考的90%并持续至条件负载阶跃前的首个保留采样时刻。"
            "源文称双层较经典约快 0.1 s，未定义上升时间；经典条件分支本次无法完成，"
            "故不声称复现该改善。轴转矩峰值取所有已计算的起点和末端；"
            "不证明连续时刻约束或硬件保护。正 LP 松弛仅证明本条件优化问题不可行，"
            "不归因于论文错误。</p><div class='legend'>",
        ]
    )
    for _, (label, color) in LABELS.items():
        parts.append(f'<span><i style="background:{color}"></i>{label}</span>')
    parts.append("</div>")
    for solver, label in SOLVERS.items():
        parts.extend(
            [
                f"<h4>{label}</h4>",
                _plot(p, solver, 1, "电机速度 p.u.", -0.25, 1.1),
                _plot(p, solver, 2, "负载速度 p.u.", -0.25, 1.1),
                _plot(p, solver, 3, "轴转矩 p.u.（红虚线 ±1.5）", -1.6, 1.6),
                _plot(p, solver, 3, "前 60 ms 轴转矩；竖虚线是条件停止时刻", -1.6, 1.6, 0.06),
            ]
        )
    audit = p["observer_audit"]
    parts.extend(
        [
            "<h4>独立数值见证</h4>",
            f"<p>观测器极点多项式相对差 {audit['pole_polynomial_rel_error']:.3g}，"
            f"Euler 谱半径 {audit['euler_spectral_radius']:.6f}；"
            "同输入、负载阶跃前的初始误差共线检查最大差 "
            f"{audit['collinear_bank_error_max_pu']:.3g} p.u.。"
            "静态 [.5,.5,0] 融合可精确抵消此组初始误差，未识别原文融合权重。</p>",
            '<div class="scroll"><table><thead><tr><th>分支</th><th>局部精确流差</th>'
            "<th>欧拉误差递推差（混合 RK4 非同一离散式）</th><th>KKT 残差</th></tr></thead><tbody>",
        ]
    )
    for (solver, mode), r in p["summaries"].items():
        parts.append(
            f"<tr><th>{SOLVERS[solver]} · {LABELS[mode][0]}</th>"
            f"<td>{r['max_exact_local_gap']:.3g}</td>"
            f"<td>{r['max_observer_error_map_gap']:.3g}</td>"
            f"<td>{r['max_qp_kkt_gap']:.3g}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table></div>",
            "<p>每图绘制实际保留的周期起点，不绘制停止后的虚构数据，不连接或插值；"
            "未完成分支竖虚线仅标停止事件。无原始作者曲线或真机数据。"
            "原文科学复现与独立硬件验收均未完成。</p></div>",
        ]
    )
    return "".join(parts)


def render_page(p):
    return (
        '<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>OEAL · Wróbel Fig.7 证据</title><style>"
        "body{font:15px/1.6 system-ui,sans-serif;color:#163042;background:#f3f6f9;margin:0}"
        "main{max-width:1060px;margin:auto;padding:16px}.panel{background:white;padding:20px;"
        "border:1px solid #cdd9e1;border-radius:12px}dd{overflow-wrap:anywhere}"
        "dt{font-weight:600}.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;"
        "font-size:13px}td,th{padding:7px;text-align:right;border-bottom:1px solid #c8d5de;"
        "white-space:nowrap}th:first-child{text-align:left}.fail{color:#a51c30}.ok{color:#18685c}"
        ".legend{display:flex;flex-wrap:wrap;gap:12px;font-size:13px}"
        ".legend i{display:inline-block;"
        "width:10px;height:10px;margin-right:5px;border-radius:50%}"
        "svg{display:block;margin:12px 0;border:1px solid #d5dfe7;background:white}"
        "</style><main><h1>OEAL · Wróbel Fig.7</h1>" + render_local_wrobel(p) + "</main></html>\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--receipt-sha", default=RECEIPT_SHA)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    page = render_page(load_wrobel_projection(args.root, args.receipt_sha))
    with args.out.open("x", encoding="utf-8") as f:
        f.write(page)


if __name__ == "__main__":
    main()
