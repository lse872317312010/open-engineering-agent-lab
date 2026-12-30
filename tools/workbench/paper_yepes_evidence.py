"""Private aggregate-only Yepes H9 evidence projection.

The original strict JSON contains aggregate counts/worst coordinates, not
per-node traces or a generated model artifact. Do not invent a heatmap.
"""

import json
import math
from pathlib import Path

from benchmarks import frontier_yepes_lut as y
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import SHA, _digest, _file, _h, require

DOI = y.DOI.lower()
ENTRY = "benchmarks/frontier_yepes_lut.py"
ROOT = Path(y.__file__).resolve().parents[1]
GRIDS = (
    ("source_50_angle_metrics", 50, 217313),
    ("dense_subset_720_angle_metrics", 720, 2156),
    ("dense_subset_1440_angle_metrics", 1440, 2156),
)
LIMITS = {
    "first_phase_positive_A": y.IPK,
    "first_phase_abs_A": y.IPK,
    "all_phase_abs_A": y.IPK,
    "selected_opposite_positive_V": y.VPK,
    "selected_opposite_abs_V": y.VPK,
    "all_line_abs_V": y.VPK,
    "torque_ripple_Nm": y.RIPPLE,
}
LABELS = {
    "first_phase_positive_A": "作者所选第一相正峰 (A)",
    "first_phase_abs_A": "第一相绝对峰值 (A)",
    "all_phase_abs_A": "全部6相绝对峰值 (A)",
    "selected_opposite_positive_V": "作者所选对相线电压正峰 (V)",
    "selected_opposite_abs_V": "所选对相线电压绝对峰 (V)",
    "all_line_abs_V": "全部15线对绝对峰值 (V)",
    "torque_ripple_Nm": "转矩波动 (N·m)",
}


def _json(raw):
    def unique(items):
        obj = {}
        for key, value in items:
            require(key not in obj, "duplicate Yepes JSON key")
            obj[key] = value
        return obj

    obj = json.loads(raw, object_pairs_hook=unique)
    require(
        type(obj) is dict
        and (json.dumps(obj, sort_keys=True, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Yepes result JSON",
    )
    return obj


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _count(x, n):
    return type(x) is int and 0 <= x <= n


def _coord(row, t, f):
    require(
        set(row) == {"max", "torque_ref_Nm", "frequency_Hz"}
        and all(_number(v) for v in row.values())
        and row["max"] >= 0
        and t[0] <= row["torque_ref_Nm"] <= t[1]
        and f[0] <= row["frequency_Hz"] <= f[1],
        "Yepes recorded worst-node coordinate differs",
    )


def _grids(report):
    t, f = report["torque_ref_Nm"], report["frequency_Hz"]
    require(
        t == [-19.399999618530273, 19.399999618530273]
        and f == [68.80000305175781, 147.3000030517578],
        "Yepes recorded LUT axis range differs",
    )
    rows = []
    for key, angle, n in GRIDS:
        g = report[key]
        require(
            set(g)
            == {
                "nodes",
                "maxima",
                "exceeds_limit_plus_0p001",
                "all_line_over_opposite_abs_plus_0p001",
            }
            and g["nodes"] == n
            and set(g["maxima"]) == set(y.KEYS)
            and set(g["exceeds_limit_plus_0p001"]) == set(LIMITS)
            and _count(g["all_line_over_opposite_abs_plus_0p001"], n),
            "Yepes aggregate grid identity differs",
        )
        for row in g["maxima"].values():
            _coord(row, t, f)
        counts = g["exceeds_limit_plus_0p001"]
        for metric, limit in LIMITS.items():
            count = counts[metric]
            require(
                _count(count, n) and (count > 0) == (g["maxima"][metric]["max"] > limit + 0.001),
                "Yepes aggregate constraint count/max differs",
            )
        for stronger, weaker in (
            ("all_phase_abs_A", "first_phase_abs_A"),
            ("first_phase_abs_A", "first_phase_positive_A"),
            ("all_line_abs_V", "selected_opposite_abs_V"),
            ("selected_opposite_abs_V", "selected_opposite_positive_V"),
        ):
            require(
                counts[stronger] >= counts[weaker]
                and g["maxima"][stronger]["max"] + 1e-10 >= g["maxima"][weaker]["max"],
                "Yepes stronger constraint identity differs",
            )
        rows.append((angle, g))
    coarse = rows[0][1]["exceeds_limit_plus_0p001"]
    require(
        coarse["first_phase_positive_A"]
        == coarse["selected_opposite_positive_V"]
        == coarse["torque_ripple_Nm"]
        == 0
        and coarse["all_phase_abs_A"] > 0
        and coarse["all_line_abs_V"] > 0,
        "Yepes source/stronger negative witness differs",
    )
    for metric in LIMITS:
        require(
            rows[2][1]["exceeds_limit_plus_0p001"][metric]
            >= rows[1][1]["exceeds_limit_plus_0p001"][metric],
            "Yepes dense nested-grid counts differ",
        )
    require(
        isinstance(report["dense_subset_selection_sha256"], str)
        and SHA.fullmatch(report["dense_subset_selection_sha256"])
        and report["dense_subset_selection_sha256"]
        == "c7ad1541b0b6b37175317a7e7b905f6bc6a0029d9e452500b017b4a8cfcfc5a2",
        "Yepes dense subset selection identity missing",
    )
    return rows


def _interpolation(report):
    r = report["partial_cell_interpolation"]
    maxcells = (389 - 1) * (786 - 1)
    for key in (
        "complete_cells",
        "partial_cells",
        "complete_midpoint_count",
        "partial_midpoints_inside_interpolated_envelope",
        "partial_envelope_midpoints_torque_error_gt_0p001",
    ):
        require(_count(r[key], maxcells), "Yepes interpolation count differs")
    require(
        r["complete_cells"] + r["partial_cells"] <= maxcells
        and r["complete_midpoint_count"] == 256
        and 0
        < r["partial_envelope_midpoints_torque_error_gt_0p001"]
        <= r["partial_midpoints_inside_interpolated_envelope"]
        <= r["partial_cells"],
        "Yepes partial boundary identity differs",
    )
    worst = r["worst_partial_midpoint"]
    require(
        _number(worst["error_Nm"])
        and worst["error_Nm"] > 0.001
        and worst["valid_corners"] in (1, 2, 3)
        and report["torque_ref_Nm"][0] <= worst["torque_ref_Nm"] <= report["torque_ref_Nm"][1]
        and report["frequency_Hz"][0] <= worst["frequency_Hz"] <= report["frequency_Hz"][1]
        and _number(r["complete_midpoint_max_abs_torque_error_Nm"])
        and 0 <= r["complete_midpoint_max_abs_torque_error_Nm"] <= 0.001,
        "Yepes interpolation negative witness differs",
    )
    return r


def load_yepes_projection(result_path, result_sha, source_root, catalog_row):
    """Verify original direct data identities and existing aggregate report, no solver."""
    require(
        isinstance(result_sha, str) and SHA.fullmatch(result_sha),
        "previously trusted Yepes result SHA-256 required",
    )
    entry = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["input_policy"] == "operator_local"
        and catalog_row["intake_cohort"] == "frontier_dec30"
        and entry is not None
        and entry["path"] == ENTRY,
        "catalog does not bind reviewed Yepes entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(entry["sha256"] == code_sha, "reviewed Yepes entrypoint bytes differ")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Yepes aggregate result identity differs")
    report = _json(raw)
    require(
        report["doi"] == y.DOI
        and report["dataset_doi"] == y.DATASET
        and report["commit"] == y.COMMIT
        and report["source_repository"] == y.REPO
        and report["source_license"] == "CC BY 4.0"
        and report["original_file_sha256"] == {name: v[1] for name, v in y.PINS.items()}
        and report["original_pdf_sha256"] is None
        and report["original_hardware_data"] is False
        and report["scientific_acceptance"] == "not_evaluated"
        and report["closed_loop_admission"] == "blocked",
        "Yepes source/run/scope identity differs",
    )
    source_root = Path(source_root).absolute()
    require(
        source_root.is_dir() and source_root.resolve() == source_root,
        "linked or invalid Yepes source root",
    )
    # Existing bounded byte/Git blob checks only. No MAT decode or optimizer.
    y.source_bytes(source_root)
    require(
        report["map_shape"] == [389, 786]
        and report["valid_nodes"] == 217313
        and report["invalid_zero_padding"] == 88441
        and report["valid_nodes"] + report["invalid_zero_padding"] == 389 * 786
        and report["valid_zero_rows"] == 332,
        "Yepes LUT domain count differs",
    )
    desc = y.model().description
    comp = report["compiler_and_independent_reference"]
    require(
        comp["compiler_spec_sha256"] == document_hash(desc)
        and comp["transcription_sha256"] == y.TRANSCRIPTION_SHA
        and comp["compiler_probes"] == 648
        and not desc["states"]
        and not desc["updates"],
        "Yepes regenerated compiler-description identity differs",
    )
    for key, value in comp.items():
        if key.endswith("_error") or "_max_" in key:
            require(_number(value) and value >= 0, "invalid Yepes recorded independent error")
    rows = _grids(report)
    interpolation = _interpolation(report)
    return dict(
        result_sha=result_sha,
        code_sha=code_sha,
        description_sha=comp["compiler_spec_sha256"],
        transcription_sha=y.TRANSCRIPTION_SHA,
        desc=desc,
        grids=rows,
        interpolation=interpolation,
        valid_nodes=report["valid_nodes"],
        padding=report["invalid_zero_padding"],
        valid_zero=report["valid_zero_rows"],
        source_hashes=report["original_file_sha256"],
        subset_sha=report["dense_subset_selection_sha256"],
        comp=comp,
    )


def render_local_yepes(p):
    """Only recorded aggregate bars, no speculative node heatmap or trajectory."""
    desc = p["desc"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Yepes 六相 H9 查表约束</h4>",
        "<p>核对实际作者固定版本五个文件、已有严格 JSON 与重建的编译描述摘要。"
        "无独立运行凭证、逐点记录或原 IEEE PDF；未解码系数或重新执行仿真。"
        "不绘制未记录的逐节点热图或波形。静态模型与约束证据，非硬件或闭环验收。</p><dl>",
        f"<dt>源 LUT</dt><dd>{p['valid_nodes']} 有效节点，{p['padding']} 域外零填充，"
        f"{p['valid_zero']} 有效零值节点</dd>",
    ]
    for label, key in (
        ("可信结果", "result_sha"),
        ("审核代码", "code_sha"),
        ("转写", "transcription_sha"),
        ("记录编译描述", "description_sha"),
        ("密集子集选择", "subset_sha"),
    ):
        parts.append(f"<dt>{label}摘要</dt><dd><code>{_h(p[key])}</code></dd>")
    parts.append("</dl><details><summary>五个实际核对的源文件摘要</summary><dl>")
    for name, digest in sorted(p["source_hashes"].items()):
        parts.append(f"<dt>{_h(name)}</dt><dd><code>{_h(digest)}</code></dd>")
    parts.extend(
        [
            "</dl></details><h4>结构 · 已核对重建的 H9 无状态描述</h4>",
            f"<p>{_h(desc['id'])} · {_h(desc['state_update'])}。"
            "输入是谐波系数与外部三角基，输出为电流及解析导数；"
            "不是六相动态植物或真实采样时钟。</p><details><summary>方程和端口</summary><ul>",
        ]
    )
    for eq in desc["equations"]:
        parts.append(
            f"<li><code>{_h(eq['name'])} = {_h(eq['expr'])}</code> ({_h(eq['unit'])})；"
            f"依赖 {_h(', '.join(eq['dependencies']))}</li>"
        )
    parts.append("</ul><dl>")
    for label, values in (("输入", desc["inputs"]), ("输出", desc["outputs"])):
        for name, value in values.items():
            parts.append(f"<dt>{label} {_h(name)}</dt><dd>{_h(value)}</dd>")
    parts.extend(
        [
            "</dl></details><h4>实验 · 约束超限计数（限值+0.001）</h4>",
            "<p>作者 50 角度检查覆盖全 217313 有效节点；720/1440 角度为同一 2156 点边界增强子集。"
            "各栏分母不同，只比较各自百分比，不能外推全图连续极值。"
            "作者检查第一相与所选对相线端，全部6相/15线对为更强约束，并非原文优化容差。</p>",
        ]
    )
    plotted = (
        "first_phase_positive_A",
        "all_phase_abs_A",
        "selected_opposite_positive_V",
        "all_line_abs_V",
        "torque_ripple_Nm",
    )
    colors = ("#b08c48", "#a34e48", "#175f59")
    parts.append(
        '<svg viewBox="0 0 600 340" width="100%" role="img" '
        'aria-label="recorded constraint violation fractions">'
    )
    for idx, metric in enumerate(plotted):
        top = idx * 66 + 15
        for j, ((_angle, g), color) in enumerate(zip(p["grids"], colors, strict=True)):
            count = g["exceeds_limit_plus_0p001"][metric]
            width = 570 * count / g["nodes"]
            parts.append(
                f'<rect x="15" y="{top + j * 15}" width="{width:.3f}" height="11" fill="{color}"/>'
            )
    parts.append(
        "</svg><p>自上而下：第一相正峰、全部相绝对峰、所选线对正峰、全部线对绝对峰、"
        "转矩波动。黄/红/绿为 50/720/1440 角度，每组宽度相对本组节点数。</p>"
    )
    for angle, g in p["grids"]:
        parts.append(f"<h4>{angle} 角度 · {g['nodes']} 节点</h4><dl>")
        for key, limit in LIMITS.items():
            count = g["exceeds_limit_plus_0p001"][key]
            worst = g["maxima"][key]
            parts.append(
                f"<dt>{_h(LABELS[key])} · 限值 {_h(limit)}</dt><dd>"
                f"{count}/{g['nodes']} ({100 * count / g['nodes']:.3f}%)；"
                f"峰 {_h(worst['max'])}，"
                f"{_h(worst['frequency_Hz'])} Hz / {_h(worst['torque_ref_Nm'])} N·m</dd>"
            )
        parts.append(
            f"<dt>全部线对超过所选对相绝对值+0.001 V</dt><dd>"
            f"{g['all_line_over_opposite_abs_plus_0p001']}/{g['nodes']}</dd></dl>"
        )
    r = p["interpolation"]
    worst = r["worst_partial_midpoint"]
    parts.extend(
        [
            "<h4>插值边界 · 负结果</h4>",
            f"<p>{r['complete_cells']} 完整支撑单元，{r['partial_cells']} 部分支撑单元；"
            f"{r['partial_midpoints_inside_interpolated_envelope']} 个在插值包络内的部分中点中，"
            f"{r['partial_envelope_midpoints_torque_error_gt_0p001']} "
            "个转矩误差&gt;0.001 N·m。</p>",
            f"<p>最差 {_h(worst['error_Nm'])} N·m，"
            f"{_h(worst['frequency_Hz'])} Hz / {_h(worst['torque_ref_Nm'])} N·m，"
            f"{worst['valid_corners']} 个有效角点；完整支撑 {r['complete_midpoint_count']} 个对照"
            f"最大误差 {_h(r['complete_midpoint_max_abs_torque_error_Nm'])} N·m。"
            "这是朴素双线性插值诊断，不是作者实际 Simulink 边界策略。</p>",
            f"<p>{p['comp']['compiler_probes']} 个编译静态探针；"
            f"电流独立参考误差 {_h(p['comp']['compiled_current_vs_independent_max_A'])} A。"
            "没有测量波形或连续约束保证。</p></div>",
        ]
    )
    return "".join(parts)
