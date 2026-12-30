"""Colgate passive-surrogate supplementary display; no source file or execution."""

import math
from pathlib import Path

from tools.workbench.paper_lc_evidence import _h, require
from tools.workbench.paper_wave34_derived import bars, exact_result, near, number, pins

DOI = "10.1109/robot.1994.351077"
ROOT = Path(__file__).resolve().parents[2]
ENTRY = "benchmarks/classic_colgate_figure4.py"
CODE = "benchmarks/classic_colgate_unilateral.py"
SOURCE_SHA = "7d49a321b762d768ce32530d3a62813fcbbdb9b18e31ae7631dbcf0d050c0ee2"
REVIEWED_RESULT_SHA = "cd5b414741bbdce42be672e5d7349a1d2ba729f0bde7efee65ef838097ab7fcb"
CODE_SHA = "8d82ed53dd14053117794ec38fa323233b97ee6dfc58a19b691d21f9e648ca61"
ENTRY_SHA = "a7778bad00d25bf6dddbaecc15e2fd81e3c7a82a3389fa874fedaa7a3972b5d5"
PINS = {
    CODE: CODE_SHA,
    ENTRY: ENTRY_SHA,
    "benchmarks/classic_paper_components.py": (
        "a5cd8b637eccf37aba84153a74f0935a"
        "707f84413219dcc3807fe430ae2199aa"
    ),
    "examples/paper/classic_colgate.json": (
        "0ea25c5bf3582f7974b008b51cf25d3e"
        "f7288f6d0c4cb73830f7a4e0df3f115e"
    ),
    "examples/paper/classic_colgate_slow.json": (
        "58c5acbadf2478d21b25d36e7f53fe2f"
        "d296609d4f1333d58235826c12fa6b42"
    ),
    "examples/paper/classic_colgate.md": (
        "ad57bf29b396cafb95052bb9dcfb7016"
        "614e9c7425a20d4afd603898b70c8d49"
    ),
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82"
        "e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}


def _bind(row):
    e, ref = row.get("entrypoint"), row.get("cohort_ref")
    require(
        row.get("doi") == DOI
        and row.get("input_policy") == "operator_local"
        and row.get("intake_cohort") == "classic36"
        and isinstance(e, dict)
        and e.get("path") == ENTRY
        and e.get("module") == "benchmarks.classic_colgate_figure4"
        and e.get("sha256") == ENTRY_SHA
        and isinstance(ref, dict)
        and ref.get("group") == "classic"
        and ref.get("id") == "8.7",
        "Colgate canonical Figure 4 identity differs",
    )


def _validate(r):
    require(
        set(r)
        == {
            "assumed_surrogate",
            "cases",
            "doi",
            "hardware_acceptance",
            "original_scientific_acceptance",
            "source",
            "source_sha256",
        }
        and r["doi"] == "10.1109/ROBOT.1994.351077"
        and r["source_sha256"] == SOURCE_SHA
        and r["source"] == "Eq2/4/5/6 Fig3/4 source setup and 16 configurations"
        and r["hardware_acceptance"] is False
        and r["original_scientific_acceptance"] is False
        and r["assumed_surrogate"]
        == {
            "anchor_rad": 0.02,
            "duration_s": 2.0,
            "human_b_nm_s_rad": 0.04,
            "human_k_nm_rad": 20.0,
            "inertia_kg_m2": 0.002,
            "initial_angle_rad": -0.02,
            "internal_b_nm_s_rad": 0.02,
        },
        "Colgate aggregate source, surrogate, or acceptance differs",
    )
    expected = [
        (t, c, f, e, "position", 0.1, 16)
        for t in (0.001, 0.01)
        for c in (8000, 900000)
        for f in (False, True)
        for e in (False, True)
    ]
    expected += [
        (0.001, 900000, False, True, "compressive", 0.1, 16),
        (0.001, None, False, True, "position", 0.1, 16),
        (0.001, 8000, False, True, "position", -0.1, 16),
        (0.001, 8000, False, True, "position", 0.1, 32),
        (0.01, 8000, False, True, "position", 0.1, 32),
    ]
    rows = r["cases"]
    require(type(rows) is list and len(rows) == 21, "Colgate case inventory differs")
    for i, (c, exp) in enumerate(zip(rows, expected, strict=True)):
        require(
            tuple(
                c[k]
                for k in (
                    "period_s",
                    "cpr",
                    "filtered",
                    "engaged",
                    "gate",
                    "B_nm_s_rad",
                    "substeps",
                )
            )
            == exp
            and type(c["engaged"]) is bool
            and type(c["filtered"]) is bool
            and c["K_nm_rad"] == 200
            and type(c["substeps"]) is int,
            "Colgate scope differs",
        )
        t, cpr, filt, engaged, _, b, sub = exp
        stopped = i in (8, 10, 12, 14)
        tau = 1 / (math.tau * 30) if filt else 0.0
        quantum = math.tau / cpr if cpr else 0.0
        margin = (0.22 if engaged else 0.0) - 200 * t / 2 - max(-b, b * t / (2 * tau + t))
        require(
            near(c["filter_tau_s"], tau)
            and near(c["encoder_quantum_rad"], quantum)
            and near(c["source_one_count_velocity_increment_rad_s"], quantum / (tau + t))
            and near(c["source_external_only_margin_nm_s_rad"], margin)
            and near(c["modeled_margin_nm_s_rad"], margin + 0.02)
            and near(c["physical_b_nm_s_rad"], 0.02 + (0.22 if engaged else 0.0))
            and c["control_ticks"] == (17 if stopped else round(2 / t))
            and c["native_steps"] == c["control_ticks"] * sub
            and near(c["executed_time_s"], c["control_ticks"] * t)
            and c["terminated_scope_exceeded"] == ("native" if stopped else None),
            "Colgate clock, passivity screen, or stop identity differs",
        )
        for k in ("contact", "positive_torque", "sample_contact_change", "encoder_active"):
            require(type(c[k]) is int and 0 <= c[k] <= c["control_ticks"], "invalid count")
        for k in (
            "peak_abs_torque_nm",
            "peak_abs_speed_rad_s",
            "peak_quantized_velocity_rad_s",
            "max_energy_balance_error_j",
            "model_compiled_eq2_max_nm",
            "max_port_energy_excess_after_physical_dissipation_j",
            "max_virtual_energy_excess_j",
            "independent_torque_max_nm",
            "final_wall_storage_j",
        ):
            require(number(c[k]) and c[k] >= 0, "invalid Colgate numerical metric")
        for k in ("same_input_position_speed_max", "independent_closed_loop_position_speed_max"):
            require(
                len(c[k]) == 2 and all(number(x) and x >= 0 for x in c[k]),
                "invalid independent Colgate error",
            )
        require(
            number(c["wall_work_j"])
            and c["model_compiled_eq2_max_nm"] < 1e-10
            and c["same_input_position_speed_max"][0] < 1e-6
            and c["same_input_position_speed_max"][1] < 1e-4
            and c["max_energy_balance_error_j"] < 2e-5,
            "Colgate independent numerical bound differs",
        )
        for k in ("tail_angle_mean_rad", "tail_angle_pp_rad", "tail_speed_rms_rad_s"):
            require(c[k] is None if stopped else number(c[k]), "Colgate missing tail identity")
    require(
        sum(c["control_ticks"] for c in rows) == 25068
        and sum(c["native_steps"] for c in rows) == 436288
        and rows[1]["tail_angle_pp_rad"] > 50 * rows[5]["tail_angle_pp_rad"]
        and rows[5]["positive_torque"] == 1
        and rows[16]["positive_torque"] == 0
        and rows[17]["tail_angle_pp_rad"] == 0
        and rows[2]["max_port_energy_excess_after_physical_dissipation_j"] > 0.05
        and rows[6]["max_port_energy_excess_after_physical_dissipation_j"] > 0.05
        and all(
            rows[i]["max_port_energy_excess_after_physical_dissipation_j"] > 0.5
            for i in (9, 11, 13, 15)
        )
        and rows[20]["max_energy_balance_error_j"] < rows[9]["max_energy_balance_error_j"],
        "Colgate retained diagnostic witness differs",
    )
    return r


def load_colgate_unilateral_projection(result_path, result_sha, catalog_row):
    """Verify a reviewed aggregate, without requiring or opening the original PDF."""
    _bind(catalog_row)
    r = _validate(exact_result(result_path, result_sha, REVIEWED_RESULT_SHA, indent=2))
    pins(ROOT, PINS)
    return {"report": r, "result_sha": result_sha, "code_sha": CODE_SHA}


def render_local_colgate_unilateral(p):
    r = p["report"]
    rows = r["cases"]
    parts = [
        '<div class="panel" data-local-evidence="colgate-unilateral-derived">',
        "<h4>本地汇总 · Colgate/Brown 单边虚拟墙与被动机械替代负载</h4>",
        "<p>经典 8.7 的 Figure 4 原始图表入口保持不变。本面板仅展示经审核的 JSON 汇总，"
        "不含 PDF/原始波形，不重新执行实验。2 s 仿真，K=200 N·m/rad，"
        "假设 J=.002 kg·m²、内部阻尼 .02 N·m·s/rad、被动弹簧 20 与阻尼 .04；"
        "不是论文受试者或实际设备参数。理想墙内被动裕量不等于全工况稳定。</p>",
        f"<p>原始 PDF 身份（生产时记录，面板未重读）<code>{SOURCE_SHA}</code><br>"
        f"审核代码 <code>{_h(p['code_sha'])}</code><br>"
        f"审核汇总 <code>{_h(p['result_sha'])}</code></p>",
        "<p>21 工况 / 25,068 控制拍 / 436,288 原生积分步；四个慢速无外部阻尼"
        "工况在 0.17 s 达到 1 rad 数值范围守卫，末段指标为空，不是设备安全阈值。</p>",
        bars(
            "1 ms 有外阻尼，末段位置峰峰值",
            [
                ("8k，无滤波", rows[1]["tail_angle_pp_rad"] * 1e3),
                ("900k，无滤波", rows[5]["tail_angle_pp_rad"] * 1e3),
                ("8k，滤波", rows[3]["tail_angle_pp_rad"] * 1e3),
                ("900k，滤波", rows[7]["tail_angle_pp_rad"] * 1e3),
            ],
            "mrad",
        ),
        bars(
            "10 ms 有外阻尼，末段位置峰峰值",
            [(f"工况 {i + 1}", rows[i]["tail_angle_pp_rad"] * 1e3) for i in (9, 11, 13, 15)],
            "mrad",
        ),
        "<table><thead><tr><th>组</th><th>T ms</th><th>CPR</th><th>滤波</th><th>外阻尼</th>"
        "<th>门控</th><th>B</th><th>拍数</th><th>末段 p-p mrad</th><th>候选能量 excess J</th>"
        "<th>墙内裕量</th><th>同输入位置/速度差</th></tr></thead><tbody>",
    ]
    for i, c in enumerate(rows, 1):
        tail = (
            "无·提前停止"
            if c["tail_angle_pp_rad"] is None
            else (f"{1e3 * c['tail_angle_pp_rad']:.6g}")
        )
        err = c["same_input_position_speed_max"]
        parts.append(
            f"<tr><th>{i}</th><td>{c['period_s'] * 1e3:g}</td><td>{c['cpr'] or '无限'}</td>"
            f"<td>{'30 Hz' if c['filtered'] else '无'}</td>"
            f"<td>{'有' if c['engaged'] else '无'}</td><td>{_h(c['gate'])}</td>"
            f"<td>{c['B_nm_s_rad']:g}</td><td>{c['control_ticks']}</td><td>{tail}</td>"
            f"<td>{c['max_port_energy_excess_after_physical_dissipation_j']:.6g}</td>"
            f"<td>{c['modeled_margin_nm_s_rad']:.6g}</td>"
            f"<td>{err[0]:.3e} rad / {err[1]:.3e} rad/s</td></tr>"
        )
    parts += [
        "</tbody></table>",
        "<p>同输入积分精度与独立闭环误差不同；候选能量 excess 已扣除模型物理阻尼"
        "耗散而不扣替代负载阻尼。压缩门控消除了一个拉力拍；负 B 与精细积分、"
        "无量化支路均保留。原始实验、人体稳定性及独立硬件验收未完成。</p></div>",
    ]
    return "".join(parts)
