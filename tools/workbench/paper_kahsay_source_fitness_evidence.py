"""Private additive Kahsay reported fitness and repeatability-display evidence."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/en18081914"
ENTRY = "benchmarks/kahsay_source_fitness.py"
CODE_SHA = "99559a20a672b6d7506f1a63214928885f8083dc9ca42f77608044a924ff4a6f"
RESULT_SHA = "201901c72ef4317810c630b2b8b55018fa5d2cdb5210819bc6e01b74b28accf5"
PDF_SHA = "26914bffd78daa5ec7837e430ae8458cb72184c2aea5be4de000261f25fc17a2"
PDF_BYTES = 5005851
ROW_SHA = "52602180b580430cb067a61dac5f48a51697e45af18aa859b5bd8ffae1cbda49"
MANIFEST_SHA = "16be45ad3ad8526886a19a83cc8da5704b947418c0eb15948470a982d097025b"
FIG_SHA = [
    "81ac9dbe2f81386137e134337799a401fe3bd87b84378e0a48d877e6d21f2354",
    "68fa9688aaa3f493f018022b45274e5b330568ca4fae53fa632ac5aeef661d37",
]
PINS = {
    ENTRY: CODE_SHA,
    "benchmarks/kahsay_source_fig12.py":
        "8d8197a71cecd1847ab29b6b4c4a56aea35715325a8d162a70d3a485c0716ad8",
    "benchmarks/kahsay_sim_difference_balance.py":
        "a92930b33f7ee579c3dd96ad709d097f401613e077a7786aad1485e7f6639cb0",
    "benchmarks/track_e/kahsay.py":
        "2ebcf83958c05c7e4c15fe1fcc2b22801066edc6e67b96d341856ac0891211a5",
}
TABLES = (
    (
        (29, 34, 182, 256),
        (31, 37, 215, 300),
        (30, 34, 194, 267),
        (52, 62, 273, 371),
        (31, 42, 305, 398),
        (65, 75, 295, 410),
        (34, 44, 291, 379),
        (56, 71, 398, 518),
        (33, 44, 282, 368),
        (65, 75, 294, 407),
    ),
    (
        (29, 45, 481, 554),
        (22, 35, 384, 439),
        (27, 42, 447, 514),
        (86, 89, 456, 572),
        (16, 19, 199, 206),
        (91, 93, 392, 500),
        (30, 30, 166, 203),
        (47, 48, 194, 245),
        (31, 32, 177, 217),
        (91, 93, 398, 507),
    ),
    (
        (80, 121, 1536, 1688),
        (69, 104, 1355, 1480),
        (76, 116, 1488, 1632),
        (134, 143, 1103, 1264),
        (45, 60, 812, 856),
        (136, 142, 955, 1092),
        (60, 68, 709, 769),
        (73, 75, 617, 660),
        (62, 70, 725, 791),
        (138, 143, 966, 1104),
    ),
)
ELAPSED = (177194, 111639, 177072, 143704, 227285, 193510, 219612, 237213, 298029, 301922)
TIMES = (0.285, 0.570, 0.855)


def _bind(historical, manifest):
    require(
        type(historical) is dict
        and historical.get("doi") == DOI
        and historical.get("group") == "E"
        and historical.get("in_fixed_24") == 1
        and document_hash(historical) == ROW_SHA,
        "Kahsay historical identity differs",
    )
    require(
        type(manifest) is dict
        and manifest.get("doi") == DOI
        and manifest.get("intake_cohort") == "fixed24"
        and document_hash(manifest) == MANIFEST_SHA,
        "Kahsay prior Fig12 raw manifest differs",
    )


def _close(x, y):
    return type(x) in (float, int) and math.isclose(x, y, rel_tol=1e-10, abs_tol=1e-12)


def _front(a, rounding):
    # Independent scalar dominance enumeration using twice-scaled interval bounds.
    out = []
    pad = 1 if rounding else 0
    for i, row in enumerate(a):
        excluded = False
        for j, other in enumerate(a):
            if i == j:
                continue
            gaps = [2 * x - pad - (2 * y + pad) for x, y in zip(row, other, strict=True)]
            if min(gaps) >= 0 and max(gaps) > 0:
                excluded = True
        if not excluded:
            out.append(i + 1)
    return out


def _validate(r):
    require(
        r["paper_doi"] == DOI
        and r["source_pdf_sha256"] == PDF_SHA
        and r["source_pages"] == 24
        and r["source_Fig7_RGB_sha256"] == FIG_SHA
        and r["source_Fig7_objective"] == "Eq17 (f3), 10 runs, source narrative"
        and r["source_raw_optimizer_runs_recovered"] == 0
        and r["source_raw_measurement_rows"] == 0
        and r["source_metric"]
        == "Eq25 direct-feedback model-output deviation MAE, not tracking error"
        and r["source_elapsed_scope"] == "offline optimizer elapsed time, not embedded WCET"
        and all(
            r[k] is False
            for k in (
                "source_plot_stroke_is_run_variance",
                "author_optimizer_replay",
                "full_paper_acceptance",
                "hardware_acceptance",
            )
        ),
        "Kahsay source scope differs",
    )
    require(
        r["source_rows"]
        == [
            dict(T2_s=t, f=i + 1, source_errors_1e4=list(a), source_elapsed_s=ELAPSED[i] / 100)
            for t, table in zip(TIMES, TABLES, strict=True)
            for i, a in enumerate(table)
        ],
        "Kahsay Table2-4 source rows differ",
    )
    a = [list(map(max, zip(*(t[i] for t in TABLES), strict=True))) for i in range(10)]
    full = [sum((list(t[i]) for t in TABLES), []) for i in range(10)]
    require(
        r["source_worst_errors_1e4"] == a
        and r["worst_case_front"] == _front(a, False) == [5, 7, 8]
        and r["worst_case_rounding_front"] == _front(a, True) == [5, 7, 8]
        and r["nominal_double_triple_front"] == [_front(t, False) for t in TABLES]
        and r["nominal_double_triple_rounding_front"] == [_front(t, True) for t in TABLES]
        and r["all_12_coordinate_front"] == _front(full, False)
        and r["all_12_coordinate_rounding_front"] == _front(full, True)
        and r["source_selected_candidates"] == [5, 7, 9]
        and r["source_final_selected"] == 7
        and all(
            r[k] is True
            for k in (
                "source_gain_constants_match_existing_native",
                "source_elapsed_repeated_across_T2",
                "independent_max_parity",
            )
        ),
        "Kahsay Pareto witness differs",
    )
    b = r["source_Fig7_boxplots"]
    require(
        [v["parameter"] for v in b] == ["kp", "ki", "k1", "k4"],
        "Kahsay source boxplot inventory differs",
    )
    for i, v in enumerate(b):
        bands = (
            [[574, 578], [575, 578], [575, 578]] if i % 2 == 0 else [[73, 78], [73, 77], [73, 77]]
        )
        intervals = (
            (26.402793946449364, 28.004613610149946),
            (119.16570104287369, 120.83818393480792),
            (-0.05027027027027027, -0.04955156950672646),
            (-0.005446428571428572, -0.004594594594594595),
        )
        require(
            v["red_threshold_y_pixel_bands"] == bands
            and v["visible_stroke_max_height_px"] == (5 if i % 2 == 0 else 6)
            and all(
                _close(x, y)
                for x, y in zip(v["source_red_stroke_value_interval"], intervals[i], strict=True)
            ),
            "Kahsay source colored display bounds differ",
        )
    return r


def load_kahsay_fitness_projection(
    result_path, result_sha, source_pdf, historical_row, manifest_row
):
    _bind(historical_row, manifest_row)
    require(result_sha == RESULT_SHA, "reviewed Kahsay source fitness result required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Kahsay source fitness result differs")

    def unique(items):
        out = {}
        for k, v in items:
            require(k not in out, "duplicate Kahsay JSON key")
            out[k] = v
        return out

    r = json.loads(raw, object_pairs_hook=unique)
    require(
        type(r) is dict
        and (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Kahsay result",
    )
    _validate(r)
    pdf = Path(source_pdf).absolute()
    require(
        pdf.is_file() and pdf.resolve() == pdf and pdf.stat().st_size == PDF_BYTES,
        "exact unlinked Kahsay source PDF required",
    )
    with pdf.open("rb") as f:
        data = f.read(PDF_BYTES + 1)
    require(len(data) == PDF_BYTES and _digest(data) == PDF_SHA, "Kahsay source identity differs")
    for name, h in PINS.items():
        require(_digest(_file(ROOT, name).read_bytes()) == h, "Kahsay implementation differs")
    return dict(report=r, result_sha=RESULT_SHA, code_sha=CODE_SHA)


def render_local_kahsay_fitness(p):
    r = p["report"]
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="kahsay-source-fitness">',
        "<h4>Kahsay · Table2–4 原优化目标与 Fig.7 重复性显示</h4>",
        "<p>原24页CC BY期刊PDF，30行120项源报告指标。"
        "Eq25为与直接反馈模型输出的平均绝对偏差，不是指令跟踪误差。"
        "既有Fig.9/10差分端口及Fig.12实验显示证据保留；未重新执行作者BiOA或硬件。</p>",
        f"<p>源PDF <code>{PDF_SHA}</code><br>审核代码 <code>{CODE_SHA}</code><br>"
        f"派生结果 <code>{RESULT_SHA}</code></p>",
        "<h5>三惯量工况报告值（归一化误差，×10⁻⁴）</h5>",
        "<table><thead><tr><th>T2 s</th><th>目标</th><th>Δω1</th><th>Δω2</th>"
        "<th>Δms</th><th>Δme</th><th>离线秒</th></tr></thead><tbody>",
    ]
    for v in r["source_rows"]:
        a, b, c, d = v["source_errors_1e4"]
        parts.append(
            f"<tr><td>{v['T2_s']:.3f}</td><td>f{v['f']}</td><td>{a}</td>"
            f"<td>{b}</td><td>{c}</td><td>{d}</td><td>{v['source_elapsed_s']:.2f}</td></tr>"
        )
    parts += [
        "</tbody></table>",
        "<p>离线优化时间在三组表中重复；不是独立运行时长或嵌入式WCET。"
        "实际转矩、跟踪性能与完整控制器仍待独立核验。原生基准f7行及Table5三组增益核对一致。</p>",
        "<h5>按四项源误差分别最小化，不跨量纲加权</h5>",
        "<table><thead><tr><th>条件</th><th>中心Pareto</th><th>舍入保护Pareto</th></tr></thead><tbody>",
    ]
    for label, center, guard in zip(
        ("额定", "2倍", "3倍", "三点最坏", "全部12坐标"),
        r["nominal_double_triple_front"] + [r["worst_case_front"], r["all_12_coordinate_front"]],
        r["nominal_double_triple_rounding_front"]
        + [r["worst_case_rounding_front"], r["all_12_coordinate_rounding_front"]],
        strict=True,
    ):
        parts.append(
            f"<tr><td>{label}</td><td>{'/'.join(f'f{x}' for x in center)}</td>"
            f"<td>{'/'.join(f'f{x}' for x in guard)}</td></tr>"
        )
    parts += [
        "</tbody></table>",
        "<p>3倍与三点最坏Pareto均f5/f7/f8。f5速度偏差最小，"
        "f8两转矩偏差最小，f7折中；f7在三点最坏上支配f9，但非所有12坐标。"
        "作者最终选f7并未与这些不同评价目标矛盾。"
        "仅三个源工况，不是整个负载域鲁棒性证明。</p>",
        "<h5>Fig.7 Eq17（f3）十次优化的红色笔划显示区间</h5>",
        "<table><thead><tr><th>系数</th><th>显示值区间</th><th>最大笔划像素</th></tr></thead><tbody>",
    ]
    for v in r["source_Fig7_boxplots"]:
        a, b = v["source_red_stroke_value_interval"]
        parts.append(
            f"<tr><td>{v['parameter']}</td><td>[{a:.6g}, {b:.6g}]</td>"
            f"<td>{v['visible_stroke_max_height_px']}</td></tr>"
        )
    parts += [
        "</tbody></table>",
        "<p>5–6像素笔划仅说明源图显示分辨率内高度集中。"
        "十次原始运行值、IQR、方差及随机种子未取得，不等于方差为零；"
        "Fig.7不是Table5的f5/f7/f9三组不同目标。"
        "0行作者原始测量及0次原始优化记录，未宣称完整科学或独立硬件验收。</p></section>",
    ]
    return "".join(parts)
