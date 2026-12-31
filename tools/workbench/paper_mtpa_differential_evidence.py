"""Private source-bound static-fit differential admissibility panel, no replay."""
import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/electronics13040699"
ROW_SHA = "00aa7b2928d83435ecc6e03298176a059036f2b7d0bd596278f44108adbb4cce"
MANIFEST_SHA = "0a39f547c673db9693f0da713aa30c7dd2c3acfeee6a012e744195cd05cac988"
PDF_SHA = "bf2a3da6c81d6299ed23a45bb5883139721e6dc25e6961dbaeb45fedca948d8b"
RESULT_SHA = "5bc9b46025db13ea44a7207fce835d69be66a10366063181ce3f2216c10759ec"
CODE_SHA = "6baabc57b1210d7df3b63a343158de46a714c695f2782786bb6244b9a34b4047"
CODE = "benchmarks/mtpa_differential_scope.py"
PINS = {
    "benchmarks/mtpa_motor1_source_law.py": (
        "ae5ff33db0362347bbf0c08c2e25ca42f01d70a52dccf71647ee077a4aed8e2f"
    ),
    "benchmarks/mtpa_motor2_source.py": (
        "18b68a65d76c356dac4932ff1ac0d5faec9f66e0cc507d60563c8bb4e11921c1"
    ),
    "benchmarks/p7_local_flux_model.py": (
        "6c3e6b2e8a1f3a202bf68a325cf0ce64215cc5cd414045a98fb9879b053e587b"
    ),
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
}


def _aggregate(r):
    require(
        r["doi"] == DOI and r["schema"] == "oeal.mtpa-differential-scope/1"
        and r["source_pdf_sha256"] == PDF_SHA and r["code_sha256"] == CODE_SHA
        and r["dependency_sha256"] == PINS and r["period_s"] == .0001
        and r["conditional_peak_caps_a"] == [12, 4] and r["source_peak_rms_unknown"] is True
        and r["native_frozen_holds"] == r["reciprocal_local_holds"]
        == r["rejected_literal_diagnostic_holds"] == 14
        and r["rk4_substeps"] == 168 and r["local_hold_branches"] == 42
        and r["voltage_guard_rejections"] == 2,
        "MTPA reviewed differential scope differs",
    )
    geom = r["geometry"]
    probes = r["held_probes"]
    require(
        [(a["motor"], a["iq_center_a"]) for a in geom]
        == [("M1", 2), ("M1", 10), ("M2", 2), ("M2", 3.5)]
        and len(probes) == 16 and sum(not a["branches"] for a in probes) == 2,
        "MTPA differential inventory differs",
    )
    for a in geom:
        k = a["cross_dlambda_d_diq_h"]
        c = a["rectangle_ccw_coenergy_j"]
        require(a["literal_and_wrong_sign_rejected_by_local_map"] is True
                and a["reciprocal_min_eigenvalue_h"] > 0
                and math.isclose(c["literal"], -1.5*k*.25, abs_tol=1e-14)
                and abs(c["reciprocal"]) < 1e-14
                and math.isclose(c["wrong_sign"], -3*k*.25, abs_tol=1e-14)
                and math.isclose(a["off_axis_torque_change_nm"], -4.5*k*.25, abs_tol=1e-14),
                "MTPA conditional circulation/torque identity differs")
    for a in probes:
        if a["branches"]:
            require(a["status"] == "bounded_local_hold"
                    and a["voltage_norm_v"] <= a["ideal_bus_radius_v"]
                    and set(a["branches"]) == {"frozen", "literal", "reciprocal"}
                    and all(0 <= b["independent_error_a"] < 1e-11
                            for b in a["branches"].values()),
                    "MTPA local reference parity or mode differs")
        else:
            require(a["status"] == "voltage_guard"
                    and a["voltage_norm_v"] > a["ideal_bus_radius_v"],
                    "MTPA rejected voltage scope differs")
    return r


def load_mtpa_differential_projection(path, result_sha, pdf, raw, row):
    require(type(raw) is dict and document_hash(raw) == MANIFEST_SHA
            and type(row) is dict and document_hash(row) == ROW_SHA,
            "canonical MTPA fixed24 identities differ")
    require(result_sha == RESULT_SHA, "reviewed MTPA differential aggregate required")
    p = Path(path).absolute()
    data = _file(p.parent, p.name).read_bytes()
    require(len(data) == 17151 and _digest(data) == RESULT_SHA, "MTPA aggregate differs")
    r = json.loads(data)
    require((json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == data,
            "MTPA canonical aggregate differs")
    source = Path(pdf).absolute()
    require(source.is_file() and source.resolve() == source and source.stat().st_size == 2373937,
            "MTPA exact unlinked publisher source required")
    with source.open("rb") as f:
        b = f.read(2373938)
    require(len(b) == 2373937 and b.startswith(b"%PDF-") and _digest(b) == PDF_SHA,
            "MTPA source bytes differ")
    for name, sha in (PINS | {CODE: CODE_SHA}).items():
        require(_digest(_file(ROOT, name).read_bytes()) == sha, "MTPA reviewed code differs")
    return _aggregate(r)


def render_local_mtpa_differential(r):
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="mtpa-differential">',
        "<h4>Yan · 静态 MTPA 拟合律的局部微分磁链准入诊断</h4>",
        "<p>精确CC BY期刊PDF已校验。源§2.2 Eq6/7在id=0、iq恒定的稳态电压"
        "估计Lq；这是源假设下的割线磁链关系，不是差分矩阵测量。§3.1 Eq14/15"
        "拟合有效磁链与Lq，并假定id作用可忽略以导出静态转矩。Eq1动态项"
        "不能直接证明一般微分磁链模型。12/4A铭牌峰值或RMS未知，"
        "仅作条件幅值上限；Motor1辨识R=.84Ω、Motor2标称R=6Ω。</p>",
        f"<p>源 <code>{PDF_SHA}</code><br>运行器 <code>{CODE_SHA}</code><br>"
        f"聚合 <code>{RESULT_SHA}</code></p>",
        "<p>幅值不变dq：字面λd=Ld id+D iq+E，λq=iq f(iq)，交叉偏导D与0不等。"
        "条件互易补全λq=iq f(iq)+D id，另一错误符号−D id。"
        "保持id=0磁链不等于保持非零id转矩或MTPA轨迹。"
        "每个锚点0.5A×0.5A逆时针矩形，1.5∮λ·di条件余能环流，"
        "非测得能量损失/产生。字面与错号均被已有LocalFluxModel拒绝。</p>",
        "<table><thead><tr><th>电机/iq A</th><th>Lq割线 / 微分 mH</th>"
        "<th>字面 / 互易 / 错号余能 J</th><th>id=−.5A转矩变化 Nm</th></tr></thead><tbody>",
    ]
    for a in r["geometry"]:
        c = a["rectangle_ccw_coenergy_j"]
        parts.append(
            f"<tr><td>{a['motor']}/{a['iq_center_a']:g}</td>"
            f"<td>{1000*a['secant_lq_h']:.6f}/{1000*a['differential_lqq_h']:.6f}</td>"
            f"<td>{c['literal']:.9g}/{c['reciprocal']:.3e}/{c['wrong_sign']:.9g}</td>"
            f"<td>{a['off_axis_torque_change_nm']:+.9f}</td></tr>"
        )
    parts.append("</tbody></table><p>4个锚点，源100µs采样时长，条件静止及铭牌800/400rpm；"
                 "实际论文速度/扰动未恢复。本条件平衡+1V正交扰动，理想Vdc/√3。"
                 "16个拟议端口中2个超压拒绝；14原生冻结PMSM、14互易局部仿射"
                 "LocalFluxModel、14被拒非互易字面数值对照，合42组/168 RK4子步。"
                 "后两者非现成完整物理模型。</p><table><thead><tr><th>电机/iq/rpm</th>"
                 "<th>扰动轴</th><th>冻结Δid,Δiq A</th><th>字面Δid,Δiq A</th>"
                 "<th>互易Δid,Δiq A</th></tr></thead><tbody>")
    for a in r["held_probes"]:
        parts.append(f"<tr><td>{a['motor']}/{a['iq_center_a']:g}/{a['rpm']:g}</td>"
                     f"<td>{a['axis']}</td>")
        if not a["branches"]:
            parts.append(f"<td colspan='3'>拒绝：{a['voltage_norm_v']:.6f}V &gt; "
                         f"{a['ideal_bus_radius_v']:.6f}V</td></tr>")
        else:
            for key in ("frozen", "literal", "reciprocal"):
                x, y = a["branches"][key]["current_increment_a"]
                parts.append(f"<td>{x:+.8f}, {y:+.8f}</td>")
            parts.append("</tr>")
    error = max(b["independent_error_a"] for a in r["held_probes"] for b in a["branches"].values())
    parts.append(f"</tbody></table><p>独立标量逆矩阵与仿射Taylor参考最大差{error:.3e}A。"
                 "互易只在这些局部正定矩阵成立，未拟合或恢复作者全磁链图，"
                 "不能据此归责作者、推断真实差分电感、PWM/反馈闭环、"
                 "实际MTPA轨迹、原论文数值或硬件验收。既有Motor1及Motor2面板保留，"
                 "历史四门槛不变。</p></section>")
    return "".join(parts)
