"""Private, source-locked numeric Gu virtual-vector aggregate."""
import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.3390/wevj17030145"
ROW_SHA = "b3174a2bfc26be7d7462c6da310f445ae5a25d3f3467a2c1b0b3cf0223e3b0b8"
MANIFEST_SHA = "60162262c537d6f807dbb035f759783f7318404d6e0cfe67bf3126ff19589f7e"
RESULT_SHA = "1f80334f2580cc3a026ccb030cd68e0640d040600dabda675f69f3857b4ccdaf"
CODE_SHA = "90cb1d307b566fa220da35169ef0097d91cbc6db9daac8b2bf8071028268cc72"
PDF_SHA = "37628f691b3573ad58e48a4de3340b75bacc5ad7fb9cf6592867d7771203358c"
TEXT_SHA = "6897aa1346c3c2007ff398b1f866221ab32ad6dfa0e5e1ef9737fcdd1dc4a67c"
ROOT = Path(__file__).resolve().parents[2]
ENTRY = "benchmarks/gu_virtual_vector_scope.py"
PINS = {
    "benchmarks/reproduce_hu_fscd.py":
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093",
    "src/oeal/models/__init__.py":
        "e2b59295bde93e12b922876d581058f3fa578d72234d1a7ee72aa74938fbe57d",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/current_control.py":
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2",
}


def validate(r):
    require(r["doi"] == DOI and r["source_sha256"] == PDF_SHA
            and r["source_text_pages9_15_sha256"] == TEXT_SHA
            and r["runner_sha256"] == CODE_SHA and r["core_sha256"] == PINS
            and r["original_scientific_acceptance"] is False
            and r["independent_hardware_acceptance"] is False,
            "Gu virtual-vector identity or acceptance differs")
    s = r["virtual_search"]
    require(s["physical_unique_vectors"] == 25 and s["references"] == 588
            and s["affine_identity_max_a"] < 1e-12
            and abs(s["literal_identity_max_a"]-.8) < 1e-12
            and abs(s["literal_even_voltage_error_v"]-100.) < 1e-10,
            "Gu virtual-vector geometric identity differs")
    cases=s["cases"]
    require([(a["literal"],a["conditional_q_weight_ratio"]) for a in cases] ==
            [(False,1.),(True,1.),(False,2.)]
            and [a["physical_argmin_misses"] for a in cases] == [0,138,142]
            and [a["partial_nonoptimal_ties"] for a in cases] == [0,48,0]
            and [a["source_equilibrium_argmin_misses"] for a in cases] == [0,12,14],
            "Gu search diagnostic counts differ")
    expected=[(270,102,150,60),(342,60,150,30),(480,34,64,4)]
    for a, c in zip(cases,expected,strict=True):
        z=a["counts"]
        require((z["selected"],z["argmin_tie"],z["sector_tie"],z["subsector_tie"]) == c
                and z["outside_hexagon"] == 6 and sum(z.values()) == 588
                and a["source_equilibrium_resolved"] == 36,
                "Gu strict tie and out-of-domain inventory differs")
    rows=r["native_virtual_holds"]
    require(len(rows)==108 and len([a for a in rows if len(a["label"])==2])==72
            and sum(len(a["patterns"]) for a in rows)==432
            and sum(x["segments"] for a in rows for x in a["patterns"])+108==1260
            and all(a["average_native_reference_max_a"]<1e-10 for a in rows)
            and all(x["native_reference_max_a"]<1e-10 for a in rows for x in a["patterns"]),
            "Gu native segment scope differs")
    two=[a["patterns"] for a in rows if len(a["label"])==2]
    require(all([x["pattern"] for x in a]==["symmetric","asymmetric_ab","asymmetric_ba"]
                for a in two)
            and all(abs(a[0]["endpoint_delta_torque_nm"]) < abs(x["endpoint_delta_torque_nm"])
                    for a in two for x in a[1:])
            and max(abs(a[0]["endpoint_delta_torque_nm"]) for a in two)>1e-7,
            "Gu mirrored hold endpoint evidence differs")
    require(len(r["source_scalars"])==7 and
            [x["thd_percent"] for x in r["source_scalars"]]==
            [10.83,9.81,10.48,12.98,6.22,6.43,6.07],
            "Gu source display scalar inventory differs")


def load_gu_virtual_projection(result_path,result_sha,pdf_path,row,manifest):
    require(type(row) is dict and document_hash(row)==ROW_SHA
            and type(manifest) is dict and document_hash(manifest)==MANIFEST_SHA,
            "canonical Gu virtual-vector catalog or manifest differs")
    require(result_sha==RESULT_SHA,"reviewed Gu virtual-vector result required")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(len(raw)==168029 and _digest(raw)==RESULT_SHA,"Gu aggregate bytes differ")
    r=json.loads(raw)
    require((json.dumps(r,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()==raw,
            "noncanonical Gu virtual-vector aggregate")
    validate(r)
    p=Path(pdf_path).absolute()
    require(p.is_file() and p.resolve()==p and p.stat().st_size==6282855,
            "missing, linked or changed Gu exact publisher PDF")
    pdf=p.read_bytes()
    require(len(pdf)==6282855 and pdf.startswith(b"%PDF-") and _digest(pdf)==PDF_SHA,
            "Gu publisher PDF identity differs")
    for rel,digest in (PINS|{ENTRY:CODE_SHA}).items():
        require(_digest(_file(ROOT,rel).read_bytes())==digest,"Gu runner/core identity differs")
    return r


def render_local_gu_virtual(r):
    validate(r)
    s=r["virtual_search"]
    rows=r["native_virtual_holds"]
    two=[a["patterns"] for a in rows if len(a["label"])==2]
    three=[a["patterns"] for a in rows if len(a["label"])==3]
    mx=max(max(a["average_native_reference_max_a"] for a in rows),
           max(x["native_reference_max_a"] for a in rows for x in a["patterns"]))
    sym=max(abs(a[0]["endpoint_delta_torque_nm"]) for a in two)
    span=max(max(x["endpoint_delta_torque_nm"] for x in a)-
             min(x["endpoint_delta_torque_nm"] for x in a) for a in three)
    parts=[
        '<section class="local-paper-evidence" data-local-evidence="gu-virtual-vector">',
        "<h4>Gu · 虚拟矢量几何搜索与条件原生分段保持</h4>",
        "<p>正式版第9–15页精确源锁定。补充既有 Fig.10/11 增益辨识，"
        "不改通用PDF摄取控制字符拒绝。此处只显示审阅后的数值汇总，不解码原图、"
        "不解析源文本或重跑仿真。</p>",
        f"<p>源PDF <code>{PDF_SHA}</code><br>运行器 <code>{CODE_SHA}</code><br>"
        f"派生汇总 <code>{RESULT_SHA}</code></p>",
        "<p>Fig.5：7个基础矢量（零重复开关字合并）+12个中点+6个重心=25个物理候选。"
        "Table 1/2严格排序，扇区三次、子集两次和虚拟矢量两次代价评估，"
        "与25项全枚举独立比较。588个参考实例含546个格点（共享边界重复）、"
        "36个条件平衡参考、6个六边形外拒绝。</p>",
        "<p>印刷式 xp(V2)=0.5[xp(V1)+xp(V3)] 与60°几何仿射关系 "
        "xp(V1)+xp(V3)−xp(V0) 不同；300V母线下电压等效差100V，"
        "条件 α=200 H⁻¹、Ts=40µs 的预测差0.8A。字面式向其余偶数矢量旋转推广"
        "只是条件解释，未推断作者程序。不同权重是诊断负例，非实际增益辨识。</p>",
        "<table><thead><tr><th>条件</th><th>单选/最小值并列</th>"
        "<th>扇区/子扇区并列拒绝</th><th>完全不匹配/部分非最优并列</th>"
        "<th>平衡参考不匹配/36</th></tr></thead><tbody>",
    ]
    for a,name in zip(s["cases"],("等权几何","字面公式等权","几何条件权重比2:1"),strict=True):
        z=a["counts"]
        parts.append(f'<tr><td>{name}</td><td>{z["selected"]}/{z["argmin_tie"]}</td>'
                     f'<td>{z["sector_tie"]}/{z["subsector_tie"]}</td>'
                     f'<td>{a["physical_argmin_misses"]}/{a["partial_nonoptimal_ties"]}</td>'
                     f'<td>{a["source_equilibrium_argmin_misses"]}/36</td></tr>')
    parts += [
        "</tbody></table><p>等权几何372个可判定条件零不匹配；字面402个中138个完全"
        "不匹配及48个部分非最优并列；权重比2:1在514个中142个完全不匹配。"
        "严格排序并列未擅定选择。完全不匹配=所有选中标签均非物理最优；"
        "部分并列=至少一个物理最优及至少一个非最优。不能据此认定论文错误。</p>",
        "<h5>条件原生固定转速分段保持</h5>",
        "<p>源Table 3 R=0.559Ω、Ld=Lq=4.35mH、ψ=0.2748Wb、p=4、300V，"
        "600 rpm/12 N·m、25 kHz（40µs）；条件id=0、iq=12/(1.5pψ)。"
        "六相位×18个虚拟矢量=108条件，432个序列端点+108平均电压端点，"
        "1260段原生保持。双矢量对称1/4、1/2、1/4和两种1/2不对称；"
        "三矢量全6种等长顺序，因为原文具体顺序未确认。</p>",
        f"<p>独立精确电气参考最大误差 {mx:.3g} A；72个双矢量条件下对称序列"
        f"终点转矩相对同平均电压的偏差均小于两种不对称，最大仍有 {sym:.3g} N·m，"
        f"不是精确为零。三矢量顺序最大端点转矩差 {span:.6f} N·m。"
        "恒速条件，不是原文积分转矩误差或实测纹波，未还原控制器与PWM采样时序。</p>",
        "<h5>原文 Fig.12–14 显示标签（未复现）</h5>",
        "<table><thead><tr><th>方法/增益 H⁻¹</th><th>THD %</th>"
        "<th>d轴纹波 A</th><th>q轴纹波 A</th></tr></thead><tbody>",
    ]
    for a in r["source_scalars"]:
        gain="自适应" if a["gain_per_h"] is None else str(a["gain_per_h"])
        parts.append(f'<tr><td>{a["method"]}/{gain}</td><td>{a["thd_percent"]:.2f}</td>'
                     f'<td>{a["id_ripple_a"]:.2f}</td><td>{a["iq_ripple_a"]:.2f}</td></tr>')
    parts += [
        "</tbody></table><p>图示THD和纹波标签仅独立记录，不从单周期端点重建。"
        "完整LESO、在线增益、两步预测控制器、原始采样及硬件未复现；"
        "无独立硬件验收或原论文全面验收。</p></section>",
    ]
    return "".join(parts)
