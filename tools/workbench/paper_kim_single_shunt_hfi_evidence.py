"""Private Kim/Han source-scope summary, read-only and stdlib-only."""

import argparse
import hashlib
import json
import math
import os
import statistics
from html import escape
from pathlib import Path

DOI = "10.3390/electronics15163510"
SOURCE_SHA = "345fd38cb15071fea865b29f75afbd8cddc6a41247f23628bcaf595796604d3b"
RESULT_SHA = "1361e83decb1d96f3fd2b77f147f8fa4f66920173ef29e0320aaf4a5435e1e1c"
RECEIPT_SHA = "44658dd0fcb08f82dca1b42d80ef72d6f3c17c2594481e33ea70c2fd79da4c48"
ENTRY_SHA = "15c347e05127409b09df4dd42d950e895b26b13299d574f30ef0ef9cc3a3db0d"
ENTRY = "benchmarks/kim_single_shunt_hfi.py"
ROOT = Path(__file__).resolve().parents[2]
POLARITIES = ("below", "above_inverted_threshold")
BRANCHES = ("centered", "source_offset", "source_offset_early_first")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def checked_bytes(root, name, digest, size=None):
    path = root / name
    require(
        path.is_file() and path.resolve() == path and path.is_relative_to(root),
        "linked, escaped or missing Kim evidence",
    )
    require(path.stat().st_size <= 2_000_000, "oversized Kim evidence")
    raw = path.read_bytes()
    require(
        (size is None or len(raw) == size) and hashlib.sha256(raw).hexdigest() == digest,
        "Kim evidence identity mismatch",
    )
    return raw


def checked_json(root, name, digest, size):
    raw = checked_bytes(root, name, digest, size)
    value = json.loads(raw)
    require(
        type(value) is dict
        and (
            json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
        ).encode()
        == raw,
        "noncanonical Kim JSON",
    )
    return value


def close(a, b):
    return math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-10)


def load_kim_single_shunt_hfi_projection(root, receipt_sha=RECEIPT_SHA):
    require(receipt_sha == RECEIPT_SHA, "untrusted Kim receipt")
    root = Path(os.path.abspath(root))
    result = checked_json(root, "result.json", RESULT_SHA, 1055286)
    receipt = checked_json(root, "receipt.json", RECEIPT_SHA, 383)
    checked_bytes(ROOT, ENTRY, ENTRY_SHA)
    require(
        receipt
        == dict(
            schema="oeal.kim-single-shunt/1",
            doi=DOI,
            source_sha256=SOURCE_SHA,
            result_sha256=RESULT_SHA,
            benchmark_sha256=ENTRY_SHA,
            hardware_acceptance=False,
            scientific_acceptance=False,
        ),
        "Kim receipt scope mismatch",
    )
    require(
        result["doi"] == DOI
        and result["source_sha256"] == SOURCE_SHA
        and result["source_bytes"] == 9045336
        and result["intake"] == {"pages": 21, "status": "accepted"}
        and result["literal_eq14_compiler_rejection"] == "addition/subtraction dimensions differ"
        and result["candidate_spec_sha256"]
        == "eb0db7b6f14b638c2f291c99545087cbf4d31bee238e947dbb6314be69c08a22"
        and result["scientific_acceptance"] is False
        and result["hardware_acceptance"] is False
        and result["source_reported_sim_position_error_deg"]
        == {"pvi": [43.0, 0.006], "rvi": [39.0, 0.6]}
        and result["source_reported_artificial_position_deg"]
        == {"applied": [50.0, -50.0], "reported_error_rad": [-0.8, 0.8]},
        "Kim source/model scope mismatch",
    )
    vmin = 7e-6 / 100e-6 * 200 * math.sin(math.pi / 3)
    require(close(result["vmin_q_v"], vmin), "Kim source minimum vector mismatch")
    geom = []
    geometry = result["geometry"]
    require(
        len(geometry) == 27
        and [(g["reference_v"], g["actual_v"], g["rotation_deg"]) for g in geometry]
        == [
            (ref, actual, angle)
            for ref in (25.0, 50.0, 75.0)
            for actual in (25.0, 50.0, 75.0)
            for angle in (60, 180, 300)
        ],
        "Kim geometry inventory mismatch",
    )
    for g in geometry:
        vref, vh = g["reference_v"], g["actual_v"]
        q = 0.5 * vmin * vh / vref
        require(
            close(g["candidate_norm_v"], vh)
            and close(g["literal_numeric_norm_v"], math.hypot(q, math.sqrt(vh * vh - q)))
            and close(min(g["active_us"]), 7 * vh / vref)
            and g["sampling_feasible"] == (vh >= vref)
            and g["compiler_error_v"] == 0,
            "Kim conditional geometry mismatch",
        )
        geom.append(
            [
                vref,
                vh,
                g["rotation_deg"],
                f"{min(g['active_us']):.4f}",
                f"{g['candidate_norm_v']:.5f}",
                f"{g['literal_numeric_norm_v']:.5f}",
                "满足" if g["sampling_feasible"] else "拒绝",
            ]
        )
    require(sum(not g["sampling_feasible"] for g in geometry) == 9, "Kim negatives lost")
    inventory = []
    for load in (0.0, 0.5, 1.0):
        for theta in range(0, 360, 30):
            for rotation in (60, 180, 300):
                for method in ("rvi", "pvi"):
                    if method == "pvi" and (rotation != 60 or theta % 60):
                        continue
                    for adc in (1.0, 3.0):
                        for branch in BRANCHES:
                            for polarity in POLARITIES:
                                inventory.append(
                                    (load, theta, rotation, method, adc, branch, polarity)
                                )
    rows = result["rows"]
    require(
        len(rows) == 1512
        and inventory
        == [
            (
                r["load_fraction"],
                r["theta_deg"],
                r["rotation_deg"],
                r["method"],
                r["adc_us"],
                r["branch"],
                r["polarity"],
            )
            for r in rows
        ],
        "Kim native inventory mismatch",
    )
    for r in rows:
        require(
            r["status"] == "complete"
            and min(r["active_us"]) >= 7 - 1e-10
            and 100 - 1e-10 <= r["sample_us"][0] < r["sample_us"][1] <= 200 + 1e-10
            and close(r["sample_spacing_us"], r["sample_us"][1] - r["sample_us"][0])
            and all(
                len(r[k]) == 3 and abs(sum(r[k])) < 1e-10 for k in ("estimated_abc", "midpoint_abc")
            )
            and close(
                r["midpoint_error_a"],
                max(abs(a - b) for a, b in zip(r["estimated_abc"], r["midpoint_abc"], strict=True)),
            )
            and math.isfinite(r["second_epoch_error_a"]),
            "Kim sample timing or midpoint arithmetic mismatch",
        )
    parity = (
        max(r["independent_current_error_a"] for r in rows),
        max(r["same_epoch_kcl_error_a"] for r in rows),
        max(r["voltage_balance_error_vs"] for r in rows),
    )
    require(
        sum(r["native_subholds"] for r in rows) == 13896
        and parity[0] < 6e-13
        and parity[1] < 1e-14
        and parity[2] < 1e-17,
        "Kim independent parity inventory mismatch",
    )

    def aggregate(records):
        return [
            len(records),
            *[
                f"{statistics.mean(r[k] for r in records):.6f}"
                for k in ("sample_spacing_us", "midpoint_error_a", "second_epoch_error_a")
            ],
            *[f"{statistics.mean(r['sample_us'][i] for r in records):.3f}" for i in (0, 1)],
        ]

    groups = []
    details = []
    for method in ("pvi", "rvi"):
        for polarity in POLARITIES:
            for branch in BRANCHES:
                subset = [
                    r
                    for r in rows
                    if (r["method"], r["polarity"], r["branch"]) == (method, polarity, branch)
                ]
                groups.append([method, polarity, branch, *aggregate(subset)])
                for load in (0.0, 0.5, 1.0):
                    for adc in (1.0, 3.0):
                        part = [
                            r for r in subset if (r["load_fraction"], r["adc_us"]) == (load, adc)
                        ]
                        details.append([method, polarity, branch, load, adc, *aggregate(part)])
    return {"geom": geom, "groups": groups, "details": details, "parity": parity, "vmin": vmin}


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


def render_local_kim_single_shunt_hfi(view):
    geometry = table(
        ["参考V", "实际V", "旋转°", "最短驻留µs", "候选模长V", "原式数值模长V（仅诊断）", "采样"],
        view["geom"],
    )
    columns = ["方法", "比较器约定", "分支"]
    metrics = [
        "工况数",
        "平均双样本间隔µs",
        "平均中点最大相误差A",
        "平均第二样本时刻最大相误差A",
        "平均第一样本时刻µs",
        "平均第二样本时刻µs",
    ]
    groups = table(columns + metrics, view["groups"])
    details = table(columns + ["负载比例", "假设ADC µs"] + metrics, view["details"])
    native, kcl, voltage = view["parity"]
    return f"""<section id="local-kim-single-shunt-hfi" class="local-paper-evidence">
<h2>Kim / Han 2026：单电阻采样与高频注入载波时序</h2>
<p>DOI {DOI}，CC BY 4.0，原始21页PDF严格导入通过。
1,512个源条件下的原生单周期工况，13,896个子驻留，
独立直接积分最大差 {native:.3e}A，同一时刻KCL差 {kcl:.3e}A，
电压时间积分差 {voltage:.3e}V·s。
<strong>没有作者原始波形，未复现完整无位置闭环或硬件。</strong></p>
<h3>Eq13/14：量纲和采样窗口</h3>
<p>p14印刷 Eq14 的根号内为 Vh²−Vq（Vq未平方），不是提取误读。
原式根号内经 OEAL 编译器拒绝：addition/subtraction dimensions differ。
独立几何候选 Vh²−Vq² 通过量纲检查，编译器只验证根号内整数幂表达式，
外部取平方根；候选不是作者已确认的修订。300V母线、5kHz、Tmin=7µs，
得到 q轴最小值 {view["vmin"]:.6f}V。实际/参考幅值比小于1时，
27组内9组条件不足7µs；名义50V候选模长50V，原式数值模长50.30594V。
保存负例，不推断作者错误。</p>{geometry}
<h3>载波窗口与采样时刻</h3>
<p>源表3：90rpm、R=.9Ω、Ld=9.4mH、Lq=18.1mH、磁链.183Wb、4极对、
死区时间入口.7µs；Tmin=7µs包含死区、稳定与ADC。ADC仅假定1/3µs，
原始ADC拆分不明。固定速度、0/50/100%额定峰值电流，id=0；
理想开关、无实际死区电压修正，PVI为条件扇区，RVI三旋转。
每半周期独立检查电压时间积分，无静默夹限。</p>
<p>below=载波低于正极性阈值时高边导通的第一短驻留解释；
above_inverted_threshold=反号阈值和互补比较器（保持相电压积分），
对应Fig13第一长驻留。两者均保留，未认定作者固件。
centered=居中；source_offset=测量半周公共偏移、第一驻留末端提前ADC时长；
source_offset_early_first=同一偏移但首驻留按固定Tmin窗口提前采样。
比较两种时刻的误差，不能互相替代。</p>
<p>RVI第一长驻留分支，晚采样使间隔46.131→7µs，第二样本时刻误差
.703554→.072312A改善；载波中点误差 .452775→.713071A反而变大。
第一短驻留分支无这种间隔收益。PVI公共偏移使样本接近100µs峰值，
中点误差 .150750→.159471A，不能宣称普遍改善。下表只展示实际计算聚合，
不把峰值或第二时刻估计冒充同时测得的中点。</p>{groups}
<details><summary>按实际条件分组的完整聚合（72行）</summary>{details}</details>
<h3>原论文结果仅供上下文</h3>
<p>Fig5/10 PVI仿真电角度误差43°→.006°；Fig7/15 RVI 39°→.6°。
Fig21人为±50°输入，源报告∓.8rad。未得到作者解调、滤波、PLL增益、
实际ADC拆分、原始电流和角度数据，未将以上值作为当前实验通过标准，
不声称硬件、完整控制或作者原始数值复现。</p>
<p><small>原文SHA-256：{SOURCE_SHA}<br>代码SHA-256：{ENTRY_SHA}<br>
结果SHA-256：{RESULT_SHA}<br>收据SHA-256：{RECEIPT_SHA}</small></p></section>"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    html = render_local_kim_single_shunt_hfi(load_kim_single_shunt_hfi_projection(args.root))
    with args.out.open("x", encoding="utf-8") as f:
        f.write(
            "<!doctype html><html lang='zh-CN'><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>Kim 本地证据</title><style>body{font:16px system-ui;"
            "max-width:1100px;margin:auto;padding:1rem}table{border-collapse:collapse;"
            "margin:1rem 0}td,th{border:1px solid #ccc;padding:.3rem}th{background:#eee}"
            "small{overflow-wrap:anywhere}</style><body>" + html + "</body></html>"
        )


if __name__ == "__main__":
    main()
