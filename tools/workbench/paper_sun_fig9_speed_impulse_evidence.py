"""Private complementary fixed24 Sun Fig9 display/conditional impulse projection."""

# ruff: noqa: E501
import hashlib
import json
import math
from pathlib import Path

DOI = "10.1109/tie.2025.3552258"
SOURCE_DOI = "10.1109/TIE.2025.3552258"
PDF = "9e562b6b8589a6cb19a5e3810696e619e611f8c278230b65d8c9c73399258d17"
PAGES = {
    "6": "1a754c4dfbbfcee94ab2ffcaa4201569d02afeff52597a579df0a5ae5212f19f",
    "7": "9c153795787ee0f382fd0241e53b3a6ed25c859bf991e8200a031623f2c62ab3",
}
RESULT = "c35b11f6d38fb837948c5e197d2e1ffd821a46c9186ef9f2e42f13cec697b7a3"
RECEIPT = "14ce66d1be81f29eb1fe3516f1ffc85a187effc41c20fbd2b4cc8a72996e9fba"
ENTRY = "benchmarks/sun_fig9_speed_impulse.py"
ENTRY_SHA = "9bb1176be7598fa37fe480faa055b30893891bfd402d5c17690762072a1d6aba"
PRIOR = "benchmarks/ab8_sun_source_math.py"
PRIOR_SHA = "0156703eb99f5ea55295fb5e0b719b3e2d815e1706e2afff7ba36c520a9dd9c1"
ROOT = Path(__file__).resolve().parents[2]
CORE = {
    "benchmarks/zhu_deadbeat_prediction.py": "ac2b264124bdfaf673bcf18dbfbffaad75f0204dde86bd938062dfe3b35f5434",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
}
LABELS = {
    "baseline": "事件前",
    "event": "约 .3 s 下凹窗口",
    "after_015s_relative_to_event_display": "事件后选窗一",
    "after_04s_relative_to_event_display": "事件后选窗二",
    "late": "后段",
}


def require(c, reason):
    if not c:
        raise ValueError(reason)


def read(path, digest, size=None):
    p = Path(path).absolute()
    require(p.is_file() and p.resolve() == p, "linked or missing Sun Fig9 artifact")
    n = p.stat().st_size
    require(0 < n <= 14_000_000 and (size is None or n == size), "Sun Fig9 artifact size differs")
    raw = p.read_bytes()
    require(
        len(raw) == n and hashlib.sha256(raw).hexdigest() == digest,
        "Sun Fig9 artifact identity differs",
    )
    return raw


def load_sun_fig9_speed_impulse_projection(
    result_path, receipt_path, pdf_path, pages_root, result_sha, catalog_row
):
    require(result_sha == RESULT, "reviewed Sun Fig9 result required")
    require(
        type(catalog_row) is dict
        and catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "fixed24"
        and catalog_row.get("input_policy") == "operator_local",
        "canonical Sun Fig9 identity differs",
    )
    e = catalog_row.get("entrypoint")
    require(
        type(e) is dict and e.get("path") == PRIOR and e.get("sha256") == PRIOR_SHA,
        "canonical prior Sun source math differs",
    )
    for path, digest in {**CORE, ENTRY: ENTRY_SHA, PRIOR: PRIOR_SHA}.items():
        read(ROOT / path, digest)
    read(pdf_path, PDF, 6566355)
    for page, digest in PAGES.items():
        read(Path(pages_root) / f"page-{page}.rgb", digest, 1782 * 2376 * 3)
    r = json.loads(read(result_path, RESULT, 13223))
    rec = json.loads(read(receipt_path, RECEIPT, 635))
    require(
        rec
        == dict(
            doi=SOURCE_DOI,
            source_sha256=PDF,
            result_sha256=RESULT,
            entry_sha256=ENTRY_SHA,
            core_sha256=CORE,
        ),
        "Sun Fig9 receipt differs",
    )
    require(
        r["doi"] == SOURCE_DOI
        and r["pdf_sha256"] == PDF
        and r["page_rgb_sha256"] == PAGES
        and r["source_parameters"]
        == dict(
            R_ohm=0.3,
            L_H=0.00029,
            flux_Wb=0.1,
            pole_pairs=16,
            J_kgm2=0.02,
            Vdc_V=311.0,
            period_s=0.0001,
            rated_power_W=4000,
            rated_speed_rpm=1000,
        ),
        "Sun Fig9 source scope differs",
    )
    src = r["source"]
    require(
        src["visible_axis_time_s"] == [0, 0.6]
        and src["visible_axis_speed_rpm"] == [340, 460]
        and src["source_text_second_reference_step_s"] == [3.0, 3.05]
        and src["fig7_reference_step_s"] == [0.3, 0.305]
        and src["same_condition_current_speed_window_established"] is False
        and src["individual_method_separation_established"] is False
        and src["source_plot_has_visible_800rpm_step"] is False
        and set(src["rows"]) == set(LABELS),
        "Sun Fig9 source ambiguity differs",
    )
    for x in src["rows"].values():
        for k in ("x_window_s", "speed_bounds_rpm", "max_downward_ink_time_s"):
            require(
                len(x[k]) == 2 and all(math.isfinite(v) for v in x[k]) and x[k][0] <= x[k][1],
                "Sun Fig9 display interval differs",
            )
    ref = r["source_reference_requirements"]
    require(
        [(a["start_rpm"], a["end_rpm"], a["reference_duration_s"]) for a in ref]
        == [(0, 400, 0.05), (400, 800, 0.005)],
        "Sun reference-only ramp scope differs",
    )
    imp = r["conditional_impulse"]
    require(imp["conditional_delay_ticks"] == [15, 56], "Sun conditional delay bracket differs")
    cases = r["conditional_load_cases"]
    require(
        [a["delay_ticks"] for a in cases] == [0, 1, 15, 56, 600]
        and all(
            a["complete_ticks"] == 600
            and a["stop"] is None
            and a["max_oracle_voltage_V"] < 180
            and a["final_speed_rpm"] < 400
            for a in cases
        )
        and r["total_native_ticks"] == 3000
        and r["native_rk4_substeps"] == 12000,
        "Sun conditional oracle coverage differs",
    )
    require(
        all(
            a["reference_max_error"]["iq_A"] < 2e-9
            and a["reference_max_error"]["speed_rad_s"] < 3e-10
            for a in cases
        ),
        "Sun independent reference threshold differs",
    )
    return dict(source=src, reference=ref, impulse=imp, cases=cases)


def n(x):
    return f"{x:.6g}"


def span(a, scale=1.0):
    return "–".join(n(x * scale) for x in a)


def render_local_sun_fig9_speed_impulse(p):
    s = p["source"]
    imp = p["impulse"]
    out = [
        '<section class="local-paper-evidence" data-local-evidence="sun-fig9-speed-impulse">',
        "<h3>Sun Fig.9：速度显示时序与独立转矩冲量（追加证据）</h3>",
        "<p>原 fixed24 同一 DOI；保留旧 Fig7/8/10/11/12 频谱及源数学证据。Fig9 主图横轴 0–0.6 s，纵轴 340–460 rpm，四方法可见迹线重叠在约 400 rpm；图中没有可见 800 rpm 阶跃。Fig9 文字写 3–3.05 s，与图轴不合；Fig7 的参考速度变化另写 0.3–0.305 s。无法确认 Fig7 或 Fig8 电流与 Fig9 速度是同一条件、同一时窗。</p>",
        "<table><thead><tr><th>选定源图窗</th><th>时间 s 区间</th><th>速度 rpm 可见区间</th></tr></thead><tbody>",
    ]
    for k, label in LABELS.items():
        a = s["rows"][k]
        out.append(
            f"<tr><td>{label}</td><td>{span(a['x_window_s'])}</td><td>{span(a['speed_bounds_rpm'])}</td></tr>"
        )
    e = s["rows"]["event"]
    out.extend(
        [
            "</tbody></table>",
            f"<p>深下凹墨迹时间 {span(e['max_downward_ink_time_s'])} s，相对跌落 {span(s['relative_sag_display_rpm'])} rpm。仅由选定可见彩色像素与轴定位误差推得，不是原始速度采样、实测最小值或四方法排名。Fig7 的 5 ms 参考变化在电流图不足约 3 px，不能据此界定隐藏峰值或真实速度跟踪。</p>",
            "<p>源 Table I：p=16、J=.02 kg·m²、磁链 .1 Wb、R=.3 Ω、L=.29 mH、Vdc=311 V；10 kHz；忽略未报告摩擦。若 Fig7 的参考端点真的按给定时长、10 Nm 负载达到，平均加速转矩与 q 电流要求：</p>",
            "<table><thead><tr><th>参考 rpm</th><th>参考时长 ms</th><th>条件平均转矩 Nm</th><th>条件平均 q A</th><th>条件稳态端电压 V</th></tr></thead><tbody>",
        ]
    )
    for a in p["reference"]:
        out.append(
            f"<tr><td>{a['start_rpm']}→{a['end_rpm']}</td><td>{n(a['reference_duration_s'] * 1000)}</td><td>{n(a['torque_Nm_if_exact_tracking'])}</td><td>{n(a['mean_iq_A_if_exact_tracking'])}</td><td>{n(a['conditional_steady_terminal_voltage_V_at_end'])}</td></tr>"
        )
    out.extend(
        [
            "</tbody></table>",
            "<p>两条件端点稳态电压低于 179.556 V 理想线性圆，不证明瞬态电压裕度、电流额定或实际参考跟踪；未联合源速度/电流。</p>",
            f"<p>另设 Fig8 的 3 Nm 负载步进为条件假设，不能断定 Fig9 就是此工况。若成立，跌落对应净转矩亏损冲量 {span(imp['conditional_deficit_impulse_Nms'])} N·m·s，等效零响应 {span(imp['equivalent_no_response_s'], 1000)} ms；并非可辨识的控制/采样延迟。独立理想 RL 当前目标阶跃的等效冲量面积时间 {n(imp['ideal_RL_step_area_equivalent_s'] * 1000)} ms，条件延迟外取整 15–56 拍。</p>",
            "<p>原生自由转轴、5×600=3000 个 100 µs 目标保持、12000 个 RK4 子步，阶段连续理想解耦端电压（非真实 PWM 电压保持）、独立 RL 与机械积分精确参考。初始 400 rpm、iq=10/Kt，负载切至 13 Nm。q 目标迟若干拍切至 13/Kt；无作者 MPCC/MFPCC/ESO 或速度 PI，所有条件电压均在线性圆以内。</p>",
            "<table><thead><tr><th>假定目标延迟拍</th><th>条件跌落 rpm</th><th>末速 rpm</th><th>最大理想端电压 V</th><th>独立 q 误差 A</th><th>独立速度误差 rad/s</th></tr></thead><tbody>",
        ]
    )
    for a in p["cases"]:
        e = a["reference_max_error"]
        out.append(
            f"<tr><td>{a['delay_ticks']}</td><td>{n(a['sag_rpm'])}</td><td>{n(a['final_speed_rpm'])}</td><td>{n(a['max_oracle_voltage_V'])}</td><td>{n(e['iq_A'])}</td><td>{n(e['speed_rad_s'])}</td></tr>"
        )
    out.extend(
        [
            "</tbody></table>",
            "<p>15/56 拍端点仅为基于条件冲量所构造的区间括号，不能据此估计作者延迟。所有分支在转矩匹配后仍不能恢复既有速度损失，源图的回升需要另一个正净转矩冲量。600 拍未纠正是反例；不宣称实际负载时刻、原始波形匹配、作者闭环复现或独立硬件验收。此追加证据不更改原论文验收状态。</p>",
            "</section>",
        ]
    )
    return "".join(out)
