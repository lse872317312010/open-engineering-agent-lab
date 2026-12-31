"""Private exact Cui inverter summary; no source parser or native replay."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.3390/act15070356"
ROW_SHA = "119a1f1b32037679c5517175da8bd7e4ead1d4d66ba49ac62354c099b8845d94"
RAW_ROW_SHA = "b272f8b1ca6d3e6c5f0ecca3afc3d480dc8ee968bd658c4e9e8d1e8ec2b403e1"
RESULT_SHA = "6e4eaddd327dea653442b6f159d53c90da6226683810507f0d4a61d922a98655"
CODE_SHA = "8da39763b5c272288987b847940a6a52d26df397f74072f9645ede99c0e55a21"
PDF_SHA = "4e0964fc10d83fda7812424556103f7e804de308c639d5cae3630b3e1279790c"
ROOT = Path(__file__).resolve().parents[2]
ENTRY = "benchmarks/cui_inverter_harmonics.py"
PINS = {
    "benchmarks/frontier_cui_harmonics.py": (
        "eec632967e20cecb17686c38ae63a06316f88182edbe48d4b4913fae0b5d93e5"
    ),
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "benchmarks/jakobeit_stratified.py": (
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43"
    ),
    "src/oeal/current_control.py": (
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2"
    ),
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
SOURCE = dict(
    current_thd=[6.32, 2.19, 1.06],
    fifth=[5.44, 0.78, 0.18],
    seventh=[1.39, 0.19, 0.12],
    torque_pp=[100, 40, 30],
    torque_thd=[4.02, 1.20, 0.86],
    sixth=[3.60, 0.58, 0.11],
)
LABELS = {
    "ideal": "理想",
    "baseline": "未补偿",
    "compensated": "匹配补偿",
    "previous_comp": "旧补偿符号",
    "wrong_comp": "反符号补偿",
    "previous_plant": "旧模型符号",
}


def finite(x):
    return type(x) in (int, float) and math.isfinite(x)


def validate(r):
    require(
        r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["runner_sha256"] == CODE_SHA
        and r["core_pins"] == PINS
        and r["runtime"] == {"numpy": "2.3.5", "python": "3.12.16"}
        and r["source_metrics"] == SOURCE
        and r["source_compensation_start_s"] == 0.4
        and r["source_parameters"]
        == dict(
            rpm=200.0,
            pole_pairs=7,
            torque_Nm=1000.0,
            bus_V=560.0,
            pwm_period_s=0.0001,
            deadtime_s=0.000005,
            device_drop_V=2.0,
            r_Ohm=0.53,
            l_H=0.00065,
            flux_Wb=1.6,
        )
        and math.isclose(r["conditional_frozen_sign_error_V"], 30, rel_tol=0, abs_tol=1e-12)
        and all(
            r[k] is True
            for k in (
                "source_iron_loss_convention_unknown",
                "source_PI_fuzzy_and_ADC_unknown",
                "source_original_fft_window_unknown",
                "source_raw_waveform_unavailable",
                "conditional_no_fit",
                "conditional_fixed_speed",
                "conditional_ref_limit_not_source",
            )
        )
        and all(r[k] is False for k in ("source_scientific_acceptance", "independent_hardware")),
        "Cui inverter source identity or scope differs",
    )
    expected = [
        (b, m, "midpoint", 1.25)
        for b in (100, 300, 500)
        for m in ("ideal", "baseline", "compensated")
    ]
    expected += [
        (300, m, "midpoint", 1.25) for m in ("previous_comp", "wrong_comp", "previous_plant")
    ]
    expected += [(300, "baseline", "start", 1.25), (300, "baseline", "midpoint", 0.8)]
    rows = r["rows"]
    require(len(rows) == 14, "Cui branch count differs")
    for v, key in zip(rows, expected, strict=True):
        require(
            (v["bandwidth_hz"], v["mode"], v["angle_epoch"], v["reference_limit_fraction"]) == key
            and v["steps"] == 8000
            and v["native_rk4_substeps"] == 32000
            and v["stop"] is None
            and 0 <= v["max_independent_local_A"] < 1e-5
            and 0 <= v["max_cmd_dq_V"] <= 560 / math.sqrt(3) + 1e-8
            and all(
                type(v[k]) is int and 0 <= v[k] <= 8000
                for k in (
                    "current_ref_limit_ticks",
                    "dq_voltage_limit_ticks",
                    "pole_command_clip_ticks",
                    "actual_pole_clip_ticks",
                    "actual_over_ref_limit_ticks",
                )
            ),
            "Cui branch/limit inventory differs",
        )
        require(set(v["windows"]) == {"before", "after"}, "Cui windows differ")
        for w in v["windows"].values():
            for name, a in w.items():
                short = name.startswith("noncoherent")
                torque = "torque" in name
                require(
                    a["samples"] == (2800 if short else 3000)
                    and a["coherent"] is not short
                    and a["order_bin"] == 7
                    and a["thd_orders"] == [1 if torque else 2, 25]
                    and all(
                        finite(a[k]) and a[k] >= 0
                        for k in (
                            "thd_harmonics_percent",
                            "fifth_percent",
                            "sixth_percent",
                            "seventh_percent",
                            "peak_to_peak",
                            "raw_fft_bin_l2_percent",
                            "bin_vs_exact_frequency_max",
                        )
                    )
                    and (short or a["bin_vs_exact_frequency_max"] < 1e-8),
                    "Cui spectral window or normalization differs",
                )
    q = {
        v["mode"]: v
        for v in rows
        if v["bandwidth_hz"] == 300
        and v["angle_epoch"] == "midpoint"
        and v["reference_limit_fraction"] == 1.25
    }
    require(
        q["wrong_comp"]["dq_voltage_limit_ticks"] == 3995
        and rows[-1]["actual_over_ref_limit_ticks"] == 4245
        and q["compensated"]["windows"]["after"]["current"]["thd_harmonics_percent"] < 1e-10
        and q["compensated"]["windows"]["after"]["wrong_mixed_epoch_torque"][
            "thd_harmonics_percent"
        ]
        > 0.8
        and q["wrong_comp"]["windows"]["after"]["torque"]["thd_harmonics_percent"] > 28,
        "Cui adverse sign/measurement evidence differs",
    )
    return r


def load_cui_inverter_projection(result_path, result_sha, pdf_path, row, raw_row):
    require(
        type(row) is dict
        and document_hash(row) == ROW_SHA
        and type(raw_row) is dict
        and document_hash(raw_row) == RAW_ROW_SHA,
        "canonical Cui inverter catalog or manifest row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Cui inverter result required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(
        len(raw) == 179957 and _digest(raw) == RESULT_SHA, "Cui inverter aggregate bytes differ"
    )
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Cui inverter aggregate",
    )
    validate(r)
    p = Path(pdf_path).absolute()
    require(
        p.is_file() and p.resolve() == p and p.stat().st_size == 18474168,
        "missing, linked or changed Cui exact VOR",
    )
    pdf = p.read_bytes()
    require(
        len(pdf) == 18474168 and pdf.startswith(b"%PDF-") and _digest(pdf) == PDF_SHA,
        "Cui VOR identity differs",
    )
    for rel, digest in (PINS | {ENTRY: CODE_SHA}).items():
        require(
            _digest(_file(ROOT, rel).read_bytes()) == digest, "Cui runner/core identity differs"
        )
    return r


def render_local_cui_inverter(r):
    validate(r)
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="cui-inverter-harmonics">',
        "<h4>Cui · Fig.12–14 逆变器条件非线性补偿与频谱对照</h4>",
        "<p>精确 CC BY 4.0 VOR Table3/4，200rpm、7极对、1000Nm、560V、100µs PWM、"
        "5µs死区与2V压降；源.4s开启补偿。保留既有源显示矛盾记录，本次只核对冻结数值，不解析原图或重跑。</p>",
        f"<p>源PDF <code>{PDF_SHA}</code><br>运行器 <code>{CODE_SHA}</code><br>"
        f"汇总 <code>{RESULT_SHA}</code></p>",
        "<p>条件固定转速、参考59.52381A由1.5pψ推导，100/300/500Hz预设PI、30V采样符号平均误差。"
        "此模型不含原文铁损约定、真实模糊PI、开关级死区、ADC与原始轨迹。参考限幅1.25/0.8倍不是源参数。"
        "dq径向、指令极点、实际极点限幅分开；实际电流超参考不是硬件过载。</p>",
        "<h5>源 Fig.12–14 报告标量（非本次原生结果）</h5>",
        "<table><thead><tr><th>指标</th><th>未补偿</th><th>传统</th><th>改进</th></tr></thead><tbody>",
    ]
    for name, label in (
        ("current_thd", "电流THD %"),
        ("fifth", "5次 %"),
        ("seventh", "7次 %"),
        ("torque_pp", "转矩峰峰值 Nm"),
        ("torque_thd", "转矩THD %"),
        ("sixth", "6次 %"),
    ):
        parts.append(
            f"<tr><td>{label}</td>" + "".join(f"<td>{v:g}</td>" for v in SOURCE[name]) + "</tr>"
        )
    parts += [
        "</tbody></table>",
        "<h5>14个条件分支：112000保持，448000原生RK4子步</h5>",
        "<p>前[.1,.4)与后[.5,.8)各3000点/7基波周期；电流2–25次归一到基波，转矩1–25次归一到DC。"
        "源FFT窗口未知。2800点为非相干对照，最近频点25Hz不是实际23⅓Hz；全FFT频点L2仅诊断，非THD或Parseval功率。"
        "混合ADC相B为旧值、相A当前、相C按KCL重构；真实相C对照保留。</p>",
        "<table><thead><tr><th>PI Hz/模式/角度/参考倍数</th><th>前/后电流THD %</th>"
        "<th>后转矩THD % / 峰峰 Nm</th>"
        "<th>参考 / dq / 指令极点 / 实际极点限幅</th><th>实际超参考拍数</th></tr></thead><tbody>",
    ]
    for v in r["rows"]:
        before = v["windows"]["before"]
        after = v["windows"]["after"]
        parts.append(
            f"<tr><td>{v['bandwidth_hz']}/{LABELS[v['mode']]}/{v['angle_epoch']}/{v['reference_limit_fraction']}</td>"
            f"<td>{before['current']['thd_harmonics_percent']:.6g}/{after['current']['thd_harmonics_percent']:.6g}</td>"
            f"<td>{after['torque']['thd_harmonics_percent']:.6g}/{after['torque']['peak_to_peak']:.6g}</td>"
            f"<td>{v['current_ref_limit_ticks']}/{v['dq_voltage_limit_ticks']}/{v['pole_command_clip_ticks']}/{v['actual_pole_clip_ticks']}</td>"
            f"<td>{v['actual_over_ref_limit_ticks']}</td></tr>"
        )
    parts += [
        "</tbody></table>",
        "<p>300Hz匹配补偿后电流/转矩THD近数值零，是同一条件误差模型抵消的自洽性，不是论文改进算法结果。"
        "反符号补偿后23.8288%/28.1055%，3995拍dq限幅；0.8参考倍数4245拍实际超限。"
        "匹配补偿的混合ADC转矩THD仍0.850075%，旧符号、起始角度等负例保留。"
        "独立复数解析电气保持参考与原生同输入局部最大差2.1473e−8A。"
        "不恢复源FFT、控制器、真实采样或独立硬件；未正式复现论文。</p></section>",
    ]
    return "".join(parts)
