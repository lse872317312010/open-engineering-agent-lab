"""Write a standalone interactive engineering report using Plotly's offline renderer."""

import math
from html import escape
from pathlib import Path

import plotly.graph_objects as go
from plotly.io import to_html
from plotly.subplots import make_subplots

COLORS = ("#08796e", "#66409e", "#b95b36", "#246996")


def save_report(path, title, description, fig):
    chart = to_html(fig, full_html=False, include_plotlyjs=True,
                    config={"displaylogo": False, "responsive": True, "scrollZoom": True},
                    div_id="engineering-plot")
    page = f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)}</title>
<style>body{{margin:0 auto;padding:1.2rem;max-width:1150px;color:#28233a;background:#f8f7fb;
font:16px/1.65 system-ui,sans-serif}}header{{padding:1rem 1.3rem;border-radius:12px;background:
#2c214f;color:white}}h1{{font-size:1.65rem;margin:0}}p{{margin:.45rem 0}}
main{{background:white;border-radius:12px;margin-top:1rem;padding:.3rem}}</style>
<header><h1>{escape(title)}</h1><p>{escape(description)}</p></header><main>{chart}</main></html>'''
    pending = Path(path).with_suffix(".tmp")
    pending.write_text(page, encoding="utf-8")
    pending.replace(path)


def drive_html(result, path):
    q, s, t = result["request"], result["score"], result["traces"]
    titles = ("q 轴指令与拍末电流 (A)", "开关实际端电压 (V)", "原生场三相磁链 (mWb)",
              "电磁转矩、PWM 周期均值与目标 (mN·m)", "相对加载转速变化 (mrad/s)",
              "三相绕组温升 (µK)")
    fig = make_subplots(rows=len(titles), cols=1, shared_xaxes=True, subplot_titles=titles,
                        vertical_spacing=.042)

    def line(row, xs, ys, label, color, *, step=False):
        fig.add_trace(go.Scatter(x=[v * 1000 for v in xs], y=ys, name=label,
                                 mode="lines", line={"color": COLORS[color],
                                 "shape": "hv" if step else "linear"}, legendgroup=f"row-{row}"),
                      row=row, col=1)

    def held(row, starts, values, label, color):
        line(row, [*starts, result["run"]["duration_s"]], [*values, values[-1]], label, color,
             step=True)

    ends = t["field_end_s"]
    line(1, t["control_end_s"], t["iq_reference_a"], "本拍参考", 1)
    line(1, t["control_end_s"], t["iq_a"], "拍末实际", 0)
    for i, k in enumerate(("v_alpha_v", "v_beta_v")):
        held(2, t["start_s"], t[k], ("vα", "vβ")[i], i)
    for i, phase in enumerate("abc"):
        line(3, ends, [v * 1000 for v in t[f"flux_{phase}_wb"]], f"磁链 {phase.upper()}", i)
    line(4, ends, [v * 1000 for v in t["torque_nm"]], "瞬时转矩", 0)
    line(4, t["control_end_s"], [v * 1000 for v in t["mean_torque_nm"]], "每拍均值", 1)
    cfg = result["input"]
    reverse = cfg["iq_schedule"][-1][0] * cfg["sample_period_s"]
    line(4, [reverse, ends[-1]], [q["target_mnm"]] * 2, "反向目标", 2)
    load = cfg["load_schedule"][-1][0] * cfg["sample_period_s"]
    origin = next(i for i, end in enumerate(ends) if abs(end - load) < 1e-14)
    line(5, ends, [(v - t["speed_rad_s"][origin]) * 1000 for v in t["speed_rad_s"]], "Δω", 0)
    for i, phase in enumerate("abc"):
        line(6, t["thermal_end_s"],
             [(v - cfg["initial_stator_temp_c"]) * 1e6 for v in t[f"temp_{phase}_c"]],
             f"温升 {phase.upper()}", i)
    fig.add_vline(x=load * 1000, line_color="#a58869", line_dash="dot")
    fig.update_xaxes(title_text="时间 (ms)", row=6, col=1)
    fig.update_layout(height=1360, template="plotly_white", hovermode="x unified",
                      legend={"orientation": "h", "y": -.055}, margin={"l": 62, "r": 18, "t": 46})
    status = "通过" if s["passed"] else "未达"
    save_report(path, "SPMSM_001 电驱闭环结果", (
        f"工程验收{status}。负载 {q['load_mnm']:g} mN·m，带宽 {q['bandwidth_rad_s']:g} rad/s，"
        f"末段连续跟踪 {s['negative_tracking_samples']} 拍。Δω = "
        f"{s['speed_change_after_load_rad_s'] * 1000:+.5f} mrad/s，末周期平均转矩 "
        f"{s['last_period_mean_torque_nm'] * 1000:.4f} mN·m。图中竖线为加载时刻。"), fig)


def field_html(result, path):
    size = result["size"]
    axis = [result["origin_mm"] + i * result["spacing_mm"] for i in range(size)]
    bx, by = result["bx_t"], result["by_t"]
    b = [None if x is None else math.hypot(x, y) for x, y in zip(bx, by, strict=True)]
    layers = (("|B|", b), ("Bx", bx), ("By", by))
    fig = go.Figure()
    for i, (name, values) in enumerate(layers):
        z = [values[offset:offset + size] for offset in range(0, size**2, size)]
        hover = f"x %{{x}} mm · y %{{y}} mm<br>{name} %{{z}} T<extra></extra>"
        fig.add_trace(go.Heatmap(x=axis, y=axis, z=z, visible=i == 0, colorscale="Viridis",
                                 colorbar={"title": "T"}, hoverongaps=False,
                                 hovertemplate=hover))
    buttons = [{"label": label, "method": "update",
                "args": [{"visible": [j == i for j in range(3)]}]}
               for i, (label, _) in enumerate(layers)]
    fig.update_layout(height=610, template="plotly_white", margin={"l": 48, "r": 30, "t": 70},
                      updatemenus=[{"buttons": buttons, "direction": "right", "type": "buttons",
                                    "x": 0, "xanchor": "left", "y": 1.13}])
    fig.update_xaxes(title_text="X (mm)", constrain="domain")
    fig.update_yaxes(title_text="Y (mm)", scaleanchor="x", scaleratio=1)
    p = result["point"]
    save_report(path, "SPMSM_001 电磁场结果", (
        f"相对机械角 {p['relative_mechanical_deg']:g}°，三相电流 {p['current_abc_a']} A，"
        f"电磁转矩 {1000 * p['torque_nm']:.4f} mN·m。{p['elements']} 个单元，"
        f"{result['valid']} 个有效探针。选择磁密分量，悬停或触摸读取数值。"), fig)
