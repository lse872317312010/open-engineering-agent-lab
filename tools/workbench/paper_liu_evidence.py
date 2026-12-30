"""Liu single-shunt static geometry and aggregate native output projection.

The recorded stdout has no distinct receipt, per-cycle trace or generated model
artifact. A trusted result byte digest and regenerated description hash bind
the limited recorded evidence, not a physical plant/controller execution.
"""

import json
import math
from pathlib import Path

import numpy as np

from benchmarks import frontier_liu_mdz as liu
from tools.workbench.paper_lc_evidence import SHA, _digest, _file, _h, require

DOI = liu.DOI
ENTRY = "benchmarks/frontier_liu_mdz.py"
ROOT = Path(liu.__file__).resolve().parents[1]
REFS = {
    "0.00": [0.0, 0.0],
    "0.05": [0.05, 0.0],
    "0.20": [0.2, 0.01],
    "0.35": [0.35, 0.1],
    "0.66": [0.66, 0.0],
}
MODES = ("IDCS", "RACS")
METHODS = ("conventional", "SSPS", "IDCS", "RACS")


def _json(raw):
    def unique(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate Liu report JSON key")
            result[key] = value
        return result

    obj = json.loads(raw, object_pairs_hook=unique)
    require(
        type(obj) is dict
        and (json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode()
        == raw,
        "noncanonical Liu report JSON",
    )
    return obj


def _vec(value):
    require(
        type(value) is list
        and len(value) == 2
        and all(type(v) in (int, float) and math.isfinite(v) for v in value),
        "invalid Liu recorded vector",
    )
    return np.array(value)


def _check_runs(native, selected):
    runs = native["runs"]
    require(len(runs) == len(REFS) * len(MODES), "Liu recorded run inventory differs")
    selected_runs = []
    periods = 0
    for (key, ref), pair in zip(REFS.items(), zip(runs[::2], runs[1::2], strict=True), strict=True):
        r = _vec(ref)
        near = liu.map_near(r)
        require(
            liu.allowed(r) and liu.allowed(near, measured=True),
            "Liu reviewed measurable geometry differs",
        )
        for mode, item in zip(MODES, pair, strict=True):
            require(
                item["mode"] == mode and np.array_equal(_vec(item["ref_pu"]), r),
                "Liu recorded mode/reference differs",
            )
            second = _vec(item["racs_second_vector_pu"])
            require(
                np.max(abs(second - (2 * r - near))) <= 1e-12,
                "Liu recorded second-vector geometry differs",
            )
            cycles = item["cycles"]
            measured = item["measurement_cycles"]
            alternating = mode == "RACS" and not liu.allowed(r, measured=True)
            pairs = cycles // 2 if alternating else 0
            require(
                type(cycles) is int
                and 1 <= cycles <= 20
                and item["racs_mdz_alternation"] is alternating
                and item["racs_completed_pairs"] == pairs
                and measured == ((cycles + 1) // 2 if alternating else cycles)
                and item["samples"] == 2 * measured
                and 0 <= item["cycles_above_rated_current_magnitude"] <= cycles,
                "Liu cycle/ADC-count semantics differ",
            )
            final_debt = _vec(item["final_voltage_debt_pu_cycles"])
            _vec(item["final_dq_A"])
            if key == "0.66":
                stop = (
                    "second compensation outside hexagon"
                    if mode == "RACS"
                    else "accumulated target outside hexagon"
                )
                require(
                    cycles == 1
                    and item["stopped"] == stop
                    and not liu.allowed(second)
                    and np.max(abs(final_debt - (r - near))) <= 1e-12,
                    "Liu stopped compensation witness differs",
                )
            else:
                require(
                    cycles == 20 and item["stopped"] is None, "Liu completed run identity differs"
                )
                if alternating:
                    require(
                        np.max(abs(final_debt)) <= 1e-12
                        and item["max_racs_pair_balance_pu"] <= 1e-12,
                        "Liu balanced RACS pair witness differs",
                    )
            if not pairs:
                require(
                    item["max_racs_pair_balance_pu"] is None
                    and item["max_racs_pair_vs_average_current_A"] is None,
                    "Liu absent pair metric differs",
                )
            periods += cycles
            if key == selected:
                selected_runs.append(item)
    require(
        periods == native["native_periods"] == 162
        and native["native_half_segment_subholds"] == 2268
        and len(selected_runs) == 2,
        "Liu selected run coverage differs",
    )
    return selected_runs


def _check_figures(fig):
    require(
        fig["publisher_pdf_sha256"] == liu.PDF_SHA
        and fig["original_hashes"] == {str(n): v[0] for n, v in liu.FIGURES.items()},
        "Liu publisher source identity differs",
    )
    rows = fig["plotted_error_envelopes"]
    require(len(rows) == 8, "Liu recorded figure envelope inventory differs")
    for table, group in zip(liu.TABLE, (rows[:4], rows[4:]), strict=True):
        num, rpm, _, _, rms, mae = table
        for i, row in enumerate(group):
            require(
                row["figure"] == num
                and row["rpm"] == rpm
                and row["method"] == METHODS[i]
                and row["printed_RMS_A"] == rms[i]
                and row["printed_MAE_A"] == mae[i],
                "Liu published numerical identity differs",
            )
            compatible = True
            for kind in ("RMS", "MAE"):
                lo, hi = _vec(row[f"visible_{kind}_envelope_A"])
                require(0 <= lo <= hi, "Liu visible envelope bounds differ")
                compatible = compatible and lo <= row[f"printed_{kind}_A"] <= hi
            require(
                row["conditional_visible_consistency"] is bool(compatible)
                and 0 <= row["clipped_columns"] <= row["columns"]
                and 0 <= row["missing_columns"] <= row["columns"],
                "Liu plotted-envelope conditional identity differs",
            )
    cursor = fig["zero_speed_cursor_check"]
    require(len(cursor) == 2, "Liu cursor inventory differs")
    for row, method, printed, peak in zip(cursor, MODES, (0.930, 1.138), (2.4, 3.3), strict=True):
        lo, hi = _vec(row["pixel_interval_ms"])
        require(
            row["method"] == method
            and row["source_cursor_ms"] == printed
            and row["source_peak_label_A"] == peak
            and row["time_consistent"] is bool(lo <= printed <= hi)
            and lo <= row["cursor_ms"] <= hi
            and math.isclose(row["source_nominal_overshoot_pct"], 100 * (peak - 2) / 2),
            "Liu recorded source cursor differs",
        )
    return rows, cursor


def load_liu_projection(result_path, result_sha, case, catalog_row):
    """Bind trusted aggregate JSON to reviewed source/model identities."""
    require(
        isinstance(result_sha, str) and SHA.fullmatch(result_sha),
        "previously trusted Liu result SHA-256 required",
    )
    require(case in REFS, "unknown Liu original-reference case")
    entry = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["input_policy"] == "operator_local"
        and catalog_row["intake_cohort"] == "frontier_dec30"
        and entry is not None
        and entry["path"] == ENTRY,
        "catalog does not bind reviewed Liu entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(entry["sha256"] == code_sha, "reviewed Liu entrypoint differs")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Liu aggregate result identity differs")
    report = _json(raw)
    require(set(report) == {"native", "source_figures"}, "Liu aggregate fields differ")
    native, fig = report["native"], report["source_figures"]
    require(
        native["doi"] == DOI
        and native["source_url"] == liu.URL
        and native["source_transcription_sha256"] == liu.SOURCE_SHA
        and native["scientific_acceptance"] == "not_evaluated"
        and native["closed_loop_admission"] == "blocked"
        and native["source_parameters"]
        == dict(
            R_ohm=liu.R,
            Ld_H=liu.LD,
            Lq_H=liu.LQ,
            Ts_s=liu.TS,
            xblind=liu.XB,
            inferred_window_s=liu.TMIN,
        ),
        "Liu recorded source/model/scope identity differs",
    )
    model = liu.recurrence()  # compile only; no model.step or benchmark replay
    desc = model.description
    desc_sha = liu.sha(json.dumps(desc, sort_keys=True, allow_nan=False).encode())
    require(
        desc_sha == native["compiler_spec_sha256"] and desc["period_s"] == liu.TS,
        "Liu recorded compiler description identity differs",
    )
    grid = native["grid"]
    require(
        grid["grid_points"] == 10086
        and grid["originally_measurable"] == 4608
        and grid["oeal_linear_region_points"] == 7530,
        "Liu recorded geometry grid identity differs",
    )
    selected = _check_runs(native, case)
    rows, cursor = _check_figures(fig)
    for metric in (
        "max_mixed_epoch_error_A",
        "max_same_epoch_error_A",
        "native_reference_max_error_A",
        "compiler_recurrence_max_error_pu",
    ):
        require(
            type(native[metric]) in (int, float)
            and math.isfinite(native[metric])
            and native[metric] >= 0,
            "invalid Liu recorded aggregate metric",
        )
    require(
        native["max_same_epoch_error_A"] < 1e-10
        and native["max_mixed_epoch_error_A"] > native["max_same_epoch_error_A"],
        "Liu recorded same/mixed epoch witness differs",
    )
    r = _vec(REFS[case])
    second = _vec(selected[1]["racs_second_vector_pu"])
    # First nearest vector derived from the recorded RACS equation, not an
    # archived per-cycle sample. Static boundaries are computed from code.
    first = 2 * r - second
    return dict(
        case=case,
        result_sha=result_sha,
        code_sha=code_sha,
        source_sha=liu.PDF_SHA,
        transcription_sha=liu.SOURCE_SHA,
        description_sha=desc_sha,
        desc=desc,
        ref=r.tolist(),
        first=first.tolist(),
        second=second.tolist(),
        hexagon=liu.V[1:7].tolist(),
        triangles=[liu.triangle(k).tolist() for k in range(6)],
        runs=selected,
        figures=rows,
        cursors=cursor,
        source_figures=fig["original_hashes"],
        native=native,
    )


def render_local_liu(p):
    """Static voltage geometry and recorded ADC/error aggregates, not time-series."""
    # Scope includes both source hexagon and out-of-bounds compensation.
    scale = 175

    def pt(v):
        return 300 + scale * v[0], 145 - scale * v[1]

    def points(vs):
        return " ".join(f"{x:.3f},{y:.3f}" for x, y in map(pt, vs))

    desc = p["desc"]
    native = p["native"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Liu 跨周期单电阻采样死区补偿</h4>",
        "<p>核对现有严格 JSON 及重新编译的描述摘要。不存在独立运行凭证、逐周期轨迹或"
        "生成模型原件；没有重新执行原生仿真。固定零速、合成48 V 诊断，非作者硬件实验。"
        "原始科学门槛不变。</p><dl>",
        f"<dt>参考</dt><dd>{_h(p['ref'])} pu</dd>",
    ]
    for label, key in (
        ("可信结果", "result_sha"),
        ("现有审核代码", "code_sha"),
        ("记录原 PDF", "source_sha"),
        ("转写", "transcription_sha"),
        ("记录编译描述", "description_sha"),
    ):
        parts.append(f"<dt>{label}摘要</dt><dd><code>{_h(p[key])}</code></dd>")
    parts.extend(
        [
            "</dl><h4>结构 · 已核对重建的递推描述</h4>",
            f"<p>{_h(desc['id'])} · {_h(desc['state_update'])}；电压归一化单位为 pu。"
            "最近可采样矢量由外部调制几何提供，而非完整闭环或 ADC 电路拓扑。</p>",
            "<details><summary>递推输入、方程与状态</summary><ul>",
        ]
    )
    for eq in desc["equations"]:
        parts.append(
            f"<li><code>{_h(eq['name'])} = {_h(eq['expr'])}</code>；"
            f"依赖 {_h(', '.join(eq['dependencies']))}</li>"
        )
    parts.append("</ul><dl>")
    for label, values in (("输入", desc["inputs"]), ("输出", desc["outputs"])):
        for name, value in values.items():
            parts.append(f"<dt>{label} {_h(name)}</dt><dd>{_h(value)}</dd>")
    for name, value in desc["states"].items():
        parts.append(
            f"<dt>状态 {_h(name)}</dt><dd>{_h(value['initial'])} → {_h(desc['updates'][name])}</dd>"
        )
    parts.extend(
        [
            "</dl></details><h4>几何 · 归一化可行电压与跨周期补偿</h4>",
            '<svg viewBox="0 0 600 290" width="100%" role="img" '
            'aria-label="ideal voltage hexagon and recorded compensation">',
            f'<polygon points="{points(p["hexagon"])}" fill="#eef4f4" stroke="#748b8b"/>',
        ]
    )
    for triangle in p["triangles"]:
        parts.append(f'<polygon points="{points(triangle)}" fill="#cfe8dc" stroke="#5f9d87"/>')
    for _label, key, color in (
        ("ref", "ref", "#175f59"),
        ("derived first", "first", "#a65b18"),
        ("formula second", "second", "#b91c1c"),
    ):
        x, y = pt(p[key])
        parts.append(
            f'<line x1="300" y1="145" x2="{x:.3f}" y2="{y:.3f}" stroke="{color}" stroke-width="2"/>'
        )
        parts.append(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="4" fill="{color}"/>')
    parts.extend(
        [
            "</svg><p>灰六边形为理想电压范围，浅绿为双采样窗口几何。"
            "绿：记录参考；橙：由记录参考与第二矢量公式反推的第一矢量；"
            "红：记录 RACS 第二矢量公式（不一定实际施加）。静态几何非时间波形。</p>",
            f"<p>记录第二矢量 {_h(p['second'])} pu；反推第一矢量 {_h(p['first'])} pu。</p>",
            f"<p>历史几何检查 {native['grid']['grid_points']} 点，"
            f"原始可采样 {native['grid']['originally_measurable']} 点；"
            f"最近距离误差 {_h(native['grid']['global_nearest_distance_error_pu'])} pu。</p>",
            "<h4>实验 · 所选参考的 IDCS / RACS 结果</h4><dl>",
        ]
    )
    for row in p["runs"]:
        parts.append(
            f"<dt>{_h(row['mode'])}</dt><dd>{row['cycles']} 周期，"
            f"{row['measurement_cycles']} 个采样周期 / {row['samples']} 次采样；"
            f"末端 dq {_h(row['final_dq_A'])} A；"
            f"电压债务 {_h(row['final_voltage_debt_pu_cycles'])} pu·周期；"
            f"停止：{_h(row['stopped'] or '无')}；"
            f"超过标称4 A 次数 {row['cycles_above_rated_current_magnitude']}。</dd>"
        )
    parts.extend(
        [
            "</dl><h4>ADC 时间平面 · 全部记录工况的聚合误差</h4>",
            f"<p>同一时刻重建最大误差 {_h(native['max_same_epoch_error_A'])} A；"
            f"异时刻采样强行当作同一时刻误差 {_h(native['max_mixed_epoch_error_A'])} A。"
            f"推导最小采样窗口 {_h(native['source_parameters']['inferred_window_s'] * 1e6)} µs；"
            "并未记录真实 ADC 触发与逐周期波形。</p>",
            f"<p>{native['native_periods']} 周期、{native['native_half_segment_subholds']} 子区间；"
            "两个不满足六边形的补偿分支都停止，未抹除失败。</p>",
            "<details><summary>原图可见 RMS/MAE 条件区间与印刷数值</summary>",
            f"<p>历史记录 {2 * sum(r['conditional_visible_consistency'] for r in p['figures'])}/16 "
            "印刷数值条件相容。"
            "原图像未在本次读取；历史可见区间不是原始样本统计复现。</p><dl>",
        ]
    )
    for row in p["figures"]:
        parts.append(
            f"<dt>Fig.{row['figure']} {_h(row['method'])}</dt><dd>"
            f"RMS {_h(row['printed_RMS_A'])} A，区间 {_h(row['visible_RMS_envelope_A'])}；"
            f"MAE {_h(row['printed_MAE_A'])} A，区间 {_h(row['visible_MAE_envelope_A'])}；"
            f"裁剪列 {row['clipped_columns']}。</dd>"
        )
    for row in p["cursors"]:
        parts.append(
            f"<dt>Fig.21 {_h(row['method'])}</dt><dd>"
            f"印刷游标 {_h(row['source_cursor_ms'])} ms，"
            f"像素推断区间 {_h(row['pixel_interval_ms'])} ms；"
            "峰值标签并非独立校准电流。</dd>"
        )
    parts.append("</dl></details></div>")
    return "".join(parts)
