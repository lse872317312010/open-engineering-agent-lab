"""Private numerical-only Liu train/heldout reciprocal thermal model witness."""

import json
from pathlib import Path

import numpy as np

from benchmarks import liu_lptn_holdout as b
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import require

DOI = b.source.DOI.lower()
RESULT_SHA = "9cc752e893d92c52a86cddf940f2a4921ecf499dade48b13940e807449f6b9fc"
CODE_SHA = "bc5b53278b06757bd287b48c029578dd15552ed421842b2971c4d1c28f91406d"
ROW_SHA = "19fb060a2226bdee56f097936ff330c53e0b3f31b58e9bc93c4fedf6ed814fe9"


def load_liu_lptn_holdout_projection(
    result_path, result_sha, source_root, prior_result, manifest_row
):
    require(result_sha == RESULT_SHA, "reviewed Liu holdout result required")
    require(document_hash(manifest_row) == ROW_SHA, "canonical Liu source row differs")
    b.exact(b.__file__, CODE_SHA)
    b.exact(b.source.__file__, b.PRIOR_CODE)
    b.exact(prior_result, b.PRIOR_RESULT)
    b.source.source_identity(Path(source_root).absolute())
    raw = b.exact(result_path, RESULT_SHA).read_bytes()
    x = json.loads(raw)
    require(b.canonical(x) == raw, "noncanonical Liu holdout")
    require(
        x["doi"].lower() == DOI
        and x["commit"] == b.source.COMMIT
        and x["repo"] == b.source.REPO
        and x["assets"] == {k: v[2] for k, v in b.source.PINS.items()}
        and x["prior_code_sha"] == b.PRIOR_CODE
        and x["prior_result_sha"] == b.PRIOR_RESULT
        and x["train"] == list(b.TRAIN)
        and x["test"] == list(b.TEST)
        and x["excluded"] == list(b.EXCLUDED)
        and x["source_dt_assumed_s"] == 1.0
        and x["window_samples"] == b.WINDOW
        and x["bounds"] == [b.LOW, b.HIGH]
        and x["fit_names"] == list(b.NAMES)
        and x["freeze_sha"] == b.sha(b.canonical(x["fit_multipliers"]))
        and all(
            x[k] is False
            for k in (
                "source_vor_bytes_recovered",
                "source_clock_timestamp_available",
                "source_lstm_weights_recovered",
                "heldout_fit_or_selection",
                "original_closed_loop_acceptance",
                "independent_hardware_acceptance",
            )
        ),
        "Liu holdout source/split scope differs",
    )
    t = x["training"]
    require(
        x["train_rows"] == 81149
        and t["windows"] == 1348
        and t["remainder_intervals"] == 256
        and t["rank"] == 7
        and 428 < t["condition"] < 429
        and t["active_bounds"] == [0, 0, 0, 1, 0, 0, 0]
        and t["fitted_rms_C"] < t["original_rms_C"]
        and len(x["fit_multipliers"]) == 7
        and all(0.25 <= v <= 4 for v in x["fit_multipliers"]),
        "Liu fitted training summary differs",
    )
    require(
        [r["profile"] for r in x["rows"]] == [6, 15],
        "Liu holdout profile order differs",
    )
    total = 0
    for r in x["rows"]:
        require(
            r["fitted_window_rms_C"] < r["original_window_rms_C"],
            "window adverse result differs",
        )
        a, f, n = [
            np.array(r[k]["rmse_C"])
            for k in ("original", "fitted", "fitted_duplicate_d")
        ]
        require(
            bool(np.all(f > a) if r["profile"] == 6 else np.all(f < a))
            and bool(np.all(n > f)),
            "Liu rollout adverse result differs",
        )
        for k in ("original", "fitted", "fitted_duplicate_d"):
            z = r[k]
            require(
                z["ticks"] == z["samples"] - 1
                and z["samples"] == ({6: 3779, 15: 4568}[r["profile"]])
                and z["max_native_reference_C"] < 1e-12
                and z["max_energy_residual_W"] < 1e-10
                and all(
                    len(z[n]) == 3 and np.all(np.isfinite(z[n]))
                    for n in ("rmse_C", "mae_C", "max_abs_C", "terminal_error_C")
                ),
                "Liu rollout numerical scope differs",
            )
            total += z["ticks"]
    require(total == 25035, "Liu native count differs")
    return {"report": x}


def render_local_liu_lptn_holdout(p):
    x = p["report"]
    t = x["training"]
    rows = []
    labels = {
        "original": "源固定",
        "fitted": "训练限定拟合",
        "fitted_duplicate_d": "冻结拟合/重复 d 负证",
    }
    for r in x["rows"]:
        for k, label in labels.items():
            a = r[k]
            rms = "/".join(f"{v:.6f}" for v in a["rmse_C"])
            mx = "/".join(f"{v:.6f}" for v in a["max_abs_C"])
            rows.append(
                f"<tr><td>{r['profile']}</td><td>{label}</td><td>{a['ticks']}</td>"
                f"<td>{rms}</td><td>{mx}</td></tr>"
            )
    multipliers = "/".join(f"{v:.6f}" for v in x["fit_multipliers"])
    window = "；".join(
        f"{r['profile']}: {r['original_window_rms_C']:.6f}→{r['fitted_window_rms_C']:.6f} °C"
        for r in x["rows"]
    )
    return (
        '<section class="paper-evidence"><h4>Liu 三节点热网络：训练限定拟合与实测留出反例</h4>'
        "<p>原作者软件仓库固定 Git 版本，20 个文件精确核验；独立数据许可未确认，"
        "不公开原件。VOR 和 LSTM 权重未获得，1 s 仅源程序假设，未独立取得采样时钟。"
        "固定13训练组、6/15留出、14排除，81149 训练行，1348 个互不重叠60步窗口、"
        "256 尾部间隔不进入拟合。旧模型拓扑与容量不变，7 个正乘数训练冻结；"
        "内部导热链接双向相同。没有测试组重拟合或选择。</p>"
        f"<p>乘数 GW/GC/GSR/GRA/PW/PS/PR：{multipliers}；矩阵秩7、条件数{t['condition']:.3f}，"
        "转子-环境乘数触及上限4，不能视为物理参数辨识。"
        f"训练实测起点窗口增量 RMS {t['original_rms_C']:.6f}→{t['fitted_rms_C']:.6f} °C；"
        f"留出窗口 RMS {window}。窗口使用真实温度起点，不能替代完整递推。</p>"
        "<table><thead><tr><th>留出</th><th>分支</th><th>原生步</th>"
        "<th>绕组/定子/转子 RMSE °C</th><th>三节点最大绝对误差 °C</th>"
        "</tr></thead><tbody>" + "".join(rows) + "</tbody></table>"
        "<p>完整递推留出6三节点均变差，留出15均改善；冻结重复 d 负证均变差，"
        "留出15绕组最大14.160°C。25035 个原生步独立热流核对差≤3.59e−15°C，"
        "能量残差≤9.1e−13 W。仅初始温度及外部记录输入，无作者网络训练或权重复现，"
        "未独立硬件验证、未整篇科学验收；既有源诊断保留。</p></section>"
    )
