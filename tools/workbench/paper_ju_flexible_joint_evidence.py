"""Private Ju flexible-joint robot source display and conditional native evidence."""

import json
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/a11110189"
ENTRY = "benchmarks/frontier_ju_flexible_joint.py"
CODE_SHA = "a8f646c0f4da5e17336cbb854bcbb00ffb7715ad49b472b25082f9806ff9825d"
RESULT_SHA = "b41d53b4e4a7c46687cb17086255c599ed7185b2a9757ef638dad8216aca2432"
PDF_SHA = "49f258ac38da805e0bff8a3bce9a79caa214513715e25972995829428deefaba"
PDF_BYTES = 3112839
URL = "https://mdpi-res.com/d_attachment/algorithms/algorithms-11-00189/article_deploy/algorithms-11-00189.pdf"


def load_ju_flexible_joint_projection(result_path, result_sha, pdf_path, catalog_row):
    e = catalog_row.get("entrypoint")
    require(
        catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "frontier_dec30"
        and catalog_row.get("input_policy") == "operator_local"
        and isinstance(e, dict)
        and e.get("path") == ENTRY
        and e.get("module") == "benchmarks.frontier_ju_flexible_joint",
        "Ju flexible joint catalog differs",
    )
    require(
        e.get("sha256") == CODE_SHA == _digest(_file(ROOT, ENTRY).read_bytes()),
        "Ju flexible joint reviewed code differs",
    )
    require(result_sha == RESULT_SHA, "exact Ju aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Ju aggregate bytes differ")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["source_url"] == URL
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Ju reviewed scope differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf
        and pdf.is_file()
        and pdf.stat().st_size == PDF_BYTES
        and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "Ju exact publisher PDF differs",
    )
    rows = r["source_fig5a_peaks"]
    b = r["branch_results"]
    require(
        len(rows) == 8
        and all("predictions" not in a for a in rows[:2])
        and all(set(a["predictions"]) == {"large_inertia", "prior_stiffness"} for a in rows[2:])
        and [(a["branch"], a["held_inside"]) for a in b]
        == [("large_inertia", 5), ("prior_stiffness", 0)]
        and sum(a["native_steps"] + a["fine_steps"] for a in b) == 5100
        and len(r["conditional_inertia_roots_kg_m2"]) == 2
        and r["small_root_second_to_first_excess_ratio"] < 1e-100
        and r["source_second_to_first_excess_ratio"] > 0.8,
        "Ju held comparison or negative evidence differs",
    )
    return dict(report=r, pdf_sha=PDF_SHA, code_sha=CODE_SHA, result_sha=result_sha)


def render_local_ju_flexible_joint(p):
    r = p["report"]
    rows = r["source_fig5a_peaks"]
    jl0, jl1 = r["conditional_inertia_roots_kg_m2"]
    d0, d1 = r["decay_per_s"]
    lo, hi = r["source_fig5b_residual_center_ink_rad_s"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Ju/Zhao/Zhang/Liu 2018 · 柔性关节机器人模态验证</h4>",
        "<p>论文14页，Sec.3参数辨识、Fig.4a/5a/5b。图5a蓝线是作者仿真新估计，"
        "灰线是实验数据。本次只读蓝色仿真峰值，不重构灰色实测或者原始样本。"
        "240dpi图形坐标，排除图例；峰值时标近顶2px再扩±2px，纵向顶点+4至−2px。"
        "仅声明的图形盒，不是统计置信区间。</p><dl>",
        f"<dt>原PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>实验入口 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        f"<p>原文22V、10s、5ms采样、4阶平滑；未给齐CAD惯量、电机常数、减速比与滤波实现。"
        f"图4a蓝线平台 {r['source_motor_plateau_rad_s']:.5f}rad/s 作为关节I恒速输入假设，"
        f"式9 K={r['source_K']:.5f}Nm/rad，C₂={r['source_C2']:.2e} 按扭矩/角速度解释，"
        f"f₂={r['source_F2']:.5f}Nm，关节II正转矩损耗。"
        "不把推断的惯量视为原作者CAD结果。</p>",
        "<h4>双根与第二峰负例</h4>",
        f"<p>前两个峰值时间中心确定周期 {r['calibration_period_s']:.8f}s，"
        f"条件惯量两个正根 {jl0:.6e} / {jl1:.6e}kg·m²，"
        f"衰减 {d0:.6f} / {d1:.6f}s⁻¹。"
        f"显示第二/第一峰超出恒速平台的比值 {r['source_second_to_first_excess_ratio']:.6f}，"
        f"小根预测 {r['small_root_second_to_first_excess_ratio']:.6e}，"
        f"大根 {r['large_root_second_to_first_excess_ratio']:.6f}；"
        "在本恒速条件下小根不能保持第二峰。不是对全部原文模型的唯一辨识。</p>",
        "<table><thead><tr><th>峰</th><th>源时间秒（中心/盒）</th>"
        "<th>蓝线速度 rad/s（中心/盒）</th><th>辨识后 K 条件预测</th>"
        "<th>辨识前 K 同惯量预测</th></tr></thead><tbody>",
    ]
    for i, a in enumerate(rows, 1):
        t0, t1 = a["time_box_s"]
        v0, v1 = a["speed_box_rad_s"]
        vals = []
        for key in ("large_inertia", "prior_stiffness"):
            if "predictions" not in a:
                vals.append("校准" if i == 1 else "周期校准")
            else:
                b = a["predictions"][key]
                vals.append(
                    f"{b['speed_rad_s']:.5f} · " + ("盒内" if b["center_inside_box"] else "未匹配")
                )
        parts.append(
            f"<tr><td>{i}</td><td>{a['time_s']:.5f} [{t0:.5f}, {t1:.5f}]</td>"
            f"<td>{a['speed_rad_s']:.5f} [{v0:.5f}, {v1:.5f}]</td>"
            f"<td>{vals[0]}</td><td>{vals[1]}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>后六个峰值查询使用最近5ms原生时刻，"
            "辨识后刚度5/6匹配，保留一个未匹配；辨识前0/6。"
            "后六峰未参与惯量校准；未联合传播时标、初值、输入与参数不确定性，"
            "仅比较中心预测与图形竖向盒，不是完整算法认证。</p>",
            f"<p>图5b原辨识残差的可见蓝图形范围 {lo:.5f}…{hi:.5f}rad/s；不是本次独立实测残差。</p>",
            "<h4>OEAL 原生负载机械子模型 · 两种网格/独立阻尼正弦参考</h4>",
            "<table><thead><tr><th>条件刚度</th><th>原生5ms步数/误差 rad/s</th>"
            "<th>2.5ms步数/误差 rad/s</th></tr></thead><tbody>",
        ]
    )
    for a in r["branch_results"]:
        parts.append(
            f"<tr><td>{a['stiffness_Nm_rad']:.6f}</td>"
            f"<td>{a['native_steps']} / {a['native_error_rad_s']:.6e}</td>"
            f"<td>{a['fine_steps']} / {a['fine_error_rad_s']:.6e}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>共5100实际RK4区间，使用现有joint_rhs负载端，电机状态不积分，"
            "电机惯量占位值不参与负载动力学。条件等效输出坐标、固定摩擦方向、"
            "初始峰值零加速度。未执行完整驱动器、模糊PID、原实验装置或硬件验收。</p></div>",
        ]
    )
    return "".join(parts)
