"""Private Alzayed current/voltage source witness, stdlib only."""

import argparse
import hashlib
import json
import math
import os
from html import escape
from pathlib import Path

DOI = "10.3390/designs10040068"
SOURCE_SHA = "b6f872d929b5f36c59d951cee2d5255f1d003cdf1717a7f67cabccb027f173fd"
PAGES = [
    "1d94449cec50a6afda313f143ab97fdcd8c329c98c69e8aff1014aa78d5d1e2a",
    "cdc80b51b5e72d038d9e31f4d1cd6fd7aa424f91de9b73d00dd2b8813e380692",
]
RESULT_SHA = "af5e4eda7f478c3f37e2778193ed672dccb64c02259dda10d50e0d10566f524b"
RECEIPT_SHA = "992fa8d37bc1442fc36f80e01ae789cbf2ef34a4259f723f78c34f7cd4ab03c6"
ENTRY_SHA = "839ff7554cb62b435024ae562ee7e261911efa9af1c0deccb7b58d6d41ce0d00"
ENTRY = "benchmarks/alzayed_direct_voltage.py"
ROOT = Path(__file__).resolve().parents[2]


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def checked(root, name, digest, size=None):
    path = root / name
    require(
        path.is_file() and path.resolve() == path and path.is_relative_to(root),
        "linked, escaped or missing Alzayed evidence",
    )
    require(path.stat().st_size <= 1_000_000, "oversized Alzayed evidence")
    raw = path.read_bytes()
    require(
        (size is None or len(raw) == size) and hashlib.sha256(raw).hexdigest() == digest,
        "Alzayed evidence identity mismatch",
    )
    return raw


def checked_json(root, name, digest, size):
    raw = checked(root, name, digest, size)
    value = json.loads(raw)
    require(
        type(value) is dict
        and (
            json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
        ).encode()
        == raw,
        "noncanonical Alzayed JSON",
    )
    return value


def close(a, b):
    return math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)


def max_torque(peak):
    delta = 0.0083 - 0.0042
    d = (0.108 - math.sqrt(0.108**2 + 8 * delta**2 * peak**2)) / (4 * delta)
    return 4.5 * (0.108 - delta * d) * math.sqrt(peak**2 - d**2)


def load_alzayed_direct_voltage_projection(root, receipt_sha=RECEIPT_SHA):
    require(receipt_sha == RECEIPT_SHA, "untrusted Alzayed receipt")
    root = Path(os.path.abspath(root))
    result = checked_json(root, "result.json", RESULT_SHA, 65806)
    receipt = checked_json(root, "receipt.json", RECEIPT_SHA, 542)
    checked(ROOT, ENTRY, ENTRY_SHA)
    require(
        receipt
        == dict(
            schema="oeal.alzayed-direct-voltage/1",
            doi=DOI,
            source_sha256=SOURCE_SHA,
            source_page_sha256=PAGES,
            benchmark_sha256=ENTRY_SHA,
            result_sha256=RESULT_SHA,
            hardware_acceptance=False,
            scientific_acceptance=False,
        ),
        "Alzayed receipt scope mismatch",
    )
    require(
        result["doi"] == DOI
        and result["source_sha256"] == SOURCE_SHA
        and result["source_pages"] == PAGES
        and result["source_bytes"] == 3839701
        and result["hardware_acceptance"] is False
        and result["scientific_acceptance"] is False
        and result["literal_eq5_compiler_rejection"] == "addition/subtraction dimensions differ"
        and result["candidate_spec_sha256"]
        == "0eee0cfa3faa0fb768f582e61a6dd71255b7ae4d0afec0fb5ff5e9224d1cf800",
        "Alzayed source/model scope mismatch",
    )
    intake = result["intake"]
    require(
        intake
        == dict(
            status="rejected",
            reason="empty or invalid page text; no OCR or guess fallback",
            raw_extract_bytes=55379,
            raw_extract_sha256="673ce1d9d870c345953cff6130144c6a2e56a91767c0bcba0517f5ee9d1e68f0",
            typed_transcription_sha256="e5f178bcc7a1b3ccd6b7d8b9ed23ec67bace60bbe3a6a9ab4cca1821466cf6e3",
            page_control_glyph_locations=[
                [4, 897, 16],
                [4, 900, 17],
                [7, 818, 1],
                [7, 883, 1],
                [7, 1237, 16],
                [7, 1299, 17],
                [13, 894, 17],
                [13, 897, 21],
                [13, 899, 17],
                [13, 902, 16],
                [13, 910, 20],
                [13, 911, 16],
            ],
        ),
        "Alzayed extraction identity mismatch",
    )
    grid = result["grid"]
    require(
        grid["grid_points"] == 102051
        and close(grid["conditional_base_v"], 350 / math.sqrt(3))
        and grid["no_load_independent_current_a"] == [0.0, 0.0]
        and grid["no_load_literal_current_a"][0] < -50
        and grid["literal_inverse_torque_max_error_nm"] > 70.0
        and grid["literal_expansion_max_error_nm"] > 0.4
        and grid["corrected_expansion_max_error_nm"] < 1e-12
        and [r["omega_reading"] for r in grid["rated_eq7_literal"]] == ["mechanical", "electrical"]
        and grid["rated_eq7_literal"][0]["printed_torque_nm"] < 0
        and grid["rated_eq7_literal"][1]["printed_torque_nm"] < 2,
        "Alzayed literal/candidate grid negative lost",
    )
    figures = result["source_figures"]
    require(
        close(
            figures["phase_peak_bound_a"],
            max(abs(v) for v in figures["phase_peak_display"]["guarded_envelope"]),
        )
        and close(
            figures["rms_derived_peak_bound_a"],
            math.sqrt(2) * figures["rms_display"]["guarded_envelope"][1],
        )
        and close(max_torque(figures["phase_peak_bound_a"]), figures["phase_peak_torque_upper_nm"])
        and close(
            max_torque(figures["rms_derived_peak_bound_a"]), figures["rms_peak_torque_upper_nm"]
        )
        and close(max_torque(figures["required_load_peak_a"]), 19.8)
        and close(figures["required_load_peak_a"] / math.sqrt(2), figures["required_load_rms_a"])
        and figures["phase_peak_torque_upper_nm"] < 8
        and figures["rms_peak_torque_upper_nm"] < 8,
        "Alzayed displayed current/torque bound mismatch",
    )
    peaks = figures["transient_peak_reductions"]
    require(
        [(r["name"], r["reported_pct"]) for r in peaks]
        == [("startup", 64), ("load", 34), ("unload", 11), ("stop", 96)],
        "Alzayed source transient inventory mismatch",
    )
    transient = []
    for r in peaks:
        base = r["baseline"]["envelope"][1]
        dyn = r["dynamic"]["envelope"][1]
        low, high = r["guarded_reduction_pct"]
        require(
            close(r["reduction_pct"], 100 * (1 - dyn / base)) and low <= r["reported_pct"] <= high,
            "Alzayed visible improvement scope mismatch",
        )
        transient.append(
            [
                r["name"],
                f"{base:.3f}",
                f"{dyn:.3f}",
                r["reported_pct"],
                f"{r['reduction_pct']:.3f}",
                f"{low:.3f}–{high:.3f}",
            ]
        )
    table2 = []
    for r in result["source_table2"]:
        require(
            close(r["reciprocal_iae_ratio_pct"], 734.3 / r["source_iae_rpm_s"] * 100)
            and close(r["iae_reduction_pct"], (1 - r["source_iae_rpm_s"] / 734.3) * 100),
            "Alzayed source metric normalization mismatch",
        )
        table2.append(
            [
                r["method"],
                r["source_iae_rpm_s"],
                r["source_is_as"],
                r["source_idc_as"],
                f"{r['reciprocal_iae_ratio_pct']:.3f}",
                f"{r['iae_reduction_pct']:.3f}",
            ]
        )
    require(len(table2) == 4, "Alzayed source performance inventory mismatch")
    cases = result["cases"]
    require(
        [(r["speed_rpm"], r["initial_torque_nm"], r["hold_ticks"], r["angle"]) for r in cases]
        == [
            (speed, tq, hold, mode)
            for speed, tq in ((1800.0, 19.8), (500.0, 10.0), (10.0, 10.0), (-500.0, -10.0))
            for hold in (1, 5)
            for mode in ("atan", "atan2")
        ],
        "Alzayed native inventory mismatch",
    )
    rows = []
    selected = {}
    for c in cases:
        if c["status"] == "current_guard":
            require(
                c["ticks"] < 2000 and math.hypot(*c["terminal"]) > 100 and "trace" not in c,
                "Alzayed current guard negative lost",
            )
            torque = error = "保护中止"
        else:
            require(
                c["status"] == "complete"
                and c["ticks"] == 2000
                and len(c["trace"]) == 100
                and c["trace"][-1][1:] == c["terminal"]
                and all(
                    len(p) == 3
                    and close(p[0], (i + 1) * 0.001)
                    and all(math.isfinite(v) for v in p)
                    for i, p in enumerate(c["trace"])
                ),
                "Alzayed retained trace mismatch",
            )
            torque = f"{c['terminal_torque_nm']:.6f}"
            error = f"{c['terminal_mtpa_error_a']:.6f}"
            if c["angle"] == "atan2" and c["speed_rpm"] == 10.0:
                selected[c["hold_ticks"]] = c
        rows.append(
            [
                c["speed_rpm"],
                c["initial_torque_nm"],
                c["hold_ticks"],
                c["angle"],
                c["ticks"],
                c["clips"],
                torque,
                error,
                c["status"],
            ]
        )
    parity = max(c["independent_error_a"] for c in cases)
    compiler = max(c["compiler_error_v"] for c in cases)
    require(
        len(cases) == 16
        and sum(c["ticks"] for c in cases) == 23062
        and sum(c["status"] == "current_guard" for c in cases) == 5
        and parity < 4e-8
        and compiler < 2e-13
        and len(selected) == 2,
        "Alzayed current guard / independent parity inventory mismatch",
    )
    return dict(
        grid=grid,
        figures=figures,
        transient=transient,
        table2=table2,
        rows=rows,
        selected=selected,
        parity=parity,
        compiler=compiler,
    )


def table(headers, rows):
    def cells(tag, values):
        return "".join(f"<{tag}>{escape(str(v))}</{tag}>" for v in values)

    return (
        "<div style='overflow-x:auto'><table><thead><tr>"
        + cells("th", headers)
        + "</tr></thead><tbody>"
        + "".join("<tr>" + cells("td", r) + "</tr>" for r in rows)
        + "</tbody></table></div>"
    )


def plot(case):
    values = case["trace"]
    low = min(min(p[1:]) for p in values)
    high = max(max(p[1:]) for p in values)
    span = max(high - low, 1e-12)
    traces = []
    for axis, color in ((1, "#2563eb"), (2, "#b91c1c")):
        points = " ".join(
            f"{45 + p[0] / 0.1 * 590:.2f},{15 + (high - p[axis]) / span * 145:.2f}" for p in values
        )
        traces.append(f'<polyline fill="none" stroke="{color}" points="{points}"/>')
    return (
        f'<svg role="img" aria-label="retained dq samples" viewBox="0 0 660 190">'
        f'<path d="M45 15V160H635" stroke="#333" fill="none"/>'
        f'<text x="2" y="20">{high:.2f}A</text><text x="2" y="160">{low:.2f}A</text>'
        '<text x="45" y="183">0ms</text><text x="595" y="183">100ms</text>'
        + "".join(traces)
        + "</svg>"
    )


def render_local_alzayed_direct_voltage(view):
    g = view["grid"]
    f = view["figures"]
    transient = table(
        ["工况", "原DVC可见峰A", "动态可见峰A", "报告下降%", "计算下降%", "保护范围%"],
        view["transient"],
    )
    metrics = table(
        ["方法", "IAE rpm·s", "Is A·s", "Idc A·s", "倒数归一化%", "普通下降%"], view["table2"]
    )
    rows = table(
        [
            "固定rpm",
            "初始转矩Nm",
            "保持采样数",
            "角度",
            "实际步数",
            "夹限次数",
            "末端转矩Nm",
            "末端MTPA误差A",
            "状态",
        ],
        view["rows"],
    )
    charts = "".join(f"<h4>保持{n}个采样</h4>" + plot(c) for n, c in view["selected"].items())
    return f"""<section id="local-alzayed-direct-voltage" class="local-paper-evidence">
<h2>Alzayed 等 2026：IPMSM 动态直接电压 / MTPA 控制</h2>
<p>DOI {DOI}，CC BY4.0。原始19页PDF严格提取拒绝（p4/7/13 12个控制字形），
另用目视核对转录，不修改原文。
<strong>仅是源公式、显示数值与固定速度电气条件验证，不是作者完整速度闭环或硬件复现。</strong></p>
<h3>原公式与独立候选</h3>
<p>p5 Eq4a的q轴电压项负号与Eq1独立求逆不一致；无负载模型电压
(0,{g["no_load_voltage_v"][1]:.4f})V时，印刷式id={g["no_load_literal_current_a"][0]:.4f}A，
独立为0。102,051个工程电压网格点（350/√3V为条件基准），
原式求逆转矩最大差{g["literal_inverse_torque_max_error_nm"]:.4f}Nm。
Eq5 混合R与ω²LdLq，量纲编译拒绝；原式展开数值最大差
{g["literal_expansion_max_error_nm"]:.5f}Nm，独立R²候选展开差
{g["corrected_expansion_max_error_nm"]:.3e}Nm，非作者确认的修订。
额定点真实Eq4b iq={g["rated_eq4b_iq_a"]:.5f}A；Eq7两个ω解释的字面转矩
{g["rated_eq7_literal"][0]["printed_torque_nm"]:.5f}/{g["rated_eq7_literal"][1]["printed_torque_nm"]:.5f}Nm，
并非19.8Nm，作者源口径待确认。不推断作者错误。</p>
<h3>源图Fig5/6：电流与转矩的条件一致性</h3>
<p>源表1：R=.2Ω、Ld=4.2mH、Lq=8.3mH、磁链.108Wb、3极对、350V，
19.8Nm/1800rpm。Fig5有限稳态显示保护峰值{f["phase_peak_bound_a"]:.3f}A，
Fig6 RMS显示中值{f["rms_display"]["median"]:.3f}A、保护峰值换算
{f["rms_derived_peak_bound_a"]:.3f}A。若按源表1幅值不变dq定义，
二者理论转矩上界分别{f["phase_peak_torque_upper_nm"]:.3f}/{f["rms_peak_torque_upper_nm"]:.3f}Nm；
19.8Nm需{f["required_load_peak_a"]:.3f}A峰值、{f["required_load_rms_a"]:.3f}Arms。
实际归一化、测量比例和参数条件未确定，非作者实际硬件不可能的证明。
源Fig5有限窗口电压中值{f["voltage_amplitude_display"]["median"]:.3f}V，
电压角{f["voltage_angle_display"]["median"]:.3f}°。无原波形或仪器校准。</p>
<p>Fig6四项显示峰值改善经独立三像素保护，均可包含原报告值；仅有限图像读取，
不冒充实际原始采样或收敛时间。</p>{transient}
<p>表2 IAE的128%为734.3/574.7倒数归一化，普通下降21.735%，不是下降128%。</p>{metrics}
<h3>原生固定速度电气条件与失败保护</h3>
<p>16组实际实验、23,062个电压保持积分区间，独立矩阵指数电流最大差
{view["parity"]:.3e}A，Eq8编译差{view["compiler"]:.3e}V。
源采样20kHz/开关4kHz分别测试每采样施加与五采样保持。
Eq10按原式前一q电流，保留原atan及独立atan2象限处理。
固定1800/500/10、独立负500rpm；初始转矩仅为理论MTPA条件点，
加2A d电流扰动；无速度反馈PI状态、惯量或实际负载积分。
5个电流超过100A条件保护中止，11个数值完成并非转矩跟踪验收。
特别低速10rpm五采样保持大幅夹限，不能将局部MTPA轨迹误认为速度闭环。</p>{rows}
<p>只展示10rpm的两个完成分支各100个实际保留样本，蓝id、红iq，
各图独立纵轴。保护中止分支无保留曲线，未补采样或源波形。</p>{charts}
<p>作者实际惯量、控制时序、归一化、原始数据未知，不确认作者系统失败，
不宣称论文全数值或独立硬件验收。</p>
<p><small>原文SHA-256：{SOURCE_SHA}<br>源渲染SHA-256：{" / ".join(PAGES)}<br>
代码SHA-256：{ENTRY_SHA}<br>结果SHA-256：{RESULT_SHA}<br>
收据SHA-256：{RECEIPT_SHA}</small></p></section>"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    html = render_local_alzayed_direct_voltage(load_alzayed_direct_voltage_projection(args.root))
    with args.out.open("x", encoding="utf-8") as handle:
        handle.write(
            "<!doctype html><html lang='zh-CN'><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>Alzayed 本地证据</title><style>body{font:16px system-ui;"
            "max-width:1100px;margin:auto;padding:1rem}table{border-collapse:collapse;"
            "margin:1rem 0}td,th{border:1px solid #ccc;padding:.3rem}th{background:#eee}"
            "small{overflow-wrap:anywhere}svg{width:100%;max-width:900px}</style>"
            "<body>" + html + "</body></html>"
        )


if __name__ == "__main__":
    main()
