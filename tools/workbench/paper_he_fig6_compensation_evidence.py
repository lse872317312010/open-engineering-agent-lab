"""Private aggregate-only He Fig6 source identifiability evidence."""
# ruff: noqa: E501

import json
from pathlib import Path

from benchmarks import he_fig6_compensation as m
from tools.workbench.paper_lc_evidence import require

DOI = m.DOI
CODE_SHA = "e59b50b945c36e6e23be7f7845d0d1929ae13465814bb50aa8e6917536df4064"
RESULT_SHA = "eb32f4d6e58c5facf12f709e3aa2d628d2934d31ddf1f04d51d5e48b2f3c0d7f"
ENTRY = "benchmarks/he_source_activation.py"
ENTRY_SHA = "1fd88bfa53b35506fcec950729db1444403a575e4dcb31ea496655047df01aad"


def load_he_fig6_compensation_projection(result_path, result_sha, pdf_path, catalog_row):
    require(result_sha == RESULT_SHA, "reviewed He Fig6 result required")
    require(
        type(catalog_row) is dict
        and catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "fixed24"
        and catalog_row.get("input_policy") == "operator_local"
        and catalog_row.get("entrypoint", {}).get("path") == ENTRY
        and catalog_row["entrypoint"].get("sha256") == ENTRY_SHA,
        "canonical He identity differs",
    )
    m.check(pdf_path)
    require(m.sha(Path(m.__file__).read_bytes()) == CODE_SHA, "reviewed He Fig6 benchmark differs")
    p = Path(result_path).absolute()
    require(
        p.resolve() == p and p.is_file() and p.stat().st_size == 19443,
        "exact local He aggregate required",
    )
    raw = p.read_bytes()
    require(m.sha(raw) == RESULT_SHA, "He aggregate digest differs")
    z = json.loads(raw)
    require(
        z["schema"] == "oeal.he-fig6-compensation/1"
        and z["doi"] == DOI
        and z["source_sha256"] == m.PDF_SHA
        and z["image_sha256"] == m.IMAGE_SHA
        and z["rgb_sha256"] == m.RGB_SHA
        and z["core_sha256"] == m.PINS
        and z["code_sha256"] == CODE_SHA
        and z["full_acceptance"] is False
        and z["independent_hardware"] is False,
        "He source scope differs",
    )
    f, n = z["source_fig6"], z["conditional_native"]
    require(
        len(f["rows"]) == 16
        and len(f["coarse_d_axis_visible_step_intervals_s"]) == 10
        and not f["source_pwm_period_figure_known"]
        and n["rank"] == 1
        and n["native_family_holds"] == 72
        and n["negative_holds"] == 24
        and len(n["rows"]) == 24,
        "He figure/native result inventory differs",
    )
    return {"figure": f, "native": n}


def render_local_he_fig6_compensation(p):
    f, n = p["figure"], p["native"]

    def interval(v):
        return f"[{v[0]:.6f}, {v[1]:.6f}]"

    out = [
        '<section class="local-paper-evidence" data-local-evidence="he-fig6-compensation">',
        "<h4>He · Fig6源仿真补偿电压与器件参数不可辨识</h4>",
        "<p>23页原出版物，Fig6上半相A细/粗曲线四电平；Eq10–12固定非零电流符号，定义a=td+ton,b=toff,D=Vce+Vd，K=Vdc(b−a)/(2Tpwm)−D/2。两个半区公共项经三相去均值抵消；电平幅度仅2|K|/3或4|K|/3。原图无电流极性，故只辨识|K|，不辨识K符号、Vdc、死区或压降。</p>",
        f"<p>源PDF <code>{m.PDF_SHA}</code><br>图PNG <code>{m.IMAGE_SHA}</code><br>图RGB <code>{m.RGB_SHA}</code><br>代码 <code>{CODE_SHA}</code><br>结果 <code>{RESULT_SHA}</code></p>",
        "<h5>原图显示级电平区间（V，不是统计置信区间）</h5><table><thead><tr><th>细/粗</th><th>像素护栏</th><th>电平</th><th>|K|推得区间</th></tr></thead><tbody>",
    ]
    for r in f["rows"]:
        out.append(
            f"<tr><td>{r['trace']}</td><td>±{r['guard_pixels']:.0f}</td><td>{interval(r['voltage_interval_v'])}</td><td>{interval(r['K_magnitude_interval_v'])}</td></tr>"
        )
    limits = [q["K_magnitude_overlap_v"] for q in f["overlaps"]]
    extent = [
        min(q[0] for q in f["coarse_d_axis_visible_step_intervals_s"]),
        max(q[1] for q in f["coarse_d_axis_visible_step_intervals_s"]),
    ]
    out += [
        "</tbody></table>",
        f"<p>16项原图电平护栏，窄交集{interval(limits[0])} V，宽{interval(limits[1])} V。下半d轴十段粗线阶梯按其独立0.01s/格标签，显示{interval(extent)} s，与源标注模拟步长1e−4s并不等同；可能来自显示抽稀、坐标或图例约定。上下图刻度不同，不同步计算；不推断作者实际ADC、PWM或硬件采样。</p>",
        "<h5>条件等效族及原生端口对照</h5><table><thead><tr><th>Vdc V</th><th>a µs</th><th>b µs</th><th>D V</th></tr></thead><tbody>",
    ]
    for v in n["parameter_families"]:
        out.append(
            f"<tr><td>{v['vdc']:.0f}</td><td>{v['a'] * 1e6:.6f}</td><td>{v['b'] * 1e6:.6f}</td><td>{v['D']:.3f}</td></tr>"
        )
    rows = n["rows"]

    def mx(k):
        return max(r[k] for r in rows)

    out += [
        "</tbody></table>",
        f"<p>条件a&gt;b,D&gt;0选K={n['conditional_signed_K_v']:.6f} V，例示Tpwm250µs（并非Fig6源PWM），100µs原生固定转速电压保持。500/2000rpm，源额定电机参数条件下72次独立族同端口，终点差{mx('native_max_family_delta_a'):.3e} A；解析独立参考差{mx('native_max_reference_error_a'):.3e} A。24次错相邻符号反例端口差最大{mx('wrong_aperture_voltage_delta_v'):.6f} V，电流差最大{mx('wrong_aperture_current_delta_a'):.6f} A。复合参数雅可比奇异值{n['normalized_two_composite_parameter_singular_values'][0]:.6f}/{n['normalized_two_composite_parameter_singular_values'][1]:.3e}，秩1；不可能仅由此确定两个复合量。</p>",
        "<p>无作者原始电压/电流波形、实际器件参数或FFRLS增益、没有重演原硬件或判定作者错误。此处仅原图显示数值和条件性原生端口，不改变旧源表4/实验启用证据或论文验收状态。</p></section>",
    ]
    return "".join(out)
