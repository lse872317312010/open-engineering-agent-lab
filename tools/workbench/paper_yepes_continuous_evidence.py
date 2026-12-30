"""Read-only exact selected Yepes continuous-angle numerical bounds."""

import json
import math
from pathlib import Path

from benchmarks import frontier_yepes_continuous as c
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = "10.1109/tie.2026.3688838"
ROW_SHA = "38c44616a19204a7f15fe9e54dcffa661b0f650c5af4334e42ea4b815362fef7"
ENTRY = "benchmarks/frontier_yepes_lut.py"
RUNNER = "benchmarks/frontier_yepes_continuous.py"
RESULT_SHA = "ee42d2f48c0ab714ac888a7a0f5ba401c53eb77906b9cb3d71bf0987333bc8f2"
CODE_SHA = "11f2fe711efdb2b9ba79eb958bd1ba022fa82987e6a4ff457339b7bd9348f293"
ROOT = Path(c.__file__).resolve().parents[1]


def load_yepes_continuous_projection(result_path, result_sha, source_root, catalog_row):
    require(result_sha == RESULT_SHA, "reviewed Yepes continuous result SHA required")
    require(
        type(catalog_row) is dict and document_hash(catalog_row) == ROW_SHA,
        "canonical Yepes continuous row differs",
    )
    require(
        _digest(_file(ROOT, ENTRY).read_bytes()) == c.BASE_SHA,
        "reviewed Yepes decoder identity differs",
    )
    require(
        _digest(_file(ROOT, RUNNER).read_bytes()) == CODE_SHA,
        "reviewed Yepes continuous runner identity differs",
    )
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Yepes continuous aggregate identity differs")
    report = json.loads(raw)
    require(
        (json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Yepes continuous result",
    )
    mod = c.verified_base()
    require(
        report["doi"] == mod.DOI
        and report["dataset_doi"] == mod.DATASET
        and report["commit"] == mod.COMMIT
        and report["license"] == "CC BY 4.0"
        and report["original_file_sha256"] == {k: v[1] for k, v in mod.PINS.items()}
        and report["code_sha256"] == CODE_SHA
        and report["prior_decoder_sha256"] == c.BASE_SHA
        and report["prior_result_sha256"] == c.PRIOR_SHA
        and report["native_source_commit"] == c.BASE_COMMIT,
        "Yepes continuous report provenance differs",
    )
    source_root = Path(source_root).absolute()
    require(
        source_root.is_dir() and source_root.resolve() == source_root,
        "linked or missing Yepes continuous source root",
    )
    mod.source_bytes(source_root)
    require(
        report["valid_nodes"] == 217313
        and report["invalid_zero_padding"] == 88441
        and report["valid_zero_rows"] == 332
        and report["pool_nodes"] == 512
        and report["selected_nodes"] == 257
        and len(report["rows"]) == 257
        and report["fp_margin_A"] == c.FP_MARGIN
        and report["root_candidate_outside_count"] == 0,
        "Yepes continuous domain/count differs",
    )
    counts = {}
    for lim in c.LIMITS:
        key = str(lim)
        counts[key] = {name: 0 for name in ("above", "at_or_below", "undecided")}
        for row in report["rows"]:
            lo, hi = row["lower_A"], row["upper_A"]
            require(
                all(
                    type(x) in (int, float) and math.isfinite(x)
                    for x in (
                        lo,
                        hi,
                        row["root_candidate_A"],
                        row["torque_Nm"],
                        row["frequency_Hz"],
                    )
                )
                and 0 <= lo <= hi
                and lo - 1e-8 <= row["root_candidate_A"] <= hi + 1e-8
                and row["root_candidate_inside_enclosure"] is True
                and -19.4 <= row["torque_Nm"] <= 19.4
                and 68.8 <= row["frequency_Hz"] <= 147.301,
                "invalid Yepes continuous numerical row",
            )
            label = c.classify(lo, hi, lim)
            require(label == row["classification"][key], "Yepes continuous class differs")
            counts[key][label] += 1
    require(
        counts == report["classification"]
        and len({(r["torque_Nm"], r["frequency_Hz"]) for r in report["rows"]}) == 257
        and max(report["rows"], key=lambda r: r["lower_A"]) == report["highest_lower"]
        and max(r["upper_A"] - r["lower_A"] for r in report["rows"]) == report["max_bound_width_A"],
        "Yepes continuous summary differs",
    )
    peak = report["highest_lower"]
    return dict(
        counts=counts,
        valid=report["valid_nodes"],
        padding=report["invalid_zero_padding"],
        zero=report["valid_zero_rows"],
        selected=report["selected_nodes"],
        pool=report["pool_nodes"],
        width=report["max_bound_width_A"],
        outside=report["root_candidate_outside_count"],
        peak={
            k: peak[k]
            for k in ("torque_Nm", "frequency_Hz", "lower_A", "upper_A", "root_candidate_A")
        },
        result_sha=RESULT_SHA,
        runner_sha=CODE_SHA,
        decoder_sha=c.BASE_SHA,
    )


def render_local_yepes_continuous(p):
    peak = p["peak"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Yepes 连续全角度电流包络</h4>",
        "<p>五个作者 CC BY 4.0 文件身份与已审核数值聚合均核对。"
        "奇次谐波使相位平移不改变连续绝对峰值；"
        "驻点数值根不保证完备，独立半周期采样下界与二阶导数插值余项给上界。"
        "精确算术不等式加显式浮点裕量 2e-10 A，非定向舍入形式证书。</p>",
        f"<p>有效 {p['valid']} 节点，域外零填充 {p['padding']}，有效零值 {p['zero']}；"
        f"候选池 {p['pool']}，固定选中 {p['selected']}，非代表性子集，不外推全 LUT。</p>",
        "<table><thead><tr><th>上限 A</th><th>超限</th><th>未超限</th>"
        "<th>未判定</th></tr></thead><tbody>",
    ]
    for key, count in p["counts"].items():
        parts.append(
            f"<tr><td>{_h(key)}</td><td>{count['above']}</td><td>{count['at_or_below']}</td>"
            f"<td>{count['undecided']}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table>",
            f"<p>选中最大下界：{peak['torque_Nm']:.7g} N·m / {peak['frequency_Hz']:.7g} Hz；"
            f"包络 [{peak['lower_A']:.9f}, {peak['upper_A']:.9f}] A，"
            f"驻点候选 {peak['root_candidate_A']:.9f} A；最大包络宽 {p['width']:.7g} A；"
            f"驻点候选越出包络 {p['outside']}。4.341 A 为旧诊断阈值，不是作者容差。</p>",
            "<p>静态电流模型。无原 IEEE PDF、作者优化器容差、反电势、线电压、插值、"
            "完整六相闭环或原始硬件证据。保留精确阈值等号未判定反例，不宣称作者错误。</p><dl>",
        ]
    )
    for label, key in (
        ("可信聚合", "result_sha"),
        ("审核运行器", "runner_sha"),
        ("旧源解码器", "decoder_sha"),
    ):
        parts.append(f"<dt>{label}</dt><dd><code>{_h(p[key])}</code></dd>")
    parts.append("</dl></div>")
    return "".join(parts)
