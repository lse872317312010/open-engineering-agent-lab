"""Private numerical Briz classic5.1 Fig21 evidence supplement."""

import json
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/28.845057"
HISTORICAL_SHA = "0024df6aa225d9094e46448fb21581e3289d0fefa82c7ad3796bcb0915a0154e"
CODE = "benchmarks/classic_briz_induction_fig21.py"
CODE_SHA = "bdae5b32360e05cc1432122217b3a16a994cc378ee89958aa3cbde1165fb953e"
CORE = "src/oeal/multiphysics.py"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
PDF_SHA = "4a9eceec77308795d1db86506f5a90f2777018a0abeff42d375c64e1dd56aa10"
RESULT_SHA = "78166a72589c66ef1376b46ad86d8e4fbf4961cd432d66a082460a4409ed8162"
COUNTS = ((1, 1, 2), (5, 1, 4), (8, 6, 5), (3, 4, 5), (2, 4, 5), (3, 3, 5))


def load_briz_induction_fig21_projection(result_path, result_sha, pdf_path, historical_row):
    saved = [a for a in classic_inventory()[0] if a.get("id") == "5.1"]
    require(
        isinstance(historical_row, dict)
        and len(saved) == 1
        and saved[0]["source_artifact_sha256"] == PDF_SHA
        and document_hash(saved[0]) == HISTORICAL_SHA
        and document_hash(historical_row) == HISTORICAL_SHA,
        "Briz historical classic5.1 identity differs",
    )
    for path, sha in ((CODE, CODE_SHA), (CORE, CORE_SHA)):
        require(_digest(_file(ROOT, path).read_bytes()) == sha, "Briz reviewed code/core differs")
    require(result_sha == RESULT_SHA, "reviewed Briz Fig21 aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Briz Fig21 aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["core_sha256"] == CORE_SHA
        and r["source_eq10_literal_dimension_issue"] is True
        and r["source_rated_slip_Hz"] is None
        and r["conditional_command_q_A"] == -25
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Briz Fig21 scope differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf
        and pdf.is_file()
        and pdf.stat().st_size == 255219
        and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "Briz exact original PDF differs",
    )
    rows = r["rows"]
    require(
        [(a["kind"], a["zero_multiplier"]) for a in rows]
        == [(kind, k) for kind in ("classical", "complex") for k in (0.5, 1.0, 2.0)]
        and all(len(a["points"]) == 8 for a in rows)
        and sum(p["lower_axis_censored"] for a in rows for p in a["points"]) == 8
        and all(
            (p["visible_union_A"][0] is None) == p["lower_axis_censored"]
            for a in rows
            for p in a["points"]
        )
        and all([b["slip_Hz"] for b in a["branches"]] == [0.0, 3.0, 6.0] for a in rows)
        and tuple(tuple(b["visible_union_matches"] for b in a["branches"]) for a in rows) == COUNTS
        and sum(b["native_steps"] + b["fine_steps"] for a in rows for b in a["branches"]) == 37800,
        "Briz Fig21 reviewed actual scope differs",
    )
    return dict(
        report=r,
        pdf_sha=PDF_SHA,
        code_sha=CODE_SHA,
        core_sha=CORE_SHA,
        historical_sha=HISTORICAL_SHA,
        result_sha=result_sha,
    )


def render_local_briz_induction_fig21(p):
    r = p["report"]
    rows = r["rows"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Briz 2000 经典5.1 · Fig.21 感应电机q轴阶跃补充</h4>",
        "<p>保留原经典历史条目、RL Fig.12/13、Fig.17显式反电势解耦及Fig.14/15敏感度证据。"
        "本次 Fig.21 原实验6图均未显式反电势解耦，"
        "上排传统PI，下排复矢量PI。360dpi，8个固定阶跃后时标/图，"
        "横/纵±2px固定轴标定，不是统计置信区间。图中命令及实测均为黑色，"
        "无法总是分离，故仅保留可见墨迹并集，不是实测样本区间。"
        "下轴附近截断的8个下界保留null，不推定隐藏数据。</p><dl>",
        f"<dt>原PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>历史条目 SHA-256</dt><dd><code>{_h(p['historical_sha'])}</code></dd>",
        f"<dt>补充代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>原生核心 SHA-256</dt><dd><code>{_h(p['core_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<p>Table II r′s=.82Ω、Lσs=5.5mH、Lm=148mH、Lr=150mH、Rr=.36Ω，"
        "160Hz同步频率、200Hz设计带宽。原 Eq.10 排印 r′s+jωe 阻抗和存在量纲歧义，"
        "仅以物理量纲一致的 jωeLσs 候选建立三状态模型，不认定作者错误。"
        "固定转差0/3/6Hz、−25A阶跃均为条件假设，"
        "原额定转差和实际旋转速度未知，不是辨识结果。"
        "无原PWM、观测器、饱和及原始同步实验数据。</p>",
    ]
    for a in rows:
        label = "传统PI" if a["kind"] == "classical" else "复矢量PI"
        parts.extend(
            [
                f"<h4>{label} · 零点倍率 {a['zero_multiplier']:.1f}</h4>",
                "<table><thead><tr><th>阶跃后ms</th><th>源墨迹并集 A</th>"
                "<th>0Hz条件</th><th>3Hz条件</th><th>6Hz条件</th></tr></thead><tbody>",
            ]
        )
        for i, q in enumerate(a["points"]):
            lo, hi = q["visible_union_A"]
            lower = "null（截断）" if lo is None else f"{lo:.3f}"
            cells = []
            for b in a["branches"]:
                val = b["values_A"][i]
                matched = (lo is None or lo <= val) and val <= hi
                cells.append(f"{val:.3f} · " + ("并集内" if matched else "不匹配"))
            parts.append(
                f"<tr><td>{1000 * q['time_after_step_s']:.0f}</td>"
                f"<td>[{lower}, {hi:.3f}]</td>"
                f"<td>{cells[0]}</td><td>{cells[1]}</td><td>{cells[2]}</td></tr>"
            )
        parts.extend(
            [
                "</tbody></table><table><thead><tr><th>转差假设Hz</th><th>并集内点数</th>"
                "<th>100µs 原生步数 / 独立误差 A</th>"
                "<th>50µs 原生步数 / 独立误差 A</th></tr></thead><tbody>",
            ]
        )
        for b in a["branches"]:
            parts.append(
                f"<tr><td>{b['slip_Hz']:.0f}</td><td>{b['visible_union_matches']}/8</td>"
                f"<td>{b['native_steps']} / {b['independent_error_A']:.6e}</td>"
                f"<td>{b['fine_steps']} / {b['fine_independent_error_A']:.6e}</td></tr>"
            )
        parts.append("</tbody></table>")
    parts.append(
        "<p>18个条件分支实际共37800步原生RK4，与独立仿射矩阵特征分解参考比较。"
        "单个分支即使8/8均在墨迹并集，也不能证明实测吻合；"
        "没有统一条件下6图精确匹配。所有不匹配保留，未调转差拟合。"
        "仅验证条件模型数值执行，不宣称原作者完整控制框架、闭环实验或独立硬件验收。</p></div>"
    )
    return "".join(parts)
