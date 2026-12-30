"""Optional private source-held LuGre confirmation evidence, not original clock."""

import math
from pathlib import Path

from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_source import read_json
from tools.workbench.paper_he_ffrls_confirmation_evidence import _rows
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/9.376053"
ENTRY = "benchmarks/classic_lugre_velocity.py"
ENTRY_SHA = "8af9c3afde080e6c2602cddcdf4514d95a08b1175b2f0bc34f759addefb47242"
REPORT = "c3003b0e98c9ae6430e72ad01e913a764640cd5c456310561e8876f97b81cfd5"
LEDGER = "4bd06df1b7a76cb302b24071b5a93ced6ce2cba78dc3d00d325a98b101cf7d3e"
MODEL = "7c8b6e8ff091184b8fbb6c8c9e264d1ba3d8c4fecc2879d6040479912d274514"
PDF = "f9916aa030348ae2eb2a42b29b05b179f9a89a8eda47881f7ef26136fe5cfc7a"
SEQ = "1cecea97e2cedfea617565941c4a76a71daf242eb70f56679160de892efd308b"


def _coherent(sample):
    v = sample["vn"] * 0.001
    g = (1 + 0.5 * math.exp(-((v / 0.001) ** 2))) / 1e5
    rate = abs(v) / g
    reference = dict(
        drive_rate=v / 1.5e-5,
        lambda_rate=rate,
        vn=v / 0.001,
        gain=-math.expm1(-rate * 0.0001),
        target=math.copysign(g / 1.5e-5, v) if v else 0.0,
    )
    require(
        abs(v) <= 0.5
        and all(
            math.isclose(sample[k], x, rel_tol=2e-13, abs_tol=1e-30) for k, x in reference.items()
        ),
        "LuGre recorded incoherent host feature",
    )


def load_lugre_confirmation_projection(root, ledger_sha, catalog_row):
    require(ledger_sha == LEDGER, "reviewed LuGre confirmation ledger required")
    entry = catalog_row.get("entrypoint") if isinstance(catalog_row, dict) else None
    require(
        isinstance(entry, dict)
        and catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "classic36"
        and catalog_row.get("input_policy") == "operator_local"
        and catalog_row.get("cohort_ref", {}).get("group") == "classic"
        and catalog_row["cohort_ref"].get("id") == "6.1"
        and entry.get("path") == ENTRY
        and entry.get("sha256") == ENTRY_SHA
        and _digest(_file(ROOT, ENTRY).read_bytes()) == ENTRY_SHA,
        "LuGre canonical classic 6.1 catalog entry differs",
    )
    root = Path(root).absolute()
    require(root.resolve() == root and root.is_dir(), "linked/missing LuGre evidence root")
    p = _file(root, "confirmation.json")
    raw = p.read_bytes()
    require(_digest(raw) == REPORT, "reviewed LuGre confirmation report differs")
    report = read_json(p)
    require(p.read_bytes() == raw, "LuGre report changed during read")
    require(
        report["schema"] == "oeal.algorithm-confirmation/1"
        and report["profile"] == "lugre-held-normalized-coherent-features"
        and report["model_sha256"] == MODEL
        and report["reviewed_pdf_sha256"] == PDF
        and report["input_sequence_sha256"] == SEQ
        and report["pdf_identity_checked_by_wrapper"] is True
        and report["source_pdf_reverified_by_this_profile"] is False
        and report["model_confirmation"] == "confirmed_scoped_recurrence"
        and report["closed_loop_admission"] == "blocked_experimental_binding_only"
        and report["scientific_acceptance"] == "not_evaluated",
        "LuGre confirmation scope differs",
    )
    for path, field in (
        ("src/oeal/lugre_confirmation.py", "verifier_sha256"),
        ("src/oeal/algorithm_model.py", "compiler_sha256"),
        ("benchmarks/confirm_lugre.py", "publication_wrapper_sha256"),
        ("benchmarks/classic_paper_components.py", "feature_adapter_code_sha256"),
        (ENTRY, "native_observer_code_sha256"),
    ):
        require(
            _digest(_file(ROOT, path).read_bytes()) == report[field], "LuGre reviewed code differs"
        )
    ledger = root / "ledger"
    require(ledger.resolve() == ledger and ledger.is_dir(), "linked LuGre confirmation ledger")
    item = {k: v for k, v in report.items() if k != "ledger_object_sha256"}
    require(
        report["ledger_object_sha256"] == ledger_sha
        and document_hash({"algorithm_confirmation": item}) == ledger_sha
        and record_ledger_object(ledger, {"algorithm_confirmation": item}, verify_existing=True)
        == ledger_sha,
        "LuGre confirmation ledger differs",
    )
    model_file = _file(root, "model.json")
    model_raw = model_file.read_bytes()
    require(_digest(model_raw) == report["model_file_sha256"], "LuGre model file differs")
    model = read_json(model_file)
    require(
        model_file.read_bytes() == model_raw
        and document_hash(model) == MODEL
        and model["source_manifest_sha256"] == report["source_manifest_sha256"],
        "LuGre model identity differs",
    )
    spec = model["specification"]
    run, c, scope = report["existing_replay_receipt"], report["checks"], report["scope"]
    require(
        len(spec["states"]) == 1
        and len(spec["inputs"]) == 5
        and len(spec["equations"]) == c["covered_equations"] == 3
        and c["arbitrary_states"] == 100
        and run["ticks"] == c["sequential_ticks"] == 240
        and spec["period_s"] == run["period_s"] == scope["period_s"] == 0.0001
        and scope["feature_coherence_checked"] is True
        and scope["force_epoch"] == "old bristle state"
        and run["generated_model_sha256"] == MODEL
        and run["source_manifest_sha256"] == report["source_manifest_sha256"]
        and run["input_sequence_sha256"] == SEQ
        and run["scientific_acceptance"] == "not_evaluated"
        and scope["continuous_velocity_equivalence_confirmed"] is False
        and scope["author_observer_firmware_confirmed"] is False,
        "LuGre model/run scope differs",
    )
    trace = _rows(root, "trace.csv", report["trace_sha256"], 240)
    cases = _rows(root, "independent-cases.csv", report["independent-cases_sha256"], 100)
    inputs = []
    old = 0.0
    zero = 0
    worst_new = 0.0
    tau = spec["parameters"]["tau_damp"]["value"]
    for k, row in enumerate(trace):
        require(row["tick"] == k and row["time_s"] == k * 0.0001, "LuGre sample clock differs")
        sample = {name: row["input." + name] for name in spec["inputs"]}
        _coherent(sample)
        inputs.append(sample)
        require(
            row["state_before.zn"] == old
            and row["state_after.zn"] == row["equation.zn_next"]
            and row["output.force_norm"] == row["equation.force_n"]
            and row["output.slope_norm"] == row["equation.slope"],
            "LuGre state/output mapping differs",
        )
        if sample["vn"] == 0.0:
            zero += 1
            require(row["state_after.zn"] == old, "LuGre zero velocity did not freeze")
        worst_new = max(
            worst_new, abs(1.5 * (row["state_after.zn"] - old) * (1 - tau * sample["lambda_rate"]))
        )
        old = row["state_after.zn"]
    require(
        document_hash({"inputs": inputs}) == SEQ
        and zero == c["zero_velocity_frozen_ticks"] == 24
        and max(abs(r["state_after.zn"]) for r in trace) == c["max_abs_normalized_z"] <= 1.0,
        "LuGre sequence/freeze/invariant identity differs",
    )
    for row in cases:
        sample = {name: row[name] for name in spec["inputs"]}
        _coherent(sample)
        worst_new = max(
            worst_new, abs(1.5 * (row["zn_next"] - row["old_zn"]) * (1 - tau * row["lambda_rate"]))
        )
    for e in spec["equations"]:
        name = e["name"]
        err = max(abs(row[name] - row["reference_" + name]) for row in cases)
        require(
            err == c["arbitrary_max_error_by_signal"][name], "LuGre independent witness differs"
        )
    require(
        math.isclose(worst_new, c["wrong_new_state_force_max_N"], rel_tol=1e-12)
        and c["min_v_to_z_dissipativity_m2"] >= 0
        and c["cumulative_v_to_z_dissipativity_m2"] > 0,
        "LuGre old-state negative / source dissipativity differs",
    )
    native = report["separate_native_clock_comparison"]
    fast, slow = native["fast"], native["slow"]
    require(
        fast["period_s"] == 0.0001
        and slow["period_s"] == 0.01
        and fast["plant_step_s"] == slow["plant_step_s"] == 0.0001
        and fast["native_steps"] == slow["native_steps"] == 30000
        and fast["terminated_scope_exceeded"] is False
        and slow["terminated_scope_exceeded"] is False
        and fast["tracking_rms_m_s"] > 0
        and slow["tracking_rms_m_s"] / fast["tracking_rms_m_s"]
        == native["tracking_rms_ratio"]
        > 10,
        "LuGre separate native clock comparison differs",
    )
    return dict(model_sha=MODEL, pdf_sha=PDF, ledger_sha=ledger_sha, checks=c, native=native)


def render_local_lugre_confirmation(projection):
    p = projection
    c, n = p["checks"], p["native"]
    return (
        '<section class="paper-local-confirmation"><h4>LuGre 恒速保持递推确认（本地）</h4>'
        "<p>Table I、Eq1/3/4；100 µs。100 组独立状态、240 次保持速度递推；"
        "全部 24 个零速度状态冻结。主机输入的五个特征一致性经独立检查，"
        "这是限定适配器验证，不是通用解释器自动保证。</p>"
        "<table><thead><tr><th>确认或反例</th><th>记录结果</th></tr></thead><tbody>"
        f"<tr><td>归一化摩擦力数值差</td><td>{c['sequential_max_error_by_signal']['force_n']:.4g}</td></tr>"
        f"<tr><td>归一化刷毛状态最大值</td><td>{c['max_abs_normalized_z']:.6g}</td></tr>"
        "<tr><td>错误新状态摩擦力（任意状态/反转测试）</td>"
        f"<td>{c['wrong_new_state_force_max_N']:.6g} N</td></tr>"
        "<tr><td>累计 v→z 耗散性供给差</td>"
        f"<td>{c['cumulative_v_to_z_dissipativity_m2']:.4g} m²</td></tr>"
        "<tr><td>独立 100 µs 速度观测仿真跟踪 RMS</td>"
        f"<td>{n['fast']['tracking_rms_m_s']:.6g} m/s</td></tr>"
        "<tr><td>独立 10 ms 速度观测仿真跟踪 RMS</td>"
        f"<td>{n['slow']['tracking_rms_m_s']:.6g} m/s</td></tr>"
        f"<tr><td>慢时钟 / 快时钟</td><td>{n['tracking_rms_ratio']:.6g} 倍</td></tr>"
        "</tbody></table><p>307.98 N 为高速度任意刷毛状态的错误时序对照，非实际测力。"
        "Property 2 仅针对 v→z，不是总摩擦功率耗散性证明。两个独立原生观测工况各 30,000 次积分；"
        "它们不是上述 240 拍输入数据，也不是作者实际采样周期或硬件试验。"
        "连续变化速度、作者观测器固件及总体科学验收仍未确认。</p>"
        f"<details><summary>证据身份</summary><p>模型：{_h(p['model_sha'])}"
        f"<br>论文：{_h(p['pdf_sha'])}<br>账本：{_h(p['ledger_sha'])}</p></details></section>"
    )
