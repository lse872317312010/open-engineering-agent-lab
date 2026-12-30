"""Yuan private Fig13 normalized source-display supplement, not raw FFT."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/tie.2025.3567673"
ENTRY = "benchmarks/yuan_source_spectrum.py"
CODE_SHA = "11f2e425829e70cb75fc71dca7b99ecc85eff26a904b4d4e7a97d342797cf541"
RESULT_SHA = "8a0ef6323e3b977fea315b24f8e20158e945c40f7854824fce31a40c2fdcb28c"
PDF_SHA = "57f002de7fcaef7a4af2ee404d61f52983da3fe3e3e0b579d5a6f98e80c028e5"
PDF_BYTES = 7503018
FIG_SHA = "1950bbcc097383aebe55189767be4694696e8a18f56c535e4fbd17679b19f2de"
ROW_SHA = "9f36f586fe42b71ad5d3fb1dfa4931c0e3d88e60eeaf25d41d2a43bebd428296"
MANIFEST_SHA = "19a240fe611a62343da3926d9256bf19fbb9c02016f52ccbf3cdf8b03c0ee98e"
PINS = {
    ENTRY: CODE_SHA,
    "benchmarks/yuan_source_speed_ramp.py":
        "1255e94569cd03c3e6d1dea075e1ff2ba73ec1d3d4a45c9d8de30c903bf79729",
    "benchmarks/ab8_yuan_speed_epoch.py":
        "c6fb8ea6390b23475ada8b3b5a6dc4cf77ce377d9e22222c946f33137432125e",
    "benchmarks/yuan_rotating.py":
        "05b3c9608e3953eb12d6ba7a0e4ecae63d0a18f04cab92950bfcf03c28cb2abc",
    "examples/paper/yuan_rotating.md":
        "4cd25a8ba573f1198ba4e1732ee251dc487d79f75a3d7ae0300cf3fd999a5ca1",
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/ir.py": "cd48428285886634162285207235cc74f1ee97beb807a164664359f28302f54b",
}
FREQS = (36, 60, 72, 336, 348, 360, 492, 504, 648)
# Source axis calibration, x-zero, x-1000Hz, y-zero, y-100%.
AXES = (
    (173.5, 1325, 632, 512),
    (173, 1323, 1379, 1271),
    (173, 1322, 2133, 2005.5),
    (174, 1324, 2882, 2711),
)
COUNTS = (
    (7, 4, 5, 0),
    (21, 3, 18, 25),
    (10, 3, 3, 0),
    (25, 1, 23, 18),
    (8, 3, 5, 0),
    (21, 3, 21, 22),
)
HIGHER = ((12, 24, 36, 180), (216, 300, 660), (12, 24, 36), (660,), (24, 144, 156), (300, 336, 660))


def _bind(historical, manifest):
    require(
        type(historical) is dict
        and historical.get("doi") == DOI
        and historical.get("group") == "A"
        and historical.get("in_fixed_24") == 1
        and document_hash(historical) == ROW_SHA,
        "Yuan historical identity differs",
    )
    require(
        type(manifest) is dict
        and manifest.get("doi") == DOI
        and manifest.get("intake_cohort") == "fixed24"
        and document_hash(manifest) == MANIFEST_SHA,
        "Yuan prior Fig12 raw manifest differs",
    )


def _interval(x):
    require(
        type(x) is list
        and len(x) == 2
        and all(type(v) in (int, float) and math.isfinite(v) for v in x)
        and 0 <= x[0] <= x[1],
        "Yuan normalized interval differs",
    )
    return x


def _close(x, y):
    return type(x) in (int, float) and math.isclose(x, y, rel_tol=1e-10, abs_tol=1e-12)


def _validate(r):
    require(
        r["paper_doi"] == "10.1109/TIE.2025.3567673"
        and r["source_pdf_sha256"] == PDF_SHA
        and r["source_pages"] == 11
        and r["source_edition"] == "accepted_manuscript"
        and r["source_Fig13_RGB_sha256"] == FIG_SHA
        and r["source_Fig13_size"] == [1359, 3038]
        and r["source_grid_hz"] == 12
        and r["source_raw_measurement_rows"] == 0
        and r["source_spectrum_units"] == "percent of fundamental (printed axis)"
        and all(
            r[k] is False
            for k in (
                "source_fft_window_known",
                "source_normalization_denominator_known",
                "source_absolute_spectrum_recovered",
                "source_THD_recovered",
                "full_paper_acceptance",
                "hardware_acceptance",
            )
        ),
        "Yuan scope or source differs",
    )
    require(
        r["source_conditions"]
        == dict(
            command_speed_rpm=[400, 900],
            idq_reference_A=[0, 3],
            inductance_multiplier=1.5,
            resistance_multiplier=2,
            flux_multiplier=1.5,
        ),
        "Yuan source conditions differ",
    )
    a = r["selected_source_display_bins"]
    require(
        [(v["method"], v["frequency_hz"]) for v in a]
        == [(m, f) for m in range(1, 5) for f in FREQS],
        "Yuan selected bins differ",
    )
    grid = {}
    for v in a:
        require(v["variants"] == 9, "Yuan selected hue support differs")
        grid[v["method"], v["frequency_hz"]] = _interval(v["interval"])
    b = r["source_display_summaries"]
    require(
        [
            (
                v["method"],
                v["expected_display_grid_bins"],
                v["fully_supported_bins"],
                v["dominant_resolved_bin_hz"],
            )
            for v in b
        ]
        == [(m, 84, n, 72) for m, n in enumerate((62, 70, 63, 71), 1)],
        "Yuan display support differs",
    )
    for m, v in enumerate(b, 1):
        a72 = grid[m, 72]
        a60 = grid[m, 60]
        require(
            v["dominant_interval_percent"] == a72
            and a60[0] <= 100 <= a60[1]
            and a72[0] > max(grid[m, f][1] for f in FREQS if f != 72),
            "Yuan dominant versus normalized reference differs",
        )
    pairs = r["source_normalized_bin_comparisons"]
    require(
        [(v["method4_vs"], v["band"]) for v in pairs]
        == [(m, label) for m in (1, 2, 3) for label in ("low_below_200", "high_200_to_996")],
        "Yuan comparison inventory differs",
    )
    for v, c, h in zip(pairs, COUNTS, HIGHER, strict=True):
        require(
            v["display_comparison_counts"]
            == dict(zip(("lower", "higher", "overlap", "unresolved"), c, strict=True))
            and v["method4_definitely_higher_bins_hz"] == list(h)
            and len(h) == c[1],
            "Yuan comparison counts differ",
        )
    require(
        grid[4, 36][0] > max(grid[1, 36][1], grid[2, 36][1]) and grid[4, 336][0] > grid[3, 336][1],
        "Yuan selected negative comparisons differ",
    )
    ratios = r["dominant_display_ratios"]
    require([v["method4_vs"] for v in ratios] == [1, 2, 3], "Yuan ratio inventory differs")
    p = grid[4, 72]
    for v in ratios:
        q = grid[v["method4_vs"], 72]
        require(
            all(
                _close(x, y)
                for x, y in zip(
                    v["dominant_relative_percent_interval"],
                    (100 * p[0] / q[1], 100 * p[1] / q[0]),
                    strict=True,
                )
            ),
            "Yuan ratio differs",
        )
    return r


def load_yuan_spectrum_projection(
    result_path, result_sha, source_pdf, historical_row, manifest_row
):
    _bind(historical_row, manifest_row)
    require(result_sha == RESULT_SHA, "reviewed Yuan spectrum result required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Yuan result bytes differ")

    def unique(items):
        out = {}
        for k, v in items:
            require(k not in out, "duplicate Yuan JSON field")
            out[k] = v
        return out

    r = json.loads(raw, object_pairs_hook=unique)
    require(
        type(r) is dict
        and (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Yuan result",
    )
    _validate(r)
    pdf = Path(source_pdf).absolute()
    require(
        pdf.is_file() and pdf.resolve() == pdf and pdf.stat().st_size == PDF_BYTES,
        "exact unlinked Yuan source required",
    )
    with pdf.open("rb") as f:
        data = f.read(PDF_BYTES + 1)
    require(len(data) == PDF_BYTES and _digest(data) == PDF_SHA, "Yuan source identity differs")
    for name, h in PINS.items():
        require(_digest(_file(ROOT, name).read_bytes()) == h, "Yuan implementation differs")
    return dict(report=r, result_sha=RESULT_SHA, code_sha=CODE_SHA)


def _fmt(v):
    return f"[{v[0]:.2f}, {v[1]:.2f}]"


def render_local_yuan_spectrum(p):
    r = p["report"]
    grid = {
        (v["method"], v["frequency_hz"]): v["interval"] for v in r["selected_source_display_bins"]
    }
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="yuan-source-spectrum">',
        "<h4>Yuan PIN · Fig.13 原实验频谱显示区间</h4>",
        "<p>精确机构录用稿，保留Fig.12速度宽度与条件原生响应失败证据。"
        "源400→900rpm负载机指令、dq参考0/3A，L×1.5、R×2、磁链×1.5。"
        "仅比较原作者图中“% of fundamental”显示，不是原始FFT或实测重放。</p>",
        f"<p>源PDF <code>{PDF_SHA}</code><br>源图身份 <code>{FIG_SHA}</code><br>"
        f"审核代码 <code>{CODE_SHA}</code><br>派生结果 <code>{RESULT_SHA}</code></p>",
        "<h5>各面板独立校准与可辨认区间</h5>",
        "<p>84个假设12Hz显示格位置；三个蓝色阈值、三个水平注册共9种，"
        "纵轴刻度±1px、笔划±2px。缺支持只记未解析，不填零。</p>",
        "<table><thead><tr><th>方法</th><th>x0/1000Hz px</th><th>y0/100% px</th>"
        "<th>已解析/未解析</th><th>72Hz %</th></tr></thead><tbody>",
    ]
    for v, axis in zip(r["source_display_summaries"], AXES, strict=True):
        n = v["fully_supported_bins"]
        parts.append(
            f"<tr><td>M{v['method']}</td><td>{axis[0]}/{axis[1]}</td>"
            f"<td>{axis[2]}/{axis[3]}</td><td>{n}/{84 - n}</td>"
            f"<td>{_fmt(v['dominant_interval_percent'])}</td></tr>"
        )
    parts += [
        "</tbody></table>",
        "<p>四幅图60Hz柱均含100%，72Hz为最高可辨认柱；"
        "72Hz不能据此视为真实物理基波，12Hz显示格也不是已知FFT分辨率。"
        "四种方法归一化分母未知，比较限于显示值。</p>",
        "<h5>36个选定归一化显示柱（%）</h5>",
        "<table><thead><tr><th>Hz</th><th>M1</th><th>M2</th><th>M3</th><th>M4</th>"
        "</tr></thead><tbody>",
    ]
    for f in FREQS:
        parts.append(
            f"<tr><td>{f}</td>"
            + "".join(f"<td>{_fmt(grid[m, f])}</td>" for m in range(1, 5))
            + "</tr>"
        )
    parts += [
        "</tbody></table>",
        "<p>M4相对M1/M2/M3的72Hz归一化峰值比例分别为"
        + "、".join(
            _fmt(v["dominant_relative_percent_interval"]) for v in r["dominant_display_ratios"]
        )
        + "%。"
        "不是绝对电流或电流纹波能量变化。</p>",
        "<h5>源归一化显示比较与保留反例</h5>",
        "<table><thead><tr><th>M4对比</th><th>频带Hz</th><th>低/高/重叠/未解析</th>"
        "<th>较高显示频点Hz</th></tr></thead><tbody>",
    ]
    for v in r["source_normalized_bin_comparisons"]:
        c = v["display_comparison_counts"]
        freq = ", ".join(str(x) for x in v["method4_definitely_higher_bins_hz"])
        band = "12–192" if v["band"] == "low_below_200" else "204–996"
        parts.append(
            f"<tr><td>M{v['method4_vs']}</td><td>{band}</td>"
            f"<td>{c['lower']}/{c['higher']}/{c['overlap']}/{c['unresolved']}</td>"
            f"<td>{freq}</td></tr>"
        )
    parts += [
        "</tbody></table>",
        "<p>36Hz对M1/M2、336Hz对M3、660Hz对三种方法均有较高显示反例。"
        "这不否认原文总体降振趋势，但不能推断所有频点下降。"
        "未知FFT时间窗、尺度分母、原始采样数据；不恢复绝对频谱、THD或真实基波。"
        "0行作者原始测量，未宣称完整科学或独立硬件验收。</p></section>",
    ]
    return "".join(parts)
