"""Private source-display residual projection; never decodes source or runs a solver."""

import json
from pathlib import Path

from benchmarks import yu_hao_calibration_display as b
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = b.DOI
ROW_SHA = "ad0dfbff151ae9ad2b62b5f4967731adf0b3b7c4618efd56df3559be2b10e09d"
MANIFEST_SHA = "009b91f8edb595d5a279771f93680b6fae6a9b6d0db6d300317cb33f28947b56"
RESULT_SHA = "f2f04987b606025deb73c78972fb5d118d265e63da8f17bc2e6f21169a454625"
CODE_SHA = "1814951c5b9198d03f9ff2ca7feb026bcf916e8ca0469311c03ca903d56fd124"


def load_yu_hao_calibration_display_projection(result_path, result_sha, source, row, manifest):
    require(
        type(row) is dict
        and document_hash(row) == ROW_SHA
        and type(manifest) is dict
        and document_hash(manifest) == MANIFEST_SHA,
        "Yu/Hao reviewed catalog/manifest differs",
    )
    require(result_sha == RESULT_SHA, "Yu/Hao reviewed display aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 39853 and _digest(raw) == RESULT_SHA, "Yu/Hao reviewed aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "Yu/Hao canonical display aggregate differs",
    )
    require(
        r["doi"] == DOI
        and r["runner_sha256"] == CODE_SHA
        and r["dependency_sha256"] == b.PINS
        and r["source_sha256"] == {str(k): v[1] for k, v in b.ASSETS.items()}
        and r["source_sizes"] == {str(k): v[0] for k, v in b.ASSETS.items()}
        and r["new_native_dynamic_steps"] == 0
        and r["displayed_calibration_only"]
        and all(
            r[k] is False
            for k in (
                "source_report_raw_residual_reproduced",
                "source_pdf_recovered",
                "original_numerical_acceptance",
                "independent_hardware",
            )
        ),
        "Yu/Hao reviewed source and diagnostic scope differs",
    )
    require(
        _digest(_file(b.ROOT, "benchmarks/yu_hao_calibration_display.py").read_bytes()) == CODE_SHA,
        "Yu/Hao reviewed runner differs",
    )
    require(set(b.pinned(source)) == {13, 14, 15}, "Yu/Hao exact source image subset differs")
    require(
        len(r["plots"]) == 4
        and len(r["common_mso_display"]) == 15
        and r["msi_visible_stroke_peak_interval_contains_printed_1"]
        and r["mso_visible_stroke_peak_upper_below_printed_2"]
        and r["mso_visible_stroke_peak_separated_from_baselines"],
        "Yu/Hao reviewed condition inventory differs",
    )
    return r


def fmt(v, digits=3):
    return "–".join(f"{x:.{digits}f}" for x in v)


def render_local_yu_hao_calibration_display(r):
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="yu-hao-calibration-display">',
        "<h4>Yu/Hao · 校准装置残差：原Fig13–15显示范围</h4>",
        "<p>核验作者CC BY4.0、官方出版PNG三张及冻结聚合和代码。"
        "本面板不解码或展示原图/原始数据，不重跑老4428合成计算。"
        "MSIS/MSOS在替代减速器的校准装置上加载，不是减速器扭转测量或真实刚度。"
        "原文正向加载图非双向及三次实验原始数据；PDF字节、RBF权重及原始记录仍不可得。</p>",
        "<p>三组RGB阈值，内区裁剪去边框及Fig15图例，按列中位数中心和全部墨迹外缘分别计算；"
        "纵轴标注刻度独立±2/±4像素，横轴端点及内刻度独立保护。"
        "仅覆盖可见列，可能遗漏边界或被遮挡部分；区间是确定性显示保护，非统计置信区间。"
        "峰值为选定可见墨迹的绝对角秒，不是全原始样本峰值。</p>",
        "<table><thead><tr><th>曲线</th><th>宽中心峰″</th><th>窄外缘峰″</th>"
        "<th>宽外缘峰″</th><th>正峰宽扭矩 Nm</th><th>可见列/1131</th></tr></thead><tbody>",
    ]
    labels = ("Fig13 MSIS 所提", "Fig14 MSOS 所提", "Fig15 B样条", "Fig15 多项式")
    for label, q in zip(labels, r["plots"], strict=True):
        c = q["combined_envelope"]
        coverage = [x["covered_columns"] for x in q["thresholds"]]
        parts.append(
            f"<tr><td>{label}</td><td>{fmt(c['center_peak_abs_axis4_arcsec'])}</td>"
            f"<td>{fmt(c['outer_stroke_peak_abs_axis2_arcsec'])}</td>"
            f"<td>{fmt(c['outer_stroke_peak_abs_axis4_arcsec'])}</td>"
            f"<td>{fmt(c['center_positive_peak_torque_axis4_Nm'], 1)}</td>"
            f"<td>{min(coverage)}–{max(coverage)}</td></tr>"
        )
    rows = r["common_mso_display"]

    def finite(k):
        v = [x["independent_axis_corner_sensitivity"]["4"][k] for x in rows]
        return [min(i[0] for i in v), max(i[1] for i in v)]

    parts.extend(
        [
            "</tbody></table><p>MSIS报告±1″：窄外缘略超过，宽外缘.970–1.121″且中心跨1，"
            "不能据此认定真实原始超标；MSOS覆盖可见宽外缘1.724–1.903″，低于报告2″且与两个"
            "基线分离，但不保证源全数据精度。</p>",
            f"<p>15个共同列变体（三阈值×五种±2像素横移），"
            f"覆盖{min(x['common_columns'] for x in rows)}–{max(x['common_columns'] for x in rows)}"
            "/1131内区列，不插值、不补遮挡。等列中心显示RMS；独立宽轴角点变体中"
            f"B样条/所提比{fmt(finite('spline_to_proposed_display_rms_ratio'))}，"
            f"多项式/所提比{fmt(finite('polynomial_to_proposed_display_rms_ratio'))}。"
            "不是实际记录的RMSE或原论文精度复现。</p>",
            f"<p>Fig14和Fig15 B样条的不同纵轴跨度5/25″归一化后，"
            f"宽轴角点的形态RMS {fmt(finite('normalized_shape_rms'), 5)}（无量纲显示跨度），"
            "只说明可见几何接近，不能指认原数据相同、作者重复使用或错误。"
            "不评定减速器精度、实际校准器刚度、完整论文或硬件门槛。</p></section>",
        ]
    )
    return "".join(parts)
