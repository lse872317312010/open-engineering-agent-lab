"""Private read-only projection of reviewed Han Eq.26 full ADRC aggregates."""

import json
import math
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = "10.1109/tie.2008.2011621"
REPORT_DOI = "10.1109/TIE.2008.2011621"
ENTRY = "benchmarks/classic_han_full_adrc.py"
MODULE = "benchmarks.classic_han_full_adrc"
ROOT = Path(__file__).resolve().parents[2]
SOURCE_SHA = "998033a7bb6c45cc25f52f9181d655ad678179b810473bfd318934c42c282e51"
REVIEWED_CODE_SHA = "98fb8fb7afbfab2c371a68d87e07e7331bc4d75f2c2af9226d4e0a65b84d7764"
REVIEWED_RESULT_SHA = "0a24d56228a40e3f98c41cd96f85d095062deecedcc84ef577085c4e8e1c03f6"


def _json(raw):
    def unique(items):
        data = {}
        for key, value in items:
            require(key not in data, "duplicate Han ADRC JSON key")
            data[key] = value
        return data

    r = json.loads(raw, object_pairs_hook=unique)
    require(
        type(r) is dict
        and (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Han ADRC aggregate JSON",
    )
    return r


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def load_han_full_adrc_projection(result_path, result_sha, pdf_path, catalog_row):
    """Verify exact reviewed local files and canonical classic2.4 binding."""
    require(result_sha == REVIEWED_RESULT_SHA, "reviewed Han ADRC result identity required")
    entry = catalog_row.get("entrypoint")
    ref = catalog_row.get("cohort_ref")
    require(
        catalog_row.get("doi") == DOI
        and catalog_row.get("input_policy") == "operator_local"
        and catalog_row.get("intake_cohort") == "classic36"
        and isinstance(ref, dict)
        and ref.get("group") == "classic"
        and ref.get("id") == "2.4"
        and isinstance(entry, dict)
        and entry.get("path") == ENTRY
        and entry.get("module") == MODULE,
        "catalog does not bind reviewed Han full ADRC entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(
        code_sha == REVIEWED_CODE_SHA == entry.get("sha256"),
        "reviewed Han ADRC entrypoint bytes differ",
    )
    result = Path(result_path).absolute()
    raw = _file(result.parent, result.name).read_bytes()
    require(_digest(raw) == result_sha, "Han ADRC aggregate result identity differs")
    r = _json(raw)
    require(
        r["doi"] == REPORT_DOI
        and r["source_sha256"] == SOURCE_SHA
        and r["source"] == "Eq11, Eq18, Eq19, Eq22/23, Eq26 and Fig2"
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Han ADRC source or acceptance identity differs",
    )
    pdf = Path(pdf_path).absolute()
    require(pdf.resolve() == pdf, "linked Han source PDF")
    require(
        _digest(_file(pdf.parent, pdf.name).read_bytes()) == SOURCE_SHA, "wrong original Han PDF"
    )
    require(
        r["assumed"]
        == dict(
            c=1.0,
            disturbance_gamma=1.0,
            duration_s=8.0,
            plant_b=1.0,
            r=20.0,
            r0=20.0,
            reference_step=1.0,
            step_s=0.2,
        )
        and r["scope"]
        == "conditional complete nonlinear ADRC normalized plant, not author numerical trajectory",
        "Han ADRC conditional fixture differs",
    )
    rows = r["cases"]
    expected = [
        (v, o, b, 0.002, 4, None, "actual")
        for v in ("printed", "dimensional")
        for o in ("listed", "predict")
        for b in (0.5, 1.0, 1.5)
    ]
    expected += [
        ("dimensional", "predict", 1.0, 0.002, 20, None, "actual"),
        ("dimensional", "predict", 1.0, 0.001, 4, None, "actual"),
        ("dimensional", "predict", 1.0, 0.002, 4, 2.0, "actual"),
        ("dimensional", "predict", 1.0, 0.002, 4, 2.0, "raw"),
    ]
    require(
        len(rows) == 16
        and sum(c["ticks"] for c in rows) == 65206
        and sum(c["native_steps"] for c in rows) == 65222,
        "Han ADRC run counts differ",
    )
    for i, (c, ex) in enumerate(zip(rows, expected, strict=True)):
        require(
            tuple(
                c[k] for k in ("variant", "ordering", "b0", "h_s", "h1_factor", "limit", "feedback")
            )
            == ex
            and all(
                _number(c[k]) and c[k] >= 0
                for k in (
                    "tracking_rms",
                    "td_tracking_rms",
                    "effective_disturbance_rms",
                    "peak_abs_error",
                    "peak_abs_control",
                    "peak_raw_control",
                    "independent_local_max",
                )
            )
            and _number(c["final_position"])
            and _number(c["final_td_position"])
            and all(
                len(c[key]) == length and all(_number(x) and x >= 0 for x in c[key])
                for key, length in (
                    ("local_controller_by_component_max", 5),
                    ("closed_loop_controller_by_component_max", 5),
                    ("same_input_plant_position_speed_max", 2),
                    ("closed_loop_plant_position_speed_max", 2),
                )
            )
            and max(c["same_input_plant_position_speed_max"]) < 1e-9
            and c["independent_local_max"] < 1e-8
            and c["terminated_scope_exceeded"] is (i == 15),
            "Han ADRC case or independent numerical scope differs",
        )
        if i == 15:
            require(
                c["ticks"] == 1206
                and c["clipped_ticks"] == 1104
                and c["terminal_rms"] is None
                and c["executed_time_s"] == 2.412
                and c["peak_raw_control"] > 1000,
                "Han ADRC aborted raw-input case differs",
            )
        else:
            require(
                c["ticks"] == round(8 / c["h_s"])
                and c["executed_time_s"] == 8.0
                and _number(c["terminal_rms"])
                and c["terminal_rms"] >= 0,
                "Han ADRC completed case differs",
            )
    require(
        rows[4]["terminal_rms"] > 0.7
        and rows[10]["terminal_rms"] < 1e-6
        and rows[6]["closed_loop_plant_position_speed_max"][1] > 0.1
        and rows[6]["independent_command_max"] > 100
        and rows[9]["closed_loop_plant_position_speed_max"][1] < 1e-8
        and rows[14]["clipped_ticks"] == 3895
        and rows[14]["tracking_rms"] > 1.0,
        "Han ADRC retained counterexample differs",
    )
    return dict(report=r, code_sha=code_sha, pdf_sha=SOURCE_SHA, result_sha=result_sha)


def render_local_han_full_adrc(p):
    """Actual 16 aggregates, conditional model not source figure or waveform."""
    rows = p["report"]["cases"]
    printed, dim = rows[4], rows[10]
    divergence, predict = rows[6], rows[9]
    applied, raw = rows[14], rows[15]
    samepos = max(c["same_input_plant_position_speed_max"][0] for c in rows)
    samevel = max(c["same_input_plant_position_speed_max"][1] for c in rows)
    localmax = max(c["independent_local_max"] for c in rows)
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Han 2009 Eq.26 完整非线性 ADRC · 经典2.4</h4>",
        "<p>原文 Eq.11/18/19/22/23/26 与 Fig.2 已核对。此前验证 TD 和线性 ESO，"
        "本面板是非线性 TD—ESO—fhan 反馈的组合闭环。"
        "显示实际运行的汇总，不生成未保存的波形，也不推断作者原始实验数值。</p><dl>",
        f"<dt>原始 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>可信结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<h4>结构与条件 · 归一化二阶模型</h4>",
        "<p>阶跃参考 → TD → 非线性误差反馈；量测 y → ESO → 扰动估计 z₃，"
        "控制量 u=−(fhan(e₁,ce₂,r,h₁)+z₃)/b₀ 进入原生二阶模型。"
        "Eq.23 离散增益 β₀₁=1、β₀₂=1/(2√h)、β₀₃=2/(25h^1.2)，"
        "fal 指数 0.5/0.25、δ=h。Eq.19 采用显式归一化 b=γ=1、"
        "F(t)=γ sign(sin((0.001/h)t))、0.2 s 单位阶跃、8 s 窗口、r₀=r=20、c=1；"
        "不表示作者确定的电机或执行器参数。</p>",
        "<p>Eq.11 保留原印刷 d=h·r² 与量纲一致候选 d=h²·r；"
        "不宣布论文错误或作者实际采用哪支。listed 采用上一周期保持输入更新 ESO 后命令输出，"
        "predict 采用旧状态命令并把本周期实际输入用于前向 ESO 更新。"
        "二者是明确的时序解释，非作者已证实实现。另保留 ±2 条件限幅下 actual/raw 输入对照。"
        "归一化状态幅值超过 1000 时停止，仅为数值范围守卫，不是实际安全极限。</p>",
        "<h4>真实计算汇总 · 16 组 / 65206 控制拍 / 65222 原生积分段</h4>",
        "<p>各指标为归一化量，RMS 分别对原始阶跃、TD 轨迹及最后 1 s。"
        "有效扰动误差按更新 z₃ 与 F+(b−b₀)u 的明确对应时刻计算。"
        "raw 限幅反馈失败工况提前停止，末段 RMS 不可用。</p>",
        "<table><thead><tr><th>d 分支</th><th>时序</th><th>b₀</th><th>h ms</th><th>h₁/h</th>"
        "<th>限幅/反馈</th><th>控制拍</th><th>阶跃 RMS</th><th>TD RMS</th><th>末段 RMS</th>"
        "<th>有效扰动 RMS</th><th>峰值 |u|</th><th>限幅拍</th></tr></thead><tbody>",
    ]
    for c in rows:
        label = "原印刷" if c["variant"] == "printed" else "量纲一致"
        limit_label = "不限" if c["limit"] is None else f"±2 / {c['feedback']}"
        tail = f"{c['terminal_rms']:.3e}" if c["terminal_rms"] is not None else "无（提前停止）"
        parts.append(
            f"<tr><th>{label}</th><td>{_h(c['ordering'])}</td><td>{c['b0']:g}</td>"
            f"<td>{c['h_s'] * 1e3:g}</td><td>{c['h1_factor']}</td><td>{_h(limit_label)}</td>"
            f"<td>{c['ticks']}</td><td>{c['tracking_rms']:.6f}</td>"
            f"<td>{c['td_tracking_rms']:.6f}</td><td>{tail}</td>"
            f"<td>{c['effective_disturbance_rms']:.6f}</td>"
            f"<td>{c['peak_abs_control']:.6f}</td><td>{c['clipped_ticks']}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><h4>不同 d、时序及输入增益的条件性反例</h4>",
            f"<p>标称 predict：原印刷分支末端 TD/plant "
            f"{printed['final_td_position']:.6f}/{printed['final_position']:.6f}，"
            f"最后 1 s RMS {printed['terminal_rms']:.6f}；量纲一致候选末端 TD/plant "
            f"{dim['final_td_position']:.6f}/{dim['final_position']:.6f}，"
            f"最后 1 s RMS {dim['terminal_rms']:.3e}。这是本尺度的对照，不是原文修正结论。</p>",
            f"<p>b₀=.5 的量纲一致 listed/predict 有效扰动 RMS "
            f"{divergence['effective_disturbance_rms']:.6f}/{predict['effective_disturbance_rms']:.6f}，"
            "尽管阶跃跟踪 RMS 接近，不能据此认定 ESO 估计准确或鲁棒。</p>",
            "<h4>限幅反馈：实际输入与未经限幅的原始命令</h4>",
            f"<p>±2 actual 分支运行 8 s，{applied['clipped_ticks']} 拍限幅，"
            f"阶跃 RMS {applied['tracking_rms']:.6f}，末段 RMS {applied['terminal_rms']:.6f}。"
            f"raw 分支 {raw['ticks']} 拍、{raw['executed_time_s']:.3f} s 触及数值范围守卫，"
            f"{raw['clipped_ticks']} 拍限幅、峰值原始命令 {raw['peak_raw_control']:.6f}，"
            "末段 RMS 不可用。"
            "这是附加执行器假设下的反例，不是作者原始硬件测试。</p>",
            "<h4>独立参考：相同输入的植物误差不等于全闭环吻合</h4><dl>",
            f"<dt>全组同保持输入独立位置误差最大</dt><dd>{samepos:.3e}</dd>",
            f"<dt>全组同保持输入独立速度误差最大</dt><dd>{samevel:.3e} /s</dd>",
            f"<dt>同状态局部独立转移最大数值差</dt><dd>{localmax:.3e}"
            "（不同归一化分量不得作为一种物理量）</dd>",
            f"<dt>listed b₀=.5 独立闭环位置/速度最大差</dt>"
            f"<dd>{divergence['closed_loop_plant_position_speed_max'][0]:.6f}/"
            f"{divergence['closed_loop_plant_position_speed_max'][1]:.6f} /s（速度）</dd>",
            "<dt>listed b₀=.5 独立闭环命令最大差</dt>"
            f"<dd>{divergence['independent_command_max']:.6f}</dd>",
            f"<dt>predict b₀=.5 独立闭环位置/速度最大差</dt>"
            f"<dd>{predict['closed_loop_plant_position_speed_max'][0]:.3e}/"
            f"{predict['closed_loop_plant_position_speed_max'][1]:.3e} /s（速度）</dd>",
            "</dl><p>独立全闭环 listed b₀=.5 轨迹不一致，作为失败保留，"
            "不能以局部一致或同保持输入植物一致代替全闭环鲁棒验证；"
            "实际采样时序及 d 的作者含义、原始参考/扰动/设备参数和原始实验未获取。"
            "<strong>完整原文数值复现及独立硬件门槛均未通过。</strong></p></div>",
        ]
    )
    return "".join(parts)
