"""Original Wallscheid Fig5/7 visible best-fit aggregate supplement."""

import json
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/tec.2015.2473673"
ENTRY = "benchmarks/classic_wallscheid_histogram.py"
ENTRY_SHA = "3854cbceddc7fc8847340f519e21f11e4a697519e6eecf5a5b90c191d077aaee"
CODE = "benchmarks/classic_wallscheid_best_fit.py"
CODE_SHA = "cf6bd0f631f42c76d70ee9d5fdcbca1dd7e7faa1cfe874e6c5197e2d74633ec5"
RESULT_SHA = "413f44232bff8aeae440a2e302691d14e74acf6a50c5a341218538f6706b1ec5"
PDF_SHA = "4f4ac5ba2c9c5b22d7607039f34188729837f42bd90939309a33fd998c294006"


def load_wallscheid_best_fit_projection(result_path, result_sha, pdf_path, catalog_row):
    ref, entry = catalog_row.get("cohort_ref"), catalog_row.get("entrypoint")
    require(
        catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "classic36"
        and catalog_row.get("input_policy") == "operator_local"
        and isinstance(ref, dict)
        and ref.get("id") == "9.1"
        and ref.get("group") == "classic"
        and isinstance(entry, dict)
        and entry.get("path") == ENTRY
        and entry.get("module") == "benchmarks.classic_wallscheid_histogram",
        "Wallscheid canonical histogram identity differs",
    )
    require(
        _digest(_file(ROOT, ENTRY).read_bytes()) == ENTRY_SHA == entry.get("sha256"),
        "Wallscheid prior histogram code differs",
    )
    require(
        _digest(_file(ROOT, CODE).read_bytes()) == CODE_SHA, "Wallscheid best-fit benchmark differs"
    )
    require(result_sha == RESULT_SHA, "reviewed Wallscheid best-fit aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Wallscheid best-fit aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw
        and r["source_sha256"] == PDF_SHA
        and r["doi"] == "10.1109/TEC.2015.2473673"
        and r["source"] == "Fig5/7 original red blue and orange vector display, Eq23/24"
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Wallscheid exact source/acceptance differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "Wallscheid exact author manuscript differs",
    )
    rows = r["rows"]
    require(
        len(rows) == 8
        and sum(a["display_columns"] for a in rows) == 32000
        and [(a["figure"], a["node"]) for a in rows]
        == [(f, n) for f in (5, 7) for n in ("SY", "ST", "SW", "PM")]
        and all(a["source_BF_inside_L1_box"] and a["source_BF_inside_L2_box"] for a in rows),
        "Wallscheid reviewed conditions differ",
    )
    return dict(
        report=r, pdf_sha=PDF_SHA, entry_sha=ENTRY_SHA, code_sha=CODE_SHA, result_sha=result_sha
    )


def _span(values, precision=3):
    return "…".join(f"{v:.{precision}f}" for v in values)


def render_local_wallscheid_best_fit(p):
    rows = p["report"]["rows"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Wallscheid/Böcker 2016 经典9.1 · Fig.5/7 温度最佳拟合度补充</h4>",
        "<p>既有 Fig.6/8 直方图与偏差审计入口保持不变。核验原作者手稿 "
        "Fig.5 FTP75与 Fig.7重载的四个节点红色实测、蓝色估计及橙色偏差矢量路径。"
        "使用原图轴刻度、各图归一化水平坐标及共同可见路径；"
        "不连接缺口，不重构真实采样或原温度波形。</p><dl>",
        f"<dt>原始 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>原直方图入口 SHA-256</dt><dd><code>{_h(p['entry_sha'])}</code></dd>",
        f"<dt>补充代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<p>每图4000个显示列候选与1000列分辨率复核；多条路径交点保留范围，"
        "每条路径另加一个.165 PDF点坐标容差。此为图形条件误差范围，不是传感器误差。"
        "Eq.23的显示加权均值及Eq.24的 L1/L2 候选归一化均不假定作者原始离散采样权重。</p>",
        "<h4>原温度图与偏差图独立一致性（°C）</h4>",
        "<table><thead><tr><th>图/节点</th><th>共同可见 %</th><th>原印偏差</th>"
        "<th>红−蓝均值</th><th>橙图均值</th><th>橙图图形区间</th>"
        "<th>红−蓝与橙图箱交叠 %</th><th>反符号交叠 %</th></tr></thead><tbody>",
    ]
    for a in rows:
        parts.append(
            f"<tr><td>{a['figure']}/{a['node']}</td><td>{100 * a['coverage']:.3f}</td>"
            f"<td>{a['source_bias_C']:.2f}</td><td>{a['red_minus_blue_bias_C']:.3f}</td>"
            f"<td>{a['orange_bias_C']:.3f}</td><td>{_span(a['orange_bias_interval_C'])}</td>"
            f"<td>{100 * a['redblue_orange_box_overlap_fraction']:.3f}</td>"
            f"<td>{100 * a['reversed_redblue_orange_overlap_fraction']:.3f}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>Fig.5永磁体红−蓝均值+.566°C、橙图+.567°C与原印+.57同号，"
            "而之前 Fig.6 永磁体直方图的显示均值为负。图中红蓝差及橙色曲线不能通过简单反符号"
            "统一解释该差异。Fig.7 SW橙图+.220°C（图形区间.109… .331）与原印+.07"
            "在此窄箱内不交叠；红蓝较宽区间仍包含原印，待查原始采样/统计处理。"
            "不据此认定作者错误。</p>",
            "<h4>Eq.24 最佳拟合度：两种候选归一化（%）</h4>",
            "<p>按红色实测显示均值中心化分母，分别比较 L1与L2；另用橙色偏差图做L2比较。"
            "独立传播各路径图形纵坐标箱、中心化均值分母范围，属保守显示区间，"
            "不代表原作者采样的置信区间。</p>",
            "<table><thead><tr><th>图/节点</th><th>原 BF</th><th>红−蓝 L1中心</th>"
            "<th>L1图形范围</th><th>红−蓝 L2中心</th><th>L2图形范围</th>"
            "<th>橙图 L2中心</th></tr></thead><tbody>",
        ]
    )
    for a in rows:
        parts.append(
            f"<tr><td>{a['figure']}/{a['node']}</td><td>{a['source_BF_percent']:.1f}</td>"
            f"<td>{a['redblue_BF_L1_percent']:.3f}</td>"
            f"<td>{_span(a['redblue_BF_L1_graphical_box_percent'], 2)}</td>"
            f"<td>{a['redblue_BF_L2_percent']:.3f}</td>"
            f"<td>{_span(a['redblue_BF_L2_graphical_box_percent'], 2)}</td>"
            f"<td>{a['orange_BF_L2_percent']:.3f}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>八项原印 BF 同时包含于对应 L1、L2保守图形范围，"
            "不能据此唯一辨识作者范数或离散采样权重。"
            "32000显示列候选，独立1000列网格复核最大 L2中心差"
            f"{max(a['refinement_l2_difference_pp'] for a in rows):.5f}个百分点，"
            f"偏差均值差{max(a['refinement_bias_difference_C'] for a in rows):.5f}°C。"
            "此为实际原图显示核对，不是新的热网参数拟合、真实损耗模型或独立硬件测温。"
            "<strong>完整原文科学及独立硬件验证未通过。</strong></p></div>",
        ]
    )
    return "".join(parts)
