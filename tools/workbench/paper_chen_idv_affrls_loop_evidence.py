"""Private quantitative projection of Chen incremental control/ID evidence."""

import hashlib
import json
import math
from pathlib import Path

from benchmarks import chen_idv_affrls_loop as c
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI=c.DOI
ENTRY="benchmarks/frontier_chen_idv.py"
ENTRY_SHA="1d6e2c93b7a1bb0ad21776d08d136db0a8918f54784db33a26e5dc055cbc4e1e"
NATIVE_ENTRY="benchmarks/chen_idv_affrls_loop.py"
CODE_SHA="d95cedd82f615d65e466966b7212a83a4635e20f8e6ffd47d72a024bc76398b4"
RESULT_SHA="41919485564d57618efae37e2f1aef5c9f3115354d7dc94327dc8a66e38d49bd"
ROOT=Path(c.__file__).resolve().parents[1]


def _json(raw):
    def unique(items):
        d={}
        for key,v in items:
            require(key not in d,"duplicate Chen AFFRLS aggregate key")
            d[key]=v
        return d
    r=json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)
                                +"\n").encode()==raw,"noncanonical Chen AFFRLS aggregate")
    return r


def _source_pin(pdf_path):
    p=Path(pdf_path).absolute()
    require(p.resolve()==p and p.is_file() and p.stat().st_size==c.PDF_BYTES,
            "wrong exact Chen PDF path/size")
    h=hashlib.sha256()
    count=0
    with p.open("rb") as stream:
        while count<c.PDF_BYTES:
            data=stream.read(min(1024*1024,c.PDF_BYTES-count))
            require(bool(data),"truncated Chen PDF")
            if not count:
                require(data.startswith(b"%PDF-"),"wrong exact Chen PDF identity")
            h.update(data)
            count+=len(data)
        require(not stream.read(1),"oversized Chen PDF")
    require(count==c.PDF_BYTES and h.hexdigest()==c.PDF_SHA,"wrong exact Chen PDF identity")


def load_chen_idv_affrls_loop_projection(result_path,result_sha,pdf_path,catalog_row):
    require(result_sha==RESULT_SHA,"reviewed Chen AFFRLS result identity required")
    require(type(catalog_row) is dict and catalog_row.get("doi")==DOI
            and catalog_row.get("input_policy")=="operator_local"
            and catalog_row.get("source_status")=="exact_source_pdf_required"
            and catalog_row.get("intake_cohort")=="frontier_dec30",
            "Chen AFFRLS canonical catalog identity differs")
    e=catalog_row.get("entrypoint")
    require(type(e) is dict and e.get("path")==ENTRY
            and e.get("module")=="benchmarks.frontier_chen_idv"
            and e.get("sha256")==ENTRY_SHA,"Chen AFFRLS canonical entrypoint differs")
    require(_digest(_file(ROOT,NATIVE_ENTRY).read_bytes())==CODE_SHA
            and c.CORE[ENTRY]==ENTRY_SHA,"Chen AFFRLS code identity differs")
    for name,digest in c.CORE.items():
        require(_digest(_file(ROOT,name).read_bytes())==digest,"Chen AFFRLS core identity differs")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(_digest(raw)==RESULT_SHA,"Chen AFFRLS aggregate identity differs")
    _source_pin(pdf_path)
    r=_json(raw)
    require(r["doi"]==DOI and r["source_sha256"]==c.PDF_SHA
            and r["source_bytes"]==c.PDF_BYTES and r["source_kind"]=="publisher VOR"
            and r["source_license"]=="CC BY 4.0"
            and r["code_sha256"]==CODE_SHA and r["core_sha256"]==c.CORE
            and r["source_affrls_numeric_parameters_known"] is False
            and r["source_actual_ADC_PWM_epochs_known"] is False
            and r["source_eq24_future_row_used_online"] is False
            and r["source_eq24_stale_pair_is_late_evaluation_only"] is True
            and r["source_hardware_raw_available"] is False
            and r["native_current_loop_conditional"] is True
            and r["original_hardware_thd_reproduced"] is False
            and r["scientific_acceptance"] is False and r["hardware_acceptance"] is False,
            "Chen AFFRLS source/scope differs")
    require(r["source_parameters"]==dict(R_ohm=c.R,L_H=c.L,flux_Wb=c.PSI,pole_pairs=c.P,
                    bus_V=c.VDC,rpm=1500,load_Nm=.5,period_s=c.TS)
            and r["conditional_ref_dq_A"]==[0.,c.REF.imag]
            and r["conditional_affrls"]==dict(lambda_max=c.LAM_MAX,lambda_min=c.LAM_MIN,
                    e0_V=c.E0,beta=c.BETA,n=c.NEXP,xi_equals_gamma=True,P0_scaled=10.,
                    projection_normalized_range=[.2,4.]),
            "Chen AFFRLS source/conditional parameter scope differs")
    s=r["source_tables"]
    require(s["table3_simulation"]==[[.04,.75,7.08,.08],[.05,.9,7.18,.1]]
            and s["table4_experimental"]==[
               [1,"MPVC",.10,16.57,.45],[1,"IDV-IMPVC",.04,8.45,.2],
               [2,"IDV-IMPVC",.04,8.97,.2],[3,"MPVC",.18,31.98,.9],
               [3,"IDV-IMPVC",.12,31.8,.87],[3,"IDV-IMPVC-AFFRLS",.04,9.15,.3]],
            "Chen AFFRLS source simulation/experiment labels differ")
    rows=r["cases"]
    require([(q["branch"],q["model_RL_multiplier"],q["model_flux_multiplier"],
              q["controller"],q["id_regressor"],q["voltage_epoch"],q["reverse_dwells"])
             for q in rows]==list(c.CASES)
            and r["total_holds"]==16500==sum(q["holds"] for q in rows)
            and r["total_rk4_substeps"]==174000==sum(q["native_rk4_substeps"] for q in rows)
            and r["total_id_updates"]==5991==sum(q["id_updates"] for q in rows),
            "Chen AFFRLS case inventory differs")
    for q in rows:
        require(q["holds"]==1500 and q["tail_completed_full_case"] is True
                and q["failure"] is None and q["max_native_exact_A"]<5e-9
                and q["max_selector_reference"]<1e-9 and q["max_eq7_compiler_V"]<1e-10
                and q["max_independent_id_dimensionless"]<1e-8
                and 0<=q["projected_updates"]<=q["id_updates"]
                and len(q["tail_dq_tracking_RMS_A"])==2
                and all(x>=0 for x in q["tail_dq_tracking_RMS_A"])
                and q["tail_sampled_torque_peak_to_peak_Nm"]>=0.,
                "Chen AFFRLS native/independent witness differs")
        if q["id_regressor"]=="none":
            require(q["id_updates"]==0 and q["lambda_range"] is None,
                    "Chen AFFRLS fixed comparator differs")
        else:
            require(q["id_updates"]==(1497 if q["id_regressor"]=="stale_y" else 1498)
                    and .95<=q["lambda_range"][0]<=q["lambda_range"][1]<=.995,
                    "Chen AFFRLS adaptive update scope differs")
        o=q["offline_id"]
        require([(v["voltage_port"],v["regressor"]) for v in o]==[
            (p,b) for p in ("oracle_euler_equivalent","held_mean_start","integrated_dq_mean")
            for b in ("aligned","eq21","stale_y")]
            and all(v["rank"]==2 and v["unique_identification"] is True and v["rows"]==1498
                    and all(math.isfinite(v[n]) for n in
                            ("estimate_R_ohm","estimate_L_H","condition_number"))
                    and 0<=v["fitted_RMS_V"]<=v["true_parameter_RMS_V"]+1e-10 for v in o),
            "Chen AFFRLS offline regression inventory differs")
        oracle=o[0]
        require(math.isclose(oracle["estimate_R_ohm"],c.R,abs_tol=1e-11)
                and math.isclose(oracle["estimate_L_H"],c.L,abs_tol=1e-14)
                and oracle["true_parameter_RMS_V"]<1e-12,"Chen AFFRLS causal oracle differs")
    i={q["branch"]:q for q in rows}
    nom=i["idv_nominal"]
    require(nom["offline_id"][4]["true_parameter_RMS_V"]<
            nom["offline_id"][3]["true_parameter_RMS_V"]
            and nom["offline_id"][1]["true_parameter_RMS_V"]>
                nom["offline_id"][0]["true_parameter_RMS_V"]
            and i["affrls_stale_y"]["projected_updates"]==1193
            and i["affrls_stale_y"]["tail_sampled_torque_peak_to_peak_Nm"]>
                i["idv_double_rl"]["tail_sampled_torque_peak_to_peak_Nm"]
            and i["affrls_dq_mean"]["final_estimate_R_ohm"]<.1
            and i["affrls_eq21_literal"]["tail_dq_tracking_RMS_A"][1]<
                i["affrls_aligned"]["tail_dq_tracking_RMS_A"][1]
            and nom["tail_dq_tracking_RMS_A"]==i["idv_double_flux"]["tail_dq_tracking_RMS_A"],
            "Chen AFFRLS adverse/equivalence witness differs")
    return dict(report=r,result_sha=RESULT_SHA,code_sha=CODE_SHA,pdf_sha=c.PDF_SHA,
                canonical_code_sha=ENTRY_SHA)


def _table(headers,rows):
    out=["<table><thead><tr>"]
    out.extend(f"<th>{_h(h)}</th>" for h in headers)
    out.append("</tr></thead><tbody>")
    for row in rows:
        out.append("<tr>")
        out.extend(f"<td>{_h(f'{v:.7g}' if type(v) is float else v)}</td>" for v in row)
        out.append("</tr>")
    return "".join(out)+"</tbody></table>"


def _pair(v):
    return f"[{v[0]:.7g}, {v[1]:.7g}]"


def render_local_chen_idv_affrls_loop(projection):
    r=projection["report"]
    rows=r["cases"]
    s=r["source_tables"]
    out=['<div class="panel" data-local-evidence="selected-artifact-binding">',
         "<h4>Chen 2026 IDV-IMPVC-AFFRLS：原生增量电流环与因果辨识条件实验（现有论文）</h4>",
         f"<dl><dt>DOI</dt><dd>{_h(DOI)}</dd>",
         f"<dt>原始期刊 PDF SHA-256</dt><dd><code>{_h(projection['pdf_sha'])}</code></dd>",
         f"<dt>审核结果 SHA-256</dt><dd><code>{_h(projection['result_sha'])}</code></dd>",
         f"<dt>新实验代码 SHA-256</dt><dd><code>{_h(projection['code_sha'])}</code></dd>",
         f"<dt>既有几何代码 SHA-256</dt><dd><code>{_h(projection['canonical_code_sha'])}</code>"
         "</dd></dl>",
         "<p>正式期刊 PDF 23 页，CC BY 4.0，六个既有核心文件固定；保留既有几何、"
         "144 个单周期保持、源图数值面板，本节不是新增 DOI。源 24 V、5 极对、"
         "1500 rpm、0.5 N·m、66.67 µs，R=.17 Ω、L=.27 mH、磁链 .00735 Wb。"
         "固定机械速度，条件电流参考 0/+9.0703 A，无真实速度/负载闭环。</p>",
         "<h5>因果时标及条件 AFFRLS 参数</h5>",
         "<p>定义 V_j 为 i_j→i_(j+1) 的周期电压。源 Eq6 u(k)=V_(k−1)，"
         "两周期 Euler 差分要求 R/交叉耦合 Δi(k−1)，二阶差 Δi(k)−Δi(k−1)。"
         "字面 Eq21 的 R/耦合使用 Δi(k)，Eq24 则包含未来 Δi(k+1)，"
         "不能在当前时刻使用。保留因果重编号、Eq21 字面与晚一周期旧 y 配对；"
         "未在线调用未来 Eq24 行。实际 ADC/PWM 装载时标未知。</p>",
         "<p>按归一化 R/L 坐标做两行 block RLS，λmax=.995、λmin=.95、e0=.5 V、"
         "β=1、n=2、ξ=γ、P0=10 I、投影 [.2,4]。这些是条件选择，不是原作者 "
         "AFFRLS 已确认增益；零激励无参数移动，信息矩阵独立核对。"
         "物理双矢量顺序及相反顺序另列。</p>",
         "<h5>原生闭环端口数值（非源硬件纹波）</h5>",
         "<p>11×1500=16500 保持，43500 列出物理段、174000 RK4 子步、5991 ID 更新。"
         "独立精确保持最大差 4.9695e−9 A，Eq7 编译对照 1.4321e−14 V，"
         "信息形式更新差 3.5016e−13（归一化）。全部条件完成，50 A 数值守卫未触发。"
         "末段 500 个端点；采样转矩峰峰值不是原始连续纹波或实际 THD。</p>",
         _table(["分支","R/L倍数","磁链倍数","电压端口","反向驻留","更新数","投影数",
                 "λ范围","d/q 跟踪 RMS A","采样转矩峰峰 N·m","最终 R Ω","最终 L mH"],
                [(q["branch"],q["model_RL_multiplier"],q["model_flux_multiplier"],
                  q["voltage_epoch"],"是" if q["reverse_dwells"] else "否",
                  q["id_updates"],q["projected_updates"],
                  _pair(q["lambda_range"]) if q["lambda_range"] else "固定",
                  _pair(q["tail_dq_tracking_RMS_A"]),q["tail_sampled_torque_peak_to_peak_Nm"],
                  q["final_estimate_R_ohm"],q["final_estimate_L_H"]*1000) for q in rows]),
         "<p>双磁链乘数分支与条件初始先验一致，因此结果相同，不是实体磁链变化实验。"
         "字面 Eq21 的 q 跟踪比因果候选好，旧 y 配对发生 1193 投影且采样转矩"
         "峰峰值 .1824 N·m 大于未适配双 R/L 的 .1043 N·m。积分 dq 均值分支 "
         "R 估计仅 .06213 Ω，虽 d 跟踪 RMS 改善，辨识准确性不能由跟踪替代。</p>",
         "<h5>99 个离线估计：端口与时标严格分开</h5>",
         "<p>从真实假设 R/L/磁链与原生端点反算 Euler 等效电压，仅为不可部署 oracle。"
         "11 条真参数因果 oracle 残差最大 2.38e−15 V、均为秩 2。实际已施加"
         "静止均值起始角与积分 dq 均值非同一端口；离线未约束参数可为负，"
         "只保留诊断、不作为物理参数。固定源额定速度内无速度阶跃复现。</p>",
         _table(["分支","电压端口","回归行","秩","条件数","R Ω","L mH",
                 "真参数 RMS V","拟合 RMS V"],
                [(q["branch"],x["voltage_port"],x["regressor"],x["rank"],x["condition_number"],
                  x["estimate_R_ohm"],x["estimate_L_H"]*1000,x["true_parameter_RMS_V"],
                  x["fitted_RMS_V"]) for q in rows for x in q["offline_id"]]),
         "<p>名义 IDV 的 oracle 因果残差近零而字面 Eq21 为 .49980 V；"
         "实际起始角均值端口因果 .41665 V、字面 .15987 V，字面反而更小。"
         "Euler 近似与物理保持/电压时标误差可能被错误索引部分抵消，"
         "这不是作者公式错误的证明，也不能断言任意情况下因果候选更准确。</p>",
         "<h5>原作者 Table3 仿真与 Table4 硬件标签（非本次结果）</h5>",
         _table(["仿真","转矩纹波 N·m","q 纹波 A","A 相 THD %","d 纹波 A"],
                [(k,*v) for k,v in zip(("MPCC","MPVC"),s["table3_simulation"],strict=True)]),
         _table(["硬件条件","控制","转矩脉动 N·m","A 相 THD %","d 纹波 A"],
                s["table4_experimental"]),
         "<p>源表来自原始公开 PDF，未取得作者原始测量记录。源实际电压/电流采样"
         "及 AFFRLS 参数不全；原数据 0 行，无本项目硬件 THD 重建、完整作者闭环"
         "或科学/硬件验收。</p></div>"]
    return "".join(out)
