"""Private opt-in Pozo v1 normalized clock evidence; no canonical scope change."""

import json
import math
from pathlib import Path

from benchmarks import pozo_clock_bounds as b
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import require

DOI = b.DOI
RESULT_SHA = "8088a8903b2060e9a236b215c80edd89728a22cfc9eacb28485b3821ea385f29"
CODE_SHA = "409347279a9d7d098e8ef8f1276bf587fb6c1db9def77287787e6128ca46d1e5"
ROW_SHA = "ffeca169c393da3154dec9948aa858a74873fb000c07835b82432394d14a0b3b"


def load_pozo_clock_bound_projection(result_path, result_sha, pdf_path, manifest_row):
    require(result_sha == RESULT_SHA, "reviewed Pozo clock result required")
    require(document_hash(manifest_row) == ROW_SHA, "canonical Pozo manifest identity differs")
    require(b.sha(Path(b.__file__).read_bytes()) == CODE_SHA, "reviewed Pozo runner differs")
    b.check_runtime()
    b.exact_pdf(Path(pdf_path).absolute())
    p = Path(result_path).absolute()
    require(
        p.resolve() == p and p.is_file() and p.stat().st_size == 50552,
        "exact unlinked Pozo result required",
    )
    raw = p.read_bytes()
    require(b.sha(raw) == RESULT_SHA, "reviewed Pozo result digest differs")
    r = json.loads(raw)
    require(
        b.encode(r) == raw
        and r["schema"] == "oeal.pozo-v1-clock-bound/1"
        and r["doi"] == DOI
        and r["version"] == "v1"
        and (r["source_sha"], r["source_bytes"], r["source_text_sha"])
        == (b.PDF_SHA, b.PDF_SIZE, b.TEXT_SHA)
        and r["runner_sha"] == CODE_SHA
        and r["runtime_pins"] == b.PINS
        and r["rights"] == "arXiv nonexclusive distribution license to arXiv; local source only"
        and all(
            r[k] is False
            for k in (
                "prior_dynamic_replayed",
                "actual_spectral_support_known",
                "actual_torque_ripple_verified",
                "author_closed_loop_verified",
                "hardware_acceptance",
            )
        ),
        "Pozo source or result scope differs",
    )
    fig = r["fig3"]
    q = r["frequency"][3]
    require(
        fig["figure2_raster_not_read"] is True
        and fig["source_figure_reconstructed"] is False
        and len(fig["rows"]) == 78
        and all(x["overlap"] is True for x in fig["rows"])
        and [
            sum(x["kind"] == k for x in fig["rows"])
            for k in ("rl", "bandwidth", "acquisition", "park")
        ]
        == [6, 24, 24, 24]
        and len(r["table"]) == 32
        and sum(not x["equality_admitted_by_individual_inequalities"] for x in r["table"]) == 20
        and len(r["frequency"]) == 6
        and math.isclose(q["delay_ts"], 2.0)
        and math.isclose(q["literal_eq30_delay_ts"], 1.0)
        and r["monotonic_clock_ratio"] > 12.0
        and r["normalized_compiler"]["compiled_ticks"] == 384
        and r["normalized_compiler"]["max_phasor_error"] < 1e-12,
        "reviewed Pozo numeric evidence differs",
    )
    return r


def render_local_pozo_clock_bound(r):
    rows = "".join(
        f"<tr><td>{q['omega'] / math.pi:.6f}π</td>"
        f"<td>{q['gain']:.6f}</td><td>{q['phase_deg']:.3f}°</td>"
        f"<td>{q['literal_eq30_phase_deg']:.3f}°</td>"
        f"<td>{q['delay_ts']:.6f}</td><td>{q['literal_eq30_delay_ts']:.6f}</td></tr>"
        for q in r["frequency"]
    )
    return (
        '<section class="local-paper-evidence" data-local-evidence="pozo-clock-bound">'
        '<h4>Pozo Fortunić v1：归一化频响与采样下界</h4>'
        "<p>arXiv:2608.14937v1（2026-08-14），原始9页PDF精确锁定；"
        "官方版本记录仅v1，arXiv非独占分发许可并非通用CC许可。"
        "独立源锁，不修改既有目录证据等级。</p>"
        "<p>仅以式(26)二阶归一化传递函数作为条件数学目标；不证明式(19)–(25)推导或原完整控制器。"
        f"经OEAL通用标量编译器384次实部/虚部递推与独立复频响比较，最大差"
        f"{r['normalized_compiler']['max_phasor_error']:.3e}。旧72轨迹未重跑。</p>"
        "<table><thead><tr><th>归一化角带宽</th><th>增益</th><th>复频响相位</th>"
        "<th>式(30)字面atan</th><th>等效延迟/Ts</th><th>字面延迟/Ts</th></tr></thead><tbody>"
        + rows
        + "</tbody></table>"
        "<p>π/6处真实相位−105°、延迟2Ts；字面atan为−75°、1Ts，保留符号/象限失配。"
        "12倍带宽采样仅是该数学目标的2Ts边界；"
        f"单调增益≤1/4要求约{r['monotonic_clock_ratio']:.5f}倍，无共振峰条件≤1/3另计。"
        "式(32)/(35)为严格不等式，式(40)非严格；32个条件中20个在式(41)最大值等号处不满足，"
        "下一整数频率仅为保守候选，非硬件时钟配置。</p>"
        "<p>图3双对数坐标原生矢量抽查：额定速度归一化0.25/0.5/1，"
        "78/78线宽不确定区间与条件公式相交（RL 6、带宽24、采集24、Park 24）；"
        "重叠路径保留，非独立试验。区间来自显示线条，全线宽加0.5点，不代表测量误差。"
        "图2栅格未提取或重绘，不展示原图或逐点坐标。</p>"
        "<p>原作者实际采样频谱、抗混叠、转矩纹波、角度/时序和原始实验未确认；"
        "带宽不等于原始信号频谱支撑。此条件性设计界验证不等于完整闭环、作者实验数值或独立硬件验收。"
        "</p></section>"
    )
