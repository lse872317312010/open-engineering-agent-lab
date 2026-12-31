"""Operator-local exact Xiang Fig13 aggregate; no vector decode or simulation."""

import json
import math
from collections import Counter
from pathlib import Path

from oeal.ir import document_hash
from oeal.paper_experiments import load_manifest
from tools.workbench.paper_lc_evidence import _digest, _file, require
from tools.workbench.paper_xiang_dual_encoder_evidence import DOI, PDF_BYTES, PDF_SHA, ROOT

ROW_SHA = "5450a9a6fa07cc2952e58c2294d1512a1d0e6b17b6eae42e89b973de3b83522f"
RAW_ROW_SHA = "d88f95e6f34797fe032e80cbcdb75997a8096453ba159ab44af767400ed1ad1c"
MANIFEST_SHA = "745ecd8396cbdf255ddeb316cbd5bc84ccae81b297e89a4fa0de049d848abb83"
RESULT_SHA = "83e3edd77a48c235bd535958b6c676c101ab17681cdc2df2d209440cc9dff326"
CODE_SHA = "662b11704d09500b1e872010c52a43a5ee775d0a1bd286abd145bbc08ceb1520"
ENTRY = "benchmarks/xiang_dual_encoder_step.py"
PINS = {
    "benchmarks/frontier_xiang_dual_encoder.py":
        "3fdf6bfc97b236e0454d9d9fda7ee49e0744751a1a9f270eb9d863cbfb78acf1",
    "benchmarks/qu_source_feedforward.py":
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f",
    "benchmarks/track_e/joint.py":
        "f98752260efc878b76cf4d48e84109dae4a3db4aa1e41c87cf1245d42e43d2d0",
    "src/oeal/models/__init__.py":
        "e2b59295bde93e12b922876d581058f3fa578d72234d1a7ee72aa74938fbe57d",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/studies.py": "c0c80073b5129969ac97cd3183b1d0db48ccac006130e5cc3c24a4951c194414",
}
UNSTABLE = "rejected_conditional_continuous_instability"
POLE = "stable_poles_only_not_native_selected"
NATIVE = "stable_conditional_refined_native_initial_segment"
LABELS = {UNSTABLE: "连续不稳定，未运行", POLE: "仅稳定极点，未运行", NATIVE: "条件初段复验"}


def overlap(rows):
    counts = {s: [0, 0] for s in ("motor", "reducer")}
    for row in rows:
        for side in counts:
            port = row.get("independent_3s_reference", {}).get(side, {})
            matches = port.get("source_crossing_bracket_overlap", {})
            if matches:
                require(set(matches) == {"10", "50", "90"}
                        and all(type(v) is bool for v in matches.values()),
                        "Xiang source crossing inventory differs")
                counts[side][0] += sum(matches.values())
                counts[side][1] += len(matches)
    return counts


def validate(r):
    require(
        r["doi"] == DOI and r["source_sha256"] == PDF_SHA and r["source_bytes"] == PDF_BYTES
        and r["runner_sha256"] == CODE_SHA and r["core_pins"] == PINS
        and r["source_step_rpm"] == 300 and r["source_axis_time_tick_s"] == .005
        and r["source_caption_vkp"] == 15 and r["source_body_vkp"] == 4
        and r["source_caption_fig13c_k1"] == .6 and r["source_prose_fig13c_k1"] == .7
        and r["source_body_k1"] == .5 and r["source_printed_Kt"] == 100
        and r["source_printed_Kt_unit"] == "0" and r["source_vector_command_color"] == "black"
        and r["source_body_command_color"] == "pink"
        and all(r[k] is True for k in (
            "source_vector_not_raw_samples", "source_continuous_transfer_chain",
            "source_raw_waveform_unavailable", "source_rk4_step_not_specified",
            "source_pi_convention_unknown", "normalization_units_unknown",
            "gear_ratio_unknown_reflected_coordinates", "native_refined_initial_only",
            "reference_3s_only_not_native",
        ))
        and r["source_closed_loop_acceptance"] is False
        and r["independent_hardware_acceptance"] is False,
        "Xiang source identity or scientific scope differs",
    )
    src = r["source_fig13_vector_intervals"]
    require(
        len(src) == 4 and [row["caption_k1"] for row in src] == [.8, .7, .6, .5]
        and all(
            row["source_plot_duration_s"] == 3 and row["source_tail_window_s"] == .5
            and row["motor"]["first_rise_s"]["90"][1] < row["reducer"]["first_rise_s"]["90"][0]
            and all(row[side]["tail_peak_to_peak_rpm"][0] == 0 for side in ("motor", "reducer"))
            for row in src
        ), "Xiang source display interval scope differs",
    )
    rows = r["conditions"]
    factors = (1., .01, .0001, .00001)
    pairs = [(15., k) for k in (.8, .7, .6, .5)] + [(4., .5)]
    required = {(v, k, c, f) for v,k in pairs for c in ("time_constants", "integral_gains")
                for f in factors}
    require(
        len(rows) == 40
        and {(x["vkp"], x["k1"], x["convention"], x["normalization_factor"])
             for x in rows} == required
        and Counter(x["status"] for x in rows) == {UNSTABLE: 33, POLE: 2, NATIVE: 5}
        and all(x["source_100us_grid_rejected"] is True and x["source_100us_rk4_radius"] > 1
                for x in rows)
        and all(x["matrix_native_max_abs"] < 1e-10 for x in rows)
        and overlap(rows) == {"motor": [6,12], "reducer": [0,12]},
        "Xiang conditional fixed roster differs",
    )
    for x in rows:
        require(math.isfinite(x["maximum_real_pole_per_s"]), "Xiang invalid pole")
        if x["status"] == NATIVE:
            require(
                x["maximum_real_pole_per_s"] < 0
                and [(v["duration_s"], v["step_s"], v["native_ticks"]) for v in x["native_runs"]]
                == [(.05, 2e-6, 25000), (.05, 1e-6, 50000)]
                and all(v["status"] == "completed" and v["radius"] < 1 for v in x["native_runs"])
                and "independent_3s_reference" in x,
                "Xiang refined native result differs",
            )
        else:
            require(
                not x["native_runs"] and "independent_3s_reference" not in x
                and ((x["maximum_real_pole_per_s"] > 0) == (x["status"] == UNSTABLE)),
                "Xiang rejected/pole-only result differs",
            )


def load_xiang_step_projection(result_path, result_sha, pdf_path, catalog_row, manifest_row):
    m = load_manifest()
    require(
        type(catalog_row) is dict and document_hash(catalog_row) == ROW_SHA
        and type(manifest_row) is dict and document_hash(manifest_row) == RAW_ROW_SHA
        and document_hash(m) == MANIFEST_SHA,
        "canonical Xiang Fig13 source identity differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Xiang Fig13 aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 41910 and _digest(raw) == RESULT_SHA, "Xiang Fig13 aggregate differs")
    r = json.loads(raw)
    require((json.dumps(r, sort_keys=True, indent=2, allow_nan=False)+"\n").encode() == raw,
            "noncanonical Xiang Fig13 aggregate")
    validate(r)
    pdf = Path(pdf_path).absolute()
    require(pdf.resolve() == pdf and pdf.is_file() and pdf.stat().st_size == PDF_BYTES,
            "Xiang Fig13 PDF missing, linked or changed")
    source = pdf.read_bytes()
    require(source.startswith(b"%PDF-") and _digest(source) == PDF_SHA, "Xiang VOR bytes differ")
    for path, digest in (PINS | {ENTRY: CODE_SHA}).items():
        require(_digest(_file(ROOT, path).read_bytes()) == digest, "Xiang runner/core pin differs")
    return r


def render_local_xiang_step(r):
    rows = r["conditions"]
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="xiang-fig13-step">',
        "<h4>Xiang · Fig.13 双编码器 300rpm 阶跃与条件原生初段</h4>",
        "<p>原文 PDF 与固定结果/代码字节已核对；源矢量显示区间仅为 ±1.2pt 几何敏感性"
        "和时间刻度误差，不是原始采样或统计置信区间。横轴 5ms 刻度、总3s；"
        "源正文称粉色给定，实际 PDF 矢量给定为黑色。</p>",
        f"<p>源PDF <code>{PDF_SHA}</code>；运行器 <code>{CODE_SHA}</code>；"
        f"结果摘要 <code>{RESULT_SHA}</code></p>",
        "<p>图注 Vkp=15、k1=.8/.7/.6/.5；正文 Vkp=4、k1=.5，且图13c正文 .7"
        "与图注 .6 不一致。Kt=100 印刷单位0；PI 时间常数或积分增益、"
        "反射坐标/归一化均未知，不断言原作者错误。</p>",
        "<table><thead><tr><th>图注 k1</th><th>电机90%区间 s</th><th>减速器90%区间 s</th>"
        "<th>电机尾段峰峰 rpm</th><th>减速器尾段峰峰 rpm</th></tr></thead><tbody>",
    ]
    for v in r["source_fig13_vector_intervals"]:
        def interval(x):
            return f"{x[0]:.6f}–{x[1]:.6f}"
        parts.append(f'<tr><td>{v["caption_k1"]:.1f}</td>'
                     f'<td>{interval(v["motor"]["first_rise_s"]["90"])}</td>'
                     f'<td>{interval(v["reducer"]["first_rise_s"]["90"])}</td>'
                     f'<td>{interval(v["motor"]["tail_peak_to_peak_rpm"])}</td>'
                     f'<td>{interval(v["reducer"]["tail_peak_to_peak_rpm"])}</td></tr>')
    parts += [
        "</tbody></table><p>四个图示电机90%上界均早于减速器下界；尾段范围下界均为0，"
        "不能确认 .7/.3 最优或稳健晚段排序。40固定假设中33连续不稳定、2仅极点、5条件初段；"
        "全部100µs RK4 网格拒绝（2µs源滞后），100µs是源PWM周期，不是已知源积分步或"
        "控制器不稳定证明。独立3s参考不是3s原生仿真。仅首50ms、2/1µs细分，"
        "375000 原生 RK4 步。原图10/50/90%区间比较仅6/24重叠（电机6/12，减速器0/12）。"
        "独立5ms样本的第一次交叉不排除更早网格间交叉；末窗时间不完全一致。</p>",
        "<table><thead><tr><th>PI假设</th><th>Vkp</th><th>k1</th><th>归一因子</th>"
        "<th>最大实部 s⁻¹</th><th>100µs谱半径</th><th>状态</th><th>原生积分步</th>"
        "<th>独立3s电机/减速器90% s</th></tr></thead><tbody>",
    ]
    for x in rows:
        ref = x.get("independent_3s_reference")
        crossings = "无"
        if ref:
            crossings = " / ".join(
                interval(ref[s]["first_rise_5ms_bracket_s"]["90"]) for s in ("motor","reducer")
            )
        mode = "时间常数" if x["convention"] == "time_constants" else "积分增益"
        parts.append(f'<tr data-xiang-fig13-condition="1"><td>{mode}</td>'
                     f'<td>{x["vkp"]:g}</td><td>{x["k1"]:g}</td>'
                     f'<td>{x["normalization_factor"]:g}</td>'
                     f'<td>{x["maximum_real_pole_per_s"]:.6g}</td>'
                     f'<td>{x["source_100us_rk4_radius"]:.6g}</td>'
                     f'<td>{LABELS[x["status"]]}</td>'
                     f'<td>{sum(v["native_ticks"] for v in x["native_runs"])}</td>'
                     f'<td>{crossings}</td></tr>')
    parts += [
        "</tbody></table><p>条件连续无饱和、未知真实母线/电流约束、负载/摩擦及预历史。"
        "仅已审核汇总，不读取矢量几何、不重跑、不公开原始波形或路径。"
        "不能确认原始控制器、原论文闭环或独立硬件。</p></section>",
    ]
    return "".join(parts)
