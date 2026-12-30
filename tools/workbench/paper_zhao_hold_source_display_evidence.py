"""Private numerical-only Zhao original-display companion evidence."""

import argparse
import hashlib
import json
import math
import os
from html import escape
from pathlib import Path

DOI = "10.3390/machines14091041"
PDF = "301f31233fedf25d7ed3705592d6044b53fecebdb5df29325d1ccdf3f2d69e67"
RESULT = "6d3a73f6af77fa2cb3290c2e67461bbab15e25447f84e797d038e432c6741228"
RECEIPT = "e22541c1734ea7cff39bfb3d4012151ec3a103cb4190744d997d09f2d12e1828"
ENTRY = "71ce48db02f1f264b198f2c3b097784bfe66a7faf3494467b9c11fbd0f1f8930"
ROOT = Path(__file__).resolve().parents[2]
PPM = {
    "20": "fd345e13e43063ef813080359bc9cc4773b8ea5f3966dc786a8786fedc22962c",
    "22": "342db39801ca1e1a276a5f3f1fc7455fea00e7b9fb5f59332679e4ea95ddc1c5",
}
CORE = {
    "benchmarks/zhao_hold_source_display.py": ENTRY,
    "benchmarks/zhu_deadbeat_prediction.py": (
        "ac2b264124bdfaf673bcf18dbfbffaad75f0204dde86bd938062dfe3b35f5434"
    ),
    "benchmarks/frontier_zhao_voltage.py": (
        "d3267f6dc25474feb779db51a94fd05e444cb4bc428c1c25afacd11ecb2bbf66"
    ),
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
GLYPHS = [
    [3, 1545, 1],
    [4, 651, 1],
    [4, 1466, 1],
    [4, 1501, 1],
    [5, 323, 18],
    [5, 340, 19],
    [6, 505, 18],
    [6, 515, 19],
    [7, 2201, 16],
    [7, 2203, 17],
    [7, 2205, 1],
    [9, 177, 1],
    [10, 109, 8],
    [10, 1962, 16],
    [10, 1964, 17],
    [11, 857, 18],
    [11, 876, 19],
    [16, 201, 2],
    [16, 203, 1],
    [16, 205, 3],
]


def require(ok, why):
    if not ok:
        raise ValueError(why)


def pinned(root, name, digest, size=None):
    p = root / name
    require(
        p.is_file() and p.resolve() == p and p.is_relative_to(root),
        "missing, linked or escaped Zhao evidence",
    )
    require(p.stat().st_size <= 1_000_000, "oversized Zhao evidence")
    raw = p.read_bytes()
    require(
        (size is None or size == len(raw)) and hashlib.sha256(raw).hexdigest() == digest,
        "Zhao evidence identity mismatch",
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
        "noncanonical Zhao evidence",
    )
    return obj


def within(interval, x):
    return len(interval) == 2 and interval[0] <= x <= interval[1]


def load_zhao_hold_source_display_projection(root, receipt_sha=RECEIPT):
    require(receipt_sha == RECEIPT, "untrusted Zhao receipt")
    root = Path(os.path.abspath(root))
    r = checked_json(root, "result.json", RESULT, 6101)
    receipt = checked_json(root, "receipt.json", RECEIPT, 280)
    for path, digest in CORE.items():
        pinned(ROOT, path, digest)
    require(
        receipt == dict(doi=DOI, pdf_sha256=PDF, entry_sha256=ENTRY, result_sha256=RESULT)
        and r["doi"] == DOI
        and r["pdf_sha256"] == PDF
        and r["pdf_size"] == 9194166
        and r["ppm_sha256"] == PPM
        and r["scientific_acceptance"] is False
        and r["scope"]
        == (
            "Source display bounds only; no original raw traces, "
            "no independent hardware or author ASMO/PLL reproduction."
        ),
        "Zhao source and scope mismatch",
    )
    require(
        r["intake"]
        == dict(
            status="rejected",
            reason="empty or invalid page text; no OCR or guess fallback",
            raw_bytes=64501,
            raw_sha256="0f257209c32e0c11aba7d5107df2062c1c4a2f1620b7b42b4d98f2025f9e04d1",
            control_glyphs=GLYPHS,
        ),
        "Zhao strict source refusal mismatch",
    )
    s = r["source"]
    require(
        s
        == dict(
            load_step_nm=0.5,
            mechanical_rpm=1000,
            speed_visualization_window_ms=45,
            error_visualization_window_ms=30,
            recovery_band_percent=2,
            recovery_required_ms=50,
            n=3,
            phase_current_thd_percent=[5.94, 4.26, 3.14],
            source_compensates_observer_voltage=True,
            source_hold_display_quantization_explicit=True,
            table2_sample_hz=10000,
            table2_pwm_hz=10000,
        ),
        "Zhao metric/port mismatch",
    )
    require(
        [x["guard_px"] for x in r["figure13"]] == [3, 6]
        and [x["guard_px"] for x in r["figure16"]] == [3, 6],
        "Zhao guard inventory mismatch",
    )
    for branch in r["figure13"]:
        require(
            [x["scheme"] for x in branch["rows"]] == ["B", "RTLS", "E"],
            "Zhao source branch mismatch",
        )
        for row, (drop, drop_sd, rec, rec_sd) in zip(
            branch["rows"],
            [(55.04, 1.43, 1.364, 0.079), (47.51, 1.24, 0.867, 0.050), (42.30, 1.10, 0.827, 0.048)],
            strict=True,
        ):
            require(
                within(row["visible_drop_interval_rpm"], drop)
                and row["summary_drop_mean_rpm"] == drop
                and row["summary_drop_sd_rpm"] == drop_sd
                and row["summary_recovery_mean_s"] == rec
                and row["summary_recovery_sd_s"] == rec_sd
                and row["visible_reentry_interval_s"][1] < rec
                and row["summary_mean_outside_display"] is True
                and row["visible_after_crossing_below_with_guard"] == 0,
                "Zhao source recovery ambiguity lost",
            )
    for row in r["figure16"]:
        require(
            within(row["hold_start_interval_s"], 0.920)
            and within(row["hold_end_interval_s"], 1.080)
            and within(row["duration_interval_s"], 0.16)
            and within(row["measured_current_zero_interval_s"], 0.934)
            and row["source_hold_min_updates"] == 16
            and row["source_slow_hz"] == 100
            and row["release_current_a"] == 0.30
            and row["release_required_updates"] == 2
            and row["raw_health_sequence_available"] is False
            and row["exact_equation30_hold_stored_register_changes_v"] == 0
            and math.isclose(row["visible_hold_voltage_center_v"], 0.61432, abs_tol=1e-8)
            and row["source_voltage_hold_v"] == 0.6143
            and row["source_display_delta_v"] == 4e-5
            and math.isclose(row["pixel_guard_v"], row["guard_px"] * 0.002 / 75, rel_tol=1e-12)
            and row["pixel_guard_v"] > row["source_display_delta_v"]
            and row["delta_independently_resolved"] is False,
            "Zhao HOLD evidence mismatch",
        )
    # Numeric aggregates only; omit internal digitizer pixel coordinates.
    return dict(
        source=s,
        figure13=[
            dict(
                guard_px=x["guard_px"],
                rows=[{k: v for k, v in y.items() if not k.endswith("_px")} for y in x["rows"]],
            )
            for x in r["figure13"]
        ],
        figure16=r["figure16"],
    )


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


def interval(value, precision=4):
    return "–".join(f"{x:.{precision}f}" for x in value)


def render_local_zhao_hold_source_display(view):
    f13, f16 = view["figure13"], view["figure16"]
    rows = [
        [
            branch["guard_px"],
            x["scheme"],
            f"{x['visible_drop_rpm']:.3f}",
            interval(x["visible_drop_interval_rpm"], 3),
            f"{x['summary_drop_mean_rpm']:.2f} ± {x['summary_drop_sd_rpm']:.2f}",
            interval(x["visible_reentry_interval_s"]),
            f"{x['summary_recovery_mean_s']:.3f} ± {x['summary_recovery_sd_s']:.3f}",
            "区间不重叠",
        ]
        for branch in f13
        for x in branch["rows"]
    ]
    hold = [
        [
            x["guard_px"],
            interval(x["hold_start_interval_s"]),
            interval(x["hold_end_interval_s"]),
            interval(x["duration_interval_s"]),
            interval(x["measured_current_zero_interval_s"]),
            f"{x['visible_hold_voltage_center_v']:.5f}",
            f"{1e6 * x['visible_hold_centerline_span_v']:.1f}",
            f"{1e6 * x['pixel_guard_v']:.0f}",
            "不可独立分辨",
        ]
        for x in f16
    ]
    return (
        '<section class="zhao-hold-source-display-evidence" aria-label="Zhao原始图表证据">'
        "<h2>Zhao 2026：逆变器非线性补偿——原始图表补充核查</h2>"
        f"<p>DOI {DOI}，原版CC BY，25页、9,194,166 B。"
        "严格导入拒绝20个控制字符，保留原字节、提取散列和偏移，不以清洗文本替代。"
        "这是先前原生观测器电压端口条件实验的独立补充，不替换既有实验或增加科学验收。</p>"
        "<h3>图13：源显示与原始记录恢复指标分开</h3>"
        "<p>源1000 rpm、0→0.5 Nm，图13(a)编码器速度采用45 ms滑动平均，"
        "误差图采用30 ms；每组3条记录独立计算。"
        "原始恢复定义：回到±2%（980–1020 rpm）并持续50 ms。"
        "下表3/6像素保守显示区间不跨虚线间隙插值，不推断原始记录连续保持。"
        "显示最低转速跌落与报告均值兼容；显示再入时间均早于单独报告的恢复均值。"
        "这两种口径不等同，原始记录缺失，不能据此指称作者错误。</p>"
        + table(
            (
                "像素保护",
                "方案",
                "显示跌落 rpm",
                "显示区间 rpm",
                "报告跌落均值±SD rpm",
                "显示再入 s",
                "报告恢复均值±SD s",
                "比较",
            ),
            rows,
        )
        + "<h3>图16：HOLD时间与电压不变性的分辨力</h3>"
        "<p>硬件源报告1500→900→1500 rpm，10 kHz电流及PWM，100 Hz幅值更新。"
        "反转参考触发HOLD .920 s，真实电流过零 .934 s，回TRACK 1.080 s。"
        "16慢周期（0.160 s）最短冻结，释放条件|iq|≥.30 A且同号、"
        "健康状态连续2次满足。显示区间与报告时刻兼容，原始健康状态和寄存器序列未提供。</p>"
        + table(
            (
                "像素保护",
                "起点 s",
                "终点 s",
                "持续 s",
                "过零 s",
                "电压中心 V",
                "可见中心线跨度 µV",
                "像素保护 µV",
                "标注40 µV样间变化",
            ),
            hold,
        )
        + "<p>Eq30在χ=0时存储V̂inv[ℓ+1]=V̂inv[ℓ]，"
        "寄存器变化严格为0；源文明确允许显示/读出量化。"
        "图中中心 .61432 V、显示中心线跨度约53.3 µV，"
        "3像素纵向保护为80 µV，6像素为160 µV，"
        "不能独立验证标注40 µV的最大样间变化，也不证明实际漂移。"
        "补偿作用于观测器重构电压，不改写物理PWM电压。源图14报告相电流THD₂:₂₀为5.94/4.26/3.14%，仅2–20次谐波（非全频谱），"
        "并非本诊断重新计算；未复现作者ASMO/PLL、原始波形或实际硬件。</p>"
        + f"<details><summary>内容身份</summary><p>PDF {PDF}<br>结果 {RESULT}<br>回执 {RECEIPT}<br>"
        f"入口 {ENTRY}<br>三项依赖/既有原生入口校验通过</p></details></section>"
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    fragment = render_local_zhao_hold_source_display(
        load_zhao_hold_source_display_projection(a.root)
    )
    with a.out.open("x", encoding="utf-8") as f:
        f.write(
            '<!doctype html><html lang="zh"><meta charset="utf-8"><title>Zhao原始显示证据</title>'
            "<style>body{font-family:system-ui;margin:2rem}table{border-collapse:collapse}"
            "th,td{padding:6px;border:1px solid #aaa}</style>" + fragment + "</html>\n"
        )


if __name__ == "__main__":
    main()
