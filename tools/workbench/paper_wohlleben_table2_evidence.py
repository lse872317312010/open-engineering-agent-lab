"""Exact private original Wohlleben angle metric diagnostic, no trace or replay."""

import json
from pathlib import Path

from benchmarks import frontier_wohlleben_fourbar as prior
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1002/pamm.202400027"
ROW_SHA = "fbb346f40d719ca1cddd5bda63660fb77ee344a1f398b594dbfc282d46a2eaea"
MANIFEST_SHA = "eafc8d32b9dd875e901b3fb698c4aa1b9928961821396173c4e0b50dd8e60c98"
RESULT_SHA = "8b15f6e020ca577a6c964eb735790f142d0b8847cbfb0a2a10fa9156cfb23d14"
RESULT_BYTES = 131826
CODE_SHA = "0bfc39d2914400a89c22cbd4028d3422e5ea58200f552202c24d59393a712ffd"
ENTRY = "benchmarks/wohlleben_table2_angles.py"
PDF_SHA = "4dbf68c5da43203b332cd8ed235479b260cc9a3753a55ed109e6bc894e09b7db"
META_SHA = "e78997e9a23f3e5b2c57c8395fe0c39e58d56eef32c1422c8b217a0b991311f3"
PINS = {
    "benchmarks/frontier_wohlleben_fourbar.py": (
        "4f2661432dfeb4524ec44ab5478e8a8f2ceec6946434b3c0524b5d576b76edfb"
    ),
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
}


def _aggregate(r):
    require(
        r["doi"] == DOI
        and r["source_pdf_sha256"] == PDF_SHA
        and r["source_metadata_sha256"] == META_SHA
        and r["source_assets"] == {k: list(v) for k, v in prior.PINS.items()}
        and r["runner_sha256"] == CODE_SHA
        and r["code_dependencies"] == PINS
        and r["runtime"] == {"numpy": "2.3.5", "pymupdf": "1.26.6"}
        and r["display_margins_pt"] == [0.05, 0.25, 0.5]
        and all(
            r[k] is False
            for k in (
                "source_sample_clock_verified",
                "original_GPR_verified",
                "source_membership_verified",
                "original_scientific_acceptance",
                "hardware_acceptance",
            )
        )
        and sum(
            x["rows"]
            for f in r["source_log_timing_and_schedule"].values()
            for g in f.values()
            for x in g
        )
        == 149963,
        "Wohlleben reviewed source or scope differs",
    )
    cases = r["cases"]
    require(
        [(c["figure"], c["training"], c["test"], c["method"]) for c in cases]
        == [
            (f, a, b, m)
            for f, a, b in (
                (6, "Stair", "Stair"),
                (7, "Sine", "Sine"),
                (8, "Sine", "Stair"),
                (9, "Stair", "Sine"),
            )
            for m in ("continuous", "discrete")
        ]
        and [c["table2_printed_RMSE_rad"] for c in cases]
        == [0.3237, 0.6083, 0.8722, 1.6173, 2.1691, 0.4134, 1.4442, 2.1122]
        and cases[0]["text_printed_RMSE_rad"] == 0.3236
        and not cases[2]["source_display"]["Table2_in_display_intervals"][0]["pooled"]
        and all(c["source_display"]["Table2_in_display_intervals"][0]["mean_rep"] for c in cases),
        "Wohlleben metric and negative comparison differs",
    )
    rows = []
    for c in cases:
        s = c["source_display"]
        a = c["exact_raw_comparison"]
        v = a["variants"]
        h = v["honey_unwrapped_absolute"]
        require(
            c["source_grid_count"] == (401 if c["test"] == "Stair" else 598)
            and a["grid_count"] == (399 if c["test"] == "Stair" else 597)
            and a["window_s"] == [0.1, 39.9 if c["test"] == "Stair" else 59.7]
            and abs(s["mean_rep_RMSE_rad"] - c["table2_printed_RMSE_rad"]) < 0.0003
            and s["independent_RMS_error_rad"] < 1e-12
            and h["minimum_RMSE_rad"] < 0.055
            and h["permutations"][0]["candidate_order"] == [0, 1, 2]
            and h["permutations"][0]["pooled_RMSE_rad"] == h["minimum_RMSE_rad"]
            and all(len(x["permutations"]) == 6 for x in v.values())
            and v["empty_unwrapped_absolute"]["minimum_RMSE_rad"] > 15
            and v["honey_wrapped_wrong"]["minimum_RMSE_rad"] > 20,
            "Wohlleben exact range or source pairing differs",
        )
        rows.append(
            dict(
                figure=c["figure"],
                training=c["training"],
                test=c["test"],
                method=c["method"],
                table=c["table2_printed_RMSE_rad"],
                mean=s["mean_rep_RMSE_rad"],
                pooled=s["pooled_RMSE_rad"],
                interval=s["RMSE_display_intervals_rad"][0]["mean_rep"],
                abs_mean_end=s["endpoint_absolute_mean_rad"],
                mean_abs_end=s["endpoint_mean_absolute_rad"],
                text_end=c["text_printed_endpoint_rad"],
                raw_gray=h["minimum_RMSE_rad"],
                raw_relative=v["honey_unwrapped_relative_first"]["minimum_RMSE_rad"],
                raw_empty=v["empty_unwrapped_absolute"]["minimum_RMSE_rad"],
                raw_wrapped=v["honey_wrapped_wrong"]["minimum_RMSE_rad"],
                raw_model=h["model_vs_raw"]["mean_rep_RMSE_rad"],
            )
        )
    return rows


def load_wohlleben_table2_projection(
    result_path, result_sha, source_root, catalog_row, manifest_row
):
    require(
        type(catalog_row) is dict
        and document_hash(catalog_row) == ROW_SHA
        and type(manifest_row) is dict
        and document_hash(manifest_row) == MANIFEST_SHA,
        "canonical Wohlleben catalog or manifest differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Wohlleben Table2 aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(
        len(raw) == RESULT_BYTES and _digest(raw) == RESULT_SHA,
        "Wohlleben Table2 aggregate differs",
    )
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Wohlleben Table2 aggregate",
    )
    for name, digest in (PINS | {ENTRY: CODE_SHA}).items():
        require(
            _digest(_file(ROOT, name).read_bytes()) == digest, "Wohlleben exact code pin differs"
        )
    root = Path(source_root).absolute()
    require(root.resolve() == root and root.is_dir(), "canonical private Wohlleben source required")
    prior.source_identity(root)  # identity only, not model execution or raw parsing.
    return _aggregate(r)


def render_local_wohlleben_table2(rows):
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="wohlleben-table2">',
        "<h4>Wohlleben · Table2 与 Figs6–9 原文角度RMSE、实际同工况记录</h4>",
        "<p>精确VOR（CC BY-NC）及DaRUS V1数据（CC BY 4.0）身份核验，"
        "12份原始记录149,963行、2份电流目标计划；实测中位间隔4ms，"
        "±12ms目标阶跃邻域外最大差0.010001mA。仅原图上方角度面板，"
        "非速度/加速度。灰三条测量路径、红虚线连续模型、蓝虚线离散模型；"
        "固定0.1s几何网格覆盖Stair0 0–40s（401点）、"
        "Sine0 0–59.7s（598点）。原始作者模型输出和时间采样钟未知。"
        "三档水平/垂直显示敏感度±0.05、±0.25、±0.5 PDF点，"
        "最后一档再加纵向半线宽；虚线空隙和重叠按几何路径。"
        "不是置信区间，也不代表原始作者取样。</p>",
        f"<p>运行器 <code>{CODE_SHA}</code><br>冻结聚合 <code>{RESULT_SHA}</code></p>",
        "<p>8项中心逐测量RMSE均值与Table2最大差0.000283rad，"
        "均落在最窄几何敏感度内，但不保证四位小数完全一致。"
        "Stair同族连续正文0.3236、Table2 0.3237保留。"
        "Sine同族连续 pooled RMSE 0.999586 vs 0.8722，"
        "超出0.05pt pooled 区间[0.889751,1.122056]，宽区间包含；"
        "不裁定作者错误，区分统计聚合口径。</p>",
        "<table><thead><tr><th>Fig训练→测试 /模型</th><th>Table2 rad</th>"
        "<th>逐记录RMSE均值</th><th>pooled RMS</th><th>0.05pt均值区间</th>"
        "</tr></thead><tbody>",
    ]
    for a in rows:
        lo, hi = a["interval"]
        parts.append(
            f"<tr><td>{a['figure']} {a['training']}→{a['test']} / {a['method']}</td>"
            f"<td>{a['table']:.4f}</td><td>{a['mean']:.6f}</td><td>{a['pooled']:.6f}</td>"
            f"<td>[{lo:.6f}, {hi:.6f}]</td></tr>"
        )
    parts.append(
        "</tbody></table><h5>末端偏差口径</h5><p>绝对均值与绝对值均值不同；"
        "Fig8离散0.0863 vs 0.3978rad（正文0.08），"
        "Fig9连续0.7191 vs 0.7515rad（正文0.7195），"
        "Fig9离散几何2.6753rad vs正文2.5918rad，保留差异。</p>"
        "<h5>实际源日志共同支撑窗口</h5><p>Stair0 0.1–39.9s（399点），"
        "Sine0 0.1–59.7s（597点），不外推原始记录端点。"
        "三份honey与三份empty各六种顺序、绝对解包角与减首值候选；"
        "错误的未解包角作负例，不优化任何偏移或重新配准。"
        "八组honey绝对解包角的最小差均为原序号顺序；"
        "这仅确认与源图几何接近，未确认作者训练成员、时间配对或预处理。"
        "不展示原始记录或任何曲线。</p>"
        "<table><thead><tr><th>Fig /模型</th><th>honey图/原始最小RMS</th>"
        "<th>减首值角最小RMS</th><th>错误empty</th><th>错误未解包</th>"
        "<th>模型/honey逐记录RMSE均值</th></tr></thead><tbody>"
    )
    for a in rows:
        parts.append(
            f"<tr><td>{a['figure']} / {a['method']}</td><td>{a['raw_gray']:.6f}</td>"
            f"<td>{a['raw_relative']:.6f}</td><td>{a['raw_empty']:.6f}</td>"
            f"<td>{a['raw_wrapped']:.6f}</td><td>{a['raw_model']:.6f}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>全部单位rad。仅论文显示与同工况实测的源诊断；"
        "没有重新运行作者Neweul/GPR、原生控制器或独立硬件；"
        "不改变既有目录与论文正式验收状态。</p></section>"
    )
    return "".join(parts)
