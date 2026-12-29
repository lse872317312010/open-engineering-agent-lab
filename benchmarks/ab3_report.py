"""Read-only structure, settings and raw-experiment projection. No browser solver."""

import html
import json
from pathlib import Path

from benchmarks.ab3_gates import data
from oeal.model_view import _node, _param, _signal
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json

COLORS = ("#00685f", "#bd4826", "#315ba4", "#8c477d", "#6c6e30")
HEADER = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>OEAL · A/B R3</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f2f3ef;color:#142e31;font:16px/1.65 system-ui}
main{max-width:1140px;margin:auto;padding:3vw}header{background:#11373d;color:white;padding:4%}
h1{font-size:clamp(28px,4vw,48px);line-height:1.22;margin:.34em 0}h2{margin:0 0 .2em}
h3{margin:1.5em 0 .3em}a{color:#00635e}header a{color:#b1eddb;margin-right:1em}
section{padding:3.5%;margin:24px 0;background:white;border-top:4px solid #14756c}
small,code{overflow-wrap:anywhere}aside{color:#913c1c;border-left:3px solid #bd4826;
background:#fff4e9;padding:10px 16px;margin:12px 0}.scroll,pre{overflow:auto}
table{width:100%;white-space:nowrap;border-collapse:collapse;font-variant-numeric:tabular-nums}
th,td{text-align:right;padding:6px 10px;border-bottom:1px solid #d4e2da;font-size:.9em}
th{background:#e5eeeb}th:first-child,td:first-child{text-align:left}
figure{margin:12px 0}svg{width:100%;display:block;min-width:490px}figcaption{font-size:.91em}
summary{cursor:pointer;font-weight:650}details{margin-top:12px}
pre{max-height:350px;background:#f2f5f3;padding:1em}nav{margin-top:20px}.box{margin-right:1.5em}
</style><main><header id="top">OEAL　/　A + B　/　ROUND 03
<h1>电流环的延迟、限幅与选矢量误差</h1>
八篇原生电气实验与独立复算。各项结果均受模型条件限制，尚未获科学验收或闭环准入。
未运行硬件、Simulink 或 Lean。<nav>"""


def table(head, rows):
    def cells(values, tag):
        return "<tr>" + "".join(f"<{tag}>{html.escape(str(x))}</{tag}>" for x in values) + "</tr>"

    return (
        '<div class="scroll"><table><thead>'
        + cells(head, "th")
        + "</thead><tbody>"
        + "".join(cells(row, "td") for row in rows)
        + "</tbody></table></div>"
    )


def chart(folder, title, axis, ylabel, series, *, scale=1.0, span=None, stairs=False):
    plots = []
    for name, key, col in series:
        points = [
            (float(r[axis]) * scale, float(r[col]))
            for r in data(folder, key)
            if r[col] != "" and (not span or span[0] <= float(r[axis]) * scale <= span[1])
        ]
        plots.append((name, points))
    xs, ys = zip(*(point for _, points in plots for point in points), strict=True)
    xmin, xmax, ymin, ymax = min(xs), max(xs), min(ys), max(ys)
    pad = max(0.001, 0.07 * (ymax - ymin))
    ymin, ymax = ymin - pad, ymax + pad

    def x(v):
        return 75 + 750 * (v - xmin) / (xmax - xmin)

    def y(v):
        return 210 - 187 * (v - ymin) / (ymax - ymin)

    out = [
        f'<figure><strong>{title}</strong><div class="scroll">',
        f'<svg role="img" aria-label="{title}" viewBox="0 0 850 250">',
        f'<text x="8" y="14" font-size="12">{ylabel}</text>',
    ]
    for k in range(6):
        a, b = xmin + (xmax - xmin) * k / 5, ymin + (ymax - ymin) * k / 5
        out.append(
            f'<path d="M75 {y(b):.2f}H825" stroke="#dbe4e3"/>'
            f'<text text-anchor="end" x="69" y="{y(b) + 4:.2f}" font-size="12">{b:.3g}</text>'
            f'<text text-anchor="middle" x="{x(a):.1f}" y="232" font-size="12">{a:g}</text>'
        )
    legend = []
    for (name, pairs), color in zip(plots, COLORS[: len(plots)], strict=True):
        path = []
        for k, (a, b) in enumerate(pairs):
            if axis == "hz" and k and pairs[k - 1][0] < 0 < a:
                path.append(f"M{x(a):.2f} {y(b):.2f}")
            elif k and stairs:
                path.append(f"H{x(a):.2f}V{y(b):.2f}")
            else:
                path.append(f"{'L' if k else 'M'}{x(a):.2f} {y(b):.2f}")
        out.append(f'<path d="{"".join(path)}" stroke="{color}" fill="none" stroke-width="2"/>')
        legend.append(f'<span class="box" style="color:{color}">━ {name}</span>')
    return "".join(out + ["</svg></div><figcaption>", *legend, "</figcaption></figure>"])


def hu_page(folder, m, params):
    fit = params["bandwidth"]
    matched = [
        v["command_reference_gap_a"] for v in m.values() if v["command_reference_gap_a"] is not None
    ]
    body = [
        """<h3>图 12 · 参考与响应</h3>
    300 V、1500 rpm、5 极对、125 Hz。主分支取 0.03 Wb、αA/Ts 和双更新角补偿假设。
    电流在 100 µs 拍首采样，电压以 50 µs 为间隔装载。""",
        f"<p>{len(matched)} 个适用分支的整段参考递推最大差为 {max(matched):.2e} A。"
        "参考递推不使用实际控制器状态或输出电压。</p>",
        chart(
            folder,
            "双指令 m=1 · 时间 / ms",
            "time_s",
            "A",
            [
                ("iq*", "f12_m1", "ref_q"),
                ("iq", "f12_m1", "iq"),
                ("id*", "f12_m1", "ref_d"),
                ("id", "f12_m1", "id"),
            ],
            scale=1000.0,
            stairs=True,
        ),
        chart(
            folder,
            "8 ms 附近的实际静止系电压 · 时间 / ms",
            "time_s",
            "V",
            [
                ("双指令 m=1", "f12_m1_slots", "beta_v"),
                ("恒 αβ", "f12_ab_slots", "beta_v"),
                ("双指令 m=2", "f12_m2_slots", "beta_v"),
            ],
            scale=1000.0,
            span=(7.65, 8.6),
            stairs=True,
        ),
        table(
            ["分支", "装载延迟 / µs", "响应 / 拍", "最大字差 / V", "限幅拍"],
            [
                [
                    label,
                    round(m[key]["first_load_offset"] * 50),
                    m[key]["response_tick"],
                    f"{m[key]['split_v']:.3f}" if key != "f12_m2" else "u1 缺席",
                    m[key]["clips"],
                ]
                for key, label in (
                    ("f12_m1", "双指令 m=1"),
                    ("f12_ab", "恒 αβ"),
                    ("f12_m2", "m=2"),
                    ("f12_flux80", "磁链 0.08 Wb"),
                    ("f12_flux200", "磁链 0.20 Wb"),
                )
            ],
        ),
        "<h3>图 13 · 1 kHz 采样，2 kHz 开关</h3>",
        chart(
            folder,
            "q 轴阶跃 · 时间 / ms",
            "time_s",
            "A",
            [(f"m={i}", f"f13_m{i}", "iq") for i in range(1, 5)],
            scale=1000.0,
            span=(20, 42),
            stairs=True,
        ),
    ]
    rows = []
    for i in range(1, 5):
        v = m[f"f13_m{i}"]
        rows.append(
            [
                i,
                f"{v['first_delta_q_a']:.4f}",
                v.get("label_a", "未标"),
                f"{v['delta_from_label_a']:+.4f}" if i < 4 else "—",
                v["response_tick"],
            ]
        )
    body += [
        table(["m", "首拍 Δiq / A", "图示 / A", "差 / A", "响应 / 拍"], rows),
        "<h3>图 14 · 电机固定为 3.75 mH，仅改变估计电感</h3>",
        "每轴 t₀ 后第 1 至 20 拍，IAE 以 A·ms 显示。表 II 原数无单位，比例以标称为 1。",
    ]
    rows = []
    for i in (7, 10, 13):
        key = f"f14_m1_L{i}"
        v = m[key]
        rows.append(
            [
                v["ratio"],
                f"{v['iae_d_ams']:.4f}",
                f"{v['iae_q_ams']:.4f}",
                " / ".join(map(str, v["table_ii"])),
                f"{v['observed_q_relative']:.3f}",
                f"{v['table_q_relative']:.3f}",
                f"{m[key + '_bw']['radius']:.4f}",
            ]
        )
    body += [
        table(["Lhat/L", "d", "q", "表 d / q", "q 比例", "表比例", "匹配 PI 谱半径"], rows),
        f"<p>标称 −3 dB 截止为 {fit['hu_hz']:.4f} Hz，匹配 PI 为 {fit['pi_hz']:.4f} Hz。"
        f"对应相位 {fit['hu_phase_deg']:.1f}° 和 {fit['pi_phase_deg']:.1f}°。"
        "Lhat/L=1.3 时匹配 PI 的线性谱半径大于 1。PI 仅作工程对照，未复原 [25]。</p>",
        chart(
            folder,
            "q 电流 · 时间 / ms",
            "time_s",
            "A",
            [(str(i / 10), f"f14_m1_L{i}", "iq") for i in (7, 10, 13)],
            scale=1000.0,
            span=(38, 65),
            stairs=True,
        ),
        "<h3>图 15 · 阶跃和有符号频响分开核对</h3>",
        chart(
            folder,
            "20 V q 轴扰动 · 时间 / ms",
            "time_s",
            "A",
            [(f"m={i}", f"f15_m{i}", "iq") for i in range(1, 5)],
            scale=1000.0,
            span=(1, 10),
            stairs=True,
        ),
        chart(
            folder,
            "阶跃差分得到的频响 · 频率 / Hz",
            "hz",
            "dB / (A/V)",
            [(f"m={i}", f"f15_m{i}_frequency", "db_a_v") for i in range(1, 5)],
        ),
    ]
    rows = []
    for i in range(1, 5):
        v = m[f"f15_m{i}"]
        spec = v["spectrum"]
        rows.append(
            [
                i,
                f"{v['peak_q_a']:.4f}",
                *[
                    f"{spec[k]['db_a_v']:.2f} / {spec[k]['visual_db']:.1f}"
                    for k in ("negative", "positive")
                ],
                f"{spec['max_complex_error_a_v']:.2e}",
            ]
        )
    body += [
        table(["m", "峰值 Δiq / A", "负频峰 / 目读 dB", "正频峰 / 目读 dB", "解析差 A/V"], rows),
        "<p>零频不取对数。原图仅作粗略目读，解析差衡量两条计算路径的一致性。"
        "m=2 时 αA 为 0.1、0.2、0.3 的 2% 稳定时间分别为 "
        + "、".join(
            f"{m[x]['settle_2pct_s'] * 1000:.1f}"
            for x in ("f15_alpha_low", "f15_m2", "f15_alpha_high")
        )
        + " ms。</p>",
    ]
    return "".join(body)


def dong_page(folder, m, params):
    out = [
        """<h3>相邻候选遗漏了反向矢量</h3>
    第 2 拍的相邻集合为 6、1、2，全搜首选 4。下图先保留长时漂移，再放大前 12 拍。
    全搜指首矢量遍历 6 个有效矢量，第二矢量始终只在零和两邻居中选。""",
        chart(
            folder,
            "等 q 分支 · d 电流随拍号变化",
            "k",
            "A",
            [("原 30 拍重选", "archive_tie_local", "d_a"), ("原全搜", "archive_tie_full", "d_a")],
        ),
        chart(
            folder,
            "等 q 分支 · 前 12 拍",
            "k",
            "A",
            [
                ("全搜及方向触发", "base_tie_direction", "d_a"),
                ("固定 2 拍", "base_tie_p2", "d_a"),
                ("误差触发", "base_tie_event", "d_a"),
            ],
            span=(0, 11),
        ),
        f"<p>三项条件分别为峰值 |d| ≤ {2 * params['threshold_d_a']:.4f} A，斜率调用少于 540，"
        "dq RMS 不高于同组全搜。下表的遗漏只统计已选集合外有更低首选代价的拍数。"
        "旧全搜和旧局部每拍调用七次，调用次数不代表实测耗时。</p>",
    ]
    for holdout in (False, True):
        rows = []
        for label in ("skip", "tie"):
            for policy in ("full", "p2", "p5", "p10", "p30", "event", "direction"):
                old = not holdout and policy in ("full", "p30")
                if old:
                    key = "archive_" + label + ("_full" if policy == "full" else "_local")
                else:
                    key = ("test_" if holdout else "base_") + label + "_" + policy
                v = m[key]
                ref = m[("test_" if holdout else "archive_") + label + "_full"]
                name = {"event": "误差触发", "direction": "方向触发", "full": "全搜"}.get(
                    policy, policy
                )
                if old:
                    name += "＊"
                miss = 0 if policy == "full" else v["excluded_better_first"]
                gates = [
                    v["peak_d_a"] <= 2 * params["threshold_d_a"],
                    v["derivative_calls"] < 540,
                    v["dq_rms_a"] <= ref["dq_rms_a"] + 1e-12,
                ]
                rows.append(
                    [
                        ("跳过" if label == "skip" else "纳入") + " · " + name,
                        f"{v['dq_rms_a']:.4f}",
                        f"{v['q_rms_a']:.4f}",
                        f"{v['peak_d_a']:.4f}",
                        v["derivative_calls"],
                        miss,
                        " / ".join("✓" if x else "×" for x in gates),
                    ]
                )
        out.append(
            "<h3>"
            + ("留出 · 换向时刻改变，实际 L 增加 10%" if holdout else "基准 · ＊为已交付原始诊断")
            + "</h3>"
        )
        out.append(
            table(
                [
                    "等 q · 策略",
                    "dq RMS / A",
                    "q RMS / A",
                    "峰值 |d| / A",
                    "斜率",
                    "遗漏",
                    "峰 / 次 / RMS",
                ],
                rows,
            )
        )
    return (
        "".join(out)
        + """<p>仅允许相邻三选和全部六选时，严格沿用原等 q 全搜首选序列
    至少需 531 次斜率。方向触发达到这个下界。跳过等 q 时最低 534 次，方向触发用了 540 次。
    留出集中两支方向触发均用 534 次。近似同 q 时仍可能牺牲 d 轴，逐拍审计见 CSV。</p>"""
    )


def detail(name, m):
    if name == "Fang":
        return (
            f"增益下界 {m['lower']:.6f}，−3 dB 阈值上界 {m['threshold']:.6f}。"
            f"与原生差分响应最大差 {m['max_impulse_error']:.2e}。"
        )
    if name == "Yuan":
        return table(
            ["ωe 与工况", "冻结拍", "存储最小差 / V", "事件拍", "事件最小差 / V"],
            [
                [
                    k,
                    v["k"],
                    f"{v['stored_min_v']:.4f}",
                    (v["first_clipped_triplet"] or {}).get("k", "—"),
                    f"{v['first_clipped_triplet']['stored_min_v']:.4f}"
                    if v["first_clipped_triplet"]
                    else "—",
                ]
                for k, v in m.items()
            ],
        )
    if name == "Wang":
        return table(
            ["工况", "平衡母线 / V", "峰值门槛 / V", "接受拍数", "结论"],
            [
                [
                    k,
                    f"{v['equilibrium_bus_v']:.3f}",
                    f"{v['critical_bus_v']:.3f}",
                    v["accepted_ticks"],
                    v["status"],
                ]
                for k, v in m.items()
            ],
        )
    if name == "Lan":
        return (
            f"24 种读窗中 {m['hits']} 种进入舍入区间。最小绝对差 "
            f"{m['best_abs_delta_uh']:.3f} µH。延迟一拍没有改变八组峰值差。"
        )
    if name == "Huo":
        return (
            f"原装载对的最大端点偏差 {1000 * m['max_abs_delta_a'][0]:.4f} mA。"
            f"离线已知边沿及电感的逆解最大残差 {m['max_abs_delta_a'][1]:.2e} A。"
        )
    return "<p>表中最大电流为仿真失效记录，未设置硬件过流保护。禁止用于真机。</p>" + table(
        ["延迟工况", "R2 即时 / A", "k+1 RMS / A", "k+2 RMS / A", "限幅拍", "峰值 / A"],
        [
            [
                k,
                f"{v['r2_immediate_a']:.3f}",
                f"{v['rms_next_a']:.3f}",
                f"{v['rms_two_tick_a']:.3f}",
                v["clips"],
                f"{v['peak_a']:.2f}",
            ]
            for k, v in m.items()
        ],
    )


def projection(index, records):
    result = {}
    for item in index:
        name = item["name"]
        r = records[name]
        source = "benchmarks/ab3_" + (name.lower() if name in ("Hu", "Dong") else "gates") + ".py"
        settings = r.get("parameters", {})
        params = [
            _param(label, settings[key], unit)
            for label, key, unit in (
                ("Vdc", "bus_v", "V"),
                ("R", "R_ohm", "ohm"),
                ("L", "L_h", "H"),
            )
            if key in settings
        ]
        node = _node(name, None, name, source, r["method"], params, [])
        signals = []
        for file, cols, epoch in {
            "Hu": [
                ("f12_m1.csv", {"id": "A", "iq": "A", "u1_d": "V", "u2_d": "V"}, "k"),
                ("f12_m1_slots.csv", {"alpha_v": "V", "beta_v": "V"}, "kn+j"),
            ],
            "Dong": [("base_tie_direction.csv", {"first_s": "s", "d_a": "A", "q_a": "A"}, "k+1")],
        }.get(name, []):
            for col, unit in cols.items():
                if col not in r["files"][file]["columns"]:
                    raise ValueError("unrecorded column")
                key = file + "." + col
                node["signals"].append(key)
                sig = _signal(key, name, col, unit, "k" if col == "first_s" else epoch)
                signals.append(sig | dict(column=col, run=file))
        result[name] = dict(
            ledger_object_sha256=item["ledger"],
            nodes=[node],
            signals=signals,
            settings=settings,
            experiment=dict(
                files=r["files"],
                metrics=r["metrics"],
                pending=r["pending"],
                closed_loop_admission=r["closed_loop_admission"],
            ),
        )
    return result


def render(root, index, records):
    items = {r["name"]: r for r in index}
    order = ("Hu", "Dong", "Fang", "Yuan", "Wang", "Lan", "Huo", "Jiang")
    body = [
        HEADER,
        *(f'<a href="#{n}">{n}</a>' for n in order),
        "</nav></header><p>所有实验固定转速或锁轴。图线来自原生记录。"
        '<a href="manifest.json">八篇清单</a> · <a href="sources.json">源码摘要</a> · '
        '<a href="views.json">模型与证据</a></p>',
    ]
    for name in order:
        r = records[name]
        item = items[name]
        m = r["metrics"]
        body.append(
            f'<section id="{name}"><h2>{name}</h2><small>'
            f'<a href="https://doi.org/{r["doi"]}">{r["doi"]}</a>　'
            f'<a href="{name}/ledger/{item["ledger"]}.json">OEAL 账本</a>'
            f"　{item['traces']} CSV</small><p>{r['method']}</p>"
            f"<aside>{r['pending']}</aside>"
        )
        if name == "Hu":
            body.append(f'<a href="{r["source"]}">接受稿页 3–9、11</a>')
            body.append(hu_page(root / name, m, r["parameters"]))
        elif name == "Dong":
            body.append(dong_page(root / name, m, r["parameters"]))
        else:
            body.append(detail(name, m))
        body.append("<details><summary>原始轨迹与 SHA256</summary>")
        for key, meta in sorted(r["files"].items()):
            body.append(
                f'<a href="{name}/{key}">{key}</a> · {meta["rows"]} 行 '
                f"<small>{meta['sha256']}</small><br>"
            )
        body.append(
            "</details><details><summary>分支指标与假设</summary><pre>"
            + html.escape(
                json.dumps(
                    dict(parameters=r.get("parameters"), metrics=m),
                    ensure_ascii=False,
                    indent=2,
                    sort_keys=True,
                )
            )
            + '</pre></details><a href="#top">返回目录</a></section>'
        )
    return "\n".join(body + ["</main></html>"])


def write(root, index, records):
    _write_json(root / "views.json", projection(index, records))
    with (root / "index.html").open("x", encoding="utf8") as f:
        f.write(render(root, index, records))


def verify(root, index, records):
    if read_json(root / "views.json") != projection(index, records):
        raise ValueError("model projection differs from ledger")
    if (Path(root) / "index.html").read_text(encoding="utf8") != render(root, index, records):
        raise ValueError("plot differs from evidence")
