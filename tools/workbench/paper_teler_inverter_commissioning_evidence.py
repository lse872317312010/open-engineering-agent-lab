"""Read-only complementary Teler Fig2 reviewed aggregate (never runs benchmark)."""

# ruff: noqa: E501
import hashlib
import json
import math
from pathlib import Path

DOI = "10.2478/pead-2026-0002"
PDF = "2d029e926165cd1c5027bc3a6c961e13f84023beb3df9ca0cc838bbfefa56078"
RGB = "7506447e170afc93ebcaa7f9c26334eb65e80a1e5dcaea2fa84747be81cbf9e9"
RESULT = "902c84932846e0acc1a5cfbd947a7b94beda14f14649fa25ae33a7ccc6388fbc"
RECEIPT = "c26d7c3ece75746b2965e092406087e80392a94729fb16ca8365307f177b3cd3"
ENTRY = "benchmarks/teler_inverter_commissioning.py"
PREV = "benchmarks/frontier_teler_current_estimators.py"
ROOT = Path(__file__).resolve().parents[2]
CORE = {
    "benchmarks/reproduce_hu_fscd.py": "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093",
    "benchmarks/zhu_deadbeat_prediction.py": "ac2b264124bdfaf673bcf18dbfbffaad75f0204dde86bd938062dfe3b35f5434",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
PINS = {
    **CORE,
    ENTRY: "a5dc171d36e3efc00b5c902f4e40f8f2b36fe976a1f9fd96d09755e8f20532e1",
    PREV: "c175b1a4b7bf87217fd1b45ca6f50bc6e76e1422a1d37f2f1522d8ad79b1db87",
}
POINTS = (0.5, 1.0, 2.0, 3.0, 4.0, 5.0)
MODES = {
    "physical_ic_equilibrium": "物理 IC 端口平衡",
    "vcs_ideal_terminal_voltage": "VCS 理想端口",
    "vcs_post_reference_lower": "补偿后显示下界",
    "vcs_post_reference_upper": "补偿后显示上界",
    "vcs_pre_wrong_port": "补偿前错误端口（中值）",
    "vcs_pre_lower": "补偿前错误端口（下界）",
    "vcs_pre_upper": "补偿前错误端口（上界）",
    "vcs_reversed_correction": "反向补偿",
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _file(path, digest, size=None):
    p = Path(path).absolute()
    require(p.is_file() and p.resolve() == p, "linked or missing Teler Fig2 evidence")
    actual = p.stat().st_size
    require(
        actual == (size if size is not None else actual) and 0 < actual <= 20_000_000,
        "Teler Fig2 evidence size differs",
    )
    raw = p.read_bytes()
    require(
        len(raw) == actual and hashlib.sha256(raw).hexdigest() == digest,
        "Teler Fig2 evidence identity differs",
    )
    return raw


def _num(n):
    return type(n) in (float, int) and math.isfinite(n)


def load_teler_inverter_commissioning_projection(
    result_path,
    receipt_path,
    source_root,
    result_sha,
    catalog_row,
):
    require(result_sha == RESULT, "reviewed Teler Fig2 result required")
    require(
        type(catalog_row) is dict
        and catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "frontier_dec30"
        and catalog_row.get("input_policy") == "operator_local",
        "canonical Teler Fig2 identity differs",
    )
    e = catalog_row.get("entrypoint")
    require(
        type(e) is dict and e.get("path") == PREV and e.get("sha256") == PINS[PREV],
        "canonical prior Teler entry differs",
    )
    for path, d in PINS.items():
        _file(ROOT / path, d)
    r = json.loads(_file(result_path, RESULT, 51703))
    rec = json.loads(_file(receipt_path, RECEIPT, 838))
    _file(Path(source_root) / "article.pdf", PDF, 13743813)
    _file(Path(source_root) / "fig2.rgb", RGB, 987 * 488 * 3)
    require(
        rec
        == dict(
            doi=DOI,
            source_sha256=PDF,
            result_sha256=RESULT,
            entry_sha256=PINS[ENTRY],
            core_sha256=CORE,
        ),
        "Teler Fig2 receipt differs",
    )
    require(
        r["doi"] == DOI
        and r["pdf_sha256"] == PDF
        and r["figure_rgb_sha256"] == RGB
        and r["figure_page"] == 7
        and r["source_edition"] == "publisher VOR CC BY 4.0"
        and r["source_conditions"]
        == dict(
            R_IC_ohm=1.32,
            R_VCS_ohm=1.38,
            L_H=0.0397,
            flux_Wb=0.3484,
            deadtime_s=3.91e-6,
            Cout_F=1.47e-9,
            source_post_4A_voltage_V=5.4,
            rated_current_A=6.6,
        ),
        "Teler Fig2 source scope differs",
    )
    display = r["source_display"]
    require(
        [x["current_a"] for x in display] == list(POINTS), "Teler Fig2 display coverage differs"
    )
    for x in display:
        require(
            all(
                len(v) == 2 and all(_num(n) for n in v) and v[0] <= v[1]
                for v in [
                    *x["voltage_v"].values(),
                    x["difference_v"],
                    x["post_minus_ric_i_v"],
                    x["conditional_vdc_per_s"],
                ]
            )
            and x["post_minus_ric_i_v"][0] <= 0 <= x["post_minus_ric_i_v"][1],
            "Teler Fig2 display bounds differ",
        )
    require(
        display[4]["voltage_v"]["post"][0] <= 5.4 <= display[4]["voltage_v"]["post"][1],
        "Teler printed point not compatible",
    )
    ratio = r["inverse_timing"]
    require(
        ratio["high_current_intersection_nonempty"] is True
        and ratio["all_current_intersection_nonempty"] is False
        and ratio["sign_reversed_inferred_positive_bus_possible"] is False
        and ratio["high_current_intersection_v_per_s"][0]
        <= ratio["high_current_intersection_v_per_s"][1]
        and ratio["all_current_intersection_v_per_s"][0]
        > ratio["all_current_intersection_v_per_s"][1],
        "Teler Fig2 ratio scopes differ",
    )
    require(
        [x["period_s"] for x in ratio["equivalent_pairs"]] == [0.00005, 0.0001, 0.0005],
        "conditional timing branches differ",
    )
    rows = r["native"]
    require(
        len(rows) == r["native_case_count"] == 96
        and {(x["initial_a"], x["period_s"], x["mode"]) for x in rows}
        == {(i, t, m) for i in POINTS for t in (0.0001, 0.0005) for m in MODES},
        "Teler Fig2 native coverage differs",
    )
    require(
        sum(x["holds"] for x in rows) == r["native_hold_count"] == 4915
        and sum(x["guard_stop"] is not None for x in rows) == r["native_guard_stops"] == 28
        and 0 <= r["native_reference_max_error_a"] < 2e-11,
        "Teler Fig2 reference summary differs",
    )
    for x in rows:
        stop = x["guard_stop"]
        require(
            all(
                _num(x[k])
                for k in (
                    "voltage_v",
                    "final_a",
                    "final_q_a",
                    "analytic_a",
                    "max_reference_error_a",
                    "euler_minus_native_a",
                )
            )
            and x["final_q_a"] == 0
            and abs(x["final_a"] - x["analytic_a"]) <= 2e-11
            and 0 < x["holds"] <= round(0.01 / x["period_s"])
            and (stop is not None) == (abs(x["final_a"]) > 6.6)
            and (stop is None or stop["first_violating_hold"] == x["holds"]),
            "Teler Fig2 guard or branch mismatch",
        )
    epoch = r["epoch_witness"]
    require(
        r["epoch_witness_native_holds"] == 4
        and [x["period_s"] for x in epoch] == [0.0001, 0.0005]
        and all(0 < x["difference_a"] and x["reference_error_a"] < 2e-13 for x in epoch),
        "Teler Fig2 epoch witness differs",
    )
    return dict(
        display=display,
        ratio=ratio,
        rows=rows,
        epoch=epoch,
        reference_error=r["native_reference_max_error_a"],
    )


def _n(v):
    return f"{v:.6g}"


def _span(v, scale=1.0):
    return "–".join(_n(x * scale) for x in v)


def render_local_teler_inverter_commissioning(p):
    out = [
        '<section class="local-paper-evidence" data-local-evidence="teler-inverter-commissioning">',
        "<h3>Teler Fig.2：逆变器补偿与电压输入时序（追加证据）</h3>",
        "<p>独立于已有 Fig.10/11 电流估计器面板。原文 §3.1：R_IC=1.32 Ω，C_out=1.47 nF，死区 3.91 µs；原文补偿后 4 A / 5.4 V（1.35 Ω）。VCS 参数 R=1.38 Ω、L=39.7 mH、磁链 .3484 Wb。</p>",
        "<p>以下六个正电流显示区间包含像素、刻度和描边不确定性，不是原始样本或置信区间；无反向电流曲线。4 A 的补偿后区间覆盖原文 5.4 V；所有补偿后减 R_IC·I 区间覆盖 0，但并不证明精确抵消。</p>",
        "<table><thead><tr><th>电流 A</th><th>补偿前 V</th><th>补偿后 V</th><th>差 V</th><th>补偿后残差 V</th><th>条件 Vdc/T MV/s</th></tr></thead><tbody>",
    ]
    for a in p["display"]:
        out.append(
            f"<tr><td>{_n(a['current_a'])}</td><td>{_span(a['voltage_v']['pre'])}</td><td>{_span(a['voltage_v']['post'])}</td><td>{_span(a['difference_v'])}</td><td>{_span(a['post_minus_ric_i_v'])}</td><td>{_span(a['conditional_vdc_per_s'], 1e-6)}</td></tr>"
        )
    t = p["ratio"]
    out.extend(
        [
            "</tbody></table>",
            f"<p>仅在理想固定符号 [+,−,−]、单次死区损失及相电压去共模假设下，差值为 4/3·Vdc·Td/T。3–5 A 的兼容比值 {_span(t['high_current_intersection_v_per_s'], 1e-6)} MV/s；全六点下界 {_n(t['all_current_intersection_v_per_s'][0] * 1e-6)} 大于上界 {_n(t['all_current_intersection_v_per_s'][1] * 1e-6)}，无共同区间。反号要求负母线。此结果拒绝简单恒定损失假设，不是判断作者错误；Vdc 和 T 无法分别辨识。</p>",
            "<table><thead><tr><th>假定周期 µs</th><th>等价母线 V（仅代数）</th><th>条件 C·V/Td 电流 A</th></tr></thead><tbody>",
        ]
    )
    for a in t["equivalent_pairs"]:
        out.append(
            f"<tr><td>{_n(a['period_s'] * 1e6)}</td><td>{_span(a['bus_v_bounds'])}</td><td>{_span(a['conditional_charge_threshold_a'])}</td></tr>"
        )
    out.extend(
        [
            "</tbody></table>",
            "<p>上表是恒定等效电容的条件电荷平衡，不是 Bedetti 原公式或实际非线性换流；代数等价对不代表设备可用母线。原文未提供完整补偿模型、开关时序、母线及端口实测。</p>",
            f"<p>原生锁定 d 轴条件扫描：96 工况 / 4915 个电压保持，28 个数值域停止（错误补偿前端口 18、反向补偿 10）。独立 RL 精确保持最大差 {_n(p['reference_error'])} A。假定 100/500 µs 采样、10 ms 窗；6.6 A 只是取自额定数值的工程域门限，不是实际保护或峰值/RMS 规范。停止行仅为含首个越界保持的前缀。</p>",
            "<table><thead><tr><th>条件</th><th>初值 A</th><th>假定周期 µs</th><th>输入 V</th><th>末值 A</th><th>保持数</th><th>Euler−原生 A</th><th>结果/停止 ms</th></tr></thead><tbody>",
        ]
    )
    for a in p["rows"]:
        status = ("停止 " + _n(a["guard_stop"]["time_s"] * 1000)) if a["guard_stop"] else "完成"
        out.append(
            f"<tr><td>{MODES[a['mode']]}</td><td>{_n(a['initial_a'])}</td><td>{_n(a['period_s'] * 1e6)}</td><td>{_n(a['voltage_v'])}</td><td>{_n(a['final_a'])}</td><td>{a['holds']}</td><td>{_n(a['euler_minus_native_a'])}</td><td>{status}</td></tr>"
        )
    out.extend(
        [
            "</tbody></table>",
            "<p>另设 1→4 A 对应静态参考电压切换（非原文实测电流阶跃），比较同一保持与迟一拍输入、共 4 个原生保持：</p>",
            "<table><thead><tr><th>周期 µs</th><th>对齐 A</th><th>迟一拍 A</th><th>差 A</th><th>独立差误差 A</th></tr></thead><tbody>",
        ]
    )
    for a in p["epoch"]:
        out.append(
            f"<tr><td>{_n(a['period_s'] * 1e6)}</td><td>{_n(a['aligned_a'])}</td><td>{_n(a['stale_a'])}</td><td>{_n(a['difference_a'])}</td><td>{_n(a['reference_error_a'])}</td></tr>"
        )
    out.extend(
        [
            "</tbody></table>",
            "<p>未复现作者逆变器、VCS 完整闭环、真实采样/PWM 时序、原始测量或独立硬件。此证据不改变原论文目录、模型或科学验收状态。</p>",
            "</section>",
        ]
    )
    return "".join(out)
