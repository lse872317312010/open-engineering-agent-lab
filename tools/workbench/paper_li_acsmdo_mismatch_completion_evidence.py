"""Private numerical evidence for the completed Li mismatch matrix."""
# ruff: noqa: E501

import json
from pathlib import Path

from benchmarks import li_acsmdo_mismatch_completion as m
from tools.workbench.paper_lc_evidence import require

RESULT_SHA = "ea7ee451f3bb14a0c1c5492a308b48588c8a175b001974f07b85d3f9a804dfa1"
CODE_SHA = "5e66c867a9eb381ba11fd81b9ba73db95ae281b4c27bce547457aae869f098db"
DOI = m.DOI
ENTRY = "benchmarks/frontier_li_fcs_mpc.py"


def load_li_acsmdo_mismatch_projection(result_path, result_sha, pdf_path, prior_path, catalog_row):
    require(result_sha == RESULT_SHA, "reviewed Li mismatch result required")
    require(
        type(catalog_row) is dict
        and catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "frontier_dec30"
        and catalog_row.get("entrypoint", {}).get("path") == ENTRY
        and catalog_row["entrypoint"].get("sha256") == m.CORE[ENTRY],
        "canonical Li identity differs",
    )
    m.check_inputs(pdf_path, prior_path)
    require(m.sha(Path(m.__file__).read_bytes()) == CODE_SHA, "reviewed Li mismatch code differs")
    z = json.loads(m.file_pin(result_path, 88455, RESULT_SHA))
    require(
        z["schema"] == "oeal.li-acsmdo-complete-mismatch/1"
        and z["doi"] == DOI
        and z["source_sha256"] == m.PDF_SHA
        and z["prior_sha256"] == m.PRIOR_SHA
        and z["prior_receipt_sha256"] == m.PRIOR_RECEIPT_SHA
        and z["source_fig7_jpeg_sha256"] == m.JPEG_SHA
        and z["source_fig7_rgb_sha256"] == m.RGB_SHA
        and z["code_sha256"] == CODE_SHA
        and z["core_sha256"] == m.CORE
        and not z["full_acceptance"]
        and not z["independent_hardware"],
        "Li mismatch scope differs",
    )
    rows = z["cases"]
    require(
        [(r["case"], r["mode"]) for r in rows] == [*m.OLD, *m.NEW]
        and all(r["ticks"] == m.N and "sparse_trace" not in r for r in rows)
        and len(z["source_fig7"]) == 72,
        "Li mismatch inventory differs",
    )
    return {"rows": rows, "figure": z["source_fig7"], "means": z["source_mean_RMSE"]}


def render_local_li_acsmdo_mismatch(p):
    def fmt(v):
        return "—" if v is None else f"{v:.5f}"

    def interval(v):
        return f"[{fmt(v[0])}, {fmt(v[1])}]"

    lookup = {(r["case"], r["mode"], r["metric"]): r for r in p["figure"]}
    out = [
        '<section class="local-paper-evidence" data-local-evidence="li-acsmdo-mismatch-completion">',
        "<h4>Li/Song ACSMDO · 全失配条件矩阵补齐（既有论文）</h4>",
        "<p>21条新增实际闭环（1,260,000控制周期 / 5,040,000中点积分步）和6条之前精确回执合并；原有30µs延迟敏感性保留于前一个面板，不重复运行。9种工况×3算法，1500rpm、310V、5→15→10Nm，自由转子；控制20µs、记录10µs、积分5µs。</p>",
        f"<p>源PDF <code>{m.PDF_SHA}</code><br>原图JPEG <code>{m.JPEG_SHA}</code><br>原图RGB <code>{m.RGB_SHA}</code><br>旧聚合 <code>{m.PRIOR_SHA}</code><br>新代码 <code>{CODE_SHA}</code><br>新聚合 <code>{RESULT_SHA}</code></p>",
        "<h5>八失配条件均值（不含标称）</h5><table><thead><tr><th>算法</th><th>源报告A</th><th>源图显示区间A</th><th>10µs A</th><th>20µs A</th></tr></thead><tbody>",
    ]
    for r in p["means"]:
        out.append(
            f"<tr><td>{r['mode']}</td><td>{fmt(r['source_reported_A'])}</td><td>{interval(r['display_mean_interval_A'])}</td><td>{fmt(r['native_10us_A'])}</td><td>{fmt(r['native_20us_A'])}</td></tr>"
        )
    out += [
        "</tbody></table>",
        "<p>联合RMSE在10µs记录时27/27落入原图显示区间；20µs控制点0/27。THD仅12/27在任一时钟下落入区间。所有16个源表4的RMSE/THD标签落入相应显示区间。原图72条柱仅作显示级数值，非原始数据或置信区间；轴中心±3像素、柱顶±4像素。</p>",
        "<p>排除标称：10µs条件下ACSMDO相对传统算法8/8更低，但相对CSMDO仅4/8更低，原文陈述5/8。两个时钟下THD不匹配的是完全相同15项。源§5.1/5.2仅ACSMDO进行了158组增益搜索，CSMDO为固定增益；不能把微小均值差归因于趋近律本身或断言论文错误。</p>",
        "<h5>27条实际记录与源图；联合RMSE A、THD %</h5><table><thead><tr><th>工况/算法/来源</th><th>源RMSE区间（表4）</th><th>10/20µs RMSE</th><th>源THD区间（表4）</th><th>10/20µs THD</th><th>10/20µs开关kHz</th><th>峰值电流A / PI冻结次数</th></tr></thead><tbody>",
    ]
    for r in p["rows"]:
        a = lookup[r["case"], r["mode"], "joint_rmse_A"]
        b = lookup[r["case"], r["mode"], "phaseA_thd_percent"]
        out.append(
            f"<tr><td>{r['case']}/{r['mode']}/{r['origin']}</td><td>{interval(a['display_interval'])} ({fmt(a['source_table4'])})</td><td>{fmt(a['native_10us'])} / {fmt(a['native_20us'])}</td><td>{interval(b['display_interval'])} ({fmt(b['source_table4'])})</td><td>{fmt(b['native_10us'])} / {fmt(b['native_20us'])}</td><td>{fmt(r['record_10us']['switching_kHz'])} / {fmt(r['control_20us']['switching_kHz'])}</td><td>{fmt(r['max_current_A'])} / {r['pi_frozen_ticks']}</td></tr>"
        )
    out += [
        "</tbody></table><h5>EV2_ISMO仅原图参考；没有运行该算法</h5><table><thead><tr><th>工况</th><th>源RMSE A</th><th>源THD %</th></tr></thead><tbody>",
    ]
    for c in m.CASE_NAMES:
        a = lookup[c, "EV2_ISMO", "joint_rmse_A"]
        b = lookup[c, "EV2_ISMO", "phaseA_thd_percent"]
        out.append(
            f"<tr><td>{c}</td><td>{interval(a['display_interval'])} ({fmt(a['source_table4'])})</td><td>{interval(b['display_interval'])} ({fmt(b['source_table4'])})</td></tr>"
        )
    maxima = [max(r["local_independent_max_abs"][i] for r in p["rows"]) for i in range(4)]
    out += [
        "</tbody></table>",
        f"<p>原有局部独立αβ RK4误差最大值d/q {maxima[0]:.3e}/{maxima[1]:.3e} A，机械速度 {maxima[2]:.3e} rad/s、机械角 {maxima[3]:.3e} rad；不是整条独立闭环。保留THD不一致、电流峰值、条件积分冻结、源表4/5及原延迟结果。旧积分器输出、首索引平局与指标窗是条件性实现。无原始作者波形/固件、无硬件或完整论文验收。</p></section>",
    ]
    return "".join(out)
