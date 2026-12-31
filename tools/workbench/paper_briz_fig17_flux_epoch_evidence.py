"""Private historical Briz cancellation epoch witness; no native replay."""
import json
from pathlib import Path

from benchmarks import classic_briz_fig17_flux_epoch as b
from benchmarks.paper_inventory import classic_inventory
from oeal.ir import document_hash
from tools.workbench.paper_he_table4_excitation_evidence import table
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = b.DOI
HISTORICAL_SHA = "0024df6aa225d9094e46448fb21581e3289d0fefa82c7ad3796bcb0915a0154e"
RESULT_SHA = "750e07913338c589d222c061572d52d7e5e6fa37951ab394abed0c4651dbb132"
CODE_SHA = "2ffcf2fb133d3ca4737667a13decb9d68aace40505afeb6b7ce68867dc176360"


def load_briz_fig17_flux_epoch_projection(result_path, result_sha, archive, historical):
    saved = [r for r in classic_inventory()[0] if r["id"] == "5.1"]
    require(
        type(historical) is dict and document_hash(historical) == HISTORICAL_SHA
        and len(saved) == 1 and document_hash(saved[0]) == HISTORICAL_SHA
        and saved[0]["source_artifact_sha256"] == b.PDF_SHA,
        "reviewed Briz historical identity differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Briz result required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 17212 and _digest(raw) == RESULT_SHA, "Briz result differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI and r["prior_pdf_sha256"] == b.PDF_SHA
        and r["prior_archive_sha256"] == b.ARCHIVE_SHA and r["runner_sha256"] == CODE_SHA
        and r["code_pins"] == b.PINS and r["conditional_clock_s"] == .0001
        and r["synthetic_fixed_slip_hz"] == 0 and r["source_step_assumed_A"] == -25
        and r["same_state_sign_negative_checked"] is True
        and all(r[k] is False for k in (
            "source_pdf_reverified", "prior_archive_replay", "actual_flux_observer_replayed",
            "original_numerical_acceptance", "independent_hardware",
        )),
        "Briz scope differs",
    )
    require(
        _digest(_file(b.ROOT, "benchmarks/classic_briz_fig17_flux_epoch.py").read_bytes())
        == CODE_SHA, "reviewed Briz runner differs",
    )
    # source() only checks archive and two reviewed member bytes, no old code, native run or PDF.
    prior = b.source(archive)
    require(
        [(c["frequency_hz"], c["controller"]) for c in r["cases"]]
        == [(f, k) for f in (60, 160) for k in ("classic", "complex")]
        and all(
            [v["mode"] for v in c["rows"]] == list(b.MODES)
            and all(
                v["native_steps"] == 4000 and v["fine"]["native_steps"] == 8000
                and v["minimum_within_prior_display_margin"] is False
                and v["prior_display_minimum_A"]
                == prior["source"][f'{c["controller"]}{c["frequency_hz"]}']["ink_minimum_A"]
                and v["prior_display_two_pixel_margin_A"]
                == prior["source"][f'{c["controller"]}{c["frequency_hz"]}']["two_pixel_current_A"]
                for v in c["rows"]
            )
            for c in r["cases"]
        ),
        "Briz prior display and current conditional inventory differs",
    )
    return r


def render_local_briz_fig17_flux_epoch(r):
    rows = []
    for c in r["cases"]:
        for v, label in zip(c["rows"], ("连续oracle", "本拍保持", "上一拍保持"), strict=True):
            rows.append([
                c["frequency_hz"], c["controller"], label,
                f'{v["prior_display_minimum_A"]:.3f} ± {v["prior_display_two_pixel_margin_A"]:.3f}',
                f'{v["minimum_q_A"]:.3f}',
                f'{v["max_q_delta_from_instantaneous_A"]:.6f}',
                f'{v["max_sampled_cancellation_residual_V"]:.6f}',
            ])
    return (
        '<section class="local-paper-evidence" data-local-evidence="briz-fig17-flux-epoch">'
        "<h4>Briz Fig17 · 反电势补偿通道独立时序诊断</h4>"
        "<p>作者公开正文§VII与历史已核验来源表述支持近似转子磁链反电势解耦，"
        "本次没有重新读取原PDF、原实验图或作者数据，也不重放先前40个RL条件。"
        "其源图显示下冲匹配失败仍保留；核验历史归档两份说明/聚合和新冻结聚合。</p>"
        f"<p>历史PDF <code>{b.PDF_SHA}</code><br>历史归档 <code>{b.ARCHIVE_SHA}</code><br>"
        f"程序 <code>{CODE_SHA}</code><br>聚合 <code>{RESULT_SHA}</code></p>"
        "<p>Table II Rs′=.82Ω，Lσ=5.5mH，Lm=148mH，Lr=150mH，Rr=.36Ω。"
        "原文60/160Hz为初始同步频率；本条件人为固定频率且零滑差，200Hz带宽，"
        "100µs同一旧态PI，−25A阶跃，初始电流/磁链扰动为零。"
        "β=(Lm/Lr)(Rr/Lr−jωr)，补偿−βλ；分别用即时理想磁链、本拍样本保持"
        "（年龄0–Ts）、上一拍样本保持（年龄Ts–2Ts），仅改变补偿通道年龄，"
        "并非作者磁链观测器。错误符号在同态使反电势加倍，仅代数反例。</p>"
        "<p>144,000个原生RK4积分步，两级积分网格而非两个控制时钟，"
        "独立复数精确保持模型比较，电流差≤2.0e−9A，细化差≤3.0e−8A。"
        "全部12条件的q轴最低值超出原先显示两像素带，不是本轮源图采集。</p>"
        + table(
            ["Hz", "PI", "补偿年龄", "历史显示最小 A", "本模型最小 A",
             "相对即时最大|Δq| A", "采样补偿残差 V"], rows)
        + "<p>上一拍补偿在所设条件最大Δq为0.103514A，残差电压不超过1.816V；"
        "不足以解释前述下冲缺口，但不是任意观测器时延/增益的上界。"
        "实际时钟、滑差、转速轨迹、初始场、采样电压电流、PWM/母线和源波形均未确定。"
        "没有原论文数值、闭环稳定性或硬件验收；历史门槛保持。</p></section>"
    )
