"""Private fixed24 Zhang conditional sampled gain diagnostic, no model replay."""

import json
from pathlib import Path

from benchmarks import zhang_ipf_sampled_gain as b
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.3390/machines13070573"
HISTORICAL_SHA = "fff65f2dccbe94bc662087a8848a558fe399e85375b91afe7d2104b2e3cea81c"
RESULT_SHA = "b40ede9e31c84de2e5a533543aae491a472aedb2e96127aa266b796147ca5ca6"
CODE_SHA = "4011e6c6abc46a64bcebdfa17162b3d02fffb7ef28808acc38b1f411d47ff0f8"
NOTE_SHA = "774ada47b4b29572f10a22af32c938dea5e095c3a1d364b274ea55725fbe81e0"
CODE = "benchmarks/zhang_ipf_sampled_gain.py"


def load_zhang_ipf_sampled_gain_projection(path, result_sha, historical):
    require(
        type(historical) is dict
        and document_hash(historical) == HISTORICAL_SHA
        and historical["doi"] == DOI
        and historical["in_fixed_24"] == 1,
        "Zhang sampled gain canonical fixed24 identity differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Zhang sampled gain result required")
    p = Path(path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 16740 and _digest(raw) == RESULT_SHA, "Zhang sampled aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw,
        "Zhang sampled canonical result differs",
    )
    for rel, sha in (b.PINS | {CODE: CODE_SHA, b.NOTE: NOTE_SHA}).items():
        require(
            _digest(_file(b.ROOT, rel).read_bytes()) == sha, "Zhang reviewed code/source differs"
        )
    require(
        r["doi"] == DOI
        and r["correction_doi"] == "10.3390/machines14121507"
        and r["runner_sha256"] == CODE_SHA
        and r["source_note_sha256"] == NOTE_SHA
        and r["runtime_pins"] == b.PINS
        and r["historical_source_pdf_sha256"] == b.HISTORICAL_ORIGINAL
        and r["historical_correction_pdf_sha256"] == b.HISTORICAL_CORRECTION
        and r["source_table3_literal_gain_conflict_retained"] is True
        and all(
            r[k] is False
            for k in (
                "source_pdf_freshly_verified",
                "source_actual_clock_known",
                "source_author_hardware_reproduced",
                "original_numerical_acceptance",
                "old_guard_revalidated",
            )
        ),
        "Zhang sampled evidence scope differs",
    )
    cases = r["cases"]
    require(
        [(x["zeta1"], x["gain_branch"], x["clock_s"]) for x in cases]
        == [
            (a, v, h)
            for a in (0.75, 0.85, 0.95)
            for v in ("equation", "table3_literal")
            for h in (0.01, 0.005)
        ]
        and sum(x["controller_ticks"] for x in cases) == 54000
        and sum(x["native_substeps"] for x in cases) == 72000
        and all(
            x["plant_step_s"] == 0.005
            and x["first_nonzero_held_torque_tick"] == 2
            and 0 < x["sampled_spectral_radius"] < 1
            and max(x["sampled_nonrigid_state_max_reference_error"]) < 1e-9
            and x["max_interval_work_energy_error_j"] < 1e-9
            and x["historical_display_peak_compatible"] == (x["gain_branch"] == "equation")
            for x in cases
        )
        and sum(x["sampled_both_speed_last_exit_5pct_s"] is None for x in cases) == 4,
        "Zhang sampled native/negative inventory differs",
    )
    return r


def render_local_zhang_ipf_sampled_gain(r):
    cases = r["cases"]
    ref_error = max(max(x["sampled_nonrigid_state_max_reference_error"]) for x in cases)
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="zhang-ipf-sampled-gain">',
        "<h4>Zhang 固定24 · 归一化IPF采样时钟与Table3增益辨析</h4>",
        "<p>现官方文章Table3仍打印Kp/Jm=.521，2026-12-18独立更正仅恢复Eq8两个s，"
        "Eq30候选Kp/Jm≈1.521523052。此前原文/勘误历史PDF指纹保留，"
        "本次只核官方网页、转写、代码和冻结结果，未重新取得或核验原PDF二进制；"
        "不复验旧运行时guard、不替换原连续证据或真实Table6合成驱动。</p>",
        f"<p>历史原文 <code>{b.HISTORICAL_ORIGINAL}</code><br>"
        f"历史更正 <code>{b.HISTORICAL_CORRECTION}</code><br>"
        f"转写 <code>{NOTE_SHA}</code><br>代码 <code>{CODE_SHA}</code><br>"
        f"聚合 <code>{RESULT_SHA}</code></p>",
        "<p>同一旧归一化Fig6：Jm=1、JL=.75 kg·m²、Ks=.75 Nm/rad、"
        "零初态与1rad/s单位阶跃、30s。旧积分周期10ms只作为<strong>条件控制采样</strong>，"
        "再取5ms；两者原生机械积分步固定5ms，不把积分步当作者真实控制时钟。"
        "上一拍角差/h，旧z与旧测量生成u；旧f全拍保持，"
        "z和一阶f更新后下一拍使用，首个非零施加力矩在第2拍。"
        "无电流环、额外电气延迟、饱和或作者硬件模型。</p>",
        "<p>12分支、54,000控制拍、72,000原生RK4积分步。"
        "独立保持输入共动量/相对振子精确积分及角增量均速；"
        "六维离散映射不含任意刚体绝对角。"
        f"全部状态逐拍最大差{ref_error:.3e}，"
        f"单拍功/能差≤{max(x['max_interval_work_energy_error_j'] for x in cases):.3e} J。"
        "此处固定积分步比较控制时钟，非积分阶次收敛研究。</p>",
        "<table><thead><tr><th>ζ1/增益</th><th>控制时钟ms</th><th>负载峰rad/s@秒</th>"
        "<th>旧图峰盒</th><th>等效衰减率s⁻¹ / 连续同增益</th>"
        "<th>两速度5%末次越界后秒</th></tr></thead><tbody>",
    ]
    for x in cases:
        label = "公式" if x["gain_branch"] == "equation" else "Table3字面"
        end = x["sampled_both_speed_last_exit_5pct_s"]
        ends = "未达到（30s末仍越界）" if end is None else f"{end:.3f}"
        parts.append(
            f"<tr><td>{x['zeta1']:.2f}/{label}</td><td>{x['clock_s'] * 1000:g}</td>"
            f"<td>{x['sampled_load_peak_rad_s']:.6f}@{x['sampled_load_peak_time_s']:.3f}</td>"
            f"<td>{'相容' if x['historical_display_peak_compatible'] else '不相容'}</td>"
            f"<td>{x['sampled_spectral_abscissa_equivalent_per_s']:.6f} / "
            f"{x['continuous_same_gain_spectral_abscissa_per_s']:.6f}</td><td>{ends}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>公式6/6与历史图形峰盒相容，字面0/6；"
        "所有条件离散谱半径&lt;1，不能称字面不稳定。"
        "字面仅衰减明显更慢，30s末4个条件越界、2个约28s末次越界。"
        "只按采样点有限窗口，非连续时间/无限期调节保证。"
        "未新核图像、未推断作者控制时钟、负载或真实电流环参数；"
        "保留原图形失败、原短前缀限幅及原完整合成试验，"
        "无原论文完整数值或独立硬件验收升级。</p></section>"
    )
    return "".join(parts)
