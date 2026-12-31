"""Opt-in Ju Figs8–10 and normalized fuzzy rule evidence; no graph, replay or raw samples."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/a11110189"
ROW_SHA = "f4d4b024a86e7135c71b6b71e3289e2af214278aa15c3f7dc4f9e382e606bcd9"
MANIFEST_SHA = "6e3f46054fbd16b46ec24ae8977dfecbe25700a0477309006edaef4e0d34bc0f"
PDF_SHA = "49f258ac38da805e0bff8a3bce9a79caa214513715e25972995829428deefaba"
CODE_SHA = "7a1629743271de8c4a2e9b8339802cd7fe667df572b06392ac4885941a36d5f1"
RESULT_SHA = "754284bf8723d1c7c40822ee569aae9cfa144da1f330f3892fa0cb3673ad6217"
RESULT_BYTES = 17617
ENTRY = "benchmarks/ju_fuzzy_pid_scope.py"
PINS = {
    "benchmarks/qu_source_feedforward.py": (
        "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f"
    ),
    "benchmarks/frontier_qu_double_position.py": (
        "f5d2995dd5b9b3b5ddc3bcdfc32d18fefea69aa83a62ffd43e4429d413b79917"
    ),
    "benchmarks/frontier_ju_flexible_joint.py": (
        "a8f646c0f4da5e17336cbb854bcbb00ffb7715ad49b472b25082f9806ff9825d"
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
    "src/oeal/models/__init__.py": (
        "e2b59295bde93e12b922876d581058f3fa578d72234d1a7ee72aa74938fbe57d"
    ),
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/studies.py": "c0c80073b5129969ac97cd3183b1d0db48ccac006130e5cc3c24a4951c194414",
}
LABELS = {
    "8b_fuzzy": "图8b · 模糊 PID 仿真",
    "8b_fixed": "图8b · 常规 PID 仿真",
    "9a_fuzzy": "图9a · 阶跃/模糊",
    "9a_fixed": "图9a · 阶跃/常规",
    "9b_fuzzy": "图9b · 噪声/模糊",
    "9b_fixed": "图9b · 噪声/常规",
    "10_fuzzy": "图10 · 作者实验显示",
}
MODES = {"fixed": "固定", "fuzzy": "模糊", "transpose": "行列转置负例", "reversed": "反符号负例"}


def _aggregate(r):
    require(
        r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["source_size_bytes"] == 3112839
        and r["runner_sha256"] == CODE_SHA
        and r["dependencies"] == PINS
        and r["runtime"]
        == {
            "numpy": "2.3.5",
            "pillow": "13.0.0",
            "pdftoppm": "pdftoppm version 26.05.0",
            "pymupdf": "1.26.6",
        }
        and r["prior_fig5_calibration_native_steps"] == 5100
        and r["source_target_deg_s"] == 2000
        and r["source_noise_psd_height"] == 0.4
        and r["source_psd_units_bandwidth_epoch_unknown"] is True
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Ju reviewed source or runtime scope differs",
    )
    rules = r["rules"]
    require(
        rules["center_cases"] == 49
        and rules["center_error"] == 0
        and rules["overlap_cases"] == 169
        and rules["independent_error"] < 1e-12
        and rules["grouped_max_difference"] > 0.4
        and rules["sigma_difference"] > 0.4
        and rules["transposed_difference"] > 4,
        "Ju normalized rule evidence differs",
    )
    display = r["display"]
    b = r["conditional_native"]
    require(
        [row["figure"] for row in display] == list(LABELS)
        and [row["band_deg_s"] for row in display] == [100, 100, 40, 40, 10, 10, 100]
        and [(row["mode"], row["substeps"]) for row in b]
        == [(mode, n) for mode in MODES for n in (8, 16)]
        and all(
            row["ticks"] == 1200
            and row["right_censored"] is True
            and row["last_outside_after_step_s"] == 4
            and row["stop"] is None
            for row in b[:6]
        )
        and all(
            row["ticks"] == 244
            and row["right_censored"] is False
            and row["last_outside_after_step_s"] is None
            and row["stop"] == "nonfinite_or_speed_domain"
            for row in b[6:]
        )
        and sum(row["native_steps"] for row in b) == 92256
        and all(row["parity_speed_rad_s"] < 1e-8 and row["parity_angle_rad"] < 1e-8 for row in b),
        "Ju display/negative evidence differs",
    )
    embedded = r["embedded_display_sensitivity"]
    hull = r["display_method_hulls"]
    require(
        [a["figure"] for a in embedded] == list(LABELS)
        and [a["xref"] for a in embedded] == [520, 520, 548, 548, 548, 548, 580]
        and [a["figure"] for a in hull] == list(LABELS)
        and embedded[-1]["last_possible_visible_outside_elapsed_s"][0] > 8.7
        and display[-1]["last_possible_visible_outside_elapsed_s"][1] < 0.65
        and hull[-1]["last_possible_visible_outside_elapsed_s"][1] > 8.76
        and embedded[0]["last_possible_visible_outside_elapsed_s"][1] > 0.53
        and embedded[3]["last_possible_visible_outside_elapsed_s"][1] > 0.43,
        "Ju embedded-graphics sensitivity differs",
    )
    return dict(display=display, embedded=embedded, hull=hull, rules=rules, branches=b)


def load_ju_fuzzy_projection(result_path, result_sha, pdf_path, catalog_row, manifest_row):
    require(
        type(catalog_row) is dict
        and document_hash(catalog_row) == ROW_SHA
        and type(manifest_row) is dict
        and document_hash(manifest_row) == MANIFEST_SHA,
        "canonical Ju catalog or manifest row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Ju aggregate required")
    p = Path(result_path).absolute()
    data = _file(p.parent, p.name).read_bytes()
    require(len(data) == RESULT_BYTES and _digest(data) == RESULT_SHA, "Ju aggregate bytes differ")
    r = json.loads(data)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == data,
        "noncanonical Ju aggregate",
    )
    p = Path(pdf_path).absolute()
    require(
        p.resolve() == p
        and p.is_file()
        and p.stat().st_size == 3112839
        and _digest(_file(p.parent, p.name).read_bytes()) == PDF_SHA,
        "exact Ju publisher PDF differs",
    )
    for name, digest in (PINS | {ENTRY: CODE_SHA}).items():
        require(
            _digest(_file(ROOT, name).read_bytes()) == digest, "Ju exact code dependency differs"
        )
    return _aggregate(r)


def _interval(v):
    return "无可识别值" if v is None else f"[{v[0]:.5f}, {v[1]:.5f}]"


def render_local_ju_fuzzy(p):
    rules = p["rules"]
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="ju-fuzzy-pid-scope">',
        "<h4>Ju et al. · 49 条模糊 PID 规则、图8–10显示和条件化原生负例</h4>",
        "<p>精确14页出版版。原目标 2000°/s = 34.906585 rad/s；表1 行为误差变化率，"
        "列为误差，三个输出为 ΔKp、ΔKi、ΔKd。式22为49个输出中心的高度加权平均。"
        "图7两端高斯、中间三角；中心已知，但高斯宽度及归一化到物理量的比例未明确。"
        "σ=0.425 与0.5是条件宽度，非原控制器参数；比较逐规则与按输出中心取最大高度，"
        "保留行列转置负例。</p>",
        f"<p>源 PDF <code>{PDF_SHA}</code><br>运行器 <code>{CODE_SHA}</code><br>"
        f"冻结聚合 <code>{RESULT_SHA}</code></p>",
        f"<p>49/49 单热中心精确通过；169 个重叠条件独立误差 "
        f"{rules['independent_error']:.3e}；聚合方式差 {rules['grouped_max_difference']:.6f}，"
        f"宽度差 {rules['sigma_difference']:.6f}，转置差 {rules['transposed_difference']:.6f}。"
        "以上为无量纲规则输出的最大差，不是实际 Kp/Ki/Kd 或硬件误差。</p>",
        "<h5>原文可见图形证据 · 仅显示聚合区间</h5>",
        "<p>原文 Sec.5：2s 阶跃扰动，常规约1.8s、模糊约0.6s恢复；白噪声 PSD 高度0.4，"
        "常规约1.5s、模糊约0.6s调整；图10 原作者装置约0.5s，无超调为图注措辞。"
        "作者恢复判据、阶跃幅度和注入端、PSD 单位/带宽/随机种子未齐。"
        "本表仅为180dpi渲染的可见笔画，±3px 确定性显示盒，不能填补虚线、叠盖或被裁剪区间；"
        "图9b只取第一段 2s 至下一次变化前。"
        "最后可见越界时刻不是已证明的收敛时间，不是源统计置信区间。"
        "图10有可见纹波，高于目标的显示笔画不等于已验证的真实硬件超调。</p>",
        "<table><thead><tr><th>显示</th><th>最高/最低 (°/s)</th><th>可见列/裁剪列</th>"
        "<th>带宽 (±°/s)</th><th>最后确定越界相对秒</th><th>最后可能越界相对秒</th>"
        "</tr></thead><tbody>",
    ]
    for a in p["display"]:
        parts.append(
            f"<tr><td>{LABELS[a['figure']]}</td>"
            f"<td>{_interval(a['visible_max_interval_deg_s'])} / "
            f"{_interval(a['visible_min_interval_deg_s'])}</td>"
            f"<td>{a['ink_columns']}/{a['crop_columns']}</td><td>{a['band_deg_s']}</td>"
            f"<td>{_interval(a['last_certain_visible_outside_elapsed_s'])}</td>"
            f"<td>{_interval(a['last_possible_visible_outside_elapsed_s'])}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><h5>原始内嵌 RGB 灵敏度（不是新增曲线或实测样本）</h5>",
            "<p>对原始嵌入像素中心映射到同一页面坐标，使用同一裁剪、颜色阈值和±3等效页面像素。"
            "图10 180dpi 可能越界盒只至约0.64s；原嵌入像素却在8.734264s附近出现可选"
            "颜色笔画，故不能据渲染图证明后续全程在带内，亦不能直接认定该像素为真实响应样本。"
            "原作者约0.5s是独立的文字/图注说法；以下两方法区间包络不是源收敛保证。</p>",
            "<table><thead><tr><th>显示</th><th>原嵌入最高/最低 °/s</th>"
            "<th>嵌入最后确定越界秒</th><th>嵌入最后可能越界秒</th>"
            "<th>两方法可能越界区间包络秒</th></tr></thead><tbody>",
        ]
    )
    for a, h in zip(p["embedded"], p["hull"], strict=True):
        parts.append(
            f"<tr><td>{LABELS[a['figure']]}</td>"
            f"<td>{_interval(a['visible_max_interval_deg_s'])} / "
            f"{_interval(a['visible_min_interval_deg_s'])}</td>"
            f"<td>{_interval(a['last_certain_visible_outside_elapsed_s'])}</td>"
            f"<td>{_interval(a['last_possible_visible_outside_elapsed_s'])}</td>"
            f"<td>{_interval(h['last_possible_visible_outside_elapsed_s'])}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><h5>独立条件原生实验 · 理想扭矩端口而非电压控制器</h5>",
            "<p>使用 OEAL joint_rhs/RK4，图5大根条件 Jm=Jl=1.607279e−5kg·m²；"
            "小根并非唯一辨识，未将任何根当作作者真实 CAD 惯量。"
            "C1/C2为粘性假设，K沿用辨识后值；省略库仑摩擦、电机电压电流、限幅及真实扰动。"
            "5ms来自辨识实验而非已知控制器时钟。固定基础增益 [1,1,0.05]，"
            "条件调整尺度 [.1,.1,.01]，扭矩尺度(C1+C2)×目标；误差×3、误差率×.05，"
            "限制到±3；2s加入0.1尺度扭矩阶跃，不模拟白噪声。"
            "基线、规则调度、转置、反符号各两网格，总92,256新原生细分（另有5,100既有图5校准步骤，未计入）；"
            "独立缩放增广矩阵指数接收相同原生发出的持有扭矩，非独立控制器演化。未针对作者恢复时间调参。</p>",
            "<table><thead><tr><th>分支</th><th>每拍细分/累计步数</th><th>峰值 rad/s</th>"
            "<th>结局</th><th>独立速度误差 rad/s</th><th>独立角度误差 rad</th>"
            "</tr></thead><tbody>",
        ]
    )
    for a in p["branches"]:
        status = "反符号域拒绝，1.22s" if a["stop"] else "4s 仍有越界（右删失）"
        parts.append(
            f"<tr><td>{MODES[a['mode']]}</td><td>{a['substeps']}/{a['native_steps']}</td>"
            f"<td>{a['peak_rad_s']:.6f}</td><td>{status}</td>"
            f"<td>{a['parity_speed_rad_s']:.3e}</td><td>{a['parity_angle_rad']:.3e}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>本条件模糊分支峰值较固定分支更高，6个正向分支在阶跃后观察终点"
        "仍超出±2%带；不匹配原文恢复时间，保留负结果。不是作者算法错误或实机不稳定的证据。"
        "未执行真实DC驱动、原始噪声、作者控制器或独立硬件实验。"
        "不改变原条目的科学验收状态。</p></section>"
    )
    return "".join(parts)
