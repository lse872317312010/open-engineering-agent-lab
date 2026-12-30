"""Operator-local verified Han linear ESO component, not TD/full ADRC."""

import math
from fractions import Fraction
from pathlib import Path

from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_source import read_json
from tools.workbench.paper_he_ffrls_confirmation_evidence import _rows
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/TIE.2008.2011621"
HISTORICAL_ROW = "685f561515f685d51f018fa9504f28cd4264629fef41243a40f245fd12eb697d"
REPORT = "1509d35304dca75e199e83811bdd3f58a16afd8cb875579c940cae4abb460404"
LEDGER = "59787434b21e3e062eb77fa3a8f1ef75cabc55f655c96f8189f2dee0f33872e9"
MODEL = "89d2274ff4971f102d3e72f5ae8aca9c1fc563e64b0cacbb71e5a654a3b521a2"
PDF = "998033a7bb6c45cc25f52f9181d655ad678179b810473bfd318934c42c282e51"
SEQ = "5921f6b45850b76ac2c6bdd3dd701bb381c8d08dee93ee4435cbd661de3fcc0b"
H = 0.002


def _scale(name):
    return H if name == "z2_next" else H * H if name in ("z3_next", "disturbance") else 1.0


def _reference(sample, old):
    # Independent dimensional Eq22 calculation, not the profile's scaled-state recurrence.
    error = old["z1"] - sample["y"]
    return dict(
        error=error,
        z1_next=old["z1"] + H * old["z2"] - error,
        z2_next=old["z2"] + H * (old["z3"] + sample["acc"]) - error / (3 * H),
        z3_next=old["z3"] - error / (32 * H * H),
        disturbance=old["z3"],
    )


def _check_certificate(record, a, b, c, stable):
    # Characteristic det(lambda*I-F) in ascending powers:
    # (lambda-1+a)(lambda-1)^2 + b(lambda-1) + c.
    ascending = [a - b + c - 1, 3 - 2 * a + b, a - 3, Fraction(1)]
    require(
        [Fraction(s) for s in record["characteristic"]] == list(reversed(ascending)),
        "Han characteristic identity differs",
    )
    margins = []
    while len(ascending) > 1:
        lead, tail = ascending[-1], ascending[0]
        margin = (lead - tail) * (lead + tail)
        margins.append(margin)
        if margin <= 0:
            break
        ascending = [
            lead * ascending[k] - tail * ascending[-k - 1] for k in range(1, len(ascending))
        ]
    require(
        [Fraction(s) for s in record["schur_margins"]] == margins
        and record["strictly_inside_unit_circle"] is stable
        and (len(margins) == 3 and all(v > 0 for v in margins)) == stable,
        "Han exact Schur witness differs",
    )


def load_han_eso_confirmation_projection(root, ledger_sha, historical_row):
    require(ledger_sha == LEDGER, "reviewed Han confirmation ledger required")
    require(
        isinstance(historical_row, dict)
        and historical_row.get("id") == "2.4"
        and historical_row.get("source_artifact_sha256") == PDF
        and document_hash(historical_row) == HISTORICAL_ROW,
        "canonical Han historical classic 2.4 row differs",
    )
    root = Path(root).absolute()
    require(root.resolve() == root and root.is_dir(), "linked or missing Han confirmation root")
    path = _file(root, "confirmation.json")
    raw = path.read_bytes()
    require(_digest(raw) == REPORT, "reviewed Han report differs")
    report = read_json(path)
    require(path.read_bytes() == raw, "Han report changed during read")
    require(
        report["schema"] == "oeal.algorithm-confirmation/1"
        and report["profile"] == "han-linear-eso-eq22-24-held"
        and report["model_sha256"] == MODEL
        and report["reviewed_pdf_sha256"] == PDF
        and report["input_sequence_sha256"] == SEQ
        and report["pdf_identity_checked_by_wrapper"] is True
        and report["source_pdf_reverified_by_this_profile"] is False
        and report["model_confirmation"] == "confirmed_scoped_recurrence"
        and report["closed_loop_admission"] == "blocked_experimental_binding_only"
        and report["scientific_acceptance"] == "not_evaluated",
        "Han report scope differs",
    )
    for name, field in (
        ("src/oeal/han_eso_confirmation.py", "verifier_sha256"),
        ("src/oeal/algorithm_model.py", "compiler_sha256"),
        ("benchmarks/confirm_han_linear_eso.py", "publication_wrapper_sha256"),
        ("examples/paper/classic_han_eso.md", "source_sha256"),
    ):
        require(_digest(_file(ROOT, name).read_bytes()) == report[field], "Han code/source differs")
    ledger = root / "ledger"
    require(ledger.resolve() == ledger and ledger.is_dir(), "linked Han ledger")
    item = {k: v for k, v in report.items() if k != "ledger_object_sha256"}
    require(
        report["ledger_object_sha256"] == ledger_sha
        and document_hash({"algorithm_confirmation": item}) == ledger_sha
        and record_ledger_object(ledger, {"algorithm_confirmation": item}, verify_existing=True)
        == ledger_sha,
        "Han ledger differs",
    )
    path = _file(root, "model.json")
    raw = path.read_bytes()
    require(_digest(raw) == report["model_file_sha256"], "Han model bytes differ")
    model = read_json(path)
    require(
        path.read_bytes() == raw
        and document_hash(model) == MODEL
        and model["source_manifest_sha256"] == report["source_manifest_sha256"],
        "Han model identity differs",
    )
    spec = model["specification"]
    c, run, scope = report["checks"], report["existing_replay_receipt"], report["scope"]
    require(
        len(spec["inputs"]) == 2
        and len(spec["states"]) == 3
        and len(spec["equations"]) == c["covered_equations"] == 5
        and c["exact_affine"] is True
        and spec["period_s"] == run["period_s"] == scope["period_s"] == H
        and c["sequential_ticks"] == run["ticks"] == 4000
        and c["arbitrary_states"] == 48
        and run["generated_model_sha256"] == MODEL
        and run["source_manifest_sha256"] == report["source_manifest_sha256"]
        and run["input_sequence_sha256"] == SEQ
        and run["scientific_acceptance"] == "not_evaluated"
        and not scope["author_clock_confirmed"]
        and not scope["nonlinear_adrc_confirmed"]
        and not scope["source_td_interpretation_confirmed"],
        "Han model/replay scope differs",
    )
    trace = _rows(root, "trace.csv", report["trace_sha256"], 4000)
    cases = _rows(root, "independent-cases.csv", report["independent-cases_sha256"], 48)
    old = {k: v["initial"] for k, v in spec["states"].items()}
    inputs = []
    for k, row in enumerate(trace):
        require(row["tick"] == k and row["time_s"] == k * H, "Han sample clock differs")
        sample = {name: row["input." + name] for name in spec["inputs"]}
        inputs.append(sample)
        ref = _reference(sample, old)
        require(
            all(row["state_before." + key] == value for key, value in old.items())
            and all(
                abs(row["equation." + name] - value) * _scale(name) < 1e-10
                for name, value in ref.items()
            )
            and row["output.disturbance"] == row["equation.disturbance"] == old["z3"]
            and all(
                row["state_after." + key] == row["equation." + eq]
                for key, eq in spec["updates"].items()
            ),
            "Han old-state trace mapping differs",
        )
        old = {key: row["state_after." + key] for key in spec["states"]}
    require(document_hash({"inputs": inputs}) == SEQ, "Han exact input sequence differs")
    maximum = wrong_epoch = wrong_h = 0.0
    for row in cases:
        sample = {name: row[name] for name in spec["inputs"]}
        old = {name: row[name] for name in spec["states"]}
        ref = _reference(sample, old)
        for name, value in ref.items():
            require(
                abs(row["reference_" + name] - value) * _scale(name) < 1e-10,
                "Han independent reference differs",
            )
            maximum = max(maximum, abs(row[name] - row["reference_" + name]) * _scale(name))
        wrong_epoch = max(wrong_epoch, abs(ref["z3_next"] - old["z3"]))
        wrong_h = max(wrong_h, abs((1 - H) * (old["z1"] - sample["y"])))
    require(
        maximum == c["arbitrary_normalized_max_error"]
        and math.isclose(wrong_epoch, c["wrong_new_state_disturbance_max_per_s2"], rel_tol=1e-12)
        and math.isclose(wrong_h, c["wrong_h_multiplied_position_update_max"], rel_tol=1e-12),
        "Han gain/epoch negatives differ",
    )
    pm = spec["parameters"]
    h, a, b, c0 = (Fraction(str(pm[k]["value"])) for k in ("period_s", "beta1", "beta2", "beta3"))
    _check_certificate(
        c["exact_source_ideal_schur"], Fraction(1), Fraction(1, 3), Fraction(1, 32), True
    )
    _check_certificate(c["exact_stored_gain_schur"], a, h * b, h * h * c0, True)
    _check_certificate(c["wrong_h_multiplied_gains_schur"], h * a, h * h * b, h * h * h * c0, False)
    return dict(model_sha=MODEL, pdf_sha=PDF, ledger_sha=ledger_sha, checks=c)


def render_local_han_eso_confirmation(projection):
    p = projection
    c = p["checks"]
    return (
        '<section class="paper-local-confirmation"><h4>Han 线性离散 ESO 递推确认（本地）</h4>'
        "<p>Eq22/24；合成 2 ms 时钟。5 个仿射方程、48 组任意状态、"
        "4,000 个合成控制器采样；旧状态扰动输出。"
        "归一化自治观测器状态的理想特征多项式为 z³ − 2z² + 4z/3 − 29/96。</p>"
        "<table><thead><tr><th>确认或反例</th><th>记录值</th></tr></thead><tbody>"
        f"<tr><td>任意状态归一化最大误差</td><td>{c['arbitrary_normalized_max_error']:.6g}</td></tr>"
        f"<tr><td>合成顺序归一化误差</td><td>{c['sequential_normalized_max_error']:.6g}</td></tr>"
        "<tr><td>理想数学增益及存储十进制增益的有理 Schur 证书</td>"
        "<td>严格位于单位圆内</td></tr>"
        "<tr><td>离散注入增益错误再乘 h</td><td>第 2 阶严格 Schur 条件失败</td></tr>"
        "<tr><td>错误新状态扰动输出差</td>"
        f"<td>{c['wrong_new_state_disturbance_max_per_s2']:.6g} s⁻²</td></tr>"
        "<tr><td>错误再乘 h 的位置更新差</td>"
        f"<td>{c['wrong_h_multiplied_position_update_max']:.6g}</td></tr>"
        "</tbody></table><p>只证明自治线性观测器递推及其标称稳定性，"
        "不是原作者的时钟、完整非线性 ESO、非线性 ADRC 或物理闭环稳定性。"
        "独立历史非线性 ADRC 仿真及 Eq11 跟踪微分器解释未因此被确认。"
        "无作者实验或硬件验收。</p>"
        f"<details><summary>证据身份</summary><p>模型：{_h(p['model_sha'])}"
        f"<br>论文：{_h(p['pdf_sha'])}<br>账本：{_h(p['ledger_sha'])}</p></details></section>"
    )
