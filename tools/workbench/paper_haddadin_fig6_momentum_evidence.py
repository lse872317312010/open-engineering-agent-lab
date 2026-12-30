"""Operator-local source-bound classic Haddadin Fig6 aggregate only."""

# ruff: noqa: E501
import io
import json
import zipfile
from pathlib import Path

from benchmarks import classic_haddadin_fig6_momentum as m
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import require

ROOT = Path(__file__).resolve().parents[2]
DOI = m.DOI
ROW_SHA = "afd260ee92ff48ce7ab5cceb3e3cf2ed5c0efc380232d187d9b94d53495d4fd4"
RESULT_SHA = "42d7f352568ec362e96706dc9236f03a5afd3450d4d4ddf40bf162626e3a7164"
CODE_SHA = "74e7fd6d45dc93aa02984388d0497319356acb0f80ad958293f2be523c996043"
BRANCHES = (
    ("source_gain_150", "源规定KO150"),
    ("wrong_gain_15", "错误增益15（非顶部速度观测器）"),
    ("wrong_sign", "反号"),
    ("two_ms_late_input", "输入迟2ms"),
    ("conditional_disturbance_half_Nm", "假设附加0.5Nm扰动"),
)


def load_haddadin_fig6_momentum_projection(result_path, result_sha, archive_path, historical_row):
    require(
        type(historical_row) is dict
        and historical_row.get("id") == "8.1"
        and historical_row.get("source_artifact_sha256") == m.PDF[1]
        and document_hash(historical_row) == ROW_SHA,
        "canonical Haddadin classic 8.1 row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Haddadin Fig6 aggregate required")
    require(
        m.sha(Path(m.__file__).read_bytes()) == CODE_SHA
        and m.sha((ROOT / "src/oeal/multiphysics.py").read_bytes()) == m.CORE,
        "reviewed Haddadin runner/core differs",
    )
    raw = m.exact(result_path, (7025, RESULT_SHA))
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["schema"] == "oeal.classic-haddadin-fig6-momentum/1"
        and r["doi"] == DOI
        and r["archive_sha256"] == m.ARCHIVE[1]
        and r["pdf_sha256"] == m.PDF[1]
        and r["runner_sha256"] == CODE_SHA
        and r["native_core_sha256"] == m.CORE
        and all(
            r[k] is False
            for k in (
                "raw_graph_reconstructed",
                "original_signal_samples_available",
                "actual_robot_dynamics_known",
                "actual_velocity_observer_reproduced",
                "physical_safety_acceptance",
                "hardware_acceptance",
                "scientific_acceptance",
                "source_redistribution_license_confirmed",
            )
        ),
        "reviewed Haddadin scope differs",
    )
    # Original private source identity only; no vector extraction, source model, or fit.
    with zipfile.ZipFile(io.BytesIO(m.exact(archive_path, m.ARCHIVE))) as z:
        require(z.namelist().count(m.MEMBER) == 1, "reviewed Haddadin archive member differs")
        pdf = z.read(m.MEMBER)
    require((len(pdf), m.sha(pdf)) == m.PDF, "reviewed Haddadin source member differs")
    require(
        [p["t_ms"] for p in r["selected_display_samples"]] == list(m.SAMPLES_MS)
        and r["comparisons"] == 34
        and [r["outcomes"][k]["overlap_count"] for k, _ in BRANCHES] == [34, 4, 10, 16, 2]
        and max(v["max_native_reference_error_Nm"] for v in r["outcomes"].values()) < 1e-8,
        "reviewed Haddadin sample inventory differs",
    )
    return r


def render_local_haddadin_fig6_momentum(r):
    e = r["displayed_input_edge_times_ms"]
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="haddadin-fig6-momentum">',
        "<h4>Haddadin 经典8.1 · Fig.6 动量观测器源显示局部比较</h4>",
        "<p>作者实验室公开论文副本21页，未确认具体再分发许可。锁定本地ZIP与PDF成员；不分发或重构图像、不生成栅格。保留经典线作用几何和1800原生记录，非本次重跑。</p>",
        f"<p>聚合 <code>{RESULT_SHA}</code>；原文 <code>{m.PDF[1]}</code>；运行器 <code>{CODE_SHA}</code>。</p>",
        "<p>Eq47–48理想动量残差一阶模型 ṙ=KO(τext−r)，准确M/β模型为条件。Fig6底部KO=150 s⁻¹；红/蓝为两个初始构型的显示区间。KO=15仅本次错误增益反例，绝非顶部Eq41非线性速度观测器复现。</p>",
        f"<p>灰线0↔10Nm输入按显示边沿有限直线斜坡：{e[0]:.5f}–{e[1]:.5f}ms、{e[2]:.5f}–{e[3]:.5f}ms；不是作者采集或切换时钟。局部横向半孔径{r['display_time_half_aperture_ms']:.5f}ms，边缘线宽和刻度残差形成显示区间，不是仪器误差或置信区间。</p>",
        "<p>17个预定时刻×两支34次区间比较（下表6个选定时间点），无拟合、无真实波形恢复。</p>",
        "<table><thead><tr><th>时间ms</th><th>红显示区间Nm</th><th>蓝显示区间Nm</th><th>条件KO150解析Nm</th></tr></thead><tbody>",
    ]
    for p in r["selected_display_samples"]:
        if p["t_ms"] in (12, 20, 45, 84, 94, 125):
            red, blue = p["red_Nm"], p["blue_Nm"]
            parts.append(
                f"<tr><td>{p['t_ms']}</td><td>[{red[0]:.4f}, {red[1]:.4f}]</td><td>[{blue[0]:.4f}, {blue[1]:.4f}]</td><td>{p['conditional_exact_Nm']:.4f}</td></tr>"
            )
    parts += [
        "</tbody></table>",
        "<table><thead><tr><th>条件支路</th><th>显示区间内 / 34</th><th>最大超出区间 Nm</th><th>独立解析/RK4最大差 Nm</th></tr></thead><tbody>",
    ]
    for key, label in BRANCHES:
        v = r["outcomes"][key]
        parts.append(
            f"<tr><td>{label}</td><td>{v['overlap_count']}/34</td><td>{v['max_outside_display_Nm']:.6f}</td><td>{v['max_native_reference_error_Nm']:.3e}</td></tr>"
        )
    parts += [
        "</tbody></table><p>误差为图示区间比较，不是作者真实波形残差。附加扰动非真实摩擦辨识；原机器人耦合M(q)、状态/传感器及原始输入时序未知，不推断实际碰撞力、检测性能、完整机器人、安全或硬件验收，不晋升科学状态。</p></section>",
    ]
    return "".join(parts)
