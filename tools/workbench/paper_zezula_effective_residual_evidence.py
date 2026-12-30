"""Source-required private aggregate of the reviewed effective issued-voltage fit."""

import json
import math
from pathlib import Path

from benchmarks import frontier_zezula_fault as z
from benchmarks import zezula_effective_residual as m
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = z.DOI.lower()
ROW_SHA = "d11916ebbaa49263bc4fb05a24caad069f013f01af8a1f735bcbbb2c3d2042a9"
RESULT_SHA = "042cb63200e90c2481f4d8be96e487b55667aa95e0b344b00e5a7cf8d1dbc8a9"
CODE_SHA = "6a83c610ed8fa6137d57bd7f9cb985e1df5189bd60e3d4cb4c6dc3a6c577fac8"


def load_zezula_effective_residual_projection(result_path, result_sha, source_root, manifest_row):
    require(result_sha == RESULT_SHA, "reviewed Zezula effective result required")
    require(
        type(manifest_row) is dict
        and manifest_row.get("doi") == DOI
        and document_hash(manifest_row) == ROW_SHA,
        "canonical Zezula effective source row differs",
    )
    require(m.sha(Path(m.__file__).read_bytes()) == CODE_SHA, "reviewed effective code differs")
    m.verify_runtime()
    source = Path(source_root).absolute()
    require(source.resolve() == source and source.is_dir(), "exact unlinked source directory")
    # Hash check only, no import/execute external mat-io, no source trajectories.
    z.verify_inputs(source)
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 66901 and _digest(raw) == RESULT_SHA, "effective result identity differs")
    r = json.loads(raw)
    require(
        m.encode(r) == raw
        and r["schema"] == "oeal.zezula-effective-residual/1"
        and r["doi"] == z.DOI
        and r["source_pins"] == {k: list(v) for k, v in z.PINS.items()}
        and r["runtime_pins"] == m.PINS
        and r["runner_sha256"] == CODE_SHA
        and r["cc_by_dataset"] == z.DATASET
        and r["sample_period_s"] == z.TS
        and r["train_fault_only_bounds_s"] == list(m.TRAIN)
        and r["heldout_bounds_s"] == [list(w) for w in m.HOLD]
        and all(
            r[k] is False
            for k in (
                "physical_rsc_identified",
                "terminal_voltage_measured",
                "original_algorithm_acceptance",
                "hardware_acceptance",
            )
        ),
        "effective result source or scope differs",
    )
    fits = r["train_candidates"]
    require(
        [p["lag"] for p in fits] == [0, 1]
        and all(q["rank"] == 3 and q["stable_positive_gain"] for q in fits)
        and r["frozen_selected"] == min(fits, key=lambda p: (p["train_rms_a"], p["lag"]))
        and r["frozen_selected"]["lag"] == 1
        and [p["lag"] for p in r["train_no_bias"]] == [0, 1]
        and all(p["rank"] == 2 for p in r["train_no_bias"])
        and 0 < r["train_delay_difference_percent"] < 1
        and r["compiled"]["probes"] == 288
        and r["compiled"]["max_error_a"] < 1e-10,
        "effective train-only fit or compiler scope differs",
    )
    windows = r["windows"]
    expected = [("flt", "train", list(m.TRAIN))] + [
        (suffix, "holdout", list(w)) for suffix in ("flt", "comp") for w in m.HOLD
    ]
    require(
        [(w["run"], w["split"], w["relative_bounds_s"]) for w in windows] == expected,
        "effective windows differ",
    )
    for w in windows:
        require(
            w["last_k"] - w["first_k"] + 1 == w["rows"]
            and w["rows"] == (5998 if w["relative_bounds_s"][0] >= 6 else 13998)
            and math.isfinite(w["detected_event_s"])
            and len(w["scores"]) == 12,
            "effective sample inventory differs",
        )
        for s in w["scores"].values():
            require(set(s) == {"one_step", "forced"}, "effective score scope differs")
            for metric in s.values():
                require(
                    all(x is None or math.isfinite(x) for x in metric.values())
                    and metric["rms_a"] >= 0,
                    "invalid effective score",
                )
    require(
        all(
            w["scores"]["selected_affine"]["one_step"]["rms_a"]
            > w["scores"]["persistence"]["one_step"]["rms_a"]
            for w in windows
            if w["relative_bounds_s"][0] in (0.3, 2.3)
        )
        and windows[-1]["scores"]["other_lag_affine"]["one_step"]["rms_a"]
        < windows[-1]["scores"]["selected_affine"]["one_step"]["rms_a"],
        "effective adverse transfer evidence differs",
    )
    return r


def render_local_zezula_effective_residual(r):
    out = [
        '<section class="local-paper-evidence" data-local-evidence="zezula-effective-residual">',
        "<h4>Zezula 六匝ISC · 有效数值传递与跨工况反例</h4>",
        "<p>作者原始成对数据；Zenodo 10.5281/zenodo.21717722 CC BY4.0；"
        "论文为独立 arXiv v1（非 VOR，不把数据许可证延伸到论文）。"
        "原PDF/MAT/MLX精确锁定；仅数值聚合，不执行作者代码。"
        "既有解码器 mat-io 1.0.1 版本检查不等于外部软件包密码学锁定。</p>",
        f"<p>代码 <code>{CODE_SHA}</code>；聚合 <code>{RESULT_SHA}</code>；",
    ]
    for label, key in (
        ("原文", "paper.pdf"),
        ("MAT", "ISC_6turns_Speed_1400_Load_1p0.mat"),
        ("MLX", "ISC_6turns.mlx"),
    ):
        out.append(f"{label} <code>{r['source_pins'][key][1]}</code>；")
    out.append("</p>")
    out.append(
        "<p>100µs采样，源描述四段各2s Rsc；相对已记录检测时间分段，非独立实测切换时刻。"
        "仅未补偿 [6.25,6.85)s 训练；[7.05,7.65)s 两支留出以及前三阶段反例冻结。"
        "窗口浮点边界可能令早期索引差1，以实际存储索引为准。"
        "全记录sin/cos存在零范数，事后条件域内范数误差小于1.67e−7。</p>"
    )
    out.append(
        "<p>有效 f[k+1]=a·f[k]+b·v[k−lag]+c；v为记录的发出dq电压投影，非端子实测。"
        "0/1拍只按训练RMS选；不是物理延迟、实际Rsc、独立热辨识。"
        "秩3，缩放SVD对独立QR、288个编译器标量映射核验，不是原控制器。</p>"
        "<table><thead><tr><th>训练支路</th><th>a</th><th>b(A/V)</th><th>c(A)</th>"
        "<th>RMS(A)</th><th>缩放条件数</th><th>秩</th></tr></thead><tbody>"
    )
    for q in r["train_candidates"] + r["train_no_bias"]:
        mark = "仿射" if q["affine"] else "无截距"
        out.append(
            f"<tr><td>{mark}/lag{q['lag']}</td><td>{q['a']:.6f}</td>"
            f"<td>{q['b_a_per_v']:.6f}</td><td>{q['c_a']:.6f}</td>"
            f"<td>{q['train_rms_a']:.6f}</td><td>{q['scaled_condition']:.4f}</td>"
            f"<td>{q['rank']}</td></tr>"
        )
    out.append(
        f"</tbody></table><p>训练选择lag1但仅改善{r['train_delay_difference_percent']:.4f}%；"
        "补偿最严重段留出中lag0反而稍好；无法辨认真实PWM延迟。</p>"
        "<table><thead><tr><th>支路/相对窗口(s)</th><th>行数</th><th>所选一步RMS A</th>"
        "<th>持久性</th><th>该段印刷Rsc lag0/1</th><th>所选一步偏差 A</th>"
        "<th>条件强制重放 RMS A</th></tr></thead><tbody>"
    )
    for w in r["windows"]:
        lo, hi = w["relative_bounds_s"]
        stage = int(lo // 2) + 1
        scores = w["scores"]
        selected = scores["selected_affine"]["one_step"]
        baseline = scores["persistence"]["one_step"]["rms_a"]
        bad = "（劣于持久性）" if selected["rms_a"] > baseline else ""
        a, b = (scores[f"printed_{stage}_lag{lag}"]["one_step"]["rms_a"] for lag in (0, 1))
        out.append(
            f"<tr><td>{_h(w['run'])}/{_h(w['split'])} [{lo},{hi})</td><td>{w['rows']}</td>"
            f"<td>{selected['rms_a']:.6f}{bad}</td><td>{baseline:.6f}</td>"
            f"<td>{a:.6f}/{b:.6f}</td><td>{selected['bias_a']:.6f}</td>"
            f"<td>{scores['selected_affine']['forced']['rms_a']:.6f}</td></tr>"
        )
    out.append(
        "</tbody></table><p>早期两段拟合不迁移，第三段也弱于对应印刷系数lag1；"
        "条件强制重放仅初值来自测量，后续仍供应记录的发出电压，并非闭环预测。"
        "原聚合残差lag统计是未中心化 dot(e[:-1],e[1:])/dot(e,e)，非Pearson或中心ACF。"
        "不提升论文数值、实际Rsc、真实电压时延、独立热或硬件验收。</p></section>"
    )
    return "".join(out)
