"""Private historical Huo transport diagnostic, no source reacquisition or replay."""
import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_he_table4_excitation_evidence import table
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.15938/j.emc.2024.09.014"
RESULT_SHA = "a0a18742f8ab07e7be66263bdb6798de785e187b7ed65e1a9add3e7f2e719b24"
CODE_SHA = "0da6b7349c83223f88722a64334fec87f2154b00e11dc68c7ad0e9f1ca832460"
PDF_SHA = "840e691c5528b51bad8f3c7c7fba9cc621bf63cf60fad1a6a0a417584c0234a9"
ROW_SHA = "e5bec9effb7bca95ffc6553a54ed0527837fc4b29f5e37b067336dd2cf2daaa0"
MANIFEST_SHA = "3bc1f0c84b2bbcfb9df44fd8ed7fd580258ddeeb824b12809d3360938badfb69"
HISTORICAL_SHA = "2e10097b9c557285addbf616baa2e52ad04dc541ab70cb4bd26aecf9fa8754f5"


def load_huo_halfslot_projection(path, digest, historical, row, manifest):
    require(
        all(type(v) is dict and v.get("doi") == DOI and document_hash(v) == h
            for v, h in ((historical, HISTORICAL_SHA), (row, ROW_SHA),
                         (manifest, MANIFEST_SHA))),
        "reviewed Huo historical/catalog/manifest differs",
    )
    require(digest == RESULT_SHA, "reviewed Huo half-slot aggregate required")
    p = Path(path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 32132 and _digest(raw) == RESULT_SHA, "Huo aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "Huo aggregate not canonical",
    )
    require(
        r["doi"] == DOI and r["runner_sha256"] == CODE_SHA
        and r["prior_historical_pdf_sha256"] == PDF_SHA
        and r["source_single_sample_double_update"] is True
        and r["source_control_period_us"] == 50 and r["conditional_halfslot_us"] == 25
        and all(r[k] is False for k in (
            "current_source_pdf_bytes_verified", "actual_closed_loop_phase_inferred",
            "actual_issue_epoch_verified", "actual_slot_weights_verified", "native_replayed",
            "original_numerical_acceptance", "independent_hardware",
        )),
        "Huo scope differs",
    )
    require(
        _digest(_file(ROOT, "benchmarks/huo_halfslot_kernel.py").read_bytes()) == CODE_SHA,
        "Huo runner differs",
    )
    for name, pin in r["runtime_pins"].items():
        require(_digest(_file(ROOT, name).read_bytes()) == pin, "Huo historical pin differs")
    return r


def render_local_huo_halfslot(r):
    rows = []
    for v in r["rows"]:
        a, b = v["nonnegative_normalized_phase_interval_deg"]
        rows.append([
            v["frequency_Hz"], v["illustrative_issue_delay_us"], f"[{a:.3f}, {b:.3f}]",
            f"{v['ordinary_hold_phase_deg']:.3f}", f"{v['ideal_advance_phase_deg']:.3f}",
            f"{v['cases']['signed_counterexample']['fundamental_phase_deg']:.3f}",
        ])
    err = max(c["interval_integral_parity"] for v in r["rows"] for c in v["cases"].values())
    return (
        '<section class="local-paper-evidence" data-local-evidence="huo-halfslot">'
        "<h4>Huo · 单采双更半时隙条件传递核</h4>"
        "<p>依据先前已审核的源转录50µs周期、单采双更。原版PDF本次未读取或核验；"
        "25µs等长时隙是假设，采样到首次下发延迟未知，0/25µs仅为示例，不是实际范围。"
        "本次仅验证冻结聚合与代码，不重跑原生仿真，不替代既有DAC、Bode或四门槛。</p>"
        f"<p>历史源PDF <code>{PDF_SHA}</code><br>代码 <code>{CODE_SHA}</code><br>"
        f"聚合 <code>{RESULT_SHA}</code></p>"
        "<p>非负实数时隙权重a+b=2时，基波相位位于两半时隙中心相位之间，"
        "幅值区间由整周期与半周期sinc给出；独立区间积分250项核对，"
        f"最大复数差{err:.3e}。重复相同样本两次等同普通50µs零阶保持，"
        "不能仅凭两次更新推断改善。</p>"
        + table(["频率 Hz", "示例下发延迟 µs", "非负相位区间 °", "普通保持 °",
                 "理想第二时隙超前 °", "带符号反例 °"], rows)
        + "<p>理想复数第二权重exp(jωH)校正半时隙相位，并抵消±1采样镜像；"
        "这是合成理想超前，不是作者算法或实际电流频谱。a=3,b=−1仍为单位直流平均，"
        "却超出非负相位区间，故不能泛化相位界。实际PWM边沿、权重、采样到首次下发、"
        "R/L/PI及闭环频响仍未知；1250/1370Hz标签不是本次闭环带宽。"
        "原论文数值与独立硬件未验收。</p></section>"
    )
