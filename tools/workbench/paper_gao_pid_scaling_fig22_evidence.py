"""Private additive Gao 2003 classic2.3 Fig2.2 numeric evidence."""

import json
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
HISTORICAL_SHA = "eb3aa3ecceed4b27336c0a43accc0d0de8f550083948a1822ef830292ca9aa4f"
CODE = "benchmarks/classic_gao_pid_scaling_fig22.py"
CODE_SHA = "dcd9c5221811f50400643f666564c0a275531f94d7f557642a0277dd19bf0cb5"
CORE = "src/oeal/multiphysics.py"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
PDF_SHA = "c0c5c00c4618ad30c16d5a1b217e4089aa1a1176638a82ed44c5e1821b1ee030"
RESULT_SHA = "ab9ec9e7cf1c1545b8f97ddc729c9bb7b97086fe6275bd69aaaac84906273eab"
KEYS = (
    "original_measurement_d",
    "scaled_measurement_d",
    "original_reference_kick",
    "scaled_reference_kick",
    "scaled_unscaled_gains",
)
LABELS = (
    "原系统测量微分",
    "缩放测量微分",
    "原系统参考微分冲击",
    "缩放参考微分冲击",
    "错用未缩放增益",
)
PANELS = {"position": "位置", "zoom_position": "位置放大", "control": "控制量"}


def load_gao_pid_scaling_fig22_projection(result_path, result_sha, pdf_path, historical_row):
    saved = [a for a in classic_inventory()[0] if a.get("id") == "2.3"]
    require(
        isinstance(historical_row, dict)
        and len(saved) == 1
        and saved[0]["source_artifact_sha256"] == PDF_SHA
        and document_hash(saved[0]) == HISTORICAL_SHA
        and document_hash(historical_row) == HISTORICAL_SHA,
        "Gao classic2.3 historical identity differs",
    )
    for name, sha in ((CODE, CODE_SHA), (CORE, CORE_SHA)):
        require(_digest(_file(ROOT, name).read_bytes()) == sha, "Gao reviewed code/core differs")
    require(result_sha == RESULT_SHA, "exact reviewed Gao scaling aggregate required")
    result = Path(result_path).absolute()
    raw = _file(result.parent, result.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Gao scaling aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw
        and r["classic_id"] == "2.3"
        and r["source_sha256"] == PDF_SHA
        and r["source_simulation"] is True
        and r["source_clock"] is None
        and r["source_derivative_implementation"] is None
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Gao source or scope differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf
        and pdf.is_file()
        and pdf.stat().st_size == 159872
        and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "Gao exact original PDF differs",
    )
    branches = r["branches"]
    rows = r["source_graph"]
    require(
        len(rows) == 31
        and tuple(a["branch"] for a in branches) == KEYS
        and [a["selected_source_matches"] for a in branches] == [17, 12, 3, 5, 0]
        and [a["selected_source_count"] for a in branches] == [17, 14, 17, 14, 14]
        and sum(sum(a["steps"]) for a in branches) == 75134
        and r["normalized_grid_pairs"] == 1000
        and r["normalized_measurement_d_max_difference"] < 1e-11
        and r["analytic_margins"]["gain_margin_infinite"] is True
        and branches[-1]["independent_max_error"] is None,
        "Gao reviewed numerical outcome differs",
    )
    for a in rows:
        expected = (KEYS[0], KEYS[2]) if a["curve"] == "original" else (KEYS[1], KEYS[3], KEYS[4])
        require(
            a["panel"] in PANELS
            and a["curve"] in ("original", "scaled")
            and set(a["predictions"]) == set(expected),
            "Gao reviewed source row differs",
        )
    return dict(
        report=r,
        result_sha=RESULT_SHA,
        pdf_sha=PDF_SHA,
        code_sha=CODE_SHA,
        core_sha=CORE_SHA,
        historical_sha=HISTORICAL_SHA,
    )


def render_local_gao_pid_scaling_fig22(p):
    r = p["report"]
    a = r["analytic_margins"]
    s = r["source_reported_margins"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Gao ACC 2003 经典2.3 · Fig.2.2 PID自动缩放补充</h4>",
        "<p>保持原有18组108,000步及后续56组PD带宽336,000步（选定特征20/56粗匹配、"
        "负阻尼/全速噪声失败），本次是不同的原文Example 2.1单位阶跃仿真及环路裕度，"
        "不是实测硬件。与经典6.2摩擦辨识Gao 2017为不同论文。</p><dl>",
        f"<dt>原历史条目 SHA-256</dt><dd><code>{_h(p['historical_sha'])}</code></dd>",
        f"<dt>原PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>补充代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>原生RK4 SHA-256</dt><dd><code>{_h(p['core_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<p>源模型 1/(s²+s+1)，PID(3,1,2)；频率缩放10、增益缩放1时，"
        "模型1/((s/10)²+s/10+1)，Eq.2.8增益(3,10,.2)。"
        "令x=ω²，增益交越求x³−5x²−4x−1=0；"
        "环路分子乘分母共轭的虚部−ω(1+2ω⁴)&lt;0，不存在有限负实轴交越。</p>",
        "<table><thead><tr><th>指标</th><th>原文印刷</th><th>独立解析</th></tr></thead><tbody>",
        f"<tr><td>原增益交越 rad/s</td><td>{s['original_cross_rad_s']:.4f}</td>"
        f"<td>{a['original_cross_rad_s']:.10f}</td></tr>",
        f"<tr><td>缩放增益交越 rad/s</td><td>{s['scaled_cross_rad_s']:.3f}</td>"
        f"<td>{a['scaled_cross_rad_s']:.10f}</td></tr>",
        f"<tr><td>相位裕度 °（两系统）</td><td>{s['phase_margin_deg']:.3f}</td>"
        f"<td>{a['phase_margin_deg']:.10f}</td></tr>",
        "<tr><td>增益裕度</td><td>无穷</td><td>无有限负实轴交越</td></tr></tbody></table>",
        "<p>增益交越不是闭环−3dB带宽；这里为连续环路，不辨识真实采样时钟。</p>",
        "<h4>31个原仿真图形位置/控制量盒</h4>",
        "<p>原PDF第2页250dpi蓝色原曲线（17盒）和绿色虚线缩放曲线（14盒），"
        "局部±2列色迹包络加±2行容差，仅比较时间中心，不补虚线空缺。"
        "不是测量或统计置信区间，不联合传播时间/标定误差。"
        "原系统比较0–10s，缩放仅0–1s；表中归一化位置/控制量均非电流或力矩。</p>",
        "<table><thead><tr><th>曲线/量</th><th>时间中心 s（盒）</th><th>源色迹盒</th>"
        "<th>测量微分</th><th>参考微分冲击</th><th>错用未缩放增益</th></tr></thead><tbody>",
    ]
    for row in r["source_graph"]:
        t0, t1 = row["time_box_s"]
        lo, hi = row["value_box"]
        prefix = "original" if row["curve"] == "original" else "scaled"
        keys = (prefix + "_measurement_d", prefix + "_reference_kick", "scaled_unscaled_gains")
        cells = []
        for key in keys:
            v = row["predictions"].get(key)
            cells.append(
                "不适用"
                if v is None
                else f"{v['value']:.6f} · " + ("盒内" if v["center_in_ink_box"] else "不匹配")
            )
        name = ("原·" if prefix == "original" else "缩放·") + PANELS[row["panel"]]
        parts.append(
            f"<tr><td>{name}</td><td>{row['time_s']:.4f} [{t0:.4f}, {t1:.4f}]</td>"
            f"<td>[{lo:.6f}, {hi:.6f}]</td><td>{cells[0]}</td>"
            f"<td>{cells[1]}</td><td>{cells[2]}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><h4>75,134次原生RK4与独立解析留数</h4>",
            "<table><thead><tr><th>条件</th><th>粗/细步数</th><th>粗/细独立最大误差</th>"
            "<th>两网格差</th><th>匹配数</th></tr></thead><tbody>",
        ]
    )
    for label, b in zip(LABELS, r["branches"], strict=True):
        err = b["independent_max_error"]
        err_text = "无独立解析，仅双网格" if err is None else f"{err[0]:.3e} / {err[1]:.3e}"
        parts.append(
            f"<tr><td>{label}</td><td>{b['steps'][0]} / {b['steps'][1]}</td>"
            f"<td>{err_text}</td><td>{b['grid_max_difference']:.3e}</td>"
            f"<td>{b['selected_source_matches']}/{b['selected_source_count']}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table>",
            f"<p>1000归一化共同检查点，正确缩放位置和控制量最大差{r['normalized_measurement_d_max_difference']:.3e}；"
            f"错误未缩放增益最大差{r['normalized_unscaled_gains_max_difference']:.6f}。"
            "归一化粗/细步长上限2/1ms（缩放后0.2/0.1ms）。"
            "独立留数D=s³+3s²+4s+1，零初值是本次条件；"
            "参考微分单位阶跃含理想冲击，产生初速度跳变，冲击本身不与有限图示控制量比较。</p>",
            "<p>测量微分候选17/17、12/14，缩放位置放大0.8006s及控制量0.1570s保留不匹配；"
            "参考微分候选3/17、5/14，错用增益0/14。"
            "原作者求解器、数字时钟、实际初态、微分实现及原始数值数据未知，不判定作者错误，"
            "不认定完整论文或硬件验证。</p></div>",
        ]
    )
    return "".join(parts)
