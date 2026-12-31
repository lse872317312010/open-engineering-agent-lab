"""Opt-in Indy7 Fig4–5 temperature differential; no replay, source plot or raw data."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.3390/s22249708"
ROOT = Path(__file__).resolve().parents[2]
ROW_SHA = "cfa0c690e6587c7e63e8a81474f10877c9a66256c4522d608eb4236198ba6b2c"
MANIFEST_SHA = "3578e18d0346a8b6e7ae3302ae0286c0d65c8cec6213a7f4399944ab64e02e2c"
PDF_SHA = "5ef1c473926367a753b0c381c8a22fb392dc570d21c8675c17b68e742c23468b"
CODE_SHA = "8bfdcf97c61167db44b85639e99f73712f3057876a3018a908b57a59db6a01b0"
RESULT_SHA = "c0391dc8b43645ce4996c0ddc1ff7646e99c2140f7bc8c2209a11664505edcc1"
RESULT_BYTES = 61763
ENTRY = "benchmarks/indy7_temperature_differential.py"
PINS = {
    "benchmarks/frontier_indy7_friction_audit.py": (
        "258e4bab60c6fdb51cf4f1201a05d456e22d66a9b84c0d50d0d55d4f1e0f6984"
    ),
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
    "benchmarks/frontier_qu_double_position.py": (
        "f5d2995dd5b9b3b5ddc3bcdfc32d18fefea69aa83a62ffd43e4429d413b79917"
    ),
    "benchmarks/track_e/joint.py": (
        "f98752260efc878b76cf4d48e84109dae4a3db4aa1e41c87cf1245d42e43d2d0"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": (
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078"
    ),
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/studies.py": "c0c80073b5129969ac97cd3183b1d0db48ccac006130e5cc3c24a4951c194414",
    "src/oeal/models/__init__.py": (
        "e2b59295bde93e12b922876d581058f3fa578d72234d1a7ee72aa74938fbe57d"
    ),
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
TEMPS = (23, 27, 34, 38, 42, 48, 51)
SPEEDS = (-2.0, -1.0, -0.5, 0.5, 1.0, 2.0)


def _aggregate(r):
    require(
        r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["source_size_bytes"] == 2136116
        and r["runner_sha256"] == CODE_SHA
        and r["dependencies"] == PINS
        and r["runtime"]
        == {
            "numpy": "2.3.5",
            "pymupdf": "1.26.6",
            "pillow": "13.0.0",
            "pdftoppm": "pdftoppm version 26.05.0",
        }
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Indy7 reviewed temperature source or scope differs",
    )
    s = r["summary"]
    n = r["native"]
    d = r["differential"]
    c = r["coefficients"]
    require(
        [a["T_C"] for a in c] == list(TEMPS)
        and s["coefficient_units"] == ["Nm", "s/rad", "dimensionless"]
        and [(a["T_C"], a["v_rad_s"]) for a in d] == [(t, v) for t in TEMPS[1:] for v in SPEEDS]
        and s["raster4"]
        == {"centers_inside_strict": 21, "count": 21, "strict_found": 21, "wider_mask_disjoint": 0}
        and s["raster5"]
        == {"centers_inside_strict": 42, "count": 42, "strict_found": 42, "wider_mask_disjoint": 2}
        and s["differential_cases"] == 36
        and s["overlap_count"] == [8, 12]
        and [sum(a["uncertainty_boxes"][k]["overlaps"] for a in d) for k in (0, 1)] == [8, 12]
        and s["conditional_residual_g_negative"] == 22
        and s["source_fit_odd_symmetry_max_Nm"] < 0.002
        and n["cases"] == 84
        and n["native_bristle_ticks"] == 4200
        and n["native_rk4_steps"] == 4200
        and n["negative_steady_power_cases"] == {"literal": 18, "odd": 0}
        and n["independent_torque_max_Nm"] < 1e-10
        and n["independent_temperature_delta_speed_max_rad_s"] < 1e-10
        and n["independent_z_max_rad"] < 1e-12,
        "Indy7 temperature comparison or negative evidence differs",
    )
    return dict(summary=s, native=n, comparisons=d, coefficients=c)


def load_indy7_temperature_projection(result_path, result_sha, pdf_path, catalog_row, manifest_row):
    require(
        type(catalog_row) is dict
        and document_hash(catalog_row) == ROW_SHA
        and type(manifest_row) is dict
        and document_hash(manifest_row) == MANIFEST_SHA,
        "canonical Indy7 catalog or manifest row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Indy7 aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == RESULT_BYTES and _digest(raw) == RESULT_SHA, "Indy7 aggregate bytes differ")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Indy7 aggregate",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf
        and pdf.is_file()
        and pdf.stat().st_size == 2136116
        and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "exact Indy7 publisher PDF differs",
    )
    for name, digest in (PINS | {ENTRY: CODE_SHA}).items():
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Indy7 exact code pin differs")
    return _aggregate(r)


def _num(v):
    return f"{v:.6f}"


def _box(v):
    return f"[{v[0]:.4f},{v[1]:.4f}]"


def render_local_indy7_temperature(p):
    s, n = p["summary"], p["native"]
    rmse = s["differential_rmse_Nm"]
    parts = [
        '<section class="local-paper-evidence" '
        'data-local-evidence="indy7-temperature-differential">',
        "<h4>Tadese et al. · 图4/5 关节1摩擦温差与 Eq14/15 条件对照</h4>",
        "<p>精确21页CC BY出版PDF；图4/5为论文第8/9页。图4三条蓝色拟合线与21个"
        "红色拟合参数标记；图5七组温度23/27/34/38/42/48/51°C，每组正/负两条彩色"
        "模型拟合线，经图例颜色绑定。未读取图5黑色实验标记、未重构轨迹或原始测量。"
        "图4线取23/51°C两端生成条件仿射系数，保留中间拟合中心和标记对照；"
        "按维度解释 σ₂ 为Nm、σ₃ 为s/rad、σ₄ 为无量纲，非作者逐项明示的单位表。</p>",
        f"<p>源PDF <code>{PDF_SHA}</code><br>运行器 <code>{CODE_SHA}</code><br>"
        f"冻结聚合 <code>{RESULT_SHA}</code></p>",
        "<h5>图4 · 同温度拟合线及标记中心（分别显示，不是原始扭矩测量）</h5>",
        "<table><thead><tr><th>温度 °C</th><th>σ₂ 线/标记 Nm</th>"
        "<th>σ₃ 线/标记 s/rad</th><th>σ₄ 线/标记</th></tr></thead><tbody>",
    ]
    for a in p["coefficients"]:
        parts.append(
            f"<tr><td>{a['T_C']}</td>"
            + "".join(
                f"<td>{_num(x)} / {_num(y)}</td>"
                for x, y in zip(a["source_fit_centers"], a["marker_centers"], strict=True)
            )
            + "</tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>300dpi独立Poppler栅格仅取RGB每通道±2、横向±0.5pt窄条："
            "21/21 图4拟合线中心、42/42 图5模型拟合线选定中心位于相应像素范围内。"
            "放宽颜色到±15时图5有2个深绿色条带出现分离匹配，未用作曲线绑定。"
            "两组确定性纵向±0.5/1pt页面敏感度与窄条显示包络，非置信区间或数据精度。"
            "独立系数矩形保守区间与共享端点64个角点敏感度分别保存；角点并非全局极值证明。</p>",
            "<h5>图5 · 温差配对比较（相同带符号速度，相对于23°C）</h5>",
            "<p>Eq14 σ₂(T)·[1−exp(−|σ₃(T)·v|^σ₄(T))]；Eq15为温度仿射系数。"
            "论文Eq19给出大小形式，若温度不变的Stribeck项g确实共用，则同速度的温差中抵消；"
            "不反推Fc/Fs/vs。Eq14字面为偶函数；另比较有条件的带符号奇延拓，以及图4"
            "标记中心作为替代参数。源图5温差为源模型拟合显示，非真实温差测量。</p>",
            f"<p>36个配对：奇延拓RMSE {rmse['odd']:.6f}Nm，"
            f"标记奇延拓 {rmse['marker_odd']:.6f}Nm，字面偶函数 {rmse['literal']:.6f}Nm。"
            "保守模型/显示盒重叠8/36（±0.5pt）、12/36（±1pt）；"
            f"源模型拟合正负奇对称最大差 {s['source_fit_odd_symmetry_max_Nm']:.6f}Nm。"
            f"条件分解出的共同g残值22/42为负，范围{_box(s['conditional_residual_g_range_Nm'])}Nm；"
            "说明本条件组合不能映射全部源图5，但不裁定作者错误或真实摩擦负值。</p>",
            "<table><thead><tr><th>温度 °C</th><th>速度 rad/s</th><th>源温差 Nm</th>"
            "<th>条件奇延拓 Nm</th><th>标记奇延拓 Nm</th><th>字面偶 Nm</th>"
            "<th>±0.5pt 模型/源盒 Nm</th><th>±1pt盒重叠</th></tr></thead><tbody>",
        ]
    )
    for a in p["comparisons"]:
        b0, b1 = a["uncertainty_boxes"]
        parts.append(
            f"<tr><td>{a['T_C']}</td><td>{a['v_rad_s']:g}</td>"
            f"<td>{_num(a['source_delta_Nm'])}</td><td>{_num(a['odd_delta_Nm'])}</td>"
            f"<td>{_num(a['marker_odd_delta_Nm'])}</td><td>{_num(a['literal_delta_Nm'])}</td>"
            f"<td>{_box(b0['model_conservative'])} / {_box(b0['source'])}</td>"
            f"<td>{'重叠' if b1['overlaps'] else '未重叠'}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><h5>OEAL 条件原生端口审计</h5>",
            "<p>84组条件（7温度×6速度×偶/奇），每组50拍；复用原有编译LuGre bristle "
            "及表2 joint1 σ₀/σ₁，4kHz采样，假设共同g=10Nm，不是源辨识值。"
            "4,200个bristle保持、4,200个joint_rhs/RK4区间；实际植物为归一化"
            "Jm=Jl=1 kg·m²、K=1 Nm/rad、理想扭矩端口。bristle速度外部规定，不是植物反馈；"
            "独立解析线性温差响应共用初态，不是完整Indy7机器人仿真。</p>",
            f"<p>独立扭矩差{n['independent_torque_max_Nm']:.3e}Nm，"
            f"bristle状态差{n['independent_z_max_rad']:.3e}rad，"
            f"温差速度最大差{n['independent_temperature_delta_speed_max_rad_s']:.3e}rad/s；"
            "字面偶分支条件稳态功率18/42为负，奇分支0/42；保留反例，"
            "不能据此推断原控制器符号实现或真实机器不稳定。未获得原始电流/角度/温度日志、"
            "真实动力学、原辨识程序或独立硬件结果。</p></section>",
        ]
    )
    return "".join(parts)
