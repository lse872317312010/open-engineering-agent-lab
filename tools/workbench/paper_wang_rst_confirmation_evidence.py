"""Optional private aggregate for reviewed Wang nominal RST confirmation."""

import math
from pathlib import Path

from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_source import read_json
from tools.workbench.paper_he_ffrls_confirmation_evidence import _rows
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1631/fitee.1601390"
ENTRY = "benchmarks/wang_rst_fig15.py"
ENTRY_SHA = "c5ae99003f01cd5b93e1dfd552dec3329cce9e2a21b03ace8c9b924ab8ab52a5"
REPORT = "6af87de89847848d3bc09ca40fdd82759a992740f680a86dd2c181a8fbe1573c"
LEDGER = "9502eb954f9b44c15b78c2f346a884da09a2b28ae7d55b75e5a84213252a42d8"
MODEL = "faefd6f4bfcc8b0b17ad1ea590377190148d7c4ff4f5e7ca7c4c696de4debad9"
PDF = "97f9ca78d5d95c9e1ee64526e54309ff38692aee67ffd62f8e47462ac304e41d"
SEQ = "5477509adbce66842d40167530477c51cd9929f0e29e4a4f69a58caee557c808"


def load_wang_rst_confirmation_projection(root, ledger_sha, catalog_row):
    require(ledger_sha == LEDGER, "reviewed Wang confirmation ledger required")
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
        "Wang canonical fixed24 Fig15 entry differs",
    )
    root = Path(root).absolute()
    require(root.resolve() == root and root.is_dir(), "linked or missing Wang confirmation root")
    p = _file(root, "confirmation.json")
    raw = p.read_bytes()
    require(_digest(raw) == REPORT, "reviewed Wang report digest differs")
    report = read_json(p)
    require(p.read_bytes() == raw, "Wang confirmation report changed")
    require(
        report["schema"] == "oeal.algorithm-confirmation/1"
        and report["profile"] == "wang-rst-fixed-200hz-design2-recurrence"
        and report["model_sha256"] == MODEL
        and report["reviewed_pdf_sha256"] == PDF
        and report["input_sequence_sha256"] == report["native_input_identity"] == SEQ
        and report["pdf_identity_checked_by_wrapper"] is True
        and report["source_pdf_reverified_by_this_profile"] is False
        and report["model_confirmation"] == "confirmed_scoped_recurrence"
        and report["closed_loop_admission"] == "blocked_experimental_binding_only"
        and report["scientific_acceptance"] == "not_evaluated",
        "Wang confirmation scope or identity differs",
    )
    for path, field in (
        ("src/oeal/wang_rst_confirmation.py", "verifier_sha256"),
        ("src/oeal/algorithm_model.py", "compiler_sha256"),
        ("benchmarks/confirm_wang_rst.py", "publication_wrapper_sha256"),
        ("benchmarks/wang_rst_binding.py", "native_acquisition_code_sha256"),
    ):
        require(
            _digest(_file(ROOT, path).read_bytes()) == report[field],
            "Wang confirmation code differs",
        )
    ledger = root / "ledger"
    require(ledger.resolve() == ledger and ledger.is_dir(), "linked Wang confirmation ledger")
    item = {k: v for k, v in report.items() if k != "ledger_object_sha256"}
    require(
        report["ledger_object_sha256"] == ledger_sha
        and document_hash({"algorithm_confirmation": item}) == ledger_sha
        and record_ledger_object(ledger, {"algorithm_confirmation": item}, verify_existing=True)
        == ledger_sha,
        "Wang confirmation ledger differs",
    )
    model_file = _file(root, "model.json")
    model_raw = model_file.read_bytes()
    require(_digest(model_raw) == report["model_file_sha256"], "Wang generated model bytes differ")
    model = read_json(model_file)
    require(
        model_file.read_bytes() == model_raw
        and document_hash(model) == MODEL
        and model["source_manifest_sha256"] == report["source_manifest_sha256"],
        "Wang generated model identity differs",
    )
    spec = model["specification"]
    run, checks, scope = report["existing_replay_receipt"], report["checks"], report["scope"]
    require(
        len(spec["states"]) == 10
        and len(spec["inputs"]) == 4
        and len(spec["equations"]) == checks["covered_equations"] == 12
        and checks["coordinates"] == 14
        and checks["arbitrary_states"] == 41
        and run["ticks"] == checks["sequential_ticks"] == 300
        and spec["period_s"] == run["period_s"] == scope["period_s"] == 0.0001
        and scope["electrical_hz"] == 200
        and scope["design"] == 2
        and run["generated_model_sha256"] == MODEL
        and run["source_manifest_sha256"] == report["source_manifest_sha256"]
        and run["input_sequence_sha256"] == SEQ
        and run["scientific_acceptance"] == "not_evaluated"
        and scope["disturbance_rejection_confirmed"] is False
        and scope["author_antiwindup_confirmed"] is False
        and scope["physical_voltage_epoch_confirmed"] is False,
        "Wang confirmation model/run or scope differs",
    )
    trace = _rows(root, "trace.csv", report["trace_sha256"], 300)
    cases = _rows(root, "independent-cases.csv", report["independent-cases_sha256"], 41)
    old = {k: v["initial"] for k, v in spec["states"].items()}
    inputs = []
    wrong_history = 0.0
    for k, row in enumerate(trace):
        require(row["tick"] == k and row["time_s"] == k * 0.0001, "Wang sample epoch differs")
        inputs.append({name: row["input." + name] for name in spec["inputs"]})
        for state, eq in spec["updates"].items():
            require(
                row["state_before." + state] == old[state]
                and row["state_after." + state] == row["equation." + eq],
                "Wang old/new state mapping differs",
            )
        for port, eq in spec["outputs"].items():
            require(row["output." + port] == row["equation." + eq], "Wang output identity differs")
        wrong_history = max(
            wrong_history,
            *(abs(row["state_after.u3" + axis] - row["output.cmd" + axis]) for axis in "dq"),
        )
        old = {k: row["state_after." + k] for k in old}
    require(document_hash({"inputs": inputs}) == SEQ, "Wang native input identity differs")
    error = max(
        abs(row[e["name"]] - row["reference_" + e["name"]])
        for row in cases
        for e in spec["equations"]
    )
    require(
        error == checks["arbitrary_max_error"]
        and math.isclose(wrong_history, checks["wrong_cascade_state_voltage_max_V"], rel_tol=1e-10),
        "Wang independent reference or wrong-history witness differs",
    )
    native = report["native_acquisition"]
    low = report["low_bus_negative"]
    m = native["metrics"]
    require(
        native["bus_v"] == 400
        and low["bus_v"] == 48
        and low["status"] == "blocked_equilibrium_voltage"
        and low["rows"] == 0
        and low["limit_v"] < low["required_equilibrium_v"]
        and math.isclose(
            m["voltage_margin_v"], 400 / math.sqrt(3) - m["max_command_v"], rel_tol=1e-12
        )
        and m["voltage_margin_v"] > 0
        and m["ocr_negative_error_a"] > 1
        and checks["disturbance_numerator_at_cancelled_root_abs"] > 0,
        "Wang headroom or negative comparison differs",
    )
    return dict(
        model_sha=MODEL, pdf_sha=PDF, ledger_sha=ledger_sha, checks=checks, metrics=m, low_bus=low
    )


def render_local_wang_rst_confirmation(projection):
    p = projection
    c, m, low = p["checks"], p["metrics"], p["low_bus"]
    return (
        '<section class="paper-local-confirmation"><h4>2DOF RST 标称递推确认（本地）</h4>'
        "<p>200 Hz 电角频率、设计 2、100 µs；12 个方程、14 个坐标。"
        "41 组独立状态，300 次原生仿真采样输入。独立求解 Bézout 系数；"
        "参考通道的消去因子仍存在于扰动通道分母，不能据此宣布扰动抑制通过。</p>"
        "<table><thead><tr><th>确认或负对照</th><th>记录结果</th></tr></thead><tbody>"
        f"<tr><td>贝祖系数方程残差</td><td>{c['bezout_max_error']:.4g}</td></tr>"
        f"<tr><td>独立递推最大 SI 数值差</td><td>{c['sequential_max_error']:.4g}</td></tr>"
        f"<tr><td>扰动分子在消去根处非零</td><td>{c['disturbance_numerator_at_cancelled_root_abs']:.6g}</td></tr>"
        "<tr><td>错误级联更新电压历史</td>"
        f"<td>{c['wrong_cascade_state_voltage_max_V']:.6g} V</td></tr>"
        "<tr><td>此前提取遗漏分母因子（负对照）</td>"
        f"<td>{m['ocr_negative_error_a']:.6g} A</td></tr>"
        f"<tr><td>400 V 仿真母线余量</td><td>{m['voltage_margin_v']:.6g} V</td></tr>"
        f"<tr><td>48 V 预检拒绝，零次执行</td><td>需要 {low['required_equilibrium_v']:.6g} V；"
        f"可用 {low['limit_v']:.6g} V</td></tr></tbody></table>"
        "<p>母线均为测试工况，并非作者实际母线；不含作者抗饱和、扰动抑制、物理电压时序或硬件验收。"
        "与已有 Fig14/15 源图像/参数失配验证相互独立，不提升其验收等级。</p>"
        f"<details><summary>证据身份</summary><p>模型：{_h(p['model_sha'])}"
        f"<br>论文：{_h(p['pdf_sha'])}<br>账本：{_h(p['ledger_sha'])}</p></details></section>"
    )
