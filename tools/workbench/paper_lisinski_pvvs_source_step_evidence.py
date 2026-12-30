"""Private numerical-only PVVS source 4A initial-step companion."""

import argparse
import hashlib
import json
import math
import os
from html import escape
from pathlib import Path

DOI = "10.3390/electronics15173814"
PDF = "0dfbd0e52008b33180ae8ae08b2501125f4e9c392dca8a691bb9198a01947292"
RESULT = "905e5f590d7fd7387d26e4d3b8725e1d99d43cab63e89f25a882317e8b157cbf"
RECEIPT = "9020b8803c80605c27e634b413ba0ca61007cee4927877977080b41580f74d01"
ENTRY = "a2ff584ceb9a3d8e98cf10e5c55402dc0b09b77f106f9b7b8ef9c0496692c6bb"
ROOT = Path(__file__).resolve().parents[2]
PAGES = {
    "08": "cd57fb410b18568921901efba6c9ec66dbae2ccc19c36eabf48786498d80ce18",
    "10": "b7bef394f2aa4cd99e7e76c2bffa909755c92d2a2f16f250dca925a8d7231f5f",
    "11": "ab71fb79cc46ca67e9419a6afd76b6b3e2f9642a2ddd8dae81986d13b8e97593",
}
CORE = {
    "benchmarks/lisinski_pvvs_source_step.py": ENTRY,
    "benchmarks/frontier_lisinski_pvvs.py": (
        "1cc84c3bab93e444ea2018401f17c8699309a84d14c2b3e01250c372379d7dd5"
    ),
    "benchmarks/zhu_deadbeat_prediction.py": (
        "ac2b264124bdfaf673bcf18dbfbffaad75f0204dde86bd938062dfe3b35f5434"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
SCOPE = (
    "Source 4 A initial reference step, conditional 5ms zero-initial free shaft "
    "using reported motor inertia as effective inertia; no author full speed loop, "
    "load observer, switching ripple or independent hardware."
)


def require(ok, why):
    if not ok:
        raise ValueError(why)


def pinned(root, name, digest, size=None):
    p = root / name
    require(
        p.is_file() and p.resolve() == p and p.is_relative_to(root),
        "missing, linked or escaped PVVS evidence",
    )
    require(p.stat().st_size <= 1_000_000, "oversized PVVS evidence")
    raw = p.read_bytes()
    require(
        (size is None or len(raw) == size) and hashlib.sha256(raw).hexdigest() == digest,
        "PVVS evidence identity mismatch",
    )
    return raw


def checked_json(root, name, digest, size):
    raw = pinned(root, name, digest, size)
    obj = json.loads(raw)
    require(
        type(obj) is dict
        and (
            json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
        ).encode()
        == raw,
        "noncanonical PVVS evidence",
    )
    return obj


def close(a, b):
    return math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)


def load_lisinski_pvvs_source_step_projection(root, receipt_sha=RECEIPT):
    require(receipt_sha == RECEIPT, "untrusted PVVS receipt")
    root = Path(os.path.abspath(root))
    r = checked_json(root, "result.json", RESULT, 26880)
    receipt = checked_json(root, "receipt.json", RECEIPT, 283)
    for path, digest in CORE.items():
        pinned(ROOT, path, digest)
    require(
        receipt == dict(doi=DOI, pdf_sha256=PDF, entry_sha256=ENTRY, result_sha256=RESULT)
        and r["doi"] == DOI
        and r["pdf_sha256"] == PDF
        and r["page_png_sha256"] == PAGES
        and r["scientific_acceptance"] is False
        and r["scope"] == SCOPE,
        "PVVS source/scope mismatch",
    )
    s = r["source"]
    require(
        s["intake"]
        == dict(pdf_bytes=23780557, reason="empty or oversized input", status="rejected")
        and s["current_sample_hz"] == s["pwm_hz"] == 10000
        and s["bus_v"] == 200
        and s["kpp_radius_v"] == 100
        and close(s["r_ohm"], 1.05)
        and close(s["l_h"], 0.0127)
        and close(s["psi_wb"], 0.2544)
        and s["p"] == 3
        and close(s["j_reported_numeric"], 0.0177)
        and s["j_printed_unit"] == "kg/m²"
        and close(s["viscous_nms"], 0.014)
        and close(s["fc_reported_numeric"], 0.304)
        and s["fc_printed_unit"] == "Nms/rad"
        and close(s["kt_reported_nm_a"], 1.14)
        and close(s["kp"], 1.48)
        and close(s["ki"], 87.77)
        and s["load_observer_gains"] == [3160.8, -1000.0]
        and s["source_q_step_a"] == s["current_limit_a"] == 4
        and s["source_speed_step_rad_s"] == 20
        and s["source_external_load_step_nm"] == 2
        and s["source_external_load_interval_s"] == [0.6, 0.9]
        and s["table3_nominal"][1][-1] == s["table4_inductance_plus50"][1][-1] == 0.7
        and s["table3_nominal"][2][-1] == 0.09
        and s["table4_inductance_plus50"][2][-1] == 0.15,
        "PVVS source parameters or original aggregate mismatch",
    )
    rows = r["rows"]
    expected = [
        (ratio, scale, epoch, "stationary", 1)
        for ratio, scale in ((1.0, 1.0), (1.5, 1.5), (1.5, 1.0))
        for epoch in ("measured_k", "predicted_k1")
    ]
    expected.extend(
        [(1.0, 1.0, "predicted_k1", "rotor_dq", 1), (1.0, 1.0, "predicted_k1", "stationary", 0)]
    )
    require(
        len(rows) == 8 and r["native_holds"] == 400 and sum(x["native_holds"] for x in rows) == 400,
        "PVVS native inventory mismatch",
    )
    for row, keys in zip(rows, expected, strict=True):
        require(
            (
                row["controller_l_ratio"],
                row["scale_l_ratio"],
                row["candidate_epoch"],
                row["held_frame"],
                row["command_delay_samples"],
            )
            == keys
            and row["native_holds"] == 50
            and row["speed_pi_p_contribution_min_a"] > 27
            and row["peak_applied_voltage_v"] < 100.00000001
            and row["peak_speed_rad_s"] < 1.2
            and row["max_local_current_error_a"] < 1e-11
            and row["max_local_speed_error_rad_s"] < 1e-12
            and row["max_local_angle_error_rad"] < 1e-12
            and row["rise_10_90"]["bracket_s"][1] < 0.0007,
            "PVVS source-step native mismatch",
        )
    require(
        rows[0]["overshoot_above_4_a"] > 0.60
        and rows[1]["overshoot_above_4_a"] == 0
        and rows[3]["overshoot_above_4_a"] > 0.26
        and rows[5]["overshoot_above_4_a"] < 0.03
        and rows[-1]["overshoot_above_4_a"] > 0.10,
        "PVVS negative branch lost",
    )
    return dict(source=s, rows=[{k: v for k, v in x.items() if k != "trace"} for x in rows])


def table(headers, rows):
    def cells(tag, row):
        return "<tr>" + "".join(f"<{tag}>{escape(str(x))}</{tag}>" for x in row) + "</tr>"

    return (
        "<table><thead>"
        + cells("th", headers)
        + "</thead><tbody>"
        + "".join(cells("td", row) for row in rows)
        + "</tbody></table>"
    )


def interval_ms(values):
    return "–".join(f"{1000 * x:.3f}" for x in values)


def render_local_lisinski_pvvs_source_step(view):
    rows = view["rows"]
    native = [
        [
            x["controller_l_ratio"],
            x["scale_l_ratio"],
            x["candidate_epoch"],
            x["held_frame"],
            x["command_delay_samples"],
            interval_ms(x["rise_10_90"]["bracket_s"]),
            f"{1000 * x['rise_10_90']['linear_display_estimate_s']:.4f}",
            interval_ms(x["first_90_crossing"]["bracket_s"]),
            f"{x['peak_q_a']:.6f}",
            f"{x['overshoot_above_4_a']:.6f}",
            f"{x['terminal_q_a']:.6f}",
            f"{x['max_abs_d_a']:.6f}",
        ]
        for x in rows
    ]
    physical = [
        [
            x["controller_l_ratio"],
            x["scale_l_ratio"],
            x["candidate_epoch"],
            x["held_frame"],
            x["command_delay_samples"],
            f"{x['peak_speed_rad_s']:.6f}",
            f"{x['speed_pi_p_contribution_min_a']:.6f}",
            f"{x['peak_applied_voltage_v']:.3f}",
            f"{x['max_local_current_error_a']:.3e}",
            f"{x['max_local_speed_error_rad_s']:.3e}",
            f"{x['max_local_angle_error_rad']:.3e}",
        ]
        for x in rows
    ]
    return (
        '<section class="lisinski-pvvs-source-step-evidence" aria-label="PVVS源4A电流阶跃证据">'
        "<h2>Lisiński 2026：PVVS源4 A电流阶跃，初始自由轴条件</h2>"
        f"<p>DOI {DOI}，原版CC BY、17页23,780,557 B，严格导入超出大小限制拒绝。"
        "原有±2A固定转速条件仿真保持独立，此处补充源明确的4A初始阶跃，不是原始整条实验。</p>"
        "<h3>源参数与本诊断边界</h3>"
        "<p>源10 kHz采样/PWM，图3母线200 V、Kpp电压圆100 V，"
        "R=1.05Ω、L=12.7mH、ψ=.2544 Wb、3极对、Jm=.0177（表印kg/m²）、"
        "B=.014 Nms/rad，Kt=1.14 Nm/A。Fc=.304印Nms/rad，静摩擦模型不明故省略。"
        "把Jm解释为kg·m²并有条件作为系统惯量；实际联轴负载惯量未知。"
        "源速度PI Kp=1.48、Ki=87.77，4 A限幅，负载观测器增益3160.80/−1000；"
        "结构与初态不明，不执行整条观测器。源20 rad/s初始速度阶跃、"
        "0.6–0.9s施加2 Nm；本诊断仅前5 ms自由轴、零假设初态/外部负载，"
        "各分支比例贡献仍大于27 A，保留明确源4A参考而未猜测负载观测值。</p>"
        "<h3>8分支400原生保持区间：上升定义与源报告分开</h3>"
        "<p>源Table3/4提出方案上升0.70 ms、过冲0.09/0.15 A（名义/+50%电感）；"
        "源原始取样和上升定义未公布。下表本地10–90%区间与样点线性估计，"
        "另列指令到90%区间，不当作源原始统计。"
        "stationary按发出角度保存并下一周期施加，rotor_dq为近似对照，"
        "delay=0为保留两步选择的故意错误立即施加。"
        "电感失配分开重算候选增益与冻结增益；measured_k与predicted_k1为候选误差时刻。"
        "名义测量k过冲0.608068A、预测k1无过冲；+50%重算0.266856A/冻结0.020779A；"
        "错误立即0.107754A更接近0.09A不证明作者用了错误时间。</p>"
        + table(
            (
                "L比",
                "增益L比",
                "候选时刻",
                "保持帧",
                "延迟周期",
                "10–90% ms",
                "线性估计 ms",
                "至90% ms",
                "q峰 A",
                "超4 A",
                "末q A",
                "最大|d| A",
            ),
            native,
        )
        + "<h3>独立物理参考，误差单位分别核查</h3>"
        "<p>原生OEAL完整机电PMSM RK4（每保持8子步），独立静止坐标电流和自由机械"
        "RK4（64子步）使用同一已施加电压及起始状态。不是作者硬件或新的长期闭环。"
        "独立局部最大误差分别为"
        f"{max(x['max_local_current_error_a'] for x in rows):.3e} A，"
        f"{max(x['max_local_speed_error_rad_s'] for x in rows):.3e} rad/s，"
        f"{max(x['max_local_angle_error_rad'] for x in rows):.3e} rad。"
        "不将不同物理单位合并为一个误差指标。源完整2.5s速度响应、静摩擦、负载观测器、"
        "开关纹波及独立硬件验证未完成。</p>"
        + table(
            (
                "L比",
                "增益L比",
                "候选时刻",
                "保持帧",
                "延迟周期",
                "速度峰 rad/s",
                "最小PI P项 A",
                "施加峰 V",
                "独立电流差 A",
                "独立速度差 rad/s",
                "独立角度差 rad",
            ),
            physical,
        )
        + f"<details><summary>内容身份</summary><p>PDF {PDF}<br>结果 {RESULT}<br>回执 {RECEIPT}<br>"
        f"入口 {ENTRY}<br>七项依赖/既有入口校验通过</p></details></section>"
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    fragment = render_local_lisinski_pvvs_source_step(
        load_lisinski_pvvs_source_step_projection(a.root)
    )
    with a.out.open("x", encoding="utf-8") as f:
        f.write(
            '<!doctype html><html lang="zh"><meta charset="utf-8"><title>PVVS源阶跃证据</title>'
            "<style>body{font-family:system-ui;margin:2rem}table{border-collapse:collapse}"
            "th,td{padding:6px;border:1px solid #aaa}</style>" + fragment + "</html>\n"
        )


if __name__ == "__main__":
    main()
