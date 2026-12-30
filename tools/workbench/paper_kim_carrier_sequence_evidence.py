"""Private read-only complementary Kim source display/carrier-sequence projection."""

# ruff: noqa: E501
import hashlib
import json
import math
from pathlib import Path

DOI = "10.3390/electronics15163510"
PDF = "345fd38cb15071fea865b29f75afbd8cddc6a41247f23628bcaf595796604d3b"
PAGES = {
    "17": "d8625b6a1ed09fb4eb52d38c645cfb3586325d6bd4ed1aecfaf791d109b9a9b8",
    "19": "93855bf7d6a65b4175bae4afef3ed5ddaea736113928eb6f621ec4c851e097fb",
}
RESULT = "6c64a45cecad45097f0eed98ab800eabebe56de74d5ecb7986a8ea7e212921aa"
RECEIPT = "ed6d94897445e13a343408a3880e7a4f4b3ef4d88da039d526184995b442a04c"
ENTRY = "benchmarks/kim_carrier_sequence.py"
PRIOR = "benchmarks/kim_single_shunt_hfi.py"
ROOT = Path(__file__).resolve().parents[2]
CORE = {
    PRIOR: "15c347e05127409b09df4dd42d950e895b26b13299d574f30ef0ef9cc3a3db0d",
    "benchmarks/reproduce_hu_fscd.py": "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093",
    "benchmarks/zhu_deadbeat_prediction.py": "ac2b264124bdfaf673bcf18dbfbffaad75f0204dde86bd938062dfe3b35f5434",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
ENTRY_SHA = "4fc613e551e749ad5e2f6c22a9f098c803ef73e8e73e15dba5298592b6f2618a"
MODES = {
    "pvi4": ("PVI Fs/4", 19, 0.5, 4),
    "pvi2": ("PVI Fs/2", 20, 1.0, 2),
    "rvi3": ("RVI Fs/3", 23, 1.0, 3),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path, digest, size=None):
    p = Path(path).absolute()
    require(p.is_file() and p.resolve() == p, "linked or missing Kim carrier artifact")
    n = p.stat().st_size
    require(
        0 < n <= 14_000_000 and (size is None or n == size), "Kim carrier artifact size differs"
    )
    raw = p.read_bytes()
    require(
        len(raw) == n and hashlib.sha256(raw).hexdigest() == digest,
        "Kim carrier artifact identity differs",
    )
    return raw


def load_kim_carrier_sequence_projection(
    result_path, receipt_path, pdf_path, pages_root, result_sha, catalog_row
):
    require(result_sha == RESULT, "reviewed Kim carrier result required")
    require(
        type(catalog_row) is dict
        and catalog_row.get("doi") == DOI
        and catalog_row.get("intake_cohort") == "frontier_dec30"
        and catalog_row.get("input_policy") == "operator_local",
        "canonical Kim identity differs",
    )
    e = catalog_row.get("entrypoint")
    require(
        type(e) is dict and e.get("path") == PRIOR and e.get("sha256") == CORE[PRIOR],
        "canonical prior Kim entry differs",
    )
    for path, digest in {**CORE, ENTRY: ENTRY_SHA}.items():
        read(ROOT / path, digest)
    read(pdf_path, PDF, 9045336)
    for p, digest in PAGES.items():
        read(Path(pages_root) / f"page-{p}.rgb", digest, 1786 * 2526 * 3)
    r = json.loads(read(result_path, RESULT, 30779))
    rec = json.loads(read(receipt_path, RECEIPT, 1039))
    require(
        rec
        == dict(
            doi=DOI,
            source_sha256=PDF,
            result_sha256=RESULT,
            entry_sha256=ENTRY_SHA,
            prior_sha256=CORE[PRIOR],
            core_sha256=CORE,
        ),
        "Kim reviewed receipt differs",
    )
    require(
        r["doi"] == DOI
        and r["pdf_sha256"] == PDF
        and r["page_rgb_sha256"] == PAGES
        and r["conditional_sequence_period_count"] == 834
        and r["source_conditions"]
        == dict(
            switch_period_s=0.0002,
            Vdc_V=300.0,
            deadtime_s=0.7e-6,
            Tmin_s=7e-6,
            R_ohm=0.9,
            Ld_H=0.0094,
            Lq_H=0.0181,
            flux_Wb=0.183,
            pole_pairs=4,
            mechanical_rpm=90,
            nominal_injection_V=50,
            rated_current_rms_A=2.97,
            rated_load_label_Nm=2.3,
        ),
        "Kim carrier source scope differs",
    )
    display = r["display"]
    require(set(display) == set(MODES), "Kim carrier source coverage differs")
    for m, (_, fig, load, periods) in MODES.items():
        a = display[m]
        require(
            a["figure"] == fig
            and a["load_fraction"] == load
            and a["source_injection_periods"] == periods
            and len(a["plateau"]) == 10
            and len(a["detected_edges_x"]) == 9
            and sum(v is None for v in a["detected_edges_x"]) == int(m == "rvi3")
            and all(v is None or v[0] <= 200 <= v[1] for v in a["spacing_us_bounds"])
            and all(
                v is None or v[0] <= periods * 200 <= v[1] for v in a["repeat_cycle_us_bounds"]
            ),
            "Kim carrier displayed timing differs",
        )
    rows = r["native"]
    require(
        len(rows) == r["native_cases"] == 15
        and all(a["completed_periods"] == 834 and a["rejected"] is None for a in rows)
        and sum(a["completed_periods"] for a in rows) == r["native_periods"] == 12510
        and sum(a["native_holds"] for a in rows) == r["native_holds"] == 118428
        and r["native_guard_stops"] == 0
        and 0 <= r["independent_max_a"] < 2e-14,
        "Kim carrier native scope differs",
    )
    overlap = {}
    for m, (_, _, load, _) in MODES.items():
        a = [x for x in rows if x["mode"] == m]
        require(
            len(a) == 5 and sum(x["load_fraction"] == load for x in a) == 4,
            "Kim carrier branch count differs",
        )
        overlap[m] = []
        for metric in ("midpoint_a", "late_a", "stale_a"):
            count = sum(x["source_display_peak_numeric_overlap"][metric] is True for x in a)
            require(
                all(
                    (x["source_display_peak_numeric_overlap"][metric] is None)
                    == (x["load_fraction"] != load)
                    and math.isfinite(x[metric]["peak"])
                    and 0 <= x[metric]["rms"] <= x[metric]["peak"]
                    for x in a
                ),
                "Kim source comparison scope differs",
            )
            overlap[m].append(count)
    require(
        overlap == {"pvi4": [0, 0, 4], "pvi2": [3, 0, 0], "rvi3": [0, 3, 2]},
        "Kim source interval overlap differs",
    )
    require(
        [x["above_rated_vector_periods"] for x in rows if x["iq_policy"] == "rated_current"]
        == [0, 715, 442],
        "Kim conditional rated-vector guard summary differs",
    )
    return dict(display=display, rows=rows, overlap=overlap, reference=r["independent_max_a"])


def n(x):
    return f"{x:.6g}"


def span(v):
    return "–".join(n(x) for x in v)


def total_span(intervals):
    v = [x for x in intervals if x is not None]
    return span([min(x[0] for x in v), max(x[1] for x in v)])


def render_local_kim_carrier_sequence(p):
    out = [
        '<section class="local-paper-evidence" data-local-evidence="kim-carrier-sequence">',
        "<h3>Kim/Han：多载波电流重构与显示时序（追加证据）</h3>",
        "<p>保留原 1512 单周期采样/电压几何面板。本次直接核对 Fig19/20/23 显示：90 rpm、5 kHz、50 V 高频注入；300 V 母线、7 µs 最小作用窗口、0.7 µs 死区。PVI Fs/4 为半负载，PVI Fs/2 与 RVI Fs/3 为额定负载，非同条件 A/B。</p>",
        "<table><thead><tr><th>源图/模式</th><th>负载</th><th>可辨阶梯边</th><th>相邻显示 µs（范围并集）</th><th>重复显示 µs（范围并集）</th><th>蓝色 Ia_Err 可见峰值 A</th></tr></thead><tbody>",
    ]
    for m, (label, fig, load, _) in MODES.items():
        a = p["display"][m]
        edges = sum(v is not None for v in a["detected_edges_x"])
        out.append(
            f"<tr><td>Fig{fig} {label}</td><td>{n(load * 100)}%</td><td>{edges}/9</td><td>{total_span(a['spacing_us_bounds'])}</td><td>{total_span(a['repeat_cycle_us_bounds'])}</td><td>{span(a['displayed_error_peak_a_bounds'])}</td></tr>"
        )
    out.extend(
        [
            "</tbody></table>",
            "<p>所有已分辨相邻间隔包含 200 µs；重复间隔分别包含 800/400/600 µs。RVI 一处变化仅 1.5 px，不可分辨，保留空值。只验证显示阶梯周期，不代表实际 ADC 采样时间或开关边沿。蓝色误差取选定可见区域、箭头刻度与描边不确定性；不是原始样本、实测 RMS 或全轨迹极值。黄/粉重叠不能当作零误差；RVI 图的两种时间轴不可直接对齐。</p>",
            f"<p>15 条连续条件序列，各 834 周期（166.8 ms，电气 6 Hz），共 12510 个载波周期 / 118428 个分段保持，独立增广线性指数参考最大差 {n(p['reference'])} A，零双额定数值门停止。源参数 R=.9 Ω、Ld=9.4 mH、Lq=18.1 mH、磁链 .183 Wb、4 极对；固定转速、id=0 基波前馈，不是作者电流环或 PLL。候选 MVI、Eq14 量纲一致候选、比较器及 1/3 µs ADC 假设不代表原固件。</p>",
            "<table><thead><tr><th>模式</th><th>负载%</th><th>初始 Iq 假设</th><th>偏置/比较器/ADC µs</th><th>中点峰 A</th><th>后采样峰 A</th><th>迟一拍峰 A</th><th>增量差峰 A</th><th>采样间距 µs</th><th>超额定向量门的周期</th><th>显示区间数值重合（中/后/迟）</th></tr></thead><tbody>",
        ]
    )
    for a in p["rows"]:
        label = MODES[a["mode"]][0]
        policy = "转矩标签" if a["iq_policy"] == "torque" else "额定电流"
        pol = "下" if a["polarity"] == "below" else "反阈值上"
        offset = "有" if a["offset"] else "无"
        flags = "/".join(
            "未比较" if v is None else "是" if v else "否"
            for v in (
                a["source_display_peak_numeric_overlap"][k]
                for k in ("midpoint_a", "late_a", "stale_a")
            )
        )
        out.append(
            f"<tr><td>{label}</td><td>{n(a['load_fraction'] * 100)}</td><td>{policy} {n(a['initial_iq_a'])} A</td><td>{offset}/{pol}/{n(a['adc_us'])}</td><td>{n(a['midpoint_a']['peak'])}</td><td>{n(a['late_a']['peak'])}</td><td>{n(a['stale_a']['peak'])}</td><td>{n(a['increment_a']['peak'])}</td><td>{span(a['spacing_us'])}</td><td>{a['above_rated_vector_periods']}</td><td>{flags}</td></tr>"
        )
    out.extend(
        [
            "</tbody></table>",
            "<p>同名义负载下数值区间重合数（各 4 条；中点/后采样/迟一拍）：PVI4 0/0/4，PVI2 3/0/0，RVI3 0/3/2。不同参考时刻给出不同匹配，不能从源图确定作者采用何种时刻。PVI2 对齐时误差降低但迟一拍误差反而扩大；RVI 两种比较器的后采样误差不同。额定电流初始化的 PVI2/RVI3 分别 715/442 个周期超出工程向量门，不是实际电流 RMS 超载。换负载条件不作源图数值比较。</p>",
            "<p>无原始 ADC/PWM 记录、实际 MVI 选择、解调与 PLL、实测相电流或独立硬件验收；此追加证据不改变原论文目录、原 1512 工况面板或科学验收状态。</p>",
            "</section>",
        ]
    )
    return "".join(out)
