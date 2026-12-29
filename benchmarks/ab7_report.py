"""Read-only projection of the two AB7 ledgers into OEAL signals and charts."""

from math import ceil

from benchmarks.ab3_report import HEADER, chart, table
from oeal.model_view import _node, _param, _signal

PORTS = {
    "Fang": (
        "表 2 的极点与图 13 的振荡",
        "f13c",
        "k 读上一条原始命令，按发令角投影，k+1 装载",
        ("Ts", 100, "µs"),
        ["q_a", "pred_q_a", "prior_q_v", "held_beta_v", "raw_q_v", "next_q_a"],
    ),
    "Jiang": (
        "预测误差如何进入电流环",
        "f2000_printed",
        "k 读已装载电压，预测 k+1，在 k+1 坐标下求逆并预装",
        ("fs", 2000, "Hz"),
        ["q_a", "pred_q_a", "held_beta_v", "raw_q_v", "err_q_a", "comm_q_a"],
    ),
}
LABEL = {"standard": "常规", "printed": "印刷", "corrected": "仅改 R 项", "flux": "旋转磁链"}


def view(row, obj):
    name = row["name"]
    title, key, epoch, parameter, columns = PORTS[name]
    file = key + ".csv"
    node = _node(
        name,
        None,
        title,
        "benchmarks/ab7_" + name.lower() + ".py",
        epoch,
        [_param(*parameter), _param("DC", obj["metrics"]["bus_v"], "V")],
        columns,
    )
    signals = []
    for col in columns:
        if col not in obj["files"][file]["columns"]:
            raise ValueError("missing CSV port")
        unit = "V" if col.endswith("_v") else "A"
        signals.append(_signal(col, name, col, unit, epoch) | dict(run=file))
    return dict(
        ledger_object_sha256=row["ledger"],
        nodes=[node],
        signals=signals,
        experiment={k: obj[k] for k in ("metrics", "files", "pending", "scope", "evidence_level")},
    )


def upper(value):
    """Round the certified upper bound towards +infinity for display."""
    return f"{ceil(value * 1_000_000) / 1_000_000:.6f}"


def fang(folder, m):
    proof = m["certificate"]
    figure = m["f13c_reading"]
    lo, hi = m["fit_interval_rad_s"]
    tests = m["check"]
    cases = m["cases"]
    return (
        "<p>式 12–13 读旧预测与旧扰动。表 2 用式 14 单独检验。取 Lc/Lm=2，"
        "αmTs=1/90，印刷 β₂ 直接更新电压状态。下界覆盖任意实转速。</p>"
        + table(
            ["组别", "表中极点模", "极点模下界", "表中 H∞", "稳定时 H∞", "有理数分段 · 两项"],
            [
                [
                    k.upper(),
                    v["table_radius"],
                    v["lower_radius"],
                    v["table_hinf"],
                    f"> {v['stable_hinf_floor']}",
                    f"{v['cells']} / {v['gain_cells']}",
                ]
                for k, v in sorted(m["table2"].items())
            ],
        )
        + "<aside>三个极点模、P1 与 P2 的 H∞ 无法按该读法取得。P3 的 H∞ 仍待核对。"
        "物理保持含电阻与角度延迟，使用另一组状态矩阵。</aside>"
        "<h3>② 工况与校准</h3>"
        f"<p>1.6 Ω · 9 mH · 0.006 Wb · 100 V 合成母线。用图 11(a) 阶跃前的蓝线 "
        f"{m['fit_pre_a'] * 1000:.1f} mA 推出等效电角速度 {m['speed_rad_s']:.3f} rad/s，"
        f"±8 mA 对应 {lo:.2f}–{hi:.2f} rad/s。冻结后再比其余曲线。</p>"
        + table(
            ["留出平台", "图读 A", "仿真 A", "差 mA", "±8 mA"],
            [
                [
                    k,
                    f"{v['figure_a']:.4f}",
                    f"{v['native_a']:.4f}",
                    f"{1000 * v['delta_a']:+.2f}",
                    "带内" if v["within"] else "带外",
                ]
                for k, v in sorted(tests.items())
            ],
        )
        + "<h3>③ 电气闭环与原图差距</h3>"
        + chart(
            folder,
            "图 10、11 · DPCC 的 q 轴电流，横轴为相对阶跃拍 n",
            "n",
            "A",
            [
                ("指令", "f10_dpcc", "ref_q_a"),
                ("10 倍 R", "f10_dpcc", "q_a"),
                ("10 倍磁链", "f11_dpcc", "q_a"),
                ("无失配", "f9_dpcc", "q_a"),
            ],
            stairs=True,
        )
        + chart(
            folder,
            "图 13 · 电感估计为实际的 2.5 倍，横轴为相对阶跃拍 n",
            "n",
            "A",
            [("指令", "f13c", "ref_q_a"), ("P3", "f13c", "q_a"), ("P1", "f13d", "q_a")],
            span=(-1, 40),
            stairs=True,
        )
        + "<aside>图 13(c) 的蓝线在约 4.1–5 ms 间覆盖 "
        f"{figure['q_min_a']:.3f} 至 {figure['q_max_a']:.3f} A。"
        f"在 30–45 rad/s、固定投影从发令角到装载角的范围内，P3 在 n=31…40 的"
        f"电流误差上界为 {upper(proof['tail_a'])} A。该假设无法解释图中摆幅。</aside>"
        f"<p>160 拍齐次增益上界 {upper(proof['block_norm'])}。从零指令平衡点跳至 0.2 A，"
        f"命令幅值全程不超过 {proof['voltage_v']:.2f} V。此界只覆盖固定转速与所列预载。</p>"
        + table(
            ["轨迹", "物理谱半径", "n=2 的 q / A", "末点 q / A", "所需母线 V"],
            [
                [
                    k,
                    f"{v['radius']:.5f}",
                    f"{v['first_a']:.5f}",
                    f"{v['last_a']:.5f}",
                    f"{v['min_bus_v']:.2f}",
                ]
                for k, v in sorted(cases.items())
            ],
        )
        + "<p>Fang 图 10、11 的 P1 分支不读 R 和磁链估计，复用图 9 P1 的同一条轨迹。</p>"
    )


def jiang(folder, m):
    cases = m["cases"]
    boundary = m["standard_2k"]
    rows = []
    for v in sorted(
        cases.values(), key=lambda c: (-c["fs_hz"], c["ref_q_a"], list(LABEL).index(c["mode"]))
    ):
        w = v["window"]
        values = (
            [
                f"{w[k]:.4f}"
                for k in ("signed_d_a", "signed_q_a", "forecast_rms_a", "tracking_rms_a")
            ]
            if w
            else ["—"] * 4
        )
        rows.append(
            [
                v["fs_hz"],
                v["ref_q_a"],
                LABEL[v["mode"]],
                f"{v['radius']:.4f}",
                *values,
                f"{v['peak_a']:.4f}",
                f"{v['clips']} / {v['applied_clips']}",
                "满窗" if w else f"第 {v['ticks']} 拍停止",
            ]
        )
    diff = cases["f2000_printed"]["window"]
    bands = []
    for hz in ("10000", "2000", "1000"):
        group = m["bands"][hz]

        def span(r):
            return f"{r[0]:.4f} 至 {r[1]:.4f}"

        bands.append(
            [
                hz,
                *[span(group[k]["rms_a"]) for k in ("printed", "corrected", "flux")],
                span(group["inverse_difference_a2"]),
                span(group["printed"]["delta_q_v"]),
            ]
        )
    return (
        "<p>常规式 2–4、印刷式 9–12、仅把求逆 q 轴电阻项改成 Rîq、"
        "先旋转电感磁链再换算电流的工程分支。式 12 末项取 T=Ts。</p>"
        "<h3>② 同机输入与计分</h3>"
        "<p>370 rpm · 22 极对 · 0.54 Ω · 5.8 / 6.9 mH · 0.18 Wb。"
        "右栏图读 q* 同时给四组，d*=0。400 V 合成母线，17 A 端点监测。"
        "预热 20 ms，按式 13 统计上一拍预测减本拍采样的 1 s 有符号均值。"
        "另报两轴向量 RMS，全部电流单位为 A。ρ 来自未限压模型。</p>"
        "<aside>图 12 正文写 10、2 kHz，下栏标 CR=7.4。按表 1，"
        "2 kHz 对应 14.74，1 kHz 对应 7.37。两种解释分列。</aside>"
        + table(
            [
                "Hz",
                "q*",
                "方法",
                "ρ",
                "均差 d",
                "均差 q",
                "预测 RMS",
                "跟踪 RMS",
                "峰值",
                "裁剪发令 / 装载",
                "窗口",
            ],
            rows,
        )
        + "<h3>③ 时序、失效与同输入拆分</h3>"
        + chart(
            folder,
            "2 kHz · 上一拍的 d 轴预测误差，横轴为采样拍 k",
            "k",
            "A",
            [(LABEL[mode], "f2000_" + mode, "err_d_a") for mode in LABEL],
            span=(1, 45),
        )
        + chart(
            folder,
            "2 kHz · 常规法端点电流模，横轴为发令拍 k，端点在 k+1",
            "k",
            "A",
            [
                ("监测线", "f2000_standard", "monitor_a"),
                ("12.5 A", "f2000_standard", "endpoint_a"),
                ("12.84 A", "f2000_standard_1284", "endpoint_a"),
                ("12.85 A", "f2000_standard_1285", "endpoint_a"),
            ],
            span=(0, 12),
        )
        + f"<p>在 12–13 A 的恒定参考内，常规法的全窗端点边界约为 "
        f"{boundary['ceiling_q_a']:.6f} A，约束最紧处是第 {boundary['endpoint']} 拍。"
        "1 kHz 常规法在第二个端点停机，刚裁剪的下一条命令尚未装载。</p>"
        f"<p>2 kHz 印刷轨迹，保持相同电流与已装载电压。两种旋转次序之差的 RMS 为 "
        f"{diff['commutator_rms_a']:.5f} A，剩余磁链近似误差为 "
        f"{diff['linked_rms_a']:.5f} A。逐拍向量相加，合成 RMS 为 "
        f"{diff['forecast_rms_a']:.5f} A。</p>"
        "<p>把图读 q* 上下各放宽 0.5 A。每个频率共用同一个参考。"
        "前三列为预测 RMS 范围，差值按仅改 R 项减印刷式的均方误差计算。"
        "最后一列在印刷轨迹同一输入下计算两种未限压命令之差 R(îd−îq)。</p>"
        + table(["Hz", "印刷 A", "仅改 R 项 A", "旋转磁链 A", "均方差值 A²", "Δuq V"], bands)
        + "<aside>仅改 R 项未降低预测 RMS。旋转磁链分支仍有残差，"
        "不能据此认定作者采用了该实现。图 11 左右给定不同，无法直接比较台架幅值。</aside>"
    )


def render(root, index, records):
    style = HEADER.split("</style>")[0].replace("A/B R3", "A/B R7")
    views = {row["name"]: view(row, records[row["name"]]) for row in index}
    out = [
        style,
        """@media print{figure,tr{break-inside:avoid}.scroll{overflow:visible}
    th,td{font-size:9px;padding:4px}section{break-before:page}}
    </style><main><header id="top">OEAL　 /　 A + B　 /　 ROUND 07
    <h1>原图里哪些差距能用模型解释</h1>
    两篇固定转速电流环 · 方程核对、原生电气闭环、原图留出比较<br>
    仅限条件仿真。未取得作者内部波形，未进行真机试验或准入。
    <nav><a href="#Fang">Fang</a><a href="#Jiang">Jiang</a></nav></header>
    <p><a href="manifest.json">两篇 DOI</a>　<a href="sources.json">源摘要</a>　
    <a href="views.json">模型投影</a></p>""",
    ]
    for row, body in zip(index, (fang, jiang), strict=True):
        name, doi = row["name"], row["doi"]
        obj = records[name]
        title, _, epoch, _, _ = PORTS[name]
        trials = obj["metrics"]["cases"]
        out.extend(
            [
                f'<section id="{name}"><h2>{name}　{title}</h2><a href="https://doi.org/{doi}">{doi}</a>',
                f"<h3>① 方程与端口</h3>{epoch}。",
                body(root / name, obj["metrics"]),
                f"<p>独立递推最大差　{max(t['gap_a'] for t in trials.values()):.3g} A　"
                f"{max(t['gap_v'] for t in trials.values()):.3g} V</p>",
                f"<aside>下一步　{obj['pending']}</aside>",
                "<details><summary>信号、轨迹与来源账本</summary>",
                table(
                    ["端口", "单位", "示例"],
                    [[p["column"], p["unit"], p["run"]] for p in views[name]["signals"]],
                ),
            ]
        )
        out.extend(
            f'<div><a href="{name}/{key}">{key}</a>　{doc["rows"]} 行　'
            f"<small>{doc['sha256']}</small></div>"
            for key, doc in sorted(obj["files"].items())
        )
        out.append(
            f'<a href="{name}/ledger/{row["ledger"]}.json">账本</a></details>'
            '<p><a href="#top">返回目录 ↑</a></p></section>'
        )
    return views, "".join(out + ["</main></html>"])
