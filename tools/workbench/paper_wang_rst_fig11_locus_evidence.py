"""Private source zoom and finite Wang full-delay pole-lattice aggregate."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1631/fitee.1601390"
ROW_SHA = "2943bee746915a38b08a925c662080849014f52070a5591e21dd67d0f9145b12"
RESULT_SHA = "f5f0fa6ed88d727cce84708cdd515edb3b8d1be6e283dea6af3d1af0cdcd80f8"
PDF_SHA = "97f9ca78d5d95c9e1ee64526e54309ff38692aee67ffd62f8e47462ac304e41d"
ENTRY_SHA = "f930221023e722365b35b37ef28bc78f710a70a981e3a05a946b31f1f2a45de1"
CORE_SHA = "84d2804ff4cc1c7cebc2f4bae1685ec1139af1cb327a3cfacd5776c849a95d01"
BRANCHES = ("actual_plant_Rup_Ldown", "estimated_Rdown_Lup")


def _interval(v):
    require(
        isinstance(v, list)
        and len(v) == 2
        and all(type(x) in (int, float) and math.isfinite(x) for x in v)
        and v[0] <= v[1],
        "Wang finite locus interval differs",
    )
    return v


def _near(a, b):
    return type(a) in (int, float) and math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-10)


def load_wang_rst_fig11_locus_projection(result_path, result_sha, pdf_path, historical_row):
    require(
        isinstance(historical_row, dict)
        and historical_row.get("doi") == DOI
        and historical_row.get("in_fixed_24") == 1
        and historical_row.get("group") == "A"
        and document_hash(historical_row) == ROW_SHA,
        "Wang canonical fixed24 row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Wang Fig11 aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == result_sha, "Wang Fig11 aggregate identity differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["schema"] == "oeal.wang-rst-fig11-locus/1"
        and r["doi"].lower() == DOI
        and r["benchmark_sha256"] == ENTRY_SHA
        and r["nominal_code_sha256"] == CORE_SHA
        and r["source_pdf_sha256"] == PDF_SHA
        and r["frequencies_hz"] == list(range(50, 801, 50))
        and r["independent_fraction_lattice"] == [0.0, 0.1, 0.2, 0.3, 0.4]
        and r["scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Wang Fig11 scope or identity differs",
    )
    for name, digest in (
        ("benchmarks/wang_rst_fig11_locus.py", ENTRY_SHA),
        ("benchmarks/wang_rst_binding.py", CORE_SHA),
    ):
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Wang reviewed code differs")
    p = Path(pdf_path).absolute()
    require(
        p.is_file() and p.resolve() == p and p.stat().st_size == 1354191,
        "exact unlinked Wang PDF required",
    )
    raw_pdf = p.read_bytes()
    require(
        raw_pdf.startswith(b"%PDF-") and _digest(raw_pdf) == PDF_SHA, "Wang PDF identity differs"
    )
    boxes = r["source_zoom_boxes"]
    require(set(boxes) == {"1", "2"}, "Wang source zoom identity differs")
    for k in boxes:
        require(
            set(boxes[k]) == {"real_interval", "imag_interval", "zoom_real", "zoom_imag"},
            "Wang source zoom axes differ",
        )
        for v in boxes[k].values():
            _interval(v)
    rows = r["cases"]
    require(len(rows) == 4, "Wang finite case list differs")
    expected = [
        (1, BRANCHES[0], 0, 326, 325),
        (1, BRANCHES[1], 0, 350, 325),
        (2, BRANCHES[0], 15, 385, 365),
        (2, BRANCHES[1], 0, 400, 384),
    ]
    for row, (design, branch, unstable, inside, overlap) in zip(rows, expected, strict=True):
        worst = row["worst"]
        real, imag = worst["outer"]
        require(
            row["design"] == design
            and row["branch"] == branch
            and row["cases"] == 400
            and row["unstable_or_boundary_cases"] == unstable
            and row["outer_inside_zoom"] == inside
            and row["outside_zoom"] == 400 - inside
            and row["inside_zoom_and_display_cloud_rectangle"] == overlap
            and 0 <= row["max_polynomial_coefficient_error"] < 1e-11
            and 0 <= row["max_eigen_radius_error"] < 1e-10
            and _near(worst["radius"], math.hypot(real, imag))
            and worst["hz"] in r["frequencies_hz"]
            and worst["dR"] in r["independent_fraction_lattice"]
            and worst["dL"] in r["independent_fraction_lattice"]
            and _interval(row["outer_real_span"])[0] <= real <= row["outer_real_span"][1]
            and _interval(row["outer_imag_span"])[0] <= imag <= row["outer_imag_span"][1]
            and (worst["radius"] >= 1) == bool(unstable),
            "Wang locus/independent witness differs",
        )
        if unstable:
            f = row["unstable_free_response_100_ticks"]
            require(
                worst["hz"] == 800
                and worst["dR"] == 0
                and worst["dL"] == 0.4
                and real > boxes["2"]["zoom_real"][1]
                and _near(f["expected_magnitude"], worst["radius"] ** 100)
                and _near(f["magnitude"], f["expected_magnitude"])
                and 0 <= f["relative_error"] < 1e-10,
                "Wang unstable negative free response differs",
            )
        else:
            require(
                "unstable_free_response_100_ticks" not in row, "Wang unexpected unstable witness"
            )
    return dict(result_sha=result_sha, boxes=boxes, cases=rows)


def _band(x):
    return f"[{x[0]:.5f}, {x[1]:.5f}]"


def render_local_wang_rst_fig11_locus(p):
    out = [
        '<section class="paper-local-evidence"><h4>Wang RST Fig.11 鲁棒根轨迹（本地）</h4>',
        "<p>原图为数值根轨迹，非实验测量。50–800 Hz、0–40% R/L 偏差；"
        "作者偏差分母、方向、相关性及实际离散网格未明。两种不等价条件：真实 R↑/L↓、控制器标称；"
        "真实标称、估计 Rhat↓/Lhat↑。各 400 有限格点，共 1,600 项；"
        "完整延迟特征多项式与独立五状态特征值一致，不把参考跟踪约分当内部稳定判据。</p>",
        "<table><thead><tr><th>设计/参数分支</th><th>不稳定/边界</th><th>最大 |λ|</th>"
        "<th>图内外根数</th><th>图内且源彩色矩形内</th><th>外根实/虚部跨度</th></tr></thead><tbody>",
    ]
    for n in p["cases"]:
        branch = "实际 R↑/L↓" if n["branch"] == BRANCHES[0] else "估计 Rhat↓/Lhat↑"
        out.append(
            f"<tr><td>2DOF-{n['design']} / {branch}</td>"
            f"<td>{n['unstable_or_boundary_cases']}/400</td><td>{n['worst']['radius']:.7f}</td>"
            f"<td>{n['outer_inside_zoom']} / {n['outside_zoom']}</td>"
            f"<td>{n['inside_zoom_and_display_cloud_rectangle']}/{n['outer_inside_zoom']}</td>"
            f"<td>{_band(n['outer_real_span'])} / {_band(n['outer_imag_span'])}</td></tr>"
        )
    bad = p["cases"][2]
    f = bad["unstable_free_response_100_ticks"]
    out.extend(
        [
            "</tbody></table><p>2DOF-2 实际 R/L 分支 15/400 不稳定，"
            "独立有限格点复核这 15 项均在放大图外"
            "（源结果文件只保留汇总，另有逐项测试）；图片边界不能作为全局稳定证据。"
            f"最坏 800 Hz、R 标称、L−40%，|λ|={bad['worst']['radius']:.7f}，"
            f"齐次递推按该特征模态起始 100 拍放大 {f['magnitude']:.5f} 倍。"
            "这是数学状态增幅，不是实际电流或硬件故障。"
            "估计参数偏差分支 400/400 稳定；不同相对偏差定义不能混同。</p>",
            "<p>彩色墨迹矩形是源图有限可见范围，不是逐点重合或统计置信区间；"
            "原文报告测试点稳定，本条件反例并不证明作者错误。"
            "区别于标称递推确认和 Fig.14/15 电流波形，未建立全局鲁棒稳定、完整科学或硬件验收。</p>",
            f"<details><summary>聚合证据身份</summary><p>报告：{_h(p['result_sha'])}</p></details></section>",
        ]
    )
    return "".join(out)
