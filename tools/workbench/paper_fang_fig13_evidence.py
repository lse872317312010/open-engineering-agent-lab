"""Operator-local Fang Fig13 source display/native comparison; fixed24 historical binding."""

import json
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/en17112649"
NATIVE = "benchmarks/ab4_fang.py"
NATIVE_SHA = "5524b6f51d832fc5f818f9de1f93126f7284f69581a5f98a2f7b43d6695e7548"
CODE = "benchmarks/fang_source_fig13.py"
CODE_SHA = "c1eeacfd0a5aa14c04e0dfb6ab79fa9cc4328d872412fdb350a15eb6c16c7c76"
RESULT_SHA = "05a06e056dc572d152575d7a0c6d89dc8af94d3d57fd0333f89e28165cbb37cc"
PDF_SHA = "99947b7365d43dd235a6b51851acd031b167ff2a7843716eeda329625149ebaf"
PDF_BYTES = 7655586
LABELS = ("P3 / γL=2", "P1 / γL=2", "P3 / γL=2.5", "P1 / γL=2.5")


def load_fang_fig13_projection(result_path, result_sha, pdf_path, historical_row):
    require(
        historical_row.get("doi") == DOI
        and historical_row.get("in_fixed_24") == 1
        and historical_row.get("group") == "A"
        and historical_row.get("label") == "Fang MFCC"
        and historical_row.get("source_note") == "docs/paper-round2-20261228.md#group-a"
        and historical_row.get("command")
        == "python -m benchmarks.fang_timing_limits outputs/fixed/fang",
        "Fang fixed24 historical identity differs",
    )
    require(
        _digest(_file(ROOT, NATIVE).read_bytes()) == NATIVE_SHA, "Fang prior native code differs"
    )
    require(_digest(_file(ROOT, CODE).read_bytes()) == CODE_SHA, "Fang Fig13 code differs")
    require(result_sha == RESULT_SHA, "reviewed Fang Fig13 aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Fang Fig13 aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["source"]
        == "Fig13 original experimental displays Table2, existing ab4 Fang conditional native"
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Fang Fig13 source/scope differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf
        and pdf.is_file()
        and pdf.stat().st_size == PDF_BYTES
        and _digest(pdf.read_bytes()) == PDF_SHA,
        "Fang exact source PDF differs",
    )
    cases = r["cases"]
    require(
        len(cases) == 4
        and [a["case"] for a in cases] == ["p3_L20", "p1_L20", "p3_L25", "p1_L25"]
        and [a["columns"] for a in cases] == [33] * 4
        and [len(a["rows"]) for a in cases] == [33] * 4
        and [a["matching_columns"] for a in cases] == [20, 31, 13, 28]
        and all(a["native_physical_radius"] < 1 for a in cases)
        and cases[2]["source_tail_guaranteed_excursion_A"] > 0.34
        and cases[2]["native_tail_same_ticks_peak_error_A"] < 0.018
        and all(
            a["source_tail_guaranteed_excursion_A"] > 0.19 for a in cases[2]["phase_sensitivity"]
        ),
        "Fang reviewed source conditions differ",
    )
    return dict(
        report=r, pdf_sha=PDF_SHA, native_sha=NATIVE_SHA, code_sha=CODE_SHA, result_sha=result_sha
    )


def _box(x):
    return "…".join(f"{v:.4f}" for v in x)


def render_local_fang_fig13(p):
    cases = p["report"]["cases"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Fang 固定24 · Fig.13 实验电感偏差 P1/P3 对照</h4>",
        "<p>保留原固定24历史A组 PWM 角度/时序与限幅待证，以及既有 ab4 条件闭环。"
        "Fig.13原作者实验蓝色电流显示，非原始采样。名义0.2A/1ms阶跃与100µs周期，"
        "按40个阶跃后时钟中点读图，每组排除7个可能混淆图例的列；横纵±2px、"
        "纵轴刻度±1px 容差，垂直跳变/多笔画保留整个局部范围。"
        "不拟合时钟偏移，另试±3px固定显示移位。原始PWM、确切采样时序及限幅仍未知。</p><dl>",
        f"<dt>原 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>既有 ab4 原生代码 SHA-256</dt><dd><code>{_h(p['native_sha'])}</code></dd>",
        f"<dt>补充代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<p>原生候选沿用R=1.6Ω、L=9mH、ψ=.006Wb、500电气rad/s、100V母线，"
        "仅改变控制器电感及原表P1/P3增益。此为既有定速条件模型，不确认原实验硬件参数。"
        "原生半径来自该模型，不代表实物稳定性。</p>",
        "<table><thead><tr><th>条件</th><th>名义箱匹配</th><th>原图可见峰箱 A</th>"
        "<th>候选峰 A</th><th>原图尾部保证偏离下界 A</th><th>对应原生尾部最大误差 A</th>"
        "<th>条件原生谱半径</th></tr></thead><tbody>",
    ]
    for name, a in zip(LABELS, cases, strict=True):
        parts.append(
            f"<tr><td>{name}</td><td>{a['matching_columns']}/{a['columns']}</td>"
            f"<td>{_box(a['source_visible_peak_box_A'])}</td><td>{a['native_peak_A']:.4f}</td>"
            f"<td>{a['source_tail_guaranteed_excursion_A']:.4f}</td>"
            f"<td>{a['native_tail_same_ticks_peak_error_A']:.6f}</td>"
            f"<td>{a['native_physical_radius']:.6f}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><h4>原图降/升3px移位敏感性</h4>",
            "<table><thead><tr><th>条件</th><th>显示移位 px</th><th>箱匹配</th>"
            "<th>原图尾部保证偏离下界 A</th></tr></thead><tbody>",
        ]
    )
    for name, a in zip(LABELS, cases, strict=True):
        for shift in a["phase_sensitivity"]:
            parts.append(
                f"<tr><td>{name}</td><td>{shift['shift_px']}</td>"
                f"<td>{shift['matching_columns']}/{shift['columns']}</td>"
                f"<td>{shift['source_tail_guaranteed_excursion_A']:.4f}</td></tr>"
            )
    parts.append(
        "</tbody></table><p><strong>P3 / γL=2.5 仍未复现。</strong>"
        "原图尾部可见偏离下界0.3421A，两个替代显示移位下均≥0.1992A；"
        "条件模型仅0.017737A，谱半径0.985910。"
        "这是限定模型与原图振荡差异，不是作者错误认定，也不能证明真实系统数学不稳定。"
        "各原图峰/尾部区间只覆盖读图列，不等同全时段极值或测量误差。"
        "独立复数仿射递推与原生候选最大差"
        f"{max(a['native_independent_gap_A'] for a in cases):.3e} A。"
        "</p><h4>名义时钟逐列箱（132个可见列，无原图或重建波形）</h4>"
    )
    for name, a in zip(LABELS, cases, strict=True):
        parts.append(
            f"<details><summary>{name} · {a['matching_columns']}/{a['columns']} 匹配</summary>"
            "<table><thead><tr><th>阶跃后拍</th><th>显示中心 ms</th><th>局部包络 A</th>"
            "<th>跳变/多笔画</th><th>原生 A</th><th>入箱</th></tr></thead><tbody>"
        )
        for row in a["rows"]:
            parts.append(
                f"<tr><td>{row['tick']}</td><td>{row['source_time_center_ms']:.4f}</td>"
                f"<td>{_box(row['source_current_interval_A'])}</td>"
                f"<td>{'是' if row['transition_or_multistroke'] else '否'}</td>"
                f"<td>{row['native_current_A']:.5f}</td>"
                f"<td>{'是' if row['interval_match'] else '否'}</td></tr>"
            )
        parts.append("</tbody></table></details>")
    parts.append("<p><strong>完整原文科学与独立硬件验证未通过。</strong></p></div>")
    return "".join(parts)
