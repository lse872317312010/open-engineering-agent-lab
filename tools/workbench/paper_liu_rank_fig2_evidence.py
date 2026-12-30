"""Private numerical Liu classic3.2 Fig2 rank-deficiency supplement."""

import json
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from oeal.ir import document_hash
from oeal.paper_experiments import catalog
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/TIE.2010.2054055"
CATALOG_SHA = "b09dd5dcc6c5e93e0fbc13528fb3ba29a33c137f8e19728adc9bfcfccda7d719"
HISTORICAL_SHA = "5c2fd682f830d24921622bc1603f1fe6ffb10460133c087e59b6b7d4a0027ee3"
LEGACY = "benchmarks/classic_liu_error_fig56.py"
LEGACY_SHA = "e63ad0244bde8bfb07179053769f117e656f1377d500bd6941f749471cee74cc"
CODE = "benchmarks/classic_liu_rank_fig2.py"
CODE_SHA = "87e5231d34bf8a57821bf99836df374845ca8eb348d4dc3a5b42ed652511614f"
PMSM = "src/oeal/models/pmsm.py"
PMSM_SHA = "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"
RK4 = "src/oeal/multiphysics.py"
RK4_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
PDF_SHA = "e339efb216a6a3a749e80cbe289913ddb115b83257989a96976008460ff0d6a5"
RESULT_SHA = "c134741ff0e68e88e25620f981de7a2f519fbfffebe11a583fc8024e646dad5f"
DRAFT_SHA = "5abc689f2033b9e6060bc2750f53a9e3bc4e678e1746b924a693276b1153b5d0"
KEYS = ("null_equilibrium", "held_voltage_step", "held_current_2A", "wrong_mechanical_ratio")
LABELS = ("零空间稳态", "q轴+1V激励", "留出iq=2A", "误用机械速度比")


def load_liu_rank_fig2_projection(result_path, result_sha, pdf_path, catalog_row):
    saved = catalog(doi=DOI)["entries"]
    hist = [a for a in classic_inventory()[0] if a.get("id") == "3.2"]
    require(
        isinstance(catalog_row, dict)
        and len(saved) == 1
        and document_hash(saved[0]) == CATALOG_SHA
        and document_hash(catalog_row) == CATALOG_SHA
        and len(hist) == 1
        and hist[0]["source_artifact_sha256"] == PDF_SHA
        and document_hash(hist[0]) == HISTORICAL_SHA,
        "Liu canonical/historical identity differs",
    )
    for name, sha in ((LEGACY, LEGACY_SHA), (CODE, CODE_SHA), (PMSM, PMSM_SHA), (RK4, RK4_SHA)):
        require(_digest(_file(ROOT, name).read_bytes()) == sha, "Liu reviewed code/core differs")
    require(result_sha == RESULT_SHA, "exact reviewed final Liu Fig2 aggregate required")
    result = Path(result_path).absolute()
    raw = _file(result.parent, result.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Liu Fig2 aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["source_operating_speed_rpm"] is None
        and r["source_operating_iq_A"] is None
        and r["source_nominal"]["L_H"] == 0.00324
        and r["common_effective_L_H"] == 0.002433
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Liu reviewed source/scope differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf
        and pdf.is_file()
        and pdf.stat().st_size == 2178487
        and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "Liu exact original PDF differs",
    )
    for key, n in (("source_fig2b_held", 3), ("source_fig2c_held", 4)):
        require(
            len(r[key]) == n
            and all(a["overlap"] is True and a["wrong_sign_overlap"] is False for a in r[key]),
            "Liu reviewed source comparison differs",
        )
    cases = r["native_cases"]
    literal = r["literal_nominal_L_negative"]
    require(
        r["negative_R_physical_rejected"] == [True] * 4
        and all(a["full_R_interval_negative"] for a in r["source_fig2c_held"])
        and tuple(a["branch"] for a in cases) == KEYS
        and cases[0]["terminal_current_difference_A"] == 0.0
        and cases[1]["terminal_current_difference_A"] > 0.9
        and abs(literal["expected_d_voltage_difference_V"]) > 0.4
        and sum(
            m[q]["native_steps"] for a in cases for m in a["models"] for q in ("coarse", "fine")
        )
        + sum(literal[q]["native_steps"] for q in ("coarse", "fine"))
        == 6750,
        "Liu reviewed native contrast differs",
    )
    return dict(
        report=r,
        pdf_sha=PDF_SHA,
        result_sha=RESULT_SHA,
        code_sha=CODE_SHA,
        pmsm_sha=PMSM_SHA,
        rk4_sha=RK4_SHA,
        legacy_sha=LEGACY_SHA,
        catalog_sha=CATALOG_SHA,
        historical_sha=HISTORICAL_SHA,
        draft_sha=DRAFT_SHA,
    )


def box(v, digits=6):
    return f"[{v[0]:.{digits}f}, {v[1]:.{digits}f}]"


def render_local_liu_rank_fig2(p):
    r = p["report"]
    n = r["source_nominal"]
    t = r["source_fig2a_tips"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Liu 2011 经典3.2 · Fig.2 Scheme III 秩亏与激励补充</h4>",
        "<p>保留Fig.5/6误差、Fig.7脉冲、Fig.9串联电阻及Fig.10温变冷却证据。"
        "本次原Fig.2为原文Scheme III估算器失败显示，不是后续脉冲辨识方法或本次硬件实验。</p><dl>",
        f"<dt>原PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>历史条目 SHA-256</dt><dd><code>{_h(p['historical_sha'])}</code></dd>",
        f"<dt>规范Fig.5/6条目 SHA-256</dt><dd><code>{_h(p['catalog_sha'])}</code></dd>",
        f"<dt>原Fig.5/6代码 SHA-256</dt><dd><code>{_h(p['legacy_sha'])}</code></dd>",
        f"<dt>补充代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>原生PMSM/RK4 SHA-256</dt><dd><code>{_h(p['pmsm_sha'])}</code><br>"
        f"<code>{_h(p['rk4_sha'])}</code></dd>",
        f"<dt>最终聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd>",
        f"<dt>旧提取草稿 SHA-256（不纳入结论）</dt><dd><code>{_h(p['draft_sha'])}</code></dd></dl>",
        "<p>Fig.2b初版误以图框顶部为.45Ω，终版改用实际标注刻度y392..568对应.45..0.25Ω；"
        "仅绑定终版结果，旧草稿保留为提取溯源。源PDF第5页300dpi，"
        "选定黑色墨迹包络±2列/±3行，不是同步原始采样、统计置信区间或独立物理试验。</p>",
        "<h4>原文条件零空间方向（非作者运行点）</h4>",
        "<table><thead><tr><th>参数</th><th>Table I/II标称</th>"
        "<th>Fig.2a标签</th></tr></thead><tbody>",
        f"<tr><td>R Ω</td><td>{n['R_ohm']:.3f}</td>"
        f"<td>{t['R_ohm']:.4f} @ {t['R_time_s']:.4f}s</td></tr>",
        f"<tr><td>ψ Wb</td><td>{n['psi_Wb']:.4f}</td>"
        f"<td>{t['psi_Wb']:.5f} @ {t['psi_time_s']:.3f}s</td></tr>",
        f"<tr><td>L H</td><td>{n['L_H']:.5f}</td>"
        f"<td>{t['L_H']:.6f} @ {t['L_time_s']:.4f}s</td></tr>",
        "</tbody></table><p>不同时间标签，仅作为平稳段条件配对；原始同步数据未知。"
        "id=0时Eq.3a/b，ud=−ωLq iq，uq=R iq+ωψ；"
        f"条件零空间比iq/ωe={r['conditional_null_ratio_A_per_elec_rad_s']:.11f} A/(电rad/s)，"
        "不是作者实际电流/速度。有效L=.002433H不能替代原标称.00324H。</p>",
        "<h4>Fig.2b 两种估计增益线型差（3个留出图形时窗）</h4>",
        "<table><thead><tr><th>时间中心 s</th><th>ΔR（点线−实线）Ω</th>"
        "<th>Δψ（实线−点线）Wb</th><th>候选Δψ Wb</th><th>对照</th></tr></thead><tbody>",
    ]
    for a in r["source_fig2b_held"]:
        parts.append(
            f"<tr><td>{a['time_center_s']:.4f}</td><td>{box(a['source_R_diff_ohm'])}</td>"
            f"<td>{box(a['source_flux_diff_Wb'], 8)}</td>"
            f"<td>{box(a['predicted_flux_diff_Wb'], 8)}</td>"
            "<td>重合；错号不匹配</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><h4>Fig.2c 无滤波漂移（4个留出图形时窗）</h4>",
            "<table><thead><tr><th>时间中心 s</th><th>源R Ω</th><th>源ψ Wb</th>"
            "<th>候选ψ Wb</th><th>物理参数</th></tr></thead><tbody>",
        ]
    )
    for a, rejected in zip(r["source_fig2c_held"], r["negative_R_physical_rejected"], strict=True):
        parts.append(
            f"<tr><td>{a['time_center_s']}</td><td>{box(a['source_R_ohm'])}</td>"
            f"<td>{box(a['source_flux_Wb'])}</td><td>{box(a['predicted_flux_Wb'])} · 重合</td>"
            f"<td>{'负R拒绝' if rejected else '未拒绝'}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>Fig.2b 3/3，Fig.2c 4/4；错号0/7。"
            "四个负R盒全在零以下，现有正电阻MotorParameters拒绝各代表中心，"
            "绝不将负电阻估计量作为真实PMSM参数积分。"
            "图形重合只说明秩亏方向一致，不确认原实际激励或LMS实现。</p>",
            "<h4>6,750原生RK4步：条件稳态与激励破除歧义</h4>",
            f"<p>规定机械300rpm、电角速度{r['conditional_electrical_rad_s']:.6f}rad/s，"
            f"兼容iq={r['conditional_iq_A']:.6f}A，统一有效L=.002433H，"
            "两正R/ψ候选共用固定点电压。规定转速不是原自由机械动力学；"
            "原生电流导数和独立复数闭式解，双网格40/20µs，10ms条件实验，"
            "不是作者83.3µs估算更新时钟。</p>",
            "<table><thead><tr><th>条件</th><th>iq A</th><th>基准所需电压差 V</th>"
            "<th>10ms电流矢量差 A</th><th>细网格独立误差 A</th></tr></thead><tbody>",
        ]
    )
    for label, a in zip(LABELS, r["native_cases"], strict=True):
        err = max(b["fine"]["independent_max_error_A"] for b in a["models"])
        parts.append(
            f"<tr><td>{label}</td><td>{a['conditional_iq_A']:.6f}</td>"
            f"<td>{a['baseline_fixed_point_voltage_difference_V']:.6f}</td>"
            f"<td>{a['terminal_current_difference_A']:.6f}</td><td>{err:.3e}</td></tr>"
        )
    literal = r["literal_nominal_L_negative"]
    parts.extend(
        [
            "</tbody></table>",
            f"<p>字面标称L=.00324H反例，兼容q点所需d电压差"
            f"{literal['expected_d_voltage_difference_V']:.6f}V，"
            "故不能把完整字面参数元组当同一模型。"
            f"条件比在额定400rpm给出iq={r['conditional_iq_at_rated_rpm_A']:.6f}A，"
            "铭牌4A未必同dq幅值约定，不推定额定可达性。"
            "实际作者速度、电流、电压、滤波、LMS增益、原始数据及硬件未知。"
            "不认定原完整科学/硬件复现。</p></div>",
        ]
    )
    return "".join(parts)
