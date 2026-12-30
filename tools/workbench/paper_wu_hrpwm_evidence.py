"""Private Wu high-resolution PWM measured summaries and conditional replay projection."""

import json
import math
from pathlib import Path

from benchmarks import frontier_wu_hrpwm as w
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = w.DOI
ENTRY = "benchmarks/frontier_wu_hrpwm.py"
ROOT = Path(w.__file__).resolve().parents[1]
REVIEWED_RESULT_SHA = "8b88e8c3b7a3eb44aad19cb396884ed47b9588e1ac2dc9ec71e216e41051e8b7"


def _json(raw):
    def unique(items):
        data = {}
        for key, value in items:
            require(key not in data, "duplicate Wu JSON key")
            data[key] = value
        return data

    data = json.loads(raw, object_pairs_hook=unique)
    require(
        type(data) is dict
        and (json.dumps(data, sort_keys=True, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Wu result JSON",
    )
    return data


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _close(a, b):
    return _number(a) and _number(b) and math.isclose(a, b, rel_tol=1e-11, abs_tol=1e-12)


def load_wu_hrpwm_projection(result_path, result_sha, pdf_path, catalog_row):
    """Verify reviewed result/source/code and descriptions; no native solver execution."""
    require(result_sha == REVIEWED_RESULT_SHA, "reviewed Wu result identity required")
    entry = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["input_policy"] == "operator_local"
        and catalog_row["intake_cohort"] == "frontier_dec30"
        and entry is not None
        and entry["path"] == ENTRY,
        "catalog does not bind reviewed Wu entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(entry["sha256"] == code_sha, "reviewed Wu entrypoint bytes differ")
    result_path = Path(result_path).absolute()
    raw = _file(result_path.parent, result_path.name).read_bytes()
    require(_digest(raw) == result_sha, "Wu aggregate result identity differs")
    report = _json(raw)
    require(
        report["doi"] == DOI
        and report["pdf_sha256"] == w.PDF_SHA
        and report["source"] == w.SOURCE
        and report["original_closed_loop_acceptance"] is False
        and report["independent_hardware_acceptance"] is False,
        "Wu source/scope identity differs",
    )
    pdf = Path(pdf_path).absolute()
    require(pdf.resolve() == pdf, "linked Wu source file")
    w.verify_pdf(pdf)
    t = report["timing"]
    require(
        t["valid_commands"] == 15982
        and t["audited_boundary_bits"] == 926552
        and t["appendix_interval_mismatches"] == 0
        and t["literal_eq19_ambiguous_commands"] == 9988
        and t["literal_eq19_ambiguous_bits"] == 159808
        and t["ideal_positive_width_slope_ps"] == -800
        and t["ideal_negative_width_slope_ps"] == 800
        and t["ideal_positive_intercept_us"] == 12.796
        and t["ideal_negative_intercept_ns"] == -4
        and t["table4_measured_positive_slope_ps"] == [-800.01, -800.01]
        and t["table4_measured_negative_slope_ps"] == [800, 800]
        and t["table4_measured_negative_intercept_ns"] == [-4.1226, -4.1302]
        and _close(t["common_serializer_latency_ns"], 3 * 6.4),
        "Wu serializer/table4 summary differs",
    )
    c = report["clocks"]
    require(
        set(c) == set(w.clocks())
        and all(_close(v, w.clocks()[k]) for k, v in c.items())
        and c["half_line_Ts_from_Ki_s"] > c["half_line_Ts_from_Kp_s"],
        "Wu clocks/parameter mismatch differs",
    )
    measured = report["original_table6"]
    require(len(measured) == len(w.TABLE), "Wu original table6 row count differs")
    for row, (ref, coarse, fine, pct) in zip(measured, w.TABLE, strict=True):
        require(
            row["ref_mA"] == ref
            and row["coarse_pp_mA"] == coarse
            and row["fine_pp_mA"] == fine
            and row["reported_pct"] == pct
            and _close(row["calculated_pct"], 100 * (1 - fine / coarse)),
            "Wu original table6 measured summary differs",
        )
    require(
        report["original_fig15"]
        == dict(
            ref_frequency_Hz=5,
            amplitude_mA=10,
            offset_mA=30,
            reported_coarse_pp_mA=4,
            reported_fine_pp_mA=2,
        ),
        "Wu source Fig15 summary differs",
    )
    descs = {n: w.compile_pi(w.PWM * n).description for n in (1, 2)}
    modelhash = {n: document_hash(desc) for n, desc in descs.items()}
    native = report["conditional_native"]
    expected = [
        (ref, res, n) for ref, *_ in w.TABLE for res in (800.0, 6400.0, 12800.0) for n in (1, 2)
    ]
    require(len(native) == len(expected), "Wu native conditional count differs")
    for row, (ref, res, n) in zip(native, expected, strict=True):
        require(
            _close(row["ref_mA"], ref)
            and _close(row["resolution_ps"], res)
            and row["control_periods"] == n
            and row["ticks"] == 600
            and row["model_sha"] == modelhash[n]
            and all(
                _number(row[k]) and row[k] >= 0
                for k in (
                    "tail_q_pp_mA",
                    "tail_q_mean_mA",
                    "max_native_error_A",
                    "max_pi_error_V",
                    "max_voltage_quantization_error_V",
                )
            )
            and row["max_native_error_A"] < 1e-12
            and row["max_pi_error_V"] < 1e-12,
            "Wu compiled native scope/metric differs",
        )
    require(
        max(r["tail_q_pp_mA"] for r in native if r["resolution_ps"] == 800)
        < min(r["fine_pp_mA"] for r in measured)
        and max(r["tail_q_pp_mA"] for r in native if r["resolution_ps"] != 800)
        < min(r["coarse_pp_mA"] for r in measured),
        "Wu measured vs conditional scope witness differs",
    )
    return dict(
        result_sha=result_sha,
        code_sha=code_sha,
        pdf_sha=w.PDF_SHA,
        descs=descs,
        modelhash=modelhash,
        report=report,
    )


def render_local_wu_hrpwm(p):
    """Show measured summaries and separate simulated sample-boundary values only."""
    r = p["report"]
    t, c = r["timing"], r["clocks"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Wu 800 ps 中心对齐 HRPWM</h4>",
        "<p>核对实际出版 PDF（22 页）、既有严格结果 JSON 与重建编译说明。"
        "原文表4/6为作者硬件测量汇总；下文 OEAL 输出仅为显式假设下的条件性闭环样本，"
        "无原始示波器记录、未重做 FPGA 综合或独立硬件实验，不绘制未记录的波形。</p><dl>",
        f"<dt>原始 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>可信结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<h4>结构 · 源比较器、串行化时序、PI 子模型</h4>",
        f"<p>源比较区间 9–15990；{t['valid_commands']} 个命令，"
        f"{t['audited_boundary_bits']} 个边界位核验（不是逐位整周期全量读取），"
        f"Appendix A 与独立区间公式不一致 {t['appendix_interval_mismatches']}。"
        "其他恒定区间由比较器排序约束。</p>",
        f"<p>正文 Eq. (19) 等值谓词引用未延时阈值，与 Eq. (18)/(20) 不同，"
        f"{t['literal_eq19_ambiguous_commands']} 个命令、"
        f"{t['literal_eq19_ambiguous_bits']} 个边界位谓词重叠或遗漏。"
        "附录一致使用延时比较值，故保留正文歧义而非认定真实 FPGA 错误。</p>",
        "<details><summary>条件矩形积分 PI，两种采样间隔候选编译描述</summary><dl>",
    ]
    for n, desc in p["descs"].items():
        parts.append(f"<dt>{n} PWM 周期</dt><dd><code>{_h(p['modelhash'][n])}</code></dd>")
        for eq in desc["equations"]:
            parts.append(f"<dt>{_h(eq['name'])}</dt><dd><code>{_h(eq['expr'])}</code></dd>")
    parts.extend(
        [
            "</dl></details><h4>作者表4 · 实测脉宽直线拟合与理想整数槽位</h4>",
            "<table><thead><tr><th>项</th><th>理想</th><th>CH1</th><th>CH2</th></tr></thead><tbody>",
            f"<tr><th>正输出斜率 (ps)</th><td>{t['ideal_positive_width_slope_ps']:.2f}</td>"
            + "".join(f"<td>{v:.2f}</td>" for v in t["table4_measured_positive_slope_ps"])
            + "</tr>",
            f"<tr><th>负输出斜率 (ps)</th><td>{t['ideal_negative_width_slope_ps']:.2f}</td>"
            + "".join(f"<td>{v:.2f}</td>" for v in t["table4_measured_negative_slope_ps"])
            + "</tr>",
            f"<tr><th>负输出截距 (ns)</th><td>{t['ideal_negative_intercept_ns']:.4f}</td>"
            + "".join(f"<td>{v:.4f}</td>" for v in t["table4_measured_negative_intercept_ns"])
            + "</tr>",
            "</tbody></table><p>理想斜率吻合；保留负输出实测截距偏差。"
            f"串行公共管线 {t['common_serializer_latency_ns']:.1f} ns，不代表传感到执行延迟。</p>",
            "<h4>时序 · PWM、测量与日志不可混为一谈</h4><dl>",
            f"<dt>PWM 周期</dt><dd>{c['pwm_s'] * 1e6:.1f} µs（78.125 kHz）</dd>",
            f"<dt>20 MHz/OSR256 输出间隔</dt><dd>{c['cic_output_spacing_s'] * 1e6:.1f} µs</dd>",
            f"<dt>理想 sinc3 群延迟</dt><dd>{c['cic_group_delay_s'] * 1e6:.3f} µs"
            "（非实测延迟）</dd>",
            f"<dt>40 kSPS 日志间隔</dt><dd>{c['ethernet_spacing_s'] * 1e6:.1f} µs</dd>",
            f"<dt>线参数反推 Eq. (23)/(24) Ts</dt><dd>{c['line_Ts_from_Kp_s'] * 1e6:.3f}/"
            f"{c['line_Ts_from_Ki_s'] * 1e6:.3f} µs</dd>",
            f"<dt>假设半线参数反推 Ts</dt><dd>{c['half_line_Ts_from_Kp_s'] * 1e6:.3f}/"
            f"{c['half_line_Ts_from_Ki_s'] * 1e6:.3f} µs</dd>",
            "</dl><p>相参数转换、采样/应用时点与 PI 更新未被作者独立指定；"
            "反推时钟不一致，不能选取日志间隔冒充控制周期。</p>",
            "<h4>作者表6 · 原始实测电流纹波汇总</h4>",
            "<table><thead><tr><th>命令 (mA)</th><th>传统峰峰 (mA)</th>"
            "<th>精细峰峰 (mA)</th><th>原文降幅</th><th>按舍入值计算</th></tr></thead><tbody>",
        ]
    )
    for row in r["original_table6"]:
        parts.append(
            f"<tr><th>{row['ref_mA']}</th><td>{row['coarse_pp_mA']:.1f}</td>"
            f"<td>{row['fine_pp_mA']:.1f}</td><td>{row['reported_pct']}%</td>"
            f"<td>{row['calculated_pct']:.2f}%</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>200 mA 原文 64%，表内舍入数据计算 65.91%，保留差异，"
            "不据舍入值认定作者错误。Fig. 15 的 5 Hz、10 mA 幅值、30 mA 偏置命令"
            "原文报告 4→2 mA，未复现原波形。</p>",
            "<h4>条件 OEAL 仿真 · 采样点峰峰值，不是原文实测纹波</h4>",
            "<p>静止、半线 R/L、三线理想平均电压、矩形积分 PI、最近脉宽量化；"
            "0.8 ns 精细、6.4 ns 原文粗分辨率、12.8 ns 对称双边变化为不同假设。"
            "每组 600 步、尾部 150 采样点，未包含开关周期内纹波、二极管、CIC 或原实验转速。</p>",
            "<table><thead><tr><th>命令 (mA)</th><th>脉宽槽 (ps)</th><th>控制间隔 (PWM 数)</th>"
            "<th>尾部峰峰 (mA)</th><th>尾部均值 (mA)</th></tr></thead><tbody>",
        ]
    )
    for row in r["conditional_native"]:
        parts.append(
            f"<tr><th>{row['ref_mA']:.0f}</th><td>{row['resolution_ps']:.0f}</td>"
            f"<td>{row['control_periods']}</td><td>{row['tail_q_pp_mA']:.6f}</td>"
            f"<td>{row['tail_q_mean_mA']:.6f}</td></tr>"
        )
    maxerr = max(row["max_native_error_A"] for row in r["conditional_native"])
    parts.extend(
        [
            "</tbody></table>",
            f"<p>30 组×600 步，独立固定坐标 RL 解析解最大差 {_h(maxerr)} A。"
            "所有条件峰峰值均低于作者同类分辨率实测范围，保留绝对数值不匹配。"
            "没有原始真实纹波数据、时钟与电机加载确认；完整原文闭环复现及独立硬件门槛均未通过。</p>",
            "</div>",
        ]
    )
    return "".join(parts)
