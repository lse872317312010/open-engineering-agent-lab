"""Private source-locked Zhou Fig17 aggregate; no source decoder or replay."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = "10.3390/wevj12010017"
ROW_SHA = "fdce0a20ff256c185798c1f14ccd6dfbaae8080091d4c350da632e3e85994f4a"
MANIFEST_SHA = "c066d5acb705358a109cba95a5839d27e229be017860fd5a23bf24fc9fbb596c"
RESULT_SHA = "28dcdb7216e3b7822598106a63d3321bd86d4dda5db0ebda3445ff1bfd2385d6"
CODE_SHA = "a37b46cd3d8010b6294eb6e6e84c31c46cd76be825e29ca5d8552191248b84e0"
PDF_SHA = "5584272594e3bb8a8bfe24e638a898be18e065289a71a23fbbd0316488d7be6c"
TEXT_SHA = "1a031abc980e17bfa1e9819c4dfcc47b022032480d34c42d8119e279229f8c10"
ROOT = Path(__file__).resolve().parents[2]
ENTRY = "benchmarks/zhou_czd_fig17_step.py"
PINS = {
    "benchmarks/frontier_zhou_dp_czd.py": "82b718d429fde899e720d8da93fc19bf76e6f5b47dadc53fbbac7b91e17e2c3d",  # noqa: E501
    "benchmarks/qu_source_feedforward.py": "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f",  # noqa: E501
    "src/oeal/algorithm_model.py": "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",  # noqa: E501
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}


def validate(r):
    require(
        r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["source_text_sha256"] == TEXT_SHA
        and r["runner_sha256"] == CODE_SHA
        and r["dependency_sha256"] == PINS
        and r["source_raw_rows"] == 0
        and r["source_full_controller"] is False
        and r["source_original_numerical_acceptance"] is False
        and r["independent_hardware_acceptance"] is False,
        "Zhou Fig17 identity or scope differs",
    )
    s = r["source_fig17"]
    require(
        s["rpm"] == 200
        and s["q_response_a"] == [1.2, 2.9]
        and s["printed_ripple_a"] == [[0.30, 0.95], [0.21, 0.09]]
        and s["printed_decrease_wording"] is True
        and s["original_metric_definition_known"] is False
        and s["current_sampling_epoch_known"] is False
        and s["original_switching_hz"] == 12000
        and [x["label"] for x in s["display"]]
        == ["FOC_DM", "FOC_DP", "predictive_DM", "predictive_DP"],
        "Zhou Fig17 original source scope differs",
    )
    n = r["native"]
    rows = n["rows"]
    require(
        n["holds"] == 43200
        and n["substeps"] == 345600
        and n["cycle_holds"] == 900
        and n["sample_clock_s"] == 1 / 12000
        and n["source_table_rounded_s"] == 83.3e-6
        and n["conditional_step_s"] == 0.15
        and n["source_step_time_known"] is False
        and n["conditional_clock_overrides_algebra_ts_input_only"] is True
        and n["source_angular_speed_actual_trajectory"] is False
        and [(x["branch"], x["threshold_a"], x["sign_noise_a"]) for x in rows]
        == [
            ("DM_issued", 0.1, 0.08),
            ("DP_issued", 0.1, 0.08),
            ("DP_actual_oracle", 0.1, 0.08),
            ("DP_stale_angle", 0.1, 0.08),
            ("DP_issued", 0.05, 0.08),
            ("DP_issued", 0.2, 0.08),
            ("DM_issued", 0.1, 0.0),
            ("DP_issued", 0.1, 0.0),
        ]
        and all(
            x["holds"] == 5400
            and x["region_counts"] == [900, 900, 1800]
            and x["native_reference_max_a"] < 2e-11
            and x["voltage_caps"] == 2
            and x["applied_over_linear_circle"] == 2
            for x in rows
        )
        and [x["conditional_rated_3a_peak_excess"] for x in rows]
        == [3597, 3597, 0, 3597, 3597, 3597, 3597, 3597],
        "Zhou Fig17 native count, clock or port scope differs",
    )
    require(
        rows[1]["early"]["id_peak_to_peak_a"] < rows[0]["early"]["id_peak_to_peak_a"]
        and all(
            rows[1][w]["dq_tracking_rms_a"] > rows[0][w]["dq_tracking_rms_a"]
            and rows[1][w]["phase_a"]["thd_2_20_percent"]
            > rows[0][w]["phase_a"]["thd_2_20_percent"]
            for w in ("early", "late")
        )
        and rows[2]["late"]["dq_tracking_rms_a"] < 0.01
        and rows[3]["late"] == rows[1]["late"]
        and rows[7]["late"]["dq_tracking_rms_a"] > rows[6]["late"]["dq_tracking_rms_a"],
        "Zhou Fig17 adverse scope differs",
    )


def load_zhou_czd_fig17_projection(result_path, result_sha, pdf_path, row, manifest):
    require(
        type(row) is dict
        and document_hash(row) == ROW_SHA
        and type(manifest) is dict
        and document_hash(manifest) == MANIFEST_SHA,
        "canonical Zhou Fig17 row or manifest differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Zhou Fig17 result required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 28460 and _digest(raw) == RESULT_SHA, "Zhou Fig17 aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Zhou Fig17 aggregate",
    )
    validate(r)
    p = Path(pdf_path).absolute()
    require(
        p.resolve() == p and p.is_file() and p.stat().st_size == 7566034,
        "exact unlinked Zhou Fig17 publisher PDF required",
    )
    pdf = p.read_bytes()
    require(
        len(pdf) == 7566034 and pdf.startswith(b"%PDF-") and _digest(pdf) == PDF_SHA,
        "Zhou Fig17 publisher PDF identity differs",
    )
    for rel, digest in (PINS | {ENTRY: CODE_SHA}).items():
        require(_digest(_file(ROOT, rel).read_bytes()) == digest, "Zhou Fig17 runner/core differs")
    return r


def table(headers, rows):
    out = ["<table><thead><tr>"]
    out.extend(f"<th>{_h(x)}</th>" for x in headers)
    out.append("</tr></thead><tbody>")
    for row in rows:
        out.append("<tr>")
        out.extend(f"<td>{_h(f'{v:.7g}' if type(v) in (int, float) else v)}</td>" for v in row)
        out.append("</tr>")
    return "".join(out) + "</tbody></table>"


def interval(q):
    return f"[{q[0]:.5g}, {q[1]:.5g}]"


def render_local_zhou_czd_fig17(r):
    n = r["native"]
    rows = n["rows"]
    display = r["source_fig17"]["display"]
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="zhou-czd-fig17">',
        "<h4>Zhou DP-CZD Fig17：200 rpm 条件动态电流阶跃与过零证据</h4>",
        f"<p>原文 <code>{PDF_SHA}</code>；结果 <code>{RESULT_SHA}</code>；"
        f"运行器 <code>{CODE_SHA}</code>。</p>",
        "<p>正式版 22 页，CC BY 4.0，通用源摄取通过。原文给出负载阶跃中实际 q 电流"
        "响应约 1.2→2.9 A，不是已知电流指令。原文 FOC 称脉动从 0.30 降到 0.95 A，"
        "预测控制 0.21→0.09 A；保留字面数字及下降措辞，不改成 0.095 A。"
        "四幅图仅做既有审核的彩色可见范围：早/晚图像窗口、两色阈值、网格 ±1px、"
        "描边 ±2px；不能确定原始统计窗口、脉动定义或完整轨迹。仅显示数字区间，无原图。</p>",
        table(
            ["原文面板", "早 id 峰峰可见/A", "晚 id 峰峰可见/A", "早 iq 可见/A", "晚 iq 可见/A"],
            [
                (
                    x["label"],
                    interval(x["windows"][0]["signals"]["id_red"]["span_a"]),
                    interval(x["windows"][1]["signals"]["id_red"]["span_a"]),
                    interval(x["windows"][0]["signals"]["iq_blue"]["visible_a"]),
                    interval(x["windows"][1]["signals"]["iq_blue"]["visible_a"]),
                )
                for x in display
            ],
        ),
        "<p>FOC 早期可见 id 区间分离，晚期重叠；预测控制早晚均有重叠。"
        "0.95 A 不在这两个窗口的 id 可见跨度内，不排除原文其他窗口或定义，不推断作者错误。</p>",
        "<h5>独立条件原生结果（不是原文控制器）</h5>",
        "<p>60 V、R=1.86 Ω、L=2.8 mH、磁链 0.1091 Wb、4 极对。"
        "固定 200 rpm 理想给定，不复现实际负载转矩/速度环。原文 12 kHz 开关，表列"
        "83.3 µs；仅条件假设采样周期精确 1/12000 s，每电周期 900 拍。"
        "旧编译器周期标签仍为舍入值，代数 ts 输入显式覆盖。条件 iq* 在 0.15 s 从"
        "1.2→2.9 A、id*=0；不推断原文指令或时刻。恒定数据手册 Vdead，非实际自适应"
        "补偿/ADC/PWM。采样起点读取、实际上一拍命令保持，未来角度算下一拍极性。"
        "DP_actual_oracle 读取理想实际施加电压，真实硬件此端口未知且不可直接获得。"
        "阈值与符号通道近零噪声均为条件假设；无原文 FOC/速度环复现。</p>",
        "<p>8 分支 43,200 保持、345,600 RK4 子步；同输入独立解析端点最大误差 "
        f"{max(x['native_reference_max_a'] for x in rows):.3e} A。"
        "早窗第2电周期，晚窗末2电周期；相干采样 THD 仅2–20次谐波（不是全谱），"
        "dq RMS 对条件指令，峰峰值另列。切换首周期与稳态指标分开。</p>",
        table(
            [
                "分支",
                "阈值/A",
                "符号噪声/A",
                "早 RMS/A",
                "晚 RMS/A",
                "早 THD₂:₂₀/%",
                "晚 THD₂:₂₀/%",
                "早 id pp/A",
                "晚 id pp/A",
            ],
            [
                (
                    x["branch"],
                    x["threshold_a"],
                    x["sign_noise_a"],
                    x["early"]["dq_tracking_rms_a"],
                    x["late"]["dq_tracking_rms_a"],
                    x["early"]["phase_a"]["thd_2_20_percent"],
                    x["late"]["phase_a"]["thd_2_20_percent"],
                    x["early"]["id_peak_to_peak_a"],
                    x["late"]["id_peak_to_peak_a"],
                )
                for x in rows
            ],
        ),
        table(
            [
                "分支",
                "阈值/A",
                "符号噪声/A",
                "首周期误差峰/A",
                "峰值电流/A",
                "命令限幅",
                "施加电压超线性圆",
                "条件 >3A 端点",
                "误判相数 早/过渡/晚",
            ],
            [
                (
                    x["branch"],
                    x["threshold_a"],
                    x["sign_noise_a"],
                    x["transition_first_cycle_error_peak_a"],
                    x["peak_current_a"],
                    x["voltage_caps"],
                    x["applied_over_linear_circle"],
                    x["conditional_rated_3a_peak_excess"],
                    "/".join(map(str, x["wrong_signs_by_region"])),
                )
                for x in rows
            ],
        ),
        "<p>名义 DP 使用已发命令时早期 id 峰峰下降，但早晚 RMS 和 THD 均略上升；"
        "过期角度与该 DP 分支相同，无噪声 DP 也比 DM 差。实际施加电压理想端口结果"
        "显著改善，但不是实际可用电压测量。所有分支两次命令限幅、两次施加电压超线性圆，"
        "超过3A仅按未知额定制式的条件峰值敏感性，非源保护触发或物理可实现性。"
        "未进行原文完整数值或独立硬件验收。本次仅验证既有聚合、来源和代码，不重跑实验。</p>",
        "</section>",
    ]
    return "".join(parts)
