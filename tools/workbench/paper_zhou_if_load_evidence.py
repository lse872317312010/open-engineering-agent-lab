"""Private Zhou Table10 and conditional I/F model aggregate; no source replay."""
import hashlib
import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.3390/electronics15194502"
ROW_SHA = "b7a09082804a076e26aeba5722373340d3b3c27b4ef5cf851a8658783d17a39d"
MANIFEST_SHA = "737acfaf48ceccf19e0e81185c19b572d798d518845f93812485719873c6516c"
RESULT_SHA = "de882e8ae3d0f8d751fed8cebdf19388e74104e3d389a7432f224b04785efce7"
CODE_SHA = "7d34dd436026f1f78a576ad1a45726c9b6bc9698eaee80e04ff37c24183dcaa2"
PDF_SHA = "5976879ea5eb7824f5660a9194b067a6e913576ea6932af3377073cd851e99e2"
ROOT = Path(__file__).resolve().parents[2]
ENTRY = "benchmarks/zhou_if_load_scope.py"
PINS = {
    "src/oeal/current_control.py":
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2",
    "src/oeal/models/__init__.py":
        "e2b59295bde93e12b922876d581058f3fa578d72234d1a7ee72aa74938fbe57d",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
TEXT_SHA = {
    "12-16": "22e1a19579b8330637425e766e9f745ab2e39cc7d9663852baedf792e709b530",
    "30-30": "503157ace6f914678d7bc9c4a33dc73bc93c25229fffceae688eac1478123f9d",
    "38-39": "c9e78bcadb61e588a634d49967162a2bdd5e885202a69d98527ac7021dcc76dc",
}


def validate(r):
    require(r["doi"]==DOI and r["source_sha256"]==PDF_SHA
            and r["source"]["strict_source_refusal"]=="empty or oversized input"
            and r["source"]["text_page_sha256"]==TEXT_SHA
            and r["runner_sha256"]==CODE_SHA and r["core_sha256"]==PINS
            and r["original_scientific_acceptance"] is False
            and r["independent_hardware_acceptance"] is False,
            "Zhou I/F source/runner/acceptance identity differs")
    s=r["source_parameters"]
    require(s["period_s"]==.0001 and s["max_ref_rpm"]==450 and s["current_limit_a"]==15
            and s["bus_v"]==24 and s["pole_pairs"]==5,
            "Zhou I/F source condition differs")
    rows=r["table10"]
    require([(a["method"],a["load_from_nm"],a["load_to_nm"]) for a in rows]==
            [(m,i,j) for m in ("conventional","proposed") for i,j in
             ((.2,.4),(.4,.6),(.6,.4))], "Zhou Table10 source row differs")
    pair=rows[4]["conditional_pairs"][1]
    require(pair["display_dq_a"]==[13.6,10.3] and pair["paired_norm_interval_a"][0]>15
            and pair["conditional_peak_cap_excluded"] is True
            and pair["rms_cap_as_peak_includes"] is True
            and pair["conditional_rotor_q_torque_below_demand"] is True,
            "Zhou Table10 conditional norm/torque interpretation differs")
    c=r["coordinate"]
    require(c["cases"]==36 and c["max_coordinate_a"]<1e-12 and c["max_torque_nm"]<1e-12,
            "Zhou virtual/rotor coordinate identity differs")
    b=r["ideal_current_barriers"]
    require(len(b)==9 and sum(a["status"]=="missing_old_or_new_stable_equilibrium" for a in b)==2
            and b[0]["effective_potential_gap_nm_rad"]<0
            and b[3]["effective_potential_gap_nm_rad"]>0
            and b[4]["effective_potential_gap_nm_rad"]<0
            and b[6]["effective_potential_gap_nm_rad"]<0,
            "Zhou conditional ideal barrier diagnostic differs")
    n=r["native"]
    require([a["mode"] for a in n]==["fixed10","fixed15","oracle"]
            and [a["accepted_ticks"] for a in n]==[20525,40608,20534]
            and sum(a["reference_local_checks"] for a in n)==847
            and all(a["status"]=="conditional_unwrapped_phase_slip" for a in n)
            and all(a["voltage_clips"]==0 for a in n)
            and all(a["max_reference_virtual_current_diff_a"]<1e-6 for a in n)
            and n[1]["actual_over_cap_ticks"]==20131
            and n[1]["actual_over_cap_1pct_ticks"]==1388
            and n[1]["peak_actual_current_a"]>19.,
            "Zhou native load-step/cap/phase-slip evidence differs")


def load_zhou_if_load_projection(result_path,result_sha,pdf_path,row,manifest):
    require(type(row) is dict and document_hash(row)==ROW_SHA
            and type(manifest) is dict and document_hash(manifest)==MANIFEST_SHA,
            "canonical Zhou I/F catalog or raw manifest differs")
    require(result_sha==RESULT_SHA,"reviewed Zhou I/F result required")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(len(raw)==24058 and _digest(raw)==RESULT_SHA,"Zhou I/F aggregate bytes differ")
    r=json.loads(raw)
    require((json.dumps(r,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()==raw,
            "noncanonical Zhou I/F result")
    validate(r)
    # Exact oversized PDF hash only; do not decode/ingest or relax the cap.
    p=Path(pdf_path).absolute()
    require(p.is_file() and p.resolve()==p and p.stat().st_size==74978292,
            "missing, linked or changed Zhou oversized VOR PDF")
    h=hashlib.sha256()
    size=0
    with p.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            if size==0:
                require(chunk.startswith(b"%PDF-"),"Zhou VOR PDF header differs")
            size+=len(chunk)
            require(size<=74978292,"Zhou VOR PDF size differs")
            h.update(chunk)
    require(size==74978292 and h.hexdigest()==PDF_SHA,"Zhou VOR PDF identity differs")
    for rel,digest in (PINS|{ENTRY:CODE_SHA}).items():
        require(_digest(_file(ROOT,rel).read_bytes())==digest,
                "Zhou I/F runner/core identity differs")
    return r


def render_local_zhou_if_load(r):
    validate(r)
    parts=[
        '<section class="local-paper-evidence" data-local-evidence="zhou-if-load">',
        "<h4>Zhou · 低速 I/F 表10与条件原生负载阶跃</h4>",
        "<p>精确CC BY出版版74,978,292B；通用摄取大小拒绝仍保留，"
        "本次仅核对PDF/派生汇总/代码哈希。旧固定1200rpm磁链观测器证据独立；"
        "不解析PDF、重跑科学实验或嵌入源图/波形。</p>",
        f"<p>源PDF <code>{PDF_SHA}</code><br>运行器 <code>{CODE_SHA}</code><br>"
        f"结果汇总 <code>{RESULT_SHA}</code></p>",
        "<p>原文Table10共同限制15A、初始iq*=10A、id*=0、最大虚拟参考450rpm；"
        "0.2→0.4Nm@2s→0.6Nm@4s→0.4Nm@6s。文字另述常规15A设定，"
        "未确认实际调节轨迹。若成对显示d/q是同拍幅值不变坐标，13.6/10.3A"
        "量合成17.060A，[16.990,17.130]A（每轴±0.05A显示舍入），排除条件15A峰值；"
        "15A RMS换算峰值则可容纳。若是真转子q分量，10.3A对应.455775Nm，"
        "低于条件450rpm含粘性负载需求.600471Nm；虚拟坐标、幅值定义与同时性未确认，"
        "不能据此认定作者真实超流或论文错误。</p>",
        "<h5>Table10原文标签（并非复算实验）</h5>",
        "<table><thead><tr><th>方法</th><th>负载变化 Nm</th>"
        "<th>超调 rpm/恢复 s</th><th>前后d/q A</th></tr></thead><tbody>",
    ]
    for a in r["table10"]:
        method="常规" if a["method"]=="conventional" else "提出"
        pairs=a["conditional_pairs"]
        vals="失步" if a["source_lost_sync"] else (
            f'{a["source_speed_overshoot_rpm"]}/{a["source_settling_s"]:.2f}')
        pairtext="—" if not pairs else "→".join(
            f'{p["display_dq_a"][0]:.1f}/{p["display_dq_a"][1]:.1f}' for p in pairs)
        parts.append(f'<tr><td>{method}</td><td>{a["load_from_nm"]:.1f}→'
                     f'{a["load_to_nm"]:.1f}</td><td>{vals}</td><td>{pairtext}</td></tr>')
    parts += [
        "</tbody></table>",
        "<h5>条件原生虚拟坐标 I/F 物理负载阶跃</h5>",
        "<p>Table5 R=.035Ω、Ld=Lq=.085mH、ψ=.0059Wb、p=5、J=0.0001kg·m²、"
        "B=0.00001Nm·s/rad，24V，100µs、PI .22/90.55按条件SI。"
        "虚拟参考固定450rpm、原生机械转速自由变化；静止坐标电压一周期保持，"
        "初始假设稳定同步平衡。固定10A/15A和真负载预言机 max(10,(TL+Bω)/(Kt·0.9))"
        "三者共用15A参考限幅，不是作者Kc/Kω/HPF/LPF或实际自适应轨迹。"
        "同一实际施加电压的局部独立Eq34虚拟坐标高细分参考，不是独立控制器重跑。</p>",
        "<table><thead><tr><th>分支</th><th>有效周期</th><th>条件相位滑移 s</th>"
        "<th>电流峰 A</th><th>实际&gt;15A / &gt;15.15A 拍</th></tr></thead><tbody>",
    ]
    for a in r["native"]:
        parts.append(f'<tr><td>{a["mode"]}</td><td>{a["accepted_ticks"]}</td>'
                     f'<td>{a["first_unwrapped_phase_slip_s"]:.4f}</td>'
                     f'<td>{a["peak_actual_current_a"]:.4f}</td>'
                     f'<td>{a["actual_over_cap_ticks"]}/{a["actual_over_cap_1pct_ticks"]}</td></tr>')
    parts += [
        "</tbody></table><p>81,667有效原生保持、847次独立局部参考核验，"
        "最大电流差4.78e−8 A、ωe差2.77e−7 rad/s、功率角差3.85e−10rad，"
        "均无电压限幅。15A是指令边界，未抑制物理状态；"
        "超限首阈值实际&gt;15A+1e−8，后一阈值代表1%灵敏度。"
        "展开功率角偏离初态±2π是本实验的相位滑移停止条件，非作者失步检测标准；"
        "所有三分支均触发，之后源负载步骤未观察，不虚构完成。"
        "固定15A在.4Nm段的条件±2%持续进入为0.6101s，"
        "不能作为源恢复时间比较（判据未知）。</p>",
        "<h5>独立理想电流降阶功率角势垒</h5>",
        "<p>Eq35理想电流、转速参考固定、旧静态平衡起步；"
        "势垒正=该降阶系统能量低于前向鞍点（非实际闭环保证），"
        "负值不能单独证明失步。后续理论工况不等于已执行原生观察。</p>",
        "<table><thead><tr><th>分支</th><th>负载变化 Nm</th>"
        "<th>条件势垒 Nm·rad</th></tr></thead><tbody>",
    ]
    for b in r["ideal_current_barriers"]:
        metric=("稳态不存在" if b["status"]!="conditional_ideal_current_barrier" else
                f'{b["effective_potential_gap_nm_rad"]:+.6f}')
        parts.append(f'<tr><td>{b["mode"]}</td><td>{b["old_load_nm"]:.1f}→'
                     f'{b["new_load_nm"]:.1f}</td><td>{metric}</td></tr>')
    parts += [
        "</tbody></table><p>本案例保留原生负结果和源显示约定不确定性；"
        "未复现作者频率/电流补偿、真实同步能力、原始控制信号或独立硬件。"
        "不改原有科学验收状态。</p></section>",
    ]
    return "".join(parts)
