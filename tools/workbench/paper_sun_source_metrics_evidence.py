"""Sun private original printed metrics, supplemental to prior figure audit."""

import json
import math
from decimal import Decimal
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/tie.2025.3552258"
ENTRY = "benchmarks/sun_source_metrics.py"
CODE_SHA = "853a42570b14526ea091ce5ed940501db3709e11854d6980b41c8241f2afb42e"
RESULT_SHA = "e5b199a4e7e1a49cec64b8796dcf6bd809c140eb852ec9609ba52dbf38d33491"
PDF_SHA = "9e562b6b8589a6cb19a5e3810696e619e611f8c278230b65d8c9c73399258d17"
PDF_BYTES = 6566355
ROW_SHA = "178792fe531ccc258b91ed618b885d0a31f95b9e468b6ecc965dd27cd97e4fc3"
MANIFEST_SHA = "dae0b46262a8ea45948ae307fcd1f5cd9bf5d909c763c5079d8b1fef2af646e5"
PINS = {
    ENTRY: CODE_SHA,
    "benchmarks/frontier_sun_figures.py":
        "a0b5b151f3cec1459edf76bc2237842fb0d3bce766de23e8ba54277f4b85555f",
    "benchmarks/ab8_sun_source_math.py":
        "0156703eb99f5ea55295fb5e0b719b3e2d815e1706e2afff7ba36c520a9dd9c1",
    "benchmarks/ab8_sun_native_conditional.py":
        "9ba4ec38a59d618bdcb443e84fc1a27758b852fd8a3a13641f2639a5891d025d",
    "benchmarks/cd_sun_conditional.py":
        "d37ac3af5ff3a7c7b6a8eb7a452e1fc5cc713a3d4a4bbb8eabd58506930c7990",
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/current_control.py":
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2",
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/ir.py": "cd48428285886634162285207235cc74f1ee97beb807a164664359f28302f54b",
}
METHODS = ("MPCC", "MFPCC", "MFPCC-ESO", "VSINC-MFPCC-ESO")
NORMAL = (
    ("41.69", "16.72", ".5896", ".3803"),
    ("41.67", "16.95", ".5087", ".2985"),
    ("41.68", "8.81", ".5838", ".2189"),
    ("41.67", "8.43", ".3289", ".1739"),
)
LABELS = {
    7: NORMAL,
    8: NORMAL,
    10: (
        ("41.87", "12.11", ".5602", ".7626"),
        ("41.9", "11.95", ".8591", ".5559"),
        ("41.83", "10.42", ".7998", ".4187"),
        ("41.86", "10.39", ".6175", ".4874"),
    ),
    11: (
        ("41.59", "20.75", ".6221", ".2975"),
        ("41.7", "20.33", ".5067", ".3071"),
        ("41.68", "9.74", ".4154", ".2765"),
        ("41.69", "9.13", ".2006", ".2878"),
    ),
    12: (
        ("41.69", "11.86", ".9745", ".5832"),
        ("41.71", "12.35", ".6947", ".4294"),
        ("41.64", "9.01", ".3299", ".3873"),
        ("41.68", "8.30", ".2978", ".4721"),
    ),
}
TABLE3 = {
    200: (
        ("5.5013", "2.5165", ".1091", ".1179"),
        ("5.4073", "2.6233", ".1297", ".6535"),
        ("2.9374", "2.3451", ".0188", ".0961"),
        ("2.5929", "2.3016", ".0129", ".0638"),
    ),
    50: (
        ("3.0470", "3.6381", ".1164", "1.2833"),
        ("3.1331", "3.3926", ".1328", ".9098"),
        ("3.0260", "2.6928", ".0546", ".4206"),
        ("2.5787", "2.9318", ".0251", ".4297"),
    ),
}


def _bind(historical, manifest):
    require(
        type(historical) is dict
        and historical.get("doi") == DOI
        and historical.get("group") == "D"
        and historical.get("in_fixed_24") == 1
        and document_hash(historical) == ROW_SHA,
        "Sun historical identity differs",
    )
    require(
        type(manifest) is dict
        and manifest.get("doi") == DOI
        and manifest.get("intake_cohort") == "fixed24"
        and document_hash(manifest) == MANIFEST_SHA,
        "Sun existing source math manifest differs",
    )


def _close(x, y):
    return type(x) in (float, int) and math.isclose(x, y, rel_tol=1e-10, abs_tol=1e-12)


def _validate(r):
    require(
        r["paper_doi"] == "10.1109/TIE.2025.3552258"
        and r["source_pdf_sha256"] == PDF_SHA
        and r["source_pages"] == 10
        and r["source_edition"] == "exact_user_uploaded_final_issue_pdf"
        and r["source_raw_measurement_rows"] == 0
        and r["source_figure_labels_manual_visual"] is True
        and r["source_fig11_12_caption_experiment_prose_simulation"] is True
        and r["source_fig7_fig8_source_conditions_distinct"] is True
        and all(
            r[k] is False
            for k in (
                "source_fig7_fig8_independent_acquisitions_established",
                "source_fft_aperture_known",
                "source_harmonic_mag_units_known",
                "full_paper_acceptance",
                "hardware_acceptance",
                "author_fft_replay",
            )
        ),
        "Sun source/acceptance scope differs",
    )
    require(
        r["source_harmonic_labels"]
        == [
            dict(
                figure=fig,
                method=label,
                frequency_hz_printed=266.67 if fig == 10 else 106.67,
                fundamental_label=row[0],
                source_thd_percent=row[1],
                source_h5_mag=row[2],
                source_h7_mag=row[3],
            )
            for fig, rows in LABELS.items()
            for label, row in zip(METHODS, rows, strict=True)
        ],
        "Sun actual printed spectrum label inventory differs",
    )
    require(
        r["source_fig7_fig8_all_fft_labels_equal"] is True
        and r["source_load_step_fig8_minus_fig7_thd_pp"] == [0.0] * 4,
        "Sun printed Fig7/8 comparison differs",
    )
    compare = r["source_proposed_minus_eso_thd_pp_h5_h7_mag"]
    require(
        [v["figure"] for v in compare] == list(LABELS), "Sun printed comparison inventory differs"
    )
    for v in compare:
        a, b = LABELS[v["figure"]][2:]
        expect = [float(Decimal(y) - Decimal(x)) for x, y in zip(a[1:], b[1:], strict=True)]
        require(v["proposed_minus_eso"] == expect, "Sun harmonic/THD contrast differs")
    pairs = r["source_fig7_fig8_phase_path_pairs"]
    require(
        [(v["method"], v["fig7_vertices"], v["fig8_vertices"]) for v in pairs]
        == [
            (m, a, b)
            for m, a, b in zip(
                METHODS, (8016, 8060, 8056, 7869), (8016, 8060, 8056, 7868), strict=True
            )
        ]
        and r["source_fig8_internal_repeat_paths"] == 4,
        "Sun phase display inventory differs",
    )
    for i, v in enumerate(pairs):
        require(
            v["within_0p002_pt"] is True
            and 0 <= v["max_coordinate_gap_pt"] <= 0.002
            and len(v["translation_pt"]) == 2
            and abs(v["translation_pt"][0] - 263.565) < 0.001
            and abs(v["translation_pt"][1] + 142.583) < 0.001,
            "Sun translated display gap differs",
        )
        require(
            v["omitted_fig7_vertex"] == (2338 if i == 3 else None)
            and (
                0 <= v["omitted_vertex_distance_to_line_pt"] < 1e-6
                if i == 3
                else v["omitted_vertex_distance_to_line_pt"] is None
            ),
            "Sun omitted vertex differs",
        )
    a = r["source_table3"]
    require(
        [v["inductance_controller_percent"] for v in a] == [200, 50]
        and r["source_table3_prose_mpcc_200_iq_error_A"] == 0.0179
        and r["source_table3_printed_mpcc_200_iq_error_A"] == 0.1179,
        "Sun source Table III conflict differs",
    )
    for v in a:
        rows = TABLE3[v["inductance_controller_percent"]]
        require(
            v["rows"]
            == [
                dict(method=m, source_metric_strings=list(row))
                for m, row in zip(METHODS, rows, strict=True)
            ]
            and v["proposed_minus_eso_A"]
            == [float(Decimal(y) - Decimal(x)) for x, y in zip(rows[2], rows[3], strict=True)],
            "Sun Table III arithmetic differs",
        )
    require(
        r["source_control_period_us"] == 100
        and r["source_table2_compute_us_strings"] == ["32.7", "38.5", "34.2", "34.4"]
        and r["source_compute_share_percent"] == [32.7, 38.5, 34.2, 34.4],
        "Sun source compute budget differs",
    )
    return r


def load_sun_metric_projection(result_path, result_sha, source_pdf, historical_row, manifest_row):
    _bind(historical_row, manifest_row)
    require(result_sha == RESULT_SHA, "reviewed Sun source metrics required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Sun result bytes differ")

    def unique(items):
        out = {}
        for k, v in items:
            require(k not in out, "duplicate Sun JSON key")
            out[k] = v
        return out

    r = json.loads(raw, object_pairs_hook=unique)
    require(
        type(r) is dict
        and (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Sun aggregate",
    )
    _validate(r)
    pdf = Path(source_pdf).absolute()
    require(
        pdf.is_file() and pdf.resolve() == pdf and pdf.stat().st_size == PDF_BYTES,
        "exact unlinked user-authorized Sun source required",
    )
    with pdf.open("rb") as f:
        data = f.read(PDF_BYTES + 1)
    require(len(data) == PDF_BYTES and _digest(data) == PDF_SHA, "Sun exact source differs")
    for name, h in PINS.items():
        require(_digest(_file(ROOT, name).read_bytes()) == h, "Sun reviewed code differs")
    return dict(report=r, result_sha=RESULT_SHA, code_sha=CODE_SHA)


def render_local_sun_metric(p):
    r = p["report"]
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="sun-source-metrics">',
        "<h4>Sun · 原文五组频谱标注与 Table II/III 数值补充核查</h4>",
        "<p>用户授权本地最终期刊PDF，保留既有数学、原生条件实验与Fig.7/8图形核对。"
        "本面板增补五组显示标签及表格数值；不提供原图、坐标序列、全文或源数据。</p>",
        f"<p>源PDF <code>{PDF_SHA}</code><br>审核代码 <code>{CODE_SHA}</code><br>"
        f"派生结果 <code>{RESULT_SHA}</code></p>",
        "<h5>20组印刷频谱标签（THD %，5/7次Mag单位未确认）</h5>",
        "<table><thead><tr><th>图</th><th>方法</th><th>标称频率Hz</th><th>基波标注值</th>"
        "<th>THD %</th><th>5次Mag</th><th>7次Mag</th></tr></thead><tbody>",
    ]
    for v in r["source_harmonic_labels"]:
        parts.append(
            f"<tr><td>{v['figure']}</td><td>{v['method']}</td>"
            f"<td>{v['frequency_hz_printed']}</td><td>{v['fundamental_label']}</td>"
            f"<td>{v['source_thd_percent']}</td><td>{v['source_h5_mag']}</td>"
            f"<td>{v['source_h7_mag']}</td></tr>"
        )
    parts += [
        "</tbody></table>",
        "<p>相对ESO，提出方法五组THD均较低；Fig.10/11/12的7次Mag差"
        "+0.0687/+0.0113/+0.0848，保留局部升高反例。"
        "Mag及频谱窗口不清楚，不恢复FFT、谐波绝对电流或归一化分母。</p>",
        "<h5>Fig.7/8源工况区别与已知图形证据的独立核对</h5>",
        "<p>图7文字为400→800rpm、10Nm；图8为400rpm、10→13Nm。"
        "四组FFT标注均完全相同，不能从显示支持加载后THD下降。"
        "四组蓝色相电流路径平移核对为既有16路径审计的独立佐证："
        "前三组顶点数8016/8060/8056一致，第四组7869/7868；"
        "单共线省略点距3.14e−7pt，最大图形坐标差约0.00104pt，小于0.002pt保护。"
        "右侧重复内部图形对象不代表额外实验。"
        "图形相似不代表实际实验或原始测量重复，不判断作者意图、错误或不当行为；"
        "需条件对应的原始记录与作者明确口径。Fig.11/12图说明为实验、正文为仿真，"
        "保留身份不确定性。图说明映射Fig.11=200% Ldq、Fig.12=50% Ldq；"
        "正文同时提及两图与d/q轴，再依次给出50%、200%，对应关系有歧义。"
        "保留图号及图说明映射，不推断实际操作或参数设置。</p>",
        "<h5>Table III 印刷失配指标（A，sigma口径及时间窗未确认）</h5>",
        "<table><thead><tr><th>控制器L比例%</th><th>方法</th><th>σid</th><th>σiq</th>"
        "<th>idError</th><th>iqError</th></tr></thead><tbody>",
    ]
    for v in r["source_table3"]:
        for a in v["rows"]:
            values = "".join(f"<td>{x}</td>" for x in a["source_metric_strings"])
            parts.append(
                f"<tr><td>{v['inductance_controller_percent']}</td>"
                f"<td>{a['method']}</td>{values}</tr>"
            )
    parts += [
        "</tbody></table>",
        "<p>200% L时MPCC iqError表0.1179A、正文0.0179A，保留两值。"
        "50% L时提出方法相对ESO q指标+0.2390A及+0.0091A，虽d轴改善。"
        "不将sigma强行视为可见波形的标准差。</p>",
        "<h5>Table II 100µs控制周期的源计算时间</h5>",
        "<table><thead><tr><th>方法</th><th>µs</th><th>周期比例%</th></tr></thead><tbody>",
    ]
    for m, t, c in zip(
        METHODS,
        r["source_table2_compute_us_strings"],
        r["source_compute_share_percent"],
        strict=True,
    ):
        parts.append(f"<tr><td>{m}</td><td>{t}</td><td>{c:.1f}</td></tr>")
    parts += [
        "</tbody></table>",
        "<p>这是源报告计算时间比例，不是WCET或全链路时序验证。"
        "0行作者原始测量，不宣称独立实验、完整原FFT、完整科学或硬件验收。</p></section>",
    ]
    return "".join(parts)
