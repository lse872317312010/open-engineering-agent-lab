"""Opt-in aggregate projection of exact reviewed He fixed24 FFRLS confirmation."""

import csv
import io
import math
from pathlib import Path

from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_source import read_json
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/s26031072"
ENTRY = "benchmarks/he_source_activation.py"
ENTRY_SHA = "1fd88bfa53b35506fcec950729db1444403a575e4dcb31ea496655047df01aad"
REPORT_SHA = "0ab1038564d2660ae653c70113a8b691b1064e6d26fb2dfcf6570930b1a03c03"
LEDGER = "9521ce981033633123a71a5ac4dab723c25269b08f5894d52751f3a4594bda01"
MODEL = "ee97a6aa437f6e08440f8e1ae03e4d40a1718d07565aba741e0ee78b9c7c850b"
PDF = "f0116f04b08066bb0f9ff0f844ec847cb3f33cb7b68a8c79c46ee2d2f843591e"
SEQ = "56d39a619fec8a4ff320fe7c2108c00f189f69907027a318f9c1643cae58b791"


def _rows(root, name, digest, count):
    raw = _file(root, name).read_bytes()
    require(_digest(raw) == digest, "He confirmation CSV identity differs")
    reader = csv.reader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
    columns = next(reader, None)
    require(columns and len(columns) == len(set(columns)), "He duplicate CSV columns")
    rows = [[float(v) for v in row] for row in reader]
    require(
        len(rows) == count
        and all(len(row) == len(columns) and all(math.isfinite(v) for v in row) for row in rows),
        "He confirmation finite row count differs",
    )
    return [dict(zip(columns, row, strict=True)) for row in rows]


def load_he_ffrls_confirmation_projection(root, ledger_sha, catalog_row):
    """Verify the exact prior model/run/report/ledger without recomputing plant or reading PDF."""
    require(ledger_sha == LEDGER, "reviewed He confirmation ledger required")
    entry = catalog_row.get("entrypoint") if isinstance(catalog_row, dict) else None
    require(
        isinstance(entry, dict)
        and catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "fixed24"
        and catalog_row.get("input_policy") == "operator_local"
        and catalog_row.get("cohort_ref", {}).get("group") == "fixed24"
        and catalog_row["cohort_ref"].get("id") == DOI
        and entry.get("path") == ENTRY
        and entry.get("sha256") == ENTRY_SHA
        and _digest(_file(ROOT, ENTRY).read_bytes()) == ENTRY_SHA,
        "He canonical fixed24 activation entry differs",
    )
    root = Path(root).absolute()
    require(root.resolve() == root and root.is_dir(), "linked or missing He evidence root")
    p = _file(root, "confirmation.json")
    raw = p.read_bytes()
    require(_digest(raw) == REPORT_SHA, "reviewed He confirmation report identity differs")
    report = read_json(p)
    require(p.read_bytes() == raw, "He confirmation report changed")
    require(
        report["schema"] == "oeal.algorithm-confirmation/1"
        and report["profile"] == "he-ffrls-four-rows-fixed-recurrence"
        and report["model_sha256"] == MODEL
        and report["reviewed_pdf_sha256"] == PDF
        and report["native_input_identity"] == report["input_sequence_sha256"] == SEQ
        and report["pdf_identity_checked_by_wrapper"] is True
        and report["source_pdf_reverified_by_this_profile"] is False
        and report["model_confirmation"] == "confirmed_scoped_recurrence"
        and report["closed_loop_admission"] == "blocked_experimental_binding_only"
        and report["scientific_acceptance"] == "not_evaluated",
        "He confirmation provenance/scope differs",
    )
    for path, field in (
        ("src/oeal/he_ffrls_confirmation.py", "verifier_sha256"),
        ("src/oeal/algorithm_model.py", "compiler_sha256"),
        ("benchmarks/confirm_he_ffrls.py", "publication_wrapper_sha256"),
        ("benchmarks/he_ffrls.py", "native_acquisition_code_sha256"),
    ):
        require(
            _digest(_file(ROOT, path).read_bytes()) == report[field],
            "He reviewed confirmation code differs",
        )
    ledger = root / "ledger"
    require(ledger.resolve() == ledger and ledger.is_dir(), "linked or missing He ledger")
    item = {k: v for k, v in report.items() if k != "ledger_object_sha256"}
    require(
        report["ledger_object_sha256"] == ledger_sha
        and document_hash({"algorithm_confirmation": item}) == ledger_sha
        and record_ledger_object(ledger, {"algorithm_confirmation": item}, verify_existing=True)
        == ledger_sha,
        "He confirmation ledger differs",
    )
    model_file = _file(root, "model.json")
    model_raw = model_file.read_bytes()
    require(_digest(model_raw) == report["model_file_sha256"], "He model file identity differs")
    model = read_json(model_file)
    require(
        model_file.read_bytes() == model_raw
        and document_hash(model) == MODEL
        and model["source_manifest_sha256"] == report["source_manifest_sha256"],
        "He model identity differs",
    )
    spec = model["specification"]
    run, checks = report["existing_replay_receipt"], report["checks"]
    require(
        len(spec["equations"]) == checks["covered_equations"] == 80
        and len(spec["states"]) == 9
        and len(spec["inputs"]) == 20
        and spec["period_s"] == run["period_s"] == report["scope"]["period_s"] == 0.00025
        and run["ticks"] == checks["sequential_ticks"] == 96
        and run["generated_model_sha256"] == MODEL
        and run["source_manifest_sha256"] == report["source_manifest_sha256"]
        and run["input_sequence_sha256"] == SEQ
        and checks["arbitrary_states"] == 20
        and run["scientific_acceptance"] == "not_evaluated"
        and report["scope"]["physical_regression_confirmed"] is False
        and report["scope"]["parameter_identification_confirmed"] is False
        and report["scope"]["gate_firmware_confirmed"] is False,
        "He confirmation model/clock/receipt scope differs",
    )
    trace = _rows(root, "trace.csv", report["trace_sha256"], 96)
    cases = _rows(root, "independent-cases.csv", report["independent-cases_sha256"], 20)
    initial = {k: v["initial"] for k, v in spec["states"].items()}
    old = initial
    inputs = []
    accepted = 0
    for k, row in enumerate(trace):
        require(row["tick"] == k and row["time_s"] == k * 0.00025, "He sample epoch differs")
        sample = {name: row["input." + name] for name in spec["inputs"]}
        inputs.append(sample)
        lam = [sample[f"r{j}lam"] for j in range(4)]
        if lam == [0.995, 1.0, 1.0, 1.0]:
            accepted += 1
        else:
            require(
                lam == [1.0] * 4
                and all(v == 0 for n, v in sample.items() if not n.endswith("lam")),
                "He frozen sample schedule differs",
            )
            require(
                all(row["state_after." + s] == old[s] for s in initial), "He skipped state changed"
            )
        for state, eq in spec["updates"].items():
            require(
                row["state_before." + state] == old[state]
                and row["state_after." + state] == row["equation." + eq],
                "He sequential state identity differs",
            )
        for name, eq in spec["outputs"].items():
            require(row["output." + name] == row["equation." + eq], "He output identity differs")
        old = {state: row["state_after." + state] for state in initial}
    require(
        accepted == checks["accepted_ticks"] == 84
        and checks["skipped_ticks"] == 12
        and document_hash({"inputs": inputs}) == SEQ,
        "He native input sequence differs",
    )
    names = [e["name"] for e in spec["equations"]]
    max_rel = max(
        abs(row[name] - row["reference_" + name]) / max(1.0, abs(row["reference_" + name]))
        for row in cases
        for name in names
    )
    require(
        max_rel == checks["arbitrary_max_scaled_error"], "He all-term independent error differs"
    )
    native = report["native_acquisition"]
    require(
        native["periods"] == 96
        and native["rpm"] == 500
        and native["method"] == "independent regression"
        and native["drive"] == "synthesized_voltage",
        "He native acquisition metadata differs",
    )
    return dict(
        doi=DOI,
        model_sha=MODEL,
        pdf_sha=PDF,
        ledger_sha=ledger_sha,
        checks=checks,
        rpm=native["rpm"],
        native_error_A=native["native_max_error_a"],
        wrong_midpoint_A=native["wrong_full_midpoint_hold_max_a"],
    )


def render_local_he_ffrls_confirmation(projection):
    p = projection
    c = p["checks"]
    return (
        '<section class="paper-local-confirmation"><h4>FFRLS 四行递推确认（本地）</h4>'
        "<p>论文 Eq9：80 个中间方程；20 组独立正定协方差状态。"
        "使用精确有理数信息矩阵逆作为独立参考，不是通用形式证明。</p>"
        f"<p>{p['rpm']} rpm、250 µs；96 个 OEAL 原生采样周期 × 4 标量行（384 行），"
        "84 次有效更新、12 次冻结。电压由仿真构造，参数未反馈至控制器。</p>"
        "<table><thead><tr><th>确认或反例</th><th>记录结果</th></tr></thead><tbody>"
        f"<tr><td>80 项最大尺度化差值</td><td>{c['arbitrary_max_scaled_error']:.4g}</td></tr>"
        f"<tr><td>归一化状态差值</td><td>{c['normalized_state_max_error']:.4g}</td></tr>"
        f"<tr><td>相对协方差差值</td><td>{c['relative_covariance_max_error']:.4g}</td></tr>"
        f"<tr><td>归一化协方差最小特征值</td><td>{c['normalized_covariance_min_eigenvalue']:.6g}</td></tr>"
        f"<tr><td>错误先验增益（归一化）</td><td>{c['arbitrary_wrong_prior_gain_normalized_max']:.6g}</td></tr>"
        f"<tr><td>错误冻结期遗忘（协方差）</td><td>{c['wrong_skip_covariance_max']:.6g}</td></tr>"
        f"<tr><td>错误逐行遗忘（协方差范数）</td><td>{c['wrong_per_row_forgetting_covariance_norm']:.6g}</td></tr>"
        f"<tr><td>错误跨中点整拍保持</td><td>{p['wrong_midpoint_A']:.6g} A</td></tr>"
        "</tbody></table><p>四行顺序、遗忘周期、先验和门控均为测试条件。"
        "作者原始回归、物理采样时序、固件、辨识精度、闭环及硬件未通过本确认。"
        "与原有论文图像激活诊断保持独立，不提升其验收等级。</p>"
        f"<details><summary>证据身份</summary><p>模型：{_h(p['model_sha'])}"
        f"<br>论文：{_h(p['pdf_sha'])}<br>账本：{_h(p['ledger_sha'])}</p></details></section>"
    )
