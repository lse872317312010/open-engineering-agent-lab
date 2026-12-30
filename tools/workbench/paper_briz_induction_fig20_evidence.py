"""Private Briz classic5.1 Fig20 analytical FRF numeric supplement."""

import json
from pathlib import Path

from benchmarks.paper_inventory import classic_inventory
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/28.845057"
HISTORICAL_SHA = "0024df6aa225d9094e46448fb21581e3289d0fefa82c7ad3796bcb0915a0154e"
CODE = "benchmarks/classic_briz_induction_fig20.py"
CODE_SHA = "1f0010b9a17a395c6f50f95368b9d848fe2233e905c363faf494b290852a537d"
PRIOR = "benchmarks/classic_briz_induction_fig21.py"
PRIOR_SHA = "bdae5b32360e05cc1432122217b3a16a994cc378ee89958aa3cbde1165fb953e"
CORE = "src/oeal/multiphysics.py"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
PDF_SHA = "4a9eceec77308795d1db86506f5a90f2777018a0abeff42d375c64e1dd56aa10"
RESULT_SHA = "87ee3c8418653472ae7ed9f8936365e9d17c70b23662806153eeb30cb65af227"
KINDS = {"classical": "传统PI", "complex": "复矢量PI"}
QUANTITIES = {"magnitude": "幅值比", "phase_deg": "相位 °"}
SLIPS = (0.0, 3.0, 6.0)
FE = (0.0, 60.0, 160.0)


def load_briz_induction_fig20_projection(result_path, result_sha, pdf_path, historical_row):
    saved = [a for a in classic_inventory()[0] if a.get("id") == "5.1"]
    require(
        isinstance(historical_row, dict)
        and len(saved) == 1
        and saved[0]["source_artifact_sha256"] == PDF_SHA
        and document_hash(saved[0]) == HISTORICAL_SHA
        and document_hash(historical_row) == HISTORICAL_SHA,
        "Briz historical classic5.1 identity differs",
    )
    for name, sha in ((CODE, CODE_SHA), (PRIOR, PRIOR_SHA), (CORE, CORE_SHA)):
        require(
            _digest(_file(ROOT, name).read_bytes()) == sha, "Briz reviewed code/core/prior differs"
        )
    require(result_sha == RESULT_SHA, "exact reviewed Briz Fig20 aggregate required")
    result = Path(result_path).absolute()
    raw = _file(result.parent, result.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Briz Fig20 aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["doi"] == DOI
        and r["source_sha256"] == PDF_SHA
        and r["source_eq10_literal_dimension_issue"] is True
        and r["source_rated_slip_Hz"] is None
        and r["source_bandwidth_Hz"] == 200
        and r["source_frequencies_Hz"] == list(FE)
        and r["source_control_zero_multiplier_assumption"] == 1.0
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Briz reviewed Fig20 source/scope differs",
    )
    pdf = Path(pdf_path).absolute()
    require(
        pdf.resolve() == pdf
        and pdf.is_file()
        and pdf.stat().st_size == 255219
        and _digest(_file(pdf.parent, pdf.name).read_bytes()) == PDF_SHA,
        "Briz exact original PDF differs",
    )
    rows = r["source_graph"]
    require(len(rows) == 32, "Briz source row count differs")
    for row in rows:
        require(
            row["kind"] in KINDS
            and row["quantity"] in QUANTITIES
            and [(a["assumed_slip_Hz"], a["fe_Hz"]) for a in row["branches"]]
            == [(slip, fe) for slip in SLIPS for fe in FE],
            "Briz source conditions differ",
        )
    for kind, wrong in (("classical", 22), ("complex", 47)):
        for slip in SLIPS:
            b = [
                a
                for row in rows
                if row["kind"] == kind
                for a in row["branches"]
                if a["assumed_slip_Hz"] == slip
            ]
            require(
                len(b) == 48
                and sum(a["inside_union"] for a in b) == 48
                and sum(a["wrong_inside_union"] for a in b) == wrong,
                "Briz source matches differ",
            )
    peak = r["classical_peak_local"]
    require(
        [b["assumed_slip_Hz"] for b in peak["branches"]] == list(SLIPS)
        and all(
            b["sampled_frequency_points"] == 101 and b["source_top_box_overlap"] is False
            for b in peak["branches"]
        ),
        "Briz local failed peak differs",
    )
    periodic = r["periodic_initial_native"]
    zero = r["zero_initial_native"]
    require(
        len(periodic) == 54
        and len(zero) == 6
        and sum(a[q]["native_steps"] for a in periodic + zero for q in ("coarse", "fine")) == 244800
        and max(a["fine"]["max_current_error"] for a in periodic) < 3e-8
        and max(a["fine"]["terminal_current_error"] for a in zero) > 0.0029,
        "Briz native evidence differs",
    )
    return dict(
        report=r,
        pdf_sha=PDF_SHA,
        result_sha=RESULT_SHA,
        code_sha=CODE_SHA,
        core_sha=CORE_SHA,
        prior_sha=PRIOR_SHA,
        historical_sha=HISTORICAL_SHA,
    )


def render_local_briz_induction_fig20(p):
    r = p["report"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Briz 2000 经典5.1 · Fig.20 静止坐标复矢量频响补充</h4>",
        "<p>保留既有Fig.11解析、Fig.12/13 RL、Fig.14/15敏感度、Fig.17解耦及"
        "Fig.21未解耦阶跃证据（6图、18条件、37,800原生步）；本次"
        "Fig.20为原文解析频响，不是实测、不复现Fig.19根轨迹。</p><dl>",
        f"<dt>原PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>历史条目 SHA-256</dt><dd><code>{_h(p['historical_sha'])}</code></dd>",
        f"<dt>补充代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>既有Fig.21模型 SHA-256</dt><dd><code>{_h(p['prior_sha'])}</code></dd>",
        f"<dt>原生RK4 SHA-256</dt><dd><code>{_h(p['core_sha'])}</code></dd>",
        f"<dt>聚合结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<p>Table II：r′s=.82Ω、Lσ=5.5mH、Lm=148mH、Lr=150mH、Rr=.36Ω；"
        "源带宽200Hz，同步频率0/60/160Hz。固定滑差0/3/6Hz、零点倍率1是条件假设，"
        "原额定滑差及准确调参未知；Eq.10的jωe阻抗项存在印刷量纲歧义，"
        "仅测试量纲一致的jωeLσ候选。无显式反电势解耦。"
        "正确频率映射s=j2π(fs−fe)，错用s=j2πfs为负例。</p>",
        "<h4>32个源频率/幅相墨迹并集</h4>",
        "<p>250dpi原PDF第8页，±2列黑色墨迹加±2行图形容差，以源频率中心比较。"
        "三曲线重叠，不能把墨迹分配给每个同步频率。"
        "不是实测、统计区间或联合横纵误差传播。"
        "初版200Hz局部带宽误截上行曲线，复核扩大到正确完整墨迹；"
        "不把被误截的旧失败认作物理失配。</p>",
        "<table><thead><tr><th>控制器/量</th><th>源freq Hz（盒）</th><th>联合墨迹区间</th>"
        "<th>滑差0Hz: fe0/60/160</th><th>滑差3Hz: fe0/60/160</th>"
        "<th>滑差6Hz: fe0/60/160</th></tr></thead><tbody>",
    ]
    for a in r["source_graph"]:
        f0, f1 = a["frequency_box_Hz"]
        lo, hi = a["visible_union"]
        cells = []
        for slip in SLIPS:
            b = [x for x in a["branches"] if x["assumed_slip_Hz"] == slip]
            cells.append(" / ".join(f"{x['correct']:.4f}" for x in b))
        name = KINDS[a["kind"]] + "·" + QUANTITIES[a["quantity"]]
        parts.append(
            f"<tr><td>{name}</td><td>{a['stationary_frequency_Hz']:.3f} "
            f"[{f0:.3f}, {f1:.3f}]</td><td>[{lo:.4f}, {hi:.4f}]</td>"
            f"<td>{cells[0]}</td><td>{cells[1]}</td><td>{cells[2]}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><h4>正确/错误坐标映射：宽并集不能辨识滑差与模型</h4>",
            "<table><thead><tr><th>控制器</th><th>滑差 Hz</th><th>正确映射</th>"
            "<th>错误映射</th></tr></thead><tbody>",
        ]
    )
    for kind, label in KINDS.items():
        for slip in SLIPS:
            b = [
                x
                for a in r["source_graph"]
                if a["kind"] == kind
                for x in a["branches"]
                if x["assumed_slip_Hz"] == slip
            ]
            parts.append(
                f"<tr><td>{label}</td><td>{slip:.0f}</td>"
                f"<td>{sum(x['inside_union'] for x in b)}/48</td>"
                f"<td>{sum(x['wrong_inside_union'] for x in b)}/48</td></tr>"
            )
    peak = r["classical_peak_local"]
    f0, f1 = peak["frequency_box_Hz"]
    lo, hi = peak["uppermost_ink_box"]
    parts.extend(
        [
            "</tbody></table><h4>局部峰值：全部三个滑差假设复现失败</h4>",
            f"<p>传统PI局部最上方源曲线墨迹幅值比 [{lo:.6f}, {hi:.6f}]，"
            f"频率 [{f0:.3f}, {f1:.3f}]Hz。放大原图确认非标签。"
            "每种滑差在该频率盒取101个频率点、各3个fe，报告最大样本（非连续上界）。</p>",
            "<table><thead><tr><th>滑差 Hz</th><th>候选最大幅值比</th><th>源上方墨迹盒</th>"
            "</tr></thead><tbody>",
        ]
    )
    for a in peak["branches"]:
        parts.append(
            f"<tr><td>{a['assumed_slip_Hz']:.0f}</td><td>{a['predicted_sampled_max']:.6f}</td>"
            "<td>不匹配</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><h4>244,800原生步：周期初值与真实零状态启动分开</h4>",
            "<p>独立标量阻抗消元计算H=(Kp·s+g)/(s(Z+Kp)+g)，"
            "原生直接电流/转子磁链/积分器方程，双网格50/25µs。"
            "54个周期初值条件每个20ms，解析周期解初始化，不是启动收敛证明。</p>",
            "<table><thead><tr><th>控制器/滑差 Hz</th><th>9条件粗网格最大误差</th>"
            "<th>9条件细网格最大误差</th></tr></thead><tbody>",
        ]
    )
    for kind, label in KINDS.items():
        for slip in SLIPS:
            b = [
                a
                for a in r["periodic_initial_native"]
                if a["kind"] == kind and a["assumed_slip_Hz"] == slip
            ]
            coarse = max(a["coarse"]["max_current_error"] for a in b)
            fine = max(a["fine"]["max_current_error"] for a in b)
            parts.append(
                f"<tr><td>{label}/{slip:.0f}</td><td>{coarse:.6e}</td><td>{fine:.6e}</td></tr>"
            )
    parts.extend(
        [
            "</tbody></table><p>另6个从真正零状态开始的.5s激励，fe160Hz、fs180Hz；"
            "展示终段电流比相对独立稳态相量残差，保留有限时窗未完全收敛。</p>",
            "<table><thead><tr><th>控制器/滑差 Hz</th><th>粗网格终段残差</th>"
            "<th>细网格终段残差</th></tr></thead><tbody>",
        ]
    )
    for a in r["zero_initial_native"]:
        parts.append(
            f"<tr><td>{KINDS[a['kind']]}/{a['assumed_slip_Hz']:.0f}</td>"
            f"<td>{a['coarse']['terminal_current_error']:.6e}</td>"
            f"<td>{a['fine']['terminal_current_error']:.6e}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>宽并集匹配不能证明原局部峰值或单曲线；"
        "额定滑差、精确调参、原始数值、真实PWM/采样与硬件未知。"
        "不判定作者错误，不认定完整科学/硬件复现。</p></div>"
    )
    return "".join(parts)
