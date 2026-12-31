"""Private exact Fig4/Eq5 Wang aggregate; never source image extraction or replay."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from oeal.paper_experiments import load_manifest
from tools.workbench.paper_lc_evidence import _digest, _file, require
from tools.workbench.paper_wang_ssfm_evidence import DOI, ROOT, load_wang_ssfm_projection

MANIFEST_SHA = "745ecd8396cbdf255ddeb316cbd5bc84ccae81b297e89a4fa0de049d848abb83"
RAW_ROW_SHA = "facd2e9b4722094ecfbcb78d552bca10e476e0417dee15c5c43fecb368147094"
ROW_SHA = "45ec4c59a07e2807d361f9782d9f87ba39ad14c8ce2b66a6c46a3c9d57934914"
RESULT_SHA = "43fb428ec0f2e335f57d643ca9c3769860ea1a4a6bcaa81342cdfad52f7fc923"
CODE_SHA = "bf121392ca03cce03b0a3b1ed5b0c63115f15463fc98f7c4e322bdbd73ff8bbf"
PDF_SHA = "4d8a19aca868ee76953fba9c89d3033d4dfc63fdc5b9585ec99fd5f3b3461cf6"
OLD_SHA = "b17b61c4fd14c1d400aac6e787d4e1986d988fcf8adaa979487325df807ed0a0"
FIG_SHA = "0877d359d983daa19899923d76bb96ff17aebbc7dfd8686ef947e10d089a3ed5"
ENTRY = "benchmarks/wang_ssfm_current_consistency.py"
CORE = {
    "benchmarks/frontier_wang_ssfm.py":
        "ecee5ac65d0dbdbfb4066a4d740a753233268cd3c0643e0f436e5301c6efb70c",
    "benchmarks/qu_source_feedforward.py":
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f",
    "benchmarks/track_e/joint.py":
        "f98752260efc878b76cf4d48e84109dae4a3db4aa1e41c87cf1245d42e43d2d0",
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/models/__init__.py":
        "e2b59295bde93e12b922876d581058f3fa578d72234d1a7ee72aa74938fbe57d",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/studies.py": "c0c80073b5129969ac97cd3183b1d0db48ccac006130e5cc3c24a4951c194414",
}
PINS = {ENTRY: CODE_SHA, **CORE}
LAWS = (
    "literal_table_angular_numeric",
    "prior_fig5_linear_tail_extrapolation_numeric",
    "prior_fig5_direct_red_display_numeric",
)
BOUNDS = ("centroid_bound_A", "visible_ink_bound_A")


def _interval(v):
    return (
        type(v) is list
        and len(v) == 2
        and all(type(x) in (int, float) and math.isfinite(x) for x in v)
        and v[0] <= v[1]
    )


def _validate(r):
    require(
        r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["source_fig4_rgb_sha256"] == FIG_SHA
        and r["prior_fig5_aggregate_sha256"] == OLD_SHA
        and r["runner_sha256"] == CODE_SHA
        and r["core_pins"] == CORE
        and r["compiler_eq2_3_5_max_error"] == 0.0
        and r["original_scientific_acceptance"] is False
        and r["independent_hardware_acceptance"] is False
        and all(
            r[k] is True
            for k in (
                "dummy_inertia_not_source",
                "native_torque_port_only",
                "no_source_gait_or_dynamic_reproduction",
                "old_fig5_tail_low_speed_extrapolated",
                "source_Kt_unknown",
                "source_centroid_not_raw_sample_mean",
                "source_current_phase_amplitude_convention_unknown",
                "source_fig4_fig5_may_share_data",
                "source_friction_parameter_units_ambiguous",
                "source_holdout_model_only_not_author_split",
                "source_no_load_constant_speed_assumed",
                "source_speed_frame_unknown",
                "source_visible_range_not_full_measurement",
            )
        )
        and r["old_fig5_tail_fit_domain_min"] == 0.5
        and r["prior_fig5_direct_display_missing_speed_rad_s"] == 0.3,
        "Wang Fig4 exact scope differs",
    )
    source = r["source_display"]
    require(
        [x["speed_rad_s"] for x in source] == [0.1, 0.3, 0.5, 1.0], "Wang Fig4 speed roster differs"
    )
    for x in source:
        require(
            x["source_x_window_columns"] == [150, 849]
            and [q["color_distance"] for q in x["color_thresholds"]] == [20.0, 40.0]
            and all(q["supported_columns"] == 700 for q in x["color_thresholds"])
            and all(_interval(x[k]) and x[k][0] > 0 for k in BOUNDS),
            "Wang Fig4 source color/axis support differs",
        )
    reviews = r["reviews"]
    require(
        [(x["law"], x["current_bound_kind"]) for x in reviews]
        == [(law, k) for law in LAWS for k in BOUNDS],
        "Wang Fig4 review roster differs",
    )
    expected = [
        [False, False, False],
        [True, True, False],
        [False, True, False],
        [True, True, True],
        [None, True, False],
        [None, True, True],
    ]
    probes = 0
    for x, want in zip(reviews, expected, strict=True):
        require(
            x["training_speed_rad_s"] == 0.1
            and _interval(x["conditional_Kt_numeric_interval"])
            and [a["speed_rad_s"] for a in x["rows"]] == [0.1, 0.3, 0.5, 1.0]
            and [a.get("current_interval_overlap") for a in x["rows"][1:]] == want,
            "Wang Fig4 training or held comparison differs",
        )
        a = x["rows"][0]
        require(
            a["status"] == "training"
            and a["source_current_ratio"] == [1.0, 1.0]
            and a["model_torque_ratio"] == [1.0, 1.0]
            and a["torque_residual_numeric"] == [0.0, 0.0]
            and a["native_torque_port_probes"] == 4,
            "Wang Fig4 training correlation differs",
        )
        for a in x["rows"]:
            if a["status"] == "prior_source_display_value_unavailable":
                require(
                    x["law"] == LAWS[2] and a["speed_rad_s"] == 0.3 and len(a) == 2,
                    "Wang prior display missing condition differs",
                )
                continue
            require(
                all(
                    _interval(a[k])
                    for k in (
                        "torque_interval_numeric",
                        "source_current_A",
                        "predicted_current_A",
                        "source_current_ratio",
                        "model_torque_ratio",
                        "torque_residual_numeric",
                    )
                )
                and a["native_torque_identity_max"] == 0.0
                and (
                    a["native_torque_port_probes"] == 4
                    if a["status"] == "training"
                    else a["status"] == "conditional_holdout"
                    and a["native_torque_port_probes"] == 8
                ),
                "Wang Fig4 native torque identity differs",
            )
            probes += a["native_torque_port_probes"]
    literal = reviews[1]["rows"][-1]
    require(
        probes == 152
        and literal["model_torque_ratio"][0] > 1.439
        and literal["source_current_ratio"][1] < 1.292
        and literal["torque_residual_numeric"][1] < 0,
        "Wang exact mismatch witness differs",
    )


def load_wang_ssfm_current_projection(result_path, result_sha, pdf_path, prior_path, catalog_row):
    require(
        type(catalog_row) is dict and document_hash(catalog_row) == ROW_SHA,
        "canonical Wang Fig4 catalog row differs",
    )
    manifest = load_manifest()
    raw_rows = [x for x in manifest["entries"] if x["doi"] == DOI]
    require(
        document_hash(manifest) == MANIFEST_SHA
        and len(raw_rows) == 1
        and document_hash(raw_rows[0]) == RAW_ROW_SHA,
        "Wang reviewed manifest differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Wang Fig4 result digest required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 31275 and _digest(raw) == RESULT_SHA, "Wang Fig4 aggregate bytes differ")
    r = json.loads(raw)
    require(
        type(r) is dict
        and (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "Wang Fig4 aggregate not canonical",
    )
    _validate(r)
    # Existing prior pane loader verifies old source bytes, precise result and
    # previous model; it does not extract an image or execute a benchmark.
    load_wang_ssfm_projection(prior_path, OLD_SHA, pdf_path, catalog_row)
    for name, pin in PINS.items():
        require(_digest(_file(ROOT, name).read_bytes()) == pin, "Wang Fig4 runtime code differs")
    return r


def pair(x):
    return f"{x[0]:.6g}…{x[1]:.6g}"


def render_local_wang_ssfm_current(r):
    parts = [
        '<div class="panel" data-local-evidence="wang-ssfm-current-derived">',
        "<h4>Wang 2026 · Fig.4/Eq.5 匀速源电流与摩擦模型一致性</h4>",
        "<p>CC BY-ND 原文源图仅本地核验；本页只显示派生数值，不含源图、重绘曲线、原始波形或数据。"
        "四个速度各700个共同可见列（两种颜色阈值）；等横坐标重心敏感性区间不是原采样均值，"
        "宽可见墨迹区间不是全实测范围。原文无载恒速 Eq.5 F=Kt·I，Kt、电流幅值与速度坐标未知；"
        "Table 1 的速度/摩擦单位有歧义，仅采用明确条件解释。</p>",
        f"<p>原文 <code>{PDF_SHA}</code><br>原图RGB摘要 <code>{FIG_SHA}</code><br>"
        f"既有Fig.5汇总 <code>{OLD_SHA}</code><br>运行器 <code>{CODE_SHA}</code><br>"
        f"审核结果 <code>{RESULT_SHA}</code></p>",
        "<table><thead><tr><th>速度 rad/s</th><th>源可见重心区间 A</th>"
        "<th>源宽可见墨迹区间 A</th></tr></thead><tbody>",
    ]
    for x in r["source_display"]:
        parts.append(
            f"<tr><td>{x['speed_rad_s']:g}</td><td>{pair(x['centroid_bound_A'])}</td>"
            f"<td>{pair(x['visible_ink_bound_A'])}</td></tr>"
        )
    parts += [
        "</tbody></table><p>仅以0.1 rad/s校准条件Kt区间（训练点比值1、残余0为定义）；"
        "其余速度不重新拟合。Fig.4与Fig.5可能共享数据，不是独立实验或作者训练/测试划分。"
        "既有Fig.5红线尾段拟合域≥0.5，以0.1/0.3数值外推作为不同假设；"
        "直接源红线区间仅0.1/0.5/1可用，0.3未知，不补值。</p>",
        "<p>字面Table1条件 F(1)/F(.1)=1.4391015；源宽可见 I(1)/I(.1)=[1.00728,1.29145]，"
        "不相容。净力矩残余仅在共同SI解释条件下为N·m，不是实测。"
        "不同数值解释仍不能辨识作者实际参数，不判定作者错误。</p>",
        "<table><thead><tr><th>模型假设</th><th>电流区间</th><th>仅.1校准Kt</th>"
        "<th>速度 rad/s</th><th>源电流比</th><th>模型力矩比</th><th>条件残余</th>"
        "<th>区间相容</th></tr></thead><tbody>",
    ]
    labels = ("字面表1角速度", "既有尾段线性外推", "既有直接红线区间")
    for review in r["reviews"]:
        law = labels[LAWS.index(review["law"])]
        bound = "重心" if review["current_bound_kind"] == BOUNDS[0] else "宽墨迹"
        for x in review["rows"]:
            content = "<td>未知</td><td>未知</td><td>未知</td><td>未判定</td>"
            if x["status"] != "prior_source_display_value_unavailable":
                mark = (
                    "训练"
                    if x["status"] == "training"
                    else ("相容" if x["current_interval_overlap"] else "不相容")
                )
                content = (
                    f"<td>{pair(x['source_current_ratio'])}</td>"
                    f"<td>{pair(x['model_torque_ratio'])}</td>"
                    f"<td>{pair(x['torque_residual_numeric'])}</td><td>{mark}</td>"
                )
            parts.append(
                f"<tr><td>{law}</td><td>{bound}</td>"
                f"<td>{pair(review['conditional_Kt_numeric_interval'])}</td>"
                f"<td>{x['speed_rad_s']:g}</td>{content}</tr>"
            )
    parts += [
        "</tbody></table><p>Eq.2/3/5编译器与独立标量最大差0；152次理想机械力矩端口角点检查，"
        "无积分步（非动态原生仿真）。假设归一化惯量仅用于端口单位回算，实际惯量、加速度、"
        "完整控制器、电气轨迹与步态未知，未进行作者硬件或完整论文验收。"
        "本页加载已审核汇总及精确源/代码身份，不执行模型或解析源图。</p></div>"
    ]
    return "".join(parts)
