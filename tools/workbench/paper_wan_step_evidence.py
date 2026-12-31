"""Private exact Wan Fig8 source and historical conditional native step aggregate."""
import json
from pathlib import Path

from benchmarks import wan_fig8_step as b
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = b.old.DOI
ROW_SHA = "8f67fbdbc13800fed8ced257ad42b33d28ca1103498036dd10ebf03a70adf977"
MANIFEST_SHA = "2a0110ac10da4d1caffc94fa946db84f6f48e9cd5c87bf88f3ce7efc436e4e7b"
RESULT_SHA = "8bfb094395733ee217ccd115148ffc2ca7d3307de0acc671ac266acff629898d"
CODE_SHA = "7b41e927dee8211174490dbbae66345165ea2865acf5d55c08948aea4a6f5c52"


def validate(r):
    require(r["doi"] == DOI and r["source_sha256"] == b.PDF_SHA
            and r["source_license"] == "CC BY 4.0" and r["image_sha256"] == b.IMAGE_SHA
            and r["runner_sha256"] == CODE_SHA and r["core_pins"] == b.PINS
            and all(r[k] is False for k in ("source_pole_pairs_known",
                "source_current_normalization_known","original_operating_point_confirmed",
                "original_paper_acceptance","independent_hardware")),
            "Wan exact source/conditional scope differs")
    require(r["source_table3"] == {key:[list(a) for a in val]
                                  for key,val in b.TABLE.items()}
            and len(r["rows"]) == 3 and r["fig7_p_ge1_voltage_lower_V"] > b.old.RADIUS,
            "Wan printed table or Fig7 scope differs")
    for row,expected in zip(r["rows"],((1500,9.),(2500,6.75),(3000,4.5)),strict=True):
        require((row["rpm"],row["torque_command_Nm"]) == expected
                and [q["guard_px"] for q in row["feasibility"]] == [3,5]
                and row["feasibility"][0]["p_ge2_excluded_by_hexagon"] is True
                and all(q["effective_p_range"][0] > 1. for q in row["feasibility"])
                and row["feasibility"][1]["p_ge2_excluded_by_hexagon"] is (row["rpm"] != 3000),
                "Wan conditional plateau feasibility differs")
        cases=row["native"]
        layout=[(a,m,False) for a in range(0,51,10) for m in b.MODES]+[(0,"M",True)]
        require([(q["angle_mech_deg"],q["mode"],q["delayed"]) for q in cases] == layout,
                "Wan native case inventory differs")
    cases=[q for row in r["rows"] for q in row["native"]]
    complete=[q for q in cases if q["status"]=="conditional_complete"]
    stopped=[q for q in cases if q["status"]=="unsupported_gain_domain_stop"]
    require(len(cases) == r["native_cases"] == 93
            and len(complete) == r["native_completed"] == 75
            and len(stopped) == 18 and sum(q["holds"] for q in cases) == r["native_holds"] == 6360
            and all(q["holds"] == 80 and q["rk4_steps"] == 640
                    and q["max_reference_error_A"] < 1e-7 for q in complete)
            and all(q["mode"]=="D_strict" and q["holds"]==20
                    and q["first_stop_tick"]==20 and q["metrics"] is None
                    and q["maximum_M"]>1 and q["out_of_domain_requests"]==1 for q in stopped),
            "Wan actual native scope differs")
    for mode in ("T","M","D"):
        for tol in ("0.05","0.1"):
            q=r["conditional_pooled_comparison"][mode][tol]
            require(all(q[k]["valid"]==0 and q[k]["total"]==18 and q[k]["range"] is None
                        for k in ("q_rise_10_90_ms","settling_ms"))
                    and q["d_min_A"]["valid"]==18,"Wan missing metric inventory differs")
    literal=[q for q in complete if q["mode"]=="D_literal_extrapolation"]
    require(len(literal)==18 and sum(q["metrics"][0]["q_rise_10_90_ms"] is not None
                                   for q in literal)==8
            and all(q["metrics"][0]["settling_ms"] is None for q in literal),
            "Wan literal extrapolation outcome differs")


def load_wan_step_projection(result_path,result_sha,pdf,row,manifest):
    require(type(row) is dict and document_hash(row)==ROW_SHA
            and type(manifest) is dict and document_hash(manifest)==MANIFEST_SHA,
            "Wan canonical frontier catalog/manifest differs")
    require(result_sha==RESULT_SHA,"reviewed Wan step aggregate required")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(len(raw)==133329 and _digest(raw)==RESULT_SHA,"Wan exact result bytes differ")
    r=json.loads(raw)
    require((json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==raw,
            "Wan canonical result differs")
    validate(r)
    p=Path(pdf).absolute()
    require(p.resolve()==p and p.is_file() and p.stat().st_size==2844856,
            "Wan exact unlinked publisher PDF required")
    require(_digest(p.read_bytes())==b.PDF_SHA,"Wan source PDF differs")
    for path,digest in (b.PINS|{"benchmarks/wan_fig8_step.py":CODE_SHA}).items():
        require(_digest(_file(b.ROOT,path).read_bytes())==digest,"Wan reviewed code differs")
    return r


def render_local_wan_step(r):
    validate(r)
    def bounds(v):
        return f"[{v[0]:.4f},{v[1]:.4f}]"

    p=[
        '<section class="local-paper-evidence" data-local-evidence="wan-fig8-step">',
        "<h4>Wan · Fig8/11与Table3：电压可达性及条件电流步响应</h4>",
        "<p>CC BY4.0正式版。前次480独立单步对证据保留，本次读取已审核聚合，"
        "不重跑、不解码源图。Table1极对数空白、dq/电流归一化未知；"
        "Table2 311V、20kHz控制(50µs)、10kHz PWM，"
        "d/q Kp 19.792/26.7035 V/A，Ki 1193.8052 V/(A·s)，Ka .050525/.037448 A/V。</p>",
        f"<p>源PDF <code>{b.PDF_SHA}</code><br>运行器 <code>{CODE_SHA}</code><br>"
        f"聚合 <code>{RESULT_SHA}</code></p>",
        "<p>Fig8末端红色实/虚线的分离孔径，3/5px护栏，不是实测同步数据、"
        "原参考值或统计置信区间。按幅值不变dq、恒电感、无损耗稳态转矩假设："
        "三个源工况各自所需有效极对数区间互不重叠，p=1均不满足命令转矩；"
        "p≥2所需电压下界如下，绝对六边形顶点半径207.333V。</p>",
        "<table><thead><tr><th>rpm/Nm</th><th>护栏px</th><th>id/iq显示区间A</th>"
        "<th>有效p区间</th><th>p≥2电压下界V</th><th>排除</th></tr></thead><tbody>",
    ]
    for row in r["rows"]:
        for q in row["feasibility"]:
            g=str(q["guard_px"])
            p.append(f"<tr><td>{row['rpm']}/{row['torque_command_Nm']:g}</td><td>{g}</td>"
                     f"<td>{bounds(row['display']['d']['guards'][g])}/"
                     f"{bounds(row['display']['q']['guards'][g])}</td>"
                     f"<td>{bounds(q['effective_p_range'])}</td>"
                     f"<td>{q['p_ge2_voltage_lower_V']:.3f}</td>"
                     f"<td>{'是' if q['p_ge2_excluded_by_hexagon'] else '未排除'}</td></tr>")
    p += [
        "</tbody></table><p>宽孔径下第三工况不排除p≥2，但前两工况仍排除；"
        "Fig7文字近似末态3600rpm/(-6.5,15)A另加条件±.5A护栏，"
        "p≥1电压下界246.608V。不是作者硬件不可达或作者错误结论。</p>",
        "<p>以下p=1固定电气速度、条件dq电流环而非转矩/机械/速度环："
        "Fig8末端显示中心当作参考，1ms阶跃，零电流初值，"
        "Eq11启发的前馈与同发出周期Ka回算（作者具体实现未知），"
        "三个工况各六初始机械角。T径向投影非完整T双模，"
        "M最短距离，D_capped限制拟合输入M至1（工程假设而非作者公式），"
        "D_strict仅在域外M&gt;1请求时停止，非电流限幅或硬件保护；"
        "D_literal为源外外推诊断。全部施加电压满足六边形，"
        "未加电流限幅、额定电流或硬件保护模型。</p>",
        "<p>93个条件运行，75完整，18严格域停止（20个预热保持后首阶跃，"
        "均未施加域外偏移）；6360保持／50880原生RK4子步，"
        "历史聚合已审核，未加载原生逐拍记录或独立账本。"
        "完整运行的独立解析保持参考最大差4.2633e−13 A。</p>",
        "<table><thead><tr><th>模式</th><th>源q上升ms/恢复ms</th>"
        "<th>条件10–90%/恢复有效数</th><th>源d最小A</th>"
        "<th>条件d最小范围A</th></tr></thead><tbody>",
    ]
    for mode in ("T","M","D"):
        q=r["conditional_pooled_comparison"][mode]["0.05"]
        p.append(f"<tr><td>{mode}</td>"
                 f"<td>{bounds(q['q_rise_10_90_ms']['source_reported_range'])}/"
                 f"{bounds(q['settling_ms']['source_reported_range'])}</td>"
                 f"<td>{q['q_rise_10_90_ms']['valid']}/18 与 "
                 f"{q['settling_ms']['valid']}/18</td>"
                 f"<td>{bounds(q['d_min_A']['source_reported_range'])}</td>"
                 f"<td>{bounds(q['d_min_A']['range'])}</td></tr>")
    p += [
        "</tbody></table><p>两种条件绝对容差.05/.1A均相同失败："
        "1–4ms有限窗口54/54主分支未到q目标90%且未稳定，"
        "无效指标不填0。源Table3报告的有限范围未复现。"
        "D_literal仅8/18达90%，0/18稳定，d最低−53.464A、dq模最高54.294A，"
        "无电流限制条件下的源外外推反例，非作者算法或实际过流/硬件行为。"
        "3个M前一发出保持角时序对照另列。</p>",
        "<table><thead><tr><th>rpm/机械角</th><th>模式</th><th>最大M</th>"
        "<th>状态/保持次数</th><th>q上升ms/恢复ms(.05A)</th><th>id最小A</th>"
        "<th>dq模峰A</th></tr></thead><tbody>",
    ]
    def fmt(v):
        return "未达到" if v is None else f"{v:.4f}"
    for row in r["rows"]:
        for c in row["native"]:
            q=c["metrics"][0] if c["metrics"] else None
            mode=c["mode"]+(" / 前发出" if c["delayed"] else "")
            p.append(f"<tr><td>{row['rpm']}/{c['angle_mech_deg']}°</td><td>{mode}</td>"
                     f"<td>{c['maximum_M']:.4f}</td><td>{c['status']}/{c['holds']}</td>"
                     f"<td>{fmt(q['q_rise_10_90_ms'] if q else None)}/"
                     f"{fmt(q['settling_ms'] if q else None)}</td>"
                     f"<td>{fmt(q['d_min_A'] if q else None)}</td>"
                     f"<td>{fmt(q['maximum_dq_A'] if q else None)}</td></tr>")
    p += [
        "</tbody></table><p>作者实际极对数、归一化、PI/时序、速度/负载及"
        "原始记录未知；完整论文数值、独立硬件验收未知。"
        "不更改历史或其他论文门槛，不公开原始源图或逐拍轨迹。</p></section>",
    ]
    return "".join(p)
