"""Offline pages for inspection of the recorded native streams. No model execution in JS."""

import csv
import json
from html import escape
from pathlib import Path

from experiments.track_f.followup.audit import TIMING
from experiments.track_f.report import _chart

HERE = Path(__file__).resolve().parent
TITLES = {
    "wrobel": ("Wróbel", "双层观测器与预测约束", "图读转矩驱动原生柔性轴，三个观测器同步估计。"),
    "yan": ("Yan", "磁饱和 MTPA 与电流环", "在各目标电流处冻结磁参数，运行原生 FOC。"),
    "thermal": ("Kirchgässner", "热神经网络的时序对齐", "分离热网络的初始化、输入行和输出时刻。"),
    "sheng": ("Sheng", "OLTEM 热流与状态输入", "驱动损耗进入八个热窗口，检查式 (4) 和状态描述量。"),
}
# Coordinate, group, columns. Companion signals always share units and time.
PLOTS = {
    "wrobel": [
        ("轴扭矩与上限", "time_s", ["ms_pu", "single_ms_pu", "shaft_limit_pu"]),
        ("负载估计与延迟", "time_s", ["ml_pu", "single_ml_pu", "stale_ml_pu"]),
        ("三路初值", "time_s", ["low_ml_pu", "single_ml_pu", "high_ml_pu"]),
        ("转速", "time_s", ["w1_pu", "w2_pu"]),
        ("驱动转矩", "time_s", ["drive_center_pu", "me_pu"]),
    ],
    "yan": [
        ("d 轴电流", "time_s", ["id_a", "id_reference_a"]),
        ("q 轴电流", "time_s", ["iq_a", "iq_reference_a"]),
        ("电压指令", "time_s", ["vd_v", "vq_v"]),
        ("限压标志", "time_s", ["voltage_limited"]),
        ("冻结参数转矩", "time_s", ["torque_nm"]),
        ("时点与坐标系对照", "time_s", ["wrong_tick_error_a", "wrong_frame_error_a"]),
    ],
    "thermal": [
        ("结温的三种起点", "next_time_s",
         ["measured_post_junction_c", "matlab_post_junction_c", "blind_post_junction_c"]),
        ("更新前后对齐", "next_time_s", ["torch_next_pre_core_c", "measured_post_core_c"]),
        ("本拍读出", "time_s", ["torch_pre_winding_c", "native_winding_c"]),
        ("初始化影响", "next_time_s", ["seed_effect_k", "blind_effect_k"]),
        ("实测边界的合成替代", "time_s", ["native_case_c", "native_sink_c"]),
    ],
    "sheng": [
        ("铜耗和器件损耗", "next_time_s", ["copper_w", "device_w"]),
        ("结温与断开支路", "next_time_s", ["native_junction_c", "eq4_junction_c",
                                       "cut_junction_c"]),
        ("板温与断开支路", "next_time_s", ["native_board_c", "eq4_board_c", "cut_board_c"]),
        ("热窗口能量", "next_time_s", ["copper_j", "device_j"]),
        ("更新与保持偏差", "next_time_s", ["hold_gap_k", "rollout_gap_k"]),
    ],
}


def _story(result):
    r = result["implementation"]
    key, m = result["key"], r["metrics"]
    if key == "wrobel":
        c = r["native"]["cases"]
        return [
            ["三次轴扭矩越限拍数", " / ".join(str(x["actual_shaft_outside_ticks"]) for x in c)],
            ["观测器复算最大偏差", f"{result['csv_recheck']['observer_max_pu']:.2e} pu"],
            ["约束窗口交集", f"{result['csv_recheck']['constraint_intersections']:,}"],
        ], [
            "用图 4 理想曲线的转矩中点驱动，按各测试上限截取。轴扭矩限值双向对称。"
            "越限统计只属于图读输入重放。曲线分辨率不足以判断原仿真是否越限。",
            "每 500 µs 记录旧状态，负载在第 1000 拍记录前改变。当前指令和迟一拍指令分别送入观测器。"
            "预测约束同时导出包含与排除终端状态的结果。未恢复显式 MPC 和权重规则。",
            "另一个测试假设模型匹配、常数固定、无噪声、同步 Euler 和非负归一权重。"
            "在这组条件下，表 2 的三个转矩误差不能同时成立。采用其他时序或噪声模型仍需实证。"
        ]
    if key == "yan":
        return [
            ["电流控制周期", f"{m['native_intervals']:,}"],
            ["辨识电感限压拍数", f"{m['native_rated_identified_s3_saturated_ticks']} / 200"],
            ["标称电感限压拍数", f"{m['native_rated_nominal_s3_saturated_ticks']} / 200"],
        ], [
            "1 号机方案 3 在 800 rpm 时，工况 1 使用辨识电感，工况 4 使用标称电感。"
            "两者各用自己的参考电流和冻结磁参数。工况 7 将转速降至 600 rpm。",
            "每个工况 20 ms，100 µs 一拍，末行复用最后一条指令。误差列对应截至当前时刻的区间。"
            "1 号机从参考电流启动，2 号机从近似堵转零电流启动。",
            "保持 OEAL 的合成控制器与大惯量夹具，每个工况使用固定局部电机。"
            "未识别动态微分电感、样机 PI 和硬件损耗。静态增益边界还依赖固定方案的参数假设。"
        ]
    if key == "thermal":
        return [
            ["对齐后最大差", f"{m['max_epoch_alignment_error_k']:.3g} K"],
            ["移位初值最大影响", f"{m['max_matlab_seed_effect_k']:.3f} K"],
            ["盲启动最大影响", f"{m['max_blind_seed_effect_k']:.3f} K"],
        ], [
            "PyTorch 从原始第 1 行初始化，先读出再更新。MATLAB 辅助函数把目标移到第 2 行，"
            "以该行初始化并输出更新后结果。严格模式让第 k 行输入预测第 k+1 行。",
            "严格模式只用训练组拟合缩放。盲启动只取消目标温度初始化，继续读取相同外部热边界。"
            "温度变化来自 OEAL 合成网络，作者演示的缩放方法和论文缩放分别核对。",
            "六个节点保持原生物理含义。没有训练权重和完整测量记录。统计量衡量时序影响，"
            "不能当作论文的预测温差。"
        ]
    return [
        ["原生控制记录", f"{m['native_control_samples']} 行"],
        ["铜耗积分", f"{m['native_copper_j']:.6f} J"],
        ["器件损耗积分", f"{m['native_device_j']:.6f} J"],
    ], [
        "从 50 µs 采样的瞬时功率做梯形积分。每 50 个控制区间形成一个 2.5 ms 热窗口。"
        "图上窗口平均功率标在右端，温度也是右端读数。连线仅辅助阅读。",
        "断开结点与电路板之间的双向导热支路，独立检查结温上升、板温下降。"
        "单向损耗驱动保留原生热参数，不使用 OLTEM 的训练权重。",
        "图 12 的八个指标和表 3 不一致。三个可见分段的候选顺序为 60、62、74，"
        "仅凭图形无法确认测试集。网络的输入维度和完整权重仍未确定。"
    ]


def _options(key, out, result):
    if key == "wrobel":
        return "test", [
            f"测试 {x['test']}　轴扭矩越限 {x['actual_shaft_outside_ticks']} 拍"
            for x in result["implementation"]["native"]["cases"]
        ]
    if key == "yan":
        with (out/"native_cases.csv").open(newline="", encoding="utf-8") as f:
            options = []
            for r in csv.DictReader(f):
                rpm = round(float(r["initial_speed_rad_s"])*30/3.141592653589793)
                options.append(f"#{r['case_id']} · M{r['motor']} · 方案 {r['scheme']} · "
                               f"{float(r['ld_h'])*1000:g} mH · {rpm} rpm")
        return "case_id", options
    return "", ["单次热实验"]


def _cards(stats):
    return "".join(f"<div><small>{escape(k)}</small><b>{escape(v)}</b></div>" for k, v in stats)


def detail(out, result, view, raw):
    key = result["key"]
    stats, notes = _story(result)
    group, options = _options(key, out, result)
    units = dict(zip(raw["columns"], raw["units"], strict=True))
    for _, clock, cols in PLOTS[key]:
        if clock not in units or len({units[c] for c in cols}) != 1:
            raise ValueError("plot units or clock")
    name = raw["origin"]
    payload = {
        "plots": PLOTS[key], "group": group, "cases": options, "file": name,
        "csv": (out/name).read_bytes().decode(), "units": units,
        "info": result, "view": view, "timing": TIMING[key],
    }
    source = (HERE/"page.html").read_text()
    text = json.dumps(payload, sort_keys=True, allow_nan=False, ensure_ascii=False,
                      separators=(",", ":")).replace("<", "\\u003c")
    author, title, summary = TITLES[key]
    links = "".join(f'<a download href="{f}">{f}</a>' for f in sorted(result["files"]))
    additional = result["existing_synthetic"]
    related = ""
    if additional:
        related = ('<a href="../existing/index.html">原有合成基准</a>'
                   f'<a href="../existing/{additional["csv"]}">对应复算 CSV</a>'
                   f'<a href="../existing/{additional["ledger"]}">合成基准账本</a>')
    slots = {
        "STYLE": (HERE/"style.css").read_text(),
        "TITLE": title, "AUTHOR": author, "SUMMARY": summary,
        "NOTES": "".join(f"<p>{escape(v)}</p>" for v in notes),
        "STATS": _cards(stats), "DOI": result["doi"], "ROWS": f"{len(raw['samples']):,}",
        "PIN": result["base_commit"][:10], "LEDGER": result["ledger_object_sha256"],
        "DIGEST": result["native_trace_sha256"], "LINKS": links,
        "P6": _chart().replace("Math.abs(y)<2?2:1", "ymax-ymin<.01?5:ymax-ymin<1?3:1"),
        "DATA": text, "RELATED": related,
    }
    for token, replacement in slots.items():
        source = source.replace("<!-- "+token+" -->", replacement)
    return source


def index(items):
    style = (HERE/"style.css").read_text()
    cards = []
    related = ('<a href="existing/index.html">原有合成基准与独立复算</a>'
               if items[0]["existing_synthetic"] else "")
    for r in items:
        key = r["key"]
        author, title, summary = TITLES[key]
        stats, _ = _story(r)
        status = "组件检查通过" if r["component_checks_passed"] else "组件检查失败"
        cards.append(f"""
        <a class="lab" href="{key}/index.html"><small>{author} · {r['doi']}</small>
        <h2>{title} ↗</h2><p>{summary}</p><div class="stats">{_cards(stats)}</div>
        <footer>{r['native_sample_count']:,} 行原生记录 · {status}</footer></a>""")
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>OEAL · 四篇原生实验</title><style>{style}</style><main>
    <div class="bar"><span>OEAL / TRACK F</span><code>{_base_text(items)}</code></div>
    <h1>四篇论文的原生仿真实验</h1>
    <p class="intro">选择一篇查看时序曲线、反例和复算证据。所有结果都限于标明的输入与假设。
    论文级精度和闭环性能均未验收。</p>
    <section class="grid">{''.join(cards)}</section>
    <footer class="links"><a href="baseline/index.html">第一组组件实验</a>
    {related}
    <a href="index.json">DOI 索引</a><a href="manifest.json">文件校验清单</a>
    <a href="provenance.json">版本与 Lean 记录</a></footer>
    </main></html>"""


def _base_text(items):
    return items[0]["base_commit"][:12]
