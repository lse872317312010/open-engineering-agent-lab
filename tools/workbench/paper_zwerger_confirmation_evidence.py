"""Operator-local aggregate for exact Zwerger conditional body-EKF confirmation."""

import math
from pathlib import Path

from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_source import read_json
from tools.workbench.paper_he_ffrls_confirmation_evidence import _rows
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1016/j.isatra.2024.12.037"
HISTORICAL_ROW = "38c6ae29dfc4e59b8afd07a6581659dd8b5143a24ef48464039f8122c93ff975"
REPORT = "216fe3fabc4e8dc3294c56ba521ff987a43aad7f2a3327322a6ee8cc55618f7c"
LEDGER = "71c21dfc40db593d379637a413ff4e32ebd168c2f57041362fd3cd5f4c885c90"
MODEL = "8d99dfd0d9bf09f9983516935e8bb0044942dbefdfa59ced8c6363d7a769d625"
PDF = "43f2043edd49095e97a75ddccaa68fbdbb6175c2348c3544040a87ce2ed8ebb6"
SEQ = "3126c7564e1df650a979e140201b648e8eeecf4b92bf7911c8820c665aea3190"


def load_zwerger_confirmation_projection(root, ledger_sha, historical_row):
    """Bind historical fixed24 row; no catalog supplement invented."""
    require(ledger_sha == LEDGER, "reviewed Zwerger confirmation ledger required")
    require(
        isinstance(historical_row, dict)
        and historical_row.get("doi") == DOI
        and historical_row.get("in_fixed_24") == 1
        and historical_row.get("group") == "D"
        and document_hash(historical_row) == HISTORICAL_ROW,
        "canonical historical fixed24 Zwerger row differs",
    )
    root = Path(root).absolute()
    require(root.resolve() == root and root.is_dir(), "linked or missing Zwerger confirmation root")
    p = _file(root, "confirmation.json")
    raw = p.read_bytes()
    require(_digest(raw) == REPORT, "reviewed Zwerger report digest differs")
    report = read_json(p)
    require(p.read_bytes() == raw, "Zwerger confirmation report changed")
    require(
        report["schema"] == "oeal.algorithm-confirmation/1"
        and report["profile"] == "zwerger-body-d-full-tuned-conditional-recurrence"
        and report["model_sha256"] == MODEL
        and report["reviewed_pdf_sha256"] == PDF
        and report["input_sequence_sha256"] == report["native_input_identity"] == SEQ
        and report["pdf_identity_checked_by_wrapper"] is True
        and report["source_pdf_reverified_by_this_profile"] is False
        and report["native_acquisition_scope"] == "archived reviewed synthetic model and samples"
        and report["fresh_native_behavioral_revalidation"] is True
        and report["reviewed_synthetic_fixture_sha256"]
        == "9e61863be67d77fb992f3eba885b0355e54566d01329ff154f078713c146ddc2"
        and report["model_confirmation"] == "confirmed_scoped_recurrence"
        and report["closed_loop_admission"] == "blocked_experimental_binding_only"
        and report["scientific_acceptance"] == "not_evaluated",
        "Zwerger confirmation identity/scope differs",
    )
    for path, field in (
        ("src/oeal/zwerger_confirmation.py", "verifier_sha256"),
        ("src/oeal/algorithm_model.py", "compiler_sha256"),
        ("benchmarks/confirm_zwerger_body.py", "publication_wrapper_sha256"),
        ("benchmarks/fixtures/zwerger_body_reviewed.json", "reviewed_synthetic_fixture_sha256"),
        ("benchmarks/cd_zwerger.py", "native_acquisition_code_sha256"),
    ):
        require(
            _digest(_file(ROOT, path).read_bytes()) == report[field],
            "Zwerger confirmation code differs",
        )
    ledger = root / "ledger"
    require(ledger.resolve() == ledger and ledger.is_dir(), "linked Zwerger confirmation ledger")
    item = {k: v for k, v in report.items() if k != "ledger_object_sha256"}
    require(
        report["ledger_object_sha256"] == ledger_sha
        and document_hash({"algorithm_confirmation": item}) == ledger_sha
        and record_ledger_object(ledger, {"algorithm_confirmation": item}, verify_existing=True)
        == ledger_sha,
        "Zwerger confirmation ledger differs",
    )
    model_file = _file(root, "model.json")
    model_raw = model_file.read_bytes()
    require(
        _digest(model_raw) == report["model_file_sha256"], "Zwerger generated model bytes differ"
    )
    model = read_json(model_file)
    require(
        model_file.read_bytes() == model_raw
        and document_hash(model) == MODEL
        and model["source_manifest_sha256"] == report["source_manifest_sha256"],
        "Zwerger generated model identity differs",
    )
    spec = model["specification"]
    run, c, scope = report["existing_replay_receipt"], report["checks"], report["scope"]
    require(
        len(spec["states"]) == 5
        and len(spec["inputs"]) == 4
        and len(spec["equations"]) == c["covered_equations"] == 19
        and c["arbitrary_states"] == 24
        and run["ticks"] == c["sequential_ticks"] == 200
        and spec["period_s"] == run["period_s"] == scope["period_s"] == 0.0001
        and scope["axis"] == "d"
        and scope["source_covariance_output_label_swap_retained"] is True
        and run["generated_model_sha256"] == MODEL
        and run["source_manifest_sha256"] == report["source_manifest_sha256"]
        and run["input_sequence_sha256"] == SEQ
        and run["scientific_acceptance"] == "not_evaluated"
        and scope["author_identification_confirmed"] is False
        and scope["physical_input_epoch_confirmed"] is False,
        "Zwerger confirmation model/run or scope differs",
    )
    trace = _rows(root, "trace.csv", report["trace_sha256"], 200)
    cases = _rows(root, "independent-cases.csv", report["independent-cases_sha256"], 24)
    old = {k: v["initial"] for k, v in spec["states"].items()}
    inputs = []
    min_L = math.inf
    for k, row in enumerate(trace):
        require(row["tick"] == k and row["time_s"] == k * 0.0001, "Zwerger sample clock differs")
        inputs.append({name: row["input." + name] for name in spec["inputs"]})
        for state, eq in spec["updates"].items():
            require(
                row["state_before." + state] == old[state]
                and row["state_after." + state] == row["equation." + eq],
                "Zwerger old/new state mapping differs",
            )
        for port, eq in spec["outputs"].items():
            require(
                row["output." + port] == row["equation." + eq], "Zwerger output identity differs"
            )
        inductances = (
            row["state_before.L"],
            row["output.Lp"],
            row["output.nextL"],
            row["state_after.L"],
        )
        require(
            all(math.isfinite(v) and v > 0 for v in inductances), "nonpositive recorded inductance"
        )
        min_L = min(min_L, *inductances)
        old = {k: row["state_after." + k] for k in old}
        require(
            old["p"] > 0 and old["p"] * old["r"] - old["s"] ** 2 > 0,
            "nonpositive recorded Zwerger covariance",
        )
    require(document_hash({"inputs": inputs}) == SEQ, "Zwerger native input identity differs")
    require(
        c["finite_positive_old_predicted_posterior_L_all_ticks"] is True
        and min_L == c["min_inductance_H"],
        "Zwerger positive inductance witness differs",
    )
    error = max(
        abs(row[e["name"]] - row["reference_" + e["name"]])
        / max(1e-12, abs(row["reference_" + e["name"]]))
        for row in cases
        for e in spec["equations"]
    )
    wrong = max(
        abs(
            row["L"]
            + spec["parameters"]["T"]["value"]
            * row["g"]
            * row["ip"]
            * spec["parameters"]["num"]["value"]
            - row["Lp"]
        )
        for row in cases
    )
    require(
        error == c["arbitrary_relative_max_error"]
        and math.isclose(wrong, c["listing_same_old_state_prior_L_difference_H"], abs_tol=1e-16),
        "Zwerger independent local witness differs",
    )
    native, negative = report["native_acquisition"], report["separate_untuned_guard_failure"]
    require(
        native["status"] == "complete"
        and native["steps"] == 200
        and native["speed_rad_s"] == 150
        and native["tuned"] is True
        and negative["status"] == "estimate_stop"
        and negative["steps"] == 18
        and negative["speed_rad_s"] == 450
        and negative["tuned"] is False
        and negative["last_L_h"][0] >= negative["last_L_h"][1],
        "Zwerger native conditional/guard-failed case identity differs",
    )
    return dict(
        model_sha=MODEL,
        pdf_sha=PDF,
        ledger_sha=ledger_sha,
        checks=c,
        native=native,
        negative=negative,
    )


def render_local_zwerger_confirmation(projection):
    p = projection
    c, n, f = p["checks"], p["native"], p["negative"]
    return (
        '<section class="paper-local-confirmation"><h4>正文 d 轴 EKF 条件递推确认（本地）</h4>'
        "<p>100 µs；19 个非线性中间方程、24 组独立正定协方差状态。"
        "有理数局部参考和 Joseph 协方差更新；锁定的历史合成原生输入 200 拍。"
        "另行完成新原生行为复核，不以平台浮点差异替换精确历史输入。"
        "Fig4 曲线为数字化近似拟合，λ 与过程噪声为合成调参，并非作者原参数。</p>"
        "<table><thead><tr><th>确认或反例</th><th>记录结果</th></tr></thead><tbody>"
        f"<tr><td>独立局部相对最大差值</td><td>{c['arbitrary_relative_max_error']:.4g}</td></tr>"
        f"<tr><td>正文状态电流数值差</td><td>{c['state_current_max_error_A']:.6g} A</td></tr>"
        f"<tr><td>正文状态电感数值差</td><td>{c['state_inductance_max_error_H']:.6g} H</td></tr>"
        f"<tr><td>相对协方差差值</td><td>{c['relative_covariance_max_error']:.4g}</td></tr>"
        f"<tr><td>最小协方差特征值</td><td>{c['min_covariance_eigenvalue']:.4g}</td></tr>"
        "<tr><td>全部 200 拍的最小电感（含终点）</td>"
        f"<td>{c['min_inductance_H'] * 1e3:.6g} mH</td></tr>"
        "<tr><td>同一旧状态下 Listing 用下一拍电流的预测差</td>"
        f"<td>{c['listing_same_old_state_prior_L_difference_H'] * 1e6:.6g} µH</td></tr>"
        f"<tr><td>150 电角 rad/s、调参条件</td><td>{n['steps']} 拍完成</td></tr>"
        f"<tr><td>独立 450 电角 rad/s、未调参条件</td><td>{f['steps']} 拍估计保护停止；"
        f"Ld={f['last_L_h'][0] * 1e3:.6g} mH ≥ Lq={f['last_L_h'][1] * 1e3:.6g} mH</td></tr>"
        "</tbody></table><p>两工况速度、增益与目标计划不同，不能据此断定调参单独治愈失稳。"
        "正文用电流变化率，Listing 用下一拍电流，且协方差输出标签倒置；保留歧义，不裁定作者实现。"
        "未证明真实电机参数辨识、原 HIL、物理采样时序、闭环或硬件验收。</p>"
        f"<details><summary>证据身份</summary><p>模型：{_h(p['model_sha'])}"
        f"<br>论文：{_h(p['pdf_sha'])}<br>账本：{_h(p['ledger_sha'])}</p></details></section>"
    )
