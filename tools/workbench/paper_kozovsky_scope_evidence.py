"""Exact source-only Kaufmann/Kozovsky diagnostic scope; no classifier or replay."""
import json
from pathlib import Path

from benchmarks import kozovsky_validation_scope as b
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = b.DOI.lower()
ROW_SHA = "40aa25a0ba8f137b22a4412fe0fa6f4e81c4064a192fe306217fdb5627136985"
MANIFEST_SHA = "6efb775fb3b6384026fff6f2e0bbd1e1aabe0f1420815c2b95fe055aa3805f3b"
RESULT_SHA = "a3e113fcac6a49b0f76ff6115b44f6cfacb3381d632029da9f14ef7eff337a7a"
CODE_SHA = "9b7207575f556cef4a5b6d5032005ea697ccfe2e0071a304853b6bc31f8e29c2"


def load_kozovsky_scope_projection(result_path, result_sha, pdf, row, manifest):
    require(type(row) is dict and document_hash(row) == ROW_SHA
            and type(manifest) is dict and document_hash(manifest) == MANIFEST_SHA,
            "Kaufmann canonical catalog/manifest differs")
    require(result_sha == RESULT_SHA, "reviewed Kaufmann aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 12503 and _digest(raw) == RESULT_SHA,
            "Kaufmann exact aggregate differs")
    r = json.loads(raw)
    require((json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
            "Kaufmann canonical aggregate differs")
    require(r["doi"] == b.DOI and r["runner_sha256"] == CODE_SHA
            and r["runtime_pins"] == b.PINS and r["paper_sha256"] == b.PDF_SHA
            and all(r[k] is True for k in (
                "source_pdf_binary_available", "source_dataset_api_rate_limited",
                "algorithm2_threshold_uses_measured_normal",
                "algorithm2_ae_validation_uses_measured_normal",
                "algorithm3_uses_simulation_scaler",
                "previous_two_healthy_record_replay_not_repeated"))
            and all(r[k] is False for k in (
                "source_data_available", "table4_partition_manifest_available",
                "class_support_counts_available", "actual_normal_threshold_test_overlap_verified",
                "actual_leakage_occurrence_verified", "figure7_independent_test_verified",
                "classifier_trained", "native_replayed", "independent_hardware",
                "original_numerical_acceptance", "actual_queue_or_parallelism_verified")),
            "Kaufmann reviewed source/scope differs")
    require(_digest(_file(b.ROOT, "benchmarks/kozovsky_validation_scope.py").read_bytes())
            == CODE_SHA, "Kaufmann reviewed runner differs")
    b.verify_source(pdf)
    require(r["table4_cells"] == 96 and len(r["rows"]) == 32
            and len(r["serial_hypotheses"]) == 2, "Kaufmann reviewed inventory differs")
    return r


def render_local_kozovsky_scope(r):
    labels = {
        "exact_turn_including_normal":"精确匝含正常",
        "exact_turn_excluding_normal":"精确匝不含正常",
        "phase_including_normal":"故障相含正常",
        "phase_excluding_normal":"故障相不含正常",
    }
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="kozovsky-validation-scope">',
        "<h4>Kaufmann/Kozovsky · Table4迁移、验证身份及时序边界</h4>",
        "<p>CC BY正式PDF与已审核源表聚合；Zenodo API曾限流，本次无MAT、"
        "无独立轨迹或旧两健康记录结果加载，不重跑原生变换/RMS或分类器。"
        "历史证据保留，不把出版报告指标当作重新验证。</p>",
        "<p>Table4共96显示值，32同模型/同目标/同归一化对比。"
        "不同目标标签不能混为同一准确率；含/不含正常改变候选样本集合，"
        "匝→相可用相同行。实际分母/划分身份未知；原报告cv5及30%测试切分，"
        "但原记录分组、支持样本数、划分ID及随机种子未知。</p>",
        "<table><thead><tr><th>目标</th><th>模型</th><th>缩放</th><th>仿真→仿真</th>"
        "<th>实测→实测</th><th>仿真→实测</th>"
        "<th>仿真/实测相应差值(pp)</th></tr></thead><tbody>",
    ]
    for q in r["rows"]:
        parts.append(
            f"<tr><td>{labels[q['target']]}</td><td>{q['model']}</td>"
            f"<td>{q['normalization']}</td><td>{q['sim_sim']:.3f}</td>"
            f"<td>{q['meas_meas']:.3f}</td><td>{q['sim_meas']:.3f}</td>"
            f"<td>{q['sim_sim_minus_sim_meas_pp']:.1f}/"
            f"{q['meas_meas_minus_sim_meas_pp']:.1f}</td></tr>"
        )
    parts += [
        "</tbody></table><p>仿真→实测精确匝含/不含正常0.333–0.451/0.416–0.505；"
        "故障相含/不含正常0.800–0.854/0.932–0.982。RF仅故障相0.982与含正常"
        "0.834/0.832不属相同目标。Algorithm2用实测正常验证AE并建阈值；"
        "Algorithm3用仿真归一化器。Fig7正常100%原文报告，"
        "阈值校准与测试记录的独立性未知，未证明实际泄漏或无泄漏。</p>",
        "<p>原文10kHz采样/步长100→10ms触发，AE预测18ms，异常再RF4ms；"
        "理想单服务者串行、不重叠、无丢弃假设，非实际硬件排队记录。</p>",
        "<table><thead><tr><th>每次服务(ms)</th><th>容量Hz</th><th>利用率</th>"
        "<th>100请求最后等待(ms)</th><th>最后完成延迟(ms)</th></tr></thead><tbody>",
    ]
    for q in r["serial_hypotheses"]:
        parts.append(
            f"<tr><td>{q['service_ms']}</td><td>{q['service_capacity_Hz']:.2f}</td>"
            f"<td>{q['utilization']:.1f}</td><td>{q['hypothetical_last_wait_ms']}</td>"
            f"<td>{q['hypothetical_last_completion_latency_ms']}</td></tr>"
        )
    parts += [
        "</tbody></table><p>100Hz触发高于该假设串行容量，真实并行/批处理/丢弃/合并策略"
        "和时延分布未知，不宣称实际积压或超时；不含采集窗与额外开销。"
        "原生动态、原论文完整数值、独立硬件未知；不改变历史门槛。</p></section>",
    ]
    return "".join(parts)
