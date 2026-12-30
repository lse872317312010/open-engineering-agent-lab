"""Private source-only Wrobel Fig7 supplemental vector metrics."""
# ruff: noqa: E501

import json
from pathlib import Path

from benchmarks import wrobel_fig7_source_metrics as m
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import require

DOI = m.DOI
RESULT_SHA = "83be96959d4c7c0573e9cc9c9128a2ccb8bceab6b4a686697c6784a9b21fa0c0"
CODE_SHA = "15876251ecfb345020a995cece773fd5990fbd2f0b9bd314bec8a346fc08a3a2"
CATALOG_SHA = "85864e67cf910b29e4ae9cb6ab238634536b095a5415c29a3a028c3894e83176"


def load_wrobel_fig7_source_metrics_projection(
    result_path, result_sha, pdf_path, prior_root, catalog_row
):
    require(result_sha == RESULT_SHA, "reviewed Wrobel Fig7 metrics required")
    require(document_hash(catalog_row) == CATALOG_SHA, "canonical Wrobel row differs")
    require(
        m.sha(Path(m.__file__).read_bytes()) == CODE_SHA, "reviewed Wrobel metric runner differs"
    )
    m.exact(pdf_path, m.PDF_SHA, 4145391)
    previous = m.prior(prior_root)
    r = json.loads(m.exact(result_path, RESULT_SHA, 35094))
    require(
        r["doi"] == DOI
        and r["pdf_sha256"] == m.PDF_SHA
        and r["prior_sha256"] == m.PRIOR_SHA
        and r["prior_receipt_sha256"] == m.RECEIPT_SHA
        and r["prior_code_sha256"] == m.CODE_PIN
        and r["runner_sha256"] == CODE_SHA
        and r["source_page"] == 11
        and r["source_vector_only"] is True
        and all(
            r[k] is False
            for k in (
                "source_raw_data_available",
                "source_original_rise_recovery_definition_known",
                "experimental_load_epoch_known",
                "author_hardware_reproduction",
                "native_rerun",
                "scientific_acceptance",
            )
        ),
        "source scope differs",
    )
    require(
        len(r["velocity"]) == len(r["torque"]) == 10
        and len(r["same_source_zoom_checks"]) == 5
        and all(q["center_gap_pu"] < 0.002 for q in r["same_source_zoom_checks"])
        and [{k: q[k] for k in previous[i]} for i, q in enumerate(r["prior_native_rise"])]
        == previous,
        "Wrobel metrics inventory differs",
    )
    rows = [q for row in r["prior_native_rise"] for q in row["comparisons"]]
    require(
        sum(q["in_display"] is False for q in rows) == 6
        and sum(q["in_display"] is None for q in rows) == 10,
        "prior native failures not preserved",
    )
    return r


def render_local_wrobel_fig7_source_metrics(r):
    def f(x):
        return "未确定" if x is None else f"{x:.5f}"

    def span(v):
        return f"{f(v[0])}–{f(v[1])}"

    out = [
        '<section class="local-paper-evidence" data-local-evidence="wrobel-fig7-source-metrics">',
        "<h4>Wróbel Fig.7 · 源图速度恢复、估计扭矩与既有原生结果比较</h4>",
        f"<p>精确出版PDF第11页，源 <code>{m.PDF_SHA}</code>；旧结果 <code>{m.PRIOR_SHA}</code>；本次 <code>{RESULT_SHA}</code>。矢量中心线与显示区间，非原始采样；不重复运行旧原生MPC。</p>",
        "<p>单/双层/理想反馈；a,d为仿真，b,e为作者实验显示。中心线90%/95%升速定义为保持到名义扰动前；恢复是最后一次超出±5%或±2%带的位置（只到图末，不是永久恢复）。0.5s仿真负载边沿；实验1s仅图示扰动的条件时刻，未获取实际负载时钟。±0.5/1.5pt孔径是显示敏感性，不是测量置信界；下表使用较宽孔径。剪裁缺口不补样。</p>",
        "<table><thead><tr><th>图/算法</th><th>90%中心/区间 s</th><th>95%中心/区间 s</th><th>恢复5%中心/区间 s</th><th>恢复2%中心/区间 s</th></tr></thead><tbody>",
    ]
    for q in r["velocity"]:
        g = q["guards"][1]
        cells = "".join(
            f"<td>{f(g[k]['center_s'])} / {span(g[k]['interval_s'])}</td>"
            for k in ("rise90", "rise95", "recover5pct", "recover2pct")
        )
        out.append(f"<tr><td>{q['panel']}/{q['mode']}</td>{cells}</tr>")
    out += [
        "</tbody></table>",
        "<p>90%中心线单层减双层的时间优势分别0.01865/0.03519/0.01673/0.04424s，宽显示区间均跨0，不能据此确证文中约0.1s升速优势。5%实验电机宽带内单层没有可见越界、双层有约0.10964s恢复；2%中心值则双层较快，但宽孔径不能确定上界。恢复定义/事件时钟会改变结论，非论文错误。</p>",
        "<table><thead><tr><th>图/印刷端口/算法</th><th>正向峰值中心 pu</th><th>±0.5pt</th><th>±1.5pt</th></tr></thead><tbody>",
    ]
    for q in r["torque"]:
        out.append(
            f"<tr><td>{q['panel']}/{q['printed_port']}/{q['mode']}</td><td>{f(q['center_positive_peak_pu'])}</td><td>{span(q['intervals_pu'][0])}</td><td>{span(q['intervals_pu'][1])}</td></tr>"
        )
    out += [
        "</tbody></table>",
        "<p>g印刷m_s（仿真）；h和i下图印刷m_se（作者实验估计扭矩），不能当真实轴扭矩传感器。单层实验中心约1.774pu，窄孔径i下支持&gt;1.75；宽孔径下界1.7453，不能严格证实该阈值。双层估计中心约1.506pu，1.5限值落入两个显示区间，非‘已验证严格限幅’。同源放大图不是独立实验，五组中心差最大0.000240pu。</p>",
        "<table><thead><tr><th>旧原生算法/积分</th><th>完成周期</th><th>电机90% s / 源宽区间</th><th>负载90% s / 源宽区间</th></tr></thead><tbody>",
    ]
    for q in r["prior_native_rise"]:
        cells = "".join(
            f"<td>{f(x['native_s'])} / {span(x['source_wide_interval_s'])}</td>"
            for x in q["comparisons"]
        )
        out.append(
            f"<tr><td>{q['mode']}/{q['plant_integrator']}</td><td>{q['ticks']}</td>{cells}</tr>"
        )
    out += [
        "</tbody></table><p>旧原生6个已完成升速比较全部未落入仿真源宽区间；5个提前停止分支（10个端口）无完成升速指标，均保留。旧权重、离散MPC求解与作者参数不同。无作者整轨迹/算法原生复现、源原始数据或独立硬件验收。</p></section>"
    ]
    return "".join(out)
