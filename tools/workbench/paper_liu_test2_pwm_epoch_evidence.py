"""Private exact Liu Test2 local PWM-epoch evidence, no full-history replay."""
import json
from pathlib import Path

from benchmarks import liu_test2_pwm_epoch as b
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

# ruff: noqa: E501
DOI=b.prior.DOI
ROW_SHA="d4ac8cec65caf94d9cca342d1e888ba6c7ecff99a814b7c76a3a51122e6a72fb"
MANIFEST_SHA="68f19f9d1a841274b08c58a688c4024b019156bc61cfb9792881658294a8e0b5"
HISTORICAL_SHA="0e4a2110c99fc39dba204742275371c17861c593130f82e779c5255399383c3f"
RESULT_SHA="7c31c641ea4c943ac720958bb212fdfb61226e00c323e69c66ab5720b90dd2ce"
CODE_SHA="fc51c013fc3c14f4eea67e9d56a915c74be40f5ce159bfc34f1d0d870a11b631"
CASE_LABELS=("5µs即时","100µs相位0","100µs相位50","100µs再延迟100")
LAW_LABELS=("CTA","标准STA","改进STA")


def load_liu_pwm_epoch_projection(result_path,result_sha,pdf,row,manifest,historical):
    require(type(row) is dict and document_hash(row)==ROW_SHA
            and type(manifest) is dict and document_hash(manifest)==MANIFEST_SHA
            and type(historical) is dict and document_hash(historical)==HISTORICAL_SHA,
            "Liu PWM epoch canonical fixed24 identity differs")
    require(result_sha==RESULT_SHA,"exact reviewed Liu PWM result required")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(len(raw)==29075 and _digest(raw)==RESULT_SHA,"Liu PWM reviewed result differs")
    require(_digest(_file(b.ROOT,"benchmarks/liu_test2_pwm_epoch.py").read_bytes())==CODE_SHA,
            "Liu PWM reviewed runner differs")
    b.verified(pdf)  # verifies exact PDF and unchanged prior native dependency pins only
    r=json.loads(raw)
    require(b.canonical(r)==raw and r["schema"]=="oeal.liu-test2-pwm-epoch/1"
            and r["doi"]==DOI and r["source_pdf_sha256"]==b.prior.PDF_SHA
            and r["prior_runner_sha256"]==b.PRIOR_SHA and r["prior_core_pins"]==b.prior.PINS
            and r["runner_sha256"]==CODE_SHA and r["native_local_periods"]==24240
            and r["source_sample_us"]==5 and r["source_pwm_hz"]==10000
            and r["source_Table5"]==[[6.85,1.35],[6.44,.88],[5.71,.65]]
            and r["post_periods_per_case"]==2000 and r["local_stop_s"]==8.01
            and all(r[k] is True for k in ("source_current_peak_rms_unknown",
                    "source_pwm_update_epoch_unknown","source_ideal_step_bounded_derivative_assumption_fails",
                    "source_sufficient_a4_bound_fails"))
            and all(r[k] is False for k in ("author_switching_model_reproduced",
                    "author_test2_history_reproduced","original_numerical_acceptance","independent_hardware")),
            "Liu PWM reviewed scope differs")
    require([(v["law"],v["case"]) for v in r["rows"]]==[
        (law,case) for law in b.liu.OBS for case in b.CASES]
        and all(v["post_candidate_voltage_limit_ticks"]==0 and
                v["post_dq_magnitude_gt_4A_ticks"]==0 for v in r["rows"]),
        "Liu PWM local inventory/candidate limiter differs")
    return r


def render_local_liu_pwm_epoch(r):
    parts=[
        '<section class="local-paper-evidence" data-local-evidence="liu-test2-pwm-epoch">',
        "<h4>Liu Test2 · 局部指令发布/施加时序反例</h4>",
        "<p>精确CC BY出版PDF/Table5、冻结结果和原依赖指纹本次核验；不重跑。"
        "历史600万周期三分支Test2结果及0/3峰值、2/3时间打印舍入匹配的限制保留，"
        "本次未重新加载历史完整运行凭证。"
        "改进STA历史5.952227°/.545445s对来源5.71°/.65s的差异不能被此局部试验消除。</p>",
        "<p>来源5µs采样、10kHz PWM、300V和500Hz电流PI；实际PWM发布/更新相位未知。"
        "7.9999s共同参考条件初始化，而非原8s历史状态。各律四种时序，共24,240"
        "原生5µs周期；8s负载0→3N·m，止于8.01s，非完整后缀。"
        "每5µs计算控制/观察器/PI，PI反算用本次候选限幅而非保持施加值；"
        "首拍同候选初始化，包括延迟分支，无源前窗PWM历史。</p>",
        "<table><thead><tr><th>控制律/时序</th><th>事件施加年龄µs</th>"
        "<th>事件后年龄µs</th><th>候选/施加最大差V</th><th>已发布/施加最大差V</th>"
        "<th>与同初态5µs最大位置差°</th><th>最大dq差A</th><th>局部峰值°</th></tr></thead><tbody>",
    ]
    for i,v in enumerate(r["rows"]):
        d=v["max_difference_vs_5us_same_init"]
        ages=v["post_age_min_max_us"]
        parts.append(f"<tr><td>{LAW_LABELS[i//4]}/{CASE_LABELS[i%4]}</td>"
                     f"<td>{v['event_applied_age_us']}</td><td>{ages[0]}–{ages[1]}</td>"
                     f"<td>{v['candidate_applied_max_delta_V']:.4f}</td>"
                     f"<td>{v['last_issued_applied_max_delta_V']:.4f}</td>"
                     f"<td>{d['position_deg']:.8f}</td><td>{d['dq_A']:.6f}</td>"
                     f"<td>{v['local_position_peak_deg']:.6f}</td></tr>")
    parts += [
        "</tbody></table><p>例如改进STA在8s边界的三个独立电压端口（静止αβ坐标）："
        "候选计算、最后已发布、当前施加及其产生时刻。无未来指令。</p>",
        "<table><thead><tr><th>时序</th><th>候选αβ V / tick</th>"
        "<th>已发布αβ V / tick</th><th>实际施加αβ V / 产生tick</th></tr></thead><tbody>",
    ]
    for v,label in zip(r["rows"][-4:],CASE_LABELS,strict=True):
        p=v["event_ports"]
        parts.append(f"<tr><td>{label}</td>")
        for signal,epoch in (("candidate","candidate_tick"),("last_issued","last_issue_tick"),
                             ("applied","applied_generation_tick")):
            a,c=p[signal+"_alpha_beta_V"]
            parts.append(f"<td>({a:.5f}, {c:.5f}) / {p[epoch]}</td>")
        parts.append("</tr>")
    maxima={k:max(v["all_interval_residual_maxima"][k] for v in r["rows"])
            for k in r["rows"][0]["all_interval_residual_maxima"]}
    parts += [
        "</tbody></table><p>每一积分区间独立施加端口磁链/动量/角速度残差最大"
        f"{maxima['stationary_flux_V']:.3g}V / {maxima['momentum_Nm']:.3g}N·m / "
        f"{maxima['angle_rate_rad_s']:.3g}rad/s。相同旧态负载阶跃加速度差−333.333rad/s²。"
        "本次后置候选电压限幅及dq幅值&gt;4A计数为0；额定4A峰值/RMS未知。"
        "局部位置变化不能说明完整误差峰值或0.1°带的整段收敛时间；"
        "源定理充分增益条件与理想负载阶跃有界导数仍属未满足。"
        "不推断真实PWM、原论文误差原因、完整闭环或硬件验证，不改变四级门槛。"
        "无原始轨迹/PDF/私有路径公开。</p></section>",
    ]
    return "".join(parts)
