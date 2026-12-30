"""Read-only Zhang Hall exact-source figure and native transform aggregate panel."""

import json
import math
from pathlib import Path

from benchmarks import frontier_zhang_hall as hall
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = hall.DOI.lower()
ENTRY = "benchmarks/frontier_zhang_hall.py"
ROOT = Path(hall.__file__).resolve().parents[1]
REVIEWED_RESULT_SHA = "050399ea13d7324805b57c560fceb251eab81f9988a9143a63de1c1b0e79aaca"
REVIEWED_CODE_SHA = "3cf26a2c7f976a7649894ebaf2adb61afb8cd1d608d15f421383e0dcfc8bc831"


def _json(raw):
    def unique(items):
        obj = {}
        for k, v in items:
            require(k not in obj, "duplicate Zhang Hall JSON key")
            obj[k] = v
        return obj

    obj = json.loads(raw, object_pairs_hook=unique)
    require(
        type(obj) is dict
        and (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Zhang Hall JSON",
    )
    return obj


def _num(x):
    return type(x) in (float, int) and math.isfinite(x)


def load_zhang_hall_projection(result_path, result_sha, pdf_path, catalog_row):
    """Read only exact reviewed result/PDF identity; no optional decoder or solver invocation."""
    require(result_sha == REVIEWED_RESULT_SHA, "reviewed Zhang Hall result identity required")
    entry = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["input_policy"] == "operator_local"
        and catalog_row["intake_cohort"] == "frontier_dec30"
        and entry is not None
        and entry["path"] == ENTRY,
        "catalog does not bind reviewed Zhang Hall entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(
        code_sha == entry["sha256"] == REVIEWED_CODE_SHA,
        "reviewed Zhang Hall entrypoint bytes differ",
    )
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == result_sha, "Zhang Hall aggregate result identity differs")
    r = _json(raw)
    require(
        r["doi"] == hall.DOI
        and r["source_pdf_sha256"] == hall.PDF_SHA
        and r["source_url"] == hall.URL
        and r["source_note_sha256"] == hall.TRANS_SHA == hall.sha(hall.TEXT.encode())
        and all(
            r[k] is False
            for k in (
                "original_raw_data",
                "original_closed_loop_acceptance",
                "independent_hardware_acceptance",
            )
        ),
        "Zhang Hall source/run/scope identity differs",
    )
    hall.verify_pdf(Path(pdf_path).absolute())
    fig = r["figure23"]
    markers = fig["markers"]
    require(
        fig["page"] == 11
        and len(markers) == 12
        and [x["rpm"] for x in markers]
        == [12, 60, 120, 240, 360, 480, 600, 720, 840, 960, 1080, 1200],
        "Zhang Hall figure marker conditions differ",
    )
    for a in markers:
        lo, hi = a["aperture_percent"]
        mid = a["center_percent"]
        require(
            all(_num(x) for x in (lo, hi, mid, a["plot_x_rpm"]))
            and abs(a["plot_x_rpm"] - a["rpm"]) < 1
            and lo < mid < hi
            and a["above_5_entire_aperture"] == (lo > 5)
            and a["source_narrative_above360"] == (a["rpm"] > 360),
            "Zhang Hall plot marker aperture differs",
        )
    require(
        [a["rpm"] for a in markers if a["rpm"] > 360 and a["above_5_entire_aperture"]]
        == fig["above360_entire_aperture_above5"]
        == [480]
        and abs(markers[0]["center_percent"] - 9.85) < 0.02,
        "Zhang Hall retained source discrepancy differs",
    )
    c = r["source_calibration"]
    cases = r["cases"]
    low = r["short_window"]
    require(
        c["k"] == hall.K
        and c["actual_calibration_data"] is False
        and c["source_id_A"] == list(range(0, -15, -2))
        and c["source_reported_R2"] == [0.985, 0.992]
        and abs(c["independent_ideal_k"] - hall.K) < 1e-12
        and r["author_static_points"] == 44
        and r["author_step_90pct_ms"] == [4.6, 4.8]
        and r["author_execution_us"] == 6.45
        and r["author_zero_crossing_max_A"] == 4.2
        and r["author_interrupt_hz"] == 10000,
        "Zhang Hall source condition differs",
    )
    require(
        [a["variant"] for a in cases] == list(hall.VARIANTS)
        and len(low) == 8
        and r["native_fixed_angle_samples"] == 55400
        and r["compiler_probes"] == 264
        and 0 <= r["independent_inverse_max_A"] < 1e-11
        and 0 <= r["independent_phasor_comparison_max_A"] < 1e-10,
        "Zhang Hall native totals differ",
    )
    for a in cases:
        require(
            a["points"] == 44
            and a["native_samples"] == 8800
            and all(
                len(a[k]) == 3 and all(_num(v) and v >= 0 for v in a[k])
                for k in ("synchronous_rmse_A", "synchronous_max_A", "independent_ls_rmse_A")
            ),
            "Zhang Hall conditional metrics differ",
        )
    require(
        cases[1]["synchronous_rmse_A"][0] > 5
        and cases[1]["synchronous_rmse_A"][2] < 1e-10
        and cases[2]["synchronous_rmse_A"][2] > 3
        and cases[4]["synchronous_rmse_A"][1] > 2,
        "Zhang Hall conditional negatives differ",
    )
    require(
        [a["rpm"] for a in low] == [0, 12, 60, 120, 360, 480, 1200, -120]
        and low[0]["temporal_rank"] == 1
        and low[0]["independent_ls_q_error_A"] is None
        and low[0]["temporal_condition"] is None
        and low[1]["temporal_condition"] > 10000,
        "Zhang Hall low-speed rank negative differs",
    )
    for a in low[1:]:
        require(
            a["temporal_rank"] == 3
            and all(
                _num(a[k])
                for k in ("temporal_condition", "independent_ls_q_error_A", "synchronous_q_error_A")
            ),
            "Zhang Hall low-speed metrics differ",
        )
    return dict(
        result_sha=result_sha,
        code_sha=code_sha,
        pdf_sha=hall.PDF_SHA,
        source_note_sha=hall.TRANS_SHA,
        markers=markers,
        cases=cases,
        low=low,
        report=r,
    )


def render_local_zhang_hall(p):
    r = p["report"]
    c = r["source_calibration"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Zhang 六线性霍尔电流重构</h4>",
        "<p>IEEE TIE 2026，Bath 机构 CC BY 同行评审接受稿（非 VOR），"
        "本地精确 PDF 与审核结果均核对哈希；大学封页含下载日期。"
        "不附原图或原始数据，不在工作台重跑解码、实验或原算法。</p><dl>",
        f"<dt>DOI</dt><dd>{_h(DOI)}</dd>",
        f"<dt>接受稿 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>数学笔记 SHA-256</dt><dd><code>{_h(p['source_note_sha'])}</code></dd>",
        f"<dt>审核结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd></dl>",
        "<h5>作者实测 / 原图证据（独立于本项目合成试验）</h5>",
        "<p>12 槽 / 10 极，三同相与三反相霍尔；标定 d 电流 0 至 -14 A，2 A 间隔、q=0，"
        f"作者 k={c['k']}、R²={c['source_reported_R2'][0]}–{c['source_reported_R2'][1]}。"
        "原标定数据与实际霍尔信号缩放未知。1200 rpm 共44点，d=0…−7.5 A、q=0…25 A，"
        "2.5 A 间隔、稳定≥3s。Fig23 为 id=0、iq=12.5 A 的转速条件。</p>",
        "<p>Fig23（本地 PDF 第11页）12 个蓝色矢量标记；区间覆盖整个标记并附加 "
        "0.5 pt 注册余量。不是实测误差棒。正文写 360 rpm 以上 &lt;5%；"
        "480 rpm 标记连同保守区间仍高于5%。只保留图文不一致，不能由此断言作者实验错误。</p>",
        "<table><thead><tr><th>rpm</th><th>图中心 %</th><th>图形守界 %</th>"
        "<th>上阈值条件</th></tr></thead><tbody>",
    ]
    for a in p["markers"]:
        lo, hi = a["aperture_percent"]
        note = (
            "正文以上360且守界>5"
            if a["rpm"] > 360 and a["above_5_entire_aperture"]
            else "未作此判断"
        )
        parts.append(
            f"<tr><td>{a['rpm']}</td><td>{a['center_percent']:.6f}</td>"
            f"<td>{lo:.6f}–{hi:.6f}</td><td>{_h(note)}</td></tr>"
        )
    parts += [
        "</tbody></table><p>作者 Fig24 600 rpm 的 90% 响应 4.6/4.8 ms，"
        "Fig25 过零峰值4.2 A。F28379 1290 周期 / 6.45 µs、10 kHz 中断，"
        "计算时间不是估算器群延迟。Fig26 是软件屏蔽 LEM A 相的故障模拟，未物理复现。</p>",
        "<h5>独立条件化 OEAL 霍尔相量实验</h5>",
        f"<p>{r['native_fixed_angle_samples']} 次本地原生 Clarke/Park 信号变换样本，"
        "不是 PMSM 动态仿真；六条件中每条件44点、每点200样本。"
        f"{r['compiler_probes']} 个 Eq10/11/23 编译器探针，最大差 "
        f"{r['independent_inverse_max_A']:.6g} A；独立三相信号最小二乘比较 "
        f"{r['independent_phasor_comparison_max_A']:.6g} A。"
        "均使用已知转角，不是作者 MCCF/PLL 或无感算法。理想生成标定只检查实施。"
        "假设幅值 .4 归一化信号单位，不是 T 或 V；误差条件独立合成，不是作者真实饱和曲线。</p>",
        "<table><thead><tr><th>条件</th><th>Eq10 d RMS A</th><th>Eq11 q RMS A</th>"
        "<th>Eq23 d RMS A</th><th>独立 LS Eq10 / Eq11 / Eq23 RMS A</th></tr></thead><tbody>",
    ]
    for a in p["cases"]:
        parts.append(
            f"<tr><td>{_h(a['variant'])}</td>"
            + "".join(f"<td>{v:.6g}</td>" for v in a["synchronous_rmse_A"])
            + "<td>"
            + " / ".join(f"{v:.6g}" for v in a["independent_ls_rmse_A"])
            + "</td></tr>"
        )
    parts += [
        "</tbody></table><h5>10 ms 短窗：独立时间分离模型的可辨识性</h5>",
        "<p>零速下时间正弦/DC 分离秩1拒绝求解；已知角度的直接空间均值仍可计算，"
        "此负例不代表一般零速不可辨识定理。低速病态与正负转速不对称的同步均值仅条件结果。</p>",
        "<table><thead><tr><th>rpm</th><th>秩</th><th>条件数</th>"
        "<th>原生均值 q 误差 A</th><th>独立 LS q 误差 A</th></tr></thead><tbody>",
    ]

    def val(x):
        return "拒绝" if x is None else f"{x:.6g}"

    for a in p["low"]:
        parts.append(
            f"<tr><td>{a['rpm']}</td><td>{a['temporal_rank']}</td>"
            f"<td>{val(a['temporal_condition'])}</td><td>{val(a['synchronous_q_error_A'])}</td>"
            f"<td>{val(a['independent_ls_q_error_A'])}</td></tr>"
        )
    parts += [
        "</tbody></table><p>未取得作者真实 FEA、霍尔原始记录、滤波器/PLL 增益或采样端口绑定；"
        "不宣称独立闭环或硬件验证，不推断作者实际控制器性能。</p></div>"
    ]
    return "\n".join(parts)
