"""Private exact Gao Fig3a same-data marker display evidence, no parse/replay."""

import json
from pathlib import Path

from benchmarks import classic_gao_fig3a_temperature as b
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.1109/iros.2017.8206141"
ROW_SHA = "0cf885b69ea438e2c06e355bbabb1c76dfbcdc3293fdbbbb1445f7ed55209414"
MANIFEST_SHA = "5120e28cb86b71d8be8a206c60c0fc5a43860b0b7eac77cdabd1966e6ae2f16e"
HISTORICAL_SHA = "e494e4f0d76eabe090b10f0462f55e94eb417f5ffea81eb48cb09a936d8b00b7"
PDF_SHA = "bd60e493be864429e03e7c77d7dd1b153e536d1012dac8e7b3f0541093ac4313"
RESULT_SHA = "f2138533c451f919832bcaef6b6086263c59bde62a6e4de29cbbf392b919ca07"
CODE_SHA = "0db7970d508c2987cbe0c712809e9207765bb963bfbcbb5c6a23a1305b27d954"
NOTE_SHA = "322315c951ccf05f3688cf69d1f9b1e2b70d11ec3300a89b51c92e066d268ef3"
CODE = "benchmarks/classic_gao_fig3a_temperature.py"


def load_gao_fig3a_temperature_projection(path, result_sha, pdf, row, manifest, historical):
    require(
        type(row) is dict
        and document_hash(row) == ROW_SHA
        and type(manifest) is dict
        and document_hash(manifest) == MANIFEST_SHA
        and type(historical) is dict
        and document_hash(historical) == HISTORICAL_SHA
        and historical["source_artifact_sha256"] == PDF_SHA
        and historical["id"] == "6.2",
        "Gao Fig3a canonical historical/catalog/manifest identity differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Gao Fig3a result required")
    p = Path(path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 14293 and _digest(raw) == RESULT_SHA, "Gao Fig3a aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw,
        "Gao Fig3a canonical result differs",
    )
    p = Path(pdf).absolute()
    q = _file(p.parent, p.name)
    require(q.stat().st_size == 1423712, "Gao exact source size differs")
    source = q.read_bytes()
    require(
        source.startswith(b"%PDF-") and _digest(source) == PDF_SHA, "Gao exact source bytes differ"
    )
    for rel, pin in (b.PINS | {CODE: CODE_SHA, b.NOTE: NOTE_SHA}).items():
        require(_digest(_file(b.ROOT, rel).read_bytes()) == pin, "Gao source/runtime differs")
    require(
        r["doi"].lower() == DOI
        and r["source_pdf_sha256"] == PDF_SHA
        and r["source_pdf_bytes"] == 1423712
        and r["runner_sha256"] == CODE_SHA
        and r["source_note_sha256"] == NOTE_SHA
        and r["runtime_pins"] == b.PINS
        and r["figure"] == "3(a)"
        and r["printed_page"] == 3030
        and r["source_text_range_c"] == [14, 40]
        and r["plotted_temperatures_c"] == list(b.TEMPERATURES)
        and r["marker_count"] == r["compiled_steps"] == 492
        and r["domain_negative_rejections"] == 3
        and r["source_reported_rmspe_less_than"] == 0.02512
        and all(
            r[k] is False
            for k in (
                "held_out",
                "source_raw_data_recovered",
                "original_numerical_acceptance",
                "independent_hardware",
            )
        ),
        "Gao Fig3a reviewed scope differs",
    )
    total = r["total"]
    require(
        total["marker_count"] == 492
        and total["signed_positive"] == 246
        and total["bounded_marker_count"] == total["bounded_overlap_count"] == 480
        and total["ambiguous_sign_excluded"] == 12
        and total["bounded_rmspe_interval"][0] == 0
        and total["bounded_rmspe_interval"][1] > 0.02512
        and total["center_rmspe"] < 0.02512
        and total["temperature_independent_eq8_center_rmspe"] > 0.13
        and total["speed_radians_numeric_wrong_center_rmspe"] > 0.5
        and total["max_compiler_decimal_error_permille"] < 1e-10
        and [x["temperature_c"] for x in r["by_temperature"]] == list(b.TEMPERATURES)
        and all(
            x["all"]["marker_count"] == 82
            and x["all"]["bounded_marker_count"] == 80
            and x["all"]["bounded_overlap_count"] == 80
            and x["forward"]["marker_count"] == x["reverse"]["marker_count"] == 41
            and x["all"]["ambiguous_sign_excluded"] == 2
            for x in r["by_temperature"]
        )
        and r["by_temperature"][-1]["all"]["center_rmspe"] > 0.02512,
        "Gao Fig3a marker/negative evidence differs",
    )
    return r


def render_local_gao_fig3a_temperature(r):
    total = r["total"]
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="gao-fig3a-temperature">',
        "<h4>Gao 经典6.2 · Fig3(a) 温度/速度摩擦源图标记（同标定数据）</h4>",
        "<p>确切第一作者PDF 3030页 Fig3(a)、Eq9及Table I。本文源文字14–40°C，"
        "图例实际15、20、25、30、35、40°C；每温度82个编码圆形矢量对象、正/反各41。"
        "排除连线与图例，保留实际图框内超过±300刻度的两个黑色端点；"
        "部分对象可能重叠遮挡，不称独立可见原样本。坐标为deg/s、"
        "按额定电流千分比‰表示转矩，不推断实际额定Nm。</p>",
        f"<p>原文 <code>{PDF_SHA}</code><br>转写 <code>{NOTE_SHA}</code><br>"
        f"代码 <code>{CODE_SHA}</code><br>聚合 <code>{RESULT_SHA}</code></p>",
        "<p>既有OEAL Eq16在零负载等同Eq9，492次编译模型评估，"
        f"独立Decimal40误差≤{total['max_compiler_decimal_error_permille']:.3e}‰。"
        "无拟合或新动力学实验。全圆形标记外框与横纵轴端独立±0.2pt为"
        "声明的条件图形灵敏度，非统计置信或传感器不确定度。"
        "12个近零速度符号箱仅从区间分析剔除，仍保留中心统计；"
        "480个区间全部相交，不以图形遮挡推断真实实验值。</p>",
        "<table><thead><tr><th>源图例°C</th><th>中心RMSPE%</th>"
        "<th>正/反中心RMSPE%</th><th>符号已定/相容箱</th>"
        "<th>区间RMSPE%</th><th>固定Eq8中心%</th></tr></thead><tbody>",
    ]
    for x in r["by_temperature"]:
        a = x["all"]
        lo, hi = a["bounded_rmspe_interval"]
        parts.append(
            f"<tr><td>{x['temperature_c']}</td><td>{100 * a['center_rmspe']:.4f}</td>"
            f"<td>{100 * x['forward']['center_rmspe']:.4f}/"
            f"{100 * x['reverse']['center_rmspe']:.4f}</td>"
            f"<td>{a['bounded_marker_count']}/{a['bounded_overlap_count']}</td>"
            f"<td>[{100 * lo:.4f},{100 * hi:.4f}]</td>"
            f"<td>{100 * a['temperature_independent_eq8_center_rmspe']:.4f}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>492中心RMSPE "
        f"{100 * total['center_rmspe']:.6f}%，"
        f"480子集中心{100 * total['bounded_subset_center_rmspe']:.6f}%，"
        f"保守区间[0,{100 * total['bounded_rmspe_interval'][1]:.6f}]%；"
        "与作者全有效标定数据报告&lt;2.512%相容，但不能重新认证该指标，"
        "40°C组中心3.116%是不同子集，不判定作者错误。"
        f"温度无关Eq8中心{100 * total['temperature_independent_eq8_center_rmspe']:.4f}%，"
        "把rad/s数值误送入deg/s接口"
        f"{100 * total['speed_radians_numeric_wrong_center_rmspe']:.4f}%，"
        "仅中心负例，非区间模型选择；Kelvin、低于14°C及超100deg/s被源域拒绝。"
        "本面板核验精确源/模型/聚合，不解码原图或重跑。"
        "没有原始数据、独立留出验证、完整科学或硬件验收；"
        "既有Fig2、Fig3(b)、Fig5、Table III和配对辨识保留。</p></section>"
    )
    return "".join(parts)
