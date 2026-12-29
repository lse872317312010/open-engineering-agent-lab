"""Read-only A/B report. All plots and model ports resolve to the replay."""

from benchmarks.ab3_report import HEADER, chart, table
from oeal.model_view import _node, _param, _signal

PORTS = {
    "Fang": (
        "限压为何没能阻止过流",
        "fang",
        "k 采样及发令，旧字作用至 k+1 端点",
        (("raw_q_v", "V"), ("held_alpha_v", "V"), ("current_a", "A")),
        ("Ts", 100, "us"),
    ),
    "Huo": (
        "算式有效与开关可行分开判断",
        "samples",
        "一次 ADC，第二条预装不读取中点",
        (("q_a", "A"), ("estimate_a", "A"), ("instrument_a", "A")),
        ("tick", 100, "ns"),
    ),
    "Dong": (
        "先检查队列中尚未执行的动作",
        "guard",
        "k 预装，k+1 执行",
        (("issued_us", "us"), ("next_bound_a", "A"), ("peak_a", "A")),
        ("cap", 3.6, "A"),
    ),
    "Lan": (
        "哪些电感能产生同一组 ADC 码",
        "m2_jitter_right",
        "同一孔径内两相同时采样",
        (("phase_s", "s"), ("adc_a", "code"), ("adc_b", "code"), ("lq_h", "H")),
        ("ADC", 12, "bit"),
    ),
}
REQUESTS = {
    "Yuan": "端口仅约束 σU₁ 加回算项。必须在首次裁剪时拆开存储量与加法项。",
    "Hu": "仅有图读波形，无法把电压角误差、有效磁链和控制增益分别归因。PI 不能识别文献 [25]。",
    "Wang": "共用 48 V 条件未触发该支路的限压。零残差无法区分图 8 的回写实现。",
    "Jiang": "未限压时两种求逆的 q 电压差为 R(îd−îq)。两轴相等或投影角未知会掩盖差别。",
}


def view(entry, obj):
    name = entry["name"]
    nodes, signals = [], []
    if name in PORTS:
        title, key, epoch, columns, param = PORTS[name]
        file = key + ".csv"
        for col, unit in columns:
            if col not in obj["files"][file]["columns"]:
                raise ValueError("missing evidence port")
            signals.append(_signal(col, name, col, unit, epoch) | dict(run=file))
        nodes.append(
            _node(
                name,
                None,
                title,
                "benchmarks/ab6_" + name.lower() + ".py",
                epoch,
                [_param(*param)],
                [col for col, _ in columns],
            )
        )
    return dict(
        ledger_object_sha256=entry["ledger"],
        nodes=nodes,
        signals=signals,
        experiment={k: obj[k] for k in ("kind", "metrics", "files", "pending")},
    )


def fang(folder, m):
    cases = m["cases"]
    proof = m["certificate"]
    rows = []
    for key in ("fang", "fang_post", "fang_applied", "fang_scale", "step"):
        v = cases[key]
        rows.append(
            [
                key,
                f"{v['radius']:.6f}",
                v["first_clip"] if v["clips"] else "—",
                v["clips"],
                v["ticks"],
                f"{v['peak_applied_v']:.5f}",
                f"{v['terminal_a']:.6g}",
                "过流" if v["status"] == "current_trip" else "域内",
            ]
        )
    return (
        f"<p>48 V 母线，电角速度固定 500 rad/s，端点超过 15 A 停止。"
        f"前四项初始 d 偏差 0.01 A，零指令。原命令和限压记忆在第 "
        f"{cases['fang']['first_clip']} 拍裁剪前具有相同的失稳模态。实载反馈另引入坐标差，"
        f"未限压平衡电流模为 {cases['fang_applied']['equilibrium_a']:.5f} A。</p>"
        + chart(
            folder,
            "初始扰动 · 拍 k 结束的电流模",
            "k",
            "A / k",
            [
                (label, key, "current_a")
                for label, key in (
                    ("原命令", "fang"),
                    ("限压后", "fang_post"),
                    ("实载", "fang_applied"),
                    ("缩放", "fang_scale"),
                )
            ],
        )
        + table(
            ["分支", "谱半径", "首次限压 k", "限压拍", "拍数", "峰实载 V", "终点 A", "结果"], rows
        )
        + f"<p>β₂ 乘 {proof['low_factor']:.3f}–{proof['high_factor']:.3f}。"
        f"零参考下归一化状态的内球半径 {proof['inner_ball_a']} A。"
        f"另从零电流平衡点单次切换至 ≤{proof['step_bound_a']} A 的恒定指令，"
        f"电压上界 {proof['step_voltage_bound_v']:.4f} V，含拍间的电流上界 "
        f"{proof['step_inter_sample_bound_a']:.4f} A。两项条件不可叠加。"
        "有理数矩阵核验只覆盖所列固速模型。</p>"
    )


def huo(folder, m):
    from benchmarks.ab3_gates import data

    stop = m["stop"]
    rows = [
        [
            v["write"],
            v["second"],
            "通过" if int(v["valid"]) else "拒绝",
            v["end_bits"],
            f"{float(v['area_error_v']):.5g}",
            f"{float(v['q_a']):.5g}",
        ]
        for v in data(folder, "edges")
    ]
    return (
        f"<p>分轴假设，归一化 1 A、增益 0.1 A 时，要求 |0.1 tan(e)| ≤ 2|e| 且 |e| &lt; π/2。"
        f"有效边界约 {m['lower']:.9f} A。反向时第 {stop['k']} 拍误差 "
        f"{stop['error_a']:.6f} A，计算命令之前停止。</p>"
        + chart(
            folder,
            "中点仪器只读 · 横轴为采样批次",
            "k",
            "A / k",
            [
                ("ADC", "samples", "q_a"),
                ("估计", "samples", "estimate_a"),
                ("中点真值", "samples", "instrument_a"),
            ],
        )
        + f"<p>合成 10 MHz 计时。16 拍共同写入窗为 {m['earliest'] / 10:.1f}–"
        f"{m['latest'] / 10:.1f} μs 及 {m['next_earliest'] / 10:.1f}–50 μs。"
        f"零点后全低最短 {m['low_ticks'] / 10:.1f} μs。下表只取首拍，500 表示下一零点。"
        "不包含死区和硬件建立保持时间。</p>"
        + table(["首写计数", "再写计数", "边沿", "末态高桥臂数", "均压差 V", "终点 q / A"], rows)
    )


def dong(folder, m):
    return (
        f"<p>取 AB5 第 26 拍采样状态，原动作标称终点 {m['nominal_next_a']:.6f} A。"
        f"失配模型峰值 {m['old_peak_a']:.6f} A。第 27 拍无法再通过新发令阻止该次越界。</p>"
        + table(
            ["同一主矢量", "在线放行", "区间细分后可行", "越界见证", "未判定"],
            [[153, m["online"], m["certified"], m["violated"], m["unresolved"]]],
        )
        + chart(
            folder,
            "锁轴 15° · 3.6 A 约束下的延迟闭环",
            "k",
            "A / k",
            [("待执行段上界", "guard", "pending_bound_a"), ("实际峰值", "guard", "peak_a")],
        )
        + f"<p>R、L 独立变化 ±20%。25 拍内最少放行 {m['min_options']} 个动作，实际峰值 "
        f"{m['peak_a']:.6f} A。若待执行段已经安全，零矢量可保持可行。"
        "控制器未使用离线细分的额外选项。边界安全不保证跟踪更快。</p>"
    )


def lan(folder, m):
    rows = []

    def span(a, b):
        return f"{a * 1e6:.5f}–{b * 1e6:.5f}"

    for key in ("m1_clock", "m1_jitter", "m2_clock", "m2_jitter"):
        v = m[key]
        rows.append(
            [
                key,
                span(v["q_low_h"], v["q_high_h"]),
                span(v["outer_low_h"], v["outer_high_h"]),
                span(v["inner_low_h"], v["inner_high_h"]),
                f"{v['previous_bipolar_h'] * 1e6:.3f}",
                "排除" if v["old_excluded"] else "未排除",
            ]
        )
    v = m["m2_clock"]
    return (
        "<p>电感单位为 μH。前两段 q 读数允许未知共同增益。双通道区间进一步要求已知有效注入、"
        "两轴等电感、零初态及理想量化。jitter 指孔径各自移动 ±0.5 μs，A、B 同时采样。</p>"
        + table(
            ["试验", "仅 q 必要界", "双通道外界", "双通道内界", "旧异号法", "仅 q 能否排除"], rows
        )
        + "<p>外界以外不可行，内界每一点均可行。每组用两个不同电感产生相同的六对原始码。"
        "区间宽度描述信息缺失。</p>"
        f"<p>两档差分后，固定共同孔径时模拟量恰好给出真实极点。2 号机的负段差由"
        f" {v['ideal_counts'][2]:.3f} 变为 {v['observed_counts'][2]} 码，"
        f"极点由 {v['true_pole']:.6f} 升到 {v['code_pole']:.6f}。"
        f"旧公式将量化误差放大，估计从 {v['analog_bipolar_h'] * 1e6:.3f} μH 变为 "
        f"{v['previous_bipolar_h'] * 1e6:.3f} μH，已超出仅 q 必要界。</p>"
    )


def render(root, index, records):
    views = {x["name"]: view(x, records[x["name"]]) for x in index}
    papers = {x["name"]: x for x in index}

    def source(name):
        doi = papers[name]["doi"]
        return f'<a href="https://doi.org/{doi}">{doi}</a>'

    style = HEADER.split("</style>")[0].replace("A/B R3", "A/B R6")
    out = [
        style,
        """aside{margin-top:1.3em} .metric{font-size:1.2em;color:#0a625e}
    @media print{section{break-before:page}tr,figure{break-inside:avoid}}
    </style><main><header id="top">OEAL　/　A + B　/　ROUND 06
    <h1>过流、开关时序与辨识边界</h1>
    四个机制的条件见证，另四篇只列缺失记录。未复现原作者台架，未获部署准入。
    <nav>""",
    ]
    out.extend(f'<a href="#{name}">{name}</a>' for name in PORTS)
    out.append(
        '<a href="#pending">尚缺记录</a></nav></header>'
        '<p><a href="manifest.json">八篇 DOI</a>　<a href="sources.json">来源</a>　'
        '<a href="views.json">模型投影</a></p>'
    )
    for name, body in (("Fang", fang), ("Huo", huo), ("Dong", dong), ("Lan", lan)):
        obj = records[name]
        title, _, epoch, _, (param, value, unit) = PORTS[name]
        out += [
            f'<section id="{name}"><h2>{name}　{title}</h2>',
            source(name),
            f'<p class="metric">{epoch}　·　{param} {value} {unit}</p>',
            body(root / name, obj["metrics"]),
            f"<aside>原图仍需　{obj['pending']}</aside>",
            "<details><summary>轨迹、模型信号与账本</summary>",
            table(
                ["信号", "单位", "CSV"],
                [[p["column"], p["unit"], p["run"]] for p in views[name]["signals"]],
            ),
        ]
        out.extend(
            f'<div><a href="{name}/{key}">{key}</a>　{doc["rows"]} 行　'
            f"<small>{doc['sha256']}</small></div>"
            for key, doc in sorted(obj["files"].items())
        )
        out.append(
            f'<a href="{name}/ledger/{papers[name]["ledger"]}.json">账本</a></details>'
            '<p><a href="#top">返回目录 ↑</a></p></section>'
        )
    out.append('<section id="pending"><h2>其余四篇还缺哪些记录</h2>未新增实验或模拟指标。')
    for name, reason in REQUESTS.items():
        out.append(
            f"<h3>{name}</h3>{source(name)}<p>{reason}</p><aside>{records[name]['pending']}</aside>"
            f'<a href="{name}/ledger/{papers[name]["ledger"]}.json">请求记录</a>'
        )
    out.append("</section></main></html>")
    return views, "".join(out)
