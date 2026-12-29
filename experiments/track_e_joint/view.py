"""Internal child process of study.py, using the original E three-layer projection modules."""
import csv
import hashlib
import html
import io
import sys
from pathlib import Path

import numpy as np
from catalog import MAIN
from projection import graph_for, pack
from report import single
from source_view import ATOMS, JOINT, PI, C, F, M, P, source

from benchmarks.track_e import evidence
from oeal.model_view import _node, _param, _signal
from oeal.paper_source import read_json
from oeal.studies import stream

from . import drive as d
from .drive import require
from .metrics import LABELS
from .study import GAPS, PIN, PRINCIPAL, read_csv, sha

DR = "experiments/track_e_joint/drive.py:"
CTRL = DR+"control"
RUN = DR+"run"
TITLES = dict(zhang="Zhang · IPF", liu="Liu · 连续扭转位置控制",
              wang="Wang · 条件 ADRC", kahsay="Kahsay · 轴转矩观测")
NOTE = {
    "zhang": "以稳态负载和轴相对速度分别评价 IP、IPF 与同台 PI。式 13–16、28–36 以折算惯量设计。",
    "liu": "比较电机位置控制和输出侧振荡。式 5、8、11–12 使用速度轨迹的解析积分及导数。",
    "wang": "式 29 合并混用下标，测总扰动。式 35 原符号、反号、重复计入 f、式 28 和图 6 分开。",
    "kahsay": "同一 f7 速度 PI 有无轴转矩反馈。观测器取关联论文的条件增益，图 4 接线单列。",
}
BADGES = {"tail_in_band": ("ok", "尾窗在带内"), "tail_after_clipping": ("warn", "限幅后回带"),
          "steady_voltage_shortfall": ("bad", "电压余量不足"),
          "steady_current_shortfall": ("bad", "转矩余量不足"),
          "speed_tail": ("bad", "速度尾窗超界"), "position_tail": ("bad", "位置尾窗超界"),
          "observer_guard": ("bad", "观测器保护截断")}
EQUATION = {
    "pi": "T = 0.219292 e + I，I′ = 1.2184 e，e = ω* − y。",
    "position_pi": "T = 0.219292 e + I，I′ = 1.2184 e，e = ω* − y + 20(θ* − θ)。",
    "ip": "T = I − Kp y，I′ = Ki (ω* − y)。",
    "ipf": "T = F，F⁺ = u + (F − u) exp(−H/Td)，u = I − Kp y，I′ = Ki (ω* − y)。",
    "wpi": "T = Jm·20(ω* − y) + I，I′ = Jm·100(ω* − y)。",
    "w29": "T/Jm = PI − a* + z₃，f̂ₙ = z₃ − f。式 29 不另加扰动输入。",
    "w29_alt": "比较分支 T/Jm = PI + a* − z₃，补偿符号反转。",
    "w29_split": "T/Jm = PI − a* + z₃ + f。式 29 已估总扰动，再加 f 作敏感性对照。",
    "w28": "T/Jm = PI − a* + z₃ + f。式 28 的额外 fₙ 以 z₃ 代替。",
    "wfig6": "T/Jm = PI − a* + z₃ + f。图 6 假设反向创新及额外振动输入。",
}


def laws(law):
    if law in ("drawn", "dob"):
        return ("T = 0.219292 e + I − k₁ m̂ − k₄ d̂，I′ = 1.2184 e。",
                "图 4 条件接线，Te 以 1/s 加入 m̂′。" if law == "drawn"
                else "T₁ h′ = Te − m̂ + q₁v，m̂′ = d̂ + q₂v，d̂′ = q₃v，v = y/100 − h。")
    if law in (*d.liu.OBS, "reference_iq"):
        port = "T*" if law == "reference_iq" else "Te"
        gains = "(0, 0)" if law == "standard" else "(30, 50)"
        return ("T = Jm[25∛(160000 e) + 300 sgn(v)√|v| + a*"
                + (" " if law == "cta" else " − ρ̂") + "] + I，I′ = Jm[920 sgn(e) + 440 sgn(v)]。",
                f"h′ = {port}/Jm + ρ̂ + 100 sgn(d)√|d| + a₂d，ρ̂′ = 300 sgn(d) + a₄d，"
                f"d = y − h，(a₂, a₄) = {gains}。")
    feed = "z₃" if law == "w28" else "f" if law == "wfig6" else "0"
    sign = "θ − z₁" if law == "wfig6" else "z₁ − θ"
    return (EQUATION[law], f"p = {sign}，ż₁ = z₂ − 180p，ż₂ = z₃ + {feed} + T限/Jm"
            " − 10800p，ż₃ = −216000p。f = 0.1 Δ²e/H² + 2 Δe/H 为合成映射。")


def aligned(folder, key, row):
    # Deliberately chart only the actual dispatch instants. All raw ticks remain in the bundle.
    def get(which):
        info = row[which]
        path = folder/(which+".csv")
        require(sha(path) == info["csv_sha256"], "trace changed")
        return read_csv(path, info["columns"])

    i, o = get("inner"), get("outer")
    captured, read = i[::d.STRIDE], i[d.READ::d.STRIDE]
    require(np.array_equal(read[:, 0], o[:, 0]), "unaligned view")
    names = {"motor_rad_s": "motor_speed_rad_s", "motor_rad": "angle_rad"}
    cols = row["outer"]["columns"]+[names.get(c, c) for c in d.INNER[1:]]+[
        "load_speed_rad_s", "true_twist_rad", "relative_rad_s", "captured_motor_rad",
        "captured_output_rad", "captured_iq_a"]
    body = np.column_stack((o, read[:, 1:], read[:, 6]*d.N, read[:, 3]-d.N*read[:, 5],
                            read[:, 4]-d.N*read[:, 6], captured[:, [3, 5, 2]]))
    tr = stream(cols, body, "solver_samples")
    buf = io.StringIO(newline="")
    csv.writer(buf, lineterminator="\n").writerows([cols, *tr.pop("samples")])
    raw = buf.getvalue().encode()
    return tr | dict(csv=key+"_aligned.csv", data=pack(raw), rows=len(o), period_s=d.H,
                     csv_sha256=hashlib.sha256(raw).hexdigest())


def graph(key, row, tr):
    law = row["law"]
    c = d.CASES[row["case"]]
    eq, obs = laws(law)
    columns = tr["columns"]
    nodes, signals, edges = [], [], []
    clock, outer, inner, plant = "调度与传感", "外环及估计", "电流环与保持", "电机及关节"
    ctl = [CTRL]
    if law in d.IP:
        ctl += ["benchmarks/track_e/zhang.py:design"]
    if "z3_rad_s2" in columns:
        ctl += ["benchmarks/track_e/wang.py:printed_adrc"]
    if "rho_hat_rad_s2" in columns or law == "cta":
        ctl += ["benchmarks/track_e/liu.py:control"]
    if "shaft_hat_nm" in columns:
        ctl += ["benchmarks/track_e/kahsay.py:observer",
                "benchmarks/track_e/swarm/kahsay/closed/kahsay_loop.py:advance_observer"]

    def add(name, parent, group, label, formula, code, fields, params=()):
        ids = [key+"."+s for s in fields.split() if s in columns]
        if ids:
            node = _node(name, parent, label, code[0], formula, list(params), ids)
            nodes.append(node | dict(group=group, cn=label, code=code, drive=group == inner))
            for sid in ids:
                col = sid.split(".")[1]
                epoch = ("1 ms 帧首采集或给定"
                         if col.startswith(("captured_", "ref_")) or name == "sense"
                         else "本帧采样的差分映射" if col == "f_rad_s2"
                         else "本拍更新前的记忆"
                         if col.startswith("integral") or name == "observer" or col == "filtered_nm"
                         else "当前 50 µs 拍使用上一拍电压" if name == "hold"
                         else "本拍限幅和指令" if name in ("limit", "pi", "law", "memory")
                         else "外环发令时刻的内环更新前状态")
                signals.append(_signal(sid, name, col, tr["units"][columns.index(col)], epoch)
                               | dict(column=col, run=key))

    add("clock", None, clock, "指令与外负载", "20–170 ms 半余弦加速，500–800 ms 阻性负载。",
        [DR+"reference", RUN], "time_s ref_rad ref_rad_s ref_rad_s2 load_nm",
        [_param("Tload,out", c.load*d.N, "N·m"), _param("H", d.H, "s")])
    add("sense", "clock", clock, "双编码器与采样", "e = θm − 81θo，速度取未卷绕角度后向差分。",
        [DR+"capture"], "capture_s motor_code_rad output_code_rad measured_rad_s twist_rad "
        "twist_rad_s twist_rad_s2 measured_nm", [_param("pitch", d.wang.PITCH, "rad")])
    if law in (*d.liu.OBS, "reference_iq"):
        eq += " e = θ* − θ，v = ω* − y。"
    if "z3_rad_s2" in columns:
        eq += " PI = 20(ω* − z₂) + I/Jm，I′ = 100 Jm(ω* − z₂)。"
    add("law", None, outer, law, eq, ctl, "request_nm accepted_nm feedback_rad_s")
    add("memory", "law", outer, "外环积分与限幅",
        "I⁺ = I + enabled·H·I′。启用冻结时，仅阻止加深转矩指令饱和的方向。", ctl,
        "integral_nm enabled filtered_nm", [_param("freeze", int(c.antiwindup), "1")])
    add("observer", "law", outer, "观测器", obs, ctl,
        "speed_hat_rad_s rho_hat_rad_s2 shaft_hat_nm rate_term_nm z1_rad z2_rad_s "
        "z3_rad_s2 f_rad_s2")
    add("limit", None, inner, "转矩与电流指令", "iq* = T*/Kt，径向限幅。", [RUN, C+"radial_limit"],
        "request_a reference_a current_limited",
        [_param("Kt", d.KT, "N·m/A"), _param("Imax", c.amps, "A")])
    add("pi", "limit", inner, "双轴 PI 与回算", "解耦前馈和 PI 相加，再限压、回算。", PI+
        [F+"decoupling_voltage"], "vd_v vq_v voltage_limited integral_d_v integral_q_v",
        [_param("Vdc", c.bus, "V"), _param("Kp", 1.6, "V/A"), _param("Ki", 600, "V/(A·s)")])
    add("hold", "limit", inner, "逆 Park 与延迟", "保持上一拍的 αβ 电压。", [RUN, P],
        "held_alpha_v held_beta_v", [_param("Ts", d.TS, "s")])
    add("pmsm", None, plant, "平均逆变器与电机", "Te = 0.315 iq，热网络更新绕组电阻。", JOINT,
        "id_a iq_a electromagnetic_nm captured_iq_a")
    add("shaft", "pmsm", plant, "两惯量与弹性轴", "Ts = Kout (θm/81 − θo)，折算输出转速 81ωo。",
        JOINT, "angle_rad motor_speed_rad_s output_rad output_rad_s shaft_nm load_speed_rad_s "
        "true_twist_rad relative_rad_s captured_motor_rad captured_output_rad",
        [_param("Jm", d.JM, "kg·m²"), _param("JL,out", d.JOINT.load_inertia_kg_m2, "kg·m²"),
         _param("Kout", d.JOINT.stiffness_nm_per_rad, "N·m/rad")])
    add("heat", "pmsm", plant, "热网络", "绕组、机壳和电路板三节点。",
        [M+"thermal_rhs", M+"losses"],
        "winding_c case_c board_c")
    targets = dict(ref_rad_s="law", load_nm="shaft", captured_motor_rad="sense",
                   captured_output_rad="sense", captured_iq_a="sense", request_nm="limit memory",
                   integral_nm="law", filtered_nm="law", reference_a="pi", id_a="pi heat",
                   iq_a="pi heat", vd_v="hold", vq_v="hold", held_alpha_v="pmsm",
                   held_beta_v="pmsm", electromagnetic_nm="shaft", winding_c="pmsm",
                   motor_speed_rad_s="pi", angle_rad="hold")
    if law in (*d.liu.OBS, "reference_iq", "position_pi"):
        targets.update(ref_rad="law", motor_code_rad="law")
    if "z3_rad_s2" in columns:
        targets.update(motor_code_rad="observer", accepted_nm="observer", z2_rad_s="law",
                       z3_rad_s2="law", ref_rad_s2="law", twist_rad_s="observer",
                       twist_rad_s2="observer")
    else:
        targets["measured_rad_s"] = "law"
    if law in (*d.liu.OBS, "reference_iq"):
        targets["ref_rad_s2"] = "law"
    if "speed_hat_rad_s" in columns:
        targets.update(measured_rad_s="law observer", shaft_hat_nm="law", rate_term_nm="law",
                       rho_hat_rad_s2="law")
        targets["request_nm" if law == "reference_iq" else "measured_nm"] = (
            "limit memory observer" if law == "reference_iq" else "observer")
    if law in ("w29_split", "w28", "wfig6"):
        targets["f_rad_s2"] = "law"
    for s in signals:
        for target in targets.get(s["label"], "").split():
            edges.append(dict(source=s["node_id"], target=target, signal=s["id"], unit=s["unit"]))
    return graph_for(dict(nodes=nodes, signals=signals, edges=edges), {key: tr}, {})


def page(root, cfg, data, doi):
    report = data["by_doi"][doi]
    paper = report["name"]
    runs, cases, refs = data["runs"], {}, set(a[2] for a in ATOMS)
    for key, pair in report["cases"].items():
        r = runs[key]
        tr = aligned(root/"traces"/key, key, r)
        g = graph(key, r, tr)
        refs.update(s for node in g["nodes"] for s in node["code"])
        settings = cfg["fixture"].copy()
        settings["selected"] = settings.pop("cases")[r["case"]]
        cases[key] = r | pair | dict(
            label=r["case"]+" / "+r["law"], badge=BADGES[r["outcome"]], graph=g,
            inputs=settings | dict(law=r["law"]), traces={key: tr},
            checks=r["checks"] | dict(witness=report["witness"], layers=report["layers"],
                                      intervention=r.get("intervention"),
                                      feasibility=r["feasibility"], failures=r["failures"]))
    code = {}
    for ref in sorted(refs):
        snippet = source(ref)
        snippet = snippet.copy()
        snippet["url"] = (snippet["url"].replace(MAIN, PIN) if snippet["url"]
                          and not ref.startswith(DR) else None)
        code[ref] = snippet
    liu = paper == "liu"
    p = dict(doi=doi, url=report["url"],
        first="nominal_"+PRINCIPAL[paper], channel="angle_rad" if liu else "load_speed_rad_s",
        reference="ref_rad" if liu else "ref_rad_s", question=NOTE[paper], source=NOTE[paper],
        title=TITLES[paper], name="共用两惯量关节",
        description="同一原生电机、减速器和内环。输出速度折算到电机侧。不同控制层不作综合排名。",
        assumptions="10 rad/s，等效负载 0.15 N·m，0.5 s 加载、0.8 s 卸载。unloaded 无负载。"
                    "limited 和 windup 仅外环冻结逻辑不同。overload 限流，low_bus 限压。",
        caveat=GAPS[paper]+" 仅合成模型。论文结果和独立真机均未验收。",
        clock="同步双编码器每 1 ms 采集，40 µs 后到达。外环在本帧第 50 µs 发令。"
              "曲线每帧取该外环拍，完整 50 µs 内环见原始 CSV。电压另延迟一拍。",
        criterion="指标取原始 50 µs 流，尾 50 ms 两侧速度带为 ±0.5 rad/s。"
                  +("位置尾窗另要求 ±0.05 rad。" if liu else "")+"截断工况仅对齐公共前缀。",
        metric_order=list(LABELS)[:4], focus=["motor_speed_rad_s", "load_speed_rad_s", "angle_rad",
            "true_twist_rad", "relative_rad_s", "request_nm", "accepted_nm", "enabled", "iq_a"])
    payload = dict(name="e_"+paper, paper=p, pin=cfg["checkout"]["actual_head"], code=code,
                   cases=cases, atoms=ATOMS, metrics=LABELS, rows=sum(
                       r["outer"]["rows"] for r in cases.values()),
                   result_sha256=sha(root/"results.json"), inputs_sha256=sha(root/"inputs.json"),
                   result_gzip=pack((root/"results.json").read_bytes()),
                   raw_sha256={k: [v[t]["csv_sha256"] for t in ("inner", "outer")]
                               for k, v in cases.items()})
    text = single(payload)
    swaps = {
        "(r.inner?": "(r.inner&&r.inner.npz?",
        'base="../evidence/"+D.name+"/"+(r.collection||"")': 'base="../"',
        ''''+esc(D.name)+'-inputs.json''': "../inputs.json",
        'btn("download","original","结果 JSON")+':
            '''btn("download","original","结果 JSON")+
        '<a class="btn" href="../traces/'+esc(key)+'/inner.csv" download>50 µs 全部内环</a>'+
        '<a class="btn" href="../traces/'+esc(key)+'/outer.csv" download>原始外环</a>'+''',
        'python benchmarks/track_e/swarm/"+D.name+"/closed/run.py --output /tmp/fresh-"+D.name':
            'python -m experiments.track_e_joint /tmp/fresh-"+D.name+" --paper '+paper+'"',
        'CSV 与原始结果 JSON 内嵌于本页。冻结输入、账本和 NPZ 链接相对于'
        '完整复算包，解压后按目录访问。':
            '内嵌发令时刻的对齐 CSV 和结果 JSON。解压完整包后可下载原始 CSV、输入与账本。',
        "TRACK E　/　闭环复算": 'TRACK E　/　<a href="../index.html">统一关节对照</a>',
        'x==null?"未恢复"': 'x==null?"无完整窗口"',
    }
    for old, new in swaps.items():
        require(text.count(old) == 1, "review E template changes "+old)
        text = text.replace(old, new)
    return text


def index(data):
    cards = []
    for doi, row in data["by_doi"].items():
        p = row["name"]
        key = "nominal_"+PRINCIPAL[p]
        a = data["runs"][key]
        b = data["runs"][row["cases"][key]["pair"]]
        lines = "".join(f'<tr><th>{LABELS[m][0]} ({LABELS[m][1]})</th>'
                        f'<td>{a["metrics"][m]:.4f}</td><td>{b["metrics"][m]:.4f}</td></tr>'
                        for m in list(LABELS)[:4])
        cards.append(f"""<article><small>{doi}</small><h2><a href="reports/{p}.html">
{p.title()} · {a["law"]} ↗</a></h2><p>{html.escape(NOTE[p])}</p>
<table><tr><th>nominal</th><th>{a["law"]}</th><th>{b["law"]}</th></tr>{lines}</table>
<p>{html.escape(GAPS[p])}</p></article>""")
    return """<!doctype html><html lang=zh-Hans><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><title>OEAL · 双惯量对照</title>
<style>body{font:16px/1.55 system-ui;background:#f3f4ef;color:#153838;margin:4vw auto;
max-width:1160px;padding:0 4vw}a{color:#006a68}main{display:grid;gap:1rem;
grid-template-columns:repeat(auto-fit,minmax(min(100%,440px),1fr))}article{padding:1.1rem;
background:white;border:1px solid #d3ded6;border-radius:10px}table{width:100%;font-size:14px;
font-variant-numeric:tabular-nums;border-collapse:collapse}td,th{padding:.4em;border-bottom:
1px solid #d3ded6;text-align:right}th:first-child{text-align:left}small{color:#566}</style>
<b>OEAL　/　TRACK E</b><h1>同一关节上的速度、位置与轴振动</h1>
<p>各行比较同一合成工况，输出量折算到电机侧。打开论文卡片可查看结构、参数、时序、波形及失败工况。
独立组件核算已执行。原生闭环保留失败，原论文对照仍阻塞，独立真机未核验。</p>
<p>基准合成工况用 48 V、15 A 和 10 rad/s，0.5–0.8 s 加载。RMS 取 1.2 s 全窗口。</p>
<p>按电机侧 0.15 N·m 和 25 °C 估算，稳态需要 0.4762 A 与 2.243 V。
0.30 A 限流及 3 V 母线分别构成转矩与电压不足。抗饱和比较以 0.75 A 为共同上限。</p>
<p>
<a href="inputs.json">输入</a> · <a href="results.json">逐 DOI 结果</a> ·
<a href="manifest.json">文件摘要</a></p><main>"""+"".join(cards)+"</main></html>"


def main(root, verify):
    cfg = read_json(root/"inputs.json")
    data = read_json(root/"results.json")
    files = {root/"reports"/(row["name"]+".html"): page(root, cfg, data, doi)
             for doi, row in data["by_doi"].items()}
    files[root/"index.html"] = index(data)
    for path, text in files.items():
        if verify:
            require(path.read_bytes() == text.encode(), "view differs "+path.name)
        else:
            with path.open("x", encoding="utf-8") as handle:
                handle.write(text)
    evidence._contents(root/"reports", {p+".html" for p in cfg["papers"]})


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2:] == ["--verify"])
