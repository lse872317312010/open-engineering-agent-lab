"""Private Sun frame transport aggregate; no replay or waveform generation."""

from tools.workbench.paper_sun_fft_vsinc_evidence import (
    NATIVE_CODE,
    NATIVE_ENTRY,
    NATIVE_PINS,
    NATIVE_SHA,
    PDF_SHA,
    SOURCE_DOI,
    bind,
    load_result,
    load_sun_vsinc_native_projection,
    require,
    table,
)

FRAME_SHA = "c8c2f91a1a0c33f433111a1fc12982f5886150f600fe8cef759d0e72e55e6e59"
FRAME_ENTRY = "benchmarks/sun_vsinc_frame_transport.py"
FRAME_CODE = "d743bbb88f7a0d7c798aecc60b75e0c85c2de3c747e6e8a236b3481d29aebc2a"


def load_sun_frame_projection(path, sha, pdf, prior, historical, row, manifest):
    bind(historical, row, manifest)
    p = load_sun_vsinc_native_projection(prior, NATIVE_SHA, pdf, historical, row, manifest)
    r = load_result(path, sha, FRAME_SHA, 6965, pdf, FRAME_ENTRY, FRAME_CODE,
                    NATIVE_PINS | {NATIVE_ENTRY: NATIVE_CODE})
    require(
        r["doi"] == SOURCE_DOI and r["source_sha256"] == PDF_SHA
        and r["runner_sha256"] == FRAME_CODE
        and r["frozen_runner_sha256"] == NATIVE_CODE
        and r["frozen_result_sha256"] == NATIVE_SHA
        and r["original_numerical_acceptance"] is False
        and r["independent_hardware_acceptance"] is False
        and r["holds"] == 4500 and r["substeps"] == 36000
        and [x["label"] for x in r["rows"]]
        == ["transported_vsinc50", "transported_scalar_oracle"],
        "Sun frame transport scope differs",
    )
    old = {x["options"]["label"]: x for x in p["rows"] if x["load_Nm"] == 10.0}
    for label, v in r["prior_controls"].items():
        require(
            v["dq_tracking_rms_A"] == old[label]["primary"]["dq_tracking_rms_A"]
            and v["phase_thd_2_20_percent"]
            == old[label]["primary"]["phase_a"]["thd_2_20_percent"]
            and v["stationary_geometry_mismatch"]
            == old[label]["counts"]["next_basis_vector_mismatch_hypothesis"],
            "Sun frame prior controls differ",
        )
    for x in r["rows"]:
        c = x["counts"]
        a = x["primary"]["phase_a"]
        require(
            x["load_Nm"] == 10.0 and x["holds"] == 2250 and x["stop"] is None
            and c["transported_mismatch"] == c["polarity_transition"]
            and c["untransported_mismatch"]
            == c["rotation_only_untransported"] + c["transported_mismatch"] == 2250
            and c["command_clip"] == c["applied_circle_excess"] == 0
            and x["max_stationary_transport_error"] < 2e-15
            and x["native_reference_max_A"] < 1e-8
            and a["samples"] == 1500 and a["coherent"] is True
            and a["harmonic_max_order"] == 46
            and [w["samples"] for w in x["secondary"]] == [937, 938]
            and all(w["coherent"] is False and w["harmonic_max_order"] == 20
                    for w in x["secondary"]),
            "Sun frame epoch or aperture differs",
        )
    return r


def render_local_sun_frame(r):
    rows = r["rows"]
    old = r["prior_controls"]
    return "".join([
        '<section class="local-paper-evidence" data-local-evidence="sun-vsinc-frame">',
        "<h4>Sun VSINC 采样坐标传输与下一端点极性诊断（条件原生实验）</h4>",
        f"<p>原文 <code>{PDF_SHA}</code>；结果 <code>{FRAME_SHA}</code>；"
        f"运行器 <code>{FRAME_CODE}</code>；前序结果 <code>{NATIVE_SHA}</code>。</p>",
        "<p>400rpm/10Nm 固定转速 oracle，100µs 控制周期、8 RK4 子步；16极对、"
        "750预热+1500相干点(16电周期)，两分支共4500原生保持/36000子步。"
        "0.5V 极性损失、50Hz LPF、|wd|&lt;0.2保护、±2V估计夹限均为工程假设，"
        "非原文已识别PWM/LPF参数。标量 oracle 仅知道假设0.5V，不知道未来真实极性。</p>",
        "<p>采样基向量 w 从 θs 传输到执行参考 θa：w·exp[j(θs−θa)]，"
        "保持其定子坐标向量不变。下一端点真实极性仅诊断、不进控制。"
        "计数为同一新轨迹首末端点相电流符号模式不同的保持数，"
        "不是实际开关事件、零交叉次数或期内所有符号变化；"
        "未传输/预测列也是这两条新轨迹上的反事实几何比较，非旧实验轨迹。</p>",
        table(["分支", "端点极性不同", "传输后不匹配", "仅坐标旋转不匹配",
               "未传输总不匹配", "预测不匹配", "wd保护", "估计夹限",
               "定子向量传输误差", "独立原生电流误差 A"],
              [(x["label"], x["counts"]["polarity_transition"],
                x["counts"]["transported_mismatch"],
                x["counts"]["rotation_only_untransported"],
                x["counts"]["untransported_mismatch"], x["counts"]["predicted_mismatch"],
                x["counts"]["wd_guard"], x["counts"]["estimate_clip"],
                x["max_stationary_transport_error"], x["native_reference_max_A"])
               for x in rows]),
        table(["前序/新实验", "dq跟踪 RMS A", "相A THD₂:₂₀ %", "峰值电流 A"],
              [(f"前序 {label}", v["dq_tracking_rms_A"], v["phase_thd_2_20_percent"], None)
               for label, v in old.items()]
              + [(x["label"], x["primary"]["dq_tracking_rms_A"],
                  x["primary"]["phase_a"]["thd_2_20_percent"], x["peak_current_A"])
                 for x in rows]),
        table(["新分支", "937点非相干 THD₂:₂₀ %", "938点非相干 THD₂:₂₀ %"],
              [(x["label"], *(w["thd_2_20_percent"] for w in x["secondary"])) for x in rows]),
        "<p>两分支无命令夹限、无实际电压圆越界、无15A假设保护停止。"
        "传输解决定子坐标记账，但端点符号变化仍可能使采样基向量过时。"
        "VSINC50传输后跟踪和THD均比前序同分支恶化；标量oracle传输后THD小幅下降，"
        "但跟踪RMS仍大于前序ESO。THD严格2–20阶条件比较；"
        "非相干窗单列，均不等同原文FFT处理与THD。"
        "未复现作者PWM、LPF、机械速度环、源波形或独立硬件，"
        "也不判定作者方法错误。仅核验既有聚合及代码，不重跑实验。</p></section>"
    ])
