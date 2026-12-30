"""Operator-local aggregate projection of the reviewed Long loss diagnostic."""

import json
import math
from pathlib import Path

from benchmarks import frontier_long_regen as long
from tools.workbench.paper_lc_evidence import SHA, _digest, _file, _h, require

DOI = long.DOI
ENTRY = "benchmarks/frontier_long_regen.py"
ROOT = Path(long.__file__).resolve().parents[1]
REVIEWED_RESULT_SHA = "56009bb9a805f65003deafd5878fdcc993b09a3918ebbf3db45e4b03fc7abab3"


def _json(raw):
    def unique(items):
        obj = {}
        for key, value in items:
            require(key not in obj, "duplicate Long JSON key")
            obj[key] = value
        return obj

    obj = json.loads(raw, object_pairs_hook=unique)
    require(
        type(obj) is dict
        and (json.dumps(obj, sort_keys=True, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Long result JSON",
    )
    return obj


def _close(a, b):
    return type(a) in (int, float) and math.isfinite(a) and math.isclose(a, b)


def load_long_regen_projection(result_path, result_sha, source_root, catalog_row):
    """Verify exact source and reviewed aggregate identity without running author code."""
    require(result_sha == REVIEWED_RESULT_SHA, "reviewed Long result identity required")
    entry = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["input_policy"] == "operator_local"
        and catalog_row["intake_cohort"] == "frontier_dec30"
        and entry is not None
        and entry["path"] == ENTRY,
        "catalog does not bind reviewed Long entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(entry["sha256"] == code_sha, "reviewed Long entrypoint bytes differ")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Long aggregate result identity differs")
    r = _json(raw)
    require(
        r["doi"] == DOI
        and r["source"] == long.SOURCE
        and r["dataset"] == long.DATASET
        and r["deposit_version"] == 5
        and r["asset_sha256"] == {n: v[1] for n, v in long.PINS.items()}
        and r["original_closed_loop_acceptance"] is False
        and r["independent_hardware_acceptance"] is False,
        "Long source/run/scope differs",
    )
    source_root = Path(source_root).absolute()
    require(
        source_root.is_dir() and source_root.resolve() == source_root,
        "linked or invalid Long source root",
    )
    long.source_bytes(source_root)
    emf, fit, coast = r["emf"], r["fitting"], r["coast"]
    spin, bench = r["independent_lifted_spin_down"], r["bench_constant_loss"]
    rank, surf = r["structural"], r["scoped_surface"]
    require(
        r["report_checks"]["rows"] == 57
        and fit["rows"] == 25
        and emf["readings"] == 15
        and emf["marks"] == 5
        and _close(emf["kt_Nm_per_A"], emf["slope_V_per_rad_s"] / math.sqrt(2 / 3))
        and _close(emf["psi_Wb"], emf["kt_Nm_per_A"] / (1.5 * long.POLES))
        and fit["direct_nonlinear"]["rmse_W"] < fit["rmse_W"]
        and fit["quadratic_rmse_W"]["dc_current"] < fit["rmse_W"]
        and fit["linearized_correlation"] < -0.99
        and coast["segments"] == 9
        and coast["rmse_N"] < coast["constant_only_rmse_N"]
        and spin["points"] == 264
        and spin["runs"] == len(spin["run_ratios_rad_s"]) == 5
        and _close(spin["ratio_rad_s"], math.fsum(spin["run_ratios_rad_s"]) / 5)
        and bench["locked_p0_W"] == 70
        and len(bench["cutoffs"]) == 2
        and _close(
            bench["mean_p0_W"],
            (sum(x["p0_W"] for x in bench["cutoffs"]) + bench["constant_speed_p0_W"]) / 3,
        ),
        "Long measured summary differs",
    )
    require(
        rank["rank"] == 4
        and len(rank["singular_values"]) == 5
        and rank["singular_values"][-2] > 1
        and 0 <= rank["singular_values"][-1] < 1e-10
        and len(rank["family_max_abs"]) == 6
        and max(rank["family_max_abs"].values()) < 2e-14
        and rank["wrong_conductance_scaling_max_abs"] > 0.3
        and surf["declared_points"] == 2392
        and SHA.fullmatch(surf["model_sha"])
        and surf["compiled_machine_max_abs_W"] == 0
        and surf["expanded_polynomial_max_abs_W"] < 1e-12
        and surf["native_magnetizing_torque_max_abs_Nm"] < 2e-14
        and surf["outside_domain_speeds_per_row"] == 46
        and surf["outside_domain_fixed_deceleration_sign_failures"]
        == {"0.3": 28, "0.4": 12, "0.45": 5},
        "Long source/model/negative summary differs",
    )
    table = surf["table"]
    require(len(table) == 18, "Long source table shape differs")
    brake = [round(x["loss_W"]) for x in table if x["sigma"] == -1]
    motor = [
        round(x["source_motoring_with_drag_shift_W"] - b["loss_W"])
        for b, x in zip(table[::2], table[1::2], strict=True)
    ]
    require(
        brake == [137, 318, 977, 196, 368, 1023, 340, 479, 1114]
        and motor == [14, 46, 94, 14, 49, 101, 9, 51, 116],
        "Long source Table 9 differs",
    )
    # Drop row-level values, raw source, fitted coefficients and sample records.
    return dict(
        result_sha=result_sha,
        code_sha=code_sha,
        source_hashes=r["asset_sha256"],
        emf=emf,
        fit=fit,
        coast=coast,
        spin={k: v for k, v in spin.items() if k != "run_ratios_rad_s"},
        fitted_drag_ratio=r["fitted_drag_ratio_rad_s"],
        bench=dict(
            locked=bench["locked_p0_W"],
            mean=bench["mean_p0_W"],
            constant=bench["constant_speed_p0_W"],
            cutoffs=[x["p0_W"] for x in bench["cutoffs"]],
            offsets=[x["p0_with_speed_offset_delta_W"] for x in bench["cutoffs"]],
        ),
        rank={k: v for k, v in rank.items() if k != "coefficients"},
        surface={k: v for k, v in surf.items() if k != "table"},
        brake=brake,
        motor=motor,
    )


def render_local_long_regen(p):
    """Render only explicitly selected aggregate metrics."""
    f, e, c, s, b, r, u = (
        p[k] for k in ("fit", "emf", "coast", "spin", "bench", "rank", "surface")
    )
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Long 轮毂电机再生制动损耗可辨识性</h4>",
        "<p>核验 13 份原始文件、出版商 VOR PDF 与 Zenodo v5 (CC BY 4.0 数据；MIT 脚本)。"
        "厂家报告是作者转录，并非我们独立实测；其余为作者原始台架读数。"
        "本页仅校验来源和审核汇总，不运行作者脚本、不重新拟合或仿真、不显示原始数据。</p><dl>",
        f"<dt>审核结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>数据 DOI</dt><dd>{_h(long.DATASET)}</dd></dl>",
        "<details><summary>13 个核对的原始文件摘要</summary><dl>",
    ]
    for name, digest in sorted(p["source_hashes"].items()):
        parts.append(f"<dt>{_h(name)}</dt><dd><code>{_h(digest)}</code></dd>")
    parts += [
        "</dl></details><h5>实际来源数据 · 57 厂家行、25 拟合行</h5>",
        "<table><thead><tr><th>固定 70 W 比较</th><th>拖曳 Nm</th><th>Rc Ω</th>"
        "<th>b W/A</th><th>RMSE W</th></tr></thead><tbody>",
    ]
    for label, q in (
        ("原文迭代 NNLS", f),
        ("独立非线性优化", f["direct_nonlinear"]),
        ("电流换算不含拖曳（负对照）", f["no_shaft_drag_current_alternative"]),
    ):
        parts.append(
            f"<tr><td>{_h(label)}</td><td>{q['drag_Nm']:.6f}</td><td>{q['Rc_ohm']:.6f}</td>"
            f"<td>{q['b_W_per_A']:.6f}</td><td>{q['rmse_W']:.6f}</td></tr>"
        )
    parts += [
        "</tbody></table>",
        f"<p>DC 电流二次拟合 RMSE {f['quadratic_rmse_W']['dc_current']:.6f} W，"
        f"轴转矩二次拟合 {f['quadratic_rmse_W']['shaft_torque_current']:.6f} W；"
        f"拖曳与电导的线性化参数相关 {f['linearized_correlation']:.6f}。"
        "拟合误差低不证明损耗机理唯一。</p>",
        "<h5>实际独立来源约束与校准（作者数据，不是独立硬件验证）</h5>",
        f"<p>15 个开路反电势读数 / 5 组：Kt {e['kt_Nm_per_A']:.8f} Nm/A，"
        f"磁链 {e['psi_Wb']:.9f} Wb；误把线 RMS 当相峰值的 Kt "
        f"{e['wrong_line_rms_as_phase_peak_kt']:.8f} Nm/A。</p>",
        f"<p>9 段滑行：截距 {c['intercept_N']:.6f} N，斜率 {c['slope_Ns_per_rad']:.6f} N·s/rad，"
        f"RMSE {c['rmse_N']:.6f} N vs 常数 {c['constant_only_rmse_N']:.6f} N。</p>",
        f"<p>独立举升滑行 5 次 / 264 点：比值 "
        f"{s['ratio_rad_s']:.6f} ± {s['ratio_sd_rad_s']:.6f} rad/s，"
        f"模型拟合比值 {p['fitted_drag_ratio']:.6f} rad/s，最大转速拟合 RMSE "
        f"{s['max_fit_rmse_rpm']:.6f} rpm。模型比值不等于留出实测。</p>",
        f"<p>P0 是作者台架校准：两次切断 {b['cutoffs'][0]:.6f} / {b['cutoffs'][1]:.6f} W，"
        f"恒速 {b['constant']:.6f} W，平均 {b['mean']:.6f} W；原文锁定 {b['locked']:.0f} W。"
        "切断速度 ±0.5 km/h 敏感性 W："
        + "; ".join(", ".join(f"{v:+.3f}" for v in pair) for pair in b["offsets"])
        + "。</p>",
        "<h5>结构可辨识性与 OEAL 稳态条件核查</h5>",
        f"<p>6×5 对数弹性矩阵秩 {r['rank']}；奇异值 "
        + ", ".join(f"{v:.6g}" for v in r["singular_values"])
        + f"。等价缩放 λ=0.5…2，系数异量纲最大数值差 "
        f"{max(r['family_max_abs'].values()):.6g}；"
        f"错误电导指数 {r['wrong_conductance_scaling_max_abs']:.6g}。"
        "Rs 与 Rinv 不能分别辨识。</p>",
        f"<p>{u['declared_points']} 个原文域条件：编译模型独立损耗残差 "
        f"{u['compiled_machine_max_abs_W']:.6g} W，"
        f"多项式残差 {u['expanded_polynomial_max_abs_W']:.6g} W，"
        f"原生磁化转矩残差 {u['native_magnetizing_torque_max_abs_Nm']:.6g} Nm。</p>",
        "<p>原文 Table 9 制动损耗取整 W："
        + ", ".join(map(str, p["brake"]))
        + "；电动拖曳移位与制动差值 W："
        + ", ".join(map(str, p["motor"]))
        + "。仅翻转符号与原文移位分支不同；超出域 0.30/0.40/0.45 m/s² 的"
        "固定减速度符号失效分别 28/46、12/46、5/46。</p>",
        "<p>未重新编译；未独立硬件验证，未验证驱动闭环、相电压、电流物理读数或温度；"
        "不能外推到未验证工况。</p></div>",
    ]
    return "\n".join(parts)
