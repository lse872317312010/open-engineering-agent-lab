"""Additive numerical-only De Luca classic8.5 balloon display evidence."""

import json
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/IROS.2006.282053"
HISTORICAL_SHA = "9f1360c12d9b5ae59818713281803a936ae2846601dafcabc28e2d0cf6e07b53"
PDF_SHA = "af39f2424cf90ab87cebc397d0f8c6c6954b5feb2f98eac0bb3d4f08b3f424db"
CODE = "benchmarks/classic_deluca_balloon_display.py"
CODE_SHA = "0d125906e6d7b38d030580c06f659bfbb5a0daf14df128bc4ae16f24b3856cfa"
CORE = "src/oeal/multiphysics.py"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
RESULT_SHA = "b8e74cf580f82495cd9173842907c1b0ed1997b14ce256d8910fc002453f3995"


def load_deluca_balloon_display_projection(result_path, result_sha, pdf_path, historical_row):
    saved = [a for a in classic_inventory()[0] if a.get("id") == "8.5"]
    require(
        isinstance(historical_row, dict)
        and len(saved) == 1
        and saved[0]["source_artifact_sha256"] == PDF_SHA
        and document_hash(saved[0]) == HISTORICAL_SHA
        and document_hash(historical_row) == HISTORICAL_SHA,
        "De Luca historical classic8.5 row differs",
    )
    require(_digest(_file(ROOT, CODE).read_bytes()) == CODE_SHA, "De Luca display code differs")
    require(_digest(_file(ROOT, CORE).read_bytes()) == CORE_SHA, "De Luca native core differs")
    require(result_sha == RESULT_SHA, "reviewed De Luca display aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "De Luca display aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["core_sha256"] == CORE_SHA
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False
        and r["source_KI_per_s"] == 25
        and r["nominal_residual_filter_time_s"] == 0.04,
        "De Luca reviewed source scope differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf
        and pdf.is_file()
        and pdf.stat().st_size == 1168436
        and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "De Luca original PDF differs",
    )
    rows = r["rows"]
    require(
        [(a["speed"], a["strategy"], a["color"]) for a in rows]
        == [
            (s, i, c)
            for s in ("slow", "fast")
            for i, c in ((0, "magenta"), (2, "yellow"), (3, "green"))
        ]
        and all(
            0 < a["residual_support"] <= 111
            and 0 < a["velocity_support"] <= 111
            and 0 < a["supported_proxy_intervals"] <= 110
            for a in rows
        )
        and sum(a["supported_proxy_intervals"] for a in rows) == 656
        and max(a["independent_integral_max_error"] for a in rows) < 1e-14,
        "De Luca reviewed display support differs",
    )
    return dict(
        report=r,
        pdf_sha=PDF_SHA,
        code_sha=CODE_SHA,
        core_sha=CORE_SHA,
        historical_sha=HISTORICAL_SHA,
        result_sha=result_sha,
    )


def render_local_deluca_balloon_display(p):
    r = p["report"]
    rows = r["rows"]
    labels = {"magenta": "品红", "yellow": "黄", "green": "绿"}
    target = {"slow": "慢", "fast": "快"}
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · De Luca 2006 经典8.5 · Fig.3–6 气球实验显示补充</h4>",
        "<p>保留原 Eq.20–25 储能与不等式面板、原残差模型及历史证据。"
        "本次只读源图中关节4的残差和速度显示数字，不重构原始记录；"
        "三种可区分颜色，策略1/4未量化，缺失为未提供而非0。"
        "0.45–1.00s预先声明窗口，5ms中心网格，240dpi，"
        "横向±3px、纵向±1.5px及纵轴锚点±1px；横轴标定固定。"
        "图形盒不等于统计置信区间，也不保证连续时间或全记录的峰值。</p><dl>",
        f"<dt>原PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>历史条目 SHA-256</dt><dd><code>{_h(p['historical_sha'])}</code></dd>",
        f"<dt>补充代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>原生核心 SHA-256</dt><dd><code>{_h(p['core_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<table><thead><tr><th>条件/策略/色</th><th>残差/速度支持列</th>"
        "<th>残差峰值 Nm（中心/盒）</th><th>速度最小值 °/s（中心/盒）</th>"
        "<th>连续双支持区间</th><th>有符号图示乘积积分代理</th></tr></thead><tbody>",
    ]
    for a in rows:
        lo, hi = a["residual_peak_box_Nm"]
        vlo, vhi = a["reverse_velocity_min_box_deg_s"]
        parts.append(
            f"<tr><td>{target[a['speed']]}/{a['strategy']}/{labels[a['color']]}</td>"
            f"<td>{a['residual_support']}/111；{a['velocity_support']}/111</td>"
            f"<td>{a['residual_peak_center_Nm']:.5f} [{lo:.5f}, {hi:.5f}]</td>"
            f"<td>{a['reverse_velocity_min_center_deg_s']:.5f} [{vlo:.5f}, {vhi:.5f}]</td>"
            f"<td>{a['supported_proxy_intervals']}/110</td>"
            f"<td>{a['residual_velocity_signed_proxy']:.6f}</td></tr>"
        )
    error = max(a["independent_integral_max_error"] for a in rows)
    parts.extend(
        [
            "</tbody></table><p>快速条件绿/品红残差峰值图形盒交叠，黄线盒低于品红。"
            "该结果只说明声明采样窗口的观察器残差显示，残差不是接触转矩，"
            "不能据此判断真实峰值接触载荷或策略安全性。"
            "源增益 KI=25s⁻¹，名义一阶残差滤波40ms；未反卷积、未估计真实接触力。</p>",
            f"<p>656/660双支持连续区间，现有OEAL原生RK4"
            f"与独立二次乘积积分参考最大数值差 {error:.3e}。"
            "条件代理仅将两个图示中心值按共同显示时间与角度SI换算后相乘、积分。"
            "仪器同步未验证；没有缺失点填充。各曲线积分支持范围不同，"
            "不能直接比较这些总量。负号不代表实际能量耗散；"
            "代理不是碰撞功、冲量、HIC或安全证据。"
            "没有安全排序、操作建议、原机器人复现、人体实验或硬件验收。</p></div>",
        ]
    )
    return "".join(parts)
