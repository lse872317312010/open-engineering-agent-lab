"""Private Chen IDV reviewed geometry/native aggregate projection."""
import hashlib
import json
import math
from pathlib import Path

from benchmarks import frontier_chen_idv as c
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI=c.DOI
ENTRY="benchmarks/frontier_chen_idv.py"
CODE_SHA="1d6e2c93b7a1bb0ad21776d08d136db0a8918f54784db33a26e5dc055cbc4e1e"
RESULT_SHA="bb623ebd0dddfafb31406e5b2638ea91c1438943559a689ae6e316e81d9ee8ee"
CORE_SHA="494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"
ROOT=Path(c.__file__).resolve().parents[1]


def _json(raw):
    def unique(items):
        d={}
        for key,value in items:
            require(key not in d,"duplicate IDV aggregate key")
            d[key]=value
        return d
    r=json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)
                                 +"\n").encode()==raw,"noncanonical IDV aggregate")
    return r


def load_chen_idv_projection(result_path,result_sha,pdf_path,catalog_row):
    require(result_sha==RESULT_SHA,"reviewed IDV result identity required")
    require(type(catalog_row) is dict and catalog_row.get("doi")==DOI
            and catalog_row.get("input_policy")=="operator_local"
            and catalog_row.get("intake_cohort")=="frontier_dec30",
            "IDV canonical catalog identity differs")
    e=catalog_row.get("entrypoint")
    require(type(e) is dict and e.get("path")==ENTRY
            and e.get("module")=="benchmarks.frontier_chen_idv"
            and e.get("sha256")==CODE_SHA,"IDV canonical catalog entrypoint differs")
    require(_digest(_file(ROOT,ENTRY).read_bytes())==CODE_SHA
            and _digest(_file(ROOT,"src/oeal/models/pmsm.py").read_bytes())==CORE_SHA,
            "IDV benchmark/native code identity differs")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(_digest(raw)==RESULT_SHA,"IDV aggregate identity differs")
    p=Path(pdf_path).absolute()
    require(p.resolve()==p and p.is_file() and p.stat().st_size==c.PDF_BYTES,
            "wrong exact IDV PDF path/size")
    # Dedicated exact-size streaming source check; no generic limit changes.
    count=0
    digest=hashlib.sha256()
    with p.open("rb") as f:
        while count<c.PDF_BYTES:
            chunk=f.read(min(1024*1024,c.PDF_BYTES-count))
            require(bool(chunk),"truncated IDV PDF")
            if count==0:
                require(chunk.startswith(b"%PDF-"),"wrong exact IDV PDF identity")
            count+=len(chunk)
            digest.update(chunk)
        require(not f.read(1),"oversized IDV PDF")
    require(count==c.PDF_BYTES and digest.hexdigest()==c.PDF_SHA,
            "wrong exact IDV PDF identity")
    r=_json(raw)
    require(r["doi"]==DOI and r["source_pdf_sha256"]==c.PDF_SHA
            and r["source_license"]=="CC BY 4.0" and r["code_sha256"]==CODE_SHA
            and r["transcription_sha256"]==_digest(c.TEXT.encode())
            and r["source_raw_rows"]==0 and r["source_affrls_reproduced"] is False
            and r["source_full_controller"] is False
            and r["scientific_acceptance"] is False and r["hardware_acceptance"] is False,
            "IDV source/scope differs")
    t=r["source_tables"]
    require(t["table3_simulation"]==[[.04,.75,7.08,.08],[.05,.9,7.18,.1]]
            and t["table4_experimental"]==[[1,"MPVC",.10,16.57,.45],
                [1,"IDV-IMPVC",.04,8.45,.2],[2,"IDV-IMPVC",.04,8.97,.2],
                [3,"MPVC",.18,31.98,.9],[3,"IDV-IMPVC",.12,31.80,.87],
                [3,"IDV-IMPVC-AFFRLS",.04,9.15,.3]]
            and t["sector_zeros"]==list(c.ZEROS)
            and t["source_speed_rpm"]==1500 and t["source_load_torque_nm"]==.5
            and t["source_period_us"]==66.67
            and math.isclose(t["nominal_thd_reduction_percent"],100*(1-8.45/16.57))
            and math.isclose(t["nominal_torque_reduction_percent"],60.),
            "IDV source table identity differs")
    g=r["geometry"]
    require(g["cases"]==2880 and g["literal_atan_wrong_sector"]==1440
            and g["mean_error_worse_than_best_single"]==156
            and g["source_duty_suboptimal_same_pair"]==2880
            and g["source_duty_suboptimal_sector_pairs"]==2880
            and [(x["radius_v"],x["worse_than_single"],x["suboptimal_same_pair"])
                 for x in g["by_radius"]]==[(rad,n,360) for rad,n in
                     zip((1.,3.,6.,9.,12.,14.,16.,18.),(0,0,0,42,12,0,12,90),strict=True)]
            and g["physical_segment_count_histogram"]=={"3":2880}
            and g["coalesced_segment_count_histogram"]=={"2":906,"3":1974}
            and 0<=g["source_surrogate_reference_max"]<1e-12
            and 0<=g["actual_cross_term_reconstruction_max_v2"]<1e-12
            and g["max_mean_improvement_over_single_v2"]>35.
            and g["max_gap_from_true_pair_projection_v2"]>4.,
            "IDV geometry/adverse evidence differs")
    for key in ("witness","within_linear_circle_witness"):
        w=g[key]
        z=complex(*w["reference_v"])
        vs=c.vectors()
        a,b=(vs[k] for k in w["selected"])
        mean=a*w["duty"]+b*(1-w["duty"])
        d,proj=c.projection(z,a,b)
        require(0<=w["duty"]<=1 and math.isclose(d,w["projection_duty"])
                and math.isclose(abs(z-a)**2,w["best_single_error_v2"])
                and math.isclose(abs(z-mean)**2,w["synthesized_error_v2"])
                and math.isclose(abs(z-proj)**2,w["pair_min_error_v2"])
                and math.isclose(w["excess_v2"],w["synthesized_error_v2"]-
                                 w["best_single_error_v2"]) and w["excess_v2"]>1.,
                "IDV mean-voltage witness differs")
        if key=="within_linear_circle_witness":
            require(math.isclose(abs(z),9.) and abs(z)<c.VDC/math.sqrt(3),
                    "IDV linear-circle witness differs")
    i=r["incremental"]
    require([x["delta_electrical_speed_rad_s"] for x in i]==[0.,1.,10.,-10.]
            and i[0]["prediction_error_v"]<1e-12 and all(
                x["corrected_identity_error_v"]<1e-12 for x in i)
            and math.isclose(i[2]["prediction_error_v"],i[3]["prediction_error_v"])
            and i[2]["prediction_error_v"]>.079, "IDV speed-increment evidence differs")
    n=r["native"]
    rows=n["rows"]
    require(n["native_periods"]==144 and n["physical_segments"]==432
            and n["native_substeps"]==3456 and len(rows)==72
            and math.isclose(n["source_iq_equilibrium_a"],.5/(1.5*c.P*c.PSI))
            and all(x["physical_segments"]==3 and 0<=x["independently_checked_hold_error_a"]<4e-12
                    and 0<=x["voltage_mean_identity_v"]<1e-12
                    and all(math.isfinite(x[k]) and x[k]>=0 for k in (
                        "forward_reverse_terminal_gap_a","forward_terminal_current_error_a",
                        "reverse_terminal_current_error_a")) for x in rows)
            and max(x["forward_reverse_terminal_gap_a"] for x in rows)>.03,
            "IDV native dwell-order scope differs")
    return dict(report=r,result_sha=RESULT_SHA,pdf_sha=c.PDF_SHA,code_sha=CODE_SHA)


def _table(headers,rows):
    parts=["<table><thead><tr>"]
    parts.extend(f"<th>{_h(x)}</th>" for x in headers)
    parts.append("</tr></thead><tbody>")
    for row in rows:
        parts.append("<tr>")
        parts.extend(f"<td>{_h(f'{x:.8g}' if type(x) in (int,float) else x)}</td>" for x in row)
        parts.append("</tr>")
    return "".join(parts)+"</tbody></table>"


def render_local_chen_idv(view):
    r=view["report"]
    t=r["source_tables"]
    g=r["geometry"]
    n=r["native"]
    rows=n["rows"]
    parts=[
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Chen/Xiong/Zhou/Sun 2026 IDV-IMPVC</h4>",
        "<p>Actuators 15(9)495，23页精确出版PDF，CC BY 4.0。"
        "只在本地校验原文，不分发源图、原始波形或作者代码。</p><dl>",
        f"<dt>DOI</dt><dd>{_h(DOI)}</dd>",
        f"<dt>审核 PDF SHA-256</dt><dd><code>{_h(view['pdf_sha'])}</code></dd>",
        f"<dt>审核结果 SHA-256</dt><dd><code>{_h(view['result_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(view['code_sha'])}</code></dd></dl>",
        "<h5>作者表3仿真与表4硬件实验 · 分开保留原指标</h5>",
        "<p>源24 V，5极对，R=.17 Ω，L=.27 mH，磁链=.00735 Wb，66.67 µs；"
        "1500 rpm、负载.5 N·m。作者表3为MPCC/MPVC对比仿真：</p>",
        _table(["表3仿真方案","转矩纹波 N·m","q轴纹波 A","A相THD %","d轴纹波 A"],
               [(name,*v) for name,v in zip(("MPCC","MPVC"),t["table3_simulation"],strict=True)]),
        "<p>作者表4实际实验：条件1标称，条件2仅控制模型磁链×2，条件3控制模型R/L×2；"
        "实体电机参数未更改。下列数据不是本地仿真或硬件复现。</p>",
        _table(["条件","表4硬件方案","转矩脉动 N·m","A相THD %","d轴纹波 A"],
               t["table4_experimental"]),
        "<h5>独立几何 · 对角代价和真实平均电压误差不同</h5>",
        "<p>表1十二扇区，每扇区相邻基本/虚拟矢量加一个零矢量。Eq.11印刷atan比值"
        "不能唯一确定象限，用atan2显式替代；零幅值拒绝。"
        f'{g["cases"]} 个半径/偏置角度点，字面atan错扇区{g["literal_atan_wrong_sector"]}。'
        f' Eq.18正确求解Eq.14对角代价，独立差最大{g["source_surrogate_reference_max"]:.7g}；'
        "但真实平均电压残差平方含交叉项。不是源算法数学式完全无效。</p>",
        _table(["半径 V","360角度中比最佳单矢量差","比同线段真实投影差"],
               [(x["radius_v"],x["worse_than_single"],x["suboptimal_same_pair"])
                for x in g["by_radius"]]),
        "<p>156点平均电压误差劣于最佳单矢量，其中9/12 V共54点在"
        "24/√3线性圆内，并非全是超限。另有改善，最大降低35.19653 V²。"
        "八半径等角测试不是实际电压分布；不据此否定作者THD结果。</p>",
        _table(["见证","参考α V","参考β V","源δ1","真投影δ1","最佳单矢量 V²",
                "源合成 V²","同线段真最小 V²","源比单矢量增加 V²"],
               [(name,*w["reference_v"],w["duty"],w["projection_duty"],
                 w["best_single_error_v2"],w["synthesized_error_v2"],
                 w["pair_min_error_v2"],w["excess_v2"])
                for name,w in (("9 V线性可行",g["within_linear_circle_witness"]),
                               ("18 V域外",g["witness"]))]),
        "<h5>增量电压模型 · 速度变化条件</h5>",
        "<p>Eq.7消磁链依赖的假设是相邻电气速度近似不变。差分中缺项"
        "j·Δω·(L·i上一时刻+ψ)；下表为独立Euler等式而非实测速度波形。</p>",
        _table(["Δ电气速度 rad/s","固定速度近似误差 V","补足缺项后的等式残差 V"],
               [(x["delta_electrical_speed_rad_s"],x["prediction_error_v"],
                 x["corrected_identity_error_v"]) for x in r["incremental"]]),
        "<h5>原生物理保持 · 两个候选不等于两个开关动作</h5>",
        f'<p>{n["native_periods"]} 个条件原生周期、{n["physical_segments"]} 个列出保持区间、'
        f'{n["native_substeps"]} 个RK4子步。几何2880点均是三个列出物理区间，'
        "其中906点相邻相同状态可合并为2，1974仍为3；这是电压保持区间数，"
        "不是晶体管开关动作或作者PWM序列。72个相位各前序/倒序一次，"
        f'理想初值iq={n["source_iq_equilibrium_a"]:.8g} A，机械转速固定，'
        "原生dq导数每阶段旋回αβ，独立精确RL+旋转EMF保持比较。</p>",
        _table(["聚合量","最大值"],
               [("平均电压一致误差 V",max(x["voltage_mean_identity_v"] for x in rows)),
                ("独立原生保持误差 A",max(x["independently_checked_hold_error_a"] for x in rows)),
                ("前序/倒序末电流差 A",max(x["forward_reverse_terminal_gap_a"] for x in rows)),
                ("条件前序末电流偏差 A",max(x["forward_terminal_current_error_a"] for x in rows)),
                ("条件倒序末电流偏差 A",max(x["reverse_terminal_current_error_a"] for x in rows))]),
        "<p>同均值不同次序仍产生末端电流差。只证明条件端口和时序敏感性，"
        "未绑定源PWM/采样顺序、AFFRLS遗忘系数实现或全控制器；"
        "无原作者完整闭环、科学或独立硬件验收。</p></div>",
    ]
    return "".join(parts)
