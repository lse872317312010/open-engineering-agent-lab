"""Private numerical Kircanski classic7.4 Fig13 friction and work supplement."""

import json
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from oeal.ir import document_hash
from oeal.paper_experiments import catalog
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1177/027836499701600207"
HISTORICAL_SHA = "48761015a33baf5a56473d392c2b36082d01d2f6d1593e3b9363eac85fc00fca"
CATALOG_SHA = "e063e90bc1099e95bca489066b23300fc650944eb7ac518176e8ddb80abc0154"
LEGACY = "benchmarks/classic_kircanski_fig14.py"
LEGACY_SHA = "011bcbec7be13540cb98e83b7734b252df46139aef5c5e6ceb5c4b34d6042eea"
CODE = "benchmarks/classic_kircanski_friction_fig13.py"
CODE_SHA = "254f615b92d28c82d54c6945b8c22de7c3f9d229c7cd6f603696d3871f60a93b"
CORE = "src/oeal/multiphysics.py"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
PDF_SHA = "8c6b837c727dfae9ad005ba7f00b4d56cf3e84de5b38713d5d15921b99de76c6"
RESULT_SHA = "9c535365cf13a7784a97990d31232fe7a98796f264afbc4880265bcf964141b5"


def load_kircanski_friction_fig13_projection(result_path, result_sha, pdf_path, catalog_row):
    saved = catalog(doi=DOI)["entries"]
    historical = [a for a in classic_inventory()[0] if a.get("id") == "7.4"]
    require(
        isinstance(catalog_row, dict)
        and len(saved) == 1
        and document_hash(saved[0]) == CATALOG_SHA
        and document_hash(catalog_row) == CATALOG_SHA
        and len(historical) == 1
        and historical[0]["source_artifact_sha256"] == PDF_SHA
        and document_hash(historical[0]) == HISTORICAL_SHA,
        "Kircanski canonical/historical identity differs",
    )
    for name, sha in ((CODE, CODE_SHA), (CORE, CORE_SHA), (LEGACY, LEGACY_SHA)):
        require(
            _digest(_file(ROOT, name).read_bytes()) == sha, "Kircanski reviewed code/core differs"
        )
    require(result_sha == RESULT_SHA, "exact reviewed Kircanski Fig13 aggregate required")
    result = Path(result_path).absolute()
    raw = _file(result.parent, result.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Kircanski Fig13 aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["classic_id"] == "7.4"
        and r["source_sha256"] == PDF_SHA
        and r["source_fig13_axis"] == "rotor angle deg"
        and r["source_prose_x_axis"] == "torque-sensor output"
        and r["source_axis_conflict"] is True
        and r["source_frequency_Hz"] is None
        and r["source_synchronized_velocity"] is False
        and r["source_motor_friction_Nm"] == [0.008, -0.007]
        and r["source_gear_ratio"] == 50.0
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Kircanski reviewed source/scope differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf
        and pdf.is_file()
        and pdf.stat().st_size == 2287736
        and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "Kircanski exact original PDF differs",
    )
    rows = r["source_graph"]
    require(len(rows) == 32, "Kircanski source count differs")
    for region, sign, expected in (
        ("central", 1, 7),
        ("central", -1, 8),
        ("outer", 1, 6),
        ("outer", -1, 8),
    ):
        b = [a for a in rows if a["region"] == region and a["ink_sign"] == sign]
        require(
            len(b) == 8 and sum(a["inside_union"]["reflected"] for a in b) == expected,
            "Kircanski reviewed signed group differs",
        )
    require(
        sum(a["inside_union"]["unreflected"] for a in rows) == 1
        and sum(a["inside_union"]["wrong_N_squared"] for a in rows) == 0
        and [sum(a["conditional_dynamic"][i]["inside_union"] for a in rows) for i in range(3)]
        == [29, 25, 21],
        "Kircanski source comparisons differ",
    )
    runs = r["native_prescribed_work"]
    require(
        [a["frequency_Hz"] for a in runs] == [0.1, 0.5, 1.0]
        and sum(a[q]["native_steps"] for a in runs for q in ("coarse", "fine")) == 7200
        and all(a[q]["actual_fixed_output_work_J"] == 0 for a in runs for q in ("coarse", "fine"))
        and max(a["fine"]["angle_absolute_error_rad"] for a in runs) < 1e-15
        and max(a["fine"]["max_work_absolute_error_J"] for a in runs) < 1e-12,
        "Kircanski prescribed native work differs",
    )
    return dict(
        report=r,
        pdf_sha=PDF_SHA,
        code_sha=CODE_SHA,
        core_sha=CORE_SHA,
        catalog_sha=CATALOG_SHA,
        historical_sha=HISTORICAL_SHA,
        legacy_sha=LEGACY_SHA,
        result_sha=RESULT_SHA,
    )


def render_local_kircanski_friction_fig13(p):
    r = p["report"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Kircanski 1997 经典7.4 · Fig.13 摩擦残差坐标及功补充</h4>",
        "<p>保留Fig.6–9接触斜坡、Fig.11/12刚度/滞回、Fig.14频响、Fig.15/16自由运动证据。"
        "原Fig.13为实测残差显示，不是复原的同步时序或独立新测量。</p><dl>",
        f"<dt>原PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>历史条目 SHA-256</dt><dd><code>{_h(p['historical_sha'])}</code></dd>",
        f"<dt>规范Fig.14条目 SHA-256</dt><dd><code>{_h(p['catalog_sha'])}</code></dd>",
        f"<dt>原Fig.14代码 SHA-256</dt><dd><code>{_h(p['legacy_sha'])}</code></dd>",
        f"<dt>补充代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>原生核心 SHA-256</dt><dd><code>{_h(p['core_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<p>Sec.3.2正文称横轴为转矩传感器输出，Fig.13印刷横轴为Rotor angle [deg]，"
        "两者不一致；保留图示转子角，不擅自改成扭矩。纵轴Nτm−τ [Nm]，"
        "不是电机侧τm−τ/N。Sec.5.1 Eq.25固定输出端、慢速条件下"
        "源电机侧B+=.008Nm、B−=−.007Nm；N=50故等效反射+.4/−.35Nm。"
        "这些参数从同一图估计，下列对照是同图佐证，不是独立留出实验。"
        "曲线没有时间或运动方向标记，墨迹正负区不是已知运动方向，实际速度未知。</p>",
        "<h4>32个源图形符号墨迹区间及反射对照</h4>",
        "<p>原PDF p16/印刷p229，220dpi，16个选定角位置×2正负号区，±3px包络，"
        "网格与曲线可能重合；不是原始样本或统计置信区间。"
        "中央/外侧显示探查不是独立留出；只在角度中心比较。"
        "反射候选29/32，无因子电机残差1/32（近零重合），误用N²转矩0/32。</p>",
        "<table><thead><tr><th>区域/墨迹符号</th><th>角中心°（盒）</th><th>源残差 Nm 盒</th>"
        "<th>正确N反射</th><th>无因子</th><th>误用N²</th></tr></thead><tbody>",
    ]
    for a in r["source_graph"]:
        theta0, theta1 = a["angle_box_deg"]
        lo, hi = a["visible_union_Nm"]
        name = ("中央" if a["region"] == "central" else "外侧") + (
            "·正墨迹" if a["ink_sign"] == 1 else "·负墨迹"
        )
        cells = []
        for key in ("reflected", "unreflected", "wrong_N_squared"):
            cells.append(
                f"{a['predictions_Nm'][key]:.3f} · "
                + ("盒内" if a["inside_union"][key] else "不匹配")
            )
        parts.append(
            f"<tr><td>{name}</td><td>{a['angle_center_deg']:.3f} [{theta0:.3f}, {theta1:.3f}]</td>"
            f"<td>[{lo:.3f}, {hi:.3f}]</td><td>{cells[0]}</td>"
            f"<td>{cells[1]}</td><td>{cells[2]}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table>",
            "<p>中央正/负7/8、8/8；外侧正/负6/8、8/8。三处正墨迹不匹配保留，"
            "不等于作者错误或完整摩擦模型验证。</p>",
            "<h4>条件速度敏感性（不是作者速度）</h4>",
            "<p>后续自由运动的Jmw=8e−6kg·m²、Bmw=.00064N·m·s/rad条件用于"
            "±12°规定转子角周期，0.1/.5/1Hz。候选速度方向按墨迹符号假设，"
            "非原文方向。残差N(J·θddot+B·θdot+B±)，不拟合原文频率。</p>",
            "<table><thead><tr><th>条件频率 Hz</th><th>反射黏性峰值 Nm</th>"
            "<th>反射惯性峰值 Nm</th><th>匹配</th></tr></thead><tbody>",
        ]
    )
    for i, a in enumerate(r["native_prescribed_work"]):
        count = sum(z["conditional_dynamic"][i]["inside_union"] for z in r["source_graph"])
        parts.append(
            f"<tr><td>{a['frequency_Hz']:.1f}</td><td>{a['peak_viscous_reflected_Nm']:.6f}</td>"
            f"<td>{a['peak_inertia_reflected_Nm']:.6f}</td><td>{count}/32</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><h4>7,200原生RK4步：规定运动/反射功</h4>",
            "<p>每半周400/800步在确定反向点分段。"
            "这只是规定角与功的积分，不是独立自由求解原电机/负载动力学。"
            "解析每周期库仑功2A(B+−B−)，黏性功πBA²ω，惯性净功0。"
            "反射等效角θ/N与N·残差配套功相等；N·残差乘未缩放角则50倍高估。"
            "等效角不是实际输出运动，固定输出端实际功为0。</p>",
            "<table><thead><tr><th>Hz</th><th>库仑功 J</th><th>黏性功 J</th>"
            "<th>等效反射功 J</th><th>混用转子角错误功 J</th><th>实际固定输出功 J</th>"
            "</tr></thead><tbody>",
        ]
    )
    for a in r["native_prescribed_work"]:
        b = a["fine"]
        parts.append(
            f"<tr><td>{a['frequency_Hz']:.1f}</td><td>{b['coulomb_work_J']:.9f}</td>"
            f"<td>{b['viscous_work_J']:.9f}</td><td>{b['equivalent_reflected_work_J']:.9f}</td>"
            f"<td>{b['wrong_reflected_torque_rotor_angle_work_J']:.9f}</td>"
            f"<td>{b['actual_fixed_output_work_J']:.0f}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>细网格最大角误差8.33e−17rad、功误差2.63e−14J，"
        "独立解析周期积分；二者量纲分开。"
        "原始时间、速度、电流、同步残差、真实转矩反向轨迹和硬件仍未知。"
        "不证明原完整动力学或硬件实验。</p></div>"
    )
    return "".join(parts)
