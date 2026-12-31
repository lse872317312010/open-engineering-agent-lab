"""Private Yu coherent sampled-current aggregate; no replay or source extraction."""
import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require
from tools.workbench.paper_yu_lns_dpcc_evidence import _source_pin

DOI = "10.3390/s26144593"
ROW_SHA = "a43c8c4a7710c1387ab46371ce5f4d1d75034ba3fb9e1ab86e093c8867ce62fd"
MANIFEST_SHA = "5c3a276550d1c5f156a435a4b910f543b5a7357f3962e2dd7ef65d831e028db2"
RESULT_SHA = "c4862ee8f1f3601af6ef736ebfe0a107d774cf96c3b855f63ff8782b55db9829"
CODE_SHA = "09b35b680d5a4708f76e246325fce9c39ab34f085e8367670291daaf05efc5c5"
PDF_SHA = "95a67d83b1fcfaaa3c78930e49a04bba5caec0ef6968b5ad47bd7056f84d76e7"
ROOT = Path(__file__).resolve().parents[2]
ENTRY = "benchmarks/yu_coherent_thd.py"
PINS = {
    "benchmarks/frontier_yu_lns_dpcc.py":
        "a2caaa83d3946ba93e43f777d5f2fef08e396525847ad57ba8c074cfb6f72420",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/models/pmsm.py":
        "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
RATIOS = (1., .5, .3)
METHODS = ("DPCC", "LESO", "NESO", "LNS1", "LNS2")
TABLE = [[5.58,8.38,13.27],[5.11,7.95,12.91],[4.9,7.65,12.54],
         [4.63,7.23,12.24],[4.55,7.13,12.15]]


def validate(r):
    require(r["doi"] == DOI and r["source_sha256"] == PDF_SHA
            and r["runner_sha256"] == CODE_SHA and r["core_pins"] == PINS
            and r["source_scientific_acceptance"] is False
            and r["independent_hardware"] is False and r["source_speed_loop_reproduced"] is False
            and r["source_switching_reproduced"] is False
            and r["source_fft_window_and_order_unknown"] is True,
            "Yu coherent source/code/scope differs")
    s=r["source"]
    require(r["electrical_hz"]==50 and r["shaft_rpm"]==3000 and r["pole_pairs"]==1
            and s["source_current_hz"]==6000 and s["source_speed_hz"]==1000
            and s["source_load_nm"]==.5 and s["source_load_duration_s"]==4
            and s["table2_thd_percent"]==TABLE and s["raw_rows"]==0
            and r["conditional_total_s"]==.6 and r["conditional_step_s"]==.02
            and r["conditional_voltage_cap_V"]==200 and r["conditional_current_guard_A"]==30,
            "Yu coherent source or conditional conditions differ")
    rows=r["rows"]
    require([(a["ratio"],a["method"],a["delayed"]) for a in rows]==
            [(ratio,m,d) for ratio in RATIOS for m in METHODS for d in (False,True)]
            and all(a["holds"]==3600 and a["native_steps"]==28800 and a["stop"] is None
                    and a["voltage_cap_ticks"]==0 and a["native_exact_max_A"]<1e-8 for a in rows),
            "Yu coherent finite replay inventory differs")
    for a in rows:
        require(set(a["windows"])=={"early","late"},"Yu coherent window inventory differs")
        for w,start in (("early",1200),("late",2400)):
            v=a["windows"][w]
            require(v["start_tick"]==start and v["end_tick_exclusive"]==start+1200,
                    "Yu window epochs differ")
            for key in ("phase_a","matched_phase_c","wrong_mixed_phase_c"):
                z=v[key]
                require(z["coherent"] is True and z["samples"]==1200 and z["status"]=="finite"
                        and z["nearest_fundamental_bin"]==10 and z["fft_direct_max_A"]<1e-8,
                        "Yu coherent FFT/DFT evidence differs")
            z=v["noncoherent_phase_a"]
            require(z["coherent"] is False and z["samples"]==1100 and z["status"]=="finite",
                    "Yu noncoherent negative differs")
    for ratio in RATIOS:
        for delayed in (False,True):
            subset=[a for a in rows if a["ratio"]==ratio and a["delayed"]==delayed]
            for w in ("early","late"):
                ordered=sorted(subset,key=lambda a:a["windows"][w]["phase_a"]["thd_2_50_percent"])
                require([a["method"] for a in ordered]==["DPCC","NESO","LNS1","LESO","LNS2"],
                        "Yu contrary ordering differs")


def load_yu_coherent_projection(result_path,result_sha,pdf_path,row,manifest):
    require(type(row) is dict and document_hash(row)==ROW_SHA and type(manifest) is dict
            and document_hash(manifest)==MANIFEST_SHA,"canonical Yu catalog/manifest differs")
    require(result_sha==RESULT_SHA,"reviewed Yu coherent result required")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(len(raw)==148025 and _digest(raw)==RESULT_SHA,"Yu coherent aggregate bytes differ")
    r=json.loads(raw)
    require((json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==raw,
            "noncanonical Yu coherent aggregate")
    validate(r)
    _source_pin(pdf_path)
    for rel,digest in (PINS|{ENTRY:CODE_SHA}).items():
        require(_digest(_file(ROOT,rel).read_bytes())==digest,"Yu runner/core identity differs")
    return r


def render_local_yu_coherent(r):
    validate(r)
    rows=r["rows"]
    parity=max(a["native_exact_max_A"] for a in rows)
    parts=[
        '<section class="local-paper-evidence" data-local-evidence="yu-coherent-thd">',
        "<h4>Yu · Table 2 条件采样电流相干谐波门槛</h4>",
        "<p>原文6kHz电流环、1kHz速度环，3000rpm、1极对=50Hz电频率；"
        "稳态施加0.5Nm机械载荷、4s后卸载。Fig.11/13/15及Table 2的实测THD，"
        "不等同于条件固定速采样电流。原文FFT窗、最高阶和原始波形未知。</p>",
        f"<p>源PDF <code>{PDF_SHA}</code><br>运行器 <code>{CODE_SHA}</code><br>"
        f"聚合 <code>{RESULT_SHA}</code></p>",
        "<p>原模型电感比1/.5/.3、五种字面增益、同拍/前拍持有，共30组；"
        "0.6s条件固定速，20ms施加由理想转矩换算的6.6667A参考，"
        "200V指令限幅及30A退出是条件假设，非源额定或保护设定。"
        f"30/30完成、108000保持、864000个原生RK4子步，零限幅/退出，独立误差{parity:.3g}A。"
        "未重跑或直接核验逐拍记录/账本。</p>",
        "<table><thead><tr><th>L比</th><th>方法/时序</th><th>源THD %</th>"
        "<th>早/晚窗2–50阶 %</th><th>晚窗2–25阶 %</th>"
        "<th>晚窗非相干 %</th><th>晚窗dq误差 RMS A</th></tr></thead><tbody>",
    ]
    for a in rows:
        early=a["windows"]["early"]
        late=a["windows"]["late"]
        ref=TABLE[METHODS.index(a["method"])][RATIOS.index(a["ratio"])]
        same="前拍" if a["delayed"] else "同拍"
        parts.append(f"<tr><td>{a['ratio']:g}</td><td>{a['method']}/{same}</td><td>{ref:.2f}</td>"
                     f"<td>{early['phase_a']['thd_2_50_percent']:.6g}/"
                     f"{late['phase_a']['thd_2_50_percent']:.6g}</td>"
                     f"<td>{late['phase_a']['thd_2_25_percent']:.6g}</td>"
                     f"<td>{late['noncoherent_phase_a']['thd_2_50_percent']:.6g}</td>"
                     f"<td>{late['dq_tracking_rms_A']:.6g}</td></tr>")
    parts += [
        "</tbody></table><p>两个相干窗[.2,.4)、[.4,.6)各1200采样=10电周期。"
        "12个群组窗的2–50阶排序均为DPCC&lt;NESO&lt;LNS1&lt;LESO&lt;LNS2，"
        "原文DPCC最高/LNS2最低的端点排序反向，未复现实测数值。"
        "非相干1100采样的名义DPCC最近频箱约3.16%，相干约0；"
        "错时C相使用当前A及上一拍B，与同拍C分别比较，最大THD增量约.00812个百分点。"
        "直接频率DFT与相干FFT最大差约9e−14A。"
        "没有PWM开关纹波/机械速度闭环/原始实测日志；无原论文完整验收或独立硬件验收。"
        "</p></section>",
    ]
    return "".join(parts)
