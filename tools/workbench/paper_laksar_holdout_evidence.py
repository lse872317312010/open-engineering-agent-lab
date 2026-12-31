"""Private numeric Laksar measured-current holdout evidence; no MAT decoding."""

import hashlib
import json
from pathlib import Path

from benchmarks import frontier_laksar_fivephase as base
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = "10.1109/tie.2025.3618891"
ROW_SHA = "8fad72fc06e5db62f1486c9123dd0b7c5a5079915a703596a6154ded490ea5cd"
MANIFEST_SHA = "a312c3aa9b95e9b8191c4e880fece3635ea5362806a01a95e7b80b0b542babb8"
RESULT_SHA = "75868a8e8ab4e731d5e47744f05a19002544008bd08c2dbe7c9fad648a36baa4"
CODE_SHA = "be1f6355c0a372207d726c5f3eac3c5ddb51ce4174dc59bc40a635de052b41e7"
GRID_SHA = "ec66f023f7a0908b8f70aa687b28ee5eeac1b6ab2cba74fffd590ae489d07c70"
GRID_BLOB = "abcf8a408b5950b7b5c4d821407db78ae9b31c04"
ROOT = Path(__file__).resolve().parents[2]
ENTRY = "benchmarks/laksar_current_holdout.py"
PINS = {
    "benchmarks/frontier_laksar_fivephase.py": "4c44d96fdd7ba1f5d5006f886dee6261695bc14d43b807551d30e251d07f034a",  # noqa: E501
    "benchmarks/qu_source_feedforward.py": "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f",  # noqa: E501
}


def validate(r):
    require(
        r["doi"] == base.DOI
        and r["dataset_doi"] == base.DATASET
        and r["commit"] == base.COMMIT
        and r["source_data_license"] == "CC BY 4.0"
        and r["original_pdf_sha256"] is None
        and r["source_software_license_confirmed"] is False
        and r["no_author_code_execution"] is True
        and r["original_file_sha256"]
        == {n: x[1] for n, x in base.PINS.items()} | {"grid_calc.m": GRID_SHA}
        and r["dependency_sha256"] == PINS
        and r["runner_sha256"] == CODE_SHA
        and r["source_closed_loop_admission"] is False
        and r["scientific_acceptance"] is False
        and r["independent_hardware_acceptance"] is False,
        "Laksar holdout source/scope differs",
    )
    require(
        r["scope_sample_interval_s"] == 2e-7
        and r["scope_samples"] == 1500000
        and r["paired_timebase_equal"] is True
        and r["current_channel_metadata"] == "CH8 A"
        and r["source_scope_voltage_calibration_known"] is False
        and r["source_current_channel_gain_calibrated"] is False
        and r["source_operating_point_known"] is False
        and r["source_scope_machine2_confirmed"] is False
        and r["source_map_electrical_rad_s"] is True
        and r["source_map_pole_pairs"] == 8
        and r["source_map_valid_nodes"] == 616088
        and r["train_slice"] == [0, 750000]
        and r["hold_slice"] == [750000, 1500000]
        and r["ambiguity_band_A"] == 0.1
        and r["train"]["independent_fit_max_A"] < 1e-12
        and r["held"]["independent_fit_max_A"] < 1e-12,
        "Laksar held-out source epochs or map domain differs",
    )
    p, w, out, swap = r["branches"]
    require(
        [x["branch"] for x in (p, w, out, swap)]
        == ["electrical_nearest", "wrong_divide_p", "wrong_multiply_p", "swapped_harmonic"]
        and p["near_count"] == 5
        and p["tied_best_count"] == 1
        and p["near_torque_range_Nm"] == [4.53, 4.57]
        and all(
            x["held_prediction_rms_A"] > r["held_baseline_train_fit_rms_A"] for x in p["candidates"]
        )
        and w["near_count"] == 5
        and w["tied_best_count"] == 1
        and out["status"] == "out_of_domain"
        and swap["near_count"] == 1
        and swap["candidates"][0]["held_prediction_rms_A"] > 20,
        "Laksar holdout branches differ",
    )
    best = next(x for x in p["candidates"] if x["tied_best"])
    require(
        abs(best["torque_Nm"] - 4.55) < 1e-10
        and best["held_third_error_A"] > 1.5
        and abs(best["held_direct_rms_A"] - best["held_prediction_rms_A"]) < 1e-9,
        "Laksar held-out mismatch differs",
    )


def load_laksar_holdout_projection(result_path, result_sha, source_root, row, manifest):
    require(
        type(row) is dict
        and document_hash(row) == ROW_SHA
        and type(manifest) is dict
        and document_hash(manifest) == MANIFEST_SHA,
        "canonical Laksar holdout row or raw manifest differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Laksar holdout aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 13235 and _digest(raw) == RESULT_SHA, "Laksar holdout aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Laksar holdout aggregate",
    )
    validate(r)
    for rel, digest in (PINS | {ENTRY: CODE_SHA}).items():
        require(_digest(_file(ROOT, rel).read_bytes()) == digest, "Laksar holdout code differs")
    require(
        Path(base.__file__).resolve() == ROOT / "benchmarks/frontier_laksar_fivephase.py",
        "Laksar source decoder import differs",
    )
    src = Path(source_root).absolute()
    require(src.is_dir() and src.resolve() == src, "exact unlinked Laksar source root required")
    base.source_identity(src)  # hash only
    raw = _file(src, "grid_calc.m").read_bytes()
    require(
        len(raw) == 1945
        and _digest(raw) == GRID_SHA
        and hashlib.sha1(b"blob 1945\0" + raw).hexdigest() == GRID_BLOB,
        "Laksar source speed identification differs",
    )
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


def render_local_laksar_holdout(r):
    p, w, out, swap = r["branches"]
    best = next(x for x in p["candidates"] if x["tied_best"])
    near_rms = [x["held_prediction_rms_A"] for x in p["candidates"]]
    branches = []
    for x in (p, w, out, swap):
        if x["status"] == "out_of_domain":
            branches.append(
                (x["branch"], x["requested_omega_rad_s"], "源域外拒绝", "—", "—", "—", "—")
            )
        else:
            z = next(q for q in x["candidates"] if q["tied_best"])
            branches.append(
                (
                    x["branch"],
                    x["nearest_omega_rad_s"],
                    x["near_count"],
                    z["torque_Nm"],
                    z["map_signature"]["third_peak_A"],
                    z["held_invariant_error_rad"],
                    z["held_prediction_rms_A"],
                )
            )
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="laksar-holdout">',
        "<h4>Laksar 五相：实测 CH8 时间留出与静态地图谐波特征</h4>",
        f"<p>作者数据 DOI <code>{_h(r['dataset_doi'])}</code> CC BY 4.0；"
        f"结果 <code>{RESULT_SHA}</code>，运行器 <code>{CODE_SHA}</code>。"
        "13份源资产身份核对，软件许可未确认，未取得 IEEE VOR PDF。"
        "不执行作者代码、不输出原始波形或地图系数。</p>",
        "<p>真实 CH7/CH8 同一示波器记录，1,500,000 个同时间戳采样，200 ns采样非控制周期。"
        "CH8 元数据 A，实际测点增益、Machine2、转矩、转子方向/相位及控制时序未确认；"
        "CH7 仅核对时间轴，未假设实际电压比例。前750,000训练、后750,000留出，"
        "同一次记录的时间分离，不是独立实验。仅用训练数据选频、基波幅值最近地图节点；"
        "相位 arg(C3)−3arg(C1) 消除固定转角，非方向反转或时变工况不变。"
        "假设当前通道单位增益，基波与三次之外的实际谐波与噪声不被拟合解释。</p>",
        "<p>由源码电角速度转换与8极对，训练频率对应条件机械转速约 "
        f"{r['conditional_mechanical_rpm']:.6g} rpm。训练频率冻结为 "
        f"{r['train_frequency_Hz']:.9g} Hz，留出独立频率诊断 "
        f"{r['holdout_diagnostic_frequency_Hz']:.9g} Hz 不用于选点或预测。</p>",
        table(
            ["特征", "训练", "留出(冻结训练频率)"],
            [
                (label, r["train"][key], r["held"][key])
                for label, key in (
                    ("基波峰/A", "first_peak_A"),
                    ("三次谐波峰/A", "third_peak_A"),
                    ("三次/基波", "ratio"),
                    ("相位不变量/rad", "invariant_rad"),
                    ("直接谐波拟合残差RMS/A", "residual_rms_A"),
                )
            ],
        ),
        "<p>Machine2源有效地图616,088节点；仅条件电角速度最近列，训练基波误差最小"
        "选点；1e−10A并列全部保留，+0.1A工程歧义带非统计置信区间。无跨格拟合或用"
        "留出选点。四个分支如下，转矩是条件地图坐标，非实测转矩。训练相位/DC冻结用于"
        "留出波形RMS；独立Gram能量和直接RMS对照。</p>",
        table(
            [
                "分支",
                "电角速度/rad/s",
                "近优候选数",
                "训练最优地图Nm",
                "地图三次峰/A",
                "留出相位残差/rad",
                "留出预测RMS/A",
            ],
            branches,
        ),
        f"<p>训练直接谐波模型留出 RMS {r['held_baseline_train_fit_rms_A']:.7g} A；"
        f"正确单位条件地图最优 4.55 N·m 的留出第三谐波差 {best['held_third_error_A']:.7g} A，"
        f"5个 4.53–4.57 N·m 歧义带候选留出 RMS {min(near_rms):.7g}–{max(near_rms):.7g} A"
        " 均高于直接训练模型；错误除极对、乘极对域外、交换谐波反例保留。"
        "这是实测数据与条件静态地图的局部兼容性问题，未知测点/工况/增益不能推定"
        "作者错误、完整复现或硬件验收。本次仅核验既有聚合、源与代码，不重跑实验。</p>",
        "</section>",
    ]
    return "".join(parts)
