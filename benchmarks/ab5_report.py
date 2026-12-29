"""Read-only, three-layer projection of the A/B comparison ledgers."""

import html
from collections import Counter

from benchmarks import ab5_locked as locked
from benchmarks import ab5_shaft as shaft
from benchmarks.ab3_report import HEADER, chart, table
from oeal.model_view import _node, _param, _signal

STATUS = dict(
    recovered="回带", residual="残差", current_trip="过流终止", blocked_tangent="越域终止"
)
TAGS = dict(
    soft="小阶跃",
    offset="初始偏差",
    demand="限幅阶跃",
    shift="参数偏移",
    pulse="低幅",
    reverse="反向",
    aligned="0°",
    rotated="15°",
    skew="15° 边沿提前",
)
HEAD = dict(
    Common="共用基线",
    Fang="观测器的上一条电压",
    Yuan="限幅后的内部记忆",
    Hu="一次采样，两次装载",
    Wang="新电机上的 2DOF",
    Lan="辨识误差如何进入 PI",
    Huo="中点估计与实际时序",
    Jiang="凸极电机的求逆项",
    Dong="一拍延迟下的开关选择",
)
# Each selected file is only an entry point. Every projected record references all its traces.
EXAMPLES = {
    "Common": ("demand", ("pi", "dpcc")),
    "Fang": ("soft", ("fang", "fang_post", "fang_applied", "fang_scale")),
    "Yuan": ("demand", ("yuan", "yuan_post")),
    "Hu": ("demand", ("pi_half", "hu")),
    "Wang": ("shift", ("wang",)),
    "Lan": ("", ("m2_fixed", "m2_loss_peak", "m2_loss_rise", "m2_loss_bipolar")),
    "Huo": ("reverse", ("pi", "model", "literal", "axis")),
    "Jiang": ("soft", ("pi_ip", "printed", "corrected")),
    "Dong": ("shift", locked.DONG),
}
BRANCH = {
    "Hu": "一次 ADC → 两条电压预装 → 延迟 50 μs → 各保持 50 μs",
    "Jiang": "预测至 k+1 → 按预测电角度投影 → 延迟 500 μs → IPMSM",
    "Lan": "两电平各三组 → 12 位双分流 ADC → Lq → 留出 PI 跟踪，延迟 100 μs",
    "Huo": "单 ADC → 两条命令预装 → 延迟 25 μs → 中点仪器只读",
    "Dong": "预测待装载段 → 候选矢量 → 1 μs 定时器 → 延迟 50 μs",
}


def entries(name):
    case, modes = EXAMPLES[name]
    return [(mode, mode + "_" + case if case else mode, "q_a") for mode in modes]


def trials(obj):
    return obj["metrics"].get("loops", obj["metrics"])


def projection(items, records):
    views = {}
    for entry in items:
        name = entry["name"]
        obj = records[name]
        key = entries(name)[0][1]
        stats = trials(obj)[key]
        stage = {"Dong": "staged_us", "Lan": "staged_v", "Huo": "staged_v"}.get(
            name, "staged_alpha_v"
        )
        applied = stage.replace("staged", "applied")
        unit = "us" if name == "Dong" else "V"
        words = key if name in ("Dong", "Lan") else key + "_slots"
        ports = [
            ("ref_q_a", "ADC", "A", "k", key),
            ("q_a", "ADC", "A", "k", key),
            (stage, "drive", unit, "issue", words),
            (applied, "drive", unit, "load", words),
            ("peak_a", "plant", "A", "interval", key),
        ]
        params = [
            _param("Ts", stats["period_s"], "s"),
            _param("Vdc", stats["bus_v"], "V"),
            _param("Iref", stats["current_request_limit_a"], "A"),
            _param("trip", stats["trip_a"], "A"),
        ]
        src = (
            "benchmarks/ab5_"
            + ("lan" if name == "Lan" else "shaft" if name in shaft.PAPERS else "locked")
            + ".py"
        )
        nodes = [
            _node("ADC", None, "采样与指令", src, obj["method"], params, ["ref_q_a", "q_a"]),
            _node(
                "drive",
                "ADC",
                "逆变器与回授",
                src,
                BRANCH.get(name, "采样 → 限压 → 延迟 100 μs → 静止 αβ 保持"),
                [],
                [stage, applied],
            ),
            _node(
                "plant",
                "drive",
                "原生 PMSM",
                "src/oeal/models/pmsm.py",
                "自由轴与独立磁链积分" if name in shaft.PAPERS else "锁轴与独立 RL 解",
                [],
                ["peak_a"],
            ),
        ]
        signals = []
        for col, node, u, epoch, run in ports:
            file = run + ".csv"
            if col not in obj["files"][file]["columns"]:
                raise ValueError("unrecorded view signal")
            signals.append(_signal(col, node, col, u, epoch) | dict(run=file))
        views[name] = dict(
            ledger_object_sha256=entry["ledger"],
            nodes=nodes,
            signals=signals,
            experiment={k: obj[k] for k in ("common_baseline", "metrics", "files", "pending")},
        )
    return views


def fmt(x):
    return "—" if x is None else f"{x:.5g}"


def results(name, records):
    data = trials(records[name])
    if records[name]["common_baseline"]:
        data = trials(records["Common"]) | data
    groups = (
        shaft.CASES
        if name in shaft.PAPERS
        else (locked.H_CASES if name == "Huo" else locked.D_CASES if name == "Dong" else ("",))
    )
    rows = []
    for tag in groups:
        for key, s in sorted(data.items()):
            if tag and not key.endswith("_" + tag):
                continue
            complete = s["status"] in ("recovered", "residual")
            title = TAGS[tag] + " · " + key[: -len(tag) - 1] if tag else key
            limits = (
                s["current_excess"]
                if name == "Dong"
                else f"{s['voltage_clips']} / {s['applied_clips']}"
            )
            rows.append(
                [
                    title,
                    STATUS[s["status"]],
                    s["native_ticks"],
                    fmt(s["measured_rms_a"]) if complete else "—",
                    fmt(s["peak_error_a"]) if complete else "—",
                    fmt(s["peak_current_a"]),
                    limits,
                    s["ref_clips"],
                    fmt(s["end_rms_a"]),
                ]
            )
    return table(
        [
            "工况与方法",
            "末段",
            "拍数",
            "RMS / A",
            "峰误差 / A",
            "峰电流 / A",
            "超过 3.6 A 拍数" if name == "Dong" else "限压 发令 / 实载",
            "限流指令",
            "末段 RMS / A",
        ],
        rows,
    )


def diagnostic(name, m):
    if name == "Lan":
        rows = []
        for k, v in sorted(m["pilots"].items()):
            b = v["adc_interval"]
            top = (
                fmt(b["max_h"] * 1e6)
                if b["max_h"]
                else ("不相容" if not b["compatible"] else "无上界")
            )
            rows.append(
                [
                    k,
                    v["peak_on_zero"],
                    *(fmt(v["bias_pct"][x]) for x in ("peak", "rise", "bipolar")),
                    top,
                ]
            )
        return table(
            ["校准", "零段峰数 / 6", "峰值偏差 %", "定时偏差 %", "异号偏差 %", "异号 L 上界 / μH"],
            rows,
        ) + (
            "<p>asym 只改负向电压，异号比值越域。峰值与定时估计沿用 late 对照。"
            "量化后的点估计越域，不一定能排除全部模拟值。fixed 仅作已知参数参照。</p>"
        )
    if name == "Dong":
        return table(
            [
                "策略与工况",
                "d RMS / A",
                "q RMS / A",
                "端点越界",
                "无可行解",
                "斜率调用",
                "定时组合",
            ],
            [
                [
                    k,
                    fmt(v["rms_d_a"]),
                    fmt(v["rms_q_a"]),
                    v["endpoint_excess"],
                    v["no_action"],
                    v["active_slopes"],
                    v["timed_pairs"],
                ]
                for k, v in sorted(m.items())
            ],
        )
    if name == "Huo":
        return table(
            ["策略与工况", "中点 RMS / A", "停止前归一化误差"],
            [
                [
                    k,
                    fmt(v["midpoint_rms_a"]),
                    fmt(v["block"]["normalized_error"]) if v["block"] else "—",
                ]
                for k, v in sorted(m.items())
            ],
        )
    rows = []
    for key, v in sorted(m.items()):
        if not key.endswith("_soft"):
            continue
        gain = v["sensitivity"]
        stress = m[key[:-4] + "demand"]
        rows.append(
            [
                key[:-5],
                fmt(gain.get("peak_gain")),
                fmt(gain.get("last20_gain")),
                fmt(v["fixed_radius"]),
                fmt(stress["prior_gap_v"]),
                fmt(stress["correction_v"]),
            ]
        )
    return table(
        [
            "小阶跃与扰动",
            "最大分离倍数",
            "末段倍数",
            "Fang 固速谱半径",
            "大阶跃历史差 / V",
            "大阶跃回算 / V",
        ],
        rows,
    )


def findings(name, m):
    if name == "Common":
        return "PI 与 DPCC 都按固定设计转速计算。大阶跃下 DPCC 的 RMS 较低，末段仍有残差。"
    if name == "Fang":
        return (
            "把 P1 直接换到 0.8 mH 后，三种电压记忆都过流。保持 gβ₂ 的缩放"
            "使固定转速小信号谱半径降至 "
            + fmt(m["fang_scale_soft"]["fixed_radius"])
            + "，仅属工程诊断。"
        )
    if name == "Yuan":
        return (
            "小阶跃没有限压，两支一致。大阶跃的回转残差峰值为 "
            + fmt(m["yuan_post_demand"]["correction_v"])
            + " V。外部轨迹无法确定原机采用哪条内部支路。"
        )
    if name == "Hu":
        return "只与半槽 PI 比较。采用 n=2、m=1、K=0.4、α=0.1，保持双电压。未识别文献 [25]。"
    if name == "Wang":
        return (
            "合成的 48 V 工况未触发 RST 限压，无法由此验证限幅回写。保留 400 V 原工况的历史结论。"
        )
    if name == "Jiang":
        return "小阶跃下修正式的 RMS 略高于印刷式。大阶跃三种方法都触发保护，部分窗口无法排名。"
    if name == "Lan":
        return "提前采样使峰值落在零电压段。异号公式对量化敏感，不能用后续跟踪误差反推辨识准确度。"
    if name == "Huo":
        return "分轴假设在反向时超过正切域。中点仪器不参与控制。只对完整窗口比较跟踪。"
    return (
        "15° 标称时约束消除了 "
        + str(m["adjacent_rotated"]["current_excess"])
        + " 拍越界，参数偏移后约束支路仍越界 "
        + str(m["constrained_shift"]["current_excess"])
        + " 拍。计数不等于运算时间。"
    )


def render(root, items, records):
    style = HEADER.split("</style>")[0].replace("A/B R3", "A/B R5")
    counts = Counter(v["status"] for obj in records.values() for v in trials(obj).values())
    out = [
        style,
        """h2 a{font-size:.6em;margin-left:1em}h3{color:#336862}
    section{scroll-margin-top:12px} .summary{font-size:1.1em;background:#e5eeeb;padding:.8em}
    @media print{section{break-before:page}tr,figure{break-inside:avoid}}
    </style><main><header id="top">OEAL　/　A + B　/　ROUND 05
    <h1>电流环、采样与电压装载</h1>八篇工程对照，含自由轴负载、锁轴辨识与双段开关。
    原文方程的使用范围逐篇列出。所有试验仅具模型仿真证据，均未获科学验收或实机准入。
    <nav>""",
    ]
    out.extend(f'<a href="#{x["name"]}">{x["name"]}</a>' for x in items)
    out += [
        '</nav></header><p><a href="views.json">模型投影</a>　'
        '<a href="sources.json">来源摘要</a>　<a href="manifest.json">八篇清单</a>　'
        '<a href="common.json">共享对照</a></p>',
        '<p class="summary">'
        + f"{sum(counts.values())} 组闭环　"
        + "　".join(f"{text} {counts[k]}" for k, text in STATUS.items())
        + "　另有 8 组脉冲校准</p>",
        """<p>同组统一参考、电流指令圆、延迟、负载和母线。表中 RMS 为采样电流对已限指令的矢量误差。
          末 20 拍均在指令上限 2% 内记为回带，不代表渐近稳定。过流按周期内超过 15 A 记，
          该周期结束后停止。短窗只保留原始证据。不同电机与时钟不跨组排名。</p>
          <p>自由轴以 0.01 A 的 d 轴初始扰动检验分离倍数。小阶跃、初始偏差、限幅阶跃与参数偏移
          均使用同一负载序列。偏移时实际 R 增加 25%，L 减少 25%。锁轴 Huo 与 Dong 偏移为
          R 增加 20%，L 减少 20%。详见压缩包内的复算说明。</p>""",
    ]
    views = projection(items, records)
    for item in items:
        name = item["name"]
        obj = records[name]
        m = obj["metrics"]
        nodes = views[name]["nodes"]
        display = " · ".join(
            f"{p['name']} {fmt(p['value'])} {p['unit']}" for p in nodes[0]["parameters"]
        )
        key = entries(name)[0][1]
        motor = trials(obj)[key].get("nominal", trials(obj)[key]["actual"])
        source = (
            f'<a href="https://doi.org/{item["doi"]}">{item["doi"]}</a>' if item["doi"] else "OEAL"
        )
        base = '<a href="#Common">查看共用 PI、DPCC</a>　' if obj["common_baseline"] else ""
        ref_file = max(
            (k for _, k, _ in entries(name)), key=lambda k: obj["files"][k + ".csv"]["rows"]
        )
        err = fmt(max(v["current_gap_a"] for v in trials(obj).values()))
        chart_case = TAGS.get(EXAMPLES[name][0], "电机 2 · 注入降幅")
        out += [
            f'<section id="{name}"><h2>{name}　{HEAD[name]}<a href="#top">返回目录 ↑</a></h2>',
            f"<h3>01　来源与结论</h3>{source}<p>{obj['method']}</p>",
            '<p class="summary">' + findings(name, m) + "</p>",
            f"<aside>原图待核　{obj['pending']}</aside>",
            f"<h3>02　模型与时序</h3><p>{nodes[1]['equation']}</p><p>{display}</p>",
            f"<p>示例 {key}　R {fmt(motor['stator_resistance_ohm'])} Ω　"
            f"Ld / Lq 为 {fmt(motor['d_inductance_h'] * 1000)} / "
            f"{fmt(motor['q_inductance_h'] * 1000)} mH。{nodes[2]['equation']}。</p>",
            table(
                ["信号", "单位", "时刻", "示例轨迹"],
                [[s["column"], s["unit"], s["epoch"], s["run"]] for s in views[name]["signals"]],
            ),
            "<h3>03　闭环结果与原始轨迹</h3>" + base,
            chart(
                root / name,
                f"{chart_case} · q 电流与参考",
                "time_s",
                "A　/　ms",
                [("参考", ref_file, "ref_q_a"), *entries(name)],
                scale=1000,
                stairs=True,
            ),
            results(name, records),
            "<details><summary>诊断量与误差来源</summary>",
            diagnostic(name, m),
            "</details>",
            f"<p>独立电流参考最大差 {err} A。</p>",
            "<details><summary>原始证据与校验摘要</summary>",
            f'<a href="{name}/ledger/{item["ledger"]}.json">账本</a> '
            f"<small>{item['ledger']}</small>",
            "<p>基准 <small>" + obj["base"] + "</small></p>",
        ]
        out.extend(
            f'<div><a href="{name}/{html.escape(f)}">{html.escape(f)}</a>　'
            f"{meta['rows']} 行　<small>{meta['sha256']}</small></div>"
            for f, meta in sorted(obj["files"].items())
        )
        out.append("</details></section>")
    return "".join(out + ["</main></html>"])
