# ruff: noqa: E501
"""Operator-local exact author noise-family aggregate; byte preflight only."""

import json
from pathlib import Path

from benchmarks import giovannitti_noisy_families as witness
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1007/s10845-022-01934-z"
MANIFEST_SHA = "1c2bf88e52c7bd02c880147db5309a22ccd40285f3bd20f5a3be5fc39b61db5d"
CATALOG_SHA = "ab787f71f61e65d912b3f4859d3e9e83044f82e3454816b9d7726aab7ca4c2ce"
RESULT_SHA = "c3bff95cf406104394f640f5524a66a8b1292329abc8a7fed27704c275aad1d0"
RESULT_SIZE = 78091
RUNNER_SHA = "e56252ee296fd72ed18f019a23a91e58c729bf8f213a1ef47f19cafd9625bc90"
COMMIT = "7c81edefe3e61479d234d5080d4627dbbf584733"
TREE = "d185272c73251ddc6b944ca0fa37ef9218d3bdb6"
MODEL_SHA = "8162aebcd243fa502019f89bbf91fcaf8963a6655e26c17253bb82d4a5b63537"
TRANS_SHA = "6a2e799783ebde0df27a6303c62897030caa2293eee1b78d39cf34ce8a68ed9c"
PINS = {
    "benchmarks/frontier_giovannitti_backlash.py": "a1de4ea94905bd62f18ee3e780c0f9b740f6ae332bad37785559f345de71e360",
    "src/oeal/algorithm_model.py": "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/ir.py": "cd48428285886634162285207235cc74f1ee97beb807a164664359f28302f54b",
}
WEIGHTS = (
    ("all_files_RMSE", "15文件等权"),
    ("exact_dedup_RMSE", "14去重残差等权"),
    ("equal_noise_family_RMSE", "13比例族等权"),
    ("low_files_RMSE", "低噪声5文件"),
    ("high_files_RMSE", "高噪声10文件"),
)


def source_preflight(root):
    # Source Git objects and byte identities only, no workbook/parser or notebook/model.
    p = Path(root).absolute()
    tracked = witness.source_tree(p)
    for name, pin in witness.METADATA.items():
        witness.checked(p, name, pin, tracked)
    for batch in witness.IDS:
        name, size, digest, blob, *_ = witness.ARCHIVES[str(batch)]
        raw = witness.checked(p, name, (size, digest, blob), tracked)
        witness.noise_member(raw, batch)


def load_giovannitti_noise_projection(
    result_path, result_sha, source_root, manifest_row, catalog_row
):
    require(
        isinstance(manifest_row, dict)
        and manifest_row.get("doi") == DOI
        and document_hash(manifest_row) == MANIFEST_SHA
        and isinstance(catalog_row, dict)
        and catalog_row.get("doi") == DOI
        and document_hash(catalog_row) == CATALOG_SHA,
        "Giovannitti noisy canonical manifest/catalog differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Giovannitti noisy aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(
        len(raw) == RESULT_SIZE and _digest(raw) == RESULT_SHA,
        "Giovannitti noisy aggregate differs",
    )
    for name, digest in (("benchmarks/giovannitti_noisy_families.py", RUNNER_SHA), *PINS.items()):
        require(
            _digest(_file(ROOT, name).read_bytes()) == digest,
            "Giovannitti noisy reviewed code differs",
        )
    require(
        witness.COMMIT == COMMIT
        and witness.TREE == TREE
        and witness.prior.MODEL_SHA == MODEL_SHA
        and witness.prior.TRANS_SHA == TRANS_SHA
        and witness.PINS == PINS,
        "Giovannitti noisy source/DAG pin differs",
    )
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["schema"] == "oeal-giovannitti-noise-family/1"
        and r["doi"] == DOI
        and r["runner_sha256"] == RUNNER_SHA
        and r["core_sha256"] == PINS
        and r["author_commit"] == COMMIT
        and r["author_tree"] == TREE
        and r["source_assets"] == witness.METADATA
        and r["noise_archive_and_selected_member_pins"] == witness.ARCHIVES
        and r["parameter_fit_executed"] is False
        and r["author_optimizer_executed"] is False
        and r["source_true_noisy_backlash_labels_available"] is False
        and r["eq10_unit_ambiguity_unresolved"] is True
        and r["scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Giovannitti noisy reviewed source or scope differs",
    )
    source_preflight(source_root)
    n = r["noise"]
    require(
        r["noisy_files"] == 15
        and r["samples_per_file"] == 2401
        and r["nominal_sample_period_s"] == 0.002
        and r["clean_receipts"] == 30
        and n["exact_unique_count"] == 14
        and n["proportional_family_count"] == 13
        and [16, 17] in n["exact_duplicate_groups"]
        and [3, 16, 17] in n["proportional_families"]
        and n["cross_level_high16_low3_times1p5_max_rps"] <= 1e-10,
        "Giovannitti noisy support/dependency differs",
    )
    require(
        r["native_static_outputs"] == 144060
        and r["fixed_noisy_score_comparisons"] == 900
        and r["max_native_vector_difference_rps"] < 1e-10
        and r["max_squared_error_decomposition_abs_rps2"] < 1e-10
        and r["clean_selected_by_logged_objective_run"] == 9
        and r["wrong_clock_worse_fit_file_pairs"] == 450
        and r["clean_selected_is_best_file_count"] == 1
        and all(v == 0 for v in r["raw_vs_reweighted_strict_pairwise_rank_inversions"].values())
        and r["weighted_rankings"]["all_files_RMSE"]["best_fixed_run_tie"] == [7, 27]
        and r["weighted_rankings"]["equal_noise_family_RMSE"]["best_fixed_run_tie"] == [7, 18, 27],
        "Giovannitti noisy fixed-fit/weighting witness differs",
    )
    return dict(
        noise=n,
        selected=r["fit_aggregates"][8],
        rankings=r["weighted_rankings"],
        native_error=r["max_native_vector_difference_rps"],
        decomposition_error=r["max_squared_error_decomposition_abs_rps2"],
        result_sha=RESULT_SHA,
    )


def render_local_giovannitti_noise(p):
    n = p["noise"]
    s = p["selected"]
    parts = [
        '<section class="paper-local-evidence" data-local-evidence="selected-artifact-binding">'
        "<h4>Giovannitti 背隙虚拟传感器 · 作者带噪仿真数据族与固定拟合（本地）</h4>",
        "<p>作者 EUPL-1.2 仓库、Git commit/tree、许可/说明、洁净数据和旧 notebook 字节及15个带噪压缩包/选定成员"
        "均已锁定；论文全文先前在线阅读，未取得二进制 PDF 摘要。这是作者仿真编码器速度和其带噪版本，"
        "不是物理传感器测量。仅同一洁净 Speeddata12 的15份对应数据，每份2401个点、2ms精确共同时钟，"
        "同一洁净轨迹不等于独立物理工况。</p>",
        "<p>README 称加性白高斯噪声，同时给出 rand()-0.5。实际相同时间点减洁净值后，"
        "低噪声5份标准差0.106–0.109 rps、峰度1.780–1.818；"
        "高噪声10份标准差0.159–0.163 rps、峰度1.777–1.853。"
        "有界残差样本峰度近均匀分布理论1.8（高斯3），不是总体分布证明或作者意图错误判断。</p>",
        "<p><strong>重复与跨级关联：</strong>高噪声16与17的残差数值完全相同（虽然压缩包/工作簿字节摘要不同），"
        "二者都是低噪声3的1.5倍；"
        f"比例残差最大 {n['cross_level_high16_low3_times1p5_max_rps']:.3e} rps。"
        "15文件只有14份不同残差数组、13个正比例族；跨噪声等级按文件名切分训练/测试有共享实现风险。"
        f"其他族间最大观测绝对相关 {n['max_nonfamily_abs_correlation']:.5f}，未证明统计独立。"
        "正比例关系容差1e−10 rps，不推断真实机械背隙标签。</p>",
        "<p>30组已保存洁净拟合，不重新运行 CMA-ES、不重拟合参数或选择带噪最优模型。"
        "按洁净 notebook 已记录目标选定第9组，洁净 RMSE约0.053279 rps。"
        "现有 OEAL DAG 固定参数评估原 notebook .2/.4s 时序与错误采用论文 .204/.408s 时序；"
        f"144060次静态编译结果/900项带噪评分，独立矢量最大差 {p['native_error']:.3e} rps，"
        f"独立误差分解最大差 {p['decomposition_error']:.3e} rps²。</p>",
        "<table><thead><tr><th>权重</th><th>固定9号 RMSE rps</th><th>错误时序 RMSE rps</th>"
        "<th>9号排名</th><th>最佳并列组</th><th>9号 MSE超出最小值</th></tr></thead><tbody>",
    ]
    for key, label in WEIGHTS:
        r = p["rankings"][key]
        ties = "/".join(str(i) for i in r["best_fixed_run_tie"])
        parts.append(
            f"<tr><td>{label}</td><td>{s['fixed_notebook_clock'][key]:.6f}</td>"
            f"<td>{s['fixed_wrong_paper_clock'][key]:.6f}</td><td>{r['clean_selected_rank']}</td>"
            f"<td>{ties}</td><td>{r['clean_selected_MSE_excess_rps2']:.3e}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>RMSE为加权每文件MSE再开方；比例族先去重，再族内平均、族间等权。"
            "原权重与去重/族权重的严格成对排序反转均为0，最佳并列集合仅在1e−10rps²并列容差下有变化；"
            "差值极小，不作实质参数差别推断。洁净选定9号仅1/15文件为最优并列，所有汇总权重排名4。"
            "<strong>错误时序450/450项评分变差</strong>；未修改参数。保留原 Eq.10 rpm/rps 单位不明确、"
            "无真值带噪背隙标签，不据此声称背隙幅值估计、优化器复现或真实硬件识别成功。</p>",
            f"<p>已审查聚合 SHA-256 <code>{p['result_sha']}</code>；源文件、压缩包及选定成员仅核对字节，"
            "渲染不打开工作簿/执行 notebook/重跑模型；无原表、速度曲线、参数向量、原始数据或位置路径输出。</p></section>",
        ]
    )
    return "".join(parts)
