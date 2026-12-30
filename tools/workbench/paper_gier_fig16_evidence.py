"""Read-only private Gier Fig16 dynamic procedural evidence, separate from Eq13 static catalog."""

import argparse
import json
import math
import os
from html import escape
from pathlib import Path

from benchmarks import gier_fig16_sequence as source
from tools.workbench.paper_lc_evidence import _digest, _file, require

RECEIPT_SHA = "53197c02293dd78c4e1a849b886bcf79b75975f644dc2c257694cabca30e873f"
RESULT_SHA = "cc7151a90a949b9de501561ae8484b64983298df6f0b635b51ba6112072fdce8"
RESULT_BYTES = 377833
ENTRY = "benchmarks/gier_fig16_sequence.py"
ENTRY_SHA = "e38b648b0dd0bf5c731f93cf2c5a5ee2649f87d254428b868757fbe65b94773d"
CASES = ((1.5, 1.31e-6), (0.0, 1.31e-6), (1.5, 50e-6))
LABELS = (
    ("Eq.10 预测 + 1.31µs", "#18685c"),
    ("省略预测 + 1.31µs", "#b64a1a"),
    ("Eq.10 预测 + 50µs（逆例）", "#365eb6"),
)
PHASES = (
    "前置电阻等待",
    "前置电阻平均",
    "目标点等待",
    "目标点平均",
    "后置电阻等待",
    "后置电阻平均",
)


def _canonical(raw):
    def unique(items):
        obj = {}
        for k, v in items:
            require(k not in obj, "duplicate Gier Fig16 JSON key")
            obj[k] = v
        return obj

    obj = json.loads(raw, object_pairs_hook=unique)
    require(type(obj) is dict and source.encode(obj) == raw, "noncanonical Gier Fig16 JSON")
    return obj


def load_gier_fig16_projection(root, receipt_sha=RECEIPT_SHA):
    require(receipt_sha == RECEIPT_SHA, "untrusted Gier Fig16 receipt identity")
    root = Path(os.path.abspath(root))
    raw = _file(root, "receipt.json").read_bytes()
    require(_digest(raw) == receipt_sha, "Gier Fig16 receipt SHA mismatch")
    receipt = _canonical(raw)
    require(
        receipt
        == {"bytes": RESULT_BYTES, "pdf_sha256": source.PDF_SHA, "result_sha256": RESULT_SHA},
        "Gier Fig16 receipt source/result mismatch",
    )
    raw = _file(root, "result.json").read_bytes()
    require(
        len(raw) == RESULT_BYTES and _digest(raw) == RESULT_SHA,
        "Gier Fig16 result SHA/size mismatch",
    )
    result = _canonical(raw)
    require(
        Path(source.__file__).resolve() == (source.ROOT / ENTRY).resolve()
        and _digest(_file(source.ROOT, ENTRY).read_bytes()) == ENTRY_SHA
        and result["core_sha256"] == source.CORE
        and all(_digest(_file(source.ROOT, f).read_bytes()) == h for f, h in source.CORE.items()),
        "Gier Fig16 canonical entry/core identity mismatch",
    )
    require(
        result["doi"] == source.DOI
        and result["pdf_sha256"] == source.PDF_SHA
        and result["pdf_bytes"] == source.PDF_BYTES
        and result["experiment_sha256"] == source.measured.SUPPLEMENT_SHA256
        and result["fem_archive_sha256"] == source.fem.FEM_SHA
        and result["fem_workbook_sha256"] == source.FEM_BOOK_SHA
        and tuple(result["source_row"]) == source.ROW
        and tuple(result["target_nominal_a"]) == source.TARGET
        and result["period_s"] == source.DT
        and result["source_switching_hz"] == 5000
        and result["conditional_bus_v"] == source.BUS
        and result["engineering_pi_bw_rad_s"] == source.BW
        and result["full_scientific_acceptance"] is False
        and result["hardware_acceptance"] is False,
        "Gier Fig16 original source/model gate mismatch",
    )
    obs = result["source_observation"]
    require(
        obs["omega"] == 233.688720703125
        and tuple(round(obs[k] / 10) * 10 for k in ("id", "iq")) == source.TARGET,
        "Gier Fig16 measured observation identity differs",
    )
    source_d = (obs["uq"] - obs["R"] * obs["iq"]) / obs["omega"]
    source_q = (obs["R"] * obs["id"] - obs["ud"]) / obs["omega"]
    require(
        max(
            abs(source_d - obs["dflux"]),
            abs(source_q - obs["qflux"]),
            abs(6 * (source_d * obs["iq"] - source_q * obs["id"]) - obs["torque"]),
            abs((obs["r1"] + obs["r2"]) / 2 - obs["R"]),
        )
        < 1e-9,
        "Gier source row derived identity differs",
    )
    ends, avg, secs = source.sequence(obs["omega"])
    require(
        ends == [10000, 20755, 50755, 61510, 91510, 102265] and avg == 10755,
        "Gier source schedule mismatch",
    )
    rejected = result["retained_initial_coarse_rejection"]
    require(
        rejected["ticks"] == ends[-1]
        and rejected["prediction_samples"] == 1.5
        and rejected["filter_effective_delay_s"] == 1.31e-6
        and rejected["single_step_vs_two_halfstep_local_gap_a"] > rejected["local_budget_a"]
        and rejected["status"] == "rejected_before_refining_internal_step",
        "Gier initial coarse rejection mismatch",
    )
    traces = {}
    summaries = {}
    require(len(result["runs"]) == 3, "Gier Fig16 number of branches differs")
    for n, (a, case) in enumerate(zip(result["runs"], CASES, strict=True)):
        require(
            (a["prediction_samples"], a["filter_effective_delay_s"]) == case
            and a["omega_rad_s"] == obs["omega"]
            and a["ticks"] == ends[-1]
            and a["window_end_ticks"] == ends
            and a["averaging_ticks"] == [avg] * 3
            and a["source_ten_turn_duration_s"] == secs
            and abs(
                a["actual_average_mechanical_turns"]
                - avg * source.DT * obs["omega"] / (4 * math.tau)
            )
            < 1e-12
            and a["native_integration_subdivisions"] == 2
            and a["independent_anchor_subdivisions"] == 4,
            "Gier Fig16 branch/timing identity differs",
        )
        rows = a["trace"]["samples"]
        require(
            a["trace"]["columns"] == list(source.COLS) and len(rows) == 251,
            "Gier Fig16 sparse trace shape differs",
        )
        prev = -1
        expected_ticks = [
            k
            for k in range(ends[-1])
            if k % 1000 == 0 or k == ends[-1] - 1 or any(abs(k - e) <= 12 for e in (0, *ends))
        ]
        require(
            [r[0] for r in rows] == expected_ticks, "Gier Fig16 retained sample inventory differs"
        )
        for row in rows:
            k = row[0]
            require(
                len(row) == len(source.COLS)
                and all(type(v) in (int, float) and math.isfinite(v) for v in row)
                and type(k) is int
                and prev < k < ends[-1]
                and abs(row[1] - k * source.DT) < 1e-13
                and row[2] == sum(k >= e for e in ends)
                and tuple(row[3:5]) == (source.TARGET if row[2] in (2, 3) else (-100.0, 0.0))
                and row[-1] in (0, 1),
                "Gier Fig16 retained time/phase/port differs",
            )
            prev = k
        means = a["averaged_pre_target_post_id_iq_ud_uq"]
        require(
            len(means) == 3 and all(len(v) == 4 and all(map(math.isfinite, v)) for v in means),
            "Gier Fig16 averages invalid",
        )
        pre, target, post = means
        r1 = pre[2] / pre[0]
        r2 = post[2] / post[0]
        r = (r1 + r2) / 2
        d = (target[3] - r * target[1]) / obs["omega"]
        q = (r * target[0] - target[2]) / obs["omega"]
        torque = 6 * (d * target[1] - q * target[0])
        m = a["identified"]
        require(
            max(
                abs(x - y)
                for x, y in (
                    (r1, a["estimated_r1_ohm"]),
                    (r2, a["estimated_r2_ohm"]),
                    (r, a["estimated_rmean_ohm"]),
                    (d, m["dflux_wb"]),
                    (q, m["qflux_wb"]),
                    (torque, m["torque_nm"]),
                    (
                        torque - a["fem_torque_at_averaged_measured_current_nm"],
                        a["conditional_identification_minus_fem_torque_nm"],
                    ),
                    (d - obs["dflux"], a["source_row_differences"]["dflux_wb"]),
                    (q - obs["qflux"], a["source_row_differences"]["qflux_wb"]),
                    (torque - obs["torque"], a["source_row_differences"]["torque_nm"]),
                )
            )
            < 1e-9,
            "Gier Fig16 independent aggregate identity differs",
        )
        traces[n] = [(row[1], row[5], row[6], row[9], row[10]) for row in rows]
        summaries[n] = {k: v for k, v in a.items() if k != "trace"}
    require(
        sum(a["ticks"] for a in summaries.values()) == 306795
        and sum(len(v) for v in traces.values()) == 753,
        "Gier Fig16 total evidence differs",
    )
    return {
        "source_sha": source.PDF_SHA,
        "receipt_sha": receipt_sha,
        "result_sha": RESULT_SHA,
        "entry_sha": ENTRY_SHA,
        "experiment_sha": result["experiment_sha256"],
        "fem_sha": result["fem_archive_sha256"],
        "observation": obs,
        "ends": ends,
        "series": traces,
        "summaries": summaries,
        "coarse": rejected,
    }


def _plot(p, index, lo, hi, title):
    left, right, top, bottom = 59, 705, 18, 235
    end = p["ends"][-1] * source.DT
    out = [
        f'<svg viewBox="0 0 720 274" width="100%" role="img" aria-label="{escape(title)}">'
        f"<title>{escape(title)}</title>"
    ]

    def xy(t, y):
        return left + (right - left) * t / end, bottom - (bottom - top) * (y - lo) / (hi - lo)

    starts = [0, *p["ends"][:-1]]
    for j in (1, 3, 5):
        x, _ = xy(starts[j] * source.DT, lo)
        x2, _ = xy(p["ends"][j] * source.DT, lo)
        out.append(
            f'<rect x="{x:.3f}" y="{top}" width="{x2 - x:.3f}" height="{bottom - top}" '
            'fill="#e5eef4"><title>平均窗口</title></rect>'
        )
    for v in (lo, 0.0, hi):
        _, y = xy(0, v)
        out.append(
            f'<line x1="{left}" x2="{right}" y1="{y:.2f}" y2="{y:.2f}" '
            'stroke="#c8d5de" stroke-dasharray="3 4"/>'
        )
        out.append(
            f'<text x="{left - 6}" y="{y + 4:.2f}" text-anchor="end" font-size="11">{v:g}</text>'
        )
    for t in (0, end / 2, end):
        x, _ = xy(t, lo)
        out.append(
            f'<text x="{x:.2f}" y="{bottom + 17}" text-anchor="middle" '
            f'font-size="11">{t:.3g}s</text>'
        )
    for j, k in enumerate(starts[1:], 1):
        x, _ = xy(k * source.DT, lo)
        out.append(
            f'<line x1="{x:.2f}" x2="{x:.2f}" y1="{top}" y2="{bottom}" '
            f'stroke="#77838b" stroke-dasharray="5 4"><title>{PHASES[j]}</title></line>'
        )
    for n, rows in p["series"].items():
        out.append(f'<g data-branch="{n}" fill="{LABELS[n][1]}">')
        for row in rows:
            t, v = row[0], row[index]
            require(0 <= t < end and lo <= v <= hi, "Gier Fig16 retained point outside chart range")
            x, y = xy(t, v)
            out.append(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="1.25"/>')
        out.append("</g>")
    out.append(f'<line x1="{left}" x2="{right}" y1="{bottom}" y2="{bottom}" stroke="#526879"/>')
    out.append(
        f'<text x="{left}" y="270" font-size="11">{escape(title)} · '
        "灰色平均窗口；样本点，未连线/未插值</text></svg>"
    )
    return "".join(out)


def render_local_gier_fig16(p):
    obs = p["observation"]
    parts = [
        '<div class="panel" data-local-evidence="gier-fig16-pinned">',
        "<h4>操作者本地证据 · Gier Fig.16 参数辨识流程动态补充</h4>",
        "<p><strong>3 个分支共 306,795 个真实 OEAL 原生控制周期。</strong>"
        "本页与原有 Eq.13 2084 行静态测量证据分开；仅核验已生成凭证及保留数据，不重跑仿真。</p>",
        "<p>原文 Fig.16：−100A d/0q 等待 1s、平均10个机械周期，"
        "目标点等待3s、平均10周期，−100/0A 等待3s、平均10周期。"
        "PWM 5kHz 双采双更、100µs 控制、一拍固有延迟；"
        "Eq.10 提前1.5Tsω、采样有效延迟1.31µs，另外比较省略预测与50µs不利延迟。</p>",
        f"<p>精确实测表 Q2 第271行，名义目标−80/100A，实测 "
        f"{obs['id']:.5f}/{obs['iq']:.5f}A，电角速度 {obs['omega']:.5f}rad/s。"
        "条件模型将平均实测速作为全程固定速度，不声称重现实际速度波动；"
        "每窗10755拍，约10.000191圈。600V为源文最大而非实测母线；"
        "工程PI 200Hz及FEM前馈不是作者原控制器，电阻路径在实测两端值间线性插值，"
        "不是独立辨识或真实热动态。</p><dl>",
    ]
    for label, key in (
        ("源 PDF SHA-256", "source_sha"),
        ("实测表补充 SHA-256", "experiment_sha"),
        ("伴随 FEM 补充 SHA-256", "fem_sha"),
        ("可信收据 SHA-256", "receipt_sha"),
        ("结果 SHA-256", "result_sha"),
        ("基准代码 SHA-256", "entry_sha"),
    ):
        parts.append(f"<dt>{label}</dt><dd><code>{escape(p[key])}</code></dd>")
    parts.extend(["</dl><h4>实际原生条件轨迹</h4>", '<div class="legend">'])
    for label, color in LABELS:
        parts.append(f'<span><i style="background:{color}"></i>{label}</span>')
    parts.append("</div>")
    allrows = [r for rows in p["series"].values() for r in rows]
    for j, unit in ((1, "id (A)"), (2, "iq (A)"), (3, "PI 请求 ud (V)"), (4, "PI 请求 uq (V)")):
        lo = min(0.0, min(r[j] for r in allrows))
        hi = max(0.0, max(r[j] for r in allrows))
        pad = max(1.0, (hi - lo) * 0.08)
        parts.append(_plot(p, j, math.floor(lo - pad), math.ceil(hi + pad), unit))
    parts.extend(
        [
            "<p>灰色为实际逐拍累加的三个平均窗口。每个分支102265拍；"
            "图仅绘制100ms网格、边界附近±12拍及末拍，三分支共753个保留周期起点。"
            "省略行未插值，完整逐拍摘要随可信结果保存，不能仅凭稀疏图验证全部省略拍。</p>",
            "<h4>三平均平台（全窗实际累加）</h4>",
            '<div class="scroll"><table><thead><tr><th>分支 / 窗口</th><th>实际拍</th>'
            "<th>id A</th><th>iq A</th><th>ud V</th><th>uq V</th></tr></thead><tbody>",
        ]
    )
    for n, a in p["summaries"].items():
        for j, row in enumerate(a["averaged_pre_target_post_id_iq_ud_uq"]):
            parts.append(
                f"<tr><th>{LABELS[n][0]} · {PHASES[2 * j + 1]}</th>"
                f"<td>{a['averaging_ticks'][j]}</td>"
                + "".join(f"<td>{v:.5f}</td>" for v in row)
                + "</tr>"
            )
    parts.extend(
        [
            "</tbody></table></div><h4>辨识 vs 同一 FEM 条件真值及源实测派生结果</h4>",
            '<div class="scroll"><table><thead><tr><th>分支</th><th>前R Ω</th><th>后R Ω</th>'
            "<th>平均R Ω</th><th>ψd Wb</th><th>ψq Wb</th><th>转矩 Nm</th>"
            "<th>相对同FEM转矩差 Nm</th><th>相对源派生转矩差 Nm</th></tr></thead><tbody>",
            f"<tr><th>源实测表派生</th><td>{obs['r1']:.7f}</td><td>{obs['r2']:.7f}</td>"
            f"<td>{obs['R']:.7f}</td><td>{obs['dflux']:.6f}</td><td>{obs['qflux']:.6f}</td>"
            f"<td>{obs['torque']:.4f}</td><td>—</td><td>—</td></tr>",
        ]
    )
    for n, a in p["summaries"].items():
        v = a["identified"]
        parts.append(
            f"<tr><th>{LABELS[n][0]}</th><td>{a['estimated_r1_ohm']:.7f}</td>"
            f"<td>{a['estimated_r2_ohm']:.7f}</td><td>{a['estimated_rmean_ohm']:.7f}</td>"
            f"<td>{v['dflux_wb']:.6f}</td><td>{v['qflux_wb']:.6f}</td>"
            f"<td>{v['torque_nm']:.4f}</td><td>{a['conditional_identification_minus_fem_torque_nm']:+.5f}</td>"
            f"<td>{a['source_row_differences']['torque_nm']:+.5f}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table></div>",
            "<p>同一条件FEM下，正确预测的辨识转矩差约 +0.01336Nm，省略预测约 −3.1913Nm，"
            "50µs不利延迟约 +1.8718Nm。第三分支距源派生转矩更近，绝不证明其采样更正确；"
            "FEM与源实测磁链本身有差异，且电阻端点来自该源观测。"
            "原始实测动态电压/转速波形未公开，不能把本条件原生模拟当作独立真实测量。</p>",
            "<h4>积分步长失败与独立数值核验</h4>",
            f"<p>原始1个内部积分步长分支全程执行后，局部独立差 "
            f"{p['coarse']['single_step_vs_two_halfstep_local_gap_a']:.6f}A 超过0.1A门槛被拒绝。"
            "保留失败后只细化100µs内数值积分（2个原生/4个独立校核子步），非改变控制时钟。</p>",
            '<div class="scroll"><table><thead><tr><th>分支</th><th>实际拍</th><th>最大电流 A</th>'
            "<th>限幅拍</th><th>细步局部差 A</th><th>粗步影子差 A</th>"
            "<th>编译/矩阵导数差 A/s</th><th>磁链差分残差 V</th></tr></thead><tbody>",
        ]
    )
    for n, a in p["summaries"].items():
        parts.append(
            f"<tr><th>{LABELS[n][0]}</th><td>{a['ticks']}</td><td>{a['peak_current_a']:.3f}</td>"
            f"<td>{a['clip_ticks']}</td><td>{a['max_halfstep_local_error_a']:.6f}</td>"
            f"<td>{a['max_coarse_single_step_shadow_gap_a']:.6f}</td>"
            f"<td>{a['max_independent_lookup_ir_rate_a_s']:.3g}</td>"
            f"<td>{a['max_flux_interpolant_derivative_gap_v']:.4f}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table></div>",
            "<p>FEM差分电感与独立插值磁链的有限差分/中点残差是模型接口诊断，"
            "不是原论文错误或能量一致性证明。原文 Fig.19/20 动态电压阶跃输入、实际速度原始波形、"
            "增益、PWM/死区补偿表和热路径未恢复；未补造缺失输入，未完成原论文科学复现或独立硬件验收。</p></div>",
        ]
    )
    return "".join(parts)


def render_page(p):
    return (
        '<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>OEAL · Gier Fig16</title><style>"
        "body{font:15px/1.6 system-ui,sans-serif;color:#163042;background:#f3f6f9;margin:0}"
        "main{max-width:1060px;margin:auto;padding:16px}.panel{background:white;padding:20px;"
        "border:1px solid #cdd9e1;border-radius:12px}dd{overflow-wrap:anywhere}"
        "dt{font-weight:600}.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;"
        "font-size:13px}td,th{padding:7px;text-align:right;border-bottom:1px solid #c8d5de;"
        "white-space:nowrap}th:first-child{text-align:left}"
        ".legend{display:flex;flex-wrap:wrap;gap:12px;font-size:13px}"
        ".legend i{display:inline-block;width:10px;height:10px;margin-right:5px;border-radius:50%}"
        "svg{display:block;margin:12px 0;border:1px solid #d5dfe7;background:white}"
        "</style><main><h1>OEAL · Gier Fig16 动态辨识</h1>"
        + render_local_gier_fig16(p)
        + "</main></html>\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--receipt-sha", default=RECEIPT_SHA)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    page = render_page(load_gier_fig16_projection(args.root, args.receipt_sha))
    with args.out.open("x", encoding="utf-8") as f:
        f.write(page)


if __name__ == "__main__":
    main()
