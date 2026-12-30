"""Private numerical evidence for Li/Song source free-shaft load replay."""
# ruff: noqa: E501  # Keep audited HTML text and numeric cells intact.

import hashlib
import json
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.3390/en19235672"
RESULT_SHA = "722ffb05e1c88c5aafc399bf1ceaec3ce529c41658ffb96916f84b7f67b66311"
RECEIPT_SHA = "4352e369bbf616456fd3b6b6be1da9a8aaff32234dbfbe1d060914e5492cc698"
PDF_SHA = "0ee9c88bd9ef2b4b2662b7fd297698ebc4d03279e378cf4079e6873d7a8478f8"
ENTRY = "benchmarks/li_acsmdo_source_load.py"
PREVIOUS = "benchmarks/frontier_li_fcs_mpc.py"
PINS = {
    ENTRY: "6b562e4a27d65be9de094c0b6a860055b1a8a685010d5053d8412af54a3069fb",
    PREVIOUS: "31f6affaf8ef4a8ec1ba193378a8868c3cfbe235177fd7c54cb47813cd887bd4",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
ROOT = Path(__file__).resolve().parents[2]
SPECS = [
    ("combinedhigh", "conventional", 20),
    ("combinedhigh", "CSMDO", 20),
    ("combinedhigh", "ACSMDO", 20),
    ("combinedhigh", "ACSMDO", 30),
    ("Llow", "conventional", 20),
    ("Llow", "ACSMDO", 20),
    ("nominal", "ACSMDO", 20),
]


def load_li_acsmdo_load_projection(result_path, receipt_path, pdf_path, result_sha, catalog_row):
    require(result_sha == RESULT_SHA, "reviewed Li source replay required")
    require(
        type(catalog_row) is dict
        and catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "frontier_dec30",
        "canonical Li identity differs",
    )
    e = catalog_row.get("entrypoint", {})
    require(
        e.get("path") == PREVIOUS and e.get("sha256") == PINS[PREVIOUS],
        "existing canonical Li entry differs",
    )
    for name, digest in PINS.items():
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "reviewed Li code differs")

    def read(path, digest, size):
        path = Path(path).absolute()
        p = _file(path.parent, path.name)
        require(p.stat().st_size == size, "Li artifact size differs")
        b = p.read_bytes()
        require(hashlib.sha256(b).hexdigest() == digest, "Li artifact digest differs")
        return b

    raw = read(result_path, RESULT_SHA, 97738)
    receipt = json.loads(read(receipt_path, RECEIPT_SHA, 377))
    read(pdf_path, PDF_SHA, 3149911)
    require(
        receipt
        == {
            "doi": DOI,
            "entry_sha256": PINS[ENTRY],
            "prior_observer_sha256": PINS[PREVIOUS],
            "result_sha256": RESULT_SHA,
            "source_sha256": PDF_SHA,
        },
        "Li receipt semantics differ",
    )
    r = json.loads(raw)
    require(
        r["source"]["pdf_sha256"] == PDF_SHA
        and r["source"]["pages"] == 21
        and r["full_acceptance"] is False
        and r["source_clock_us"] == {"plant": 5, "control": 20, "record": 10},
        "Li source and scope differ",
    )
    rows = r["result_branches"]
    require(
        [(x["case"], x["mode"], x["implemented_delay_us"]) for x in rows] == SPECS
        and all(
            x["ticks"] == 60000 and x["plant_midpoints"] == 240000 and x["max_cost_delta_A"] < 1e-9
            for x in rows
        ),
        "Li replay scope differs",
    )
    require(
        rows[2]["record_10us"]["rmse_A"][2] < rows[3]["record_10us"]["rmse_A"][2]
        and rows[2]["control_20us"]["rmse_A"][2] > rows[2]["record_10us"]["rmse_A"][2],
        "Li timing counterexample differs",
    )
    # Keep numerical aggregates only; do not attach source or trace paths.
    return {"rows": [{k: v for k, v in x.items() if k != "sparse_trace"} for x in rows]}


def render_local_li_acsmdo_load(p):
    rows = p["rows"]
    out = [
        '<section class="local-paper-evidence" data-local-evidence="li-acsmdo-source-load">',
        "<h4>Li/Song ACSMDO · 原论文1.2s自由转子负载工况</h4>",
        "<p>21页正式出版PDF严格输入成功。此前固定转速条件复现保留。本次按原文310 V、1500 rpm、5→15→10 Nm（0.4/0.8 s）、零初值；控制20µs、原生中点5µs、记录10µs，速度PI Kp=.17756 A/rpm、Ki=8.8782 A/(rpm·s)，q轴参考±30 A。旧积分器输出、回退条件积分及首索引平局处理是明确选择，非作者公布的原始实现。</p>",
        f"<p>源PDF <code>{PDF_SHA}</code><br>审核代码 <code>{PINS[ENTRY]}</code><br>结果 <code>{RESULT_SHA}</code><br>回执 <code>{RECEIPT_SHA}</code></p>",
        "<h5>7条闭环、420,000次控制、1,680,000个中点积分步</h5>",
        "<table><thead><tr><th>条件/算法/延迟</th><th>源联合RMSE A</th><th>10µs RMSE A</th><th>20µs RMSE A</th><th>源THD 2–50 %</th><th>10µs THD %</th><th>20µs THD %</th><th>源/10µs/20µs 开关 kHz</th></tr></thead><tbody>",
    ]
    names = {"combinedhigh": "综合高偏差", "Llow": "低电感", "nominal": "标称"}

    def fmt(v):
        return "—" if v is None else f"{v:.4f}"

    for row in rows:
        s = row["source_table4"]
        a = row["record_10us"]
        b = row["control_20us"]
        target = s[2] if s else row["source_fig8_joint_A"]
        label = f"{names[row['case']]}/{row['mode']}/{row['implemented_delay_us']}µs"
        out.append(
            f"<tr><td>{label}</td><td>{fmt(target)}</td><td>{fmt(a['rmse_A'][2])}</td><td>{fmt(b['rmse_A'][2])}</td><td>{fmt(s[3] if s else None)}</td><td>{fmt(a['thd_2_to_50_percent'])}</td><td>{fmt(b['thd_2_to_50_percent'])}</td><td>{fmt(s[4] if s else None)} / {fmt(a['switching_kHz'])} / {fmt(b['switching_kHz'])}</td></tr>"
        )
    out += [
        "</tbody></table>",
        "<p>综合高偏差30µs实际延迟保留20µs预测器，首半段用k−2矢量、后半段用k−1矢量。联合RMSE明显增加，与源Fig8趋势相符但不视为数值验收。THD谐波2–50按完整电角周期512点重采样；低电感传统控制和综合高偏差ACSMDO的THD差异保留，不能以电流RMSE相近掩盖。</p>",
        "<h5>综合高偏差稳态表5与名义预测</h5><table><thead><tr><th>算法</th><th>源d/q平均误差A</th><th>10µs d/q平均误差A</th><th>源d/q峰峰值A</th><th>10µs d/q峰峰值A</th><th>源 / 10µs / 20µs 调节ms</th></tr></thead><tbody>",
    ]
    for row in rows[:3]:
        s = row["source_table5"]
        a = row["record_10us"]
        b = row["control_20us"]

        def fmt2(vals):
            return " / ".join(fmt(v) for v in vals)

        out.append(
            f"<tr><td>{row['mode']}</td><td>{fmt2(s[:2])}</td><td>{fmt2(a['mean_A'])}</td><td>{fmt2(s[2:4])}</td><td>{fmt2(a['ripple_A'])}</td><td>{fmt2([s[4], a['settling_ms'], b['settling_ms']])}</td></tr>"
        )
    maxima = [max(x["local_independent_max_abs"][i] for x in rows) for i in range(4)]
    pr = rows[-1]["prediction_rmse_A"]
    cost = max(x["max_cost_delta_A"] for x in rows)
    out += [
        "</tbody></table>",
        f"<p>标称参数预测d/q RMSE {pr[0]:.6f}/{pr[1]:.6f} A；源文0.01741/0.01659 A。每200控制周期两半段独立αβ RK4 1.25µs局部参考，最大误差d/q {maxima[0]:.3e}/{maxima[1]:.3e} A、机械速度 {maxima[2]:.3e} rad/s、机械角 {maxima[3]:.3e} rad；候选成本最大差 {cost:.3e} A。局部积分误差不是整条独立闭环。</p>",
        "<p>源MATLAB原始轨迹、精确PI更新顺序、平局与指标窗实现仍未获；无作者硬件、无完整论文科学验收。此页仅显示审核聚合数值，不包含源图、原始波形或私有路径。</p></section>",
    ]
    return "".join(out)
