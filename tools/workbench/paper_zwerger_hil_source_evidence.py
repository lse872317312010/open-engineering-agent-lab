"""Private Zwerger HIL display derived-summary panel; no HIL replay."""
import argparse
import itertools
import json
import math
import os
from html import escape
from pathlib import Path

from benchmarks import zwerger_hil_source_plateaus as source
from tools.workbench.paper_lc_evidence import _digest, _file, require

RESULT_SHA = "3a00080fc975d4f206aa23291895ea51493b886d3c37fcbb344a6133c372a881"
RECEIPT_SHA = "2b0a2bb1e0ac957d923db436523290ad07561bbe5c2fbb89fdb16a7113e19025"
ENTRY_SHA = "1212d36ba6550f011bd32239dc32388d652cd6f1456c90c385e912a8b950ba0b"
ROOT = Path(__file__).resolve().parents[2]


def _json(root, name, size, digest):
    raw = _file(root, name).read_bytes()
    require(len(raw) == size and _digest(raw) == digest,
            "Zwerger HIL summary byte identity mismatch")

    def unique(items):
        obj = {}
        for key, value in items:
            require(key not in obj, "duplicate Zwerger HIL summary key")
            obj[key] = value
        return obj

    obj = json.loads(raw, object_pairs_hook=unique)
    require(type(obj) is dict, "noncanonical Zwerger HIL JSON")
    normalized = obj.copy()
    if "source_rgb_pages_sha256" in obj:
        normalized["source_rgb_pages_sha256"] = {int(k): v for k, v
                                                 in obj["source_rgb_pages_sha256"].items()}
    require(source.encode(normalized) == raw, "noncanonical Zwerger HIL JSON")
    return obj


def _same(a, b):
    return math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)


def load_zwerger_hil_source_projection(root, receipt_sha=RECEIPT_SHA):
    require(receipt_sha == RECEIPT_SHA, "untrusted Zwerger HIL receipt identity")
    root = Path(os.path.abspath(root))
    receipt = _json(root, "receipt.json", 181, RECEIPT_SHA)
    result = _json(root, "result.json", 277300, RESULT_SHA)
    entry = _file(ROOT, "benchmarks/zwerger_hil_source_plateaus.py")
    pmsm = _file(ROOT, "src/oeal/models/pmsm.py")
    require(
        Path(source.__file__).resolve() == entry and _digest(entry.read_bytes()) == ENTRY_SHA
        and result["entry_sha256"] == ENTRY_SHA
        and Path(source.pmsm.__file__).resolve() == pmsm
        and _digest(pmsm.read_bytes()) == result["native_pmsm_entry_sha256"] == source.PMSM_SHA
        and receipt == {"source_pdf_sha256": source.PDF_SHA, "result_sha256": RESULT_SHA},
        "Zwerger HIL canonical entry/core receipt mismatch",
    )
    require(
        result["doi"] == source.DOI and result["source_pdf_sha256"] == source.PDF_SHA
        and result["source_pdf_bytes"] == source.PDF_BYTES
        and result["source_rgb_pages_sha256"] == {str(k): v for k, v in source.PAGES.items()}
        and result["source_license"] == "CC BY 4.0"
        and result["original_numerical_reproduction"] is False
        and result["independent_hardware_validation"] is False
        and result["source_torque_ripple_report_percent"] == 12
        and result["prior_engineering_p"] == 4 and result["prior_engineering_flux_wb"] == .08,
        "Zwerger HIL original source and scientific scope mismatch",
    )
    plateaus = result["source_visible_plateaus"]
    require(len(plateaus) == 4 and len(result["conditional_native_eq7_proxy"]) == 4,
            "Zwerger HIL plateau inventory mismatch")
    for i, pt in enumerate(plateaus):
        require(pt["source_desired_plateau_nm"] == source.TORQUES[i]
                and pt["time_aperture_s"] == list(source.WINDOWS[i]), "Zwerger aperture mismatch")
        for signal in ("torque", "id", "iq", "Ld", "Lq"):
            colors = ("red",) if signal == "torque" else ("red", "blue")
            for c in colors:
                x = pt[signal][c]
                rows = x["variant_rows"]
                valid = [v for v in rows if "status" not in v]
                require(len(rows) == 9 and len({(v["threshold"], v["x_shift_px"])
                                              for v in rows}) == 9 and valid
                        and len(rows)-len(valid) == x["missing_variants"]
                        and x["visible_column_fraction_min"]
                        == min(v["visible_column_fraction"] for v in valid)
                        and x["any_boundary_touched"]
                        == any(v["aperture_boundary_touched"] for v in valid),
                        "Zwerger display coverage/edge variant mismatch")
                a = [min(v["min_bounds"][0] for v in valid),
                     max(v["max_bounds"][1] for v in valid)]
                b = [min(v["wider_envelope_guard"][0] for v in valid),
                     max(v["wider_envelope_guard"][1] for v in valid)]
                require(a == x["visible_envelope_guard"] and b == x["wider_envelope_guard"],
                        "Zwerger display bounds mismatch")
        for axis in ("Ld", "Lq"):
            a, b = (pt[axis][c] for c in ("blue", "red"))
            for bounds, gap in (("visible_envelope_guard", "visible_gap_guard_h"),
                                ("wider_envelope_guard", "wider_visible_gap_guard_h")):
                xa, xb = a[bounds], b[bounds]
                require(pt[axis][gap] == max(xa[0]-xb[1], xb[0]-xa[1], 0.),
                        "Zwerger per-plateau visible gap mismatch")
        ripple = pt["torque"]["visible_peak_to_peak_over_command_percent_guard"]
        expected = [100*x/source.TORQUES[i] for x in pt["torque"]["red"]["visible_span_guard"]]
        require(ripple == expected, "Zwerger conditional torque span ratio mismatch")
        proxy = result["conditional_native_eq7_proxy"][i]
        bounds = [pt[k]["blue"]["visible_envelope_guard"] for k in ("id", "iq", "Ld", "Lq")]
        values = [6*iq*(.08+(ld-lq)*id_) for id_, iq, ld, lq in itertools.product(*bounds)]
        t = pt["torque"]["red"]["visible_envelope_guard"]
        psi = [v/(6*iq)-(ld-lq)*id_ for v, id_, iq, ld, lq in itertools.product(t, *bounds)]
        require(all(_same(a, b) for a, b in zip(
            (min(values), max(values)), proxy["proxy_visible_corner_torque_nm"], strict=True))
            and [min(psi), max(psi)] == proxy["conditional_p4_flux_interval_wb"]
            and proxy["source_visible_torque_nm"] == t
            and proxy["proxy_visible_envelopes_overlap"] is True,
            "Zwerger conditional Eq7 display arithmetic mismatch")
    require(plateaus[-1]["Ld"]["visible_gap_guard_h"] > 0
            and plateaus[-1]["Ld"]["wider_visible_gap_guard_h"] == 0
            and plateaus[-1]["torque"]["red"]["any_boundary_touched"],
            "Zwerger final torque/inductance uncertainty lost")
    counts = result["printed_operation_arithmetic"]
    require(counts == json.loads(json.dumps(source.printed_counts()))
            and counts["decoupled_single"]["sum_formula"] == [48, 34]
            and counts["full"]["sum_formula"] == [340, 288]
            and counts["full"]["sum_printed_cells"] == [336, 288]
            and counts["full"]["total"] == [144, 288], "Zwerger printed arithmetic mismatch")
    return {"plateaus": plateaus, "operation_counts": counts,
            "proxy": result["conditional_native_eq7_proxy"]}


def _table(headers, rows):
    return ("<table><thead><tr>"+"".join(f"<th>{escape(str(h))}</th>" for h in headers)
            +"</tr></thead><tbody>"+"".join("<tr>"+"".join(f"<td>{escape(str(x))}</td>"
            for x in row)+"</tr>" for row in rows)+"</tbody></table>")


def _range(v, scale=1.):
    return " – ".join(f"{x*scale:.3f}" for x in v)


def _bands(plateaus, axis):
    """Only verified visible source interval bars, never digitized waveform."""
    rows = [p[axis][c]["wider_envelope_guard"] for p in plateaus for c in ("blue", "red")]
    lo, hi = min(v[0] for v in rows), max(v[1] for v in rows)
    width = 650
    def x(v):
        return 95+440*(v-lo)/(hi-lo)
    parts = []
    for i, p in enumerate(plateaus):
        for j, c in enumerate(("blue", "red")):
            y = 20+42*i+j*12
            color = "#345bb5" if c == "blue" else "#b74630"
            a, b = p[axis][c]["wider_envelope_guard"]
            parts.append(f'<line x1="{x(a):.2f}" x2="{x(b):.2f}" y1="{y}" y2="{y}" '
                         f'stroke="{color}" stroke-width="3" stroke-dasharray="3 2"/>')
            a, b = p[axis][c]["visible_envelope_guard"]
            parts.append(f'<line x1="{x(a):.2f}" x2="{x(b):.2f}" y1="{y}" y2="{y}" '
                         f'stroke="{color}" stroke-width="5"/>')
        parts.append(f'<text x="4" y="{24+42*i}">{p["source_desired_plateau_nm"]:.0f} Nm</text>')
    for v in (lo, (lo+hi)/2, hi):
        parts.append(f'<text x="{x(v)-18:.2f}" y="189">{v*1e6:.1f}</text>')
    parts.append('<text x="275" y="204">电感 (µH)</text>')
    return (f'<svg viewBox="0 0 {width} 215" role="img" aria-label="{axis} guarded bands">'
            +"".join(parts)+"</svg>")


def render_local_zwerger_hil_source(view):
    ps = view["plateaus"]
    rows = []
    torque_rows = []
    for p in ps:
        for axis in ("Ld", "Lq"):
            a = p[axis]
            rows.append([p["source_desired_plateau_nm"], axis,
                         _range(a["blue"]["visible_envelope_guard"], 1e6),
                         _range(a["red"]["visible_envelope_guard"], 1e6),
                         f"{a['visible_center_estimate_minus_actual_h']*1e6:+.3f}",
                         f"{a['visible_gap_guard_h']*1e6:.3f}",
                         f"{a['wider_visible_gap_guard_h']*1e6:.3f}",
                         f"{100*a['blue']['visible_column_fraction_min']:.1f}%"])
        span = p["torque"]
        torque_rows.append([p["source_desired_plateau_nm"], _range(p["time_aperture_s"]),
                            _range(span["visible_peak_to_peak_over_command_percent_guard"]),
                            "是" if span["red"]["any_boundary_touched"] else "否"])
    bands = _table(["Nm", "节点", "蓝色先验特性主区间 (µH)", "红色EKF主区间 (µH)",
                    "中心差 (µH)", "主间隙 (µH)", "宽间隙 (µH)", "蓝色最小覆盖"], rows)
    ripple = _table(["Nm", "显示窗口 (s)", "可见峰峰值/命令 (%)", "触及显示边界"], torque_rows)
    proxy = _table(["Nm", "p=4／ψ=.08 条件公式中心(Nm)", "公式角点区间 (Nm)",
                    "原图可见扭矩区间 (Nm)", "条件 p4 磁链范围 (Wb)"],
                   [[p["source_torque_plateau_nm"], f"{p['prior_proxy_center_torque_nm']:.3f}",
                     _range(p["proxy_visible_corner_torque_nm"]),
                     _range(p["source_visible_torque_nm"]),
                     _range(p["conditional_p4_flux_interval_wb"])] for p in view["proxy"]])
    ops = []
    for name, item in view["operation_counts"].items():
        for i, label in enumerate(("乘法", "加法")):
            ops.append(["表1 单个解耦" if name == "decoupled_single" else "表2 未解耦", label,
                        item["total"][i], item["sum_printed_cells"][i], item["sum_formula"][i]])
    op_table = _table(["来源", "运算", "印刷总数", "印刷行值之和", "印刷公式求和"], ops)
    return f"""<section id="local-zwerger-hil-source" class="local-paper-evidence">
<h2>Zwerger EKF：原论文 HIL 显示区间及运算计数复核</h2>
<p>DOI {source.DOI}，T. Zwerger、P. Mercorelli，2025，CC BY 4.0。原论文使用 Typhoon HIL402。
蓝色电感是此前台架特性，红色为 EKF 估计。此处仅使用原图派生聚合区间，不读取原图或重画曲线。</p>
<p><strong>不是 HIL 原始运行、独立硬件实验或完整作者模型复现。不推断作者错误。</strong></p>
<h3>四个转矩平台的 Ld / Lq 区间</h3>
<p>20/50/100/150Nm；3阈值及±2px横向位置，轴/墨迹主±2px、宽±4px。
<span style="color:#345bb5">蓝色为先验特性</span>，
<span style="color:#b74630">红色为 EKF</span>；实线主区间，虚线宽区间。
均为可见墨迹，不是统计置信区间；红色可能遮挡蓝色。</p>
<h4>Ld</h4>{_bands(ps, "Ld")}<h4>Lq</h4>{_bands(ps, "Lq")}{bands}
<p>150Nm 的 Ld 主区间分离仅0.402µH，宽保护下消失；不能据此证明一致或不一致。
Lq在高平台宽区间重叠，末端蓝色部分被遮挡；70Nm不是已显示的平台。</p>
<h3>原图扭矩波动语义</h3>{ripple}
<p>论文写12%，但分母及统计窗口未明确；上述仅为可见峰峰值/对应命令，150Nm触及显示边界，
不能当作完整物理波动或论文错误证据。</p>
<h3>现有 OEAL Eq.7 条件转矩核查</h3>
<p>假设此前工程示例 p=4、磁链0.08Wb，而非已知作者参数。四个可见角点区间均与源图显示重叠。
共用显示窗口不证明数据同步；磁链区间宽，不能称为参数辨识，也不能替代 HIL 原模型。</p>{proxy}
<h3>表1、表2 运算计数：保留原印刷与求和</h3>{op_table}
<p>表1 K 加法行原印刷12，按该行公式为5；表2 预测乘法行印刷20，公式24。
两个解耦 EKF 应为表1单个计数×2。上述仅核对印刷的算式和加总，未测 MCU 执行时间；
可能存在未说明的计数约定，不直接改写论文。</p>
<p><small>源 PDF SHA-256：{source.PDF_SHA}<br>结果 SHA-256：{RESULT_SHA}
<br>收据 SHA-256：{RECEIPT_SHA}</small></p></section>"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    html = render_local_zwerger_hil_source(load_zwerger_hil_source_projection(args.root))
    with args.out.open("x", encoding="utf-8") as f:
        f.write("<!doctype html><html lang='zh-CN'><meta charset='utf-8'>"
                "<meta name='viewport' content='width=device-width,initial-scale=1'>"
                "<title>Zwerger HIL 本地证据</title><style>body{font:16px system-ui;"
                "max-width:1100px;margin:auto;padding:1rem}table{border-collapse:collapse;"
                "margin:1rem 0}th,td{border:1px solid #ccc;padding:.4rem}th{background:#eee}"
                "svg{max-width:100%;height:auto}svg text{font-size:11px}"
                "small{overflow-wrap:anywhere}</style><body>"+html+"</body></html>")


if __name__ == "__main__":
    main()
