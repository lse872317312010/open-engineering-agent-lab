"""Private aggregate projection of all three Liu Test2 native histories."""
import json
from pathlib import Path

from benchmarks import liu_source_test2 as m
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require
from tools.workbench.paper_liu_source_test234_metrics_evidence import (
    RESULT_SHA as DISPLAY_SHA,
)
from tools.workbench.paper_liu_source_test234_metrics_evidence import (
    load_liu_source_test234_metrics_projection,
)

DOI = m.DOI
CODE_SHA = "e8da5afa42fc11aba9298b016d4ab42afccf29c0fa13614ebbd97d005906c974"
ROW_SHA = "d4ac8cec65caf94d9cca342d1e888ba6c7ecff99a814b7c76a3a51122e6a72fb"
MANIFEST_SHA = "68f19f9d1a841274b08c58a688c4024b019156bc61cfb9792881658294a8e0b5"
HISTORICAL_SHA = "0e4a2110c99fc39dba204742275371c17861c593130f82e779c5255399383c3f"
RESULTS = {
    "cta": ("c63ffe6a45d7a3ae8951053d00f1ce97ff13f593c96dc25b53777f862880d84c",4466),
    "standard": ("35d83f7dc91f5442a8320d971dbf7b6b9cb02b3c16fc98a5a5794dc528116eae",4647),
    "modified": ("7021702251a57df27e47335e2137ec7ea73ff3fa0063ab976f1cd3a94b8a8fd1",4638),
}
TARGETS = {"cta":[6.85,1.35],"standard":[6.44,.88],"modified":[5.71,.65]}


def checks(r, law):
    n = r["native"]
    require(r["schema"] == "oeal.liu-test2-source-native/1"
            and r["doi"] == DOI and r["source_sha256"] == m.PDF_SHA
            and r["source_license"] == "CC BY 4.0"
            and r["core_sha256"] == m.PINS and r["code_sha256"] == CODE_SHA
            and r["source_table5"] == TARGETS[law]
            and r["source_reported_pwm_hz"] == 10000
            and r["source_reported_sample_period_s"] == 5e-6
            and r["conditional_native_control_integration_tick_s"] == 5e-6
            and r["source_sufficient_a4_bound_fails"] is True
            and r["source_load_step_bounded_derivative_assumption_fails"] is True
            and all(r[k] is False for k in (
                "inferred_pwm_command_update_epoch","author_switching_model_reproduced",
                "author_current_limit_confirmed","full_acceptance","independent_hardware"))
            and n["case"] == 2 and n["controller"] == law and n["ticks"] == 2000000
            and n["start_s"] == 0 and n["stop_exclusive_s"] == 10.
            and n["load_step_s"] == 8. and n["reference"] == "sine"
            and "trace" not in n and r["full_suffix"]["ticks"] == 400000
            and r["full_suffix"]["peak_deg"] == n["post_event_peak_deg"]
            and r["full_suffix"]["settling_s"] == n["settling_s"]
            and n["above_nominal_current_ticks"] == 0 and n["voltage_limited_ticks"] == 138
            and r["independent_retained_trace"]["contiguous_pairs"] == 240
            and r["independent_retained_trace"]["retained_rows"] == 743
            and max(r["independent_retained_trace"]["residual_maxima"].values()) < 1e-5,
            "Liu Test2 reviewed source or scope differs")
    require(r["printed_rounding_peak_overlap"] is False
            and r["printed_rounding_settling_overlap"] is (law != "modified"),
            "Liu Test2 printed discrepancy differs")


def contains(value, interval):
    return interval[0] <= value <= interval[1]


def load_liu_source_test2_projection(paths, shas, pdf, prior, receipt, row, manifest, historical):
    require(type(row) is dict and document_hash(row) == ROW_SHA
            and type(manifest) is dict and document_hash(manifest) == MANIFEST_SHA
            and type(historical) is dict and document_hash(historical) == HISTORICAL_SHA,
            "Liu Test2 fixed24 canonical identity differs")
    require(set(paths) == set(RESULTS) and shas == {k:v[0] for k,v in RESULTS.items()},
            "Liu Test2 reviewed three aggregate set required")
    require(_digest(_file(m.ROOT,"benchmarks/liu_source_test2.py").read_bytes()) == CODE_SHA,
            "Liu Test2 reviewed runner differs")
    m.verify_source(pdf)
    display = load_liu_source_test234_metrics_projection(prior,receipt,pdf,DISPLAY_SHA,row)
    out = []
    for law,(digest,size) in RESULTS.items():
        p = Path(paths[law]).absolute()
        raw = _file(p.parent,p.name).read_bytes()
        require(len(raw) == size and _digest(raw) == digest,"Liu Test2 aggregate differs")
        r = json.loads(raw)
        require(m.encode(r) == raw,"Liu Test2 canonical bytes differ")
        checks(r,law)
        q = next(x for x in display["rows"] if x["test"] == 2 and x["controller"] == law)
        require([q["source_peak_deg"],q["source_settle_s"]] == TARGETS[law],
                "Liu Test2 prior source display targets differ")
        comparisons = [
            dict(guard_pt=g["guard_pt"],peak_interval=g["visible_peak_deg"],
                 settling_interval=g["full_last_excursion_s"],
                 peak_overlap=contains(r["full_suffix"]["peak_deg"],g["visible_peak_deg"]),
                 settling_overlap=contains(r["full_suffix"]["settling_s"],
                                            g["full_last_excursion_s"]))
            for g in q["guards"]
        ]
        require([g["peak_overlap"] for g in comparisons] == [False,law!="modified"]
                and all(g["settling_overlap"] is (law!="modified") for g in comparisons),
                "Liu Test2 prior source aperture comparison differs")
        out.append(dict(result=r,display=comparisons))
    return {"rows":out}


def render_local_liu_source_test2(view):
    p = [
        '<section class="local-paper-evidence" data-local-evidence="liu-source-test2">',
        "<h4>Liu CTA · Test2 原论文10s完整历史</h4>",
        "<p>原fixed24，精确CC BY4.0正式版。三个独立实际原生闭环，共600万5µs"
        "控制/积分步（各200万），0–10s零初值、360°正弦周期5s，8s负载0→3Nm，"
        "J×3、磁链×1.1、B×6。源300V、500Hz电流PI；源另为10kHz PWM，"
        "5µs平均SVPWM更新不是物理PWM更新时刻或作者开关模型。"
        "Eq8实测iq，不是Fig2指令iq；具体作者ADC、PWM、PI及限流未知。</p>",
        f"<p>PDF <code>{m.PDF_SHA}</code><br>本次代码 <code>{CODE_SHA}</code><br>"
        f"前次Fig4显示证据 <code>{DISPLAY_SHA}</code></p>",
        "<p>Table5峰值及±0.1°恢复按8–10s有限窗口，最后越界后首个样本；"
        "非永久恢复或作者确切判定。峰值0/3达到源印刷精度，恢复2/3；"
        "三控制器排序一致但非原论文数值验收。</p>",
        "<table><thead><tr><th>控制器</th><th>源峰°/恢复s</th><th>原生峰°/恢复s</th>"
        "<th>Fig4窄/宽峰区间°</th><th>Fig4窄/宽恢复区间s</th>"
        "<th>峰电流A/超4A/电压限幅</th></tr></thead><tbody>",
    ]
    def intervals(items,key):
        return " / ".join(f"[{v[key][0]:.5f},{v[key][1]:.5f}]" for v in items)
    for entry in view["rows"]:
        r = entry["result"]
        n = r["native"]
        q = r["full_suffix"]
        s = r["source_table5"]
        p.append(f"<tr><td>{n['controller']}</td><td>{s[0]:.2f}/{s[1]:.2f}</td>"
                 f"<td>{q['peak_deg']:.6f}/{q['settling_s']:.6f}</td>"
                 f"<td>{intervals(entry['display'],'peak_interval')}</td>"
                 f"<td>{intervals(entry['display'],'settling_interval')}</td>"
                 f"<td>{n['peak_current_a']:.6f}/{n['above_nominal_current_ticks']}/"
                 f"{n['voltage_limited_ticks']}</td></tr>")
    p += [
        "</tbody></table><p>已核验前次显示聚合，未解码原图。"
        "窄±.35pt峰值0/3重叠，宽±.60pt为2/3；恢复两孔径各2/3重叠，"
        "modified峰5.952227°高于宽上界5.791726°，"
        "恢复.545445s低于宽下界.599703s。显示孔径不是统计置信区间，"
        "不据此判定作者错误。未添加4A限流，三者本次dq电流模&gt;4A步数均为0（铭牌峰值/RMS约定未知），"
        "各138次电压限幅并非作者硬件保护。</p>",
        "<table><thead><tr><th>控制器</th><th>相邻5µs对数</th><th>磁链残差V</th>"
        "<th>动量残差Nm</th><th>角速度残差</th><th>精确聚合SHA</th></tr></thead><tbody>",
    ]
    for entry in view["rows"]:
        r=entry["result"]
        n=r["native"]
        a=r["independent_retained_trace"]
        v=a["residual_maxima"]
        p.append(f"<tr><td>{n['controller']}</td><td>{a['contiguous_pairs']}</td>"
                 f"<td>{v['stationary_flux_v']:.3e}</td><td>{v['momentum_nm']:.3e}</td>"
                 f"<td>{v['angle_rate']:.3e}</td><td><code>{RESULTS[n['controller']][0]}"
                 "</code></td></tr>")
    p += [
        "</tbody></table><p>每分支743留存行，240连续5µs对；"
        "独立局部物理/控制平衡不是全轨迹第二次积分。"
        "源充分不等式a4&gt;2a2²=1800不被a4=50满足，"
        "负载阶跃也不满足有界导数假设；不因此否定作者实际经验对比。"
        "本次加载既有精确聚合，不重跑、不展示原始轨迹。"
        "不改变Test1、Test2–4源图、Test4历史及fixed24门槛；"
        "完整论文复现与独立硬件验收未知。</p></section>",
    ]
    return "".join(p)
