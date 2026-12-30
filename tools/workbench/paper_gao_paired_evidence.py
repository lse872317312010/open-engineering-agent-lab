"""Read-only supplemental Gao bidirectional identification aggregate evidence."""

import json
import math
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = "10.1109/iros.2017.8206141"
REPORT_DOI = "10.1109/IROS.2017.8206141"
ENTRY = "benchmarks/classic_gao_fig2.py"
ENTRY_SHA = "e395e9cf19bb7f129e5687eca1d3839eb08f5d46073754f6286b514f58986285"
SUPPLEMENT = "benchmarks/classic_gao_paired_identification.py"
ROOT = Path(__file__).resolve().parents[2]
SOURCE_SHA = "bd60e493be864429e03e7c77d7dd1b153e536d1012dac8e7b3f0541093ac4313"
REVIEWED_CODE_SHA = "1da8028fe6948f2431db83fd1aeaa80aebcf90999e60637657ab070b0e269b8e"
REVIEWED_RESULT_SHA = "5a43ceafdf7b0b5663496b5285ba92d235c3b58ecdf1bb2c94acaf6d22ad387a"
LABELS = (
    "理想等速同温配对",
    "原生 PI 同名义速度",
    "反向速度 55°/s",
    "反向温度 35°C",
    "反向角度错配 +5°",
    "变化速度与惯量",
)


def _json(raw):
    def unique(items):
        data = {}
        for k, v in items:
            require(k not in data, "duplicate Gao paired JSON key")
            data[k] = v
        return data

    r = json.loads(raw, object_pairs_hook=unique)
    require(
        type(r) is dict
        and (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Gao paired aggregate JSON",
    )
    return r


def _number(v):
    return type(v) in (int, float) and math.isfinite(v)


def load_gao_paired_projection(result_path, result_sha, pdf_path, catalog_row):
    """Bind older Fig2 canonical entry plus exact supplemental benchmark bytes."""
    require(result_sha == REVIEWED_RESULT_SHA, "reviewed Gao paired result identity required")
    entry = catalog_row.get("entrypoint")
    ref = catalog_row.get("cohort_ref")
    require(
        catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "classic36"
        and catalog_row.get("input_policy") == "operator_local"
        and isinstance(ref, dict)
        and ref.get("group") == "classic"
        and ref.get("id") == "6.2"
        and isinstance(entry, dict)
        and entry.get("path") == ENTRY
        and entry.get("module") == "benchmarks.classic_gao_fig2",
        "catalog does not bind reviewed Gao Fig2 anchor",
    )
    entry_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(
        entry_sha == ENTRY_SHA == entry.get("sha256"), "reviewed Gao Fig2 entrypoint bytes differ"
    )
    code_sha = _digest(_file(ROOT, SUPPLEMENT).read_bytes())
    require(code_sha == REVIEWED_CODE_SHA, "reviewed Gao paired supplement bytes differ")
    result = Path(result_path).absolute()
    raw = _file(result.parent, result.name).read_bytes()
    require(_digest(raw) == result_sha, "Gao paired aggregate result identity differs")
    r = _json(raw)
    require(
        r["doi"] == REPORT_DOI
        and r["source_sha256"] == SOURCE_SHA
        and r["source"] == "Eq10-12, Eq16, Table I/II, p3030-3031"
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Gao source or acceptance identity differs",
    )
    pdf = Path(pdf_path).absolute()
    require(pdf.resolve() == pdf, "linked Gao source PDF")
    require(
        _digest(_file(pdf.parent, pdf.name).read_bytes()) == SOURCE_SHA, "wrong original Gao PDF"
    )
    require(
        r["source_pair_conditions"]
        == dict(payload_kg=5.0, position_limits_deg=[-100, 100], temperature_c=25.0)
        and r["assumed_fixture"]
        == dict(
            dt_s=0.001,
            gravity_peak_permille=450.0,
            inertia_kg_m2=0.2,
            rated_output_nm=100.0,
            velocity_ki_permille_per_rad=1500.0,
            velocity_kp_permille_per_rad_s=500.0,
        ),
        "Gao original/declared conditional fixture identity differs",
    )
    ts = r["traverses"]
    pairs = r["pairs"]
    expected = [
        (1, 50.0, 25.0, "constrained", False),
        (-1, 50.0, 25.0, "constrained", False),
        (1, 50.0, 25.0, "pi", False),
        (-1, 50.0, 25.0, "pi", False),
        (-1, 55.0, 25.0, "pi", False),
        (-1, 50.0, 35.0, "pi", False),
        (1, 50.0, 25.0, "pi", True),
    ]
    require(
        len(ts) == 7 and sum(t["native_steps"] for t in ts) == 27622 and len(pairs) == 6,
        "Gao paired aggregate count differs",
    )
    for t, ex in zip(ts, expected, strict=True):
        require(
            tuple(t[k] for k in ("direction", "speed_deg_s", "temp_c", "mode", "vary")) == ex
            and all(
                _number(t[k]) and t[k] >= 0
                for k in (
                    "actual_integrated_span_deg",
                    "max_abs_load_permille",
                    "max_abs_speed_deg_s",
                    "compiled_friction_max_permille",
                    "independent_load_max_permille",
                    "torque_balance_max_permille",
                )
            )
            and t["max_abs_load_permille"] <= 480
            and t["max_abs_speed_deg_s"] <= 100
            and len(t["max_reference_state_error"]) == 3
            and all(_number(v) and v >= 0 for v in t["max_reference_state_error"])
            and t["max_reference_state_error"][1] < 1e-6,
            "Gao native traverse scope differs",
        )
    expected_labels = (
        "ideal_source_pair",
        "native_pi_pair",
        "speed_mismatch",
        "temperature_mismatch",
        "negative_angle_registration_5deg",
        "changing_speed_and_inertia",
    )
    for i, (p, label) in enumerate(zip(pairs, expected_labels, strict=True)):
        require(
            p["label"] == label
            and p["points"] == 161
            and p["negative_angle_offset_deg"] == (5 if i == 4 else 0)
            and all(_number(v) and v >= 0 for k, v in p.items() if k != "label")
            and p["pair_identity_max_permille"] < 1e-10,
            "Gao paired comparison identity differs",
        )
    require(
        pairs[0]["friction_rms_error_permille"] < 1e-9
        and pairs[1]["gravity_rms_error_permille"] > 1
        and pairs[2]["friction_rms_error_permille"] > 4
        and pairs[3]["gravity_rms_error_permille"] > 15
        and pairs[4]["differential_total_load_rms_permille"] > 14
        and pairs[5]["gravity_rms_error_permille"] > 10,
        "Gao paired negative condition differs",
    )
    return dict(
        report=r, pdf_sha=SOURCE_SHA, result_sha=result_sha, code_sha=code_sha, entry_sha=entry_sha
    )


def render_local_gao_paired(p):
    """Actual supplemental Eq10--12 results; no source or invented waveforms."""
    r = p["report"]
    ts = r["traverses"]
    pairs = r["pairs"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Gao 2017 正反向配对辨识 · 经典6.2 补充实验</h4>",
        "<p>本补充锚定原有 Gao Fig.2 目录条目，但不是该图的重跑，也不把原条目命令描述为"
        "本补充的执行入口。核验第一作者 PDF pp.3030–3031 Eq.10–12、Eq.16、Table I/II、"
        "补充执行代码与实际聚合结果；不绘制未保存的原始或仿真波形。</p><dl>",
        f"<dt>原始 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>目录原 Fig.2 代码 SHA-256</dt><dd><code>{_h(p['entry_sha'])}</code></dd>",
        f"<dt>补充辨识代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>可信结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<h4>原文条件、明确假设与辨识机制</h4>",
        "<p>原文在其他关节锁定、关节4 ±100°、同位置相反等速、25°C、5 kg 负载下，"
        "将正反向电机力矩之和/差的一半分别作为重力/正向摩擦估计。"
        "实际额定输出力矩、负载几何/力臂、速度配对记录、真实控制器参数未报告。"
        "不能由 5 kg 直接推定重力力矩。</p>",
        "<p>条件性单关节模型选额定 100 Nm、惯量 0.2 kg·m²、重力 450 sin(q)‰、"
        "50°/s 基准，连续 PI 的 Kp=500‰/(rad/s)、Ki=1500‰/rad。"
        "这些均不是已知真实机器人参数。原文参数用于 Eq.16 滑动摩擦，真实动态摩擦未识别。</p>",
        "<p>OEAL RK4 运行，1 ms 积分步。总负载 L 含重力与惯性，"
        "由电机力矩 U=L+F(v,T,L) 单调解析反解；独立固定点及 DOP853 核对。"
        "每次轨迹停止于首次边界穿越，辨识使用内部 ±80° 的 161 个角度，不使用末端越界。"
        "估计式 Ghat=(U₊+U₋)/2、Fhat=(U₊−U₋)/2。"
        "差分负载可来自惯性或角度错配，不可一概称为惯性误差。</p>",
        "<h4>真实执行 · 7 次轨迹 / 27622 RK4 步</h4>",
        "<table><thead><tr><th>方向</th><th>名义速度 °/s</th><th>温度 °C</th>"
        "<th>模型</th><th>积分步</th><th>实际峰速度 °/s</th><th>峰负载 ‰</th></tr></thead><tbody>",
    ]
    for t in ts:
        mode = (
            "理想约束" if t["mode"] == "constrained" else "连续 PI 变速" if t["vary"] else "连续 PI"
        )
        parts.append(
            f"<tr><td>{t['direction']:+d}</td><td>{t['speed_deg_s']:.0f}</td>"
            f"<td>{t['temp_c']:.0f}</td><td>{mode}</td><td>{t['native_steps']}</td>"
            f"<td>{t['max_abs_speed_deg_s']:.3f}</td><td>{t['max_abs_load_permille']:.3f}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><h4>六组配对估计 / 各 161 点（‰ 归一化力矩）</h4>",
            "<p>RMS 对比显式条件重力及 +50°/s、25°C 原文摩擦模型参考，非原作者测量精度。"
            "方向速差是实际成对速度和的 RMS。差分总负载、摩擦不对称是分解误差量。</p>",
            "<table><thead><tr><th>配对工况</th><th>重力 RMS</th><th>摩擦 RMS</th>"
            "<th>方向速差 °/s</th><th>差分总负载 RMS</th><th>摩擦不对称 RMS</th>"
            "</tr></thead><tbody>",
        ]
    )
    for label, c in zip(LABELS, pairs, strict=True):
        parts.append(
            f"<tr><th>{label}</th><td>{c['gravity_rms_error_permille']:.6g}</td>"
            f"<td>{c['friction_rms_error_permille']:.6g}</td>"
            f"<td>{c['direction_speed_mismatch_rms_deg_s']:.6g}</td>"
            f"<td>{c['differential_total_load_rms_permille']:.6g}</td>"
            f"<td>{c['friction_asymmetry_rms_permille']:.6g}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>同名义速度的实际 PI 配对仍有 "
            f"{pairs[1]['direction_speed_mismatch_rms_deg_s']:.3f}°/s 方向速度差，"
            f"重力/摩擦 RMS {pairs[1]['gravity_rms_error_permille']:.3f}/"
            f"{pairs[1]['friction_rms_error_permille']:.3f}‰。"
            f"反向升温至35°C 后为 {pairs[3]['gravity_rms_error_permille']:.3f}/"
            f"{pairs[3]['friction_rms_error_permille']:.3f}‰，"
            "+5° 位置错配后差分总负载 RMS "
            f"{pairs[4]['differential_total_load_rms_permille']:.3f}‰。"
            "速度变化与非零惯性另列为条件性违反原假设，不将静态经验摩擦当作动态实测。</p>",
            "<h4>独立数值参考</h4><dl>",
            "<dt>DOP853 位置/速度/积分状态最大差</dt>"
            f"<dd>{max(t['max_reference_state_error'][0] for t in ts):.3e} rad / "
            f"{max(t['max_reference_state_error'][1] for t in ts):.3e} rad/s / "
            f"{max(t['max_reference_state_error'][2] for t in ts):.3e}‰</dd>",
            "<dt>独立固定点总负载最大差</dt>"
            f"<dd>{max(t['independent_load_max_permille'] for t in ts):.3e}‰</dd>",
            "<dt>已编译 Eq.16 摩擦最大差</dt>"
            f"<dd>{max(t['compiled_friction_max_permille'] for t in ts):.3e}‰</dd>",
            "<dt>力矩平衡最大差</dt>"
            f"<dd>{max(t['torque_balance_max_permille'] for t in ts):.3e}‰</dd>",
            "<dt>配对分解最大差</dt>"
            f"<dd>{max(c['pair_identity_max_permille'] for c in pairs):.3e}‰</dd>",
            "</dl><p>独立数学、组件及仿真核对不能替代真实配对数据、额定输出标定、"
            "全机器人多轴几何/动力学或实际硬件测试。"
            "<strong>完整原文数值复现及独立硬件门槛均未通过。</strong></p></div>",
        ]
    )
    return "".join(parts)
