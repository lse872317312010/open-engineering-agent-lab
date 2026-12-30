"""Read-only local Shi/Sheng thermal adaptation diagnostic, not a source motor replay."""

import json
import math
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.3390/en19041031"
ENTRY = "benchmarks/frontier_shi_lptn_adaptation.py"
MODULE = "benchmarks.frontier_shi_lptn_adaptation"
CODE_SHA = "99d5345dbf65d72286bf9e454b721bae3764e1d7143a003a70b5531e38865f5f"
RESULT_SHA = "78f4558e390c4329776bf5c7131aefdfe3cc7f22de1d63e982d441390445bd48"
PDF_SHA = "0cbf68014e92189e431d39d3197d18c4f84ded2b5ca5f7839692c6a3b4e127f1"
NATIVE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
PDF_URL = (
    "https://mdpi-res.com/d_attachment/energies/energies-19-01031/"
    "article_deploy/energies-19-01031.pdf"
)
ROOT = Path(__file__).resolve().parents[2]
PDF_SIZE = 5_572_430
PINS = {ENTRY: CODE_SHA, "src/oeal/multiphysics.py": NATIVE_SHA}


def _bind(r):
    e = r.get("entrypoint")
    require(r.get("doi") == DOI and r.get("source_status") == "exact_source_pdf_required"
            and r.get("input_policy") == "operator_local"
            and r.get("intake_cohort") == "frontier_dec30" and r.get("cohort_ref") is None
            and isinstance(e, dict) and e.get("path") == ENTRY and e.get("module") == MODULE
            and e.get("sha256") == CODE_SHA, "reviewed Shi canonical entry differs")


def _source(path):
    # Narrow exception for this exact 5.57 MB PDF; leave the common 4 MiB guard intact.
    p = Path(path).absolute()
    require(p.is_file() and p.resolve() == p and p.stat().st_size == PDF_SIZE,
            "Shi source missing, linked or wrong size")
    with p.open("rb") as f:
        raw = f.read(PDF_SIZE + 1)
    require(len(raw) == PDF_SIZE and _digest(raw) == PDF_SHA, "Shi PDF bytes differ")


def _num(v):
    return type(v) in (int, float) and math.isfinite(v)


def _validate(r):
    expected = dict(
        paper_doi=DOI, source_pdf_url=PDF_URL, source_pdf_sha256=PDF_SHA,
        source_pages=18, native_thermal_rhs_code_sha256=NATIVE_SHA,
        source_network_nodes=39, source_table3_rated_power_kW=10,
        source_table3_poles=12, source_table3_rated_rpm=900,
        source_sample_nominal_hz=1, source_adaptation_interval_s=180,
        source_weight_F=.05, source_copper_coefficient_per_K=.00393,
        source_copper_reference_C=20.,
        source_housing_resistance_original_K_per_W=9.1,
        source_housing_resistance_intentionally_perturbed_K_per_W=6.1,
        source_reported_table5_proposed_time_s=107,
        source_reported_table5_numerical_time_s=459,
        source_reported_table5_proposed_variation_C=1.6,
        source_reported_table5_numerical_variation_C=7.6,
        source_reported_final_proposed_error_C=2.3,
        source_reported_final_EKF_error_C=11.9,
        source_raw_measurement_rows=0, representative_native_thermal_states=3,
        representative_native_sensitivity_ticks=2520,
        representative_parameter_names=[
            "case_ambient_resistance", "winding_capacity", "copper_loss_scale"],
    )
    require(all(type(r[k]) is type(v) and r[k] == v for k, v in expected.items())
            and all(r[k] is False for k in (
                "source_39_node_parameters_complete", "source_full_SQP_rerun",
                "source_hardware_rerun", "full_paper_acceptance", "hardware_acceptance")),
            "Shi source or scope differs")
    cases = r["sensitivity_cases"]
    require([(v["power_mode"], v["samples"]) for v in cases] == [
        (mode, n) for mode in ("fixed_measured_temperature", "state_feedback")
        for n in (180, 360, 720)], "Shi case inventory differs")
    for v in cases:
        require(v["literal_eq34_left_weight_rejected"] is True
                and 0 <= v["analytic_sensitivity_max_abs"] < 1e-6
                and 0 <= v["analytic_objective_gradient_relative_error"] < 1e-6
                and 0 <= v["source_objective_orientation_difference"] < 1e-8
                and 0 <= v["first_order_with_baseline_error"]
                < v["first_order_absolute_without_baseline_error"]
                and all(_num(v[k]) for k in (
                    "initial_objective", "local_perturbed_objective", "first_order_variation",
                    "first_order_absolute_without_baseline_error",
                    "first_order_with_baseline_error")),
                "Shi orientation or baseline witness differs")
        chain = v["omitted_loss_feedback_chain_max_difference"]
        require(_num(chain) and (chain > 1e-4 if v["power_mode"] == "state_feedback"
                                  else chain == 0), "Shi loss chain witness differs")
    schedules = r["representative_single_R_schedules"]
    require(len(schedules) == 2, "Shi schedule count differs")
    for a, norm in zip(schedules, (False, True), strict=True):
        u = a["updates"]
        require(a["objective_normalized_by_rows"] is norm
                and a["within_0p05_K_per_W"] is (not norm)
                and [v["history_samples"] for v in u] == [180, 360, 540, 720]
                and a["final_R_K_per_W"] == u[-1]["fitted_R_K_per_W"]
                and all(v["objective_normalized_by_rows"] is norm
                        and v["accepted"] is True
                        and 0 <= v["objective_after"] <= v["objective_before"]
                        and 3 <= v["fitted_R_K_per_W"] <= 15
                        and type(v["optimizer_iterations"]) is int
                        and 1 <= v["optimizer_iterations"] <= 3
                        and type(v["optimizer_success"]) is bool for v in u),
                "Shi local schedule differs")
        require((abs(a["final_R_K_per_W"] - 9.1) <= .05) is (not norm)
                and [v["optimizer_success"] for v in u] ==
                ([False, False, False, False] if norm else [False, False, True, True]),
                "Shi bounded normalization negative differs")
    require(0 <= r["representative_capacity_steady_max_K_per_JK"] < 1e-10
            and r["representative_capacity_dynamic_max_K_per_JK"] > 1e-5,
            "Shi capacity sensitivity differs")
    return r


def load_shi_projection(result_path, result_sha, source_pdf, catalog_row):
    _bind(catalog_row)
    require(result_sha == RESULT_SHA, "reviewed Shi result digest required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Shi derived bytes differ")

    def unique(items):
        out = {}
        for k, v in items:
            require(k not in out, "duplicate Shi JSON key")
            out[k] = v
        return out

    r = json.loads(raw, object_pairs_hook=unique)
    require(type(r) is dict and
            (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
            "noncanonical Shi aggregate")
    _validate(r)
    _source(source_pdf)
    for name, digest in PINS.items():
        require(_digest(_file(ROOT, name).read_bytes()) == digest,
                "Shi implementation bytes differ")
    return dict(report=r, result_sha=RESULT_SHA, code_sha=CODE_SHA)


def render_local_shi(p):
    r = p["report"]
    cases = r["sensitivity_cases"]
    schedules = r["representative_single_R_schedules"]
    parts = [
        '<div class="panel" data-local-evidence="shi-lptn-derived">',
        '<h4>Shi/Sheng · 2026 热网络参数自适应：原论文指标与三状态条件化复核</h4>',
        '<p>固定18页开放出版原件；源模型39节点，参数与原始测量不全。'
        '只提供派生汇总，不分发原文或温度序列。</p>',
        f'<p>源PDF <code>{PDF_SHA}</code><br>审核代码 <code>{CODE_SHA}</code><br>'
        f'原生热模型 <code>{NATIVE_SHA}</code><br>派生结果 <code>{RESULT_SHA}</code></p>',
        '<h5>原论文表3/表5与作者报告的独立指标</h5>',
        '<p>源表3：10 kW、12极、900 rpm。约1 Hz温度采样，180 s更新，F=0.05；'
        '铜电阻温度系数0.00393/K（20°C）。源实验600 rpm/70 N·m，有意将'
        '壳体到环境热阻9.1改为6.1 K/W。</p>',
        '<table><thead><tr><th>作者表5方法</th><th>时间 (s)</th>'
        '<th>温度变化 (°C)</th></tr></thead><tbody>'
        f'<tr><td>提出方法</td><td>{r["source_reported_table5_proposed_time_s"]}</td>'
        f'<td>{r["source_reported_table5_proposed_variation_C"]}</td></tr>'
        f'<tr><td>数值法</td><td>{r["source_reported_table5_numerical_time_s"]}</td>'
        f'<td>{r["source_reported_table5_numerical_variation_C"]}</td></tr></tbody></table>',
        '<p>另一个作者报告指标为提出方法/EKF平均温度误差2.3/11.9°C；'
        '不是表5的同一指标，均非本次OEAL实测或重放结果。</p>',
        '<h5>条件化OEAL原生模型 · 灵敏度与目标函数</h5>',
        f'<p>三状态绕组/壳体/控制板模型，三个待考察参数，{r["representative_native_sensitivity_ticks"]:,}'
        ' 个灵敏度步；损耗和温度输入人为构造，独立中心差分仅验证所用离散灵敏度，'
        '不是作者39节点或MATLAB实现。</p>',
        '<table><thead><tr><th>损耗条件</th><th>窗长</th><th>灵敏度最大绝对差</th>'
        '<th>目标梯度相对差</th><th>省略链项最大差</th></tr></thead><tbody>',
    ]
    for c in cases:
        mode = "固定测温输入" if c["power_mode"] == "fixed_measured_temperature" else "温度状态反馈"
        parts.append(
            f'<tr><td>{mode}</td><td>{c["samples"]}</td>'
            f'<td>{c["analytic_sensitivity_max_abs"]:.3e}</td>'
            f'<td>{c["analytic_objective_gradient_relative_error"]:.3e}</td>'
            f'<td>{c["omitted_loss_feedback_chain_max_difference"]:.3e}</td></tr>'
        )
    parts += [
        '</tbody></table>',
        '<p>式33时间加权目标与转置后的逐行加权等价；式34按印刷左乘，'
        '在六个非方形传感器×时间矩阵上均产生维度不匹配。'
        '这是字面维度反例，不推断作者实际程序错误。式38缺少展开点目标时只作变动量；'
        '加入基准值后六组一阶绝对目标误差均下降。'
        '铜损用外部固定测温值时链项为零，改用模型预测温度反馈后不可省略。</p>',
        '<h5>单热阻条件化拟合：目标缩放与有限迭代预算</h5>',
        '<p>人为设真值9.1 K/W、初值6.1 K/W；每180 s扩大数据窗，各最多3次'
        'SciPy SLSQP迭代。不是原作者求解器或运行时间。</p>',
        '<table><thead><tr><th>累计窗长(s)</th><th>原量纲目标拟合R (K/W)</th>'
        '<th>按行归一化拟合R (K/W)</th><th>原量纲/归一化成功</th></tr></thead><tbody>',
    ]
    for a, b in zip(schedules[0]["updates"], schedules[1]["updates"], strict=True):
        flag = ("是" if a["optimizer_success"] else "否") + "/" + (
            "是" if b["optimizer_success"] else "否")
        parts.append(
            f'<tr><td>{a["history_samples"]}</td><td>{a["fitted_R_K_per_W"]:.6f}</td>'
            f'<td>{b["fitted_R_K_per_W"]:.6f}</td><td>{flag}</td></tr>'
        )
    parts += [
        '</tbody></table>',
        '<p>原量纲目标在540 s窗达到9.1；按行归一化后同预算最终仅8.678376，'
        '四窗均未报告优化成功，且未进入0.05 K/W目标容差。'
        '归一化反例仅说明本条件下有限迭代与缩放有关。</p>',
        f'<p>稳态容量灵敏度 {r["representative_capacity_steady_max_K_per_JK"]:.3e}，'
        f'动态 {r["representative_capacity_dynamic_max_K_per_JK"]:.3e}；'
        '稳态容量不可辨识反例。</p>',
        '<p>0行原始测量；不宣称39节点全量复现、原作者SQP/EKF重放、完整论文或硬件验收。</p>',
        '</div>',
    ]
    return "".join(parts)
