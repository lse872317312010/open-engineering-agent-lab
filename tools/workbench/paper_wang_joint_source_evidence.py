"""Private derived-only Wang joint ADRC source display, separate from native model."""
import argparse
import json
import math
import os
from html import escape
from pathlib import Path

from benchmarks import wang_joint_source_measurements as source
from tools.workbench.paper_lc_evidence import _digest, _file, require

RESULT_SHA = "84a5dfc63395ab46708e28ac80515263bee39c111dd7728e63e1a60d5b271384"
RECEIPT_SHA = "e1e9c06ef3ec9af940a292f2aa0b9c8d3854ff76e28924acd89c59f8eeb9dbad"
ENTRY_SHA = "5c7bf23e9915f0811de92aae462142bffe0d0e051a90ba4ff9808b146d28bc39"
ROOT = Path(__file__).resolve().parents[2]
METRIC_LABELS = ("轨迹速度波动 (mm/s)", "关节电机速度波动 (rpm)", "关节角度误差 (角秒)",
                 "振动幅值 (mm)", "振动速度 (mm/s)", "振动加速度 (m/s²)")


def _json(root, name, byte_count, digest):
    raw = _file(root, name).read_bytes()
    require(len(raw) == byte_count and _digest(raw) == digest,
            "Wang joint summary identity mismatch")

    def unique(items):
        result = {}
        for k, v in items:
            require(k not in result, "duplicate Wang joint summary key")
            result[k] = v
        return result

    result = json.loads(raw, object_pairs_hook=unique)
    require(type(result) is dict and source.encoded(result) == raw, "noncanonical Wang joint JSON")
    return result


def load_wang_joint_source_projection(root, receipt_sha=RECEIPT_SHA):
    require(receipt_sha == RECEIPT_SHA, "untrusted Wang joint receipt identity")
    root = Path(os.path.abspath(root))
    receipt = _json(root, "receipt.json", 267, RECEIPT_SHA)
    result = _json(root, "result.json", 62694, RESULT_SHA)
    file = _file(ROOT, "benchmarks/wang_joint_source_measurements.py")
    require(Path(source.__file__).resolve() == file and _digest(file.read_bytes()) == ENTRY_SHA
            and receipt == {"entry_sha256": ENTRY_SHA, "result_sha256": RESULT_SHA,
                            "source_pdf_sha256": source.PDF_SHA},
            "Wang joint canonical source/code receipt mismatch")
    require(
        result["doi"] == source.DOI and result["source_pdf_sha256"] == source.PDF_SHA
        and result["source_pdf_bytes"] == source.PDF_BYTES
        and result["source_license"] == "CC BY 4.0"
        and result["image_identities"] == json.loads(json.dumps(source.PANELS))
        and result["raw_data_available_in_paper"] is False
        and result["author_controller_gains_available"] is False
        and result["original_numerical_reproduction"] is False
        and result["independent_hardware_validation"] is False,
        "Wang joint source/measurement scope mismatch",
    )
    angles, speed = (result[k] for k in ("angle_visible_extrema_arcseconds",
                                        "plateau_visible_extrema_mm_s"))
    require(set(angles) == set(source.ANGLES) and set(speed) == set(source.PLATEAUS),
            "Wang joint measured panel inventory mismatch")
    for name, group in (angles | speed).items():
        rows = group["variants"]
        require(len(rows) == 18 and len({(r["threshold"], r["grid_radius_px"],
                                        r["axis_and_ink_guard_px"]) for r in rows}) == 18
                and all(r["ink_pixels"] >= 100 and r["covered_columns"] >= 100 for r in rows),
                "Wang joint raster variant mismatch")
        for key in ("peak_bounds", "trough_bounds", "half_span_bounds"):
            expect = [min(r[key][0] for r in rows), max(r[key][1] for r in rows)]
            require(group[key] == expect and all(math.isfinite(x) for x in expect),
                    "Wang joint measured interval mismatch: "+name)
    for fig in ("14", "17"):
        a, b = (angles[fig+k]["half_span_bounds"] for k in "ab")
        ratio = [100*b[0]/a[1], 100*b[1]/a[0]]
        comparison = result["angle_half_span_comparison"][fig]
        require(ratio == comparison["half_span_residual_percent_guard"],
                "Wang joint measured half-span ratio mismatch")
    require(result["source_table_comparison"] == source.table_audit(),
            "Wang joint source rounding arithmetic mismatch")
    condition = result["table3_speed_condition"]
    require(condition == {"caption_and_text_mm_s": 300, "table_foc_mm_s": 300,
                          "table_adrc_mm_s": 400, "adrc_display_plateau_has_400_mm_s": False,
                          "matched_source_condition_verified": False}
            and speed["15c"]["peak_bounds"][1] < 400,
            "Wang joint speed-condition ambiguity lost")
    return {"angles": {k: {n: v for n, v in item.items() if n != "variants"}
                       for k, item in angles.items()},
            "speed": {k: {n: v for n, v in item.items() if n != "variants"}
                      for k, item in speed.items()},
            "comparison": result["angle_half_span_comparison"],
            "tables": result["source_table_comparison"]}


def _table(headers, rows):
    return ("<table><thead><tr>"+"".join(f"<th>{escape(str(x))}</th>" for x in headers)
            +"</tr></thead><tbody>"+"".join(
                "<tr>"+"".join(f"<td>{escape(str(x))}</td>" for x in r)+"</tr>" for r in rows)
            +"</tbody></table>")


def _range(values, digits=2):
    return " – ".join(f"{x:.{digits}f}" for x in values)


def _interval_plot(rows, label, lo, hi):
    """Show only already verified aggregate intervals, not reconstructed plotted traces."""
    width, left = 700, 165
    length = width-left-125

    def pos(x):
        return left+(x-lo)/(hi-lo)*length

    body = []
    for i, (name, interval, color) in enumerate(rows):
        y = 25+i*34
        a, b = interval
        body.append(f'<text x="5" y="{y+4}">{escape(name)}</text>'
                    f'<line x1="{pos(a):.2f}" x2="{pos(b):.2f}" y1="{y}" y2="{y}" '
                    f'stroke="{color}" stroke-width="6"/>'
                    f'<circle cx="{pos(a):.2f}" cy="{y}" r="3" fill="{color}"/>'
                    f'<circle cx="{pos(b):.2f}" cy="{y}" r="3" fill="{color}"/>'
                    f'<text x="{width-116}" y="{y+4}">{_range(interval)}</text>')
    return (f'<svg viewBox="0 0 {width} {34*len(rows)+10}" role="img" aria-label="{escape(label)}">'
            +"".join(body)+"</svg>")


def render_local_wang_joint_source(view):
    a, s = view["angles"], view["speed"]
    angle_labels = {"14a": "图14a，50 mm/s FOC", "14b": "图14b，50 mm/s ADRC",
                    "17a": "图17a，300/400 FOC", "17b": "图17b，300/400 ADRC"}
    angle_table = _table(["原图", "正峰 (角秒)", "负谷 (角秒)", "半峰峰值 (角秒)"],
                         [[angle_labels[k], _range(item["peak_bounds"]),
                           _range(item["trough_bounds"]), _range(item["half_span_bounds"])]
                          for k, item in a.items()])
    angle_plot = _interval_plot(
        [(angle_labels[k], item["half_span_bounds"], "#39718e" if k[-1] == "a" else "#27886a")
         for k, item in a.items()], "角误差半峰峰值区间", 0, 35)
    ratios = _table(["原图", "半峰峰值残留比例 (%)", "论文表格 ±之前 / ±之后 (角秒)"],
                    [[k, _range(item["half_span_residual_percent_guard"]),
                      " / ".join(map(str, item["printed_half_span_before_after"]))]
                     for k, item in view["comparison"].items()])
    speed_table = _table(["图15平台", "可见峰值 (mm/s)", "可见谷值 (mm/s)"],
                         [[k, _range(item["peak_bounds"]), _range(item["trough_bounds"])]
                          for k, item in s.items()])
    table_rows = []
    for k, entries in view["tables"].items():
        for label, row in zip(METRIC_LABELS, entries, strict=True):
            table_rows.append(["50" if k == "50" else "300 / 400（冲突）", label,
                               row["printed_before"], row["printed_after"],
                               f"{row['residual_percent']:.2f}",
                               _range(row["residual_rounding_guard_percent"]),
                               f"{row['reported_summary_percent']:.1f}",
                               "是" if row["summary_within_residual_guard"] else "否",
                               "是" if row["summary_within_reduction_guard"] else "否"])
    source_table = _table(["条件 (mm/s)", "指标", "FOC", "ADRC", "残留 (%)",
                           "舍入保护区间 (%)", "原文摘要 (%)", "残留相容", "降幅相容"], table_rows)
    return f"""<section id="local-wang-joint-source" class="local-paper-evidence">
<h2>Wang 关节 ADRC：原论文实测展示与指标复核</h2>
<p>DOI {source.DOI}，Wang、Fang、Xu (2025)，CC BY 4.0。此附加证据不替换原有固定24论文
条目，不修改既有条件式原生关节闭环。</p>
<p><strong>不是原始采样或闭环实验复现；原始数据需作者提供，原增益及精确指标窗口未公开。
不推断作者错误，不接受完整论文或硬件指标。</strong></p>
<h3>原图14、17：双编码器角误差显示范围</h3>
<p>六张原始显示图像、每一张18个阈值及网格排除敏感性变体，轴与像素采用2/4像素独立保护。
以下仅为可见图像聚合边界，未重画原曲线。
角误差有不对称峰谷，半峰峰值不是绝对最大值或 RMS；a/b 时间窗不同。</p>
{angle_plot}{angle_table}{ratios}
<h3>表3速度条件冲突：300 与 400 mm/s</h3>
<p>图15标题、正文和 FOC 表格单元均写300 mm/s，ADRC 表格单元写400 mm/s。
图15(c)中间平台可见速度约300 mm/s；无法确认命令速度或两条件一致。
图15平台取的是约0.6–1.65s，不是表3所述减速波动窗口。</p>
{speed_table}
<h3>表2/3 的原始数值与论文总结比例</h3>
<p>残留比例为 ADRC/FOC，降幅为1−残留；按原表末位取半位舍入保护。
六项总结比例中，仅50 mm/s角误差与任一表内残留区间相容；若把总结理解为降幅，
仅电机速度相容。原文可能使用不同未公布的统计条件，保留不确定性，不改写原数据。</p>
{source_table}
<p><small>源 PDF SHA-256：{source.PDF_SHA}<br>结果摘要 SHA-256：{RESULT_SHA}
<br>证据收据 SHA-256：{RECEIPT_SHA}</small></p>
</section>"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    fragment = render_local_wang_joint_source(load_wang_joint_source_projection(args.root))
    with args.out.open("x", encoding="utf-8") as handle:
        handle.write("<!doctype html><html lang='zh-CN'><meta charset='utf-8'>"
                     "<meta name='viewport' content='width=device-width,initial-scale=1'>"
                     "<title>Wang 关节 ADRC 证据</title><style>body{font:16px system-ui;"
                     "max-width:1100px;margin:auto;padding:1rem}table{border-collapse:collapse;"
                     "margin:1rem 0}th,td{border:1px solid #ccc;padding:.35rem}th{background:#eee}"
                     "svg{max-width:100%;height:auto}svg text{font-size:11px}"
                     "small{overflow-wrap:anywhere}</style><body>"+fragment+"</body></html>")


if __name__ == "__main__":
    main()
