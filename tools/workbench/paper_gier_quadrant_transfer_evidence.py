"""Private Gier measured q-reflection aggregate; no raw or dynamic replay."""
import json
from pathlib import Path

from benchmarks import gier_quadrant_transfer as source
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import require
from tools.workbench.paper_oltem_source_fingerprint_evidence import _table

DOI = "10.3390/en17236096"
RESULT_SHA = "62dc4db78f2303c48332faa364180619b1ab20880bd5ee7f4482c0c271e639f6"
ENTRY_SHA = "c6242759356417c1e7ffe56ec501dfc2680542244263ab9d4d653aa22e99ff20"
HISTORICAL_SHA = "9f6ed9c0566583c6fb1b1138f7a8c630332bcda794c884235236a55dbd74d0d3"
MANIFEST_SHA = "fa0e2a825d32a87188d8f938dd011ae506d03657acf4dc66fdca75247af914fd"
PRIOR_SHA = "5becb17788c98ddef701defde40bb40a37b67d86efd710ab60df7a2239808e01"
ROOT = Path(__file__).resolve().parents[2]
MODES = (
    "reflection", "target_full_FEM", "target_own_Eq7_reference",
    "wrong_q_parity", "reflection_train_no_R",
)


def _bind(historical, manifest):
    require(
        historical.get("doi") == DOI and document_hash(historical) == HISTORICAL_SHA
        and manifest.get("doi") == DOI and document_hash(manifest) == MANIFEST_SHA,
        "canonical Gier fixed24/raw manifest row differs",
    )


def _validate(r):
    require(
        r["doi"] == DOI and r["runner_sha256"] == ENTRY_SHA
        and r["source_pdf_sha256"] == source.PDF_SHA
        and r["source_measurement_supplement_sha256"] == source.measured.SUPPLEMENT_SHA256
        and r["companion_FEM_supplement_sha256"] == source.fem.FEM_SHA
        and r["companion_FEM_workbook_sha256"] == source.FEM_WORKBOOK_SHA
        and r["source_measurement_rows"] == 2084 and r["source_paper_license"] == "CC BY 4.0"
        and all(r[k] is False for k in (
            "target_flux_is_direct_measured_truth", "reflection_is_author_identification_procedure",
            "author_dynamic_voltage_or_speed_trajectory_recovered", "physical_cause_identified",
            "full_paper_acceptance", "hardware_acceptance",
        )), "Gier source identity/scientific scope mismatch",
    )
    rows = r["conditional_pairs"]
    require(len(rows) == 2, "Gier quadrant count differs")
    for row, q, h in zip(rows, (1,2), (4,3), strict=True):
        require(
            row["train_quadrant"] == q and row["holdout_quadrant"] == h
            and row["paired_count"] == 495 and row["excluded_q_zero_per_quadrant"] == 26
            and row["target_nominal_outside_250A_count"] == 5
            and row["target_actual_outside_250A_count"] == 5
            and row["target_both_inside_250A_count"] == 490
            and row["native_independent_FEM_max_gap_Wb"] < 1e-12
            and set(row["modes"]) == set(MODES)
            and set(row["inside_both_disk_torque_vs_measured_Nm"]) == set(MODES),
            "Gier measured split/disk guard mismatch",
        )
        m = row["modes"]
        d, qf, t = ("dflux_vs_target_derived_Wb", "qflux_vs_target_derived_Wb",
                    "torque_vs_target_measured_Nm")
        require(
            m["target_own_Eq7_reference"][d]["rms"] == m["target_own_Eq7_reference"][qf]["rms"] == 0
            and m["reflection"][d]["rms"] < m["target_full_FEM"][d]["rms"]
            and m["reflection"][qf]["rms"] < m["target_full_FEM"][qf]["rms"]
            and m["reflection"][t]["rms"] > m["target_full_FEM"][t]["rms"]
            and m["wrong_q_parity"][t]["rms"] > 160 and m["reflection_train_no_R"][t]["rms"] > 60
            and row["FEM_nominal_q_parity_torque_Nm"]["rms"] < .04,
            "Gier heldout/reflection negative witness differs",
        )


def load_gier_quadrant_transfer_projection(
    result_path, result_sha, source_pdf, measurement_zip, fem_zip, historical_row, manifest_row,
):
    _bind(historical_row, manifest_row)
    require(result_sha == RESULT_SHA, "untrusted Gier transfer result identity")
    source.exact(source_pdf,source.PDF_SIZE,source.PDF_SHA)
    source.exact(measurement_zip,source.SUP_SIZE,source.measured.SUPPLEMENT_SHA256)
    source.exact(fem_zip,9556860,source.fem.FEM_SHA)
    for name,digest in {
        **source.PINS, "benchmarks/gier_eq13_resistance.py":PRIOR_SHA,
        "benchmarks/gier_quadrant_transfer.py":ENTRY_SHA,
    }.items():
        p = ROOT/name
        require(p.resolve() == p and p.is_file() and source.sha(p.read_bytes()) == digest,
                "Gier reviewed current/prior code pin differs")
    require(Path(source.__file__).resolve() == ROOT/"benchmarks/gier_quadrant_transfer.py",
            "Gier transfer import identity mismatch")
    path = source.exact(result_path,11557,RESULT_SHA)
    raw = path.read_bytes()
    r = json.loads(raw)
    require(type(r) is dict and source.encode(r) == raw, "noncanonical Gier aggregate")
    _validate(r)
    return r


def render_local_gier_quadrant_transfer(r):
    _validate(r)
    rows, confounds, parity = [], [], []
    names = dict(
        reflection="条件q反射", target_full_FEM="全FEM目标点",
        target_own_Eq7_reference="目标自身Eq7参考（非预测）",
        wrong_q_parity="错误q奇偶", reflection_train_no_R="训练端省略R",
    )
    for p in r["conditional_pairs"]:
        label = f"Q{p['train_quadrant']}→Q{p['holdout_quadrant']}"
        for name in MODES:
            m = p["modes"][name]
            torque = m["torque_vs_target_measured_Nm"]
            rows.append([
                label, names[name], f"{m['dflux_vs_target_derived_Wb']['rms']*1000:.3f}",
                f"{m['qflux_vs_target_derived_Wb']['rms']*1000:.3f}",
                f"{torque['rms']:.3f}", f"{torque['maximum_abs']:.3f}",
                f"{p['inside_both_disk_torque_vs_measured_Nm'][name]['rms']:.3f}",
            ])
        parity.append([
            label, f"{p['FEM_nominal_q_parity_d_Wb']['rms']*1000:.5f}",
            f"{p['FEM_nominal_q_parity_q_Wb']['rms']*1000:.5f}",
            f"{p['FEM_nominal_q_parity_torque_Nm']['rms']:.5f}",
            f"{p['native_independent_FEM_max_gap_Wb']:.2e}",
        ])
        c = p["confounds"]
        confounds.append([
            label, f"{c['target_minus_train_omega_rad_s']['rms']:.3f}",
            f"{c['target_minus_train_R_ohm']['rms']*1000:.3f}",
            f"{c['d_current_mismatch_A']['maximum_abs']:.5f}",
            f"{c['q_reflected_current_mismatch_A']['maximum_abs']:.5f}",
        ])
    return (
        "<section id='local-gier-quadrant-transfer' class='local-paper-evidence'>"
        "<h2>Gier：四象限真实稳态数据与条件q反射留出验证</h2>"
        f"<p>DOI <a href='https://doi.org/{DOI}'>{DOI}</a>；"
        "原始四象限2084行、每象限521行，配对Q1→Q4、Q2→Q3各495组，"
        "990对真实行；每象限排除26个q=0点。5个/495目标点的标称及实际"
        "电流均超过250A（最大约250.80A），保留全部，并单独统计490组双范围内"
        "数据；仅FEM表范围覆盖，不代表硬件可运行。"
        "复用OEAL原有Eq7、Eq4锚点及独立标量参考，"
        "对<em>条件</em>磁链奇偶关系进行测试，不是作者算法。</p>"
        "<p>预测仅用训练象限磁链及目标电流。目标磁链来自其自身电压/速度/R的Eq7"
        "推导，非直接测量真值；转矩是源修正后实际测量比较值。"
        "目标自身Eq7一行是参考，不是留出预测。保留原有同象限444点与FEM动力学证据。</p>"
        + _table(["留出转移", "比较方法", "d磁链RMS mWb", "q磁链RMS mWb",
                  "转矩RMS Nm", "转矩最大绝对误差 Nm", "490组内转矩RMS Nm"],rows)
        + "<p>条件反射比全FEM更接近目标推导磁链，但对实际测量转矩反而更差。"
        "不得以推导磁链接近度替代独立转矩验证；错误奇偶与省略R均保留。</p>"
        "<h3>同标称坐标的FEM源奇偶差异（非实测）</h3>"
        + _table(["留出转移","d RMS mWb","q RMS mWb","转矩RMS Nm","插值校验最大 Wb"],parity)
        + "<h3>实际训练/目标工况差异</h3>"
        + _table(["留出转移","电气速度差RMS rad/s","R差RMS mΩ","d偏差最大 A",
                  "反射q偏差最大 A"],confounds)
        + "<p>速度、等效电阻、电流偏差、损耗修正及测量不确定性仍混杂。"
        "源论文讨论的不对称不是这里辨识出的因果结论；没有作者动态输入波形，"
        "不宣称完整论文、闭环准入或硬件验证。仅聚合数值，无源文件或原始行。</p>"
        f"<p><small>PDF SHA-256: {source.PDF_SHA}<br>"
        f"测量ZIP SHA-256: {source.measured.SUPPLEMENT_SHA256}<br>"
        f"FEM ZIP SHA-256: {source.fem.FEM_SHA}<br>"
        f"结果 SHA-256: {RESULT_SHA}<br>代码 SHA-256: {ENTRY_SHA}</small></p></section>"
    )
