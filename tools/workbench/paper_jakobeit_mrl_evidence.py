"""Operator-local aggregate projection of reviewed Jakobeit author checkpoint replay."""

import json
import math
from pathlib import Path

from benchmarks import frontier_jakobeit_mrl as j
from tools.workbench.paper_lc_evidence import SHA, _digest, _file, _h, require

DOI = j.DOI.lower()
ENTRY = "benchmarks/frontier_jakobeit_mrl.py"
ROOT = Path(j.__file__).resolve().parents[1]
REVIEWED_RESULT_SHA = "3e0e1564c4bd96325485b08dc3308d998cb27dceec239a21316458698905a734"
MODES = (
    ("mrl", "MRL 原始权重 + 已保存上下文（代码端口顺序）"),
    ("rl_am", "RL-AM 原始权重"),
    ("mrl_zero_context", "MRL 零上下文（负对照）"),
    ("mrl_paper_order", "MRL 原稿 Eq. (18) 输入顺序（负对照）"),
)


def _json(raw):
    def unique(items):
        obj = {}
        for key, value in items:
            require(key not in obj, "duplicate Jakobeit JSON key")
            obj[key] = value
        return obj

    obj = json.loads(raw, object_pairs_hook=unique)
    require(
        type(obj) is dict
        and (json.dumps(obj, sort_keys=True, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Jakobeit result JSON",
    )
    return obj


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _close(a, b):
    return _number(a) and _number(b) and math.isclose(a, b, rel_tol=1e-11, abs_tol=1e-12)


def _aggregate(actor):
    rows = actor["records"]
    modes = [m for m, _ in MODES]
    expected = [(k, n, m) for k in range(50) for n in range(4) for m in modes]
    require(len(rows) == len(expected), "Jakobeit bounded episode count differs")
    sums = {m: [] for m in modes}
    for row, (k, n, m) in zip(rows, expected, strict=True):
        require(
            set(row)
            == {
                "test_row",
                "sample_index",
                "mode",
                "ticks",
                "violated",
                "max_norm_squared",
                "mean_l1_normalized",
                "reward_fixed_horizon",
            }
            and (row["test_row"], row["sample_index"], row["mode"]) == (k, n, m)
            and type(row["test_row"]) is int
            and type(row["sample_index"]) is int
            and type(row["ticks"]) is int
            and 1 <= row["ticks"] <= 50
            and type(row["violated"]) is bool
            and _number(row["max_norm_squared"])
            and row["max_norm_squared"] >= 0
            and row["violated"] == (row["max_norm_squared"] > 1)
            and (row["violated"] or row["ticks"] == 50)
            and _number(row["mean_l1_normalized"])
            and row["mean_l1_normalized"] >= 0
            and _number(row["reward_fixed_horizon"])
            and row["reward_fixed_horizon"] <= 0.1 + 1e-12,
            "Jakobeit bounded case identity/limit differs",
        )
        sums[m].append(row)
    require(set(actor["summary"]) == set(modes), "Jakobeit policy set differs")
    out = []
    for m, label in MODES:
        subset = sums[m]
        summary = actor["summary"][m]
        require(
            summary["episodes"] == len(subset) == 200
            and summary["ticks"] == sum(x["ticks"] for x in subset)
            and summary["violations"] == sum(x["violated"] for x in subset)
            and _close(
                summary["mean_reward_fixed_horizon"],
                math.fsum(x["reward_fixed_horizon"] for x in subset) / 200,
            ),
            "Jakobeit aggregate case summaries differ",
        )
        out.append(
            (
                label,
                dict(
                    summary,
                    mean_episode_l1=math.fsum(x["mean_l1_normalized"] for x in subset) / 200,
                ),
            )
        )
    require(
        sum(row["ticks"] for row in actor["summary"].values()) == 26971
        and [row["violations"] for _, row in out] == [9, 32, 94, 191]
        and 0 <= actor["scalar_actor_output_max_abs"] < 1e-6,
        "Jakobeit policy negative witnesses differ",
    )
    return out


def load_jakobeit_mrl_projection(result_path, result_sha, source_root, catalog_row):
    """Verify exact reviewed artifacts and aggregates, with no optional data decoding."""
    require(result_sha == REVIEWED_RESULT_SHA, "reviewed Jakobeit result identity required")
    entry = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["input_policy"] == "operator_local"
        and catalog_row["intake_cohort"] == "frontier_dec30"
        and entry is not None
        and entry["path"] == ENTRY,
        "catalog does not bind reviewed Jakobeit entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(entry["sha256"] == code_sha, "reviewed Jakobeit entrypoint bytes differ")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Jakobeit aggregate result identity differs")
    report = _json(raw)
    require(
        report["doi"] == j.DOI
        and report["repository"] == j.REPO
        and report["commit"] == j.COMMIT
        and report["asset_sha256"] == {n: v[1] for n, v in j.PINS.items()}
        and report["source_pdf_sha256"] is None
        and report["independent_hardware_acceptance"] is False
        and report["original_full_training_test_acceptance"] is False
        and report["scope"]
        == "Exact author test context reconstruction, fixed-reference native "
        "Euler subsets; not the 20,000-episode stochastic reference test or IEEE VOR.",
        "Jakobeit source/run/scope identity differs",
    )
    source_root = Path(source_root).absolute()
    require(
        source_root.is_dir() and source_root.resolve() == source_root,
        "linked or invalid Jakobeit source root",
    )
    # Pure byte/Git-blob checks only. No imports of numpy/openpyxl/torch,
    # no checkpoint metadata execution, source code, or source arrays shown.
    j.source_bytes(source_root)
    ode = report["ode_rows"]
    context = report["context"]
    require(
        ode["training"] == 100
        and ode["test"] == 50
        and 0 <= ode["max_abs_train"] < 2e-11
        and 0 <= ode["max_abs_test"] < 4e-12
        and context["actual_context_rows"] == 50
        and context["actual_saved_values"] == 400
        and context["transitions"] == 50000
        and context["native_transition_probes"] == 1250
        and 0 <= context["native_max_abs"] < 1e-12
        and 0 <= context["compiler_normalized_step_max_abs"] < 1e-12
        and context["indexed_eq14_literal_damping_max_abs"] > 0.18
        and 0 <= context["scalar_vs_float32_pre_mean_max_abs"] < 2e-5,
        "Jakobeit ODE/context probe summary differs",
    )
    for key in ("repository_initial_angle", "paper_physical_angle_negative"):
        stats = context[key]
        require(0 <= stats["rms"] <= stats["max_abs"], "Jakobeit context residual domain differs")
    require(
        context["repository_initial_angle"]["max_abs"] < 3e-6
        and context["paper_physical_angle_negative"]["max_abs"] > 0.5
        and context["paper_physical_angle_negative"]["rms"] > 0.1
        and len(context["model_hashes"]) == 50
        and all(isinstance(h, str) and SHA.fullmatch(h) for h in context["model_hashes"])
        and report["checkpoint_tensor_counts"]
        == dict(MRL_actor=12002, RL_AM_actor=11202, context=818)
        and report["source_table6_test_mean_reward"]
        == dict(RL_SM=0.0922, MRL=0.0817, RL_AM=0.0709),
        "Jakobeit exact checkpoint/context negative identity differs",
    )
    policy = _aggregate(report["actor"])
    # Return aggregates only. Per-episode records and source bytes are dropped.
    return dict(
        result_sha=result_sha,
        code_sha=code_sha,
        source_hashes=report["asset_sha256"],
        ode=ode,
        context=context,
        policy=policy,
        counts=report["checkpoint_tensor_counts"],
        source_mean=report["source_table6_test_mean_reward"],
        scalar_actor_output_max_abs=report["actor"]["scalar_actor_output_max_abs"],
    )


def render_local_jakobeit_mrl(p):
    """Bounded aggregate metrics, no per-sample network/input data or trajectories."""
    c, ode = p["context"], p["ode"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Jakobeit 元强化学习电流控制</h4>",
        "<p>已核对作者公开 GPL-3.0 仓库固定提交及 24 份本地文件、现有严格 JSON "
        "和 800 个条件工况的汇总关系。原始论文仅取得 CC BY 4.0 作者接受版索引文本，"
        "IEEE VOR PDF 未获取。此页不解码权重/数组，不执行原程序、训练或仿真，"
        "不绘制未记录轨迹。</p><dl>",
        f"<dt>原作者提交</dt><dd><code>{_h(j.COMMIT)}</code></dd>",
        f"<dt>可信结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd></dl>",
        "<details><summary>24 个核对的原始文件摘要</summary><dl>",
    ]
    for name, digest in sorted(p["source_hashes"].items()):
        parts.append(f"<dt>{_h(name)}</dt><dd><code>{_h(digest)}</code></dd>")
    parts.extend(
        [
            "</dl></details><h4>结构 · 归一化 PMSM、上下文网络与控制网络</h4>",
            f"<p>训练/测试参数对：{ode['training']}/{ode['test']}，"
            f"归一化系数最大差 {_h(ode['max_abs_train'])}/{_h(ode['max_abs_test'])} s⁻¹。"
            "测试集 25 个 SPMSM 来源参数及 25 个合成 IPMSM 参数组，非 50 台实测电机。</p>",
            "<p>控制器输入和输出均归一化；电流尺度 1.5 In，电压尺度 Udc/2。"
            f"OEAL 原生与编译模型共 {c['native_transition_probes']} 个选定转移探针，"
            f"最大差 {_h(c['native_max_abs'])}/{_h(c['compiler_normalized_step_max_abs'])} p.u.；"
            f"索引文本 Eq. (14) 错误轴候选最大差 "
            f"{c['indexed_eq14_literal_damping_max_abs']:.6f} p.u./步。"
            "原始 Eq. (1) 支持 q 阻尼使用 iq；索引文本非 VOR，不能直接认定期刊错误。</p>",
            f"<p>原始 MRL Actor 16→100→100→2（{p['counts']['MRL_actor']} 参数），"
            f"RL-AM Actor 8→100→100→2（{p['counts']['RL_AM_actor']} 参数），"
            f"Context 11→25→15→8（{p['counts']['context']} 参数）。"
            "仅显示结构和参数计数，不公开权重。</p>",
            "<details><summary>50 个已记录归一化编译模型摘要（未重新编译）</summary><ul>",
        ]
    )
    for digest in c["model_hashes"]:
        parts.append(f"<li><code>{_h(digest)}</code></li>")
    parts.extend(
        [
            "</ul></details><h4>原始作者数据核验 · 保存上下文数值</h4>",
            f"<p>{c['actual_context_rows']} 个测试上下文，{c['transitions']} 次 DESSCA 转移，"
            f"{c['actual_saved_values']} 个源文件中的保存值。原代码初始 trig 使用归一化角，"
            "下一步 trig 使用物理角；原稿 Eq. (16) 表示物理角候选。"
            "仅修改初始角度尺度，结果如下；保留而不悄悄修正训练输入。</p>",
            "<table><thead><tr><th>分支</th><th>最大差</th><th>RMS</th></tr></thead><tbody>",
        ]
    )
    for name, label in (
        ("repository_initial_angle", "代码忠实初始角"),
        ("paper_physical_angle_negative", "物理弧度初始角（负对照）"),
    ):
        stats = c[name]
        parts.append(
            f"<tr><th>{label}</th><td>{stats['max_abs']:.8g}</td><td>{stats['rms']:.8g}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table>",
            f"<p>独立标量网络与 float32 批量前均值输出最大差 "
            f"{_h(c['scalar_vs_float32_pre_mean_max_abs'])}。此处是真实作者数值的复现检查，"
            "不是重训或实际电机重新标定。</p>",
            "<h4>条件 OEAL 闭环 · 原始 Actor 权重与端口负对照</h4>",
            "<p>所有 50 组测试参数、前 4 条作者 DESSCA 初始样本、4 个策略，"
            "每回合至多 50 个 100 µs 周期；固定初始电角与参考，"
            "未重做原文 Wiener 随机参考。代码端口顺序 [omega,id,iq,iq_ref,id_ref,cos,sin,id²+iq²]；"
            "原稿顺序 [id,iq,omega,cos,sin,id_ref,iq_ref,id²+iq²] 单独保留为负对照。"
            "使用原代码初始电流尺度、相电压饱和和电流圆终止条件；"
            "提前终止仍以 50 步作奖励分母，不能删除失败回合。</p>",
            "<table><thead><tr><th>策略</th><th>回合</th><th>原生步</th>"
            "<th>电流圆越界终止</th><th>固定时域平均奖励</th>"
            "<th>回合均值 L1 (p.u.)</th></tr></thead><tbody>",
        ]
    )
    for label, row in p["policy"]:
        parts.append(
            f"<tr><th>{_h(label)}</th><td>{row['episodes']}</td>"
            f"<td>{row['ticks']}</td><td>{row['violations']}/{row['episodes']}</td>"
            f"<td>{row['mean_reward_fixed_horizon']:.6f}</td>"
            f"<td>{row['mean_episode_l1']:.6f}</td></tr>"
        )
    source = p["source_mean"]
    parts.extend(
        [
            "</tbody></table>",
            f"<p>独立标量 Actor 首步计算与 float32 最大差 "
            f"{_h(p['scalar_actor_output_max_abs'])}。原作者表 VI 全量随机参考测试平均奖励 "
            f"MRL {source['MRL']:.4f}、RL-AM {source['RL_AM']:.4f}、"
            f"RL-SM {source['RL_SM']:.4f}（每电机 20000 回合）。本有界子集与原文测试不可直接等同，"
            "数值不作完整原文复现；仅方向性比较。保留超限终止及平均误差，不构成控制安全保证。"
            "未重新训练、未独立硬件验证，完整原文随机闭环/训练门槛均未通过。</p></div>",
        ]
    )
    return "".join(parts)
