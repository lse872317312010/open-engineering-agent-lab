"""Private, source-agnostic read-only projection of reviewed Zhou observer evidence."""

import argparse
import hashlib
import json
import math
import os
from html import escape
from pathlib import Path

DOI = "10.3390/electronics15194502"
SOURCE_SHA = "5976879ea5eb7824f5660a9194b067a6e913576ea6932af3377073cd851e99e2"
RESULT_SHA = "dbe10a112cc134a39d6b541eafe23e3833d22469c082bd39ff1dfad1108f18dd"
RECEIPT_SHA = "786df69792255b86d9985004ce133640bb91a9e887d66cf9c7be8e6e0c2f5f3d"
ENTRY_SHA = "b9a4c3d7b292bcf74f43e11188fa0af6a12b1096c02f628b25f570dafe60e17e"
ROOT = Path(__file__).resolve().parents[2]
ENTRY = "benchmarks/zhou_variable_flux.py"
SCOPE = (
    "Conditional fixed-speed current-target proxy, prior applied stationary voltage hold; "
    "no source startup, speed loop, PLL, hardware, or original raw waveform."
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def checked_bytes(root, name, digest, size=None):
    path = root / name
    require(
        path.is_file() and path.resolve() == path and path.is_relative_to(root),
        "linked, escaped or missing Zhou evidence",
    )
    require(path.stat().st_size <= 1_000_000, "oversized Zhou evidence")
    raw = path.read_bytes()
    require(
        (size is None or len(raw) == size) and hashlib.sha256(raw).hexdigest() == digest,
        "Zhou evidence identity mismatch",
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
        "noncanonical Zhou evidence",
    )
    return obj


def load_zhou_variable_flux_projection(root, receipt_sha=RECEIPT_SHA):
    require(receipt_sha == RECEIPT_SHA, "untrusted Zhou receipt")
    root = Path(os.path.abspath(root))
    result = checked_json(root, "result.json", RESULT_SHA, 164413)
    receipt = checked_json(root, "receipt.json", RECEIPT_SHA, 283)
    checked_bytes(ROOT, ENTRY, ENTRY_SHA)
    require(
        receipt
        == dict(doi=DOI, entry_sha256=ENTRY_SHA, pdf_sha256=SOURCE_SHA, result_sha256=RESULT_SHA),
        "Zhou receipt scope mismatch",
    )
    require(
        result["doi"] == DOI
        and result["pdf_sha256"] == SOURCE_SHA
        and result["pdf_bytes"] == 74978292
        and result["strict_ingest_rejection"] == "empty or oversized input"
        and result["scope"] == SCOPE
        and result["scientific_acceptance"] is False,
        "Zhou source scope mismatch",
    )
    s = result["source"]
    require(
        math.isclose(s["rated_peak_current_a"], 1.27 / (1.5 * 5 * 0.0059))
        and math.isclose(s["conditional_torque_at_15a_nm"], 1.5 * 5 * 0.0059 * 15)
        and math.isclose(s["conditional_torque_at_15arms_nm"], 1.5 * 5 * 0.0059 * 15 * math.sqrt(2))
        and sum(x > 0 for x in s["speed_conservative_separation_rpm"]) == 3
        and sum(x > 0 for x in s["angle_conservative_separation_deg"]) == 2,
        "Zhou source comparison mismatch",
    )
    neg = result["negative"]
    require(
        neg["opposite_stays"] is True
        and neg["zero_state_stays"] is True
        and neg["opposite_objective"] == 0
        and neg["epsilon_zero"] == 0
        and neg["zero_delta_gain"] == 40000
        and neg["angle_eigenvalue_at_standstill"] == 1
        and math.isclose(neg["radial_eigenvalue_at_nominal_gain"], 1 - 0.0001 * 100000 * 0.0059**2),
        "Zhou observer negative evidence mismatch",
    )
    n = result["native"]
    require(
        n["held_intervals"] == 110000
        and n["observer_epochs"] == 2640000
        and n["compiler_max_wb"] == 0
        and 0 <= n["independent_max_a"] < 1e-6
        and n["command_clamps"] == 0,
        "Zhou native scope mismatch",
    )
    inventory = [
        (i, m, e)
        for i in ("zero", "opposite", "offset")
        for m in ("fixed", "compromise", "adaptive", "adaptive_next")
        for e in ("prior_applied", "future_command")
    ]
    branches = n["branches"]
    require(
        [(x["init"], x["mode"], x["epoch"]) for x in branches] == inventory,
        "Zhou branch inventory mismatch",
    )
    ticks = [*range(1, 110000, 1000), 110000]
    rows = {}
    for key, b in zip(inventory, branches, strict=True):
        require(
            len(b["trace"]) == 111
            and [p[0] for p in b["trace"]] == ticks
            and all(
                len(p) == 4
                and all(math.isfinite(v) for v in p)
                and abs(p[1]) <= math.pi
                and 40000 <= p[2] <= 100000
                and p[3] >= 0
                for p in b["trace"]
            )
            and 0 <= b["angle_rms_rad"] <= b["max_angle_rad"] <= math.pi
            and 40000 <= b["min_gain"] <= b["mean_gain"] <= 100000
            and 0 <= b["below_max_ticks"] <= 110000
            and len(b["load_window_max_deg"]) == 4
            and all(0 <= a <= 180 for a in b["load_window_max_deg"]),
            "Zhou retained sample mismatch",
        )
        rows[key] = b
    require(
        all(
            rows[i, "adaptive", "prior_applied"]["angle_rms_rad"]
            > rows[i, "fixed", "prior_applied"]["angle_rms_rad"]
            for i in ("zero", "opposite", "offset")
        )
        and rows["offset", "adaptive", "prior_applied"]["mean_gain"]
        != rows["offset", "adaptive_next", "prior_applied"]["mean_gain"],
        "Zhou conditional failure lost",
    )
    return dict(source=s, negative=neg, native=n, rows=rows)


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


def plot(rows, axis, title, keys):
    colors = ["#006b8d", "#b54b29", "#19833c", "#7858a4"]
    lo, hi = (-math.pi, math.pi) if axis == 1 else (40000, 100000)
    width, height = 640, 190

    def point(p):
        x = 40 + (width - 55) * p[0] / 110000
        y = 12 + (height - 40) * (hi - p[axis]) / (hi - lo)
        return f"{x:.2f},{y:.2f}"

    lines = []
    legend = []
    for key, color in zip(keys, colors, strict=True):
        pts = " ".join(point(p) for p in rows[key]["trace"])
        lines.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="1.5"/>')
        legend.append(f'<span style="color:{color}">{escape("/".join(key))}</span>')
    return (
        f"<figure><figcaption>{escape(title)}；每曲线111个实际保留点（连接线非原始全量波形）</figcaption>"
        f'<svg role="img" aria-label="{escape(title)}" viewBox="0 0 {width} {height}">'
        f'<path d="M40 12V{height - 28}H{width - 15}" fill="none" stroke="#777"/>'
        f'<text x="0" y="14">{hi:.2f}</text><text x="0" y="{height - 28}">{lo:.2f}</text>'
        f'<text x="40" y="{height - 6}">0 s</text>'
        f'<text x="{width - 48}" y="{height - 6}">11 s</text>'
        + "".join(lines)
        + "</svg><div>"
        + " | ".join(legend)
        + "</div></figure>"
    )


def render_local_zhou_variable_flux(view):
    s, n, neg, rows = (view[k] for k in ("source", "native", "negative", "rows"))
    source_rows = []
    changes = ("0→0.2", "0.2→0.4", "0.4→0.2", "0.2→0")
    for i, label in enumerate(changes):
        source_rows.append(
            [
                label,
                f"{s['table12_speed_percent'][i]:.2f}%",
                f"{s['speed_conservative_separation_rpm'][i]:.2f}",
                f"{s['table12_angle_percent'][i]:.2f}%",
                f"{s['angle_conservative_separation_deg'][i]:.2f}",
            ]
        )
    cases = []
    for key, b in rows.items():
        cases.append(
            [
                *key,
                f"{b['angle_rms_rad']:.6f}",
                f"{b['mean_gain']:.2f}",
                f"{b['min_gain']:.2f}",
                b["below_max_ticks"],
                " / ".join(f"{x:.3f}" for x in b["load_window_max_deg"]),
            ]
        )
    keys = [
        ("zero", m, "prior_applied") for m in ("fixed", "compromise", "adaptive", "adaptive_next")
    ]
    gains = [
        ("offset", "adaptive", "prior_applied"),
        ("offset", "adaptive_next", "prior_applied"),
        ("opposite", "adaptive", "prior_applied"),
        ("zero", "adaptive", "future_command"),
    ]
    return (
        '<section class="zhou-variable-flux-evidence" aria-label="Zhou 变步长磁链观测器">'
        "<h2>Zhou：I/F 启动及变步长非线性磁链观测器（源条件局部检验）</h2>"
        f"<p>DOI {DOI}；47页，74,978,292 B，CC BY。"
        "原 PDF 严格导入拒绝：empty or oversized input；没有清洗替代。"
        "独立人工核读 Eq20 后形成类型化单轴转录，编译仅验证此方程。"
        "没有作者启动、PLL、速度闭环、原始波形或硬件验证。</p>"
        "<h3>源报告数字及不确定边界</h3>"
        "<p>Table 2/5：24 V，5极对，Rs=0.035 Ω，Ld=Lq=85 µH，ψ=0.0059 Wb，"
        "100 µs，10 kHz；源电流限值15 A，峰值/RMS约定未确定。"
        f"1.27 Nm 按恒参数幅值不变模型需 {s['rated_peak_current_a']:.3f} Apeak；"
        f"15 Apeak/Arms分别对应 {s['conditional_torque_at_15a_nm']:.3f}/"
        f"{s['conditional_torque_at_15arms_nm']:.3f} Nm。条件差异，不判定作者错误。</p>"
        "<p>Table 11 源额外固定增益 vs 变步长（仿真对照）峰值/RMS/稳定时间/最大角度/稳态误差："
        f"{escape(str(s['table11_fixed']))} vs {escape(str(s['table11_variable']))}。"
        "Table 12 原报告负载变化，严格区间分离速度3/4、角度2/4；"
        "负间隙表示不确定，非统计置信检验。</p>"
        + table(
            ("负载变化 Nm", "速度误差降幅", "保守间隔 rpm", "角度误差降幅", "保守间隔 deg"),
            source_rows,
        )
        + "<h3>源公式负例与条件实验</h3>"
        "<p>Eq20–27：γ=40,000–100,000，β=0.8，1+α=1.1，ε=0.01 f(0)。"
        "正确幅值但相反角度在静止零输入时同样满足零目标函数；零状态也保持不变。"
        f"ε=0 时近零增加增益分支为空，零目标增量保持γ={neg['zero_delta_gain']:.0f}；"
        f"名义径向离散特征值={neg['radial_eigenvalue_at_nominal_gain']:.7f}，方向特征值=1。"
        "这些不是全局稳定性或作者错误的结论。</p>"
        f"<p>1200 rpm固定真值速度，按源2/4.5/7/9.5 s负载时点映射电流目标；"
        "无机械/PLL反馈，前次实际施加电压与未施加后次指令对照，同/下一电流样本目标函数分别计算。"
        f"{n['held_intervals']:,} 原生保持区间，{n['observer_epochs']:,} 观测更新，"
        f"独立解析电流最大差 {n['independent_max_a']:.3e} A，"
        f"编译差 {n['compiler_max_wb']:.0f} Wb，指令限幅 {n['command_clamps']}。"
        "24个条件均保留，变步长在本条件下未优于固定高增益。"
        "四负载窗口是直接磁链角度偏差前0.2s最大值，非作者PLL角度或转速误差。</p>"
        + table(
            (
                "初值",
                "增益策略",
                "电压epoch",
                "全程角RMS rad",
                "平均γ",
                "最小γ",
                "低于上限点数",
                "4负载窗口最大角 deg",
            ),
            cases,
        )
        + plot(rows, 1, "零磁链初值、实际施加电压：直接估计角度误差", keys)
        + plot(rows, 2, "不同初值、电流/电压采样时序：实际增益", gains)
        + f"<details><summary>内容身份</summary><p>源 SHA256 {SOURCE_SHA}<br>结果 {RESULT_SHA}<br>"
        f"回执 {RECEIPT_SHA}<br>代码 {ENTRY_SHA}</p></details></section>"
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    out = render_local_zhou_variable_flux(load_zhou_variable_flux_projection(args.root))
    with args.out.open("x", encoding="utf-8") as f:
        f.write(
            '<!doctype html><html lang="zh"><meta charset="utf-8"><title>Zhou局部证据</title>'
            "<style>body{font-family:system-ui;margin:2rem;max-width:1150px}table{border-collapse:collapse}"
            "td,th{padding:6px;border:1px solid #aaa}svg{max-width:100%;display:block}</style>"
            + out
            + "</html>\n"
        )


if __name__ == "__main__":
    main()
