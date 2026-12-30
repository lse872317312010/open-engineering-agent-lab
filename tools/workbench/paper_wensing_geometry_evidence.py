# ruff: noqa: E501
"""Private additive Wensing Fig. 5 aggregate; no paper rendering or benchmark execution."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/TRO.2016.2640183"
ROW_SHA = "07fe9cee06e9f8b3ebbd8b302a2a5d3b32c7838984768f822fa6560870291bcd"
CATALOG_SHA = "b771e2c91c78086c6f475040fcff8d985d55509001cca8d72a167e6014875504"
MANIFEST_SHA = "fb05408573f9ebfde85ef81f85fbeb3a5c3d0c45bd456567005cac0637de6c69"
PDF_SHA = "839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4"
PDF_SIZE = 4871537
RESULT_SHA = "fd81313b05137b1e9beca88840d893dc8091d2b5c3ea7c404c649b5fc1f04081"
RESULT_SIZE = 10042
RUNNER_SHA = "dff9615d8d8c3673d0b1c4ea386545eb8b226fae8b527811edcb9c83392ebe12"
PINS = {
    "src/oeal/algorithm_model.py": "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
METRICS = (
    ("torque_per_rotor_inertia", "转矩/转子惯量"),
    ("torque_per_motor_mass", "转矩/电机质量"),
    ("motor_constant_squared", "电机常数平方"),
)


def load_wensing_geometry_projection(
    result_path, result_sha, pdf_path, historical_row, manifest_row, catalog_row
):
    require(
        isinstance(historical_row, dict)
        and historical_row.get("id") == "8.2"
        and historical_row.get("source_artifact_sha256") == PDF_SHA
        and document_hash(historical_row) == ROW_SHA
        and isinstance(manifest_row, dict)
        and manifest_row.get("doi") == DOI.lower()
        and document_hash(manifest_row) == MANIFEST_SHA
        and isinstance(catalog_row, dict)
        and catalog_row.get("doi") == DOI.lower()
        and document_hash(catalog_row) == CATALOG_SHA,
        "Wensing canonical historical, manifest or catalog identity differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Wensing Fig5 aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(
        len(raw) == RESULT_SIZE and _digest(raw) == RESULT_SHA,
        "reviewed Wensing Fig5 aggregate differs",
    )
    for name, digest in (
        ("benchmarks/classic_wensing_geometry_fig5.py", RUNNER_SHA),
        *PINS.items(),
    ):
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Wensing reviewed code differs")
    p = Path(pdf_path).absolute()
    require(
        p.resolve() == p and p.is_file() and p.stat().st_size == PDF_SIZE,
        "exact unlinked Wensing author proof required",
    )
    pdf = p.read_bytes()
    require(
        pdf.startswith(b"%PDF-") and _digest(pdf) == PDF_SHA,
        "Wensing author-proof PDF digest differs",
    )
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["schema"] == "oeal-wensing-fig5-private-aggregate-v1"
        and r["doi"] == DOI
        and r["source"]["sha256"] == PDF_SHA
        and r["source"]["bytes"] == PDF_SIZE
        and r["runner_sha256"] == RUNNER_SHA
        and r["compiled_normalized_geometry"]["dependency_sha256"]
        == {Path(k).name: v for k, v in PINS.items()}
        and r["compiled_normalized_geometry"]["compiled_static_evaluations"] == 20
        and r["compiled_normalized_geometry"]["compared_outputs"] == 100
        and r["compiled_normalized_geometry"]["max_absolute_error"] == 0
        and r["conditional_ideal_eq38_to43"]["fixed_mass_fixed_output_cases"] == 5
        and r["conditional_ideal_eq38_to43"]["unconstrained_cases"] == 15
        and r["conditional_ideal_eq38_to43"]["max_algebraic_error"] == 0,
        "Wensing Fig5 reviewed static scope differs",
    )
    for (key, _), (unique, held) in zip(METRICS, ((15, 6), (17, 6), (48, 5)), strict=True):
        m = r["metrics"][key]
        require(
            m["plotted_paths"] == 49
            and m["distinct_marker_centers"] == unique
            and m["radius_families"] == 9
            and m["train_family_count"] == 8
            and m["held_family_count"] == 1
            and m["held_paths"] == 6
            and m["holdout"]["center_band"]["individual_path_overlap"] == held
            and m["holdout"]["marker_band"]["individual_path_overlap"] == 6,
            "Wensing plotted-family/holdout evidence differs",
        )
    return {
        "metrics": r["metrics"],
        "ideal": r["conditional_ideal_eq38_to43"],
        "compiler": r["compiled_normalized_geometry"],
        "result_sha": RESULT_SHA,
    }


def _band(x):
    return f"[{x[0]:.3f}, {x[1]:.3f}]"


def render_local_wensing_geometry(r):
    parts = [
        '<section class="paper-local-evidence" data-local-evidence="selected-artifact-binding">'
        "<h4>Wensing Fig.5 电机几何比例与最大半径族留出（操作者本地）</h4>",
        "<p>授权私有作者校样，不是正式出版版本；图中 Emoteq HT 系列目录数据显示值，"
        "以数据表最大连续转矩近似电磁相似条件，不是独立原厂测量。原图矢量标记中心与对数坐标刻度经源锁核查。"
        "每色49条绘制路径（排除图例），重叠路径保留作全路径权重，"
        "完全重合中心去重仅为敏感性检查，不推断电机型号与身份。</p>",
        "<table><thead><tr><th>指标</th><th>不同中心数/路径数</th><th>印刷指数</th>"
        "<th>原图黑线</th><th>全路径指数</th><th>去重指数</th>"
        "<th>等半径族指数</th><th>训练8族</th></tr></thead><tbody>",
    ]
    for key, label in METRICS:
        m = r["metrics"][key]
        f = m["fits"]
        parts.append(
            f"<tr><td>{label}</td><td>{m['distinct_marker_centers']}/49</td>"
            f"<td>{m['printed_exponent']:.1f}</td><td>{m['black_line_exponent']:.3f}</td>"
            f"<td>{f['all_paths']['exponent']:.3f}</td>"
            f"<td>{f['exact_center_dedup']['exponent']:.3f}</td>"
            f"<td>{f['equal_radius_family']['exponent']:.3f}</td>"
            f"<td>{f['train_only_equal_family']['exponent']:.3f}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>9 个半径族，最大半径族6条路径完全留出；其余8族取对数均值等权训练，"
        "无留出数据拟合/调参。比值为源图显示/预测的几何均值（非实测误差）。</p>"
        "<table><thead><tr><th>指标</th><th>留出均值比</th><th>留出 log10 RMSE</th>"
        "<th>1pt 中心带重合</th><th>4pt 整标记带重合</th>"
        "<th>训练斜率 1pt 带</th><th>训练斜率 4pt 带</th></tr></thead><tbody>"
    )
    for key, label in METRICS:
        m = r["metrics"][key]
        h = m["holdout"]
        train = m["fits"]["train_only_equal_family"]
        parts.append(
            f"<tr><td>{label}</td><td>{h['mean_ratio_display_to_prediction']:.6f}</td>"
            f"<td>{h['rmse_log10']:.6f}</td>"
            f"<td>{h['center_band']['individual_path_overlap']}/6</td>"
            f"<td>{h['marker_band']['individual_path_overlap']}/6</td>"
            f"<td>{_band(train['center_band_slope'])}</td>"
            f"<td>{_band(train['marker_band_slope'])}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p><strong>保留负证据：</strong>电机常数平方最大半径留出5/6中心带重合，"
            "1项不重合，其几何均值比约0.72。4pt全标记带覆盖6/6，但基于柯西协方差保守界的宽界"
            "可包含反号斜率；不能以宽界重合宣称预测准确。1pt/4pt为显示中心/线宽/坐标标定与整标记"
            "扰动界，不是统计置信区间、制造误差或原厂测量不确定度。</p>",
            "<p>条件 Eq.38–43：薄壁定厚/定密度、相似电流密度和平均剪应力、固定线规及忽略端部影响。"
            "固定轴长时电机常数平方随半径³；固定电机质量时轴长与半径反比，故为半径²。"
            "电机质量及输出转矩固定、理想无质量/惯量/摩擦减速器条件下，减速比随半径反比、反射惯量不变。"
            "固定轴长直接令半径翻倍则反射惯量比0.5，不能推广恒定反射惯量。</p>",
            "<p>OEAL 既有公式编译器执行20组无量纲静态几何计算、100项输出，"
            "与独立代数参考最大差0；15组自由几何与5组定质量/定输出转矩检查均一致。"
            "不调用物理被控对象、闭环或硬件仿真，不代表制造商模型、原论文整体验收或硬件验收。"
            "具体型号、轴长、原目录值、拟合方法及真实减速器影响未确认；保留既有 Wensing 图3/4/11/13–15证据。</p>",
            f"<p>已审查聚合 SHA-256 <code>{r['result_sha']}</code>；私有来源及代码摘要核对，"
            "不输出原图、标记坐标、目录逐行值或来源路径。</p></section>",
        ]
    )
    return "".join(parts)
