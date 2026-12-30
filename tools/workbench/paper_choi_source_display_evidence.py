"""Verified private Choi figure aggregate; never embed source pictures."""

import json
import math
from pathlib import Path

from benchmarks.choi_source_display import ASSETS, NATIVE_SHA, source_url
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1038/s41598-024-77701-2"
HISTORICAL_ROW = "820949f15fbe294fecab50d636e6cedf2f68f7b0e75d50fad998097c71d1aeca"
RESULT_SHA = "5968ce9e2ca3043059bc555c2d5d325e8002ac46e18a740fc8d02e1919a8dc56"
CODE_SHA = "5fb5237f1ccdf2c859dc4c7b7dd61af2bd5be747499be7fe4244c4951a8af4ee"
TRANSCRIPT_SHA = "fa0a7b8141208cfde049fa519a720248f35aa1a56c01015ce16e1f557c40e0ff"


def _interval(bounds):
    require(
        isinstance(bounds, list)
        and len(bounds) == 2
        and all(math.isfinite(x) for x in bounds)
        and bounds[0] <= bounds[1],
        "Choi finite display envelope differs",
    )
    return bounds


def _inside(x, bounds):
    lo, hi = _interval(bounds)
    require(math.isfinite(x), "Choi nonfinite native evidence")
    return lo <= x <= hi


def load_choi_source_display_projection(result_path, result_sha, source_root, historical_row):
    require(
        isinstance(historical_row, dict)
        and historical_row.get("doi") == DOI
        and historical_row.get("in_fixed_24") == 1
        and historical_row.get("group") == "D"
        and document_hash(historical_row) == HISTORICAL_ROW,
        "Choi canonical historical fixed24 row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Choi aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Choi aggregate bytes differ")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw
        and r["schema"] == "oeal.choi-source-display/1"
        and r["doi"] == DOI
        and r["benchmark_sha256"] == CODE_SHA
        and r["native_code_sha256"] == NATIVE_SHA
        and r["source_transcription_sha256"] == TRANSCRIPT_SHA
        and r["exact_pdf_verified"] is False
        and r["scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Choi aggregate identity or scope differs",
    )
    for name, digest in (
        ("benchmarks/choi_source_display.py", CODE_SHA),
        ("benchmarks/cd_choi.py", NATIVE_SHA),
        ("examples/paper/cd_choi.md", TRANSCRIPT_SHA),
    ):
        require(
            _digest(_file(ROOT, name).read_bytes()) == digest, "Choi reviewed code/source differs"
        )
    root = Path(source_root).absolute()
    require(root.resolve() == root and root.is_dir(), "Choi linked or missing source root")
    require(
        r["source_assets"]
        == [
            dict(figure=n, sha256=d, size_px=list(size), url=source_url(n))
            for n, (d, size) in ASSETS.items()
        ],
        "Choi source figure manifest differs",
    )
    for n, (d, _) in ASSETS.items():
        require(
            _digest(_file(root, f"fig{n}.png").read_bytes()) == d,
            f"Choi original Fig{n} source identity differs",
        )
    speeds = r["figure3_speed_identity"]
    require(
        speeds["caption_rpm"] == [500, 1000, 1500]
        and speeds["legend_rpm"]
        == speeds["prose_rpm"]
        == speeds["fig7_columns_rpm"]
        == [500, 1000, 2000]
        and speeds["fig4_caption_rpm"] == 2000,
        "Choi speed-caption conflict differs",
    )
    values = r["figure7_arithmetic"]
    a, b = values["displayed_averages"]["proposed"], values["displayed_averages"]["fl"]
    require(
        values["displayed_averages"] == dict(proposed=303, fl=501, pi=640)
        and values["all_average_labels_agree"] is True
        and values["measured_rms_from_figure7"] is False
        and values["units_if_time_seconds"] == "A sqrt(s); not RMS A"
        and math.isclose(
            values["proposed_vs_fl_reduction_percent"], 100 * (1 - a / b), rel_tol=1e-12
        )
        and _inside(
            values["proposed_vs_fl_reduction_percent"],
            values["displayed_integer_rounding_reduction_percent"],
        ),
        "Choi figure arithmetic differs",
    )
    native = r["conditional_native"]
    display = r["figure5_sinusoidal_display"]
    require(
        set(native) == {"0", "20", "40", "60"} and set(display) == {"20", "40", "60"},
        "Choi native case list differs",
    )
    for f, branch in native.items():
        require(
            set(branch) == {"proposed", "fl", "printed_negative"}, "Choi branch identity differs"
        )
        for ctl, row in branch.items():
            require(
                0 <= row["generated_max_abs_discrepancy"] < 1e-7
                and 0 <= row["max_plant_error_a"] < 1e-7,
                "Choi generated or independent native witness differs",
            )
            if ctl == "printed_negative":
                require(
                    row["status"] == "norm_stop" and 11 <= row["ticks"] <= 13,
                    "Choi literal printed sign failure differs",
                )
            else:
                require(
                    row["status"] == "complete" and row["ticks"] == 2000,
                    "Choi conditional case status differs",
                )
                require(
                    math.isclose(
                        row["root_energy_a_sqrt_s"], row["rms_a"] * math.sqrt(0.1), rel_tol=1e-12
                    )
                    and math.isclose(
                        row["unweighted_sample_l2_a"],
                        row["root_energy_a_sqrt_s"] / 0.01,
                        rel_tol=1e-12,
                    ),
                    "Choi native finite metric dimensions differ",
                )
                if f != "0":
                    v = display[f][ctl]
                    g = _inside(row["magnitude"], v["gain_envelope"])
                    lag = _inside(row["lag_rad"], v["lag_envelope_rad"])
                    require(
                        _inside(v["gain"], v["gain_envelope"])
                        and _inside(v["lag_rad"], v["lag_envelope_rad"])
                        and v["native_gain_inside_display_envelope"] is g
                        and v["native_lag_inside_display_envelope"] is lag
                        and (g and lag if ctl == "proposed" else not lag)
                        and not (ctl == "fl" and f == "20" and g),
                        "Choi native vs visible display flags differ",
                    )
    reg = r["figure6_regulation_display"]
    p, f = (_interval(reg[ctl]["visible_peak_to_peak_envelope_a"]) for ctl in ("proposed", "fl"))
    for ctl in ("proposed", "fl"):
        q = reg[ctl]
        require(
            q["native_peak_to_peak_inside_display_envelope"] is False
            and not _inside(
                native["0"][ctl]["q_peak_to_peak_a"], q["visible_peak_to_peak_envelope_a"]
            ),
            "Choi regulation comparison differs",
        )
    require(
        reg["fl_to_proposed_visible_peak_to_peak_ratio"] == [f[0] / p[1], f[1] / p[0]],
        "Choi visible regulation ratio differs",
    )
    return dict(
        result_sha=result_sha, display=display, native=native, regulation=reg, arithmetic=values
    )


def _bounds(v):
    return f"{v[0]:.4g}–{v[1]:.4g}"


def render_local_choi_source_display(projection):
    p = projection
    out = [
        '<section class="paper-local-confirmation"><h4>Choi 原图与条件原生比较（本地）</h4>',
        "<p>原出版商 Fig3–7 静态图像身份已核，未获得精确全文 PDF；无原图或波形重绘。"
        "Fig3 图注第三速度 1500 rpm，图例、正文、Fig4/7 对应 2000 rpm；保留冲突。"
        "Fig7 的 PI 正文提及 500 rpm，而表格列出七个 PI 条件。</p>",
        "<p>Fig5 有色像素正弦拟合，参考相位来自图中虚线，三阈值/轴误差/墨迹跨度包络；"
        "不是 LTI 扫频、采样波形或统计置信区间。条件原生比较使用 100 µs，"
        "其 0.1–0.2 s 窗口不等于原图 0.2 s 起的窗口。</p>",
        "<table><thead><tr><th>频率/分支</th><th>可见幅比区间</th><th>原生幅比</th>"
        "<th>可见相对滞后 rad</th><th>原生滞后 rad</th><th>幅/相在区间内</th></tr></thead><tbody>",
    ]
    for f in ("20", "40", "60"):
        for ctl, caption in (("proposed", "正号候选"), ("fl", "FL")):
            v = p["display"][f][ctl]
            n = p["native"][f][ctl]
            g = "是" if v["native_gain_inside_display_envelope"] else "否"
            lag = "是" if v["native_lag_inside_display_envelope"] else "否"
            out.append(
                f"<tr><td>{f} Hz / {caption}</td><td>{_bounds(v['gain_envelope'])}</td>"
                f"<td>{n['magnitude']:.4g}</td><td>{_bounds(v['lag_envelope_rad'])}</td>"
                f"<td>{n['lag_rad']:.4g}</td><td>{g}/{lag}</td></tr>"
            )
    out.extend(
        [
            "</tbody></table><p>条件正号分支六项显示区间兼容，FL 滞后三项均不兼容，"
            "且 20 Hz 幅比不兼容。不能据此确认论文实际程序的符号或时序。</p>",
            "<table><thead><tr><th>Fig6 q 轴调节</th><th>图像可见峰峰值 A</th>"
            "<th>条件原生峰峰值 A</th><th>在区间内</th></tr></thead><tbody>",
        ]
    )
    for ctl, caption in (("proposed", "正号候选"), ("fl", "FL")):
        v = p["regulation"][ctl]
        n = p["native"]["0"][ctl]
        out.append(
            f"<tr><td>{caption}</td><td>{_bounds(v['visible_peak_to_peak_envelope_a'])}</td>"
            f"<td>{n['q_peak_to_peak_a']:.4g}</td><td>否</td></tr>"
        )
    t = p["arithmetic"]
    ratio = p["regulation"]["fl_to_proposed_visible_peak_to_peak_ratio"]
    out.extend(
        [
            "</tbody></table>",
            f"<p>FL/候选可见峰峰值比 {_bounds(ratio)}；两项条件原生峰峰值均不在原图区间，"
            "非实测极值或物理峰值保证。</p>",
            "<p>Fig7 的 303/501/640 显示均值算术一致；相对 FL 改善 "
            f"{t['proposed_vs_fl_reduction_percent']:.4g}%，仅为表格算术。"
            "原式 f_RMS 为积分平方误差开方，时间单位为秒时量纲 A√s，而非 RMS A；"
            "积分窗、归一化及表格单位未知，不能与原生 RMS 混用。</p>",
            "<p>原文负号分支四个条件均在 11–13 拍触发电流保护停止；"
            "没有把修正候选视为原作者已验证实现。源完整实验、硬件及科学验收仍未确认。</p>",
            f"<details><summary>聚合证据身份</summary><p>报告：{_h(p['result_sha'])}</p>"
            "</details></section>",
        ]
    )
    return "".join(out)
