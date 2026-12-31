"""Private exact Zhao source-indexed epoch aggregate; no science replay."""
import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require
from tools.workbench.paper_sun_fft_vsinc_evidence import table

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/machines14091041"
ROW_SHA = "b6cedacf0f723ec2be8a260797c871153c6f115dbb690d3dff6acfa576f197b5"
MANIFEST_SHA = "111c18f87e83d616403b01a3ca0e5577b674ed36a55004eb5cc3279f1e5048f3"
RESULT_SHA = "083a6d0160e67b4229c3f59ea0b96a621d732de7ede76898f2e00802fd953d4c"
SOURCE_SHA = "09b59f9bb796d34bea5bc59903ff9d29444e49abcf79104f35c196da46fb6916"
CODE_SHA = "a02dbeab8c5224ac3dc5f708768659d6b93afd80ee0fe6bf7ea20104590b4837"
ENTRY = "benchmarks/zhao_observer_epoch.py"
PINS = {
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "benchmarks/frontier_zhao_voltage.py": (
        "d3267f6dc25474feb779db51a94fd05e444cb4bc428c1c25afacd11ecb2bbf66"
    ),
    "benchmarks/zhao_hold_source_display.py": (
        "71ce48db02f1f264b198f2c3b097784bfe66a7faf3494467b9c11fbd0f1f8930"
    ),
}


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def load_zhao_observer_epoch_projection(path, sha, row, manifest):
    require(type(row) is dict and document_hash(row) == ROW_SHA
            and type(manifest) is dict and document_hash(manifest) == MANIFEST_SHA,
            "canonical Zhao row differs")
    require(sha == RESULT_SHA, "reviewed Zhao observer epoch aggregate required")
    path = Path(path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(len(raw) == 12170 and _digest(raw) == RESULT_SHA, "Zhao result differs")
    r = json.loads(raw)
    require(canonical(r) == raw and r["doi"] == DOI
            and r["schema"] == "oeal.zhao.observer-epoch/1"
            and r["source_transcription_sha256"] == SOURCE_SHA
            and _digest(canonical(r["source"])) == SOURCE_SHA
            and r["runner_sha256"] == CODE_SHA and r["dependencies"] == PINS,
            "Zhao epoch provenance differs")
    for rel, digest in (PINS | {ENTRY: CODE_SHA}).items():
        require(_digest(_file(ROOT, rel).read_bytes()) == digest, "Zhao code differs")
    require(all(r[k] is False for k in ("source_pdf_binary_verified",
            "actual_asmo_pll_verified", "native_physical_closed_loop",
            "original_numerical_acceptance", "independent_hardware_acceptance"))
            and all(r["source"][k] is False for k in (
                "asmo_gains_available", "pll_gains_available",
                "observer_discrete_epoch_available", "raw_encoder_observer_records_available"))
            and [x["complete_intervals"] for x in r["ramps"]] == [9000, 13846]
            and all(x["wrapped_difference_error_rad"] < 1e-12 for x in r["ramps"])
            and [x["speed_rpm"] for x in r["detector"]] == [600,1000,1500,-600,0]
            and all(x["source_speed_domain"] and x["slope_true_angle"] < 0
                    for x in r["detector"][:3])
            and r["detector"][3]["slope_true_angle"] > 0
            and r["detector"][4]["slope_true_angle"] == 0
            and [x["frozen_algebra_iteration_contracts"] for x in r["normalized_gain"]]
            == [True,True,False,False,False],
            "Zhao observer epoch scope differs")
    return r


def render_local_zhao_observer_epoch(r):
    return "".join([
        '<section class="local-paper-evidence" data-local-evidence="zhao-observer-epoch">',
        "<h4>Zhao ASMO/PLL 相位检波与编码器单采样校正（原文索引数值）</h4>",
        f"<p>原文公式及参数转写 <code>{SOURCE_SHA}</code>；结果 <code>{RESULT_SHA}</code>；"
        f"运行器 <code>{CODE_SHA}</code>。本轮核验MDPI正式版索引文字及数学，"
        "未读取原PDF或作者原始记录。既有电压诊断及HOLD面板不重跑。</p>",
        "<p>源p5、100µs、13位机械编码器、εE=0.1V，源声明固定一采样校正。"
        "仅假设未校正记录滞后一采样；真实转速恰等于命令的条件数学，非实际轨迹。"
        "理想电气编码器LSB 0.2197266°，实际标定未知。</p>",
        table(["机械转速 rpm","未校正滞后电角度 °"],
              [(x["speed_rpm"],x["stale_sample_bias_deg"]) for x in r["fixed_speed_encoder"]]),
        table(["条件起止rpm","完整采样区间","末端不足一个采样 µs",
               "滞后偏置最小 °","最大 °","偏置跨度 °","独立角误差 rad"],
              [(f'{x["start_rpm"]}→{x["end_rpm"]}',x["complete_intervals"],
                1e6*x["terminal_partial_interval_s"],*x["stale_sample_bias_deg"],
                x["bias_span_deg"],x["wrapped_difference_error_rad"]) for x in r["ramps"]]),
        "<p>22,846个完整采样区间积分、包角差核验；"
        "减速末端15.3846µs余量不推定原文采样边界。"
        "1000rpm固定3°偏置，无包角跳变时峰峰值不变、RMS可变化；"
        "下列为范数三角不等式加±0.005°印刷舍入，不是源未校正实测结果。</p>",
        table(["方案","原文已校正RMS °","原文峰峰 °","条件未校正RMS下界 °","上界 °"],
              [(x["scheme"],x["reported_corrected_rms_deg"],x["reported_corrected_pp_deg"],
                *x["hypothetical_stale_rms_interval_deg"])
               for x in r["steady_rms_conditional_bias_comparison"]]),
        "<p>Eq2理想有符号反电势代入Eq10，OEAL Park与独立正弦式对照175点。"
        "正PI增益且连续局部线性化时，正转真实角检波斜率负；"
        "反转及零速为源范围外假设反例，不是原文运行或作者错误。</p>",
        table(["rpm","EMF V","真实角斜率","反相角斜率","源范围","Park独立误差"],
              [(x["speed_rpm"],x["back_emf_V"],x["slope_true_angle"],x["slope_antipodal"],
                "是" if x["source_speed_domain"] else "否（条件）",
                x["native_park_reference_max"]) for x in r["detector"]]),
        "<p>Eq7冻结误差范数N与积分I：α=σKp、q=σKiI/N、g=σκ/N，"
        "隐式同拍解 g=(α+q)/(1+α)。q=0.4、g0=0 的工程假设旧值代入"
        "g_next=α+q−αg_old 十次迭代（不更新N、I）。α≥1不收缩，"
        "非实际自适应递推或控制稳定性判定；原文σ/PI增益/离散实现缺失。</p>",
        table(["α","隐式归一化增益","旧值迭代10次","收缩?","独立迭代误差"],
              [(x["alpha_sigma_Kp"],x["implicit_normalized_gain"],
                x["stale_iteration10_gain"],
                "是" if x["frozen_algebra_iteration_contracts"] else "否",
                x["iteration_closed_form_max_error"]) for x in r["normalized_gain"]]),
        "<p>Eq9理想小误差、冻结κ/a的线性反电势传递，以已知ω旋转："
        "相位可抵消但幅值仍衰减。以下κ/a与R之比为假设，未拟合源参数，"
        "κ/a→0的相位是极限、零幅值无相位。完整ASMO/PLL闭环和硬件均未验证。</p>",
        table(["rpm","条件(κ/a)/R","未校正相位滞后 °","校正后幅值比"],
              [(x["speed_rpm"],x["hypothetical_kappa_over_a_over_R"],x["lag_deg"],
                x["compensated_amplitude_ratio"]) for x in r["frozen_linear_lag"]]),
        "</section>",
    ])
