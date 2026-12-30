"""Private Hu Fig13 source interval/native holdout evidence, no source image loading."""
import argparse
import json
import math
import os
from html import escape
from pathlib import Path

from benchmarks import hu_fig13_source_holdout as source
from tools.workbench.paper_lc_evidence import _digest, _file, require

RESULT_SHA = "8d0fac5503fec1b2d228266e0713c7e2db75bd0dc0fef9340b480683f4dd9ba6"
RECEIPT_SHA = "e1ad2ee470a762e39c8f8e5b796b263eb77b59d0f5a21ba64a61a058f94485a0"
ENTRY_SHA = "aae483cc9eda215139175bfbaee5a5ae42acccd6a1a8566dbb7e5f99889a8172"
ROOT = Path(__file__).resolve().parents[2]
VARIANTS = ("nominal", "printed_beta")
LABELS = {"nominal": "标称行列式 β", "printed_beta": "印刷 β 读法"}
COLORS = {"nominal": "#157462", "printed_beta": "#c55027"}


def _json(root, name, size, digest):
    raw = _file(root, name).read_bytes()
    require(len(raw) == size and _digest(raw) == digest, "Hu Fig13 summary byte identity mismatch")

    def unique(items):
        obj = {}
        for k, v in items:
            require(k not in obj, "duplicate Hu Fig13 summary key")
            obj[k] = v
        return obj

    obj = json.loads(raw, object_pairs_hook=unique)
    require(type(obj) is dict and source.encode(obj) == raw, "noncanonical Hu Fig13 summary")
    return obj


def load_hu_fig13_projection(root, receipt_sha=RECEIPT_SHA):
    require(receipt_sha == RECEIPT_SHA, "untrusted Hu Fig13 receipt")
    root = Path(os.path.abspath(root))
    receipt = _json(root, "receipt.json", 181, RECEIPT_SHA)
    result = _json(root, "result.json", 911125, RESULT_SHA)
    entry = _file(ROOT, "benchmarks/hu_fig13_source_holdout.py")
    require(
        Path(source.__file__).resolve() == entry and _digest(entry.read_bytes()) == ENTRY_SHA
        and result["entry_sha256"] == ENTRY_SHA and result["core_pins"] == source.PINS
        and all(_digest(_file(ROOT, f).read_bytes()) == digest for f, digest in source.PINS.items())
        and receipt == {"source_pdf_sha256": source.PDF_SHA, "result_sha256": RESULT_SHA},
        "Hu Fig13 canonical benchmark/core and source receipt mismatch",
    )
    require(result["doi"] == source.DOI and result["source_pdf_sha256"] == source.PDF_SHA
            and result["source_pdf_bytes"] == source.PDF_BYTES
            and result["source_page_rgb_sha256"] == source.PAGE_SHA
            and result["source_clock_s"] == .001 and result["switching_hz"] == 2000
            and result["controller_K"] == .5 and result["controller_alpha"] == .1
            and result["source_reference_A"] == [1.6, 6.6] and result["n"] == 4
            and math.isclose(result["effective_flux_proxy_from_prior_fig12"], .08853483980539,
                             rel_tol=1e-10)
            and not result["original_numerical_reproduction"] and not result["hardware_acceptance"],
            "Hu Fig13 source scope mismatch")
    samples = result["source_samples"]
    require(set(samples) == {"1", "2", "3", "4"}, "Hu Fig13 source panel inventory")
    unresolved = ambiguous = 0
    for m in range(1, 5):
        s = samples[str(m)]["samples"]
        require([p["k_after_command"] for p in s] == list(range(13)),
                "Hu Fig13 source epoch inventory differs")
        for p in s:
            for axis in ("d", "q"):
                a = p[axis]
                variants = a["variants"]
                require(len(variants) == 9 and len({(v["threshold"], v["offset_px"])
                                                 for v in variants}) == 9,
                        "Hu Fig13 source aperture variant inventory")
                resolved = [v for v in variants if "status" not in v]
                require(len(variants)-len(resolved) == a["unresolved_variants"]
                        and a["any_ambiguous_group"] == any(v["plausible_groups"] > 1
                                                          for v in resolved),
                        "Hu Fig13 unresolved/ambiguous source aperture mismatch")
                unresolved += a["unresolved_variants"]
                ambiguous += a["any_ambiguous_group"]
                for key in ("primary_bounds_a", "wide_bounds_a"):
                    expect = [min(v[key][0] for v in resolved), max(v[key][1] for v in resolved)]
                    require(a[key] == expect and all(math.isfinite(x) for x in expect),
                            "Hu Fig13 source interval mismatch")
        first, baseline = s[1]["q"]["wide_bounds_a"], s[0]["q"]["wide_bounds_a"]
        require(samples[str(m)]["visible_first_increment_guard_a"]
                == [first[0]-baseline[1], first[1]-baseline[0]],
                "Hu Fig13 first increment bound mismatch")
        lo, hi = samples[str(m)]["first_increment_common_axis_guard_a"]
        target = source.model.FIRST_Q.get(m, 0.)
        require(lo <= target <= hi, "Hu first increment label / zero mismatch")
    require(unresolved == 1 and ambiguous == 4
            and samples["4"]["m_equals_n_zero_increment_within_guard"] is True,
            "Hu Fig13 source uncertainty gate mismatch")
    branches = result["native_branches"]
    require([(b["m"], b["variant"]) for b in branches]
            == [(m, v) for m in range(1, 5) for v in VARIANTS], "Hu native branch inventory")
    for b in branches:
        m, variant = b["m"], b["variant"]
        report = b["native_report"]
        native = b["actual_native_samples"]
        compare = b["comparison"]
        require(report["m"] == m and report["variant"] == variant and report["ts_s"] == .001
                and report["n"] == 4 and report["clips"] == 0
                and report["max_native_exact_a"] < 1e-7 and len(native) == 43
                and len(compare) == 13,
                "Hu Fig13 native condition/reference mismatch")
        for k, row in enumerate(native):
            require(row["k"] == k and math.isclose(row["time_s"], .001*k, abs_tol=1e-15)
                    and row["clip"] == 0, "Hu Fig13 native clock mismatch")
        counts = {axis: {"primary": 0, "wide": 0} for axis in ("d", "q")}
        for k, c in enumerate(compare):
            require(c["k_after_command"] == k, "Hu Fig13 comparison clock mismatch")
            for axis in ("d", "q"):
                value = native[25+k]["i"+axis]
                obs = samples[str(m)]["samples"][k][axis]
                require(c["native_a"][axis] == value and math.isfinite(value),
                        "Hu Fig13 native comparison source mismatch")
                for level in ("primary", "wide"):
                    lo, hi = obs[level+"_bounds_a"]
                    inside = lo <= value <= hi
                    require(c["axis"][axis]["inside_"+level] == inside,
                            "Hu Fig13 native/source guard mismatch")
                    counts[axis][level] += inside
                lo, hi = obs["wide_bounds_a"]
                require(c["axis"][axis]["outside_wide_a"] == max(lo-value, value-hi, 0.),
                        "Hu Fig13 failed source gate magnitude mismatch")
        require(counts == b["counts_in_guard"], "Hu Fig13 containment count mismatch")
    require(sum(b["counts_in_guard"]["q"]["wide"] for b in branches
                if b["variant"] == "nominal") == 48
            and sum(b["counts_in_guard"]["q"]["wide"] for b in branches
                    if b["variant"] == "printed_beta") == 43,
            "Hu Fig13 retained failed source comparisons differ")
    return {"samples": samples, "branches": branches, "unresolved": unresolved,
            "ambiguous": ambiguous}


def _table(headers, rows):
    return ("<table><thead><tr>"+"".join(f"<th>{escape(str(h))}</th>" for h in headers)
            +"</tr></thead><tbody>"+"".join("<tr>"+"".join(f"<td>{escape(str(x))}</td>"
            for x in row)+"</tr>" for row in rows)+"</tbody></table>")


def _range(v):
    return " – ".join(f"{x:.3f}" for x in v)


def _plot(samples, branches, name):
    """Verified display bounds and native sampled points; no source curve."""
    axis = name[-1]
    values = [x for p in samples for x in p[axis]["wide_bounds_a"]]
    values += [c["native_a"][axis] for b in branches for c in b["comparison"]]
    lo, hi = min(values), max(values)
    margin = max((hi-lo)*.1, .05)
    lo, hi = lo-margin, hi+margin
    width, height, left, top = 680, 205, 55, 15

    def xx(k):
        return left+k*600/12

    def yy(v):
        return top+148*(hi-v)/(hi-lo)

    body = []
    for v in (lo, (lo+hi)/2, hi):
        body.append(f'<line x1="{left}" x2="{width-20}" y1="{yy(v):.2f}" y2="{yy(v):.2f}" '
                    'stroke="#eee"/>'
                    f'<text x="3" y="{yy(v)+4:.2f}">{v:.2f}</text>')
    for k, p in enumerate(samples):
        a = p[axis]
        lower, upper = a["wide_bounds_a"]
        dash = ' stroke-dasharray="3 3"' if a["any_ambiguous_group"] else ""
        body.append(f'<line x1="{xx(k):.2f}" x2="{xx(k):.2f}" '
                    f'y1="{yy(lower):.2f}" y2="{yy(upper):.2f}" '
                    f'stroke="#999" stroke-width="3"{dash}/>')
        lower, upper = a["primary_bounds_a"]
        body.append(f'<line x1="{xx(k):.2f}" x2="{xx(k):.2f}" '
                    f'y1="{yy(lower):.2f}" y2="{yy(upper):.2f}" '
                    'stroke="#333" stroke-width="2"/>')
        if a["unresolved_variants"]:
            body.append(f'<text x="{xx(k)-5:.2f}" y="{yy(a["wide_bounds_a"][1])-4:.2f}">*</text>')
        body.append(f'<text x="{xx(k)-3:.2f}" y="181">{k}</text>')
    for branch in branches:
        v = branch["variant"]
        for i, c in enumerate(branch["comparison"]):
            body.append(f'<circle cx="{xx(i)+(-2 if v == "nominal" else 2):.2f}" '
                        f'cy="{yy(c["native_a"][axis]):.2f}" r="3" fill="{COLORS[v]}"/>')
    body.append('<text x="260" y="199">指令改变后的采样号 k（Ts=1ms）</text>')
    return (f'<svg role="img" aria-label="{escape(name)}" viewBox="0 0 {width} {height}">'
            +"".join(body)+"</svg>")


def render_local_hu_fig13(view):
    samples, branches = view["samples"], view["branches"]
    first = _table(["m", "共同轴守恒的首增量区间 (A)", "印刷标签 / m=n 理想首增量 (A)"],
                   [[m, _range(c["first_increment_common_axis_guard_a"]),
                     c["printed_first_increment_a"] if m != "4" else 0.]
                    for m, c in samples.items()])
    counts = []
    misses = []
    for b in branches:
        for axis in ("d", "q"):
            c = b["counts_in_guard"][axis]
            counts.append([b["m"], LABELS[b["variant"]], axis, c["primary"], c["wide"], 13])
            for p in b["comparison"]:
                a = p["axis"][axis]
                if not a["inside_wide"]:
                    misses.append([b["m"], LABELS[b["variant"]], axis, p["k_after_command"],
                                   f"{p['native_a'][axis]:.4f}", f"{a['outside_wide_a']:.4f}"])
    count_table = _table(["m", "控制器读法", "轴", "主区间内", "宽区间内", "总共"], counts)
    miss_table = _table(["m", "控制器读法", "轴", "k", "原生电流 (A)", "超宽区间 (A)"], misses)
    charts = []
    for m in range(1, 5):
        b = [p for p in branches if p["m"] == m]
        for axis in ("d", "q"):
            charts.append(f"<h4>m={m}，{axis}轴 (A)</h4>"
                          +_plot(samples[str(m)]["samples"], b, f"m={m} {axis}"))
    return f"""<section id="local-hu-fig13" class="local-paper-evidence">
<h2>Hu FSCD 图13：原图每拍区间与 OEAL 原生模型留出比较</h2>
<p>DOI {source.DOI}，机构库作者接受稿，仅限个人使用；保留原固定24论文和历史首增量
图注证据。此处只展示原图派生读数区间及实际原生模型样点，无原图图像或源数据。</p>
<p><strong>不是原始 ADC 轨迹复现；完整论文、硬件、真实 PWM 及控制器精确参数均未验收。</strong></p>
<p>1500rpm、5极对、R=.57Ω、Ld=Lq=3.75mH、300V，fs1kHz、fsw2kHz；
n=4，K=.5，αA=.1，iq 1.6→6.6 A，id=0。有效磁链代理0.088535Wb沿用先前图12标定，
非实测磁链。标称行列式 β 与印刷 β 两种冻结读法，不从图13重整定。</p>
<p>4组×13拍×2轴=104个可见测量区间；936种颜色、位置变体，{view["unresolved"]}个未解析，
{view["ambiguous"]}个存在竞争色簇。主/宽保护分别采用±1/2px的轴与墨迹敏感性，不是统计置信区间。
源图x轴每1ms格距读取，不重建原始电流波形。</p>
<h3>首增量：共用纵轴标定抵消零点误差</h3>{first}
<p>三个印刷首增量均在区间内；m=n=4的首增量含零，与第二拍开始响应一致，不单独证明硬件时钟。</p>
<h3>原图区间与原生采样点</h3>
<p>灰色=宽区间，深灰=主区间，灰色虚线=竞争色簇，*=一个未解析变体。
<span style="color:{COLORS['nominal']}">● 标称行列式 β</span>，
<span style="color:{COLORS['printed_beta']}">● 印刷 β</span>。
散点仅是实际原生模型每拍采样，不连接为原文曲线。</p>
{"".join(charts)}
<h3>留出通过范围与失败点</h3>
<p>8×43=344个计算周期，1376个保持槽，0裁剪；原生与独立解析最大差≤6.45e−9 A。
q轴标称40/52主→48/52宽，印刷35/52主→43/52宽；d轴两分支宽区间均51/52。
这些不是完整论文通过或作者模型选择。</p>{count_table}
<details open><summary>全部超出宽区间的实际原生样点</summary>{miss_table}</details>
<p><small>源 PDF SHA-256：{source.PDF_SHA}<br>结果 SHA-256：{RESULT_SHA}<br>
收据 SHA-256：{RECEIPT_SHA}</small></p></section>"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    html = render_local_hu_fig13(load_hu_fig13_projection(args.root))
    with args.out.open("x", encoding="utf-8") as f:
        f.write("<!doctype html><html lang='zh-CN'><meta charset='utf-8'>"
                "<meta name='viewport' content='width=device-width,initial-scale=1'>"
                "<title>Hu FSCD 本地证据</title><style>body{font:16px system-ui;"
                "max-width:1100px;margin:auto;padding:1rem}table{border-collapse:collapse;"
                "margin:1rem 0}th,td{border:1px solid #ccc;padding:.4rem}th{background:#eee}"
                "svg{max-width:100%;height:auto}svg text{font-size:11px}"
                "small{overflow-wrap:anywhere}</style><body>"+html+"</body></html>")


if __name__ == "__main__":
    main()
