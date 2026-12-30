"""Private Chen derived PWM-aperture summary; no source or simulation rerun."""
import argparse
import collections
import json
import math
import os
from html import escape
from pathlib import Path

from benchmarks import chen_dclink_deadtime as source
from tools.workbench.paper_lc_evidence import _digest, _file, require

RESULT_SHA = "b568582cf6c3e7696e0552bc663088f90710ff8962d5049f0fee720bb4229563"
RECEIPT_SHA = "02c2f4a4a39d9973fb1f742b23e53ab3a6a79738fbad61195f120ef976e2085a"
ENTRY_SHA = "c308fd5a844e7dc8f7355e86a492e354953f4e27fe192e8db12d126881b42a78"
ROOT = Path(__file__).resolve().parents[2]


def _json(root, name, size, digest):
    raw = _file(root, name).read_bytes()
    require(len(raw) == size and _digest(raw) == digest, "Chen summary identity mismatch")
    obj = json.loads(raw)
    require(type(obj) is dict and source.encode(obj) == raw, "noncanonical Chen JSON")
    return obj


def _close(a,b):
    return math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-12)


def load_chen_dclink_deadtime_projection(root, receipt_sha=RECEIPT_SHA):
    require(receipt_sha == RECEIPT_SHA, "untrusted Chen receipt identity")
    root = Path(os.path.abspath(root))
    result = _json(root, "result.json", 820556, RESULT_SHA)
    receipt = _json(root, "receipt.json", 181, RECEIPT_SHA)
    entry = _file(ROOT, "benchmarks/chen_dclink_deadtime.py")
    require(Path(source.__file__).resolve() == entry
            and _digest(entry.read_bytes()) == result["entry_sha256"] == ENTRY_SHA
            and receipt == {"result_sha256":RESULT_SHA,"source_pdf_sha256":source.PDF_SHA}
            and result["native_pins"] == source.PINS
            and all(_digest(_file(ROOT,n).read_bytes()) == d for n,d in source.PINS.items()),
            "Chen native entry/core/receipt mismatch")
    audit = result["source_audit"]
    require(result["doi"] == source.DOI and result["source_pdf_sha256"] == source.PDF_SHA
            and result["source_license"] == "CC BY 4.0"
            and audit["raw_extract_sha256"] == source.EXTRACT_SHA
            and audit["typed_transcription_sha256"] == _digest(source.NOTE.encode())
            and audit["page_control_glyph_locations"] == [[8,1304,17],[8,1333,17],
                                                          [8,1342,16],[8,1391,16]]
            and audit["strict_import_rejection"]
            == "empty or invalid page text; no OCR or guess fallback"
            and all(result[k] is False for k in ("source_current_phase_and_threshold_known",
                    "source_dc_voltage_known","source_raw_hardware_available",
                    "original_numerical_reproduction","hardware_acceptance"))
            and result["source_reported_full_torque_max_error_pct"] == [1.89,2.04,1.99]
            and result["source_reported_full_torque_rpm"] == [500,1000,1800],
            "Chen source/science scope mismatch")
    tab = result["table_audit"]
    require(len(tab["table2"]) == 6 and len(tab["table4"]) == 36
            and _close(tab["eq13_power_vs_eq14_amplitude_scale_ratio"],math.sqrt(1.5)),
            "Chen source table inventory/scaling mismatch")
    t2 = []
    for n,v in enumerate(tab["table2"],1):
        require(v["geometric_sector"] == n and v["printed_nonnegative"] == (
            min(v["printed_dwell_s"])>=0), "Chen dwell negativity mismatch")
        t2.append([n,*[f"{x*1e6:.2f}" for x in v["printed_dwell_s"]],
                   "是" if v["printed_nonnegative"] else "否",
                   " / ".join(f"{x*1e6:.2f}" for x in v["native_unordered_active_dwell_s"]),
                   v["alternate_matching_table_code"][0]])
    require([r[-1] for r in t2] == [3,1,5,4,6,2]
            and sum(r[3]=="否" for r in t2) == 5,"Chen code-label ambiguity lost")
    t4 = []
    for j,current in enumerate(source.SIGN_CURRENTS):
        row = tab["table4"][j*6:(j+1)*6]
        expected = sum(abs(i) for i in current)
        for i,r in enumerate(row):
            coef=source.TABLE4[j][i]
            literal=2*math.copysign(1,coef)*current[abs(coef)-1]
            require(r["geometric_sector"]==i+1 and r["current_fixture_a"]==list(current)
                    and r["printed_error_coefficient_a"]==literal
                    and r["duty_loss_coefficient_a"]==expected
                    and r["absolute_magnitude_matches"]==(abs(literal)==expected),
                    "Chen Table4 fixed-current arithmetic mismatch")
        t4.append([str(current),expected,*[r["printed_error_coefficient_a"] for r in row],
                   sum(not r["absolute_magnitude_matches"] for r in row)])
    require(tab["table4_mismatch_count"] == sum(r[-1] for r in t4) == 26,
            "Chen Table4 mismatch count lost")
    conditions = [(rpm,80.,td) for rpm in (500,1000) for td in (0.,3e-6,6e-6)]
    conditions += [(1500,50.,3e-6),(1500,80.,3e-6),(1800,80.,3e-6),
                   (1000,10.,3e-6),(1000,-10.,3e-6)]
    expected = [(rpm,t,td,b) for rpm,t,td in conditions for b in
                ("uncompensated","source_precomp_reference","stale_sign")]
    cases = result["native_cases"]
    require([(r["rpm"],r["torque_nm"],r["deadtime_s"],r["branch"]) for r in cases]==expected,
            "Chen native condition inventory mismatch")
    whole=collections.Counter()
    rows,refs=[],[]
    events=0
    valid_total=0
    power=0.
    keys=("reference_start_error_a","precomp_reference_mid_error_a",
          "wrong_compensated_port_mid_error_a","effective_duty_mid_error_a")
    for c in cases:
        trials=c["trials"]
        completed=[r for r in trials if r["status"]=="complete"]
        valid=[r for r in completed if r["fixed_sign_valid_at_nodes"]]
        require(len(trials)==36 and len(completed)==c["complete"]
                and len(valid)==c["fixed_sign_valid"]
                and len(completed)-len(valid)==c["crossing_nodes"],"Chen admission count mismatch")
        whole.update(r["status"] for r in trials)
        valid_total+=len(valid)
        events+=sum(r["events"] for r in completed)
        refs.extend(r for r in completed if r["independent_augmented_charge_error_a"] is not None)
        power=max(power,max((r["native_switch_ac_charge_max_parity_as"]
                             for r in completed),default=0))
        rm=c["valid_error_rmse_a"]
        for k in keys:
            expected=math.sqrt(math.fsum(r[k]**2 for r in valid)/len(valid)) if valid else None
            require((rm[k] is None and expected is None) or
                    (rm[k] is not None and expected is not None and _close(rm[k],expected)),
                    "Chen aggregate native RMS mismatch")
        rel=max((abs(r["relative_mid_error_if_abs_idc_ge_1a_pct"]) for r in valid
                 if r["relative_mid_error_if_abs_idc_ge_1a_pct"] is not None),default=None)
        require(rel==c["valid_max_relative_pct_abs_idc_ge_1a"],"Chen relative denominator mismatch")
        rows.append([c["rpm"],c["torque_nm"],f"{c['deadtime_s']*1e6:.0f}",c["branch"],
                     c["complete"],c["fixed_sign_valid"],c["crossing_nodes"],36-c["complete"],
                     *[f"{rm[k]:.6f}" if rm[k] is not None else "未执行" for k in keys]])
    require(whole=={"complete":972,"conditional_linear_voltage_exceeded":216}
            and valid_total==846 and events==7776 and len(refs)==81,
            "Chen complete/rejected/native reference inventory mismatch")
    charge=max(r["independent_augmented_charge_error_a"] for r in refs)
    state=max(r["independent_augmented_state_error"] for r in refs)
    require(charge<1e-4 and state<1e-6 and power<1e-10,"Chen independent parity bounds mismatch")
    return {"t2":t2,"t4":t4,"rows":rows,"parity":[charge,state,power],
            "reported":list(zip(result["source_reported_full_torque_rpm"],
                                result["source_reported_full_torque_max_error_pct"],strict=True))}


def _table(headers,rows):
    def cells(tag,values):
        return "".join(f"<{tag}>{escape(str(v))}</{tag}>" for v in values)
    return ("<div style='overflow-x:auto'><table><thead><tr>"+cells("th",headers)
            +"</tr></thead><tbody>"+"".join("<tr>"+cells("td",row)+"</tr>" for row in rows)
            +"</tbody></table></div>")


def render_local_chen_dclink_deadtime(view):
    t2=_table(["几何扇区","印刷T4 µs","印刷T6 µs","非负","原生无序驻留 µs","候选表代码"],
              view["t2"])
    t4=_table(["电流例 A","Σ|i| A","I","II","III","IV","V","VI","绝对值不符数"],view["t4"])
    runs=_table(["rpm","Nm","Td µs","分支","完成","固定符号有效","跨零节点","电压拒绝",
                 "起点RMS A","补偿前参考中点RMS A","错误补偿后中点RMS A",
                 "实际占空中点RMS A"],view["rows"])
    reported=_table(["rpm","作者报告满转矩最大误差(%)"],view["reported"])
    charge,state,power=view["parity"]
    return f"""<section id="local-chen-dclink-deadtime" class="local-paper-evidence">
<h2>Chen 2026：直流母线电流估计的死区、取样时刻与电压端口</h2>
<p>DOI {source.DOI}，Chen/Zhang/Hong，CC BY 4.0。原始PDF第8页四个控制字形导致严格提取拒绝，
单独视觉核对 Eq8/Eq15 并编译转录；未默默清洗原文。
<strong>不是完整闭环、作者原始数据复现或硬件验证。</strong></p>
<h3>源公式核验与扇区代码歧义</h3>
<p>Eq8使用归一化载波比较阈值（1−上管占空），平衡三相时与上管占空点积等价。
固定电流符号、未夹限脉冲时，Eq11的独立占空损失恒等式为 Td/Ts×Σ|iabc|。
Eq13功率不变与Eq14幅值不变坐标比例为√(3/2)=1.224745；不能无条件混用。
按Fig3几何扇区中点，表2五个印刷列出现负驻留，另一组候选表代码只匹配无序驻留长度，
不确认实际有效矢量分配，也不改写原论文。</p>{t2}
<p>下表为表4的原印刷系数，省略共同Td/Ts。与平衡固定符号占空损失绝对值相比，36项中26项不符，
单纯重新排列列也不改变总数。条件约定仍待确认，不推断作者错误。</p>{t4}
<h3>原生单周期实验：采样与估计端口</h3>
<p>源参数 R=.02Ω、Ld=9.8mH、Lq=21.9mH、磁链.1Wb、4极对、J=.0002kg·m²、5kHz，
Td=0/3/6µs。610V是论文额定电压，不是已知DC母线；这里仅作工程母线假设。
工程id选择−46.7/−36.5/0A，iq由转矩方程确定。各工况36个独立电角度单周期，
非速度/电流PI闭环轨迹。972次完成、7776个实际原生驻留区间，846次固定符号节点有效，
126次跨零节点保留诊断但排除固定符号指标，216次工程电压圆超限拒绝。
这不是作者高转速全转矩工况全局不可达的证明。</p>
<p>uncompensated=不补偿；source_precomp_reference=Eq15补偿PWM、估计使用补偿前参考；
stale_sign=用前一采样时刻极性。并列保留起始电流、正确补偿前中点、错误补偿后中点、
实际占空中点估计的RMS；全部仅含固定符号节点有效试验。</p>{runs}
<p>81个独立高分辨增广积分核查：母线平均电流最大差{charge:.3e}A、状态最大差{state:.3e}、
开关电流与AC功率电荷最大差{power:.3e}A·s。有限节点符号检查不证明连续时间符号不变；
冻结二极管极性及未建模的开关损耗/电容电流仍是限制。只展示实际结果聚合，未嵌原始波形。</p>
<h3>论文报告值（上下文）</h3>{reported}
<p>原作者相位/阈值、采样时刻、弱磁控制轨迹、真实DC电压及原硬件数据未知；论文相对误差与
本工程的固定条件和|I_dc|≥1A分母保护不可直接比较。未宣称独立硬件或作者原始结果验收。</p>
<p><small>PDF SHA-256：{source.PDF_SHA}<br>原提取 SHA-256：{source.EXTRACT_SHA}<br>
结果 SHA-256：{RESULT_SHA}<br>收据 SHA-256：{RECEIPT_SHA}</small></p></section>"""


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    args=p.parse_args()
    html=render_local_chen_dclink_deadtime(load_chen_dclink_deadtime_projection(args.root))
    with args.out.open("x",encoding="utf-8") as f:
        f.write("<!doctype html><html lang='zh-CN'><meta charset='utf-8'>"
                "<meta name='viewport' content='width=device-width,initial-scale=1'>"
                "<title>Chen 本地证据</title><style>body{font:16px system-ui;"
                "max-width:1100px;margin:auto;padding:1rem}table{border-collapse:collapse;"
                "margin:1rem 0}th,td{border:1px solid #ccc;padding:.4rem}th{background:#eee}"
                "small{overflow-wrap:anywhere}</style><body>"+html+"</body></html>")


if __name__=="__main__":
    main()
