"""Private reviewed Lin HY source-indexed observer diagnostics, aggregate only."""

import json
import math
from pathlib import Path

from benchmarks import frontier_lin_hybrid_observer as lin
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = lin.DOI
ENTRY = "benchmarks/frontier_lin_hybrid_observer.py"
ROOT = Path(lin.__file__).resolve().parents[1]
REVIEWED_RESULT_SHA = "5bc6830a06f7418117be7bb46d2d55feca84d2156f8cdb9c0a2a08f3f7b0dd50"
REVIEWED_CODE_SHA = "3045818e895ad2de062881ad7ddcc889dc0dc0ef2239d108e2b75dee5e22410d"
PORTS = ("paired_end_current", "literal_next_voltage", "oracle_flux_increment", "paired_double_RL")
METHODS = ("hy", "full", "euler", "prior_derivative_average")


def _json(raw):
    def unique(items):
        d = {}
        for k, v in items:
            require(k not in d, "duplicate Lin HY JSON key")
            d[k] = v
        return d

    d = json.loads(raw, object_pairs_hook=unique)
    require(
        type(d) is dict
        and (json.dumps(d, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Lin HY JSON",
    )
    return d


def _num(x):
    return type(x) in (int, float) and math.isfinite(x)


def load_lin_hybrid_projection(result_path, result_sha, catalog_row):
    """Check reviewed local result and source-indexed note; do not recompute."""
    require(result_sha == REVIEWED_RESULT_SHA, "reviewed Lin HY result identity required")
    e = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["input_policy"] == "bundled"
        and catalog_row["intake_cohort"] == "frontier_dec30"
        and e is not None
        and e["path"] == ENTRY,
        "catalog does not bind reviewed Lin HY entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(e["sha256"] == code_sha == REVIEWED_CODE_SHA, "reviewed Lin HY entrypoint bytes differ")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == result_sha, "Lin HY aggregate result identity differs")
    r = _json(raw)
    require(
        r["doi"] == DOI
        and r["source_url"] == lin.URL
        and r["source_note_sha256"] == lin.TRANS_SHA == lin.sha(lin.TEXT.encode())
        and all(
            r[k] is False
            for k in (
                "source_pdf_bytes",
                "original_data",
                "original_closed_loop_acceptance",
                "independent_hardware_acceptance",
            )
        )
        and "NDA" in r["original_data_gate"]
        and r["source_table3"] == lin.SOURCE_BOUNDARIES
        and r["source_table1"] == lin.SOURCE_OPERATIONS,
        "Lin HY source/run/scope differs",
    )
    require(
        r["source_parameters"]
        == dict(
            R_ohm=lin.R,
            L_H=lin.L,
            p=lin.P,
            period_s=lin.TS,
            observer_bandwidth_rad_s=lin.W0,
            controller_bandwidth_rad_s=lin.WC,
        )
        and r["assumed_parameters"]
        == dict(psi_Wb=lin.PSI, b0=1, beta1=lin.B1, beta2=lin.B2, Kp=lin.KP)
        and r["source_measured_execution_us"] == 18.5
        and r["source_adrc_mul_reduction_percent"] == 30
        and math.isclose(r["source_adrc_unweighted_operation_reduction_percent"], 21.27659574468),
        "Lin HY source parameters/operation count differs",
    )
    require(
        r["native_unique_periods"] == 1440
        and r["generated_probes"] == 1080
        and 0 <= r["native16_exact_max_A"] < 0.00005
        and 0 <= r["native_exact_max_A"] < 0.0007
        and r["native16_exact_max_A"] < r["native_exact_max_A"] / 15
        and 0 <= r["compiled_flux_increment_max_abs_Wb"] < 1e-12
        and 0 <= r["compiled_z2_increment_max_abs_V"] < 1e-12,
        "Lin HY native summary differs",
    )
    cross = r["cross_term"]
    require(
        [a["h_s"] for a in cross] == [lin.TS / 2**k for k in range(4)]
        and cross[0]["flux_hy_fine_Wb"] > 50 * cross[0]["flux_full_fine_Wb"]
        and cross[-1]["flux_cross_term_residual_Wb"]
        < cross[0]["flux_cross_term_residual_Wb"] / 400,
        "Lin HY local cross-term negative differs",
    )
    for a in cross:
        require(
            all(
                _num(a[k]) and a[k] >= 0
                for k in (
                    "flux_full_hy_Wb",
                    "flux_hy_fine_Wb",
                    "flux_full_fine_Wb",
                    "flux_cross_term_residual_Wb",
                )
            )
            and all(_num(a[k]) for k in ("z2_full_hy_V", "z2_leading_V")),
            "Lin HY local cross-term metrics differ",
        )
    cases = r["cases"]
    require(
        len(cases) == 96
        and {(a["rpm"], a["excitation"], a["port"], a["method"]) for a in cases}
        == {
            (rpm, ex, port, method)
            for rpm in (7000, 8000, 20000)
            for ex in ("steady", "rich")
            for port in PORTS
            for method in METHODS
        },
        "Lin HY native condition coverage differs",
    )
    for a in cases:
        require(
            a["ticks"] == 239
            and a["rejected"] is False
            and all(
                _num(a[k]) and a[k] >= 0
                for k in ("angle_rms_deg", "magnitude_rms_Wb", "one_tick_later_label_angle_rms_deg")
            )
            and _num(a["angle_terminal_deg"]),
            "Lin HY observer metric/count differs",
        )
        e = a["held_port_local_fine_flux_max_Wb"]
        require(
            (a["method"] in ("hy", "full") and _num(e) and e >= 0)
            or (a["method"] not in ("hy", "full") and e is None),
            "Lin HY fine comparator differs",
        )
    b = {
        (a["port"], a["method"]): a
        for a in cases
        if a["rpm"] == 20000 and a["excitation"] == "rich"
    }
    require(
        b["paired_end_current", "hy"]["angle_rms_deg"] < 0.04
        and b["literal_next_voltage", "hy"]["angle_rms_deg"] > 80
        and b["literal_next_voltage", "hy"]["one_tick_later_label_angle_rms_deg"] > 50
        and b["paired_double_RL", "hy"]["angle_rms_deg"] > 16
        and b["oracle_flux_increment", "hy"]["angle_rms_deg"] < 1e-10
        and math.isclose(b["oracle_flux_increment", "hy"]["one_tick_later_label_angle_rms_deg"], 60)
        and b["paired_end_current", "prior_derivative_average"]["angle_rms_deg"] > 40,
        "Lin HY epoch/parameter counterexamples differ",
    )
    return dict(result_sha=result_sha, code_sha=code_sha, source_note_sha=lin.TRANS_SHA, report=r)


def render_local_lin_hybrid(p):
    r = p["report"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Lin 高速 PMSM HY-ADRC 磁链观测器</h4>",
        "<p>Scientific Reports 2026，核对 PMC13049048 原始索引全文；未取得精确原论文 PDF 字节。"
        "作者原始工业样机数据明确保密 / NDA，不联系作者、不分发源图或数据。"
        "以下是独立数学笔记和条件化 OEAL 运算，不是原闭环或硬件验证。</p><dl>",
        f"<dt>DOI</dt><dd>{_h(DOI)}</dd>",
        f"<dt>审核结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>数学笔记 SHA-256（非 PDF）</dt><dd><code>{_h(p['source_note_sha'])}</code></dd></dl>",
        "<h5>作者报告条件（不与本项目合成指标直接比较）</h5>",
        "<p>100 kW、20,000 rpm、2极对、R=7.03 mΩ、Ld=Lq=.204 mH，4 kHz PWM/观测。"
        "作者给出 ESO / 控制带宽 800/80 rad/s；实际 PM 磁链、b0 与增益实现未确认。"
        "本项目仅用假设 ψ=.05 Wb、b0=1、β1=1600/s、β2=640000/s²、Kp=80/s；不推断额定电流约定。</p>",
        "<table><thead><tr><th>作者观测器 / 离散方式</th><th>最大稳定 rpm @4kHz</th>"
        "<th>20krpm 最小载波比</th></tr></thead><tbody>",
    ]
    for m, rpm, ratio in r["source_table3"]:
        parts.append(f"<tr><td>{_h(m)}</td><td>{_h(str(rpm))}</td><td>{ratio}</td></tr>")
    parts += [
        "</tbody></table><p>作者表1 ADRC RK4 / HY 乘法100/70，乘法减少30%；"
        "五类运算不加权总数只减少21.2766%，不是实测执行时间或 CPU 周期减少比例。"
        "作者报告 HY 18.5 µs @200MHz、4kHz，而本诊断未测芯片时序。</p>",
        "<h5>独立局部积分数学交叉项</h5>",
        "<p>Eq24–26 全状态联合 RK4；Eq29–32 HY 在线性外部增量之外，单独积分非线性，"
        "两者阶次不自动等同。对同一保持端口、同一初值，遗漏主交叉项 h²/2 G′(X)a；"
        "独立有限差分与64子步显式中点细解。磁链 Wb 与 ESO 扰动电压 V 分开。</p>",
        "<table><thead><tr><th>h µs</th><th>HY/全RK4磁链差 Wb</th><th>HY/细解 Wb</th>"
        "<th>全RK4/细解 Wb</th><th>主交叉项剩余 Wb</th><th>z2 全减 HY V</th>"
        "<th>z2 主交叉项 V</th></tr></thead><tbody>",
    ]
    for a in r["cross_term"]:
        keys = (
            "flux_full_hy_Wb",
            "flux_hy_fine_Wb",
            "flux_full_fine_Wb",
            "flux_cross_term_residual_Wb",
            "z2_full_hy_V",
            "z2_leading_V",
        )
        parts.append(
            f"<tr><td>{1e6 * a['h_s']:.4g}</td>"
            + "".join(f"<td>{a[k]:.6g}</td>" for k in keys)
            + "</tr>"
        )
    parts += [
        "</tbody></table><h5>实际 OEAL 原生电气保持与条件观测</h5>",
        f"<p>6 条固定速度独立电气轨迹 {r['native_unique_periods']} 次保持，"
        f"8/16 子步原生 RK4 对独立静止坐标矩阵指数最大差 {r['native_exact_max_A']:.6g} / "
        f"{r['native16_exact_max_A']:.6g} A；{r['generated_probes']} 个生成算术探针磁链/扰动增量 "
        f"最大差 {r['compiled_flux_increment_max_abs_Wb']:.6g} Wb / "
        f"{r['compiled_z2_increment_max_abs_V']:.6g} V。"
        "合成外部电压和电流，不是论文原激励；观测器输出未接入 FOC。</p>",
        "<p>previous terminal/paired end-current 与 literal 次电压配旧电流差属于不同端口假设；"
        "同时保留晚一拍标签反例。oracle 是已知真实 PM 磁链增量，不是测量；"
        "参数错配 R/L 同时翻倍。原文所称 Tustin（Eq22–23）平均前次已计算导数，"
        "这里保留此字面显式分支，并非隐式梯形或双线性变换。</p>",
        "<p>96 条重复条件共22944步全部数值有限，但不代表稳定性/性能通过。"
        "联合RK4更接近保持端口的局部细解；HY/Euler 在正确的端点增量初始条件可精确恢复端点，"
        "这两个目标不同。角度 RMS 和时间标签必须独立核查。</p>",
        "<table><thead><tr><th>rpm</th><th>激励</th><th>端口</th><th>积分</th><th>步数</th>"
        "<th>角 RMS °</th><th>晚一拍标签 RMS °</th><th>磁链模 RMS Wb</th>"
        "<th>同保持端口局部细解最大差 Wb</th></tr></thead><tbody>",
    ]
    for a in r["cases"]:
        fine = a["held_port_local_fine_flux_max_Wb"]
        fine_text = "不适用" if fine is None else f"{fine:.6g}"
        parts.append(
            f"<tr><td>{a['rpm']}</td><td>{_h(a['excitation'])}</td><td>{_h(a['port'])}</td>"
            f"<td>{_h(a['method'])}</td><td>{a['ticks']}</td><td>{a['angle_rms_deg']:.6g}</td>"
            f"<td>{a['one_tick_later_label_angle_rms_deg']:.6g}</td>"
            f"<td>{a['magnitude_rms_Wb']:.6g}</td><td>{fine_text}</td></tr>"
        )
    parts += [
        "</tbody></table><p>未取得作者原端口日志、真实参数或闭环反馈。"
        "不宣称源文算法错误，也不宣称原实验或独立硬件验证。</p></div>"
    ]
    return "\n".join(parts)
