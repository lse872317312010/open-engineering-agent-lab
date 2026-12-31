"""Lisiński Fig.4/Table 5 exact source and guarded conditional aggregate display."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.2478/pead-2026-0032"
ROW_SHA = "e0071b4d1646ddc506088a3a8d3b82ce732755fc26e7e66dee96c76d253a6e20"
MANIFEST_SHA = "abc623dae90d5f4b0886513b7f24a9130f80eb3d92ed30be31cd2460c007b3d5"
RESULT_SHA = "d2626dbe745c9f362db36d20586c0ed6ef3755906648f8604b008025afc897f6"
CODE_SHA = "b608507fbd319ddb2a7673c1bc45cf1a91765ad55c0299b2fd28ab0058a4a3c1"
PDF_SHA = "fa09f6e63b82cd59c5b09880145f0c473f99b3f9e667d9557cd9636279e3d4af"
ENTRY = "benchmarks/lisinski_fig4_sweep.py"
ROOT = Path(__file__).resolve().parents[2]
PINS = {
    "benchmarks/frontier_lisinski_mppc.py": (
        "3144f9dda7578c02a94ee7d3b2da06001c84c5ba819760743eabde2a67789b72"
    ),
    "benchmarks/lisinski_fig6_load.py": (
        "b2f21957be39abd575172b53f3312b705daa3a2b19679aa323549b8e532f988d"
    ),
    "benchmarks/jakobeit_stratified.py": (
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43"
    ),
    "src/oeal/current_control.py": (
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2"
    ),
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
TABLE5 = {
    "full_CCS": [1.6373e-5, 1.226e-6, 4.360e-6, 0.6489, 0.3595],
    "hybrid_CCS": [1.3125e-5, 1.266e-6, 3.328e-6, 0.4387, 0.2996],
}
MODES = {"full_CCS": "完整级联 PI", "hybrid_CCS": "混合预测"}
AMPS = {"display_speed_bound": "显示速度假设", "literal_rad": "字面 rad 假设"}


def _num(v):
    return type(v) in (int, float) and math.isfinite(v)


def _validate(r):
    require(
        r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["core_pins"] == PINS
        and r["runner_sha256"] == CODE_SHA
        and r["runtime"] == {"numpy": "2.3.5", "python": "3.12.16"}
        and r["source_fig4_page"] == 11
        and r["source_axis_s"] == [0, 6]
        and r["source_frequency_Hz"] == [2, 10]
        and r["source_text_amplitude_untyped"] == 0.5
        and r["source_late_speed_display_abs_approx_rad_s"] == 4
        and r["source_initial_quiet_approx_s"] == 0.5
        and r["conditional_reference_amplitudes_rad"]
        == {"display_speed_bound": 4 / (math.tau * 10), "literal_rad": 0.5}
        and r["source_table5"] == TABLE5
        and r["source_table5_metric_order"]
        == [
            "ISE_total",
            "ISE_first1s",
            "ISE_last1s",
            "iq_peak_to_peak_10x20ms",
            "speed_peak_to_peak_10x20ms",
        ]
        and all(
            r[k] is True
            for k in (
                "source_chirp_law_unknown",
                "source_feedforward_gain_and_normalization_unknown",
                "source_ripple_windows_unknown",
            )
        )
        and all(
            r[k] is False
            for k in (
                "independent_hardware",
                "original_scientific_acceptance",
                "source_raw_measurements_available",
            )
        ),
        "Lisiński Fig4 source, metric or scientific scope differs",
    )
    rows = r["rows"]
    require(
        len(rows) == 16
        and sum(v["controller_ticks"] for v in rows) == 960000
        and sum(v["native_rk4_steps"] for v in rows) == 1080000,
        "Lisiński Fig4 conditional sweep inventory differs",
    )
    keys = set()
    for v in rows:
        key = tuple(
            v[k]
            for k in (
                "mode",
                "amplitude_case",
                "J",
                "feedforward",
                "phase",
                "epoch",
                "current_gain_scale",
                "substeps",
            )
        )
        require(
            key not in keys
            and v["mode"] in MODES
            and v["amplitude_case"] in AMPS
            and v["amplitude_rad"] == r["conditional_reference_amplitudes_rad"][v["amplitude_case"]]
            and v["stop"] is None
            and v["controller_ticks"] == 60000
            and v["native_rk4_steps"] == 60000 * v["substeps"]
            and v["substeps"] in (1, 2)
            and len(v["conditional_window_ticks"]) == 10
            and len(v["conditional_metrics"]) == 5
            and all(_num(x) and x >= 0 for x in v["conditional_metrics"])
            and all(
                _num(v[k]) and v[k] >= 0 for k in ("max_iq_A", "max_speed_rad_s", "max_voltage_V")
            )
            and v["max_voltage_V"] <= 100 + 1e-10
            and all(
                type(v[k]) is int and 0 <= v[k] <= 60000
                for k in (
                    "actual_iq_above5_ticks",
                    "actual_speed_above50_ticks",
                    "speed_reference_clip_ticks",
                    "current_reference_clip_ticks",
                    "saturation_ticks",
                )
            )
            and (v["actual_iq_above5_ticks"] > 0) == (v["max_iq_A"] > 5)
            and (v["actual_speed_above50_ticks"] > 0) == (v["max_speed_rad_s"] > 50)
            and len(v["independent_local_max_abs"]) == 4
            and max(v["independent_local_max_abs"]) < 1e-7
            and len(v["source_metric_ratio_not_reproduction"]) == 5
            and all(
                math.isclose(a / b, c, rel_tol=1e-12, abs_tol=1e-12)
                for a, b, c in zip(
                    v["conditional_metrics"],
                    TABLE5[v["mode"]],
                    v["source_metric_ratio_not_reproduction"],
                    strict=True,
                )
            ),
            "Lisiński Fig4 conditional validation differs",
        )
        keys.add(key)
    nominal = [
        v
        for v in rows
        if v["J"] == 0.0177
        and v["amplitude_case"] == "display_speed_bound"
        and v["feedforward"] is True
        and v["phase"] == "cos_offset"
        and v["epoch"] == "held_k1"
        and v["substeps"] == 1
        and v["current_gain_scale"] == (100 if v["mode"] == "full_CCS" else 1)
    ]
    require(
        [v["mode"] for v in nominal] == ["full_CCS", "hybrid_CCS"]
        and nominal[0]["conditional_metrics"][0] < nominal[1]["conditional_metrics"][0]
        and TABLE5["full_CCS"][0] > TABLE5["hybrid_CCS"][0],
        "Lisiński Fig4 nominal ordering negative differs",
    )


def load_lisinski_fig4_projection(result_path, result_sha, pdf_path, catalog_row, manifest_row):
    require(
        type(catalog_row) is dict
        and document_hash(catalog_row) == ROW_SHA
        and type(manifest_row) is dict
        and document_hash(manifest_row) == MANIFEST_SHA,
        "canonical Lisiński Fig4 catalog or manifest row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Lisiński Fig4 aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(len(raw) == 25726 and _digest(raw) == RESULT_SHA, "Lisiński Fig4 result bytes differ")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Lisiński Fig4 aggregate",
    )
    _validate(r)
    path = Path(pdf_path).absolute()
    require(
        path.is_file() and path.resolve() == path and path.stat().st_size == 14562312,
        "Lisiński Fig4 source PDF missing, linked or changed",
    )
    pdf = path.read_bytes()
    require(pdf.startswith(b"%PDF-") and _digest(pdf) == PDF_SHA, "Lisiński Fig4 VOR bytes differ")
    for path, digest in (PINS | {ENTRY: CODE_SHA}).items():
        require(
            _digest(_file(ROOT, path).read_bytes()) == digest, "Lisiński Fig4 runtime pin differs"
        )
    return r


def render_local_lisinski_fig4(r):
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="lisinski-fig4-sweep">',
        "<h4>Lisiński · Fig.4 / Table 5 位置变频扫频的条件原生比较</h4>",
        "<p>精确出版 VOR 第11页，图显示0–6 s、初始安静约0.5 s、频率2–10 Hz、"
        "末段速度显示约±4 rad/s。原文幅值0.5没有单位，真实扫频规律、相位、"
        "前馈比例/归一化及原始测量未确认。0.5 rad 是字面假设（10 Hz 时约31.416 rad/s）；"
        "0.06366198 rad=4/(2π·10) 是显示速度反推的独立假设，不是已确定作者幅值。"
        "条件轨迹假设初始静止0.5 s、随后5.5 s瞬时频率线性2→10 Hz；不拟合源表。"
        "只展示冻结汇总，不重跑仿真或展示原图/原始记录。</p>",
        f"<p>源PDF <code>{PDF_SHA}</code><br>审核运行器 <code>{CODE_SHA}</code><br>"
        f"派生汇总 <code>{RESULT_SHA}</code></p>",
        "<h5>源 Table 5 打印标量（非本次仿真）</h5>",
        "<p>源表 ISE 的打印单位 rad·s⁻² 与 Eq.28 计算的 rad²·s 不一致；"
        "这里保留源打印值，不把标签错误当作者结论错误。"
        "原文波动采用10个20ms恒加速度窗口（排除反转），"
        "本次窗口按速度×加速度同号筛选，不验证原文恒加速度，也未恢复原选取时标；不能视为等同。</p>",
        "<table><thead><tr><th>模式</th><th>ISE 总</th><th>首1s</th><th>末1s</th>"
        "<th>iq 峰峰值 A</th><th>速度峰峰值 rad/s</th></tr></thead><tbody>",
    ]
    for mode, vals in r["source_table5"].items():
        parts.append(
            f"<tr><td>{MODES[mode]}</td>" + "".join(f"<td>{v:.7g}</td>" for v in vals) + "</tr>"
        )
    parts += [
        "</tbody></table>",
        "<h5>16组条件原生轨迹汇总（96万控制拍，108万 RK4 步）</h5>",
        "<p>源级联约束：速度参考±50 rad/s、电流参考±5 A；条件模型采用电压径向限幅100 V。"
        "参考限幅次数与实际电流/速度越限次数明确分开；仿真15 A/100 rad/s停止护栏不是作者硬件保护。"
        "全部16组完成，不表示约束或性能通过。条件 ISE 按 Eq.28 左端采样 rad²·s；"
        "条件波动是另取十个20ms窗口，不能称 Table 5 复现。</p>",
        "<table><thead><tr><th>模式</th><th>幅值假设</th><th>J</th><th>前馈/相位/保持</th>"
        "<th>电流增益倍数/子步</th><th>ISE 总 / 首 / 末</th>"
        "<th>iq / 速度波动</th><th>速度参考 / 电流参考 / 电压限幅拍数</th>"
        "<th>实际 |iq|&gt;5 A / |ω|&gt;50 rad/s 拍数</th><th>实际峰 iq A / ω rad/s / 电压 V</th>"
        "</tr></thead><tbody>",
    ]
    for v in r["rows"]:
        m = v["conditional_metrics"]
        phase = "余弦偏置" if v["phase"] == "cos_offset" else "正弦"
        hold = "k+1" if v["epoch"] == "held_k1" else "k+2"
        ff = "开" if v["feedforward"] else "关"
        parts.append(
            f"<tr><td>{MODES[v['mode']]}</td><td>{AMPS[v['amplitude_case']]}</td>"
            f"<td>{v['J']:.4f}</td><td>{ff}/{phase}/{hold}</td>"
            f"<td>{v['current_gain_scale']}/{v['substeps']}</td>"
            f"<td>{m[0]:.6g} / {m[1]:.6g} / {m[2]:.6g}</td><td>{m[3]:.6g} / {m[4]:.6g}</td>"
            f"<td>{v['speed_reference_clip_ticks']} / {v['current_reference_clip_ticks']} / "
            f"{v['saturation_ticks']}</td><td>{v['actual_iq_above5_ticks']} / "
            f"{v['actual_speed_above50_ticks']}</td>"
            f"<td>{v['max_iq_A']:.6g} / {v['max_speed_rad_s']:.6g} / "
            f"{v['max_voltage_V']:.6g}</td></tr>"
        )
    parts += [
        "</tbody></table>",
        "<p>名义 J=0.0177、显示速度约束、前馈开、余弦偏置、k+1保持、单子步条件："
        "完整级联 PI 总ISE 5.357858e−8，小于混合预测7.052618e−6，"
        "与源 Table 5 的混合较低排序相反。字面0.5 rad 使大量参考限幅和实际 iq 越限，"
        "不能据此否定原作者。不同惯量、无前馈、相位与归一化负例保留；"
        "真实前馈增益、轨迹、窗口和时序不明。"
        "未正式复现式29惯量敏感性、Table 5 或独立硬件验证。</p></section>",
    ]
    return "".join(parts)
