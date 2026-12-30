"""Private additive Motor1 source-law and common-plant torque counterexample."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/electronics13040699"
CATALOG_SHA = "00aa7b2928d83435ecc6e03298176a059036f2b7d0bd596278f44108adbb4cce"
PDF_SHA = "bf2a3da6c81d6299ed23a45bb5883139721e6dc25e6961dbaeb45fedca948d8b"
BENCH_SHA = "ae5ff33db0362347bbf0c08c2e25ca42f01d70a52dccf71647ee077a4aed8e2f"
RESULT_SHA = "ed75b6b5aa7e1a0575e1cb39fbed2ff6482e732f879f41837a169491aea6dfff"
PMSM_SHA = "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
PRIOR_SHA = "dc33a3c72ad16b4b0bfffde59c07a999a64bd69c5737a46a46d3d5f7f55f3779"
MOTOR2_SHA = "18b68a65d76c356dac4932ff1ac0d5faec9f66e0cc507d60563c8bb4e11921c1"
VARIANTS = (
    "fixed_intercepts",
    "fixed_iq2_flux",
    "fixed_nominal",
    "Lq_only_intercept",
    "Lq_only_iq2_flux",
)


def load_mtpa_motor1_law_projection(result_path, result_sha, pdf_path, catalog_row):
    require(
        isinstance(catalog_row, dict) and document_hash(catalog_row) == CATALOG_SHA,
        "MTPA canonical fixed24 catalog differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Motor1 aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Motor1 reviewed aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["source_pdf_sha256"] == PDF_SHA
        and r["benchmark_sha256"] == BENCH_SHA
        and r["core_sha256"] == CORE_SHA
        and r["pmsm_sha256"] == PMSM_SHA
        and r["source_Fig10_speed_unknown"] is True
        and r["source_fit_scope_actual_unknown"] is True
        and r["source_rated_current_A"] == 12
        and r["source_rated_current_peak_or_rms_unknown"] is True
        and r["conditional_peak_current_cap_A"] == 12
        and "source_rated_peak_current_A" not in r
        and r["source_2p1_gain_match"] is False
        and r["source_optimizer_or_hardware_reproduced"] is False
        and r["scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Motor1 aggregate scope differs",
    )
    for name, digest in (
        ("benchmarks/mtpa_motor1_source_law.py", BENCH_SHA),
        ("benchmarks/mtpa_standstill_id.py", PRIOR_SHA),
        ("benchmarks/mtpa_motor2_source.py", MOTOR2_SHA),
        ("src/oeal/models/pmsm.py", PMSM_SHA),
        ("src/oeal/multiphysics.py", CORE_SHA),
    ):
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Motor1 code pin differs")
    p = Path(pdf_path).absolute()
    require(
        p.is_file() and p.resolve() == p and p.stat().st_size == 2373937,
        "Motor1 exact unlinked source required",
    )
    pdf = p.read_bytes()
    require(pdf.startswith(b"%PDF-") and _digest(pdf) == PDF_SHA, "Motor1 source bytes differ")
    return r


def _band(xs):
    return f"{min(xs):+.6f}…{max(xs):+.6f}"


def render_local_mtpa_motor1_law(r):
    records = r["records"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · 固定24 MTPA Motor1 · 源拟合律和同一电机模型转矩</h4>",
        "<p>既有 Motor1 Fig.8/9 静止辨识与 Motor2 Fig.14/15 证据保持不变。"
        "Motor1 原 Eq17–21 与 Fig.10 正文：Lq(q)=−4.621e−5q²−8.841e−4q+.04907 H，"
        "ψm(q)=−.00829q+.4394 Wb；源2A磁链估计.4214Wb，拟合"
        f"{r['fit_iq2_pm_Wb']:.5f}Wb；2A拟合Lq {r['fit_iq2_Lq_H']:.8f}H。"
        "Table1额定电流12A未标明峰值或RMS；Eq19定义Is为相电流幅值。将Is≤12A作为"
        "条件幅值上限，不推断铭牌口径或进行RMS换算。拟合真实数据支持范围未知；"
        "仅条件正q。</p><dl>",
    ]
    for label, sha in (
        ("原目录项", CATALOG_SHA),
        ("源PDF", PDF_SHA),
        ("补充代码", BENCH_SHA),
        ("PMSM", PMSM_SHA),
        ("原生核心", CORE_SHA),
        ("聚合结果", RESULT_SHA),
    ):
        parts.append(f"<dt>{label} SHA-256</dt><dd><code>{_h(sha)}</code></dd>")
    parts.append(
        "</dl><p>参考 Ld 和共同被测模型 Ld 各采用辨识26.24mH或标称24.1mH，"
        "对应被测 R .84/.78Ω。六个控制律条件（固定三版本、仅Lq两版本、Lq+PM），"
        "同一完整非线性拟合模型比较，不能用各自优化模型的转矩比替代。"
        "24个半安培步长半圆；288个唯一参考，576个参考/被测配对，1728个稳态速度条件。"
        "独立8193角度有限网格下界，不宣称连续全局最优。"
        "源高于9A报告相对固定策略最高收益2.1%；本条件最高 "
        f"{r['max_calculated_gain_high_current_percent']:.6f}%，未匹配。"
        "这不归责作者：源实际固定参数、跨饱和、速度和同步测量未知。</p>"
    )
    parts.append(
        "<table><thead><tr><th>参考/被测Ld</th>"
        "<th>固定c/e增益%</th><th>固定2A增益%</th><th>固定标称增益%</th>"
        "<th>仅Lq/e增益%</th><th>仅Lq/2A增益%</th><th>800rpm超压</th>"
        "</tr></thead><tbody>"
    )
    label = {"identified": "辨识", "nominal": "标称"}
    for ref in ("identified", "nominal"):
        for plant in ("identified", "nominal"):
            rows = [x for x in records if x["reference_Ld"] == ref and x["common_plant"] == plant]
            hi = [x for x in rows if x["peak_current_A"] > 9]
            cells = "".join(
                f"<td>{_band([x['gain_full_percent'][k] for x in hi])}</td>" for k in VARIANTS
            )
            count = sum(
                not c["plant_cases"]["800"]["voltage_feasible"]
                for x in rows
                for c in x["cases"].values()
            )
            parts.append(
                f"<tr><td>{label[ref]}/{label[plant]}</td>{cells}<td>{count}/144</td></tr>"
            )
    parts.append(
        "</tbody></table><p>表中增益为&gt;9A各候选相对该方案的区间，"
        "跨Ld参考时可为负数。额定200V DC、SVPWM相电压峰值115.47005V；"
        "0和600rpm条件0/576超压，800rpm条件183/576超压。"
        "源 Fig.10 实际速度和母线未知，非源实验反推。</p>"
    )
    parts.append(
        "<table><thead><tr><th>电流幅值 A</th>"
        "<th>同辨识模型完整律 Nm</th><th>对固定c/e收益%</th>"
        "<th>对仅Lq/e收益%</th></tr></thead><tbody>"
    )
    for row in records:
        if row["reference_Ld"] == row["common_plant"] == "identified" and row["peak_current_A"] in (
            6,
            7,
            9,
            10,
            12,
        ):
            parts.append(
                f"<tr><td>{row['peak_current_A']:g}</td>"
                f"<td>{row['cases']['Lq_and_PM']['plant_cases']['0']['torque_Nm']:.6f}</td>"
                f"<td>{row['gain_full_percent']['fixed_intercepts']:.6f}</td>"
                f"<td>{row['gain_full_percent']['Lq_only_intercept']:.6f}</td></tr>"
            )
    p = r["local_clamp"]["clipped_probe"]
    c = r["local_clamp"]["zero_speed_control"]
    a, b = p["current_change_A"]
    parts.append(
        "</tbody></table><p>最差条件电压请求 "
        f"{p['requested_voltage_V']:.5f}→{p['applied_voltage_V']:.5f}V，"
        f"100µs冻结参数、固定速度 dq 限幅原生两拍，电流变化 [{a:+.6f},{b:+.6f}]A，"
        f"独立仿射矩阵级数差 {p['independent_difference_A']:.6g}A；"
        f"零速同条件变化 [{c['current_change_A'][0]:g},{c['current_change_A'][1]:g}]A。"
        "静态请求电压使导数为零不等于母线可达；局部动态非完整微分磁链模型。"
        "未复现作者实际控制器、Fig.10 图或硬件，无完整科学/硬件验收。</p></div>"
    )
    return "".join(parts)
