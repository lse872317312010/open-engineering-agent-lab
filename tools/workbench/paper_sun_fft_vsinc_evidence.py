"""Private Sun display and conditional native evidence, independently opt-in."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/tie.2025.3552258"
SOURCE_DOI = "10.1109/TIE.2025.3552258"
PDF_SHA = "9e562b6b8589a6cb19a5e3810696e619e611f8c278230b65d8c9c73399258d17"
CATALOG_SHA = "96aa6380b5ce77a000fb1501c81aab6866e275e0f7934bfafbe963d058482e2d"
HIST_SHA = "178792fe531ccc258b91ed618b885d0a31f95b9e468b6ecc965dd27cd97e4fc3"
MANIFEST_SHA = "dae0b46262a8ea45948ae307fcd1f5cd9bf5d909c763c5079d8b1fef2af646e5"
FFT_SHA = "4541e35246eb1bed730b49301ee27439f3489e3f469842a6056450fc19578da3"
FFT_ENTRY = "benchmarks/sun_fig78_fft_display.py"
FFT_CODE = "f5abfe31a2e9c581418d3c52495b61d27e26bc8bb1ccca8e133e9f71928be75d"
NATIVE_SHA = "c86b91d9a8a2d55e4c5239bee4f90c24eb984d7e2bff892c29a97ea1d7694c83"
NATIVE_ENTRY = "benchmarks/sun_vsinc_native_scope.py"
NATIVE_CODE = "019e3291596b8769c8a0f621b66d3eec4c0fbe281df8ff9349e4a360a53a041f"
FFT_PINS = {
    "benchmarks/frontier_sun_figures.py": "a0b5b151f3cec1459edf76bc2237842fb0d3bce766de23e8ba54277f4b85555f",  # noqa: E501
    "benchmarks/qu_source_feedforward.py": "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f",  # noqa: E501
}
NATIVE_PINS = {
    "benchmarks/ab8_sun_native_conditional.py": "9ba4ec38a59d618bdcb443e84fc1a27758b852fd8a3a13641f2639a5891d025d",  # noqa: E501
    "benchmarks/ab8_sun_source_math.py": "0156703eb99f5ea55295fb5e0b719b3e2d815e1706e2afff7ba36c520a9dd9c1",  # noqa: E501
    "benchmarks/qu_source_feedforward.py": "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f",  # noqa: E501
    "examples/paper/sun_scoped_math.md": "746c961e1163d2453c815aac6a13e61482d737d7a53b6b635429eabefcab4895",  # noqa: E501
    "src/oeal/algorithm_model.py": "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",  # noqa: E501
    "src/oeal/current_control.py": "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2",  # noqa: E501
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
METHODS = ("MPCC", "MFPCC", "MFPCC-ESO", "VSINC-MFPCC-ESO")


def bind(historical, row, manifest):
    require(
        type(historical) is dict
        and document_hash(historical) == HIST_SHA
        and type(row) is dict
        and document_hash(row) == CATALOG_SHA
        and type(manifest) is dict
        and document_hash(manifest) == MANIFEST_SHA,
        "canonical fixed24 Sun historical/catalog/raw manifest differs",
    )


def load_pinned(path, digest, size):
    p = Path(path).absolute()
    require(
        p.resolve() == p and p.is_file() and p.stat().st_size == size,
        "exact unlinked Sun input required",
    )
    raw = p.read_bytes()
    require(len(raw) == size and _digest(raw) == digest, "exact Sun bytes differ")
    return raw


def load_result(path, request_sha, expected, size, pdf, entry, code, pins):
    require(request_sha == expected, "reviewed Sun result digest required")
    raw = load_pinned(path, expected, size)
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Sun aggregate",
    )
    load_pinned(pdf, PDF_SHA, 6566355)
    for rel, digest in (pins | {entry: code}).items():
        require(_digest(_file(ROOT, rel).read_bytes()) == digest, "reviewed Sun code differs")
    return r


def load_sun_fft_display_projection(path, sha, pdf, historical, row, manifest):
    bind(historical, row, manifest)
    r = load_result(path, sha, FFT_SHA, 94950, pdf, FFT_ENTRY, FFT_CODE, FFT_PINS)
    require(
        r["doi"] == SOURCE_DOI
        and r["source_sha256"] == PDF_SHA
        and r["source_bytes"] == 6566355
        and r["runner_sha256"] == FFT_CODE
        and r["code_dependencies"] == FFT_PINS
        and r["original_fft_length_verified"] is False
        and r["original_fft_window_verified"] is False
        and r["raw_THD_recovered"] is False
        and r["original_scientific_acceptance"] is False
        and r["native_closed_loop"] is False
        and r["hardware_acceptance"] is False
        and r["source_pole_pairs"] == 16
        and r["source_sampling_Hz"] == 10000.0
        and r["windows"] == 48
        and r["secondary_windows"] == 24
        and r["display_interpolation_branches"] == 3
        and math.isclose(r["implied_fft_samples"], 937.5),
        "Sun FFT original display scope differs",
    )
    require(
        [(c["method"], c["figure"]) for c in r["cases"]]
        == [(m, j) for m in METHODS for j in (7, 8)],
        "Sun FFT case inventory differs",
    )
    for c in r["cases"]:
        g = c["harmonic_grid"]
        require(
            g["bars"] == 75
            and abs(g["fitted_order_per_bar"] - 0.1) < 1e-5
            and g["top_clipped_candidates"] == ([9, 10] if c["method"] == "MFPCC" else [10])
            and g["selected_harmonics"][0]["printed_within"]
            == ([False, False, True] if c["method"] == "MFPCC" else [True] * 3)
            and g["selected_harmonics"][1]["printed_within"] == [True] * 3
            and all(
                [b["dominant_bin"] for b in w["branches"]] == [10 if i < 3 else 20] * 3
                for i, w in enumerate(c["fixed_display_windows"])
            )
            and [[b["dominant_bin"] for b in w["branches"]] for w in c["control_windows"]]
            == [[10] * 3, [10] * 3, [16] * 3],
            "Sun display calibration/window scope differs",
        )
    return r


def load_sun_vsinc_native_projection(path, sha, pdf, historical, row, manifest):
    bind(historical, row, manifest)
    r = load_result(path, sha, NATIVE_SHA, 60525, pdf, NATIVE_ENTRY, NATIVE_CODE, NATIVE_PINS)
    require(
        r["doi"] == SOURCE_DOI
        and r["source_sha256"] == PDF_SHA
        and r["runner_sha256"] == NATIVE_CODE
        and r["dependencies"] == NATIVE_PINS
        and r["conditional_fixed_speed_oracle"] is True
        and r["source_lpf_cutoff_known"] is False
        and r["source_deadtime_scalar_known"] is False
        and r["source_pwm_epoch_known"] is False
        and r["source_raw_data_rows"] == 0
        and r["original_numerical_acceptance"] is False
        and r["independent_hardware_acceptance"] is False
        and r["holds"] == 40500
        and r["substeps"] == 324000
        and len(r["rows"]) == 19
        and r["warm_ticks"] == 750
        and r["primary_ticks"] == 1500,
        "Sun VSINC native source/scope differs",
    )
    rows = {(x["load_Nm"], x["options"]["label"]): x for x in r["rows"]}
    stop = rows[(10.0, "VSINC_strict_stop")]
    require(
        stop["holds"] == 0
        and stop["peak_current_A"] is None
        and stop["native_local_reference_max_A"] is None
        and "primary" not in stop
        and stop["counts"]["wd_reject"] == 1,
        "Sun VSINC empty guard stop differs",
    )
    for x in r["rows"]:
        if x["holds"]:
            a = x["primary"]["phase_a"]
            require(
                x["holds"] == 2250
                and x["stop"] is None
                and x["native_local_reference_max_A"] < 1e-8
                and x["counts"]["command_clip"] == 0
                and x["counts"]["applied_circle_excess"] == 0
                and a["samples"] == 1500
                and a["coherent"] is True
                and a["harmonic_max_order"] == 46
                and [w["samples"] for w in x["secondary"]] == [937, 938]
                and all(
                    w["coherent"] is False and w["harmonic_max_order"] == 20 for w in x["secondary"]
                ),
                "Sun VSINC accepted aperture differs",
            )
    for load in (10.0, 13.0):
        base = rows[(load, "ESO_start")]["primary"]
        for name in ("VSINC_50", "VSINC_200"):
            x = rows[(load, name)]["primary"]
            require(
                x["dq_tracking_rms_A"] > base["dq_tracking_rms_A"]
                and x["phase_a"]["thd_2_20_percent"] > base["phase_a"]["thd_2_20_percent"],
                "Sun VSINC retained adverse comparison differs",
            )
        oracle = rows[(load, "oracle_scalar_sample")]["primary"]
        require(
            oracle["dq_tracking_rms_A"] > base["dq_tracking_rms_A"]
            and oracle["phase_a"]["thd_2_20_percent"] < base["phase_a"]["thd_2_20_percent"],
            "Sun VSINC oracle tradeoff differs",
        )
    return r


def table(headers, rows):
    out = ["<table><thead><tr>"]
    out.extend(f"<th>{_h(x)}</th>" for x in headers)
    out.append("</tr></thead><tbody>")
    for row in rows:
        out.append("<tr>")
        out.extend(
            f"<td>{_h(f'{v:.7g}' if type(v) in (float, int) else ('—' if v is None else v))}</td>"
            for v in row
        )
        out.append("</tr>")
    return "".join(out) + "</tbody></table>"


def render_local_sun_fft_display(r):
    cases = r["cases"]
    rows = []
    for c in cases:
        g = c["harmonic_grid"]
        a, b = g["selected_harmonics"]
        rows.append(
            (
                c["method"],
                c["figure"],
                c["printed_fundamental"],
                c["printed_THD_percent"],
                a["printed_Mag"],
                a["display_Mag"],
                b["printed_Mag"],
                b["display_Mag"],
                ",".join(map(str, g["top_clipped_candidates"])),
            )
        )
    return "".join(
        [
            '<section class="local-paper-evidence" data-local-evidence="sun-fft-display">',
            "<h4>Sun Fig7/8 原文 FFT 显示坐标与频率窗核验</h4>",
            f"<p>原文 <code>{PDF_SHA}</code>；结果 <code>{FFT_SHA}</code>；"
            f"运行器 <code>{FFT_CODE}</code>。仅原文显示几何与标签，不输出图/波形/原始FFT。</p>",
            "<p>原文75显示柱，标称0.1阶间距，顶部裁切；Mag未确认是A、百分比或"
            "其他归一化，不由裁切柱推断原文THD。原文印刷基波量与THD标签保持独立，"
            "以下并非仿真结果。每个原文图中5/7次Mag按轴刻度核验，"
            "MFPCC 五次标签在 ±0.05/0.25pt显示区间外、±0.5pt内，非统计置信区间或作者错误。</p>",
            table(
                [
                    "方法",
                    "图",
                    "基波打印量(单位未知)",
                    "原文THD %",
                    "5次打印Mag",
                    "5次显示Mag",
                    "7次打印Mag",
                    "7次显示Mag",
                    "顶部裁切柱索引",
                ],
                rows,
            ),
            "<p>原文16极对、400rpm对应106.6667Hz、800rpm对应213.3333Hz。"
            "如果每0.1阶显示柱是连续原始FFT频点且采样10kHz，则10.6667Hz分辨率、"
            "93.75ms、937.5样本，不是整数；仅条件反例，不推断实际窗、插值、补零或处理。"
            "48个固定93.75ms显示窗 ×3种重复x策略、每窗4096显示插值点均前段bin10/后段bin20。"
            "Fig7原文400→800rpm，Fig8原文400rpm保持而10→13Nm；两图后段显示均约213.33Hz，"
            "仅显示几何与原文工况冲突，非实际数据身份/作者错误。24个二级显示插值窗 ×3策略："
            "937/938/1500个10kHz插值点分别bin10/10/16，106.7236/106.6098/106.6667Hz。"
            "前两窗非相干，1500格与0.1阶不同。显示插值不是原始采样，未重建原文FFT或THD。"
            "本次仅核验既有聚合、源与代码。</p></section>",
        ]
    )


def render_local_sun_vsinc_native(r):
    rows = r["rows"]
    metrics = []
    checks = []
    for x in rows:
        o = x["options"]
        p = x.get("primary")
        if p is None:
            metrics.append(
                (
                    x["load_Nm"],
                    o["label"],
                    o["cutoff_Hz"],
                    o["guard_wd"],
                    x["holds"],
                    "保护停止",
                    None,
                    None,
                    None,
                    None,
                    None,
                )
            )
        else:
            a = p["phase_a"]
            metrics.append(
                (
                    x["load_Nm"],
                    o["label"],
                    o["cutoff_Hz"],
                    o["guard_wd"],
                    x["holds"],
                    p["dq_tracking_rms_A"],
                    a["thd_2_20_percent"],
                    a["thd_to_order_limit_percent"],
                    a["h5_percent"],
                    a["h7_percent"],
                    p["next_command_estimate_rms_V"],
                )
            )
        checks.append(
            (
                x["load_Nm"],
                o["label"],
                x["peak_current_A"],
                x["counts"]["wd_reject"],
                x["counts"]["estimate_clip"],
                x["counts"]["command_clip"],
                x["counts"]["applied_circle_excess"],
                x["secondary"][0]["thd_2_20_percent"] if p else None,
                x["secondary"][1]["thd_2_20_percent"] if p else None,
            )
        )
    return "".join(
        [
            '<section class="local-paper-evidence" data-local-evidence="sun-vsinc-native">',
            "<h4>Sun VSINC 条件原生电压补偿：匹配 ESO 基线，独立于原文显示</h4>",
            f"<p>原文 <code>{PDF_SHA}</code>；结果 <code>{NATIVE_SHA}</code>；"
            f"运行器 <code>{NATIVE_CODE}</code>。此前源锁定 Eq14/19/26/31/32"
            "仅条件复用，不宣称复现作者控制器、源FFT或独立硬件。</p>",
            "<p>源 Table I 16极对、0.29mH、0.3Ω、0.1Wb、311V，10kHz；"
            "固定400rpm理想速度，分别以10/13Nm推导iq* 4.1667/5.4167A，非原文负载/速度轨迹。"
            "同正号ESO，已发电压输入，下一拍命令队列；匹配起点/中点PWM角度两基线。"
            "实际电压条件假设为已发减去0.5V乘未归一化极性基（零扰动对照），非原文死区测量。"
            "50/200/800Hz指数一阶LPF、wd阈值.2/.8保持上次、估计±2V限幅皆工程假设；"
            "作者截止频率/除法守门/电压极性与PWM时刻未知，统一d/q标量亦为条件解释。"
            "前置未补偿或已发滤波输入，采样或预测基矢应用；已知标量oracle并非可部署测量。</p>",
            "<p>19分支，18完成40,500保持与324,000RK4子步；严格wd首拍保护停止，"
            "未接受保持故峰值/参考误差空缺。独立旋转dq解析局部参考最大误差"
            f"{max(x['native_local_reference_max_A'] for x in rows if x['holds']):.3e} A。"
            "750预热后1500相干左端采样（16电周期），相A THD2–20和2–46（46低于Nyquist）"
            "分别报告，非原文THD定义；dq RMS、h5/h7、下一拍估计RMS不同指标。"
            "二级937/938截窗非相干，按最接近bin10计算THD2–20，仅敏感性。</p>",
            table(
                [
                    "负载/Nm",
                    "分支",
                    "LPF/Hz",
                    "wd门槛",
                    "保持数",
                    "dq RMS/A",
                    "THD₂:₂₀/%",
                    "THD₂:₄₆/%",
                    "h5/%",
                    "h7/%",
                    "下一拍估计RMS/V",
                ],
                metrics,
            ),
            table(
                [
                    "负载/Nm",
                    "分支",
                    "端点峰值/A",
                    "wd拒绝",
                    "标量限幅",
                    "命令限幅",
                    "施加超圆",
                    "937点THD₂:₂₀/%",
                    "938点THD₂:₂₀/%",
                ],
                checks,
            ),
            "<p>10Nm ESO起点基线与50/200/800Hz VSINC相比，后者RMS和2–20次THD均升高；"
            "13Nm同样保留失败方向。中点与中点匹配，任一不可与原文标签直接比较。"
            "理想标量oracle降THD却升RMS，仍有拍延迟；零扰动对照稳态近零。"
            "完成分支没有命令限幅/施加超线性圆，标量限幅与wd保护另计。"
            "条件证据不定性为作者错误，不改变固定24原有门槛。"
            "本次仅核验既有聚合、源与代码，未重跑实验。</p></section>",
        ]
    )
