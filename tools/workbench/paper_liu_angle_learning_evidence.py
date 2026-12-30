"""Private read-only numerical projection of Liu angle-domain ILC evidence."""

import argparse
import hashlib
import json
import math
import os
from html import escape
from pathlib import Path

DOI = "10.3390/app16083920"
SOURCE_SHA = "a8d4050eae16f149bc2adb0433d50dd1d429371a29a1786d89c0b310312dad18"
RESULT_SHA = "cc6d053df260380864a94c9236983075395b01af652c511362ba5c1dbf94d814"
RECEIPT_SHA = "375420c09651a53c9c89d634606ea7a0b15376d0f49e133ecdedaf5b57f7afdb"
ENTRY_SHA = "e1e4f8e0b58bcd1feac0122d7dafacffac40749a188e20f3e64a9cd8e1266677"
PAGES = {
    "17": "bd9bf4c52054a5d4c953e8b5e59f173b3669842d662dfc974881b87a4ff20d68",
    "18": "d94378f3f6ef4dd8d3389a6b4ccf4c1a44bc2a1232b979c56039190b0991bb9f",
    "19": "758dbdcb289424f462bdc58c4f2840bd5bd159a3466bf0ae53d1145bd4d71839",
}
ROOT = Path(__file__).resolve().parents[2]
CORE = {
    "benchmarks/liu_angle_learning.py": ENTRY_SHA,
    "src/oeal/current_control.py": (
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2"
    ),
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
SCOPE = (
    "Source measured display only; conditional native PI small-signal, "
    "not NTSMC/ESO/author ILC or hardware."
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def checked_bytes(root, name, digest, size=None):
    path = root / name
    require(
        path.is_file() and path.resolve() == path and path.is_relative_to(root),
        "linked, escaped or missing Liu evidence",
    )
    require(path.stat().st_size <= 1_000_000, "oversized Liu evidence")
    raw = path.read_bytes()
    require(
        (size is None or len(raw) == size) and hashlib.sha256(raw).hexdigest() == digest,
        "Liu evidence identity mismatch",
    )
    return raw


def checked_json(root, name, digest, size):
    raw = checked_bytes(root, name, digest, size)
    obj = json.loads(raw)
    require(
        type(obj) is dict
        and (
            json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
        ).encode()
        == raw,
        "noncanonical Liu evidence",
    )
    return obj


def close(a, b):
    return math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)


def load_liu_angle_learning_projection(root, receipt_sha=RECEIPT_SHA):
    require(receipt_sha == RECEIPT_SHA, "untrusted Liu receipt")
    root = Path(os.path.abspath(root))
    result = checked_json(root, "result.json", RESULT_SHA, 27883)
    receipt = checked_json(root, "receipt.json", RECEIPT_SHA, 275)
    for path, digest in CORE.items():
        checked_bytes(ROOT, path, digest)
    require(
        receipt
        == dict(doi=DOI, entry_sha256=ENTRY_SHA, pdf_sha256=SOURCE_SHA, result_sha256=RESULT_SHA),
        "Liu receipt scope mismatch",
    )
    require(
        result["doi"] == DOI
        and result["pdf_sha256"] == SOURCE_SHA
        and result["pdf_bytes"] == 4197402
        and result["page_sha256"] == PAGES
        and result["scope"] == SCOPE
        and result["scientific_acceptance"] is False,
        "Liu source scope mismatch",
    )
    intake = result["intake"]
    require(
        intake["status"] == "rejected"
        and intake["reason"] == "empty or invalid page text; no OCR or guess fallback"
        and intake["raw_extract_bytes"] == 63913
        and intake["raw_extract_sha256"]
        == "87eb51c38983573c3fbd8bf54bca73c92adff2047bac158b3bc9056e405923a6"
        and len(intake["control_glyphs"]) == 24
        and {p[0] for p in intake["control_glyphs"]} == {7, 8, 9, 10, 11},
        "Liu strict source rejection lost",
    )
    require(
        result["typed_compiler"]
        == dict(
            max_a=0.0,
            dimensionless_gain_rejection="addition/subtraction dimensions differ",
            cases=9,
        ),
        "Liu compiler scope mismatch",
    )
    d = result["display"]
    require(
        d["fft_vertical_label"] == "Amplitude (A), despite speed caption"
        and d["current_thd_percent"] == [6.151, 6.656],
        "Liu source units or THD mismatch",
    )
    keyed = {}
    for key, x in zip(
        [(rpm, o, m) for rpm in (100, 50) for o in (1, 2, 6) for m in (0, 1)],
        d["bars"],
        strict=True,
    ):
        require((x["rpm"], x["order"], x["method"]) == key, "Liu bar inventory mismatch")
        v, lo, hi = x["bar"]
        require(
            0 <= lo <= v <= hi and x["table_in_guard"] == (lo - 0.005 <= x["table"] <= hi + 0.005),
            "Liu source bar interval mismatch",
        )
        keyed[key] = x
    require(
        len(keyed) == 12
        and [k for k, b in keyed.items() if not b["table_in_guard"]] == [(50, 2, 1)],
        "Liu source bar discrepancy lost",
    )
    fft = {}
    for key, x in zip(
        [(rpm, o, m) for rpm in (100, 50) for m in (0, 1) for o in (1, 2, 6)], d["fft"], strict=True
    ):
        rpm, o, m = key
        require(
            (x["rpm"], x["order"], x["method"]) == key
            and close(x["electrical_hz"], rpm * 4 * o / 60)
            and close(x["mechanical_hz"], rpm * o / 60)
            and x["table"] == keyed[key]["table"],
            "Liu FFT frequency or table mismatch",
        )
        for a in (x["electrical_peak"], x["mechanical_peak"]):
            require(
                a is not None and 0 <= a[1] <= a[0] <= a[2], "Liu visible FFT interval mismatch"
            )
        fft[key] = x
    require(
        fft[50, 2, 1]["electrical_peak"][1] > 3.39 and keyed[50, 2, 1]["bar"][1] > 3.39,
        "Liu source discrepancy lost",
    )
    neg = result["negative"]
    require(
        neg["surface"][0]["sliding_e_dot"] < 0
        and neg["surface"][0]["derivative_correct"] < 0 < neg["surface"][0]["derivative_printed"]
        and neg["zero_near_origin_finite_time_claim"] is False
        and close(neg["negative_equilibrium"], -1788.8543819998342)
        and neg["source_eso_output_unit"] == "rad/s^2"
        and neg["source_eq23_feedforward_expected_unit"] == "N*m"
        and close(neg["eso_acceleration_to_torque_factor"], 4.03e-5),
        "Liu literal formula negative lost",
    )
    rows = result["conditional"]
    inventory = [
        (rpm, mode, o)
        for rpm in (100, 50)
        for mode in ("electrical", "mechanical")
        for o in (1, 2, 6)
    ]
    require(
        [(x["rpm"], x["indexing"], x["order"]) for x in rows] == inventory
        and sum(x["native_ticks"] for x in rows) == 37500,
        "Liu native inventory mismatch",
    )
    options = [
        (unit, placement)
        for unit in ("A_per_rad_s", "A_per_rpm", "Nm_per_rad_s", "accel_per_rad_s")
        for placement in ("whole", "unfiltered_error")
    ]
    for x in rows:
        require(
            0 < x["conditional_radius"] < 1
            and 0 <= x["native_map_difference"] < 1e-6
            and 0 <= x["native_speed_max_error"] < 1e-10
            and [(o["unit"], o["placement"]) for o in x["options"]] == options
            and all(
                close(o["twenty_iteration_abs"], o["analytic_abs"])
                and o["contracting"] == (o["factor"] < 1)
                and o["contracting"] == (o["unit"] in ("A_per_rad_s", "accel_per_rad_s"))
                for o in x["options"]
            ),
            "Liu conditional unit/placement failure lost",
        )
    return dict(display=d, bars=keyed, fft=fft, negative=neg, conditional=rows)


def table(headers, rows):
    return (
        "<table><thead><tr>"
        + "".join("<th>" + escape(str(v)) + "</th>" for v in headers)
        + "</tr></thead><tbody>"
        + "".join(
            "<tr>" + "".join("<td>" + escape(str(v)) + "</td>" for v in row) + "</tr>"
            for row in rows
        )
        + "</tbody></table>"
    )


def interval(a):
    return f"{a[0]:.4f} [{a[1]:.4f}, {a[2]:.4f}]"


def render_local_liu_angle_learning(view):
    d, bars, fft, neg, cases = (
        view[k] for k in ("display", "bars", "fft", "negative", "conditional")
    )
    source_rows = []
    for key, b in bars.items():
        rpm, order, method = key
        f = fft[key]
        source_rows.append(
            [
                rpm,
                order,
                "ILC后" if method else "ILC前",
                b["table"],
                interval(b["bar"]),
                interval(f["electrical_peak"]),
                f"{f['electrical_hz']:.3f} / {f['mechanical_hz']:.3f}",
                "重叠" if b["table_in_guard"] else "不重叠",
            ]
        )
    formula_rows = [
        [
            a["e"],
            f"{a['derivative_correct']:.6f}",
            f"{a['derivative_printed']:.6f}",
            f"{a['sliding_e_dot']:.6f}",
            f"{a['nonlinear_over_linear']:.6f}",
        ]
        for a in neg["surface"]
    ]
    rows = []
    for c in cases:
        rows.append(
            [
                c["rpm"],
                c["indexing"],
                c["order"],
                f"{c['frequency_hz']:.3f}",
                c["native_ticks"],
                f"{c['native_speed_max_error']:.3e}",
                *[
                    f"{o['factor']:.3f}" + (" 收敛" if o["contracting"] else " 发散")
                    for o in c["options"]
                ],
            ]
        )
    diff = max(c["native_map_difference"] for c in cases)
    error = max(c["native_speed_max_error"] for c in cases)
    return (
        '<section class="liu-angle-learning-evidence" aria-label="Liu角度域ILC数值证据">'
        "<h2>Liu 2026：角度域 ILC 与 NTSMC（源报告及条件数值检验）</h2>"
        f"<p>DOI {DOI}，CC BY，23页，4,197,402 B。源 PDF 严格导入失败；"
        "24个控制字符，页7–11，无 OCR 或清洗替代。独立类型化 Eq19 "
        "9个编译样本差0 A；无量纲学习增益被拒绝（addition/subtraction dimensions differ）。</p>"
        "<h3>源图表数字，不是源波形重建</h3>"
        "<p>100/50 rpm、4极对：图14/17谐波基频6.667/3.333 Hz，"
        "对应电角阶次，机械基频低4倍。图12/13/15/16 FFT纵轴印为 Amplitude (A)，"
        "标题却称速度；以下数值保持源图显示单位，不擅自转为 rpm 或电流。"
        "±3像素保守范围，柱高排除图例并锁定与基线相连的色块。11/12柱与表值重叠。"
        "50 rpm、ILC后二次谐波：Table5 3.39，Fig17柱 3.8769 [3.7662, 3.9877]，"
        "Fig16b FFT 3.8627 [3.6052, 4.1202]。更宽6像素FFT范围可重叠，"
        "不判定作者错误、真实原始记录不可得。源电流THD 6.151%→6.656%，并未同时降低。</p>"
        + table(
            (
                "rpm",
                "电角阶次",
                "相对ILC",
                "表值",
                "柱高度及3px区间",
                "FFT高度及3px区间",
                "电角/机械 Hz",
                "柱与表值",
            ),
            source_rows,
        )
        + "<h3>原公式条件与负例</h3>"
        "<p>Eq11 的 |e|^λ 对负e求导需符号；Eq12所印未保留。"
        f"负向另一平衡点 {neg['negative_equilibrium']:.3f}，近零时 λ=1.4 的非线性项"
        "相对线性项趋零，单一滑模面并不能证明有限时间到零。"
        "Eq21 ESO扰动是 rad/s²，Eq23按转矩 N·m 换算到电流，J=4.03e-5 kg·m² 的换算及"
        "符号需独立确认；Eq19含Q=.8与速度误差，Eq26证明使用滑模面且未含遗忘，二者未等同。</p>"
        + table(
            ("e（测试变量）", "含符号导数", "印刷导数", "字面滑模流", "非线性/线性"), formula_rows
        )
        + "<h3>源参数条件下的 OEAL 原生 PI 小信号对照</h3>"
        "<p>非作者 NTSMC/ESO/ILC：48V，Rs=.06Ω，L=.19mH，ψ=.0133Wb，"
        "J=4.03e-5，p=4，Ts=100µs；源替代PI Kp/Ki=5/13，电流PI=.716/.037。"
        "条件假设 SI 连续增益、欧拉控制更新、B=0、10kHz所有环、理想dq保持和解耦；"
        "独立ZOH解析模型与2子步原生RK4，在独立周期初值上注入0.001 A。"
        f"12条件、37,500原生步，速度最大差 {error:.3e} rad/s，局部矩阵差 {diff:.3e}。"
        "96个学习增益单位/滤波位置解释均保留。下表为无量纲齐次迭代倍率，"
        "小于1仅表示该条件线性化收敛；A/rpm及 N·m/(rad/s) 分支均发散，"
        "加速度/角速度误差与A/(rad/s)分支条件收敛。未推断作者单位或真实学习表实现。</p>"
        + table(
            (
                "rpm",
                "索引",
                "阶次",
                "Hz",
                "原生步",
                "速度差 rad/s",
                "A/(rad/s) 全Q",
                "A/(rad/s) 误差未过滤",
                "A/rpm 全Q",
                "A/rpm 误差未过滤",
                "Nm/(rad/s) 全Q",
                "Nm/(rad/s) 误差未过滤",
                "加速度/(rad/s) 全Q",
                "加速度/(rad/s) 误差未过滤",
            ),
            rows,
        )
        + "<p>没有作者完整控制器、原始时序、真实硬件或科学验收；源数字与条件仿真严格分层。</p>"
        + f"<details><summary>内容身份</summary><p>PDF {SOURCE_SHA}<br>结果 {RESULT_SHA}<br>"
        f"回执 {RECEIPT_SHA}<br>入口 {ENTRY_SHA}<br>核心模块五项校验通过</p></details></section>"
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    out = render_local_liu_angle_learning(load_liu_angle_learning_projection(args.root))
    with args.out.open("x", encoding="utf-8") as f:
        f.write(
            '<!doctype html><html lang="zh"><meta charset="utf-8"><title>Liu角域证据</title>'
            "<style>body{font-family:system-ui;margin:2rem;max-width:1200px}"
            "table{border-collapse:collapse;font-size:.9rem}"
            "td,th{padding:6px;border:1px solid #aaa}"
            "</style>" + out + "</html>\n"
        )


if __name__ == "__main__":
    main()
