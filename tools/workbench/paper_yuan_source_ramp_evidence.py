"""Private Yuan Fig12 source-aperture/native width-matched evidence complement."""
import argparse
import json
import math
import os
from html import escape
from pathlib import Path

from benchmarks import yuan_source_speed_ramp as source
from tools.workbench.paper_lc_evidence import _digest, _file, require

RESULT_SHA = "4d2a45f29415f93cdf87168fbfcd26d598aa5ab63b391d6939c60daa77d38b11"
RECEIPT_SHA = "768c639b8b208194de00def5bac19a6752c35a03942a2f7267fd06b6c6051ad3"
ENTRY_SHA = "1255e94569cd03c3e6d1dea075e1ff2ba73ec1d3d4a45c9d8de30c903bf79729"
NATIVE_SHA = "c6fb8ea6390b23475ada8b3b5a6dc4cf77ce377d9e22222c946f33137432125e"
ROOT = Path(__file__).resolve().parents[2]
BRANCHES = ((.37, "constant"), (.64, "constant"), (.64, "stale"))
LABELS = ("β=.37，同步", "β=.64，同步", "β=.64，过时角逆例")
COLORS = ("#176d5e", "#335aab", "#b94a24")


def _json(root, file, size, digest):
    raw = _file(root, file).read_bytes()
    require(len(raw) == size and _digest(raw) == digest, "Yuan summary byte identity mismatch")

    def unique(items):
        obj = {}
        for k, v in items:
            require(k not in obj, "duplicate Yuan JSON key")
            obj[k] = v
        return obj

    obj = json.loads(raw, object_pairs_hook=unique)
    require(type(obj) is dict and source.encode(obj) == raw, "noncanonical Yuan summary")
    return obj


def load_yuan_source_ramp_projection(root, receipt_sha=RECEIPT_SHA):
    require(receipt_sha == RECEIPT_SHA, "untrusted Yuan receipt identity")
    root = Path(os.path.abspath(root))
    receipt = _json(root, "receipt.json", 181, RECEIPT_SHA)
    result = _json(root, "result.json", 104833, RESULT_SHA)
    file = _file(ROOT, "benchmarks/yuan_source_speed_ramp.py")
    native = _file(ROOT, "benchmarks/ab8_yuan_speed_epoch.py")
    require(
        Path(source.__file__).resolve() == file and _digest(file.read_bytes()) == ENTRY_SHA
        and Path(source.native.__file__).resolve() == native
        and _digest(native.read_bytes()) == NATIVE_SHA
        and result["entry_sha256"] == ENTRY_SHA and result["native_entry_sha256"] == NATIVE_SHA
        and all(_digest(_file(ROOT, f).read_bytes()) == h
                for f, h in source.native.PINNED_SOURCES.items()),
        "Yuan canonical benchmark/core identity mismatch",
    )
    require(
        receipt == {"result_sha256": RESULT_SHA, "source_pdf_sha256": source.PDF_SHA}
        and result["doi"] == source.DOI and result["source_pdf_sha256"] == source.PDF_SHA
        and result["source_pdf_bytes"] == source.PDF_BYTES
        and result["source_page9_rgb_sha256"] == source.IMAGE_SHA
        and result["source_controller_ts_s"] == source.native.T
        and result["source_reported_load_command_rpm"] == [400, 900]
        and result["native_source_condition_verified"] is False
        and result["full_original_acceptance"] is False and result["hardware_acceptance"] is False,
        "Yuan source/scientific scope mismatch",
    )
    cases = result["source_fig12_aperture"]
    require(set(cases) == {"1", "2", "3", "4"}, "Yuan source panel inventory mismatch")
    for c in cases.values():
        variants = c["variants"]
        require(len(variants) == 4 and {v["threshold"] for v in variants} == {80, 120, 160, 190}
                and all(v["readable_columns"] >= 400 for v in variants)
                and c["wider_2px_guards"] == [None]*4
                and len(c["current_aperture_variants"]) == 3,
                "Yuan source aperture variant mismatch")
        for v, d in zip(variants, c["nominal_visible_peak_10_90_s"], strict=True):
            delta = v["crossing_x"][1]-v["crossing_x"][0]
            require(math.isclose(delta*.1/source.X_DIV, d, rel_tol=1e-12)
                    and c["guarded_visible_peak_10_90_s"][0] <= d
                    <= c["guarded_visible_peak_10_90_s"][1],
                    "Yuan source visible width mismatch")
        for n in ("d", "q"):
            vs = [v[n]["absolute_excursion_guard_a"] for v in c["current_aperture_variants"]]
            expected = [min(v[0] for v in vs), max(v[1] for v in vs)]
            require(c["absolute_current_excursion_guard_a"][n] == expected,
                    "Yuan source current aperture mismatch")
    widths = cases["4"]["nominal_visible_peak_10_90_s"]
    ramp = round(sum(widths)/len(widths)/.8/source.native.T)*source.native.T
    require(ramp == result["native_linear_ramp_s"] == .1535,
            "Yuan conditional ramp identity mismatch")
    branches = result["native_engineering_branches"]
    require(len(branches) == 3, "Yuan native branch inventory mismatch")
    for branch, (beta, mode) in zip(branches, BRANCHES, strict=True):
        c = branch["condition"]
        require(c == {"beta": beta, "bus": 240.0, "clips": 0, "mismatch": True, "mode": mode,
                      "ramp_s": ramp, "ticks": 1935}
                and branch["retained_columns"] == ["time_s", "omega", "next_d", "next_q", "clipped"]
                and branch["local_independent_a"] <= 1e-7
                and branch["global_independent_a"] <= 2e-6,
                "Yuan native condition or independent reference mismatch")
        rows = branch["retained_native_samples"]
        ids = [*range(0, 1935, 10), 1934]
        require(len(rows) == len(ids) == 195, "Yuan retained sparse native count mismatch")
        for row, tick in zip(rows, ids, strict=True):
            require(len(row) == 5 and all(math.isfinite(q) for q in row)
                    and math.isclose(row[0], tick*source.native.T, abs_tol=1e-15)
                    and row[-1] == 0,
                    "Yuan retained native sample/clock mismatch")
        for axis, i in (("d", 2), ("q", 3)):
            peak = max(abs(r[i]-(3 if axis == "q" else 0)) for r in rows if r[0] >= .01)
            bound = cases["4"]["absolute_current_excursion_guard_a"][axis]
            require(peak <= branch["peak_tracking_a"][axis]+1e-12
                    and branch["peak_tracking_a"][axis] < bound[0]
                    and branch["source_display_guard_intersection"][axis] is False,
                    "Yuan failed source amplitude comparison lost")
    table = result["source_table_ii_printed_us"]
    require(table == [list(row) for row in source.TABLE_II_US]
            and sum(x*1e-6 < source.native.T for row in table for x in row)
            == result["table_ii_entries_below_one_control_sample"] == 16
            and result["source_fig10_caption_first_four_Lc_over_L"] == 1.5
            and result["source_fig10_caption_second_four_Lc_over_L"] == .67
            and result["source_fig10_prose_first_group_reduced_inductance"] is True,
            "Yuan literal TableII/Fig10 ambiguity mismatch")
    return {"cases": cases, "branches": branches, "table": table}


def _span(v, scale=1):
    return " – ".join(f"{x*scale:.3f}" for x in v)


def _table(headers, rows):
    return ("<table><thead><tr>"+"".join(f"<th>{escape(str(h))}</th>" for h in headers)
            +"</tr></thead><tbody>"+"".join("<tr>"+"".join(f"<td>{escape(str(x))}</td>"
            for x in row)+"</tr>" for row in rows)+"</tbody></table>")


def _native_plot(branches, i, name, ref):
    """Actual retained native point samples only; no interpolation or source curve."""
    width, height, left, top = 740, 195, 54, 10
    maxabs = max(abs(row[i]-ref) for b in branches for row in b["retained_native_samples"])
    limit = max(maxabs*1.1, .001)
    def xx(t):
        return left+(t+source.native.T)*660/.194
    def yy(x):
        return top+70*(1-x/limit)
    parts = [f'<line x1="{left}" x2="{width-18}" y1="{yy(0):.2f}" y2="{yy(0):.2f}" '
             'stroke="#bbb"/>']
    for label, value in (("+", limit), ("0", 0), ("−", -limit)):
        val = f"{value:.4f}" if label != "0" else "0"
        parts.append(f'<text x="2" y="{yy(value)+4:.2f}">{val}</text>')
    for b, color in zip(branches, COLORS, strict=True):
        for row in b["retained_native_samples"]:
            parts.append(f'<circle cx="{xx(row[0]):.2f}" cy="{yy(row[i]-ref):.2f}" '
                         f'r="1.35" fill="{color}"/>')
    for t in (0, .05, .1, .15, .19):
        parts.append(f'<text x="{xx(t)-8:.2f}" y="169">{t*1000:.0f}</text>')
    parts.append('<text x="300" y="187">原生模型端点时间 (ms)</text>')
    return (f'<svg viewBox="0 0 {width} {height}" role="img" '
            f'aria-label="{escape(name)}">{"".join(parts)}</svg>')


def render_local_yuan_source_ramp(view):
    cs, bs = view["cases"], view["branches"]
    widths = _table(["方法", "可见峰值10–90% (ms)", "1px保护区间 (ms)",
                      "2px宽保护", "可见d偏差 (A)", "可见q偏差 (A)"],
                    [[k, f"{c['nominal_visible_peak_10_90_s'][0]*1000:.3f}",
                      _span(c["guarded_visible_peak_10_90_s"], 1000), "未解析",
                      _span(c["absolute_current_excursion_guard_a"]["d"]),
                      _span(c["absolute_current_excursion_guard_a"]["q"])]
                     for k, c in cs.items()])
    native_rows = []
    for name, b in zip(LABELS, bs, strict=True):
        for axis in ("d", "q"):
            native_rows.append([name, axis, f"{b['peak_tracking_a'][axis]:.6f}",
                                _span(cs["4"]["absolute_current_excursion_guard_a"][axis]),
                                "未重现（低于可见区间）"])
    native_table = _table(["条件（均240V）", "轴", "原生峰值 (A)", "原图方法4 (A)", "结果"],
                          native_rows)
    settle = _table(["失配条件（印刷单位 µs）", "M1", "M2", "M3", "M4"],
                    [[k, *row] for k, row in zip(("Rc=2Rs", "Rc=0.5Rs", "ψc=2ψ", "ψc=0.5ψ"),
                                               view["table"], strict=True)])
    local = max(b["local_independent_a"] for b in bs)
    glob = max(b["global_independent_a"] for b in bs)
    legend = " &nbsp; ".join(f'<span style="color:{c}">● {escape(label)}</span>'
                             for c, label in zip(COLORS, LABELS, strict=True))
    return f"""<section id="local-yuan-source-ramp" class="local-paper-evidence">
<h2>Yuan PIN：原图转速上升区间与原生电流失配证据</h2>
<p>DOI {source.DOI}，机构库作者接受稿，不认为其为出版社最终勘误版；此面板保留原有96条件实验。
没有原始采样、实际母线、图12增益与负载轨迹。</p>
<p><strong>图12原始幅值未重现，原论文完整模型及硬件未验收；不推断作者错误。</strong></p>
<h3>原图12测得转速的峰值相对10–90%区间</h3>
<p>原文负载指令400→900 rpm；图中实测转速上升后回落。该可见红色曲线测得的是相对峰值宽度，
不是速度命令阶跃或真实采样。2px更宽保护未解析；此前100ms条件仍不能排除。
电流区间按可见格距1A/div条件读取，非同步RMS。</p>{widths}
<h3>新原生试验：153.5ms线性宽度匹配近似</h3>
<p>仅以方法4名义10–90%宽度/0.8构造线性400→900 rpm近似，不复制原测量。
Ts100µs、Rs .6Ω、L1.8mH、ψ .15Wb、4极对；控制器R×2、L×1.5、磁链×1.5，
参考d=0/q=3A。β来自其他测试条件，240V为工程假设，非原台架测得。
3×1935=5805个原生周期、0次裁剪；独立参考最大局部差{local:.3g}A、全局差{glob:.3g}A。</p>
{native_table}
<p>每个支路只保留195个真实原生端点样本（以下散点），不补插值、不重构原文曲线。
峰值来自全周期计算，不一定恰好出现在稀疏显示中。{legend}</p>
<h4>原生 d 电流偏差 (A)</h4>{_native_plot(bs, 2, "native d current error", 0.)}
<h4>原生 q 电流偏差 (A)</h4>{_native_plot(bs, 3, "native q current error", 3.)}
<h3>表II与图10的印刷和术语边界</h3>
<p>表II字面上16项皆为1–2.7µs、小于100µs控制采样；邻近图10标注ms。
保留原印刷单位，不据此证明亚采样调节时间。图10前四条Lc/L=1.5、后四条.67；
正文先讨论减小后讨论增大电感，控制器/物理失配定义待核。</p>{settle}
<p><small>源 PDF SHA-256：{source.PDF_SHA}<br>本地结果摘要 SHA-256：{RESULT_SHA}
<br>收据 SHA-256：{RECEIPT_SHA}</small></p></section>"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    fragment = render_local_yuan_source_ramp(load_yuan_source_ramp_projection(args.root))
    with args.out.open("x", encoding="utf-8") as out:
        out.write("<!doctype html><html lang='zh-CN'><meta charset='utf-8'>"
                  "<meta name='viewport' content='width=device-width,initial-scale=1'>"
                  "<title>Yuan PIN 本地证据</title><style>body{font:16px system-ui;"
                  "max-width:1100px;margin:auto;padding:1rem}table{border-collapse:collapse;"
                  "margin:1rem 0}th,td{border:1px solid #ccc;padding:.4rem}th{background:#eee}"
                  "svg{max-width:100%;height:auto}svg text{font-size:11px}"
                  "small{overflow-wrap:anywhere}</style><body>"+fragment+"</body></html>")


if __name__ == "__main__":
    main()
