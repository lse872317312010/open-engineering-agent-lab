"""Verified local Briz recurrence confirmation; separate from sensitivity evidence."""

import cmath
import csv
import io
import math
from pathlib import Path

from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_source import read_json
from tools.workbench.paper_he_ffrls_confirmation_evidence import _rows
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/28.845057"
HISTORICAL_ROW = "0024df6aa225d9094e46448fb21581e3289d0fefa82c7ad3796bcb0915a0154e"
REPORT = "ec5ff36dda1221599c609c1702793f068127002f7cf6af18d4d0883bd90f3591"
LEDGER = "2c03b10168e23b6442e9990742f4170912105de7e03a8359d3b33422fdc7ffe4"
MODEL = "fa6061171c62e68b13ac2ba99db24a16657009129dffd45d94fba503c15d64dc"
PDF = "4a9eceec77308795d1db86506f5a90f2777018a0abeff42d375c64e1dd56aa10"
SEQ = "a25711f2b68c8823ac1eb49f588770b22945ab08a1e83870e842262b0fde1734"
PERIOD = 0.0001
R, L, BW = 1.1, 0.0037, math.tau * 200


def _reference(sample, old):
    e = complex(sample["ed"], sample["eq"])
    z = complex(old["zd"], old["zq"])
    cmd = z + BW * L * e
    state = z + PERIOD * BW * complex(R, L * sample["omega"]) * e
    return dict(vd=cmd.real, vq=cmd.imag, zd_next=state.real, zq_next=state.imag)


def _native_checks(root, digest, report):
    raw = _file(root, "native-checks.csv").read_bytes()
    require(_digest(raw) == digest, "Briz native checks digest differs")
    reader = csv.reader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
    require(
        next(reader, None)
        == ["tick", "time_s", "command_error_V", "state_error_V", "rl_hold_error_A"],
        "Briz native columns differ",
    )
    rows = list(reader)
    require(len(rows) == report["recorded_samples"] == 1001, "Briz sample count differs")
    maxima = [0.0, 0.0, 0.0]
    for k, row in enumerate(rows):
        require(len(row) == 5, "Briz row length differs")
        require(float(row[0]) == k and float(row[1]) == k * PERIOD, "Briz archive clock differs")
        if k == 1000:
            require(row[3:] == ["", ""], "Briz terminal sample has no physical interval")
            vals = [float(row[2])]
        else:
            vals = [float(v) for v in row[2:]]
        require(all(math.isfinite(v) and v >= 0 for v in vals), "Briz invalid native error")
        for i, value in enumerate(vals):
            maxima[i] = max(maxima[i], value)
    require(
        maxima
        == [
            report["generated_command_max_error_V"],
            report["generated_state_max_error_V"],
            report["independent_rl_hold_max_error_A"],
        ]
        and maxima[0] <= 1e-10
        and maxima[1] <= 1e-10
        and maxima[2] <= 1e-7,
        "Briz native replay maximum differs",
    )


def load_briz_confirmation_projection(root, ledger_sha, historical_row):
    """Bind canonical historical row; never use the separate sensitivity supplement."""
    require(ledger_sha == LEDGER, "reviewed Briz confirmation ledger required")
    require(
        isinstance(historical_row, dict)
        and historical_row.get("id") == "5.1"
        and historical_row.get("source_artifact_sha256") == PDF
        and document_hash(historical_row) == HISTORICAL_ROW,
        "canonical classic 5.1 Briz row differs",
    )
    root = Path(root).absolute()
    require(root.resolve() == root and root.is_dir(), "linked or missing Briz evidence root")
    path = _file(root, "confirmation.json")
    raw = path.read_bytes()
    require(_digest(raw) == REPORT, "reviewed Briz report differs")
    report = read_json(path)
    require(path.read_bytes() == raw, "Briz report changed during read")
    require(
        report["schema"] == "oeal.algorithm-confirmation/1"
        and report["profile"] == "briz-complex-vector-pi-held-projection"
        and report["model_sha256"] == MODEL
        and report["reviewed_pdf_sha256"] == PDF
        and report["input_sequence_sha256"] == SEQ
        and report["pdf_identity_checked_by_wrapper"] is True
        and report["source_pdf_reverified_by_this_profile"] is False
        and report["model_confirmation"] == "confirmed_scoped_recurrence"
        and report["closed_loop_admission"] == "blocked_experimental_binding_only"
        and report["scientific_acceptance"] == "not_evaluated",
        "Briz scope differs",
    )
    for name, field in (
        ("src/oeal/briz_confirmation.py", "verifier_sha256"),
        ("src/oeal/algorithm_model.py", "compiler_sha256"),
        ("benchmarks/confirm_briz.py", "publication_wrapper_sha256"),
        ("examples/paper/classic_briz.md", "source_sha256"),
    ):
        require(
            _digest(_file(ROOT, name).read_bytes()) == report[field], "Briz code/source differs"
        )
    ledger = root / "ledger"
    require(ledger.resolve() == ledger and ledger.is_dir(), "linked Briz ledger")
    item = {k: v for k, v in report.items() if k != "ledger_object_sha256"}
    require(
        report["ledger_object_sha256"] == ledger_sha
        and document_hash({"algorithm_confirmation": item}) == ledger_sha
        and record_ledger_object(ledger, {"algorithm_confirmation": item}, verify_existing=True)
        == ledger_sha,
        "Briz ledger differs",
    )
    model_path = _file(root, "model.json")
    raw = model_path.read_bytes()
    require(_digest(raw) == report["model_file_sha256"], "Briz model bytes differ")
    model = read_json(model_path)
    require(
        model_path.read_bytes() == raw
        and document_hash(model) == MODEL
        and model["source_manifest_sha256"] == report["source_manifest_sha256"],
        "Briz model identity differs",
    )
    spec = model["specification"]
    c, run, scope = report["checks"], report["existing_replay_receipt"], report["scope"]
    require(
        len(spec["inputs"]) == 3
        and len(spec["states"]) == 2
        and len(spec["equations"]) == c["covered_equations"] == 4
        and c["exact_bilinear"] is True
        and spec["period_s"] == run["period_s"] == scope["period_s"] == PERIOD
        and c["sequential_ticks"] == run["ticks"] == 240
        and c["arbitrary_states"] == 40
        and run["generated_model_sha256"] == MODEL
        and run["source_manifest_sha256"] == report["source_manifest_sha256"]
        and run["input_sequence_sha256"] == SEQ
        and run["scientific_acceptance"] == "not_evaluated"
        and scope["digital_zero_pole_cancellation_confirmed"] is False
        and scope["author_clock_confirmed"] is False,
        "Briz model/replay receipt differs",
    )
    trace = _rows(root, "trace.csv", report["trace_sha256"], 240)
    cases = _rows(root, "independent-cases.csv", report["independent-cases_sha256"], 40)
    old = {k: v["initial"] for k, v in spec["states"].items()}
    inputs = []
    for i, row in enumerate(trace):
        require(row["tick"] == i and row["time_s"] == i * PERIOD, "Briz sample clock differs")
        sample = {name: row["input." + name] for name in spec["inputs"]}
        inputs.append(sample)
        ref = _reference(sample, old)
        require(
            all(row["state_before." + k] == v for k, v in old.items())
            and all(abs(row["equation." + n] - v) < 1e-10 for n, v in ref.items())
            and all(row["output." + k] == row["equation." + e] for k, e in spec["outputs"].items())
            and all(
                row["state_after." + k] == row["equation." + e] for k, e in spec["updates"].items()
            ),
            "Briz trace mapping or independent reference differs",
        )
        old = {k: row["state_after." + k] for k in spec["states"]}
    require(document_hash({"inputs": inputs}) == SEQ, "Briz input identity differs")
    max_error = wrong_sign = wrong_epoch = 0.0
    for row in cases:
        sample = {key: row[key] for key in spec["inputs"]}
        old = {key: row[key] for key in spec["states"]}
        ref = _reference(sample, old)
        wrong = _reference(sample | {"omega": -sample["omega"]}, old)
        for key, value in ref.items():
            require(abs(row["reference_" + key] - value) < 1e-10, "Briz independent case differs")
            max_error = max(max_error, abs(row[key] - row["reference_" + key]))
        for key in old:
            wrong_sign = max(wrong_sign, abs(wrong[key + "_next"] - ref[key + "_next"]))
            wrong_epoch = max(wrong_epoch, abs(ref[key + "_next"] - old[key]))
    require(
        max_error == c["arbitrary_max_error_V"]
        and math.isclose(wrong_sign, c["wrong_rotation_sign_integral_max_V"], rel_tol=1e-12)
        and math.isclose(wrong_epoch, c["wrong_new_state_output_max_V"], rel_tol=1e-12),
        "Briz negative witness differs",
    )
    roots = c["continuous_vs_discrete_roots"]
    require(len(roots) == 4, "Briz root witness count differs")
    for row, omega in zip(
        roots, (0.0, math.tau * 50, math.tau * 200, -math.tau * 200), strict=True
    ):
        pole = -R / L - 1j * omega
        require(
            row["omega_rad_s"] == omega
            and row["continuous_difference"] < 1e-12
            and math.isclose(
                row["sampled_zero_pole_difference"],
                abs(cmath.exp(pole * PERIOD) - (1 + pole * PERIOD)),
                rel_tol=1e-12,
            ),
            "Briz continuous/discrete root witness differs",
        )
    n = report["native_archived_replay"]
    require(
        n["case"] == "fig12b_dq_0.0001_False"
        and n["clock_s"] == PERIOD
        and n["hold_frame"] == "dq"
        and n["one_tick_latency"] is False
        and n["recorded_active_intervals"] == 1000
        and abs(complex(n["initial_integrator_V"]["zd"], n["initial_integrator_V"]["zq"])) > 1
        and n["phase_dip_inside_band"] is False
        and n["amplitude_peak_inside_band"] is False
        and abs(n["phase_dip_model_A"] - n["phase_dip_source_raster_A"])
        > n["phase_dip_two_pixel_band_A"],
        "Briz archived case or source comparison differs",
    )
    _native_checks(root, report["native-checks_sha256"], n)
    return dict(model_sha=MODEL, pdf_sha=PDF, ledger_sha=ledger_sha, checks=c, native=n)


def render_local_briz_confirmation(projection):
    p = projection
    c, n = p["checks"], p["native"]
    return (
        '<section class="paper-local-confirmation"><h4>Briz 复矢量 PI 递推确认（本地）</h4>'
        " <p>Fig9/Eq9 连续复矢量 PI；100 µs 旧状态输出 / Euler 投影。"
        "4 个双线性方程、40 组独立状态、240 个控制器采样。"
        "连续零极点相消不等于采样后零极点相消。</p>"
        "<table><thead><tr><th>确认或反例</th><th>记录值</th></tr></thead><tbody>"
        f"<tr><td>独立复数递推最大差异</td><td>{c['sequential_max_error_V']:.6g} V</td></tr>"
        f"<tr><td>错误转速符号</td><td>{c['wrong_rotation_sign_integral_max_V']:.6g} V</td></tr>"
        f"<tr><td>错误新状态输出</td><td>{c['wrong_new_state_output_max_V']:.6g} V</td></tr>"
        "<tr><td>±200 Hz Euler 零点与精确 ZOH 极点差</td>"
        f"<td>{c['continuous_vs_discrete_roots'][2]['sampled_zero_pole_difference']:.6g}</td></tr>"
        f"<tr><td>历史记录命令误差</td><td>{n['generated_command_max_error_V']:.6g} V</td></tr>"
        f"<tr><td>历史记录状态误差</td><td>{n['generated_state_max_error_V']:.6g} V</td></tr>"
        "<tr><td>历史 RL 保持区间误差</td>"
        f"<td>{n['independent_rl_hold_max_error_A']:.6g} A</td></tr>"
        f"<tr><td>历史 Fig12b 相位阶跃谷值</td><td>{n['phase_dip_model_A']:.6g} A</td></tr>"
        "<tr><td>原图栅格估读谷值及两像素容差</td>"
        f"<td>{n['phase_dip_source_raster_A']:.6g} ± "
        f"{n['phase_dip_two_pixel_band_A']:.6g} A</td></tr>"
        "</tbody></table>"
        "<p>独立历史合成原生记录：1,001 个采样、1,000 个实际积分区间，"
        "dq 同步保持且无一拍延迟，非零平衡初态；末采样没有后续区间。"
        "历史原图谷值和振幅峰值均未进入容差带；不归因于作者错误。"
        "这不是新的原生仿真运行，不是原作者采样时钟或硬件；"
        "与独立原论文灵敏度补充证据分开，保留总体科学验收未确认。</p>"
        f"<details><summary>证据身份</summary><p>模型：{_h(p['model_sha'])}"
        f"<br>论文：{_h(p['pdf_sha'])}<br>账本：{_h(p['ledger_sha'])}</p></details></section>"
    )
