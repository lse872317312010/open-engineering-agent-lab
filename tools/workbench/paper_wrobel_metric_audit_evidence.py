"""Private Wrobel Table1/2 aggregate checks, independent of previous Fig7 evidence."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.3390/en18236113"
ENTRY = "benchmarks/wrobel_metric_audit.py"
CODE_SHA = "cd4eb11dcc16f789b73efc8fa2558ba9ce544d6ed1683fe8139c1bbf78f14444"
RESULT_SHA = "762f0c3f65cf5ccf7f09196fc2051628573386a1d879401f5ca6aebc4111bae7"
PDF_SHA = "8345b083462ffa8d2d33f2b5dea4b4e3c4914bb245d3b9cdd42b2bd6de342997"
ROW_SHA = "96dca425e3f13f538086b8ef7f76bb10ee8af46cb8ec9e6ffcdff798f2079472"
CATALOG_SHA = "580da4b9074c2033c97dde9980543790c8565be16610ac8daa9d6f9fbefc0b6f"
FIG7_SHA = "706da729c72b24e6ecd04a131ec0d7b5d084379cb392ae8b6edc163730dd92c4"
MODEL_SHA = "8d64e4c4723cd24da8b338c07c7c636d81169ec0f3eb3869395ffa024344679b"
TRANSCRIPTION_SHA = "a7db751b13e1cc503044c562422111e5da38074e2ae9e1e5588090f4dfe3373f"
ROOT = Path(__file__).resolve().parents[2]
PINS = {
    ENTRY: CODE_SHA,
    "benchmarks/wrobel_figure7.py": FIG7_SHA,
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/ir.py": "cd48428285886634162285207235cc74f1ee97beb807a164664359f28302f54b",
}
VARS = ("motor_speed", "load_speed", "shaft_torque", "electromagnetic_torque")
LABELS = dict(zip(VARS+("load_torque",), ("电机速度","负载速度","轴转矩","电磁转矩","负载转矩"),
                  strict=True))


def _bind(historical, catalog):
    require(type(historical) is dict and historical.get("doi") == DOI
            and historical.get("in_fixed_24") == 1 and historical.get("group") == "F"
            and document_hash(historical) == ROW_SHA, "canonical fixed24 Wrobel identity differs")
    require(type(catalog) is dict and catalog.get("doi") == DOI
            and catalog.get("intake_cohort") == "fixed24"
            and document_hash(catalog) == CATALOG_SHA,
            "canonical Wrobel Fig7 catalog row differs")


def _num(v):
    return type(v) in (int,float) and math.isfinite(v)


def _ratio(v):
    a,b = v["rounding_interval_percent"]
    c = v["recomputed_percent"]
    p = v["printed_percent"]
    require(all(_num(x) for x in (a,b,c,p,v["independent_gap_pp"]))
            and 0 < a <= c <= b and 0 <= v["independent_gap_pp"] < 1e-10
            and v["rounding_compatible"] is (max(a,p-.05) <= min(b,p+.05)),
            "Wrobel ratio rounding witness differs")


def _validate(r):
    require(r["paper_doi"] == DOI and r["source_pdf_sha256"] == PDF_SHA
            and r["source_pages"] == 13 and r["source_metric_pages"] == [8,9]
            and r["source_equation_page"] == 6 and r["source_raw_measurement_rows"] == 0
            and r["native_model_sha256"] == MODEL_SHA
            and r["source_transcription_sha256"] == TRANSCRIPTION_SHA
            and all(r[k] is False for k in ("source_fig4_5_simulation_run",
                                            "full_paper_acceptance","hardware_acceptance")),
            "Wrobel metric source or scope differs")
    a = r["source_table1"]
    b = r["source_table2"]
    require([(v["test"],v["variable"]) for v in a] == [
        (j,v) for j in (1,2,3) for v in VARS]
        and [v["variable"] for v in b] == [*VARS[:3],"load_torque"],
        "Wrobel original table inventory differs")
    bad1 = []
    for v in a:
        _ratio(v["single_vs_ideal"])
        _ratio(v["two_layer_vs_ideal"])
        require(v["single_vs_ideal"]["rounding_compatible"] is True
                and v["two_layer_vs_ideal"]["rounding_compatible"] is True
                and v["two_layer_strictly_better_over_rounding"] is (
                    v["two_layer_vs_single_percent"]<100)
                and v["two_layer_strictly_worse_over_rounding"] is (
                    v["two_layer_vs_single_percent"]>100),
                "Wrobel tracking comparison differs")
        if v["two_layer_strictly_worse_over_rounding"]:
            bad1.append((v["test"],v["variable"]))
    require(bad1==[(j,v) for j in (1,2) for v in (VARS[0],VARS[3])],
            "Wrobel table1 adverse cases differ")
    for v in b:
        ratio=v["single_vs_two_layer"]
        _ratio(ratio)
        expect=100-10000/ratio["recomputed_percent"]
        require(abs(v["error_reduction_percent"]-expect)<1e-10
                and v["error_reduction_percent"]>0, "Wrobel estimator improvement differs")
    bad=[v for v in b if not v["single_vs_two_layer"]["rounding_compatible"]]
    require(len(bad)==1 and bad[0]["variable"]=="load_speed"
            and bad[0]["single_vs_two_layer"]["printed_percent"]==212.1
            and abs(bad[0]["single_vs_two_layer"]["recomputed_percent"]-210.63829787234044)<1e-10
            and bad[0]["single_vs_two_layer"]["rounding_interval_percent"][1]<212.05
            and r["native_ratio_evaluations"]==28 and r["printed_ratio_rounding_compatible"]==27
            and r["table1_two_layer_better"]==8 and r["table1_two_layer_worse"]==4
            and r["table2_two_layer_better"]==4 and 0<=r["ratio_reference_max_pp"]<1e-10,
            "Wrobel source normalization negative differs")
    require(r["source_product_objective_cases"]==[0.,1.,0.]
            and r["source_one_sided_penalty_cases"]==[
                dict(shaft_torque_pu=x,printed_cost=max(x-1.5,0.),
                     symmetric_cost=max(abs(x)-1.5,0.)) for x in (-3.,-1.5,1.5,3.)]
            and r["eq22_all_three_weight_sum"]==1.
            and abs(r["eq22_prefix_index_weight_sum"]-13/6)<1e-12,
            "Wrobel source equation negatives differ")
    witness=r["signed_weight_sum_alone_cases"]
    require([v["k"] for v in witness]==list(range(11)), "Wrobel signed weight inventory differs")
    for v in witness:
        k=v["k"]
        require(abs(v["individual_error"]-.75**k)<1e-12
                and abs(v["signed_weighted_error"]-1.5**k)<1e-12
                and abs(v["convex_weighted_error"]-.75**k/6)<1e-12,
                "Wrobel synthetic signed-weight witness differs")
    return r


def load_wrobel_metric_projection(result_path,result_sha,source_pdf,historical_row,catalog_row):
    _bind(historical_row,catalog_row)
    require(result_sha==RESULT_SHA,"reviewed Wrobel metrics digest required")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(_digest(raw)==RESULT_SHA,"Wrobel reviewed metrics bytes differ")

    def unique(items):
        out={}
        for k,v in items:
            require(k not in out,"duplicate Wrobel metric JSON key")
            out[k]=v
        return out

    r=json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and
            (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==raw,
            "noncanonical Wrobel metrics aggregate")
    _validate(r)
    p=Path(source_pdf).absolute()
    pdf=_file(p.parent,p.name)
    require(pdf.stat().st_size==4145391 and _digest(pdf.read_bytes())==PDF_SHA,
            "Wrobel reviewed source PDF bytes differ")
    for name,digest in PINS.items():
        require(_digest(_file(ROOT,name).read_bytes())==digest,"Wrobel metric code differs")
    return dict(report=r,result_sha=RESULT_SHA,code_sha=CODE_SHA)


def render_local_wrobel_metric(p):
    r=p["report"]
    parts=[
        '<section class="local-paper-evidence" data-local-evidence="wrobel-metrics">',
        '<h4>Wróbel · 表1/2 原论文仿真指标及目标与权重公式的独立数值核对</h4>',
        '<p>精确13页出版PDF；页8–9的式24/26均有绝对值符号。'
        '这是源论文仿真汇总的算术核对，不是本项目已保留的Fig.7条件化闭环重放，'
        '不是作者Fig.4/5仿真或硬件数据重放。</p>',
        f'<p>源PDF <code>{PDF_SHA}</code><br>审核代码 <code>{CODE_SHA}</code><br>'
        f'原生模型 <code>{MODEL_SHA}</code><br>派生结果 <code>{RESULT_SHA}</code></p>',
        '<h5>表1：理想归一化 vs 双层相对单层比较</h5>',
        f'<p>28次OEAL原生比率计算与Decimal最大差 {r["ratio_reference_max_pp"]:.3e} 百分点；'
        '表1的24/24印刷比率与显示数值最近末位舍入区间相容。'
        '两种方法各自与理想MAE比较≠双层相对单层的改善率。'
        '双层相对单层8/12严格改善、4/12严格变差（在最近舍入假设下）。'
        '测试1/2各有电机速度和电磁转矩两个变差项，测试3四项均改善。</p>',
        '<table><thead><tr><th>试验</th><th>变量</th><th>双层/单层 (%)</th>'
        '<th>双层/理想 印刷(%)</th></tr></thead><tbody>',
    ]
    for v in r["source_table1"]:
        parts.append(f'<tr><td>{v["test"]}</td><td>{LABELS[v["variable"]]}</td>'
                     f'<td>{v["two_layer_vs_single_percent"]:.3f}</td>'
                     f'<td>{v["two_layer_vs_ideal"]["printed_percent"]:.1f}</td></tr>')
    parts += [
        '</tbody></table>',
        '<h5>表2：测试1的观测器估计MAE（四项均改善）</h5>',
        '<table><thead><tr><th>变量</th><th>估计MAE下降(%)</th><th>单层/双层'
        ' 印刷(%)</th><th>单层/双层 重算(%)</th><th>最近舍入范围(%)</th></tr></thead><tbody>',
    ]
    for v in r["source_table2"]:
        a=v["single_vs_two_layer"]
        lo,hi=a["rounding_interval_percent"]
        parts.append(f'<tr><td>{LABELS[v["variable"]]}</td><td>{v["error_reduction_percent"]:.3f}</td>'
                     f'<td>{a["printed_percent"]:.1f}</td><td>{a["recomputed_percent"]:.3f}</td>'
                     f'<td>{lo:.3f}–{hi:.3f}</td></tr>')
    parts += [
        '</tbody></table>',
        '<p>表2负载速度印刷212.1%，由显示数值重算210.638%，'
        '最近末位舍入最大211.928%，即使印刷比率±0.05个百分点也不相容。'
        '其他3项相容；合计27/28相容。仍可能是截断、未报告精度或不同数据处理，'
        '不推断作者错误。</p>',
        '<h5>条件数学反例（不是作者控制器实际轨迹）</h5>',
        '<p>式23a乘积目标在误差和(0,30)/(30,0)为0，(1,1)为1；单用乘积不保证'
        '各路误差最小。式23b按印刷单侧上界，在轴转矩−3、限值1.5 p.u.时罚项0，'
        '另设绝对值对称罚项1.5。原文双侧硬约束是另一机制，不推断真实违约。</p>',
        '<p>式22上标n可表示观测器总数或当前编号；原始权重[1,2,3]按全部三项归一和为1，'
        '按当前编号前缀归一为13/6，与式21不一致。按原文意图优先全部三项，保留字面歧义。</p>',
        '<p>假设任意随时间变化的有符号权重[2^k,1−2^k,0]，虽然和仍为1，'
        '个体误差0.75^k下降而合成1.5^k上升；k=10合成57.665，'
        '非负凸权重合成0.009386。仅说明权重和为1不足以证明有符号加权稳定，'
        '不是作者式20权重保护或实际实现。</p>',
        '<p>0行作者原始测量；未重放Fig.4/5或完整论文，不宣称硬件验收。</p>',
        '</section>',
    ]
    return "".join(parts)
