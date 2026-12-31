"""Exact Jakobeit private stratified summary; no actor decoding or episode render."""

import itertools
import json
import math
from collections import Counter
from pathlib import Path

from benchmarks import frontier_jakobeit_mrl as j
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.1109/tpel.2023.3256424"
ROW_SHA = "b3006fb4eca23b1744a2b6c99df9097d5ad3f465fb8f4263b20da98b52dbaf52"
MANIFEST_SHA = "04c3e3df9de9cd6bd12ec3e96cc56a54aba66213f4e3e63222d471942537f7fc"
RESULT_SHA = "f4ba5fb3ba503543939b8275a3b46edf38b30af75d4d97dab10ba9a29bbf6a45"
RESULT_BYTES = 1046734
ENTRY = "benchmarks/jakobeit_stratified.py"
CODE_SHA = "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43"
ROOT = Path(__file__).resolve().parents[2]
DEPENDENCIES = {
    "benchmarks/frontier_jakobeit_mrl.py": (
        "4677f34c6d781146b0986df673d4f0c4e6cf942391d814fe034a64075dd65ebe"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/ir.py": "cd48428285886634162285207235cc74f1ee97beb807a164664359f28302f54b",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
MODES = ("mrl", "rl_am", "mrl_zero_context", "mrl_paper_order")
LABELS = ("MRL 已保存上下文", "RL-AM", "MRL 零上下文", "MRL 稿件端口顺序")
STOPS = ("initial_current_circle", "actor_out_of_domain", "nonfinite_state", "current_circle")


def _finite(v):
    return type(v) in (int, float) and math.isfinite(v)


def _aggregate(r):
    require(
        r["doi"].lower() == DOI
        and r["commit"] == j.COMMIT
        and r["asset_sha256"] == {k: v[1] for k, v in j.PINS.items()}
        and r["source_pdf_sha256"] is None
        and r["runner_sha256"] == CODE_SHA
        and r["dependency_sha256"] == DEPENDENCIES
        and r["runtime"] == {"numpy": "2.3.5", "openpyxl": "3.1.5", "python": "3.12.16"}
        and r["all_motor_count"] == 50
        and r["attempted_ticks_per_episode"] == 50
        and r["period_s"] == 0.0001
        and r["fixed_initial_angle_rad"] == 0
        and r["conditional_fixed_reference"] is True
        and r["sample_selection"] == "16 strata, middle source-order row, exclude indices 0..3"
        and all(
            r[k] is False
            for k in (
                "full_scientific_acceptance",
                "independent_hardware",
                "retrained",
                "original_stochastic_trajectories_available",
                "original_table6_reproduced",
            )
        )
        and 0 <= r["source_coefficient_max_abs"] < 1e-8
        and 0 <= r["scalar_actor_first_tick_max_abs"] < 1e-5
        and 0 <= r["independent_normalized_one_step_max_abs"] < 1e-10,
        "Jakobeit stratified identity or acceptance scope differs",
    )
    strata = r["strata"]
    cells = list(itertools.product((0, 1), repeat=4))
    require(
        len(strata) == 16
        and [tuple(v["cell"]) for v in strata] == cells
        and sum(v["population"] for v in strata) == 19996
        and len({v["selected_index"] for v in strata}) == 16
        and all(
            type(v["population"]) is int
            and v["population"] > 0
            and type(v["selected_index"]) is int
            and 4 <= v["selected_index"] < 20000
            for v in strata
        ),
        "Jakobeit stratified cell inventory differs",
    )
    expected = [
        (motor, cell, st["selected_index"], mode)
        for motor in range(50)
        for cell, st in zip(cells, strata, strict=True)
        for mode in MODES
    ]
    rows = r["records"]
    require(len(rows) == len(expected) == 3200, "Jakobeit episode inventory differs")
    grouped = {mode: [] for mode in MODES}
    pairs = {}
    cell_summary = {cell: Counter() for cell in cells}
    for row, (motor, cell, sample, mode) in zip(rows, expected, strict=True):
        require(
            set(row)
            == {
                "motor",
                "stratum",
                "source_index",
                "mode",
                "ticks",
                "stop",
                "peak_norm2",
                "mean_l1",
                "reward_fixed50",
            }
            and (row["motor"], tuple(row["stratum"]), row["source_index"], row["mode"])
            == (motor, cell, sample, mode)
            and type(row["ticks"]) is int
            and 0 <= row["ticks"] <= 50
            and row["stop"] in (None, *STOPS)
            and (row["stop"] is not None or row["ticks"] == 50)
            and _finite(row["peak_norm2"])
            and row["peak_norm2"] >= 0
            and (
                (row["mean_l1"] is None and row["ticks"] == 0)
                or (_finite(row["mean_l1"]) and row["mean_l1"] >= 0)
            )
            and _finite(row["reward_fixed50"])
            and row["reward_fixed50"] <= 0.1 + 1e-12,
            "Jakobeit bounded episode identity or scope differs",
        )
        grouped[mode].append(row)
        pairs.setdefault((motor, cell), {})[mode] = row
        cell_summary[cell][mode] += row["stop"] is None
    summary = {}
    require(set(r["summary"]) == set(MODES), "Jakobeit policy inventory differs")
    for mode, group in grouped.items():
        observed = r["summary"][mode]
        rec = dict(
            episodes=len(group),
            completed=sum(v["stop"] is None for v in group),
            ticks=sum(v["ticks"] for v in group),
            stops={s: sum(v["stop"] == s for v in group) for s in STOPS},
            reward_fixed50=math.fsum(v["reward_fixed50"] for v in group) / len(group),
        )
        require(
            all(rec[k] == observed[k] for k in ("episodes", "completed", "ticks", "stops"))
            and math.isclose(
                rec["reward_fixed50"], observed["reward_fixed50"], rel_tol=1e-12, abs_tol=1e-14
            ),
            "Jakobeit reconstructed summary differs",
        )
        summary[mode] = rec
    paired = {}
    for mode in MODES[1:]:
        completion, ticks, reward = Counter(), Counter(), Counter()
        for modes in pairs.values():
            a, b = modes["mrl"], modes[mode]
            completion[(a["stop"] is None, b["stop"] is None)] += 1
            ticks[(a["ticks"] > b["ticks"]) - (a["ticks"] < b["ticks"])] += 1
            reward[
                (a["reward_fixed50"] > b["reward_fixed50"])
                - (a["reward_fixed50"] < b["reward_fixed50"])
            ] += 1
        paired[mode] = dict(
            completion=[
                completion[k] for k in ((True, True), (True, False), (False, True), (False, False))
            ],
            ticks=[ticks[k] for k in (1, 0, -1)],
            reward=[reward[k] for k in (1, 0, -1)],
        )
    require(set(r["paired_mrl"]) == set(MODES[1:]), "Jakobeit paired inventory differs")
    for mode, v in paired.items():
        counts = r["paired_mrl"][mode]
        require(
            counts
            == dict(
                zip(
                    (
                        "both_complete",
                        "mrl_complete_other_stop",
                        "mrl_stop_other_complete",
                        "both_stop",
                        "reward_better",
                        "reward_equal",
                        "reward_worse",
                    ),
                    v["completion"] + v["reward"],
                    strict=True,
                ),
                pairs=800,
            ),
            "Jakobeit recorded pair counts differ",
        )
    return dict(
        summary=summary,
        paired=paired,
        cells=[
            dict(cell=list(cell), population=st["population"], completed=dict(cell_summary[cell]))
            for cell, st in zip(cells, strata, strict=True)
        ],
        actor_error=r["scalar_actor_first_tick_max_abs"],
        native_error=r["independent_normalized_one_step_max_abs"],
        coefficient_error=r["source_coefficient_max_abs"],
    )


def load_jakobeit_stratified_projection(
    result_path, result_sha, source_root, catalog_row, manifest_row
):
    require(
        type(catalog_row) is dict
        and document_hash(catalog_row) == ROW_SHA
        and type(manifest_row) is dict
        and document_hash(manifest_row) == MANIFEST_SHA,
        "canonical Jakobeit stratified row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Jakobeit stratified result required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(
        len(raw) == RESULT_BYTES and _digest(raw) == RESULT_SHA,
        "Jakobeit stratified result bytes differ",
    )
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Jakobeit stratified result",
    )
    projection = _aggregate(r)
    for path, digest in (DEPENDENCIES | {ENTRY: CODE_SHA}).items():
        require(
            _digest(_file(ROOT, path).read_bytes()) == digest,
            "Jakobeit stratified runner or dependency bytes differ",
        )
    source_root = Path(source_root).absolute()
    require(
        source_root.is_dir() and source_root.resolve() == source_root,
        "linked or missing Jakobeit source root",
    )
    # Byte and Git blob identities only, no actor metadata decoding/inference.
    j.source_bytes(source_root)
    return projection


def render_local_jakobeit_stratified(p):
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="jakobeit-stratified">',
        "<h4>Jakobeit · 16 分层 × 50 电机条件固定参考对照</h4>",
        "<p>核对作者公开仓固定提交及文件字节；IEEE VOR PDF 未取得。"
        "仅展示冻结结果的派生汇总，不加载权重张量、不作推理或重跑、不显示逐回合记录。</p>",
        f"<p>作者版本 <code>{j.COMMIT}</code><br>审核运行器 <code>{CODE_SHA}</code><br>"
        f"派生结果 <code>{RESULT_SHA}</code></p>",
        "<p>排除旧对照使用的索引0..3，余19,996个 DESSCA 源行按速度符号、速度幅值≥0.5、"
        "除1.5前初始电流平方范数≥0.5、参考平方范数≥0.5 划16格，"
        "每格仅取源顺序中间一行（格标0为否、1为是）；"
        "不是按格总体加权后随机抽样，不代表20,000回合统计总体。"
        "每格50电机测试条件，MRL使用50个已保存上下文；固定参考、初相角0（不恢复随机种子状态）、"
        "初始电流除1.5；独立条件时钟100µs，每回合最多50拍（5ms）。"
        "保留停止记录，未恢复作者随机轨迹、未重训练、未复现表6。</p>",
        "<table><thead><tr><th>模式</th><th>回合</th><th>完成</th><th>合计拍</th>"
        "<th>电流圆停止</th><th>其他停止</th><th>固定50拍平均奖励</th></tr></thead><tbody>",
    ]
    for mode, label in zip(MODES, LABELS, strict=True):
        v = p["summary"][mode]
        other = sum(v["stops"][k] for k in STOPS if k != "current_circle")
        parts.append(
            f"<tr><td>{label}</td><td>{v['episodes']}</td><td>{v['completed']}</td>"
            f"<td>{v['ticks']}</td><td>{v['stops']['current_circle']}</td>"
            f"<td>{other}</td><td>{v['reward_fixed50']:.8f}</td></tr>"
        )
    parts += [
        "</tbody></table>",
        "<p>奖励除固定50拍；提前终止后的剩余拍不补成绩，越圆终止拍保留惩罚。"
        "不是只对完成回合平均；电流圆为条件模型停止，不是硬件安全保护证明。</p>",
        "<h5>同一电机×源分层配对比较（MRL 对各模式，800对）</h5>",
        "<table><thead><tr><th>对照</th><th>均完成 / 仅MRL / 仅对照 / 均停</th>"
        "<th>MRL拍数更多 / 相同 / 更少</th><th>MRL固定50奖励高 / 等 / 低</th>"
        "</tr></thead><tbody>",
    ]
    for mode, label in zip(MODES[1:], LABELS[1:], strict=True):
        v = p["paired"][mode]
        parts.append(
            f"<tr><td>{label}</td>"
            + "".join(
                f"<td>{' / '.join(map(str, v[k]))}</td>" for k in ("completion", "ticks", "reward")
            )
            + "</tr>"
        )
    parts += [
        "</tbody></table>",
        "<p>零上下文和按稿件 Eq.(18) 顺序是条件负对照；不裁定作者真实固件或论文表达式。"
        "配对差异不是随机检验或总体结论。</p>",
        "<h5>分层样本覆盖与完成回合数（每格50测试电机）</h5>",
        "<table><thead><tr><th>速度符号/幅值/初流/参考格</th><th>源格容量</th>"
        "<th>MRL</th><th>RL-AM</th><th>零上下文</th><th>稿件顺序</th></tr></thead><tbody>",
    ]
    for v in p["cells"]:
        parts.append(
            f"<tr><td>{'/'.join(map(str, v['cell']))}</td><td>{v['population']}</td>"
            + "".join(f"<td>{v['completed'][mode]}</td>" for mode in MODES)
            + "</tr>"
        )
    parts += [
        "</tbody></table>",
        f"<p>源系数差 {p['coefficient_error']:.3e}，首拍标量 actor 差 {p['actor_error']:.3e}，"
        f"独立归一原生一步差 {p['native_error']:.3e}。"
        "条件结果不代表原随机测试、论文完整验收或独立硬件验证。</p></section>",
    ]
    return "".join(parts)
