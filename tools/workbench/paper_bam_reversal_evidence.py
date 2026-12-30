# ruff: noqa: E501
"""Operator-local BAM measured reversal aggregate without decoder or simulation."""

import json
from pathlib import Path

from benchmarks import frontier_bam_erob as source
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/icra55743.2025.11128640"
MANIFEST_SHA = "ee6680d477eb5675c64da687fd9fcfd04ed594d7b101d4e3f06a3ba1f9609b5d"
CATALOG_SHA = "4ba5b42cbd628d694e722c8087a9e36c8701ec4c359f7e4c1655094014b8f71e"
RESULT_SHA = "8ae69d77f7c40dbf242efa46b2a5e47c5cb7e0f76a2081808774e63044669ce2"
RESULT_SIZE = 70473
RUNNER_SHA = "3750d8d7a212f399e8ea5a9c76c02bea6866f01f549c932e6ebd73f916c0f9d5"
PINS = {
    "benchmarks/frontier_bam_erob.py": "5b6bab83f225c92962903c2b8fab3b25b0c51c4ba3c541e98e0337700866f567",
    "benchmarks/bam_erob_momentum_holdout.py": "5065da7606727bdb8e5930afe95a21250eb84b896a1b94948f59581763bbfc22",
    "src/oeal/algorithm_model.py": "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
ASSETS = {
    "manuscript.pdf": "2f40bd7cf580d13b9e76b940d0133cd5632dc17287cddc22f47ae1e22b1de0ff",
    "erob80_100.tgz": "c5be5559f16a92a47909b0f00ce36eccb7be50c4ae3bf639a7bfd6e7ebf4264b",
    "m1.json": "b4f9fa861523f24ae8d39b188351c5981504067225c65995fa03f3db1c28ebcc",
    "m6.json": "53e9e2c727e7f1b4979b6359a8254e782217a7d11fadfcb47cbb2261f8b4e240",
}
BRANCHES = (
    ("M1_measured", "M1 反馈电流", 61, 27),
    ("M6_measured", "M6 反馈电流", 65, 33),
    ("M6_wrong_demand", "M6 错误需求量端口", 65, 35),
    ("M6_literal_quadratic", "M6 字面二次项无符号门", 65, 34),
    ("M6_zero_friction", "M6 零摩擦", 60, 11),
)


def load_bam_reversal_projection(result_path, result_sha, source_root, manifest_row, catalog_row):
    require(
        isinstance(manifest_row, dict)
        and manifest_row.get("doi") == DOI
        and document_hash(manifest_row) == MANIFEST_SHA
        and isinstance(catalog_row, dict)
        and catalog_row.get("doi") == DOI
        and document_hash(catalog_row) == CATALOG_SHA,
        "BAM reversal canonical manifest/catalog differs",
    )
    require(result_sha == RESULT_SHA, "reviewed BAM reversal result required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(
        len(raw) == RESULT_SIZE and _digest(raw) == RESULT_SHA,
        "BAM reversal aggregate identity differs",
    )
    for name, digest in (("benchmarks/bam_erob_reversal_local.py", RUNNER_SHA), *PINS.items()):
        require(
            _digest(_file(ROOT, name).read_bytes()) == digest, "BAM reversal reviewed code differs"
        )
    require(
        all(source.PINS.get(name, [None, None])[1] == digest for name, digest in ASSETS.items()),
        "BAM reversal source pin differs",
    )
    src = Path(source_root).absolute()
    require(src.is_dir() and src.resolve() == src, "exact unlinked BAM source root required")
    # Reuse exact source-byte preflight only. No tar decode, parameter fit or model execution.
    source.source_bytes(src)
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["schema"] == "oeal-bam-reversal-local-reset/1"
        and r["doi"] == source.DOI
        and r["author_commit"] == source.COMMIT
        and r["manuscript_sha256"] == ASSETS["manuscript.pdf"]
        and r["measured_archive_sha256"] == ASSETS["erob80_100.tgz"]
        and r["author_M1_sha256"] == ASSETS["m1.json"]
        and r["author_M6_sha256"] == ASSETS["m6.json"]
        and r["code_sha256"] == RUNNER_SHA
        and r["core_sha256"] == PINS
        and r["source_kind"] == "author arXiv v1 manuscript, not VOR"
        and r["author_original_fit_membership_known"] is False
        and r["actual_torque_measured"] is False
        and r["scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "BAM reversal reviewed source or scientific scope differs",
    )
    require(
        r["source_logs"] == 60
        and r["source_samples"] == 360060
        and r["source_period_s"] == 0.001
        and r["source_split_logs"] == {"train": 39, "mass_only": 6, "gain_only": 13, "both": 2}
        and r["all_log_inventory"]["accepted"] == 180
        and r["all_log_inventory"]["disabled"] == 19
        and r["all_log_event_logs"] == 25
        and r["heldout_event_logs"] == 8
        and r["heldout_inventory"]
        == {"accepted": 66, "disabled": 5, "long_between_runs": 19, "same_sign_stable_neighbor": 32}
        and r["matched_control_windows"] == 49
        and r["unmatched_event_windows"] == 17
        and r["event_selection_sha256"]
        == "f0eb9ff5571e52df827b0dc81d5d5191b594648462afa1eb9c78ae54227c08c3"
        and r["control_selection_sha256"]
        == "1c15324aca9e1794eb4f5af1e77ffa3bda500160c2c4e024467107d8eef6e0d8",
        "BAM reversal frozen support differs",
    )
    for label, _, hits, timely in BRANCHES:
        e = r["results"][label]["reversal"]
        c = r["results"][label]["matched_control"]
        require(
            e["attempted"] == e["completed"] == 66
            and e["predicted_opposite_stable_event"] == hits
            and e["missing_opposite_stable_event"] == 66 - hits
            and e["timely_within_10ms"] == timely
            and e["delay_comparable"] == hits
            and c["attempted"] == c["completed"] == 49
            and c["false_opposite_stable_event"] == 0
            and e["stats"]["ticks"] == 8872
            and c["stats"]["ticks"] == 6291
            and e["stats"]["compiler_probes"] == 1195
            and c["stats"]["compiler_probes"] == 849
            and max(e["max_independent_errors"].values()) < 1e-9
            and max(c["max_independent_errors"].values()) < 1e-9,
            "BAM reversal measured/negative replay evidence differs",
        )
    pair = r["paired_common_support_comparisons"]
    require(
        pair["M1_measured_vs_M6_measured"]["reversal"]["common_hits"] == 60
        and pair["M1_measured_vs_M6_measured"]["reversal"]["only_a_hit"] == 1
        and pair["M1_measured_vs_M6_measured"]["reversal"]["only_b_hit"] == 5
        and pair["M6_measured_vs_M6_wrong_demand"]["reversal"]["common_hits"] == 65,
        "BAM reversal paired support differs",
    )
    return {"results": r["results"], "paired": pair, "result_sha": RESULT_SHA}


def render_local_bam_reversal(p):
    parts = [
        '<section class="paper-local-evidence" data-local-evidence="selected-artifact-binding">'
        "<h4>BAM eRob 实测换向事件局部重置与配对对照（操作者本地）</h4>",
        "<p>源作者 arXiv v1 稿（非会议 VOR）；60条、每条6001个作者已插值记录，"
        "名义1ms。数据集独立再分发许可未确认，仅操作者本地研究。历史 39/21 整段划分保留，"
        "不重新拟合作者 M1/M6 参数。所有60条仅统计180个换向（25条日志）、19个使能排除；"
        "实际研究仅留出8条有事件的日志：66个换向、5个使能排除，19个长间隔、32个同方向候选。"
        "66个事件中仅质量组1、仅增益组63、两者2，非均衡样本。</p>",
        "<p>稳定方向为 |v|≥0.1rad/s 持续≥10个采样；相邻反向稳定段间隔≤100个采样；"
        "旧段结束前50点至新段开始后50点（含端点），全使能且互不重叠。"
        "49个配对非换向对照：同日志、同窗口长度及旧方向、全使能、与所有事件及其他对照不相交；"
        "初速差≤max(0.1rad/s,20%事件初速)。17个事件未匹配，不放宽条件。</p>",
        "<p>仅窗口起点重置为实测 q/v，之后逐拍回放作者已插值的反馈电流，按名义 k 样本 ZOH。"
        "这使用后续已记录电流，属于回顾性输入回放，不是未来部署预测。"
        "模型源代码默认48V、2Ω、q_offset=0和新速度位置递推（不是硬件实测值）；±100rad/s源速度限幅在此用作拒绝边界，实际无触达。实际母线、R、采集时序和真实转矩未知。源 control=status.current 是反馈电流、torque_demand 是独立需求量端口，不可互换。</p>",
        "<table><thead><tr><th>分支</th><th>反向事件/66</th><th>遗漏</th><th>±10ms/66</th>"
        "<th>有命中延时MAE ms</th><th>局部角度MAE rad</th><th>局部速度MAE rad/s</th>"
        "<th>对照假事件/49</th></tr></thead><tbody>",
    ]
    for key, label, _, _ in BRANCHES:
        e = p["results"][key]["reversal"]
        c = p["results"][key]["matched_control"]
        parts.append(
            f"<tr><td>{label}</td><td>{e['predicted_opposite_stable_event']}/66</td>"
            f"<td>{e['missing_opposite_stable_event']}</td><td>{e['timely_within_10ms']}/66</td>"
            f"<td>{e['delay_MAE_ms']:.3f}</td><td>{e['equal_window_angle_MAE_rad']:.6f}</td>"
            f"<td>{e['equal_window_speed_MAE_rad_s']:.6f}</td>"
            f"<td>{c['false_opposite_stable_event']}/49</td></tr>"
        )
    parts.append(
        "</tbody></table><p>事件时刻为反向稳定段首点，名义1ms；±10ms 仅本研究工程判据。"
        "局部角度/速度MAE按窗口等权，排除零误差初始化点；命中延时只统计各自命中，"
        "不能直接以不同命中集合比较。五个M1与一个M6实测电流分支遗漏均于末端未达到稳定方向，"
        "不是确定的错误旧方向。</p>"
        "<table><thead><tr><th>同一共同命中子集</th><th>共同命中/66</th>"
        "<th>仅A/仅B命中</th><th>A延时MAE ms</th><th>B延时MAE ms</th>"
        "<th>B速度MAE较低/66</th></tr></thead><tbody>"
    )
    for a, b, label in (
        ("M1_measured", "M6_measured", "M1 / M6"),
        ("M6_measured", "M6_wrong_demand", "M6 / 错需求端口"),
        ("M6_measured", "M6_literal_quadratic", "M6 / 字面二次项"),
        ("M6_measured", "M6_zero_friction", "M6 / 零摩擦"),
    ):
        row = p["paired"][f"{a}_vs_{b}"]["reversal"]
        parts.append(
            f"<tr><td>{label}</td><td>{row['common_hits']}/66</td>"
            f"<td>{row['only_a_hit']}/{row['only_b_hit']}</td>"
            f"<td>{row['a_common_hit_delay_MAE_ms']:.3f}</td>"
            f"<td>{row['b_common_hit_delay_MAE_ms']:.3f}</td>"
            f"<td>{row['speed_MAE_rad_s']['b_lower']}/66</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p><strong>负证据保留：</strong>M1/M6共同60次命中，延时MAE15.017→13.800ms；"
            "错误需求量当电流在65共同命中上反而14.677→14.277ms，66窗口中50个速度MAE更低，"
            "不能证明端口正确。字面二次项略改善速度/角度但共同延时恶化，零摩擦显著变差。"
            "各分支49个匹配对照无假反向事件（0/49），未匹配17个事件，不能推广为整体特异性证明。</p>",
            "<p>五个分支合计75815原生离散步、10220编译探针，独立 M6 换向摩擦预算/停止转矩误差约7.11e−15Nm、"
            "速度误差4.44e−16rad/s、位置误差2.22e−16rad；编译位置/速度/加速度差0。"
            "离散自由速度约束与瞬时摩擦功不是连续被动性证明。作者原始拟合集、实际转矩/母线/R/采集时序未知，"
            "无重新优化、无作者论文整体验收或独立硬件验收。</p>",
            f"<p>已审查聚合 SHA-256 <code>{p['result_sha']}</code>；只核验私有来源、参数、代码及结果字节，"
            "不在渲染时解码记录或执行模型，不显示事件原始时序、坐标、参数原件、波形或来源路径。</p></section>",
        ]
    )
    return "".join(parts)
