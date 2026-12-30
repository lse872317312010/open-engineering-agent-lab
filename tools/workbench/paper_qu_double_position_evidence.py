"""Read-only Qu dual-position feedback source and conditional native evidence."""

import json
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/s26041244"
ENTRY = "benchmarks/frontier_qu_double_position.py"
CODE_SHA = "f5d2995dd5b9b3b5ddc3bcdfc32d18fefea69aa83a62ffd43e4429d413b79917"
RESULT_SHA = "83f57fcdec2ecdf63678e453f990936395934fcc79e23639090fa3aee0fd61ee"
PDF_SHA = "439fe7f6db8f83e51c4bb6d3ff079aa3869cf488d58a46b757bfddc7097299d7"
PDF_BYTES = 4178929
SOURCE_URL = (
    "https://mdpi-res.com/d_attachment/sensors/sensors-26-01244/article_deploy/sensors-26-01244.pdf"
)
LABELS = {
    "motor_coordinate_torque": "电机等效坐标 · 转矩增益",
    "motor_coordinate_current": "电机等效坐标 · 电流×Kt",
    "output_coordinate_torque": "输出坐标 · 转矩增益",
    "output_coordinate_current": "输出坐标 · 电流×Kt",
    "literal_unreflected_eq1": "字面 Eq.1 不折算减速器",
}
MODES = {"semi": "半闭环", "full": "全闭环", "blend": "双位置反馈 T=.1s"}


def load_qu_double_position_projection(result_path, result_sha, pdf_path, catalog_row):
    e = catalog_row.get("entrypoint")
    require(
        catalog_row.get("doi") == DOI
        and catalog_row.get("input_policy") == "operator_local"
        and catalog_row.get("intake_cohort") == "frontier_dec30"
        and isinstance(e, dict)
        and e.get("path") == ENTRY
        and e.get("module") == "benchmarks.frontier_qu_double_position",
        "Qu catalog identity differs",
    )
    require(
        _digest(_file(ROOT, ENTRY).read_bytes()) == CODE_SHA == e.get("sha256"),
        "Qu reviewed entrypoint bytes differ",
    )
    require(result_sha == RESULT_SHA, "reviewed Qu aggregate identity required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Qu aggregate bytes differ")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["source_url"] == SOURCE_URL
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False
        and r["source_fig6_peaks"] == {"semi": [10.9215, -17.1958], "full": [13.5442, 11.9881]},
        "Qu exact source/acceptance differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf
        and pdf.is_file()
        and pdf.stat().st_size == PDF_BYTES
        and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "Qu exact publisher PDF differs",
    )
    rows = r["branches"]
    native = [a for a in rows if "native_ticks" in a]
    require(
        [(a["branch"], a["mode"]) for a in rows] == [(b, m) for b in LABELS for m in MODES]
        and sum(a["native_ticks"] for a in native) == 24000
        and len(native) == 6
        and all((a["max_real_pole_rad_s"] > 0) == (a["mode"] == "full") for a in native)
        and all(
            a["candidate_ode3_step_radius"] > 1
            for a in rows
            if a["branch"].startswith("motor_coordinate")
        )
        and r["observer_port_gate"].startswith("blocked:")
        and r["rigid_speed_check"]["native_geared_strain_rate_rad_s"] == 0
        and len(r["notch_order_hypotheses"]) == 2,
        "Qu reviewed experimental scope differs",
    )
    return dict(report=r, pdf_sha=PDF_SHA, code_sha=CODE_SHA, result_sha=result_sha)


def render_local_qu_double_position(p):
    r = p["report"]
    rows = r["branches"]
    s = r["rigid_speed_check"]
    native = [a for a in rows if "native_ticks" in a]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Qu等 2026 汇川/哈工大 · 双位置反馈振动抑制</h4>",
        "<p>原文公开版15页，Table 1与 Fig.6 光标显示数值；原作者声明原始数据受商业保密限制，"
        "未获取非公开数据。原有式1没有明确减速器坐标，表1包含减速比81。"
        "本次保留5种坐标/增益解释与3种位置反馈，不推定作者实际归一化。</p><dl>",
        f"<dt>原 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>实验入口 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<p>表1：Jm=7.17e−5、Jl=7.31 kg·m²，Ks=50000 Nm/rad，N=81，Kt=1.6 Nm/A，"
        "位置/速度环增益32/20/80，T=.1s，步长1/16000s，LESO带宽3000 rad/s。"
        "机械子模型省略原文未明确实现的间隙、传动误差、摩擦、阻尼、内环及LESO。</p>",
        "<h4>原文数值与坐标边界</h4>",
        f"<p>原文电机200rpm、负载约2.4691rpm；200/81={s['computed_load_rpm']:.7f}rpm。"
        f"OEAL输出侧弹性形变速度 {s['native_geared_strain_rate_rad_s']:.1f}rad/s，"
        f"不折算减速器的字面模型 {s['native_literal_strain_rate_rad_s']:.5f}rad/s。</p>",
        "<table><thead><tr><th>坐标候选 N</th><th>开环反谐振 Hz</th>"
        "<th>开环谐振 Hz</th></tr></thead><tbody>",
    ]
    for a in r["source_eq4"]:
        parts.append(
            f"<tr><td>{a['ratio']:.0f}</td><td>{a['antiresonance_Hz']:.5f}</td>"
            f"<td>{a['resonance_Hz']:.5f}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>原 Fig.6 光标：半闭环10.9215Hz / −17.1958dB；"
            "全闭环13.5442Hz / +11.9881dB（不是开环机械特征频率）。"
            "显式电机转矩扰动输入，命令位置为0，物理负载速度与折算到电机侧负载速度的"
            "幅值相差N。保留两种输出归一化候选。对于不稳定候选，仅展示形式上的频响"
            "解析式，不表示可达到稳定正弦响应。</p>",
            "<h4>15个原生状态矩阵 / 独立代数与频响候选</h4>",
            "<table><thead><tr><th>坐标与增益</th><th>反馈</th><th>峰值 Hz</th>"
            "<th>物理负载 dB</th><th>折算负载 dB</th><th>最大实部 s⁻¹</th>"
            "<th>候选 ode3 步长谱半径</th></tr></thead><tbody>",
        ]
    )
    for a in rows:
        parts.append(
            f"<tr><td>{LABELS[a['branch']]}</td><td>{MODES[a['mode']]}</td>"
            f"<td>{a['peak_Hz']:.5f}</td><td>{a['peak_physical_load_speed_db']:.4f}</td>"
            f"<td>{a['peak_rotor_equivalent_load_speed_db']:.4f}</td>"
            f"<td>{a['max_real_pole_rad_s']:.5f}</td><td>{a['candidate_ode3_step_radius']:.6f}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>输出坐标/转矩增益可得到半闭环稳定、全闭环不稳定、双位置反馈稳定的"
            "定性趋势，但半/全峰值11.84387Hz、13.08833Hz与 −15.8431dB、+8.0216dB"
            "未准确复现原文光标。其余坐标/电流增益候选也未建立数值吻合。"
            "电机等效坐标高增益和字面不折算的源步长刚性较强，保留候选三阶RK稳定多项式"
            "谱半径>1结果，未按该步长演进；这不是原MATLAB/Simulink运行结论。</p>",
            "<h4>6组条件模态扰动 · 24000原生 RK4 步（0.25s/组）</h4>",
            "<table><thead><tr><th>坐标与增益</th><th>反馈</th><th>原生模态投影倍率</th>"
            "<th>独立指数参考</th><th>最大状态差</th></tr></thead><tbody>",
        ]
    )
    for a in native:
        parts.append(
            f"<tr><td>{LABELS[a['branch']]}</td><td>{MODES[a['mode']]}</td>"
            f"<td>{a['modal_projection_ratio']:.6f}</td>"
            f"<td>{a['expected_modal_envelope_ratio']:.6f}</td>"
            f"<td>{a['max_native_expm_state_error']:.3e}</td></tr>"
        )
    parts.append(
        "</tbody></table>"
        f"<p>原生矩阵独立代数相对最大差{max(a['native_matrix_relative_error'] for a in rows):.3e}；"
        f"原生与独立矩阵指数最大状态差{max(a['max_native_expm_state_error'] for a in native):.3e}。"
        "这是条件模态实验，不是原作者非线性轨迹或独立硬件验证。</p>"
        "<h4>陷波与LESO未收敛边界</h4>"
        "<p>Eq.12 中心频率74.7699 rad/s，表1深度/宽度参数2.5、10，未明确其顺序。"
        "分母10/分子2.5时中心−12.0412dB，互换+12.0412dB。"
        "原文Eq.1电磁转矩到电机速度为相对阶数1，而Eq.7按二阶速度方程"
        "置入转矩增益1/Jm；输入/状态定义与可能的微分操作未明确，LESO接入未通过。"
        "不能由此宣称原文84.4%抑振已复现，也不据此认定作者错误。"
        "<strong>完整原文科学与独立硬件验证未通过。</strong></p></div>"
    )
    return "".join(parts)
