"""Private additive Gier S6 author-reference feasibility summary."""

import hashlib
import json
import zipfile
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/en17236096"
CATALOG_SHA = "99047d79c3af18a2b409bbbe21b7c2830df5f408f131f6d1d1da8e161184764f"
PDF_SHA = "4b31229e5f03aeffc8551ce7b7360a96d178d5d27f0b487a94e32a8aed7e2763"
FEM_SHA = "d1d1df8c2da700e2536567fbd2ea1d05bb8bba72e7dead7308c66ad37589b35a"
S5_SHA = "cced6502d091bf78ba86174d52239891008760cd7d9ebd1632a96f3a7c0ac588"
S6_SHA = "789838fff35b5c2c9881d8146702db466fa6339535930f7381636396ab54cfa8"
RESULT_SHA = "af56f87b46b3cea7e3169f54f9fa3b56e5c53baaa23bc131120d52dae7d9651c"
BENCH_SHA = "8bf4862c18c1a736312aeaaee378854095b937851a021e2b8e89efa9eb387a12"
PRIOR_SHA = "5becb17788c98ddef701defde40bb40a37b67d86efd710ab60df7a2239808e01"
FEM_CODE = "90058b8fe25cc26e5e93e2c22432a3c78ab9ba9654346810a324c4d6e54b1270"
SOURCE_CODE = "b9bb3a39f50321f62a8d5396e3674604af86a162f8d2f4b3eb55e51372dd4575"
COMPILER = "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
CORE = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
PAPER_SOURCE_SHA = "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078"
PINS = {
    "benchmarks/gier_fem_reference.py": FEM_CODE,
    "examples/paper/gier_fem_reference.md": SOURCE_CODE,
    "src/oeal/algorithm_model.py": COMPILER,
    "src/oeal/multiphysics.py": CORE,
    "src/oeal/paper_source.py": PAPER_SOURCE_SHA,
}


def exact_source(path, size, sha):
    p = Path(path).absolute()
    require(
        p.is_file() and p.resolve() == p and p.stat().st_size == size,
        "Gier exact unlinked source path/size differs",
    )
    h = hashlib.sha256()
    with p.open("rb") as f:
        for c in iter(lambda: f.read(1024 * 1024), b""):
            h.update(c)
    require(h.hexdigest() == sha, "Gier exact source bytes differ")
    return p


def load_gier_s6_projection(result_path, result_sha, pdf_path, companion_path, catalog_row):
    require(
        isinstance(catalog_row, dict) and document_hash(catalog_row) == CATALOG_SHA,
        "Gier canonical fixed24 catalog identity differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Gier S6 aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Gier S6 aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["companion_doi"] == "10.3390/en17194796"
        and r["source_pdf_sha256"] == PDF_SHA
        and r["companion_archive_sha256"] == FEM_SHA
        and r["S5_sha256"] == S5_SHA
        and r["S6_sha256"] == S6_SHA
        and r["benchmark_sha256"] == BENCH_SHA
        and r["code_pins"] == PINS
        and r["source_companion_pdf_binary_not_pinned"] is True
        and r["source_S6_not_measured"] is True
        and r["source_optimizer_reproduced"] is False
        and r["scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Gier S6 reviewed scope differs",
    )
    for name, digest in (
        ("benchmarks/gier_s6_feasibility.py", BENCH_SHA),
        ("benchmarks/gier_eq13_resistance.py", PRIOR_SHA),
        *PINS.items(),
    ):
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Gier reviewed code differs")
    p = exact_source(pdf_path, 3863038, PDF_SHA)
    with p.open("rb") as f:
        require(f.read(5) == b"%PDF-", "Gier target PDF magic differs")
    z = exact_source(companion_path, 9556860, FEM_SHA)
    with zipfile.ZipFile(z) as f:
        for name, size, sha in (("File S5.xlsx", 299216, S5_SHA), ("File S6.xlsx", 200442, S6_SHA)):
            info = f.getinfo(name)
            require(
                info.file_size == size and _digest(f.read(info)) == sha,
                "Gier exact workbook member differs",
            )
    return r


def render_local_gier_s6(r):
    t = r["total"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Gier 固定24 C组 · 伴随论文 S6 电流/电压参考可行性</h4>",
        "<p>既有 Eq13 2084实测、S5 微分磁链、Fig.16 时序和四象限证据保留。"
        "S6 是伴随 DOI10.3390/en17194796 作者无损模型 MTPC/弱磁参考表，非实测、非新论文。"
        "伴随来源为官方在线正文与确切补充 ZIP，未绑定伴随 PDF 二进制；"
        "目标 PDF、S5/S6、代码均绑定。</p><dl>",
    ]
    for label, sha in (
        ("原目录项", CATALOG_SHA),
        ("目标PDF", PDF_SHA),
        ("伴随ZIP", FEM_SHA),
        ("S5", S5_SHA),
        ("S6", S6_SHA),
        ("补充代码", BENCH_SHA),
        ("核心", CORE),
        ("聚合结果", RESULT_SHA),
    ):
        parts.append(f"<dt>{label} SHA-256</dt><dd><code>{_h(sha)}</code></dd>")
    parts.append(
        "</dl><p>p=4，绕组相电阻43.6mΩ，电流峰值250A，600V母线，"
        "SVPWM 相电压峰值346.41016V。S6 171转速×88扭矩标签，"
        f"源 {r['source_rows']} 条、有效 {t['rows']} 条；"
        "两处非有限电流拒绝："
    )
    parts.append(
        " / ".join(f"{x['speed_rpm']}rpm/{x['target_label_Nm']:g}Nm" for x in r["excluded"])
    )
    parts.append(
        f"。{t['saturated_request_count']} 个标签高于源 Tmax；"
        f"原标签最大差 {t['raw_label_error_Nm']['max']:.5f}Nm，"
        f"条件 min(标签,Tmax) 最大差 {t['clamped_label_error_Nm']['max']:.6f}Nm、"
        f"RMS {t['clamped_label_error_Nm']['rms']:.6f}Nm。"
        "非作者优化器索引恢复。S5 扭矩表与磁链恒等式最大差 "
        f"{t['S5_torque_identity_max_error_Nm']:.6f}Nm。</p>"
    )
    parts.append(
        f"<p>全域已编译扭矩和独立恒等式最大差 {t['compiled_error_Nm']['max']:.6g}Nm，"
        f"稳态代数电流导数残差 {t['compiled_equilibrium_residual_A_s']['max']:.6g}A/s；"
        "代数可解不等于电压可行。1e−8 数值容差下电流超限 "
        f"{t['current_strict_over_limit_count']} 条，电压超限 "
        f"{t['voltage_strict_over_limit_count']} 条（&gt;0.1V "
        f"{t['voltage_over_limit_0p1V_count']}，&gt;1V "
        f"{t['voltage_over_limit_1V_count']}）。"
        f"错用机械角速度隐藏 {t['false_voltage_feasible_mechanical_speed_count']} 条；"
        f"使用目标辨识等效73mΩ超限 {t['target_equivalent_R_over_limit_count']} 条，"
        f"将峰值误当 RMS 导致超电流 {t['wrong_peak_as_rms_over_current_count']} 条。"
        "保留插值与源优化器差异，不归责作者。</p>"
    )
    parts.append(
        "<table><thead><tr><th>转速 rpm</th><th>有效数</th><th>超过Tmax标签</th>"
        "<th>扭矩最大差 Nm</th><th>电压超限</th><th>最大电压 V</th></tr>"
        "</thead><tbody>"
    )
    for g in r["speed_groups"]:
        m = g["metrics"]
        lo, hi = g["speed_range_rpm"]
        parts.append(
            f"<tr><td>{lo}…{hi}</td><td>{m['rows']}</td><td>{m['saturated_request_count']}</td>"
            f"<td>{m['clamped_label_error_Nm']['max']:.6f}</td>"
            f"<td>{m['voltage_strict_over_limit_count']}</td>"
            f"<td>{m['voltage_peak_max_V']:.5f}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>源 S6 最大扭矩 "
        f"{r['source_Tmax_max_Nm']:.5f}Nm、最大机械功率 {r['source_max_power_kW']:.5f}kW；"
        f"S5 q=0 特征电流 {r['computed_characteristic_current_A']:.6f}A vs 印刷97.35A。"
        "有限 2A/1A 网格为同一插值模型下可行采样下界，不是全局最优证明。</p>"
    )
    parts.append(
        "<table><thead><tr><th>rpm</th><th>源 Tmax Nm</th><th>最后源对计算 Nm</th>"
        "<th>2A/1A 采样可行最大 Nm</th></tr></thead><tbody>"
    )
    for row in r["finite_sampled_search"]:
        a, b = row["finite_grid"]
        parts.append(
            f"<tr><td>{row['speed_rpm']}</td><td>{row['source_Tmax_Nm']:.5f}</td>"
            f"<td>{row['computed_at_last_source_pair_Nm']:.5f}</td>"
            f"<td>{a['max_sampled_torque_Nm']:.5f}/{b['max_sampled_torque_Nm']:.5f}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>最差电压与零速可行对：条件100µs 固定 dq 电压圆限幅，"
        "2拍原生/4拍独立矩阵参考；并非源实际PWM或时钟。</p>"
    )
    for q in r["local_dq_voltage_clamp_probes"]:
        a, b = q["current_change_A"]
        parts.append(
            f"<p>{q['speed_rpm']}rpm/{q['target_label_Nm']:g}Nm："
            f"{q['original_voltage_V']:.5f}→{q['applied_voltage_V']:.5f}V，"
            f"电流变化 [{a:+.6f},{b:+.6f}]A，独立差 {q['independent_difference_A']:.6g}A。</p>"
        )
    parts.append("<p>未复现作者 MATLAB 优化器、动态实测或硬件；S7–S9 有损数据不混入。</p></div>")
    return "".join(parts)
