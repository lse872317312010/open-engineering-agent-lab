"""Original Briz L-estimate sensitivity display supplement, historical classic5.1."""

import json
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
TITLE = "Analysis and design of current regulators using complex vectors"
URL = "https://www.researchgate.net/publication/3170944_Analysis_and_design_of_current_regulators_using_complex_vectors"
PDF_SHA = "4a9eceec77308795d1db86506f5a90f2777018a0abeff42d375c64e1dd56aa10"
CODE = "benchmarks/classic_briz_l_sensitivity.py"
CODE_SHA = "dd962a119f07ab9dc624ff1e1309873a29daccca24a9365f391ca85100c09a84"
RESULT_SHA = "128a81637f6ec33ac74db6402da96f6d794dc1f73755a9a42b3f94b960cf5811"


def load_briz_l_sensitivity_projection(result_path, result_sha, pdf_path, historical_row):
    require(
        historical_row.get("id") == "5.1"
        and historical_row.get("title") == TITLE
        and historical_row.get("source_pointer") == URL
        and historical_row.get("source_artifact_sha256") == PDF_SHA
        and "examples/paper/classic_briz.json" in historical_row.get("model_specs", []),
        "Briz historical identity differs",
    )
    require(_digest(_file(ROOT, CODE).read_bytes()) == CODE_SHA, "Briz L sensitivity code differs")
    require(result_sha == RESULT_SHA, "reviewed Briz L sensitivity aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Briz L sensitivity aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw
        and r["source_sha256"] == PDF_SHA
        and r["doi"] == "10.1109/28.845057"
        and r["source"] == "Fig14/15 p822 source analytical FRF"
        and r["source_parameters"] == dict(R_ohm=1.1, L_H=0.0037, bw_Hz=200.0, fe_Hz=200.0)
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Briz original source/acceptance differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "Briz exact source PDF differs",
    )
    rows = r["rows"]
    require(
        len(rows) == 12
        and sum(a["native_steps"] for r in rows for a in r["checks"]) == 120000
        and len(r["conditional_sensitivity"]) == 4
        and len(r["label_order"]) == 4,
        "Briz reviewed conditions differ",
    )
    return dict(report=r, pdf_sha=PDF_SHA, code_sha=CODE_SHA, result_sha=result_sha)


def render_local_briz_l_sensitivity(p):
    r = p["report"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Briz 2000 经典5.1 · Fig.14/15 电感估计敏感度补充</h4>",
        "<p>绑定既有经典5.1历史条目及原算法模型，不替换 Fig.11 名义频响、"
        "Fig.12/13 实验阶跃未匹配或 Fig.17 证据。原 Fig.14/15 是分析频响，"
        "不是实际新的硬件扫频测量。</p><dl>",
        f"<dt>原始 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>补充代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<p>源 Table I R=1.1Ω、L=3.7mH、200Hz环带宽与200Hz同步频率；"
        "定子频率 f 转换为同步 s=j2π(f−fe)。比较传统交叉解耦与复矢量积分器，"
        "两种标签解释：实际L不变、估计L=.8/1/1.2倍并按估计调Kp，"
        "或实际L变化、估计/调参保持名义值。无PWM、采样延迟或非线性。</p>",
        "<table><thead><tr><th>调节器</th><th>L解释</th><th>倍数</th>"
        "<th>无标签幅相墨迹最大距离 px</th><th>原生谐波参考最大差 A</th>"
        "</tr></thead><tbody>",
    ]
    for a in r["rows"]:
        d = max(
            v[k]
            for v in a["checks"]
            for k in ("nearest_unlabeled_mag_ink_px", "nearest_unlabeled_phase_ink_px")
        )
        err = max(v["native_max_current_error"] for v in a["checks"])
        name = "交叉解耦" if a["regulator"] == "cross" else "复矢量"
        label = "估计变化" if a["branch"] == "estimate" else "实际变化"
        parts.append(
            f"<tr><td>{name}</td><td>{label}</td><td>{a['multiplier']:.1f}</td>"
            f"<td>{d:.3f}</td><td>{err:.3e}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>源图十个频率列，独立幅相共240个最近无标签深色墨迹距离。"
            "估计变化分支120个点均小于0.836px；实际变化分支也接近曲线集合（≤2.014px），"
            "所以最近墨迹不能唯一绑定曲线，且可能受文字/重合线影响。"
            "另据源图高正频尾端的1.2L与0.8L标签排序独立区分。</p>",
            "<table><thead><tr><th>调节器</th><th>L解释</th><th>1.2L幅值较高</th>"
            "<th>1.2L相位较高</th><th>源标签排序</th></tr></thead><tbody>",
        ]
    )
    for a in r["label_order"]:
        name = "交叉解耦" if a["regulator"] == "cross" else "复矢量"
        label = "估计变化" if a["branch"] == "estimate" else "实际变化"
        mag = a["high_label_magnitude_greater"]
        phase = a["high_label_phase_greater"]
        parts.append(
            f"<tr><td>{name}</td><td>{label}</td><td>{'是' if mag else '否'}</td>"
            f"<td>{'是' if phase else '否'}</td><td>{'支持' if mag and phase else '不符'}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><h4>实际条件模型的复数频响差（相对名义）</h4>",
            "<p>仅对估计变化分支，−800…800Hz、1Hz间隔扫描复数幅相合成差，"
            "不是单纯幅值差、不是原作者测量。比较同步频率附近与静止坐标DC附近100Hz半窗。</p>",
            "<table><thead><tr><th>调节器 / L倍数</th><th>最大 |ΔH|</th>"
            "<th>峰频 Hz</th><th>同步附近平均 |ΔH|</th><th>DC附近平均 |ΔH|</th>"
            "</tr></thead><tbody>",
        ]
    )
    for a in r["conditional_sensitivity"]:
        name = "交叉解耦" if a["regulator"] == "cross" else "复矢量"
        parts.append(
            f"<tr><td>{name}/{a['multiplier']:.1f}</td><td>{a['peak_complex_change']:.5f}</td>"
            f"<td>{a['peak_frequency_hz']}</td><td>{a['mean_near_synchronous']:.5f}</td>"
            f"<td>{a['mean_near_stationary_dc']:.5f}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>实际120个谐波条件、120000个原生RK4积分步，"
        "独立复数状态矩阵稳态核对与闭式传函一致，最大原生电流差≤5.772e−11A。"
        "此条件下复矢量分支同步附近敏感度更低，但不等于各频率、各逆变器或任意参数更好。"
        "真实数字电流环和原实验工况仍未知。<strong>完整原文科学及独立硬件未通过。</strong></p></div>"
    )
    return "".join(parts)
