"""Operator-local Lan display frequency evidence; no raw source or traces."""

# ruff: noqa: E501
import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = "10.3390/en18164306"
ROOT = Path(__file__).resolve().parents[2]
PDF_SHA = "187b02d6bc51cc2673aee1e92a7e82674787e7cf6fde051478383c28b24a6cd1"
RESULT_SHA = "a5f6bfde9727010d47c4d62bd3f38912f9ea96dd1d4f7127ffcd85478ad63c2c"
RECEIPT_SHA = "9a9f6503cc006592b2536253586595017938b3d06c26811a0c0e61e6f0bb9641"
CODE_SHA = "05e31257bb51883a49dcf67547162a8c9febf2819e998376e95a53905581561e"
CATALOG_SHA = "30aca62bf992018456eb8e3b8219d144088c7a910bc71626070f471f98eb40b6"
ENTRY = "benchmarks/lan_source_bode.py"
PINS = {
    "benchmarks/lan_sweep.py": "9a35d1f84fa4c01254273916f1415078b04a2b3eb39099e4ab4b0ad45302412c",
    "benchmarks/lan_source_fig6.py": "926808787615454897de21c1cfd2a1c782fb00b5cd816753dc0757eb7b836d52",
}


def load_lan_source_bode_projection(result_path, receipt_path, pdf_path, result_sha, catalog_row):
    require(result_sha == RESULT_SHA, "exact Lan frequency aggregate required")
    require(
        isinstance(catalog_row, dict) and document_hash(catalog_row) == CATALOG_SHA,
        "canonical Lan fixed24 row differs",
    )
    for name, digest in {ENTRY: CODE_SHA, **PINS}.items():
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "reviewed Lan code differs")

    def read(path, digest, size):
        p = Path(path).absolute()
        f = _file(p.parent, p.name)
        require(f.stat().st_size == size, "Lan artifact size differs")
        raw = f.read_bytes()
        require(_digest(raw) == digest, "Lan artifact bytes differ")
        return json.loads(raw)

    r = read(result_path, RESULT_SHA, 36781)
    rec = read(receipt_path, RECEIPT_SHA, 317)
    p = Path(pdf_path).absolute()
    require(
        p.resolve() == p and p.is_file() and p.stat().st_size == 5169302,
        "exact unlinked Lan source required",
    )
    require(_digest(p.read_bytes()) == PDF_SHA, "Lan source differs")
    require(
        rec
        == {
            "schema": "oeal.lan-source-bode-receipt/1",
            "result_sha256": RESULT_SHA,
            "source_pdf_sha256": PDF_SHA,
            "benchmark_sha256": CODE_SHA,
        },
        "reviewed receipt differs",
    )
    require(
        r["schema"] == "oeal.lan-source-bode/1"
        and r["doi"] == DOI
        and r["source_pdf_sha256"] == PDF_SHA
        and r["prior_code_sha256"] == PINS
        and r["scientific_acceptance"] == r["hardware_acceptance"] == "not_evaluated",
        "Lan scope differs",
    )
    require(
        len(r["display_rows"]) == 12
        and len(r["eq21_matched"]) == 3
        and [
            sum(x["bands"][i]["marked"]["contains_printed_rounding"] for x in r["display_rows"])
            for i in range(3)
        ]
        == [9, 11, 12],
        "Lan case inventory differs",
    )
    return r


def render_local_lan_source_bode(r):
    def span(x):
        return _h(f"{x[0]:.1f}–{x[1]:.1f}")

    out = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>Lan · Fig15/17 源频率线、Table4/5 与 Eq21 条件比较</h4>",
        "<p>保留原 Fig6 参数辨识、原生扫频证据；本次不重跑模型。原文平滑后频响矢量墨迹，非原始 FFT。开环 0 dB 与闭环 −3 dB 标线分离，另计算 −3.0103 dB 半功率。显示频率外包络并非唯一穿越；±.5/.75/1.5pt 工程孔径独立覆盖各轴锚点及笔迹，不是置信区间。</p>",
        f"<p>PDF <code>{PDF_SHA}</code><br>代码 <code>{CODE_SHA}</code><br>结果 <code>{RESULT_SHA}</code><br>回执 <code>{RECEIPT_SHA}</code></p>",
        "<table><thead><tr><th>图/条件/指标</th><th>源表 Hz</th><th>±.5pt标线</th><th>±.75pt标线</th><th>±1.5pt标线</th></tr></thead><tbody>",
    ]
    for row in r["display_rows"]:
        cells = []
        for b in row["bands"]:
            m = b["marked"]
            cells.append(
                f"{span(m['display_hz'])} / {'相容' if m['contains_printed_rounding'] else '不相容'}"
            )
        out.append(
            f"<tr><td>Fig{row['figure']} {_h(row['condition'])} / {'开环' if row['kind'] == 'open' else '闭环'}</td><td>{row['source_printed_hz']:.1f}</td>"
            + "".join(f"<td>{c}</td>" for c in cells)
            + "</tr>"
        )
    out += [
        "</tbody></table><p>主孔径 9/12 相容；中孔径11/12（Fig15调节后闭环仍不相容），宽孔径12/12。半功率敏感分支计数相同。不能据此认定原作者错误、真实 FFT 或判定算法。</p>",
        "<p>Eq21 精确零极抵消条件：100µs理论响应延迟、100.32µs原文Motor1辨识设计延迟。实际调整后R/L未提供。下表等效设计延迟仅由印刷开环频率反推，不是实际测量或原ADC/PWM时序。</p>",
        "<table><thead><tr><th>γ</th><th>开环预测/源 Hz</th><th>半功率预测/源 Hz</th><th>等效设计延迟 µs（印刷舍入）</th></tr></thead><tbody>",
    ]
    for x in r["eq21_matched"]:
        a, b = x["implied_equivalent_design_delay_us"]
        out.append(
            f"<tr><td>{x['gamma']:.2f}</td><td>{x['predicted_unity_hz']:.2f} / {x['source_unity_hz']:.1f}</td><td>{x['predicted_half_power_hz']:.2f} / {x['source_bandwidth_hz']:.1f}</td><td>{a:.4f}–{b:.4f}</td></tr>"
        )
    out += [
        "</tbody></table><p>三等效区间不交；独立复数传递函数与标量幅值平方误差≤6.67e−16。源实际 R/L、扫频滤波及采样时序未知；不推断作者实现、硬件或完整论文科学验收。</p></div>"
    ]
    return "".join(out)
