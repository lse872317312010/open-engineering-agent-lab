"""Opt-in read-only projection of the three reviewed local recurrence receipts."""

import csv
import io
import math
from pathlib import Path

from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_source import read_json
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
# Exact reviewed local receipts, not arbitrary uploaded claims. Historical
# catalog rows remain unchanged; no standalone confirmations promote gates.
PROFILES = {
    "zhang": dict(
        doi="10.3390/en13061458",
        entry="benchmarks/frontier_zhang_flywheel.py",
        entry_sha="c8e43ecc89c8c854e68709fa911977aa676bf642bef3913dea0b602701da8096",
        report_sha="3eef6e4d4e39b513731c544fb5fd0424684ea4215d124f60705466653a9bb1d6",
        ledger="c0bfae3646d762d4a0754366a4d02a01ddcab6718919e08f8b81eaf6c5dc8508",
        profile="zhang-flywheel-eq10-fixed-recurrence",
        verifier="src/oeal/zhang_confirmation.py",
        wrapper="benchmarks/confirm_zhang_feedback.py",
        period=0.0002,
        ticks=120,
        cases=29,
        outputs={"u_d": "V", "u_q": "V"},
        mapped={"old_e_d": "e_d", "old_e_q": "e_q", "old_u_d": "u_d", "old_u_q": "u_q"},
        scope="Eq10 反馈；12000 rpm；Lhat=L。整拍延迟和定子静止电压保持只是设定，作者 ESO 未确认。",
        negative="本确认无独立的延迟负对照数值；不能据此确认物理时序。",
    ),
    "lc": dict(
        doi="10.3390/en18112894",
        entry="benchmarks/li_lc_native.py",
        entry_sha="72c536b3114d9fdcf756dee7049d440d8345cc178f63a4c8e2a803741d578f85",
        report_sha="f4f4df7a3425fa951aaa373e81942d9862974e90a85d46b22806553c3857cd5a",
        ledger="eaf63e306be4f31ab5bc8c53b72e822e0ae02aabf8b1cdbd93e827ed29ebf6a9",
        profile="li-lc-zoh-predictive-fixed-recurrence",
        verifier="src/oeal/li_lc_confirmation.py",
        wrapper="benchmarks/confirm_li_lc_predictive.py",
        period=0.0001,
        ticks=120,
        cases=53,
        outputs={"ucd": "V", "ucq": "V"},
        mapped={
            key: "n" + key
            for axis in "dq"
            for key in (*(f"x{axis}{i}" for i in range(4)), *(f"v{axis}{i}" for i in range(3)))
        },
        scope="预测 LC-ADRC；500/1500/1000 Hz；印刷 Eq4 缺失电阻乘积项仍保留；d 由 q 复制。",
        negative="外部传感器、电压时序及保持延迟未确认；本确认无独立的物理时序负对照数值。",
    ),
    "zezula": dict(
        doi="10.1109/tie.2026.3755345",
        entry="benchmarks/frontier_zezula_fault.py",
        entry_sha="839225667d891bba4cd62b186a8265d1dba68b75e25b13644d8369c217969a00",
        report_sha="d9a9aa732d9c8309ab60196386329de52ee9a8159868ca2aff2bc881965f1d1d",
        ledger="9aa4cc3b1b36f123f9ee427bd59ca016c1cb18863308062cbcabee657f5bd404",
        profile="zezula-rotating-isc-fixed-recurrence",
        verifier="src/oeal/zezula_confirmation.py",
        wrapper="benchmarks/confirm_zezula_fault.py",
        period=0.0001,
        ticks=160,
        cases=32,
        outputs={"id": "A", "iq": "A", "if_next": "A"},
        mapped={"f": "n"},
        scope=(
            "相 a；Rsc=0.0161 Ω；σ=0.24，ns=3，np=1。"
            "只确认固定旋转双线性故障电流递推，非完整观测器。"
        ),
        negative="使用新故障电流替换旧故障电流属于明确负对照。",
    ),
}


def _csv(root, name, digest, count):
    raw = _file(root, name + ".csv").read_bytes()
    require(_digest(raw) == digest, "confirmation CSV digest differs")
    reader = csv.reader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
    columns = next(reader, None)
    require(columns and len(columns) == len(set(columns)), "invalid confirmation columns")
    rows = [[float(v) for v in row] for row in reader]
    require(
        len(rows) == count
        and all(len(row) == len(columns) and all(math.isfinite(v) for v in row) for row in rows),
        "confirmation CSV row count or nonfinite sample",
    )
    return [dict(zip(columns, row, strict=True)) for row in rows]


def load_confirmation_projection(root, ledger_sha, profile, catalog_row):
    """Only exact previously reviewed receipt identity; never execute solver or load raw paper."""
    require(profile in PROFILES, "unknown reviewed confirmation profile")
    pin = PROFILES[profile]
    require(ledger_sha == pin["ledger"], "reviewed confirmation ledger required")
    require(type(catalog_row) is dict, "canonical paper row required")
    entry = catalog_row.get("entrypoint")
    require(
        catalog_row.get("doi") == pin["doi"]
        and catalog_row.get("intake_cohort") == "frontier_dec30"
        and catalog_row.get("input_policy") == ("bundled" if profile == "lc" else "operator_local")
        and isinstance(entry, dict)
        and entry.get("path") == pin["entry"]
        and entry.get("sha256") == pin["entry_sha"]
        and _digest(_file(ROOT, pin["entry"]).read_bytes()) == pin["entry_sha"],
        "canonical confirmation paper identity differs",
    )
    root = Path(root).absolute()
    require(root.resolve() == root and root.is_dir(), "linked or invalid confirmation root")
    report_path = _file(root, "confirmation.json")
    raw = report_path.read_bytes()
    require(_digest(raw) == pin["report_sha"], "reviewed confirmation report digest differs")
    report = read_json(report_path)
    require(report_path.read_bytes() == raw, "confirmation report changed")
    require(
        report["schema"] == "oeal.algorithm-confirmation/1"
        and report["profile"] == pin["profile"]
        and report["ledger_object_sha256"] == ledger_sha
        and report["model_confirmation"] == "confirmed_scoped_recurrence"
        and report["pdf_identity_checked_by_wrapper"] is True
        and report["source_pdf_reverified_by_this_profile"] is False
        and report["closed_loop_admission"] == "blocked_experimental_binding_only"
        and report["scientific_acceptance"] == "not_evaluated",
        "confirmation evidence scope differs",
    )
    for path, field in (
        (pin["verifier"], "verifier_sha256"),
        (pin["wrapper"], "publication_wrapper_sha256"),
        ("src/oeal/algorithm_model.py", "compiler_sha256"),
    ):
        require(
            _digest(_file(ROOT, path).read_bytes()) == report[field],
            "confirmation code bytes differ",
        )
    ledger = root / "ledger"
    require(ledger.resolve() == ledger and ledger.is_dir(), "linked confirmation ledger")
    item = {k: v for k, v in report.items() if k != "ledger_object_sha256"}
    require(
        document_hash({"algorithm_confirmation": item}) == ledger_sha
        and record_ledger_object(ledger, {"algorithm_confirmation": item}, verify_existing=True)
        == ledger_sha,
        "confirmation ledger differs",
    )
    receipt = report["existing_replay_receipt"]
    require(
        receipt["schema"] == "oeal.algorithm-run/1"
        and receipt["generated_model_sha256"] == report["model_sha256"]
        and receipt["source_manifest_sha256"] == report["source_manifest_sha256"]
        and receipt["input_sequence_sha256"] == report["input_sequence_sha256"]
        and receipt["period_s"] == report["scope"]["period_s"] == pin["period"]
        and receipt["ticks"] == report["checks"]["sequential_ticks"] == pin["ticks"]
        and receipt["scientific_acceptance"] == "not_evaluated",
        "confirmation model/run identity differs",
    )
    trace = _csv(root, "trace", report["trace_sha256"], pin["ticks"])
    independent = _csv(root, "independent-cases", report["independent-cases_sha256"], pin["cases"])
    require(
        report["checks"]["arbitrary_states"] == pin["cases"],
        "confirmation independent count differs",
    )
    for k, row in enumerate(trace):
        require(
            row["tick"] == k and row["time_s"] == k * pin["period"],
            "confirmation time epoch differs",
        )
        for state, eq in pin["mapped"].items():
            require(
                row["state_after." + state] == row["equation." + eq]
                and (
                    row["state_before." + state]
                    == (trace[k - 1]["state_after." + state] if k else 0)
                ),
                "confirmation simultaneous old/new state differs",
            )
        for output in pin["outputs"]:
            eq = {"id": "d", "iq": "q", "if_next": "n"}.get(output, output)
            require(
                row["output." + output] == row["equation." + eq],
                "confirmation output identity differs",
            )
    inputs = {
        "inputs": [{k[6:]: v for k, v in row.items() if k.startswith("input.")} for row in trace]
    }
    require(
        document_hash(inputs) == receipt["input_sequence_sha256"],
        "confirmation input sequence differs",
    )
    if profile == "zezula":
        model_raw = _file(root, "model.json").read_bytes()
        require(
            _digest(model_raw) == report["model_file_sha256"], "confirmation model bytes differ"
        )
        document = read_json(root / "model.json")
        require(
            _file(root, "model.json").read_bytes() == model_raw
            and document_hash(document) == report["model_sha256"],
            "confirmation model digest differs",
        )
    # Derive an aggregate only from verified samples; no raw CSV or local path in projection.
    outputs = {
        name: dict(
            unit=unit,
            minimum=min(row["output." + name] for row in trace),
            maximum=max(row["output." + name] for row in trace),
        )
        for name, unit in pin["outputs"].items()
    }
    errors = {
        name: max(abs(row[name] - row["reference_" + name]) for row in independent)
        for name in pin["outputs"]
    }
    return dict(
        profile=profile,
        doi=pin["doi"],
        model_sha=report["model_sha256"],
        source_sha=report["reviewed_pdf_sha256"],
        ledger_sha=ledger_sha,
        period=pin["period"],
        ticks=pin["ticks"],
        cases=pin["cases"],
        scope=pin["scope"],
        negative=pin["negative"],
        checks=report["checks"],
        outputs=outputs,
        errors=errors,
    )


def render_local_confirmation(projection):
    p = projection
    sections = [
        '<section class="paper-local-confirmation"><h4>已核验算法递推证据（本地）</h4>',
        f"<p>{_h(p['scope'])}</p>",
        f"<p>{p['period'] * 1e6:g} µs；{p['ticks']} 次控制器递推；{p['cases']} 个独立状态检查。"
        "仅采样算法，不含物理被控对象；闭环、整篇论文与硬件验收未通过本确认。</p>",
        "<table><thead><tr><th>输出</th><th>记录递推样本范围</th><th>独立参考最大差值</th></tr></thead><tbody>",
    ]
    for name, output in p["outputs"].items():
        unit = _h(output["unit"])
        sections.append(
            f"<tr><td>{_h(name)}</td><td>{output['minimum']:.8g} 至 "
            f"{output['maximum']:.8g} {unit}</td>"
            f"<td>{p['errors'][name]:.4g} {unit}</td></tr>"
        )
    sections.append("</tbody></table>")
    checks = p["checks"]
    if p["profile"] == "zezula":
        sections.append(
            f"<p>错误新状态时序最大偏差 {checks['sequential_wrong_epoch_max_A']:.6g} A；"
            f"正确递推最大差值 {checks['sequential_max_error_A']:.4g} A。</p>"
        )
    else:
        error = checks["sequential_max_error_by_unit"]
        sections.append(f"<p>正确递推最大差值 {error['A']:.4g} A / {error['V']:.4g} V。</p>")
    sections.extend(
        [
            f"<p>{_h(p['negative'])}</p>",
            "<p>论文 PDF 字节经独立 wrapper 核对；"
            "公式锚点为审阅过的文本转录，不是自动 PDF 公式证明。</p>",
            f"<details><summary>证据身份</summary><p>模型：{_h(p['model_sha'])}<br>论文：{_h(p['source_sha'])}<br>账本：{_h(p['ledger_sha'])}</p></details></section>",
        ]
    )
    return "".join(sections)
