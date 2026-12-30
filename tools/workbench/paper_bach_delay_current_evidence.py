"""Private Bach derived source/native aggregate panel; no source or model rerun."""
import argparse
import itertools
import json
import math
import os
from html import escape
from pathlib import Path

from benchmarks import bach_delay_current_compensation as source
from tools.workbench.paper_lc_evidence import _digest, _file, require

RESULT_SHA = "99ab5a4e8652541f97e3df835f35fa609311fa379f0b8809e349cc3b34917fe2"
RECEIPT_SHA = "121c4094c3ceea5bb2df61c8114298a625c4086c111d8d19eb0b81669420d523"
ENTRY_SHA = "4433e6f2500bee4d5eed590a673e99f30d010a7b802dcb07aba76467163f8445"
ROOT = Path(__file__).resolve().parents[2]


def _json(root, name, size, digest):
    raw = _file(root, name).read_bytes()
    require(len(raw) == size and _digest(raw) == digest, "Bach summary identity mismatch")
    obj = json.loads(raw)
    require(type(obj) is dict and source.encode(obj) == raw, "noncanonical Bach JSON")
    return obj


def load_bach_delay_current_projection(root, receipt_sha=RECEIPT_SHA):
    require(receipt_sha == RECEIPT_SHA, "untrusted Bach receipt identity")
    root = Path(os.path.abspath(root))
    result = _json(root, "result.json", 160727, RESULT_SHA)
    receipt = _json(root, "receipt.json", 181, RECEIPT_SHA)
    entry = _file(ROOT, "benchmarks/bach_delay_current_compensation.py")
    require(Path(source.__file__).resolve() == entry
            and _digest(entry.read_bytes()) == result["entry_sha256"] == ENTRY_SHA
            and receipt == {"result_sha256": RESULT_SHA, "source_pdf_sha256": source.PDF_SHA}
            and result["native_pins"] == source.PINS
            and all(_digest(_file(ROOT, n).read_bytes()) == d for n,d in source.PINS.items()),
            "Bach canonical entry/core/receipt mismatch")
    require(result["doi"] == source.DOI and result["source_pdf_sha256"] == source.PDF_SHA
            and result["source_pdf_page5_text_sha256"] == source.PAGE5_SHA
            and result["transcription_sha256"] == _digest(source.NOTE.encode())
            and result["source_extractor"] == "pdftotext:25.03.0"
            and result["source_license"] == "CC BY 4.0"
            and result["source_reported_thd_percent"] == [14.2, 9.9, 7.3]
            and result["source_reported_torque_ripple_nm"] == [6.5, 4.4, 2.4]
            and all(result[k] is False for k in ("source_sampling_period_known",
                    "source_speed_pi_known", "author_raw_simulation_available",
                    "original_numerical_reproduction", "hardware_acceptance")),
            "Bach source/scientific scope mismatch")
    branches = ("ss_baseline", "source_guarded", "oracle_apply_state")
    cases = result["native_cases"]
    require(len(cases) == 12 and [(x["period_s"], x["true_delay_fraction_fixture"], x["branch"])
              for x in cases] == list(itertools.product((50e-6,100e-6),(.2,.5),branches)),
            "Bach fixture inventory mismatch")
    rows, ratios, comparison = [], [], []
    for k, row in enumerate(cases):
        counts = row["status_counts"]
        hist = row["sparse_native_trace"]
        require(row["ticks"] == sum(counts.values()) == 600 and len(hist) == 60
                and [r[0] for r in hist] == list(range(0,600,10))
                and all(len(r) == 8 and math.isclose(r[4],1.5*source.P*source.PSI*r[2],
                                                    rel_tol=1e-12,abs_tol=1e-12) for r in hist)
                and 0 <= row["native_independent_hold_max_error"] <= 1e-6,
                "Bach native tick/source torque parity mismatch")
        ts, frac = row["period_s"], row["true_delay_fraction_fixture"]
        kind = row["branch"]
        rmse = row["post100_dq_tracking_vector_rmse_a"]
        start = row["initial_state_vs_actual_apply_vector_rmse_a"]
        rows.append([f"{ts*1e6:.0f}", frac, kind, f"{rmse:.3f}", f"{start:.3f}",
                     f"{row['post100_torque_peak_to_peak_nm']:.3f}",
                     f"{row['native_independent_hold_max_error']:.3e}"])
        if kind == "source_guarded":
            guard = row["estimated_delay_fraction_minmax"]
            require(counts["startup"] == 2 and counts["not_used"] == 0
                    and counts["outside_clock"] == (112,96,84,69)[k//3]
                    and counts["valid"]+counts["outside_clock"]+counts["singular"] == 598
                    and guard[0] < 0 < 1 < guard[1]
                    and 0 <= row["valid_delay_fraction_mae"] <= 1,
                    "Bach rejected-ratio evidence mismatch")
            ratios.append([f"{ts*1e6:.0f}", frac, counts["valid"], counts["outside_clock"],
                           counts["singular"], f"{guard[0]:.3f} / {guard[1]:.3f}",
                           f"{row['valid_delay_fraction_mae']:.3f}"])
            baseline = cases[k-1]["post100_dq_tracking_vector_rmse_a"]
            comparison.append([f"{ts*1e6:.0f}", frac, f"{baseline:.3f}", f"{rmse:.3f}",
                              f"{rmse-baseline:+.3f}", "改善" if rmse < baseline else "恶化"])
        else:
            require(counts["not_used"] == 600 and row["valid_delay_fraction_mae"] is None
                    and row["estimated_delay_fraction_minmax"] is None,
                    "Bach comparator delay estimator scope mismatch")
            if kind == "oracle_apply_state":
                require(start == 0, "Bach oracle initial-state identity mismatch")
    require([r[-1] for r in comparison] == ["改善","恶化","改善","恶化"],
            "Bach adverse branch preservation mismatch")
    startup = result["source_startup_conditional_time_bound"]
    require(len(startup) == 3, "Bach startup source inventory mismatch")
    for r, (name,w,t) in zip(startup, (("SS",115,33.7),("DS",113,33.7),("DCC",110,32.8)),
                            strict=True):
        require(r["method"] == name and r["source_speed_peak_rad_s"] == w
                and r["source_torque_peak_nm"] == t and r["source_zoom_end_s_if_ms"] == .004
                and r["min_time_ignore_load_s"] == source.J*w/t
                and r["min_time_source_load_s"] == source.J*w/(t-source.LOAD)
                and r["min_time_ignore_load_s"] > .004, "Bach startup bound arithmetic mismatch")
    return {"rows": rows, "ratios": ratios, "comparison": comparison, "startup": startup,
            "reported_thd": result["source_reported_thd_percent"],
            "reported_ripple": result["source_reported_torque_ripple_nm"]}


def _table(headers, rows):
    def cells(tag, values):
        return "".join(f"<{tag}>{escape(str(v))}</{tag}>" for v in values)
    return ("<div style='overflow-x:auto'><table><thead><tr>"+cells("th", headers)
            +"</tr></thead><tbody>"+"".join("<tr>"+cells("td", row)+"</tr>" for row in rows)
            +"</tbody></table></div>")


def render_local_bach_delay_current(view):
    ratios = _table(["Ts (µs)", "真延迟/Ts", "有效", "超出时钟", "奇异",
                     "估计/Ts最小/最大(含无效)", "有效估计/Ts MAE"], view["ratios"])
    comparison = _table(["Ts (µs)", "真延迟/Ts", "SS d/q RMS (A)", "补偿 d/q RMS (A)",
                         "差值 (A)", "结果"], view["comparison"])
    rows = _table(["Ts (µs)", "真延迟/Ts", "分支", "d/q跟踪 RMS (A)",
                   "初值/真实执行点 RMS (A)", "峰峰转矩 (N·m)", "参考局部最大差"], view["rows"])
    startup = _table(["源方法", "峰值速度 rad/s", "条件转矩上界 N·m", "忽略负载下限 ms",
                      "15Nm负载下限 ms", "源放大图末端 ms"],
                     [[r["method"], r["source_speed_peak_rad_s"], r["source_torque_peak_nm"],
                       f"{1e3*r['min_time_ignore_load_s']:.3f}",
                       f"{1e3*r['min_time_source_load_s']:.3f}",
                       1e3*r["source_zoom_end_s_if_ms"]] for r in view["startup"]])
    metrics = _table(["论文方法", "报告 THD (%)", "报告转矩波动 (N·m)"],
                     list(zip(("SS", "DS", "DCC"), view["reported_thd"],
                              view["reported_ripple"], strict=True)))
    return f"""<section id="local-bach-delay-current" class="local-paper-evidence">
<h2>Bach 2026：DCC-MPCC 延迟估计与实际原生条件实验</h2>
<p>DOI {source.DOI}，Bach/Kieu/Van，CC BY 4.0。源 PDF 文字提取存在公式乱码，
以原版页面独立人工核对的 Eq14–17 标量转录编译。原论文是仿真，未公布完整波形；
<strong>不是作者完整模型数值复现或硬件验证。</strong></p>
<p>采用论文表I：R=0.11Ω，Ld=Lq=0.97mH，磁链0.1119Wb，4极对，J=0.0016kg·m²，
B=0.0002024N·m·s，Udc=460V。初始94rad/s，15N·m负载，定电流参考、随后机械自由演化；
50/100µs采样和0.2/0.5Ts执行延迟是工程条件，作者采样周期、延迟、速度PI增益未知。
原生OEAL分段驻留的实际旧/新静止坐标开关矢量；各600周期共7200周期。</p>
<h3>公式比值失败保留</h3>
<p>Eq16：Td = Ts × (m0−p0)/(m1−p0+m2−p1)。分母抵消奇异，原始估计可超出时钟。
保护与回退到未补偿电流、首两次历史初始化、d轴沿用q轴延迟（Fig5推断）均明确是工程选择，
不是作者已验证实现。下表每组598有效历史时刻；无效比值不静默夹限。</p>{ratios}
<h3>跟踪误差对比与保留恶化</h3>{comparison}
<p>两组0.5Ts补偿跟踪误差恶化。此结果不能外推作者仿真或硬件，也不能与作者报告的THD
直接比较。SS未补偿；source_guarded为上述条件补偿；oracle_apply_state为知道实际延迟的
执行点状态基线，不是作者算法。全部用同一成本/预测时域和采样角投影。</p>{rows}
<p>排除前100周期，剩余500个采样计算d/q RMS和峰峰转矩；初值/执行点RMS用全600周期。
独立高分辨局部积分每50周期核查一次；此处只显示实际结果聚合值，不重放或显示轨迹。</p>
<h3>作者报告指标（单独保留，非本次复现）</h3>{metrics}
<h3>源 Fig8 时间轴与转矩的条件物理界</h3>{startup}
<p>若放大图横轴“ms”及标记的启动转矩峰值确为整个启动过程上界，则由源 Eq4 和惯量，
最短达到所标记速度的时间已超过整个4ms放大图。忽略摩擦和负载得到更宽松界，
加入15N·m负载得到另一条件界。未知原完整波形、指标定义及时间轴语义，不推断作者错误。</p>
<p><small>PDF SHA-256：{source.PDF_SHA}<br>结果 SHA-256：{RESULT_SHA}<br>
收据 SHA-256：{RECEIPT_SHA}</small></p></section>"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    html = render_local_bach_delay_current(load_bach_delay_current_projection(args.root))
    with args.out.open("x", encoding="utf-8") as f:
        f.write("<!doctype html><html lang='zh-CN'><meta charset='utf-8'>"
                "<meta name='viewport' content='width=device-width,initial-scale=1'>"
                "<title>Bach 本地证据</title><style>body{font:16px system-ui;"
                "max-width:1100px;margin:auto;padding:1rem}table{border-collapse:collapse;"
                "margin:1rem 0}th,td{border:1px solid #ccc;padding:.4rem}th{background:#eee}"
                "small{overflow-wrap:anywhere}</style><body>"+html+"</body></html>")


if __name__ == "__main__":
    main()
