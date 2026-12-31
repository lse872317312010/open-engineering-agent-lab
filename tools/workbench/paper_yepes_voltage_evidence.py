"""Private, source-locked Yepes selected continuous voltage aggregate."""

import json
import math
from pathlib import Path

from benchmarks import frontier_yepes_lut as base
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = "10.1109/tie.2026.3688838"
ROW_SHA = "38c44616a19204a7f15fe9e54dcffa661b0f650c5af4334e42ea4b815362fef7"
MANIFEST_SHA = "8d5ae2a9638810f1cf7adf9e45fe0c6601b1dd8bacd4cbda40adb1c74dc5eeb9"
RESULT_SHA = "43d44c4d3a8d470f2e1305c6c42c80ed5dd40db78b6578871b3dac1e05c77eb9"
CODE_SHA = "0ee57d7f5fe723a8a06a0601cc1de2418739aa25740c241d1b797540a45e06ee"
PRIOR_SHA = "7f0a41cc0602e37a8083c4a43ca41e14bf69a715b7b925bd94fdb7d81f04866d"
ROOT = Path(__file__).resolve().parents[2]
ENTRY = "benchmarks/yepes_continuous_voltage.py"
PINS = {
    "benchmarks/frontier_yepes_lut.py": "7824b83054ad5de0694bf0e8758ac6488c2894ba828d1f5509de1803ad701327",  # noqa: E501
    "benchmarks/qu_source_feedforward.py": "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f",  # noqa: E501
}
NAMES = ("opposite_positive", "opposite_absolute", "all_line_absolute")


def validate(r):
    require(
        r["doi"] == base.DOI
        and r["dataset_doi"] == base.DATASET
        and r["commit"] == base.COMMIT
        and r["source_license"] == "CC BY 4.0"
        and r["original_file_sha256"] == {k: v[1] for k, v in base.PINS.items()}
        and r["code_sha256"] == CODE_SHA
        and r["dependency_sha256"] == PINS
        and r["prior_aggregate_sha256"] == PRIOR_SHA
        and r["original_pdf_sha256"] is None
        and r["no_source_script_execution"] is True
        and r["closed_loop_admission"] is False
        and r["original_publication_acceptance"] is False
        and r["independent_hardware_acceptance"] is False,
        "Yepes voltage scope or provenance differs",
    )
    require(
        r["source_valid_nodes"] == 217313
        and r["boundary_nodes"] == 1166
        and r["pool_nodes"] == 256
        and r["selected_nodes"] == 183
        and len(r["rows"]) == 183
        and r["shifted_intervals"] == 750
        and r["seam_emf_values"] == [0.0, 0.0]
        and r["reference_grid"] == 3600
        and r["margin_V"] == 1e-7
        and r["voltage_ceiling_V"] == 290.0,
        "Yepes voltage selected domain or knot scope differs",
    )
    rows = r["rows"]
    require(
        len({(x["torque_Nm"], x["frequency_Hz"]) for x in rows}) == 183
        and all(
            x["subdivisions_per_knot_interval"] == 32
            and x["independent_voltage_max_error_V"] < 2e-13
            for x in rows
        ),
        "Yepes voltage selected reference differs",
    )
    for name in NAMES:
        for lim in (290.0, 290.001):
            counts = {"above": 0, "at_or_below": 0, "undecided": 0}
            for x in rows:
                m = x["metrics"][name]
                lo, hi = m["lower_V"], m["upper_V"]
                require(
                    0 <= lo <= hi
                    and math.isfinite(hi)
                    and hi - lo < 0.000102
                    and m["source_50_V"] <= hi + 1e-7
                    and m["independent_3600_V"] <= hi + 1e-7,
                    "invalid voltage bounds",
                )
                label = "above" if lo > lim else ("at_or_below" if hi <= lim else "undecided")
                require(m["classification"][str(lim)] == label, "voltage class differs")
                counts[label] += 1
            require(
                counts
                == r["counts"][name][str(lim)]
                == {"above": 94, "at_or_below": 89, "undecided": 0},
                "voltage summary differs",
            )
        missing = sum(
            x["metrics"][name]["source_50_V"] <= 290.0
            and x["metrics"][name]["classification"]["290.0"] == "above"
            for x in rows
        )
        require(
            missing
            == r["counts"][name]["50_below_continuous_above_290"]
            == (2 if name == "all_line_absolute" else 46),
            "source missed-count differs",
        )
    require(
        sum(
            x["metrics"]["all_line_absolute"]["lower_V"]
            > x["metrics"]["opposite_absolute"]["upper_V"]
            for x in rows
        )
        == 75,
        "voltage pair gap inventory differs",
    )


def load_yepes_voltage_projection(result_path, result_sha, source_root, prior_path, row, manifest):
    require(
        type(row) is dict
        and document_hash(row) == ROW_SHA
        and type(manifest) is dict
        and document_hash(manifest) == MANIFEST_SHA,
        "canonical Yepes voltage catalog or raw manifest differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Yepes voltage aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 266492 and _digest(raw) == RESULT_SHA, "Yepes voltage result differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Yepes voltage aggregate",
    )
    validate(r)
    p = Path(prior_path).absolute()
    prior = _file(p.parent, p.name).read_bytes()
    require(len(prior) == 7324 and _digest(prior) == PRIOR_SHA, "Yepes prior aggregate differs")
    for name, digest in (PINS | {ENTRY: CODE_SHA}).items():
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Yepes voltage code differs")
    require(
        Path(base.__file__).resolve() == ROOT / "benchmarks/frontier_yepes_lut.py",
        "Yepes source decoder import differs",
    )
    source = Path(source_root).absolute()
    require(
        source.is_dir() and source.resolve() == source, "linked or missing exact source directory"
    )
    base.source_bytes(source)  # hash only; neither SciPy nor author scripts nor experiments
    return r


def table(headers, rows):
    out = ["<table><thead><tr>"]
    out.extend(f"<th>{_h(x)}</th>" for x in headers)
    out.append("</tr></thead><tbody>")
    for row in rows:
        out.append("<tr>")
        out.extend(f"<td>{_h(f'{v:.8g}' if type(v) in (int, float) else v)}</td>" for v in row)
        out.append("</tr>")
    return "".join(out) + "</tbody></table>"


def render_local_yepes_voltage(r):
    rows = r["rows"]
    peak = max(rows, key=lambda x: x["metrics"]["all_line_absolute"]["lower_V"])
    delta = max(
        rows,
        key=lambda x: (
            x["metrics"]["all_line_absolute"]["lower_V"]
            - x["metrics"]["opposite_absolute"]["upper_V"]
        ),
    )
    width = max(m["upper_V"] - m["lower_V"] for x in rows for m in x["metrics"].values())
    gap = (
        delta["metrics"]["all_line_absolute"]["lower_V"]
        - delta["metrics"]["opposite_absolute"]["upper_V"]
    )
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="yepes-voltage">',
        "<h4>Yepes H9 六相：连续角度线电压约束（精选源数据）</h4>",
        f"<p>作者数据 DOI <code>{_h(r['dataset_doi'])}</code>，CC BY 4.0；"
        f"结果 <code>{RESULT_SHA}</code>，运行器 <code>{CODE_SHA}</code>；"
        f"既有离散约束摘要 <code>{PRIOR_SHA}</code>。五份原始作者文件身份已核验。"
        "未取得 IEEE 原文 PDF，未执行作者 MATLAB/Simulink 代码，不输出原始数据。</p>",
        "<p>原作者脚本 topology0 可指单中性点星形或双隔离变换器开绕组，"
        "原约束为 50 角点采样正向相1−相4电压 290 V；全15线对绝对电压则为"
        "常规共母线且可调共模条件下的必要电压跨度诊断，并非所有拓扑等价。"
        "基于 R=1.4Ω、H9、5极对与作者 VSD 电感；归一化反电势须乘机械角速度"
        "（电角速度÷5），非电角速度直接乘。并无实际PWM/母线/硬件验证。</p>",
        "<p>217,313 源有效节点、1,166 边界节点；固定 256 边界候选池，"
        "128边界均布、各32接近两类290V离散阈值，另纳入6个既有最不利坐标"
        "（可非边界）与一个有效零节点；去重183个，仅这些节点。"
        "原反电势首尾均0，750移位折点区间、不改接缝。每区间32细分，"
        "谐波二阶导数上界 M₂Δθ²/8 加 1e−7 V 数值裕量；"
        "非定向舍入浮点认证，非动态六相控制器。</p>",
        f"<p>最大区间宽 {width:.7g} V；独立 VSD 电感矩阵+相电流导数+手工线性反电势"
        f"3600点参考最大差 {max(x['independent_voltage_max_error_V'] for x in rows):.3e} V。"
        "独立网格峰值仅下界见证，不是第二上界。</p>",
        table(
            ["电压指标", "290V 上/下等/未定", "290.001V 上/下等/未定", "50角点漏超290V"],
            [
                (name, "94/89/0", "94/89/0", r["counts"][name]["50_below_continuous_above_290"])
                for name in NAMES
            ],
        ),
        f"<p>最高选中坐标 {peak['torque_Nm']:.6g} N·m / "
        f"{peak['frequency_Hz']:.6g} Hz；显示相同坐标的三类电压，非全图最大值证明。</p>",
        table(
            ["电压指标", "50角点/V", "独立3600点/V", "连续下界/V", "连续上界/V"],
            [
                (
                    name,
                    peak["metrics"][name]["source_50_V"],
                    peak["metrics"][name]["independent_3600_V"],
                    peak["metrics"][name]["lower_V"],
                    peak["metrics"][name]["upper_V"],
                )
                for name in NAMES
            ],
        ),
        f"<p>75个选中节点全线对下界高于绝对对相上界；最大保守差 {gap:.7g} V"
        f" 在 {delta['torque_Nm']:.6g} N·m / {delta['frequency_Hz']:.6g} Hz。"
        "46个对相采样漏超与2个全线对采样漏超保留；两阈值以上数量相同并非电压峰值相同。"
        "限定静态数学结果，未推断作者错误或原文整体/硬件验收。本次只核验既有聚合、"
        "源与代码，不重跑实验。</p></section>",
    ]
    return "".join(parts)
