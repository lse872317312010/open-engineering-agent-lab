"""Read-only private projection of the Gu exact source-derived experiment."""

import argparse
import hashlib
import json
import math
import os
from html import escape
from pathlib import Path

DOI = "10.3390/wevj17030145"
SOURCE_SHA = "37628f691b3573ad58e48a4de3340b75bacc5ad7fb9cf6592867d7771203358c"
PAGE_SHA = "495b7d4c906ea0ae15e262916a09789b56942ee8cf4a51ded6a79752109dd1e6"
RESULT_SHA = "f2a75175cb01c9c05bd75565a891984abd252566bc2a0e608efbcdaceedf866d"
RECEIPT_SHA = "fe97edde911830a6ddab7eb5bd00dd9a94e2a8a8162180731d4d00e0ff85eced"
ENTRY_SHA = "938b9eae36d3812b9f50190b48a2c91a1385966c2895f09fb2f9843b4ac7efde"
ENTRY = "benchmarks/gu_adaptive_gain.py"
ROOT = Path(__file__).resolve().parents[2]


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def checked_bytes(root, name, digest, size=None):
    path = root / name
    require(
        path.is_file() and path.resolve() == path and path.is_relative_to(root),
        "linked, escaped or missing Gu evidence",
    )
    require(path.stat().st_size <= 1_000_000, "oversized Gu evidence")
    raw = path.read_bytes()
    require(
        (size is None or len(raw) == size) and hashlib.sha256(raw).hexdigest() == digest,
        "Gu evidence identity mismatch",
    )
    return raw


def checked_json(root, name, digest, size):
    raw = checked_bytes(root, name, digest, size)
    obj = json.loads(raw)
    require(
        type(obj) is dict
        and (
            json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
        ).encode()
        == raw,
        "noncanonical Gu JSON",
    )
    return obj


def close(a, b):
    return math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)


def load_gu_adaptive_gain_projection(root, receipt_sha=RECEIPT_SHA):
    require(receipt_sha == RECEIPT_SHA, "untrusted Gu receipt")
    root = Path(os.path.abspath(root))
    result = checked_json(root, "result.json", RESULT_SHA, 212305)
    receipt = checked_json(root, "receipt.json", RECEIPT_SHA, 464)
    checked_bytes(ROOT, ENTRY, ENTRY_SHA)
    require(
        receipt
        == dict(
            schema="oeal.gu-adaptive-gain/1",
            doi=DOI,
            source_sha256=SOURCE_SHA,
            source_page_sha256=PAGE_SHA,
            benchmark_sha256=ENTRY_SHA,
            result_sha256=RESULT_SHA,
            hardware_acceptance=False,
            scientific_acceptance=False,
        ),
        "Gu receipt scope mismatch",
    )
    require(
        result["doi"] == DOI
        and result["source_sha256"] == SOURCE_SHA
        and result["source_page_sha256"] == PAGE_SHA
        and result["source_bytes"] == 6282855
        and result["scientific_acceptance"] is False
        and result["hardware_acceptance"] is False
        and result["literal_compiler_rejection"] == "addition/subtraction dimensions differ"
        and result["candidate_spec_sha256"]
        == "82efdeff3818f3f0f4265658f1ecddc4b8a18c3ac80c3a35c2b2400e71a7a021"
        and result["source_eq16_duplicate_beta1"] is True
        and result["source_eq24_zero_hold"] is True,
        "Gu source/model scope mismatch",
    )
    intake = result["intake"]
    require(
        intake
        == dict(
            status="rejected",
            reason="empty or invalid page text; no OCR or guess fallback",
            raw_extract_bytes=50686,
            raw_extract_sha256="9a66932696c69d4b8df0fdfa7d9aac8a233fdf9b33738963b6b8c70f5edbb23d",
            typed_transcription_sha256="2b9889707d72865ed449b78ac8be9791196cf42e26c6138bfe908c401d6061f3",
            page_control_glyph_locations=[
                [9, 2192, 16],
                [9, 2194, 17],
                [9, 2196, 16],
                [9, 2198, 17],
                [18, 1699, 16],
                [18, 1701, 17],
                [18, 1818, 16],
                [18, 1820, 17],
                [19, 1156, 19],
                [19, 1265, 18],
            ],
        ),
        "Gu source extraction identity mismatch",
    )
    true = 1 / 0.00435
    require(
        close(result["true_gain"], true)
        and close(result["literal_unregularized_limit"], 40e-6 * true)
        and close(result["source_iq_at_12nm_a"], 12 / (1.5 * 4 * 0.2748)),
        "Gu source parameter arithmetic mismatch",
    )
    figs = result["source_figures"]
    require(
        [(g["figure"], g["color"]) for g in figs]
        == [(f, c) for f in ("fig10", "fig11a", "fig11b", "fig11c") for c in ("red", "blue")],
        "Gu figure inventory mismatch",
    )
    figure_rows = []
    for g in figs:
        require(
            g["visible"] == (g["visible_columns"] >= 0.5 * g["columns"]),
            "Gu source visible coverage mismatch",
        )
        if g["visible"]:
            lo, hi = g["envelope_with_two_pixel_guard"]
            require(
                lo <= g["median"] <= hi and lo <= true <= hi, "Gu source display range mismatch"
            )
            visible = f"{g['median']:.3f}"
            envelope = f"{lo:.3f}–{hi:.3f}"
        else:
            require(
                g["median"] is None and g["envelope_with_two_pixel_guard"] is None,
                "Gu obscured figure invented value",
            )
            visible = envelope = "不可独立辨认"
        figure_rows.append(
            [
                g["figure"],
                g["color"],
                g["visible_columns"],
                g["columns"],
                visible,
                envelope,
                f"{g['pixel_guard_gain']:.3f}",
            ]
        )
    inventory = [
        (mode, epoch, initial, k, branch)
        for mode in ("small", "large", "unexcited_q")
        for epoch in ("midpoint_command", "start_frame")
        for initial in (10.0, 100.0, 1000.0)
        for k in (1.0, 10.0, 100.0)
        for branch in ("normalized", "literal", "double_weighted")
    ]
    cases = result["cases"]
    require(
        len(cases) == 162
        and inventory
        == [(r["mode"], r["voltage_epoch"], r["initial"], r["k_v"], r["branch"]) for r in cases],
        "Gu estimator inventory mismatch",
    )
    rows = []
    selected = {}
    for r in cases:
        require(
            r["epochs"] == 1999
            and r["compiler_max_error"] == 0
            and 0 <= r["zero_axis_updates"] <= 3998
            and 0 <= r["negative_axis_updates"] <= 3998
            and len(r["trace"]) == 20
            and r["trace"][-1][1:] == r["terminal"]
            and all(
                len(p) == 3
                and all(math.isfinite(v) for v in p)
                and close(p[0], ((i + 1) * 100 + 1) * 40e-6 if i < 19 else 0.08)
                for i, p in enumerate(r["trace"])
            ),
            "Gu retained sample identity mismatch",
        )
        rows.append(
            [
                r["mode"],
                r["voltage_epoch"],
                r["initial"],
                r["k_v"],
                r["branch"],
                f"{r['terminal'][0]:.6f}",
                f"{r['terminal'][1]:.6f}",
                r["zero_axis_updates"],
                r["negative_axis_updates"],
            ]
        )
        if r["initial"] == 100.0 and r["k_v"] == 10.0 and r["branch"] == "normalized":
            selected[(r["mode"], r["voltage_epoch"])] = r
    require(
        len(selected) == 6
        and selected[("unexcited_q", "midpoint_command")]["terminal"][1] == 100.0
        and selected[("unexcited_q", "start_frame")]["terminal"][1] < 0.0
        and selected[("unexcited_q", "start_frame")]["negative_axis_updates"] == 1479,
        "Gu unexcited epoch counterexample lost",
    )
    parity = max(result["native_parity_a"].values())
    require(
        result["native_intervals"] == 6000
        and set(result["native_parity_a"]) == {"large", "small", "unexcited_q"}
        and parity < 3e-11
        and sum(r["epochs"] for r in cases) == 323838,
        "Gu native parity inventory mismatch",
    )
    return {
        "figures": figure_rows,
        "rows": rows,
        "selected": selected,
        "true": true,
        "parity": parity,
    }


def table(headers, rows):
    def cells(tag, values):
        return "".join(f"<{tag}>{escape(str(v))}</{tag}>" for v in values)

    return (
        "<div style='overflow-x:auto'><table><thead><tr>"
        + cells("th", headers)
        + "</tr></thead><tbody>"
        + "".join("<tr>" + cells("td", r) + "</tr>" for r in rows)
        + "</tbody></table></div>"
    )


def plot(selected):
    # Only retained estimator samples, normalized branch; no author digitized time series.
    points_by_mode = [(key, val["trace"]) for key, val in selected.items()]
    low = min(p[2] for _, values in points_by_mode for p in values)
    high = max(p[2] for _, values in points_by_mode for p in values)
    span = max(high - low, 1e-9)
    colors = {"small": "#2563eb", "large": "#047857", "unexcited_q": "#b91c1c"}
    curves = []
    for (mode, epoch), values in points_by_mode:
        points = " ".join(
            f"{45 + p[0] / 0.08 * 590:.2f},{15 + (high - p[2]) / span * 145:.2f}" for p in values
        )
        dash = ' stroke-dasharray="5 4"' if epoch == "start_frame" else ""
        curves.append(
            f'<polyline stroke="{colors[mode]}" fill="none" stroke-width="1.5"'
            f'{dash} points="{points}"><title>{mode} {epoch}</title></polyline>'
        )
    return (
        f'<svg role="img" aria-label="retained q gain estimator samples" viewBox="0 0 660 190">'
        f'<path d="M45 15V160H635" stroke="#333" fill="none"/>'
        f'<text x="2" y="20">{high:.1f}</text><text x="2" y="160">{low:.1f}</text>'
        '<text x="45" y="183">0ms</text><text x="595" y="183">80ms</text>'
        + "".join(curves)
        + "</svg>"
    )


def render_local_gu_adaptive_gain(view):
    figures = table(
        ["源图", "颜色", "可辨像素列", "总列", "中值 H⁻¹", "两像素保护范围 H⁻¹", "保护半宽 H⁻¹"],
        view["figures"],
    )
    rows = table(
        [
            "工程激励",
            "电压表示",
            "初始值",
            "k1 V",
            "解释",
            "d终值",
            "q终值",
            "轴零差次数",
            "轴负增益次数",
        ],
        view["rows"],
    )
    return f"""<section id="local-gu-adaptive-gain" class="local-paper-evidence">
<h2>Gu 等 2026：自适应增益电流增量辨识</h2>
<p>DOI {DOI}，CC BY 4.0，原始20页PDF严格导入拒绝：9/18/19页十个控制字形，
保留原始提取哈希及位置，以独立人工核对的转录编译，不清洗原文。
6,000个原生保持区间，162组增益辨识分支，323,838个辨识时刻（每次双轴），
独立增广矩阵指数电流差 {view["parity"]:.3e}A，归一化候选编译误差为零。
<strong>非作者完整MPC、LESO、启动速度闭环或硬件复现。</strong></p>
<h3>源图增益目标与终段显示</h3>
<p>源表3：300V、25kHz、Ld=Lq=4.35mH，Rs=.559Ω、磁链.2748Wb、4极对，
600rpm/12Nm。理论1/L={view["true"]:.6f}H⁻¹。Fig10终段显示两色包络都包含目标，
Fig11原作者启动0→600rpm与初始10/100/1000，但蓝色被覆盖，仅4–9像素列，
不补画或推断其原始轨迹。终段色像素范围为有限显示窗口、有±2像素保护，
不是作者原始采样、完整波形或收敛时长。</p>{figures}
<h3>公式量纲、零更新与电压时刻</h3>
<p>Eq18按原文为电流增量x(k)−x(k−1)，右边alpha·u+F是电流变化率，
少Ts归一化。原式Eq21的量纲编译失败：addition/subtraction dimensions differ。
候选使用两次增量差/Ts；Eq21/23当du=0时sign(0)=0，分母分子均可能为0，
依Eq24显式保持前值。Eq24记号歧义另保留双重加权解释；Eq16重复beta1，
未替作者改写LESO。无原作者k1和电压激励。</p>
<p>固定600rpm，12Nm平衡点，独立工程刺激±1/20V，以及q轴未激励负例。
中点电压指令与起始旋转坐标表示分别保留；不是作者实际测量时刻。
初值100、工程k1=10V、大激励中点归一化终值229.708430/229.837974H⁻¹；
未归一化数值0.009188/0.009194是A/V量纲，不能与H⁻¹直接并图。
未激励q轴中点精确冻结100；起始坐标表示引入近零/相关激励，
终值−3.555264，1479次负增益更新，未偷偷夹限。不是原作者故障归因。</p>
<h4>实际保留的q轴归一化估计样本</h4>
<p>初值100、k1=10V；蓝小激励、绿大激励、红q未激励；
实线中点指令，虚线起始坐标。各20个实际保留的模型样本，
连线仅作显示；未补0ms起点，无原作者图线。</p>{plot(view["selected"])}
<details><summary>全部162组辨识结果（原式数值独立量纲）</summary>{rows}</details>
<p>没有原作者虚拟矢量时序、实际k1、启动速度轨迹或硬件采集记录，
不能把局部增益辨识条件当作原论文完整数值或实机验收。</p>
<p><small>原文 SHA-256：{SOURCE_SHA}<br>审阅渲染 SHA-256：{PAGE_SHA}<br>
代码 SHA-256：{ENTRY_SHA}<br>结果 SHA-256：{RESULT_SHA}<br>
收据 SHA-256：{RECEIPT_SHA}</small></p></section>"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    html = render_local_gu_adaptive_gain(load_gu_adaptive_gain_projection(args.root))
    with args.out.open("x", encoding="utf-8") as f:
        f.write(
            "<!doctype html><html lang='zh-CN'><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>Gu 本地证据</title><style>body{font:16px system-ui;"
            "max-width:1100px;margin:auto;padding:1rem}table{border-collapse:collapse;"
            "margin:1rem 0}td,th{border:1px solid #ccc;padding:.3rem}th{background:#eee}"
            "small{overflow-wrap:anywhere}svg{width:100%;max-width:900px}</style>"
            "<body>" + html + "</body></html>"
        )


if __name__ == "__main__":
    main()
