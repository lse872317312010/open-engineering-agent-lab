"""Offline projections only. Use the existing OEAL graph, chart and table adapters."""

from benchmarks import ab4_dong as dong
from benchmarks import ab4_hu as hu
from benchmarks.ab3_gates import data
from benchmarks.ab3_report import HEADER, chart, table
from oeal.model_view import _node, _param, _signal

PORTS = {
    "Fang": ("p3_L25", "iq_a", "A", "k", 100),
    "Hu": ("f14_m1_dual_L7_nominal_slots", "alpha_v", "V", "kn+j", 500),
    "Wang": ("f200_v235_d2_fig8", "recalled_q_v", "V", "k", 100),
    "Jiang": ("a_corrected", "prediction_d_a", "A", "k+1", 500),
    "Dong": ("deg5_m1_box", "peak_a", "A", "k..k+1", 50),
}


def projection(index, records):
    views = {}
    for entry in index:
        name = entry["name"]
        record = records[name]
        nodes, signals = [], []
        if name in PORTS:
            run, col, unit, epoch, period = PORTS[name]
            path = run + ".csv"
            if col not in record["files"][path]["columns"]:
                raise ValueError("missing projected signal")
            src = f"benchmarks/ab4_{name.lower()}.py"
            params = [_param("Th" if name == "Hu" else "Ts", period, "us")]
            nodes.append(_node(name, None, name, src, record["method"], params, [col]))
            signals.append(_signal(col, name, col, unit, epoch) | dict(run=path))
        views[name] = dict(
            ledger_object_sha256=entry["ledger"],
            nodes=nodes,
            signals=signals,
            experiment={k: record[k] for k in ("kind", "metrics", "files", "pending")},
        )
    return views


def hu_page(folder, m):
    low, high = m["range_wb"]
    obs = data(folder, "fig12_voltage")
    worst = max(abs(float(x["v_error"])) for x in obs if not int(x["calibrated"]))
    phase = max(abs(float(x["phase_error_deg"])) for x in obs)
    text = (
        f"<p>仅用图 12(a) 首段 70.6 V，得到有效磁链 {m['psi_wb']:.5f} Wb。"
        f"读数 ±5 V 对应 {low:.5f}–{high:.5f} Wb，未形成统计置信区间。"
        f"其余八段最大幅值差 {worst:.2f} V。各面板初相单独对齐后，最大相位差 {phase:.2f}°。</p>"
    )
    text += table(
        ["图 12 方式", "图读延迟 µs", "槽延迟 µs", "偏差 µs"],
        [
            [label, v["chart_us"], v["lag_us"], round(v["error_us"], 1)]
            for label, v in zip(["双指令 m=1", "恒 αβ", "双指令 m=2"], m["inset"], strict=True)
        ],
    )
    text += "<p>横向两像素约 14.6 µs。装载延迟可分辨，绝对编码器相位仍未知。</p>"
    text += chart(
        folder,
        "图 14 同一电机，横轴为采样序号 k，k=40 阶跃",
        "k",
        "iq / A",
        [(f"L̂/L = {r}", f"f14_m1_dual_L{int(r * 10)}_nominal", "iq") for r in hu.RATIOS],
        span=(38, 62),
        stairs=True,
    )
    rows = data(folder, "fig14_windows")
    text += table(
        ["L̂/L", "首项 k", "d / A·ms", "q / A·ms", "q 相对值", "表 II 相对值"],
        [
            [
                float(v["Lhat_over_L"]),
                v["first_k"],
                *[
                    round(float(v[s]), 4)
                    for s in ("d_ams", "q_ams", "relative_q", "reported_relative_q")
                ],
            ]
            for v in rows
            if v["variant"] == "nominal"
        ],
    )
    variants = m["variants"].values()
    floor = min(v["q07_floor"] for v in variants)
    ceiling = max(v["table_q07_ceiling"] for v in variants)
    peak = max(v["flux_interval_peak_v"] for v in variants)
    text += (
        "<p>式 28 从第 1 拍开始。第 0 拍仅作敏感性检查。即使允许两个窗口按相同比例混合，"
        f"五种解释下 L̂/L=0.7 的 q 相对值也至少为 {floor:.4f}，表中舍入上界为 {ceiling:.4f}。"
        f"把有效磁链变动折算到平衡电压，两个字的峰值上界为 {peak:.2f} V，低于 173.21 V。"
        "在固定速度和正确平衡初始化下，改磁链或公共单位倍率均无法消除该差距。</p>"
    )
    text += table(
        ["假设", "式 28 最大相对差", "含当拍最大相对差", "图 15 RMS / dB", "有限窗差 / A/V"],
        [
            [
                label,
                round(v["k1"]["max_relative_gap"], 4),
                round(v["k0"]["max_relative_gap"], 4),
                round(v["chart_rms_db"], 3),
                f"{v['max_finite_dft_gap_a_v']:.2g}",
            ]
            for label, v in m["variants"].items()
        ],
    )
    text += (
        "<p>图 15 取四种延时各六个有符号频率。有限窗差为 20 V 阶跃差分频响与"
        "解析频响的最大复数差。η=0 的读图误差较小，尚不能锁定作者实现。"
        "PI 仅为工程带宽对照，未冒充 [25]。</p>"
    )
    return text


def dong_page(folder, m):
    text = chart(
        folder,
        "电角 5°，R × 1.2、L × 0.8，各拍两段峰值，阈值 18 A",
        "k",
        "|i| / A",
        [(x, "deg5_m1_" + x, "peak_a") for x in ("full", "direction", "cap", "box")],
        stairs=True,
    )
    fields = ("slope_calls", "unavailable", "excluded", "changes", "breaches", "hidden", "empty")
    text += table(
        [
            "策略",
            "首选斜率",
            "首选不同",
            "代价变差",
            "实际字变更",
            "越界拍",
            "仅段间越界",
            "无解拍",
        ],
        [
            [p, *[sum(v[k] for name, v in m.items() if name.endswith("_" + p)) for k in fields]]
            for p in dong.POLICIES
        ],
    )
    text += (
        "<p>每种策略 768 拍，每拍均搜索 3 × 51 个二次动作。首选不同包含并列。"
        "每种策略的独立审计另用 4608 次首选斜率与同样的次选枚举。box 每拍还做 204 次区间传播。"
        "实际字变更以同一状态的六矢量首选为准，去掉零时长片段。"
        "certified 只改变首选筛法。cap 和 box 分别按标称和区间模型限制电流，改变了目标。</p>"
    )
    text += table(
        ["轨迹", "d RMS / A", "q RMS / A", "峰值 / A", "越界拍"],
        [
            [key, *[round(v[k], 4) for k in ("d_rms_a", "q_rms_a", "peak_a")], v["breaches"]]
            for key, v in m.items()
            if key.startswith("deg5_m1_")
        ],
    )
    return text


def detail(name, folder, m):
    if name == "Hu":
        return hu_page(folder, m)
    if name == "Dong":
        return dong_page(folder, m)
    if name == "Fang":
        return chart(
            folder,
            "图 13，电感估计为实际值的 2.5 倍，横轴为 ms",
            "time_s",
            "iq / A",
            [(x, x + "_L25", "iq_a") for x in ("p1", "p3")] + [("固定 PI", "pi_L10", "iq_a")],
            scale=1000,
            span=(79, 84),
            stairs=True,
        ) + table(
            ["工况", "首个响应 / A", "线性所需母线 V", "物理谱半径", "式 14 谱半径"],
            [
                [
                    k,
                    round(v["first_response_a"], 4),
                    round(v["required_bus_v"], 2),
                    round(v["physical_radius"], 5),
                    round(v["eq14_radius"], 5),
                ]
                for k, v in m.items()
                if k != "pi_L10"
            ],
        )
    if name == "Wang":
        text = chart(
            folder,
            "200 Hz、235 V，k=170 从 12 A 回到 6 A",
            "k",
            "跟踪误差 / A",
            [(k, "f200_v235_" + k, "error_a") for k in ("d2_fig8", "d2_raw", "d0_pi")],
            span=(165, 210),
        )
        text += (
            "<p>回落拍数要求在余下窗口的误差均 ≤0.12 A。"
            "若 12 A 平台不可达，回落时间不能单独比较。</p>"
        )
        return text + table(
            ["工况", "限幅拍", "12 A 末误差 / A", "回落拍数", "回落 IAE / A·ms"],
            [
                [
                    k,
                    v["clips"],
                    round(v["plateau_error_a"], 3),
                    v["release_ticks"] or "未保持",
                    round(v["release_iae_ams"], 3),
                ]
                for k, v in m.items()
                if v["design"] != 1
            ],
        )
    if name == "Jiang":
        return (
            "<p>四幅图的 q 参考各自读图固定，d 和 q 观测量留作比较。"
            "去掉前 100 拍后统计一秒。图中一像素约 0.3 A。</p>"
        ) + table(
            [
                "面板与算法",
                "图读 q* / A",
                "d 均值 / A",
                "q 均值 / A",
                "d 差 / A",
                "q 差 / A",
                "限幅拍",
            ],
            [
                [
                    k,
                    *[
                        round(v[x], 3)
                        for x in ("q_ref_a", "mean_d_a", "mean_q_a", "delta_d_a", "delta_q_a")
                    ],
                    v["clips"],
                ]
                for k, v in m.items()
            ],
        )
    if name == "Lan":
        return (
            "<p>同形孤立脉冲、相同初态和公共压降，非负、单位和、同相位滤波。"
            "排除按表值 ±0.5 µH 判断。其余情况仍不确定。</p>"
        ) + table(
            ["工况", "下界 µH", "表 2 µH", "可排除"],
            [
                [k, round(v["bound_uh"], 3), v["reported_uh"], "是" if v["excluded"] else "否"]
                for k, v in m.items()
            ],
        )
    if name == "Huo":
        return table(
            ["模式", "设定延时 µs", "式 5 Hz", "图 8 Hz", "反推 µs"],
            [
                [
                    k,
                    v["delay_us"],
                    round(v["eq5_hz"], 1),
                    v["fig8_hz"],
                    round(v["equivalent_us"], 2),
                ]
                for k, v in m.items()
            ],
        )
    return (
        "<p>100 µs、死区 2.5 µs。图 9 参考 1→3 A，图 10 的 L̂/L 为 0.67 与 1.5。"
        "只能辨识 σm+d。缺少内部电压读数时，外部数据无法恢复回写点。</p>"
    )


def render(root, index, records):
    style = HEADER.split("</style>")[0].replace("A/B R3", "A/B R4")
    text = (
        style
        + """</style><main><header id="top">OEAL　/　A + B　/　ROUND 04
<h1>哪些论文读数能由电流环重现</h1>
五篇新增受限闭环，三篇仅核对来源及可辨识性。均未科学验收或获准部署。
原生电气模型只在列明的假设下有效。<nav>"""
    )
    text += "".join(f'<a href="#{n}">{n}</a>' for n in records)
    text += (
        '</nav></header><p><a href="views.json">模型投影</a>　'
        '<a href="sources.json">来源摘要</a></p>'
    )
    for item in index:
        n = item["name"]
        r = records[n]
        label = "原生条件实验" if n in PORTS else "来源核查"
        text += f'<section id="{n}"><h2>{n}　{label}</h2>'
        text += f'<a href="https://doi.org/{r["doi"]}">{r["doi"]}</a>　{r["method"]}'
        text += detail(n, root / n, r["metrics"]) + f"<aside>{r['pending']}</aside>"
        text += (
            f'<a href="{n}/ledger/{item["ledger"]}.json">OEAL 账本</a>　<a href="#top">返回目录</a>'
        )
        if r["files"]:
            text += f"<details><summary>原始数据 · {len(r['files'])} 个 CSV</summary>"
            text += "".join(f'<a href="{n}/{f}">{f}</a><br>' for f in r["files"]) + "</details>"
        text += "</section>"
    return text + "</main></html>\n"
