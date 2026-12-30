"""Private numerical-only Kovbasa GaN inverter evidence projection."""
import json
import math
from pathlib import Path

from benchmarks import frontier_kovbasa_gan_deadtime as k
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI=k.DOI
ENTRY="benchmarks/frontier_kovbasa_gan_deadtime.py"
CODE_SHA="15222955002d6823b533a82e6a49db14a295017ee2e2d79399b5e54b3070660f"
RESULT_SHA="2d3792682ecf54196c1990a25f93ffff82611c49401e3d2543cfd67562432c7f"
CORE_PINS=k.CORE_PINS
ROOT=Path(k.__file__).resolve().parents[1]


def _json(raw):
    def unique(items):
        d={}
        for key,v in items:
            require(key not in d,"duplicate Kovbasa aggregate key")
            d[key]=v
        return d
    r=json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)
                                +"\n").encode()==raw,"noncanonical Kovbasa aggregate")
    return r


def _finite(v):
    return type(v) in (float,int) and math.isfinite(v)


def load_kovbasa_gan_projection(result_path,result_sha,pdf_path,catalog_row):
    require(result_sha==RESULT_SHA,"reviewed Kovbasa result identity required")
    require(type(catalog_row) is dict and catalog_row.get("doi")==DOI
            and catalog_row.get("input_policy")=="operator_local"
            and catalog_row.get("intake_cohort")=="frontier_dec30",
            "Kovbasa canonical catalog identity differs")
    e=catalog_row.get("entrypoint")
    require(type(e) is dict and e.get("path")==ENTRY
            and e.get("module")=="benchmarks.frontier_kovbasa_gan_deadtime"
            and e.get("sha256")==CODE_SHA,"Kovbasa canonical entrypoint differs")
    require(_digest(_file(ROOT,ENTRY).read_bytes())==CODE_SHA
            and all(_digest(_file(ROOT,name).read_bytes())==digest
                    for name,digest in CORE_PINS.items()),"Kovbasa benchmark/core identity differs")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(_digest(raw)==RESULT_SHA,"Kovbasa aggregate identity differs")
    p=Path(pdf_path).absolute()
    require(p.resolve()==p and p.is_file() and p.stat().st_size==k.PDF_BYTES,
            "wrong exact Kovbasa PDF path/size")
    pdf=_file(p.parent,p.name).read_bytes()
    require(len(pdf)==k.PDF_BYTES and pdf.startswith(b"%PDF-")
            and _digest(pdf)==k.PDF_SHA,"wrong exact Kovbasa PDF identity")
    r=_json(raw)
    require(r["doi"]==DOI and r["source_pdf_sha256"]==k.PDF_SHA
            and r["source_license"]=="CC BY 4.0" and r["code_sha256"]==CODE_SHA
            and r["core_sha256"]==CORE_PINS
            and r["native_original_motor_reproduced"] is False
            and r["scientific_acceptance"] is False and r["hardware_acceptance"] is False,
            "Kovbasa source/scope differs")
    s=r["source"]
    require(s["source_model"]=="induction motors" and s["source_generic_ingest"] is True
            and s["source_pages"]==11 and s["raw_rows"]==0
            and s["source_page_sha256"]=={str(n):v for n,v in k.PAGE_PINS.items()}
            and s["source_render_sha256"]=={str(n):v for n,v in k.RENDER_PINS.items()}
            and s["source_voltage_proxy"]=="R1*phase_current"
            and s["source_deadzone_output_threshold_v"]==2.5
            and s["table1_provenance"]==
                "reported aggregate of experiment/model comparison; trace not labeled"
            and s["table2_provenance"]=="source explicitly summarizes experimental results"
            and s["pwm_hz"]==10000 and s["dc_bus_v"]==330
            and s["polarity_threshold_a"]==.01 and s["source_open_loop_frequency_hz"]==3,
            "Kovbasa original conditions/provenance differ")
    require(s["motor_parameters"]==[
        dict(power_kw=.75,l1_h=.95,l2_h=.95,lm_h=.91,r1_ohm=11.,r2_ohm=5.1,p=1,
             ramp_final_d_v=45.),
        dict(power_kw=2.2,l1_h=.28,l2_h=.28,lm_h=.27,r1_ohm=3.2,r2_ohm=2.1,p=2,
             ramp_final_d_v=25.)]
        and s["source_flux_start_wb"]==.02 and s["source_flux_end_wb"]==.94
        and s["source_excitation_s"]==.75 and s["source_speed_ramp_start_s"]==1.
        and s["source_speed_ramp_s"]==1.,"Kovbasa induction motor conditions differ")
    require(s["table1"]==[
        [.5,3.43,1.62,4.15,3.2,4.17,2.0429,3.46,1.73],
        [1.,4.73,2.63,6.32,3.48,6.3,2.0204,5.5,1.57],
        [1.5,6.75,2.67,8.58,3.3,8.56,2.0199,7.55,1.91],
        [2.,8.99,2.72,10.65,3.11,10.78,2.0229,9.58,1.73],
        [2.5,11.2,3.2,12.74,2.83,12.96,2.0324,11.6,1.7],
        [3.,13.43,3.4,14.8,2.93,15.16,2.0334,13.7,1.6]]
        and s["table2"]==[[1.,.8,.92,2.53,3.076],[2.,.65,.89,1.96,2.9],
                           [3.,.56,.86,1.57,2.75]],"Kovbasa source table identity differs")
    a=r["source_table_analysis"]
    require(a==k.fit_table(s) and a["source_table_numeric_cells"]==60
            and a["source_table_rows"]==9 and a["direct_inverter_voltage_measurement"] is False,
            "Kovbasa source holdout derivation differs")
    h=a["source_table1_holdouts"]
    require([(x["power_kw"],x["metric"]) for x in h]==[
            (.75,"deadzone_width"),(.75,"max_proxy_error"),
            (2.2,"deadzone_width"),(2.2,"max_proxy_error")]
            and all(x["train_dt_us"]==[.5,1.,1.5]
                    and [q["dt_us"] for q in x["holdout"]]==[2.,2.5,3.]
                    and math.isclose(x["theoretical_v_per_us"],4.4) for x in h)
            and h[1]["calibrated_physical_rms_v"]<h[1]["empirical_linear_rms_v"]
            and h[3]["calibrated_physical_rms_v"]>h[3]["empirical_linear_rms_v"]
            and h[0]["ideal_compensated_proxy_rms_v"]<h[0]["compensated_mean_holdout_rms_v"],
            "Kovbasa held-out favorable/adverse scope differs")
    t=r["transforms"]
    require(t["cases"]==162 and len(t["rows"])==162
            and all(t[x]<3e-15 for x in ("max_phase_reference_v",
                "max_compensation_reference_v","max_inverse_clarke_reference_v"))
            and t["wrong_beta_max_residual_v"]>4.8,
            "Kovbasa independent native transform scope differs")
    x=r["epoch"]
    branches=("oracle_same","causal_sample","previous_sample","threshold_noise",
              "source_crossing_zero_oracle","reversed_sign","timing_skew")
    require(x["compiler_evaluations"]==60480 and x["source_waveform_replayed"] is False
            and x["event_epoch"]=="hypothetical midpoint" and x["synthetic_current_noise_a"]==.015
            and x["extra_turn_on_s"]==100e-9
            and [(q["power_kw"],q["assumed_peak_a"],q["frequency_hz"],q["dt_us"],q["branch"])
                 for q in x["rows"]]==[(power,peak,f,dt,b)
                    for power,peak in ((.75,.8),(2.2,2.53))
                    for f in (3.,100.) for dt in (1.,2.,3.) for b in branches]
            and all(q["samples"]==720 and 0<=q["nonzero_samples"]<=720
                    and all(_finite(q[v]) and q[v]>=0 for v in
                            ("residual_peak_v","residual_rms_v"))
                    and q["residual_rms_v"]<=q["residual_peak_v"]+1e-12
                    and (q["nonzero_samples"]==0)==(q["branch"]=="oracle_same")
                    for q in x["rows"]),"Kovbasa conditional sign/epoch scope differs")
    return dict(report=r,result_sha=RESULT_SHA,code_sha=CODE_SHA,pdf_sha=k.PDF_SHA)


def _table(headers,rows):
    out=["<table><thead><tr>"]
    out.extend(f"<th>{_h(h)}</th>" for h in headers)
    out.append("</tr></thead><tbody>")
    for row in rows:
        out.append("<tr>")
        out.extend(f"<td>{_h(f'{v:.7g}' if type(v) in (float,int) else v)}</td>" for v in row)
        out.append("</tr>")
    return "".join(out)+"</tbody></table>"


def render_local_kovbasa_gan(projection):
    r=projection["report"]
    s=r["source"]
    a=r["source_table_analysis"]
    t=r["transforms"]
    x=r["epoch"]
    labels={"deadzone_width":"死区宽度","max_proxy_error":"最大代理误差"}
    branches={"oracle_same":"同步理想符号（oracle）","causal_sample":"本拍初始采样",
              "previous_sample":"上一拍采样","threshold_noise":"阈值+噪声",
              "source_crossing_zero_oracle":"跨零置零（oracle）","reversed_sign":"反符号",
              "timing_skew":"额外100 ns 开通差"}
    out=['<div class="panel" data-local-evidence="selected-artifact-binding">',
         "<h4>Kovbasa GaN 逆变器死区补偿：源论文聚合数值与独立对照</h4>",
         f"<dl><dt>DOI</dt><dd>{_h(DOI)}</dd>",
         f"<dt>审核 PDF SHA-256</dt><dd><code>{_h(projection['pdf_sha'])}</code></dd>",
         f"<dt>审核结果 SHA-256</dt><dd><code>{_h(projection['result_sha'])}</code></dd>",
         f"<dt>审核代码 SHA-256</dt><dd><code>{_h(projection['code_sha'])}</code></dd></dl>",
         "<p>原版乌克兰文 11 页，CC BY 4.0；通用 OEAL 源导入通过。"
         "2、3 页精确文本锚点与目视确认的公式图像身份固定；仅输出数值，不包含原图或波形。"
         "原论文使用 0.75/2.2 kW 感应电机（非 PMSM），330 V 母线、10 kHz PWM、"
         "0.01 A 符号阈值、0.5–3 µs 死区；60 kHz/50 ns 属于早期能力说明，并非本实验。</p>",
         _table(["感应电机 kW","R1 Ω","R2 Ω","L1 H","L2 H","Lm H","极对数","d轴终值 V"],
                [(q['power_kw'],q['r1_ohm'],q['r2_ohm'],q['l1_h'],q['l2_h'],q['lm_h'],
                  q['p'],q['ramp_final_d_v']) for q in s["motor_parameters"]]),
         "<h5>原论文表 1：输入输出特性聚合数值（非独立测量的逆变器电压）</h5>",
         "<p>Ri 为相电阻乘相电流估计的电压代理；表 1 汇总实验/模型对比，"
         "未单列每个统计值的曲线来源，不能当作原始独立实测电压。"
         "死区范围以代理输出不超过 2.5 V 定义。</p>",
         _table(["µs","0.75 宽未补","0.75 宽补","0.75 误差未补","0.75 误差补",
                 "2.2 宽未补","2.2 宽补","2.2 误差未补","2.2 误差补"],
                s["table1"]),
         "<h5>原论文表 2：明确实验统计的相电流基波幅值（A）</h5>",
         "<p>3 Hz 为相电流频率；磁链给定 0.02→0.94 Wb，0.75 s 励磁，"
         "1 s 开始加速，1 s 加速。表 2 不是 THD 或转矩脉动。</p>",
         _table(["µs","0.75 未补","0.75 补","2.2 未补","2.2 补"],s["table2"]),
         _table(["电机 kW","1→3 µs 未补下降 %","已补下降 %","3 µs 幅值倍率"],
                [(q["power_kw"],q["uncompensated_drop_percent"],q["compensated_drop_percent"],
                  q["corrected_gain_at_3us"]) for q in a["source_table2_amplitude"]]),
         "<h5>独立源表留出核验：首 3 点校准，末 3 点预测</h5>",
         "<p>正 d 轴 +−−、简化 Ri 模型条件斜率 4.4 V/µs。"
         "训练 0.5/1/1.5 µs，留出 2/2.5/3 µs，未用留出点拟合；"
         "截距不是器件延迟或压降的辨识值。仅同篇源表的聚合外推。</p>",
         _table(["电机 kW","指标","训练斜率 V/µs","理想未补 RMS V","固定斜率校准 RMS V",
                 "自由线性 RMS V","理想已补 RMS V","已补均值预测 RMS V"],
                [(q["power_kw"],labels[q["metric"]],q["train_slope_v_per_us"],
                  q["raw_ideal_rms_v"],q["calibrated_physical_rms_v"],q["empirical_linear_rms_v"],
                  q["ideal_compensated_proxy_rms_v"],q["compensated_mean_holdout_rms_v"])
                 for q in a["source_table1_holdouts"]]),
         _table(["电机 kW","指标","留出 µs","源未补 V","物理校准 V","自由线性 V",
                 "源已补 V","均值预测 V","条件理想已补 V"],
                [(q["power_kw"],labels[q["metric"]],v["dt_us"],v["observed"],
                  v["physical_slope_train_intercept"],v["empirical_train_linear"],
                  v["observed_compensated"],v["compensated_train_mean"],v["ideal_compensated"])
                 for q in a["source_table1_holdouts"] for v in q["holdout"]]),
         "<p>两款电机的最优误差分支不同，固定物理斜率不普遍最优。"
         "条件理想已补宽度是 2.5 V 而非零；0.75 kW 已补宽度均值拟合反而更差。"
         "非零残差不能等同真实器件导通压降，原始电流与开关时刻缺失。</p>",
         "<h5>原公式和 OEAL 原生坐标：162 组符号/死区组合</h5>",
         _table(["独立核验","最大误差 V"],
                [("浮动中性点与相电压",t["max_phase_reference_v"]),
                 ("Clarke/逆 Clarke",t["max_inverse_clarke_reference_v"]),
                 ("理想同符号补偿",t["max_compensation_reference_v"]),
                 ("PDF 文本误读 β 分母为 3 而非 √3",t["wrong_beta_max_residual_v"])]),
         "<p>Eq1 采用有效死区时间，Eq4 消共模，Eq5 正向补偿、β 分母 √3，"
         "Eq6 阈值符号，Eq7 加到电压指令。SI 类型检查和非正/过长有效死区拒绝。"
         "代数组合未必均为三相物理电流；不执行开关级仿真。</p>",
         "<h5>独立条件符号/时序网格：84 组，60,480 次编译模型计算</h5>",
         "<p>原论文 3 Hz 及条件压力 100 Hz，采用表 2 的 1 µs 电流幅值作为"
         "独立正弦假设（非原波形）；720 相位网格，不是连续轨迹。"
         "假设持有周期中点为开关时刻；跨零置零要求预知整个周期，非因果 oracle。"
         "阈值噪声为 ±0.015 A，额外开通差 100 ns 为假设，不是实测参数。</p>",
         _table(["电机标签 kW","假设频率 Hz","死区 µs","条件分支","非零点/720",
                 "残差 RMS V","峰值 V"],
                [(q["power_kw"],q["frequency_hz"],q["dt_us"],branches[q["branch"]],
                  q["nonzero_samples"],q["residual_rms_v"],q["residual_peak_v"])
                 for q in x["rows"]]),
         "<p>保留反符号、上拍延迟、阈值、跨零与时间差不利结果。"
         "该研究是感应电机实验；现有可复用证据限于逆变器电压和坐标变换。"
         "无原作者 IM 动态、PMSM 硬件外推、完整原论文或本项目独立科学/硬件验收。</p></div>"]
    return "".join(out)
