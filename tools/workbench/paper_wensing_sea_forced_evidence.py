"""Private additive Wensing SEA exact source equation forced response panel."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/TRO.2016.2640183"
ROW_SHA = "07fe9cee06e9f8b3ebbd8b302a2a5d3b32c7838984768f822fa6560870291bcd"
CATALOG_SHA = "b771e2c91c78086c6f475040fcff8d985d55509001cca8d72a167e6014875504"
PDF_SHA = "839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4"
RESULT_SHA = "403e90017aedda6bea95695df03d0eb114b3a5945553959f5c6406957229f80b"
BENCH_SHA = "474ccb15b00824d001dc3c6d8492440ae09004d03bb70370559c268e815a3a92"
PRIOR_SHA = "515a0cd0ebf72a907bda3f2aee70bad6aa40593b59a81067203919f51bb5d3bc"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
COMPONENT_SHA = "a5cd8b637eccf37aba84153a74f0935a707f84413219dcc3807fe430ae2199aa"
COMPILER_SHA = "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
SPEC_SHA = "1b061ec36bddd9466c3b07f4a06e56d83b8d03afd90427dce3ef4fbd118cf160"
TRANSCRIPT_SHA = "b735dfff64c112323e7531914f79ee33a5abaa0d78c14e62117494ee63d2e041"
PINS = {
    "src/oeal/multiphysics.py": CORE_SHA,
    "benchmarks/classic_paper_components.py": COMPONENT_SHA,
    "src/oeal/algorithm_model.py": COMPILER_SHA,
    "examples/paper/classic_wensing.json": SPEC_SHA,
    "examples/paper/classic_wensing.md": TRANSCRIPT_SHA,
}


def load_wensing_sea_forced_projection(
    result_path, result_sha, pdf_path, historical_row, catalog_row
):
    require(
        isinstance(historical_row, dict)
        and historical_row.get("id") == "8.2"
        and document_hash(historical_row) == ROW_SHA
        and historical_row.get("source_artifact_sha256") == PDF_SHA
        and isinstance(catalog_row, dict)
        and document_hash(catalog_row) == CATALOG_SHA,
        "Wensing canonical classic8.2 identities differ",
    )
    require(result_sha == RESULT_SHA, "reviewed Wensing SEA aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Wensing SEA aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["source_pdf_sha256"] == PDF_SHA
        and r["benchmark_sha256"] == BENCH_SHA
        and r["code_pins"] == PINS
        and r["source_fig4_is_model_not_measurement"] is True
        and r["source_input_torque_waveform_unknown"] is True
        and r["source_actual_clock_unknown"] is True
        and r["source_experimental_step_not_reproduced"] is True
        and r["scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Wensing SEA scope differs",
    )
    for name, digest in (
        ("benchmarks/classic_wensing_sea_forced.py", BENCH_SHA),
        ("benchmarks/classic_wensing_unilateral.py", PRIOR_SHA),
        *PINS.items(),
    ):
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Wensing reviewed code differs")
    p = Path(pdf_path).absolute()
    # Exact source proof has a separate fixed byte bound (larger than JSON limit).
    require(
        p.is_file() and p.resolve() == p and p.stat().st_size == 4871537,
        "Wensing exact unlinked author proof required",
    )
    pdf = p.read_bytes()
    require(
        len(pdf) == 4871537 and pdf.startswith(b"%PDF-") and _digest(pdf) == PDF_SHA,
        "Wensing exact author proof bytes differ",
    )
    return r


def render_local_wensing_sea_forced(r):
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Wensing 2017 经典8.2 · SEA 扭矩－力动态端口</h4>",
        "<p>Fig.2(b)/Fig.4 Eq.14–20 三自由度源模型；保留既有 Fig.3 单边接触、"
        "Fig.11 真实阶跃图与 Fig.13–15 力跟踪图。Fig.4 原本是数值模型，不是实测。"
        "源参数 mb=32kg、ml=3kg、I=.01kg·m²、r=.1m、ki=1e6N/m；"
        "增量重力平衡、线性附着弹簧、无阻尼，非真实腿轨迹。</p><dl>",
    ]
    for label, sha in (
        ("经典历史条目", ROW_SHA),
        ("原目录项", CATALOG_SHA),
        ("作者PDF", PDF_SHA),
        ("补充代码", BENCH_SHA),
        ("核心", CORE_SHA),
        ("原生编译器", COMPILER_SHA),
        ("聚合结果", RESULT_SHA),
    ):
        parts.append(f"<dt>{label} SHA-256</dt><dd><code>{_h(sha)}</code></dd>")
    parts.append(
        "</dl><p>源 Eq16 的力传递消去零模态，但不能忽略零模态运动。"
        "z=[−r,1,1]，Kz≈0、Jz=0，zᵀS=1；电机端口施加扭矩时，"
        "独立核对 zᵀHq̇ 与扭矩积分。DC 比值不是无阻尼阶跃的稳定终值。"
        f"源刚性频率 {r['source_printed_rigid_frequency_Hz']}Hz，计算 "
        f"{r['computed_rigid_frequency_Hz']:.5f}Hz（严格0.1Hz门保留失败）；"
        "源 ks=70 低频13.5Hz，计算13.47421Hz。非作者错误结论。</p>"
    )
    parts.append(
        "<table><thead><tr><th>ks Nm/rad</th><th>Eq16 双频 Hz</th>"
        "<th>独立模态误差 Hz</th><th>1/4低频周期 s</th>"
        "<th>SEA/刚性假设力 N</th></tr></thead><tbody>"
    )
    for row in r["rows"]:
        f = row["source_eq16_frequency_Hz"]
        parts.append(
            f"<tr><td>{row['ks_Nm_rad']:g}</td><td>{f[0]:.5f}/{f[1]:.5f}</td>"
            f"<td>{row['independent_modal_error_Hz']:.6g}</td>"
            f"<td>{row['rigid_quarter_SEA_period_s']:.5f}</td>"
            f"<td>{row['sea_force_at_quarter_period_N']:.5f}/"
            f"{row['rigid_force_at_quarter_period_N']:.5f}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>以下 1Nm 阶跃和半低频正弦为声明的独立条件，"
        "不是作者实际命令或时钟；两低频周期、每高频周期至少80/160拍。</p>"
    )
    parts.append(
        "<table><thead><tr><th>ks/命令</th><th>步数</th>"
        "<th>独立 Eq16 最大力差 N</th><th>能量－功残差 J</th>"
        "<th>零模态动量残差 Nm·s</th><th>零模态坐标峰值 rad</th></tr></thead><tbody>"
    )
    for row in r["rows"]:
        for rr in row["runs"]:
            name = {"step": "阶跃", "sine": "正弦"}[rr["command"]]
            parts.append(
                f"<tr><td>{row['ks_Nm_rad']:g}/{name}</td><td>{rr['steps']}</td>"
                f"<td>{rr['independent_eq16_max_error_N']:.6g}</td>"
                f"<td>{rr['energy_balance_max_error_J']:.6g}</td>"
                f"<td>{rr['zero_mode_momentum_error_Nm_s']:.6g}</td>"
                f"<td>{rr['max_zero_mode_coordinate_rad']:.6g}</td></tr>"
            )
    parts.append("</tbody></table>")
    wrong = r["wrong_spring_output_port"]
    neg = r["negative_motor_torque"]
    total = sum(x["steps"] for a in r["rows"] for x in a["runs"]) + wrong["steps"] + neg["steps"]
    parts.append(
        f"<p>共 {total} 原生步。错误将扭矩加在弹簧输出端 θ 而非 θm："
        f"力偏差 {wrong['independent_eq16_max_error_N']:.5f}N，"
        f"能量平衡残差仍仅 {wrong['energy_balance_max_error_J']:.6g}J。"
        "能量守恒不足以证明端口正确。"
        f"反向电机扭矩条件力差 {neg['independent_eq16_max_error_N']:.6g}N，符号保留。"
        "零模态运动仅为简化模型坐标，非真实关节行程。未复现作者实际控制器、"
        "9Hz LQR、硬件、真实接触或安全验收。</p></div>"
    )
    return "".join(parts)
