"""Private additive original Fig12 numerical source-field evidence."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/TIE.2008.2011622"
ROW_SHA = "96bd2113304032dee1aa5987e93d51e55e114fce73e35393c0306ab5c571c92d"
PDF_SHA = "6ae2b3747513e57b13c220f65058351ff282827a772127233e70502bdc87e30c"
RESULT_SHA = "3527633a9428d88db810e15140cade7b7ea29f65702930553d0af008ad8858de"
BENCH_SHA = "ee46b57a5166993c7154a8749dff50d967084ea9e0be7f2ce8e7e5936f5166b1"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"


def load_boglietti_fig12_projection(result_path, result_sha, pdf_path, historical_row):
    require(
        isinstance(historical_row, dict)
        and historical_row.get("id") == "9.2"
        and historical_row.get("source_artifact_sha256") == PDF_SHA
        and document_hash(historical_row) == ROW_SHA,
        "Boglietti canonical historical classic9.2 row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Boglietti Fig12 aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Boglietti aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["source_fig12_prediction_not_measurement"] is True
        and r["source_equal_current_density"] is True
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False
        and all(
            r[k] is None
            for k in (
                "source_boundary_conditions",
                "source_depth_m",
                "source_k_W_mK",
                "source_total_copper_loss_W",
            )
        ),
        "Boglietti aggregate/source scope differs",
    )
    for name, digest in (
        ("benchmarks/classic_boglietti_fig12_lamination.py", BENCH_SHA),
        ("src/oeal/multiphysics.py", CORE_SHA),
    ):
        require(
            _digest(_file(ROOT, name).read_bytes()) == digest, "Boglietti reviewed code differs"
        )
    p = Path(pdf_path).absolute()
    pdf = _file(p.parent, p.name).read_bytes()
    require(
        p.resolve() == p
        and len(pdf) == 1328154
        and pdf.startswith(b"%PDF-")
        and _digest(pdf) == PDF_SHA,
        "Boglietti exact unlinked institutional PDF required",
    )
    return r


def _span(v):
    return "…".join(f"{x:.5f}".rstrip("0").rstrip(".") for x in v)


def render_local_boglietti_fig12(r):
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Boglietti 2009 经典9.2 · Fig.12 两种叠片温度预测</h4>",
        "<p>既有 Fig.4 与相关 Mejuto 转子离散化证据保持不变。原 Fig.12 是预测温度场，"
        "并非实测；图像色阶不是传感器不确定度，也不是精确节点最大值。"
        "相同绕组电流密度不意味着相同总铜损。</p><dl>",
    ]
    for label, sha in (
        ("经典历史条目", ROW_SHA),
        ("机构 PDF", PDF_SHA),
        ("补充入口", BENCH_SHA),
        ("原生核心", CORE_SHA),
        ("聚合结果", RESULT_SHA),
    ):
        parts.append(f"<dt>{label} SHA-256</dt><dd><code>{_h(sha)}</code></dd>")
    parts.extend(
        [
            "</dl><p>分别校准两幅图的 20 色阶。最热可见色阶左－右 "
            f"{_span(r['source_left_minus_right_hottest_visible_K'])} K；"
            "误用相同色阶色彩比较仅得 "
            f"{r['equal_palette_color_wrong_assumed_temperature_difference_K']} K。"
            "图中局部上部材料参考点不是冷却液或真实边界条件。</p>",
            "<table><thead><tr><th>设计</th><th>颜色标签 K（高→低）</th>"
            "<th>最热色阶 K / 合格像素</th><th>局部参考 K</th>"
            "<th>局部温升 K</th></tr></thead><tbody>",
        ]
    )
    for d in r["designs"]:
        side = {"left": "左", "right": "右"}[d["design"]]
        labels = " / ".join(str(x) for x in d["source_colorbar_labels_K"])
        parts.append(
            f"<tr><td>{side}</td><td>{labels}</td>"
            f"<td>{_span(d['hottest_visible_color_bin_K'])} / "
            f"{d['hottest_palette_pixel_count']}</td>"
            f"<td>{_span(d['stations'][0]['source_temperature_K'])}</td>"
            f"<td>{_span(d['hotspot_minus_local_top_K'])}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table>",
            f"<p>局部温升左－右 {_span(r['source_left_minus_right_local_rise_K'])} K。"
            "真实铜损、深度、热导和边界条件未知；以下功率比仅为条件假设，非已辨识热阻。</p>",
            "<table><thead><tr><th>假设右/左总功率</th><th>局部温升/功率右/左比</th>"
            "</tr></thead><tbody>",
        ]
    )
    for a in r["conditional_rise_per_power_sensitivity"]:
        parts.append(
            f"<tr><td>{a['assumed_right_left_total_power_ratio']}</td>"
            f"<td>{_span(a['conditional_local_rise_per_power_ratio'])}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>仅绕组上方近似一维导热：恒定 k、轴向深度、无内部热源、"
            "无横向热流，宽度仅为图像像素；串联相对热阻 ∝ ∫dy/width，总热阻归一化为 1。"
            "各设计两端标定，其余六位置留出，不拟合内部。±2px 宽度及端点色阶敏感性。"
            "热容量设为 1、归一时间 12，无真实 W、W/K 或物理时间常数。</p>",
            "<table><thead><tr><th>设计/位置 px</th><th>类型</th><th>宽度 px</th>"
            "<th>源色阶 K</th><th>原生中点 K</th><th>变宽区间 K</th><th>等宽区间 K</th>"
            "<th>中点落入</th></tr></thead><tbody>",
        ]
    )
    for d in r["designs"]:
        side = {"left": "左", "right": "右"}[d["design"]]
        for s in d["stations"]:
            prefix = f"<tr><td>{side}/{s['y_pixel']}</td>"
            suffix = f"<td>{s['width_px']}</td><td>{_span(s['source_temperature_K'])}</td>"
            if s["role"] == "endpoint_calibration":
                parts.append(
                    prefix + "<td>端点标定</td>" + suffix + '<td colspan="4">不计留出</td></tr>'
                )
            else:
                hit = "是" if s["shape_midpoint_inside"] else "否（保留）"
                parts.append(
                    prefix
                    + "<td>内部留出</td>"
                    + suffix
                    + f"<td>{s['native_midpoint_K']:.5f}</td>"
                    + f"<td>{_span(s['predicted_shape_box_K'])}</td>"
                    + f"<td>{_span(s['uniform_box_K'])}</td><td>{hit}</td></tr>"
                )
    parts.append("</tbody></table>")
    for d in r["designs"]:
        held = [s for s in d["stations"] if s["role"] == "held_interior"]
        side = {"left": "左", "right": "右"}[d["design"]]
        n = d["native_relaxation"]
        parts.append(
            f"<p>{side}：变宽/等宽区间各 {sum(s['shape_box_overlap'] for s in held)}/6、"
            f"{sum(s['uniform_box_overlap'] for s in held)}/6 重合；"
            f"变宽中点 {sum(s['shape_midpoint_inside'] for s in held)}/6。"
            f"原生粗/细步 {n['coarse_steps']}/{n['fine_steps']}，"
            f"细网格独立串联稳态最大误差 {n['fine_independent_max_error_K']:.6g} K，"
            f"有限松弛归一残差 {n['fine_normalized_residual_K']:.6g} K。</p>"
        )
    parts.append(
        "<p>两种候选均与全部留出色阶重合，不能识别变宽模型或验证几何优化。"
        "保留左 530px 微小中点失败（低于色阶分辨率）及右 320px 失败。"
        "原生共 7200 步，有限松弛并非零残差。缺少实际损耗分布、几何、边界、原始场；"
        "未复现作者完整 FEA、未通过完整科学或硬件验收。</p></div>"
    )
    return "".join(parts)
