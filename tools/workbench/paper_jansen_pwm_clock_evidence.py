"""Jansen original source clock supplement, scoped switched RL aggregate."""

import json
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/28.370269"
ENTRY = "benchmarks/classic_jansen_fig10.py"
ENTRY_SHA = "b038d57120740100d0e54a3671c9422d2f67ecc3305476afe7a12b953f1e689d"
CODE = "benchmarks/classic_jansen_pwm_clock.py"
CODE_SHA = "9896f1abea0d3509191d63293bbd3303d454fe09cb40def5c7102f5118c36e75"
RESULT_SHA = "58589c102dc489e14d0746081dbfff96b01413f4707463715ac304bc238fa8f1"
PDF_SHA = "a65b45673db477028f89ed7462e42df3d7ab91af99f7b11b8cab1fab580f0c34"


def load_jansen_pwm_clock_projection(result_path, result_sha, pdf_path, catalog_row):
    ref, entry = catalog_row.get("cohort_ref"), catalog_row.get("entrypoint")
    require(
        catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "classic36"
        and catalog_row.get("input_policy") == "operator_local"
        and isinstance(ref, dict)
        and ref.get("group") == "classic"
        and ref.get("id") == "5.5"
        and isinstance(entry, dict)
        and entry.get("path") == ENTRY
        and entry.get("module") == "benchmarks.classic_jansen_fig10",
        "Jansen canonical Fig10 identity differs",
    )
    require(
        _digest(_file(ROOT, ENTRY).read_bytes()) == ENTRY_SHA == entry.get("sha256"),
        "Jansen prior entry bytes differ",
    )
    require(_digest(_file(ROOT, CODE).read_bytes()) == CODE_SHA, "Jansen supplement bytes differ")
    require(result_sha == RESULT_SHA, "reviewed Jansen PWM aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Jansen PWM result bytes differ")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["source"] == "Fig12/13 source clocks"
        and r["source_clocks_hz"] == dict(IFO=500, injection=500, observer=16000, pwm=3400)
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Jansen source/acceptance scope differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "Jansen exact source PDF differs",
    )
    rows = r["rows"]
    require(
        len(rows) == 6
        and sum(a["native_steps"] for a in rows) == 106464
        and sum(a["observer_samples"] for a in rows) == 19200
        and rows[-1]["saliency"] == 0
        and rows[-1]["angle_error_deg"] is None,
        "Jansen reviewed cases differ",
    )
    return dict(
        report=r, pdf_sha=PDF_SHA, entry_sha=ENTRY_SHA, code_sha=CODE_SHA, result_sha=result_sha
    )


def render_local_jansen_pwm_clock(p):
    r = p["report"]
    rows = r["rows"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Jansen/Lorenz 1995 经典5.5 · 原文PWM时钟补充</h4>",
        "<p>原 Fig.10 归一化审计目录及其命令保持不变。补充核验原始 Fig.12/13 的"
        "500 Hz 注入、16 kHz 采样/观测器、500 Hz IFO、3.4 kHz PWM。"
        "每注入周期32采样、6.8 PWM周期，不能按整数同步处理。</p><dl>",
        f"<dt>原始 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>原 Fig.10 目录代码 SHA-256</dt><dd><code>{_h(p['entry_sha'])}</code></dd>",
        f"<dt>补充时钟代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<p>原文改造前近似电阻0.47Ω、组合漏感4.5mH用于固定转子RL条件模型；"
        "母线100V、注入4V、±5%凸极、转子0.37rad、中心对齐SVPWM均为假设。"
        "没有真实感应电机滑差/趋肤效应、死区、原基波电流环或闭环Luenberger观测器。"
        "原生积分在实际PWM边界与采样点切割；独立旋转主轴精确常电压映射核对。"
        "丢弃40ms、保留200ms、每组3200点与100解调窗口。"
        "角度列是负序相位差的一半（模π），不是完整观测器实测精度。</p>",
        "<table><thead><tr><th>模型</th><th>PWM相位/周期</th><th>命令时刻</th>"
        "<th>全窗负序 mA</th><th>单周期幅值范围 mA</th><th>全窗角度偏差 °</th>"
        "<th>单周期最大偏差 °</th><th>积分步</th></tr></thead><tbody>",
    ]
    for a in rows:
        kind = "零凸极开关" if a["saliency"] == 0 else "开关" if a["switched"] else "平均保持"
        angle = "未定义" if a["angle_error_deg"] is None else f"{a['angle_error_deg']:.3f}"
        maxangle = (
            "未定义"
            if a["window_max_angle_error_deg"] is None
            else f"{a['window_max_angle_error_deg']:.3f}"
        )
        parts.append(
            f"<tr><td>{kind}</td><td>{a['pwm_phase_periods']:.1f}</td>"
            f"<td>{'中点' if a['midpoint'] else '起点'}</td>"
            f"<td>{1e3 * a['coherent_negative_A']:.3f}</td>"
            f"<td>{1e3 * a['window_negative_min_A']:.3f}–"
            f"{1e3 * a['window_negative_max_A']:.3f}</td>"
            f"<td>{angle}</td><td>{maxangle}</td><td>{a['native_steps']}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>理想连续5%凸极负序幅值14.167mA。开关相位及命令时间使偏差"
            "从平均保持约1.017°增至单周期最大18.172°。零凸极模型无可辨真实角度，"
            f"理想负序幅值 {rows[-1]['continuous_negative_A']:.3e} A，"
            f"但采样开关结果出现 {1e3 * rows[-1]['coherent_negative_A']:.3f}mA 假负序，"
            f"单周期最大 {1e3 * rows[-1]['window_negative_max_A']:.3f}mA。"
            "这是条件性采样污染，不是实际机器磁凸极。</p>",
            "<p>直接抽取至500Hz的故意错误分支（不是原IFO实现）产生"
            f"{min(a['invalid_direct_IFO_decimated_A'] for a in rows):.3f}–"
            f"{max(a['invalid_direct_IFO_decimated_A'] for a in rows):.3f}A 混叠信号。"
            "必须区分先以16kHz解调/滤波再降采样和直接抽取。</p>",
            "<h4>实际独立数值对照</h4><p>106464 原生积分步，19200保留采样，"
            "独立同输入主轴精确映射最大差 "
            f"{max(a['max_native_exact_error_A'] for a in rows):.3e} A。"
            "不能替代原机参数、真实PWM/采样同步、原始数据、死区补偿及观测器闭环。"
            "<strong>原始科学及独立硬件验收均未通过。</strong></p></div>",
        ]
    )
    return "".join(parts)
