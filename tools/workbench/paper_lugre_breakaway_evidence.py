"""Local aggregate projection of original LuGre Fig.4 ramp simulation audit."""

import json
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require
from tools.workbench.paper_lugre_velocity_evidence import (
    DOI,
    ENTRY,
    REVIEWED_CODE_SHA,
    SOURCE_SHA,
)

ROOT = Path(__file__).resolve().parents[2]
CODE = "benchmarks/classic_lugre_breakaway.py"
CODE_SHA = "6ea3525e4b0cdb5fd2f6efc0bf343870443bd2ac36b34bd9cf21f254c40743d6"
RESULT_SHA = "c69c22b4f08b993eaed7fe27d81e6856a476c977533ba46cc75c321cfa7aefe3"


def load_lugre_breakaway_projection(result_path, result_sha, pdf_path, catalog_row):
    entry, ref = catalog_row.get("entrypoint"), catalog_row.get("cohort_ref")
    require(
        catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "classic36"
        and catalog_row.get("input_policy") == "operator_local"
        and isinstance(ref, dict)
        and ref.get("group") == "classic"
        and ref.get("id") == "6.1"
        and isinstance(entry, dict)
        and entry.get("path") == ENTRY
        and entry.get("module") == "benchmarks.classic_lugre_velocity",
        "LuGre canonical velocity entry differs",
    )
    require(
        _digest(_file(ROOT, ENTRY).read_bytes()) == REVIEWED_CODE_SHA == entry.get("sha256"),
        "LuGre velocity code differs",
    )
    require(_digest(_file(ROOT, CODE).read_bytes()) == CODE_SHA, "LuGre Fig4 code differs")
    require(result_sha == RESULT_SHA, "reviewed LuGre Fig4 aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "LuGre Fig4 aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["source"] == "Fig4 p422 ramp simulation"
        and r["source_sha256"] == SOURCE_SHA
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "LuGre Fig4 source/scope differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf and _digest(_file(pdf.parent, pdf.name).read_bytes()) == SOURCE_SHA,
        "LuGre original PDF differs",
    )
    rows = r["rows"]
    require(
        len(rows) == 12
        and r["excluded_low_rate_near_axis_markers"] == 3
        and sum(a["peak_interval_match"] for a in rows) == 12
        and [sum(a["threshold_interval_match"][k] for a in rows) for k in range(4)] == [0, 2, 4, 1]
        and all(
            [t["threshold_vs"] for t in a["fine"]["thresholds"]] == [0.1, 0.5, 1.0, 2.0]
            for a in rows
        ),
        "LuGre Fig4 reviewed conditions differ",
    )
    return dict(
        report=r,
        pdf_sha=SOURCE_SHA,
        entry_sha=REVIEWED_CODE_SHA,
        code_sha=CODE_SHA,
        result_sha=result_sha,
    )


def render_local_lugre_breakaway(p):
    rows = p["report"]["rows"]
    chunks = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · LuGre 经典6.1 · Fig.4 原文斜坡脱离仿真</h4>",
        "<p>在原有速度观测器入口之外补充 Fig.4。原图是仿真，不是实物测量。"
        "12个分离标记，另3个近坐标轴拥挤标记未纳入；按斜轴仿射校准，"
        "图形横坐标箱±0.3 N/s、纵坐标箱±0.012 N。仅计算横坐标中心，"
        "没有传播斜率箱。图形区间不是传感器置信区间。"
        "采用原 Table I 参数、单位质量、声明零初态与首次到达3vₛ的截断条件；"
        "原文未指定“速度突然增大”的定量阈值。</p><dl>",
        f"<dt>原 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>原速度观测入口 SHA-256</dt><dd><code>{_h(p['entry_sha'])}</code></dd>",
        f"<dt>补充入口 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<table><thead><tr><th>斜率中心 (N/s)</th><th>原图摩擦力 (N)</th>"
        "<th>原图范围 (N)</th><th>截断前峰值 (N)</th>"
        "<th>首次0.1vₛ</th><th>0.5vₛ</th><th>1vₛ</th><th>2vₛ</th>"
        "</tr></thead><tbody>",
    ]
    for a in rows:
        low, high = a["source_force_interval_N"]
        cells = "".join(
            f"<td>{t['force_N']:.4f} ({'内' if match else '外'})</td>"
            for t, match in zip(a["fine"]["thresholds"], a["threshold_interval_match"], strict=True)
        )
        chunks.append(
            f"<tr><td>{a['source_rate_N_s']:.3f}</td><td>{a['source_force_N']:.4f}</td>"
            f"<td>{low:.4f}…{high:.4f}</td><td>{a['fine']['peak_force_N']:.4f}</td>{cells}</tr>"
        )
    steps = sum(a[g]["native_steps"] for a in rows for g in ("coarse", "fine"))
    v = max(a["reference"]["max_v_error_m_s"] for a in rows)
    z = max(a["reference"]["max_scaled_bristle_error_N"] for a in rows)
    compiled = max(a["compiler_peak_force_error_N"] for a in rows)
    grid = max(abs(a["coarse"]["peak_force_N"] - a["fine"]["peak_force_N"]) for a in rows)
    chunks.append(
        "</tbody></table><p>截断前峰值12/12落入原图纵坐标箱；首次速度阈值对应摩擦力"
        "分别为0/12、2/12、4/12、1/12。此结果支持限定峰值定义，不能确认作者判据。"
        f"原生 RK4 100µs/50µs 共{steps}步，峰值网格差最大{grid:.4e} N；"
        f"独立缩放鬃毛状态 DOP853 对照速度误差{v:.4e} m/s、"
        f"力尺度状态误差{z:.4e} N；已有编译摩擦模型网格峰值差最大{compiled:.4e} N。"
        "不发布原图或重造原始波形。<strong>完整原文科学及独立硬件验证未通过。</strong></p></div>"
    )
    return "".join(chunks)
