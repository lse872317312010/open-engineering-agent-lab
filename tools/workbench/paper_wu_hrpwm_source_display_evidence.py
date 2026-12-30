"""Private numerical-only HRPWM original display companion."""

import argparse
import hashlib
import json
import math
import os
from html import escape
from pathlib import Path

DOI = "10.3390/act14040181"
PDF = "2a108c4321aa77e714f72f4e13734e228bd5fb84e4e0d86f09d27fb4151fa3c6"
RESULT = "3ec2c4da0b2aacc552331adfb015fec216beda870eb980cd2d723c52f4074324"
RECEIPT = "e6f50efa29cb804366aace2fc845567cfee383c9c85b000a26cd889badc5ec64"
ENTRY = "51dc238e35c2b14089b3f1b5d6254e17774faf15b584b848e04b6f5cc2a491bc"
ROOT = Path(__file__).resolve().parents[2]
PPM = {
    "11": "64b34aeaa7cc9a09c24e99f7ee5a7ff4664e2ab3d52d7968e4e67d9b8c26a0da",
    "14": "721c15a807e48e328667ae59380292ddc6bed6a6b300f63530da87bc4da9dae0",
}
CORE = {
    "benchmarks/wu_hrpwm_source_display.py": ENTRY,
    "benchmarks/frontier_wu_hrpwm.py": (
        "74e5bd7e1c1276173cc97c925d75e995bcc9f4264b3d90a7e09681e5b0cd2587"
    ),
    "benchmarks/zhu_deadbeat_prediction.py": (
        "ac2b264124bdfaf673bcf18dbfbffaad75f0204dde86bd938062dfe3b35f5434"
    ),
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pinned(root, name, digest, size=None):
    p = root / name
    require(
        p.is_file() and p.resolve() == p and p.is_relative_to(root),
        "missing, linked or escaped HRPWM evidence",
    )
    require(p.stat().st_size <= 1_000_000, "oversized HRPWM evidence")
    raw = p.read_bytes()
    require(
        (size is None or len(raw) == size) and hashlib.sha256(raw).hexdigest() == digest,
        "HRPWM evidence identity mismatch",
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
        "noncanonical HRPWM evidence",
    )
    return obj


def within(interval, x):
    return len(interval) == 2 and interval[0] <= x <= interval[1]


def close(a, b):
    return math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)


def load_wu_hrpwm_source_display_projection(root, receipt_sha=RECEIPT):
    require(receipt_sha == RECEIPT, "untrusted HRPWM receipt")
    root = Path(os.path.abspath(root))
    r = checked_json(root, "result.json", RESULT, 6194)
    receipt = checked_json(root, "receipt.json", RECEIPT, 275)
    for path, digest in CORE.items():
        pinned(ROOT, path, digest)
    require(
        receipt == dict(doi=DOI, pdf_sha256=PDF, entry_sha256=ENTRY, result_sha256=RESULT)
        and r["doi"] == DOI
        and r["pdf_sha256"] == PDF
        and r["pdf_size"] == 37468741
        and r["ppm_sha256"] == PPM
        and r["scientific_acceptance"] is False
        and r["scope"]
        == (
            "Independent display aperture only; no raw current, oscilloscope samples "
            "or original experimental reproduction."
        ),
        "HRPWM source/scope mismatch",
    )
    require(
        r["intake"]
        == dict(pdf_bytes=37468741, reason="empty or oversized input", status="rejected"),
        "HRPWM oversize source refusal mismatch",
    )
    f11, f15 = r["figure11"], r["figure15"]
    require(
        [x["guard_px"] for x in f11] == [3, 6] and [x["guard_px"] for x in f15] == [3, 6],
        "HRPWM aperture inventory mismatch",
    )
    for item in f11:
        require(
            item["source_resolution_ps"] == 800
            and item["source_deadtime_ns"] == 4
            and item["source_jitter_rms_ps"] == 31.7
            and item["jitter_independently_resolved"] is False
            and item["single_pixel_guard_ps"] > item["source_jitter_rms_ps"]
            and within(item["scope_cursor_deadtime_interval_ns"], 4)
            and item["period_from_counts_us"] == 12.8
            and item["printed_period_us"] == 1.28
            and item["scope_frequency_khz"] == 78.12451
            and [x["edge"] for x in item["rows"]] == ["positive_rise", "negative_fall"],
            "HRPWM source timing mismatch",
        )
        for row in item["rows"]:
            require(
                row["visible_edges"] == 16
                and row["consecutive_gaps"] == 15
                and row["all_adjacent_intervals_include_800"] is True
                and within(row["mean_spacing_interval_ps"], 800),
                "HRPWM edge inventory mismatch",
            )
    require(
        not within(f11[0]["midpoint_gap_interval_ns"], 4)
        and within(f11[1]["midpoint_gap_interval_ns"], 4),
        "HRPWM midpoint negative lost",
    )
    for item in f15:
        require(
            item["source_sine_hz"] == 5
            and item["source_sine_amplitude_ma"] == 10
            and item["source_sine_offset_ma"] == 30
            and item["source_hrpwm_enable_s"] == 0.2
            and item["source_host_observation_hz"] == 40000
            and item["source_pwm_hz"] == 78125
            and [x["mode"] for x in item["rows"]] == ["CA-PWM", "CA-HRPWM"],
            "HRPWM source current context mismatch",
        )
        for row, reported in zip(item["rows"], (4.0, 2.0), strict=True):
            require(
                row["source_reported_max_ripple_ma"] == reported
                and within(row["main"]["vertical_only_interval_ma"], reported)
                and row["zoom"]["detrended_span_ma"] < row["main"]["detrended_span_ma"]
                and row["main"]["visible_columns"] == 232
                and row["zoom"]["visible_columns"] == 222,
                "HRPWM display current context mismatch",
            )
        old, new = item["rows"]
        require(
            close(
                item["display_main_reduction_percent"],
                100 * (1 - new["main"]["detrended_span_ma"] / old["main"]["detrended_span_ma"]),
            )
            and new["main"]["fixed_fit_time_and_vertical_interval_ma"][1]
            > old["main"]["fixed_fit_time_and_vertical_interval_ma"][0]
            and new["zoom"]["fixed_fit_time_and_vertical_interval_ma"][1]
            < old["zoom"]["fixed_fit_time_and_vertical_interval_ma"][0],
            "HRPWM current aperture uncertainty lost",
        )
    return dict(figure11=f11, figure15=f15)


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


def interval(v, places=3):
    return "–".join(f"{x:.{places}f}" for x in v)


def render_local_wu_hrpwm_source_display(view):
    f11, f15 = view["figure11"], view["figure15"]
    edges = [
        [
            x["guard_px"],
            r["edge"],
            r["visible_edges"],
            r["consecutive_gaps"],
            f"{r['mean_spacing_ps']:.3f}",
            interval(r["mean_spacing_interval_ps"]),
            f"{r['adjacent_min_ps']:.3f}–{r['adjacent_max_ps']:.3f}",
            "全含800",
        ]
        for x in f11
        for r in x["rows"]
    ]
    timing = [
        [
            x["guard_px"],
            f"{x['scope_cursor_deadtime_ns']:.4f}",
            interval(x["scope_cursor_deadtime_interval_ns"]),
            f"{x['first_edge_band_midpoint_gap_ns']:.4f}",
            interval(x["midpoint_gap_interval_ns"]),
            f"{x['single_pixel_guard_ps']:.1f}",
            "不可独立分辨31.7",
        ]
        for x in f11
    ]
    currents = [
        [
            x["guard_px"],
            r["mode"],
            f"{r['fitted_display_offset_ma']:.3f}",
            f"{r['fitted_display_amplitude_ma']:.3f}",
            f"{r['main']['detrended_span_ma']:.4f}",
            interval(r["main"]["vertical_only_interval_ma"]),
            interval(r["main"]["fixed_fit_time_and_vertical_interval_ma"]),
            r["source_reported_max_ripple_ma"],
            f"{r['zoom']['detrended_span_ma']:.4f}",
            interval(r["zoom"]["fixed_fit_time_and_vertical_interval_ma"]),
        ]
        for x in f15
        for r in x["rows"]
    ]
    return (
        '<section class="wu-hrpwm-source-display-evidence" aria-label="Wu HRPWM原始显示证据">'
        "<h2>Wu &amp; Wu 2025：高分辨率PWM原始图表补充核查</h2>"
        f"<p>DOI {DOI}，原版CC BY，22页、37,468,741 B。严格导入因超出大小上限拒绝，"
        "使用已核验原版及图11/15精确渲染数值证据，不绕过严格导入。"
        "保留之前的序列器、条件电流环及独立证据。</p>"
        "<h3>图11：实际显示的边沿间隔与死区</h3>"
        "<p>源实际PWM约78.12451 kHz，由示波器频率换算周期12.80008 µs；"
        "16000×800 ps=12.8 µs，保留原文1.28 µs印刷差。"
        "显示局部网格2 ns/div，10格936px。16个正上升、16个负下降边沿簇，"
        "各15间隔，30个间隔在3/6像素保护均含800 ps。"
        "独立显示均值797.009/799.858 ps，非原始脉冲样本。</p>"
        + table(
            ("保护 px", "边沿", "簇数", "间隔数", "均值 ps", "均值区间 ps", "相邻范围 ps", "间隔"),
            edges,
        )
        + "<p>示波器光标间隔3.9957 ns，兼容源4 ns。"
        "首对颜色边沿中段间隔4.1880 ns，3px区间不含4 ns、6px含4 ns。"
        "两者测量电平定义未确认，不能等同，不能据此指称作者死区错误。"
        "源31.7 ps RMS抖动低于3px约64.1 ps保护，显示无法独立核查。</p>"
        + table(
            ("保护 px", "光标 ns", "光标区间 ns", "中段间隔 ns", "中段区间 ns", "保护 ps", "抖动"),
            timing,
        )
        + "<h3>图15：条件显示去趋势幅值，不是作者原始纹波</h3>"
        "<p>源5 Hz正弦、10 mA幅度、30 mA偏置，.2 s使能HRPWM，主机观察40 kSPS，"
        "不是40 kHz电流环采样或PWM速率。分别拟合主图两段5 Hz显示中心线，"
        "同一拟合用于局部放大图。主图去趋势跨度4.6394/2.2996 mA，"
        "缩减50.433%，3px纵向区间含源报告最大纹波4/2 mA。"
        "同时计及横向时刻的固定拟合区间重叠，不能声称严格匹配原始纹波。"
        "局部放大跨度3.1138/1.3353 mA，两种保护区间均分开，"
        "局部窗口非全工况最大。固定拟合读图误差不是统计置信区间，"
        "未取得原始数据、测量口径或独立硬件复现。</p>"
        + table(
            (
                "保护 px",
                "方案",
                "偏置 mA",
                "幅度 mA",
                "主跨度 mA",
                "纵向区间 mA",
                "固定拟合时刻+纵向 mA",
                "源最大 mA",
                "局部跨度 mA",
                "局部组合区间 mA",
            ),
            currents,
        )
        + f"<details><summary>内容身份</summary><p>PDF {PDF}<br>结果 {RESULT}<br>回执 {RECEIPT}<br>"
        f"入口 {ENTRY}<br>三项依赖/既有入口校验通过</p></details></section>"
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    fragment = render_local_wu_hrpwm_source_display(load_wu_hrpwm_source_display_projection(a.root))
    with a.out.open("x", encoding="utf-8") as f:
        f.write(
            '<!doctype html><html lang="zh"><meta charset="utf-8"><title>HRPWM原始显示证据</title>'
            "<style>body{font-family:system-ui;margin:2rem}table{border-collapse:collapse}"
            "th,td{padding:6px;border:1px solid #aaa}</style>" + fragment + "</html>\n"
        )


if __name__ == "__main__":
    main()
