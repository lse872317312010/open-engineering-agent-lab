"""Local, derived-only Yu/Hao reversible metrology diagnostic panel."""

import json
import math
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = "10.1038/s41598-022-25683-4"
ENTRY = "benchmarks/frontier_yu_hao_rv_metrology.py"
MODULE = "benchmarks.frontier_yu_hao_rv_metrology"
CODE_SHA = "0a7ce67d109e3fc51bcd855903e5e271c6027e6a554c2dbc7297c7d2ef010b6f"
RESULT_SHA = "ea42e97c8462d7ac291d162bcb5ac1c15525606e041e6dfccc8c7c248b7fcb14"
TRANS_SHA = "3479d2c86d472a0c37e67fe6d40bd2ddf374da37203d9165c1aaee1ea022efc4"
MODEL_SHA = "1445f4c7004c0ea665fbf8421aa1080e9a652cac84fa32c42d543f0305923ae8"
TRACE_SHA = "9e62275e14a643b127077202fd030a077200e5b20c860cb36855092ac8057308"
ROOT = Path(__file__).resolve().parents[2]
PINS = {
    ENTRY: CODE_SHA,
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}


def _number(v):
    return type(v) in (int, float) and math.isfinite(v)


def _bind(row):
    entry = row.get("entrypoint")
    require(
        row.get("doi") == DOI and row.get("input_policy") == "bundled"
        and row.get("source_status") == "indexed_exact_text_transcription"
        and row.get("intake_cohort") == "frontier_dec30" and row.get("cohort_ref") is None
        and isinstance(entry, dict) and entry.get("path") == ENTRY
        and entry.get("module") == MODULE and entry.get("sha256") == CODE_SHA,
        "reviewed Yu/Hao canonical DOI or entrypoint differs",
    )


def _validate(r):
    require(
        r["paper_doi"] == DOI and r["source_status"]
        == "indexed primary online full text, no local original PDF bytes"
        and r["paper_source"] == "https://pmc.ncbi.nlm.nih.gov/articles/PMC9758195/pdf/#page=15"
        and r["vendor_source"] == ("https://www.nabtescoprecision.com/wp-content/uploads/2026/10/"
                                   "nabtesco_productguide_en.pdf#page=11")
        and r["vendor_detail"] == ("https://www.nabtesco.de/fileadmin/04_Service/05_Downloads/"
                                   "01_Produktkataloge/RV_Katalog_EN.pdf#page=101")
        and r["source_transcription_sha256"] == TRANS_SHA
        and r["model_description_sha256"] == MODEL_SHA
        and r["synthetic_trace_sha256"] == TRACE_SHA
        and r["table_paper_k1_Nm_per_arcsec"] == [15.51, 15.52, 15.50]
        and r["table_paper_k2_Nm_per_arcsec"] == [1.04, 1.06, 1.05]
        and r["vendor_outer_reference_Nm_per_arcsec"] == 1.8
        and r["vendor_rated_Nm"] == 412
        and math.isclose(r["apparent_outer_reference_ratio"], 15.51/1.8)
        and math.isclose(r["conditional_reconciliation_excess_subtracted_compliance_arcsec_per_Nm"],
                         1/1.8-1/15.51)
        and math.isclose(r["conditional_artifact_stiffness_Nm_per_arcsec"],
                         1/(1/1.8-1/15.51))
        and r["closed_loop_admission"] is False
        and r["original_scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Yu/Hao source or acceptance scope differs",
    )
    scenarios = r["scenarios"]
    expected = []
    for a in (.03, .1, .2):
        for branch in ("paper_repeat1", "paper_repeat2", "paper_repeat3",
                       "vendor_outer_sensitivity"):
            for fixture in ("linear", "piecewise"):
                for mode in ("ideal_calibration", "uncalibrated", "finite_artifact_hypothesis"):
                    if mode != "finite_artifact_hypothesis" or branch == "vendor_outer_sensitivity":
                        expected.append((a, branch, fixture, mode))
    require(len(scenarios) == len(expected) == 54
            and r["compiled_cases"] == 4428
            and _number(r["compiled_max_abs_error_arcsec"])
            and 0 <= r["compiled_max_abs_error_arcsec"] < 1e-10,
            "Yu/Hao generated comparison inventory differs")
    targets = {"paper_repeat1": 15.51, "paper_repeat2": 15.52, "paper_repeat3": 15.50,
               "vendor_outer_sensitivity": 1.8}
    for s, exp in zip(scenarios, expected, strict=True):
        k = s["apparent_outer_Nm_per_arcsec"]
        require(tuple(s[key] for key in ("alpha", "branch", "fixture", "mode")) == exp
                and _number(k) and k > 0, "Yu/Hao scenario identity differs")
        if s["mode"] == "ideal_calibration":
            require(k == targets[s["branch"]], "ideal correction differs")
        elif s["mode"] == "uncalibrated":
            require(k < targets[s["branch"]], "uncalibrated sign witness differs")
        else:
            require(k == 15.51, "conditional artifact witness differs")
    intervals = r["intervals"]
    frames = [f"input_divided_by_{n}" for n in (57,81,105,121,153)]
    frames.append("both_already_output_equivalent")
    labels = [(a, f, b) for a in (.03,.1,.2) for f in frames
              for b in ("paper_repeat1","vendor_outer")]
    keys = ("ls_angle_only_Nm_per_arcsec", "two_point_with_torque_bound_Nm_per_arcsec")
    require(len(intervals) == len(labels) == 36, "Yu/Hao interval inventory differs")
    for i, label in zip(intervals, labels, strict=True):
        a, frame, b = label
        eps = 3. if frame == "both_already_output_equivalent" else 2+1/int(frame.rsplit("_",1)[1])
        require((i["alpha"],i["frame"],i["branch"]) == (a,frame,b)
                and math.isclose(i["residual_endpoint_arcsec"], eps),
                "Yu/Hao conditional interval identity differs")
        for key in keys:
            lo, hi = i[key]
            require(_number(lo) and _number(hi) and 0 < lo < hi,
                    "Yu/Hao interval invalid")
    for a,b in zip(intervals[::2],intervals[1::2],strict=True):
        require(all(a[k][0] > b[k][1] for k in keys),
                "conditional known interval witness differs")
    return r


def load_yu_hao_rv_projection(result_path, result_sha, catalog_row):
    _bind(catalog_row)
    require(result_sha == RESULT_SHA, "reviewed Yu/Hao derived digest required")
    p = Path(result_path).absolute()
    raw = _file(p.parent,p.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Yu/Hao derived bytes differ")

    def unique(items):
        d = {}
        for key,value in items:
            require(key not in d, "duplicate Yu/Hao JSON key")
            d[key] = value
        return d

    r = json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and
            (json.dumps(r,indent=2,sort_keys=True,allow_nan=False)+"\n").encode() == raw,
            "noncanonical Yu/Hao result")
    _validate(r)
    for name,digest in PINS.items():
        require(_digest(_file(ROOT,name).read_bytes()) == digest,
                "reviewed Yu/Hao implementation bytes differ")
    return dict(report=r, result_sha=result_sha, code_sha=CODE_SHA)


def render_local_yu_hao_rv(p):
    r = p["report"]
    s = r["scenarios"]
    intervals = [i for i in r["intervals"] if i["frame"] in
                 ("input_divided_by_57", "both_already_output_equivalent")]
    selected = [i for i in intervals if i["frame"] == "both_already_output_equivalent"]
    key = "two_point_with_torque_bound_Nm_per_arcsec"
    scale = max(i[key][1] for i in selected)
    graph = [
        '<svg viewBox="0 0 650 235" role="img" aria-label="条件刚度区间，非实测">',
        '<text x="8" y="16" font-size="13">条件区间 · N·m/角秒（原输入残差均已换至输出端）</text>',
    ]
    for n,i in enumerate(selected):
        lo,hi=i[key]
        y=35+n*30
        name=("论文" if i["branch"]=="paper_repeat1" else "厂商")+f" α={i['alpha']*100:g}%"
        graph.append(
            f'<text x="8" y="{y+4}" font-size="11">{name}</text>'
            f'<line x1="{145+400*lo/scale:.3f}" x2="{145+400*hi/scale:.3f}" '
            f'y1="{y}" y2="{y}" stroke="#3577a5" stroke-width="7"/>'
            f'<text x="{150+400*hi/scale:.3f}" y="{y+4}" font-size="10">{lo:.2f}–{hi:.2f}</text>'
        )
    graph.append("</svg>")
    parts = [
        '<div class="panel" data-local-evidence="yu-hao-rv-derived">',
        "<h4>Yu/Hao 2022 · RV-40E 静态扭转计量：条件性区间审计</h4>",
        "<p>核对出版方全文索引、Table 1 / Eq.3/41/42/43 与 Nabtesco 官方参考表。"
        "未取得本地原始 PDF 字节或实际扭矩-角度数据，不声明 PDF 哈希或作者算法复现。"
        "以下不是实测刚度、动态仿真或硬件验收。</p>",
        f"<p>审核代码 <code>{_h(p['code_sha'])}</code><br>"
        f"派生结果 <code>{_h(p['result_sha'])}</code><br>"
        f"补偿模型 <code>{MODEL_SHA}</code><br>自编条件序列 <code>{TRACE_SHA}</code></p>",
        "<table><thead><tr><th>来源</th><th>外段 K₁ N·m/角秒</th>"
        "<th>内段 K₂ N·m/角秒</th></tr></thead><tbody>",
    ]
    for n,(k1,k2) in enumerate(zip(r["table_paper_k1_Nm_per_arcsec"],
                                    r["table_paper_k2_Nm_per_arcsec"],strict=True),1):
        parts.append(f"<tr><td>论文重复 {n}</td><td>{k1:.2f}</td><td>{k2:.2f}</td></tr>")
    parts += [
        "<tr><td>Nabtesco 外段参考</td><td>1.8（108 N·m/角分）</td><td>未比较</td></tr>"
        "</tbody></table>",
        f"<p>表值条件比 {r['apparent_outer_reference_ratio']:.6g} 倍。厂商 412 N·m"
        "额定值用于本条件模型；论文实际 α、试验端点和减速比未公开，不能确认是同一分段/"
        "样件/条件。理想准刚体校准件区分测量链扭转；±1″/±2″是该装置重新加载的残差，"
        "不是实际减速器绝对角度精度或统计不确定度。</p>",
        "<h5>仅比较可逆、静态的条件性拟合区间</h5>",
        "<p>α=3/10/20% 为假设；输入残差除以厂商候选减速比或按已输出等效处理。"
        "每端扭矩 ±2.2 N·m 为传感器和采集规格的算术敏感性界，非已校准误差预算。"
        "图示两点区间不属于论文原始最小二乘估计。</p>",
        "".join(graph),
        "<table><thead><tr><th>α</th><th>角度框架</th><th>分支</th><th>LS 角误差区间</th>"
        "<th>两点角/扭矩区间（N·m/角秒）</th></tr></thead><tbody>",
    ]
    for i in intervals:
        lo,hi=i["ls_angle_only_Nm_per_arcsec"]
        e1,e2=i[key]
        parts.append(
            f"<tr><td>{i['alpha']*100:g}%</td><td>{_h(i['frame'])}</td>"
            f"<td>{_h(i['branch'])}</td><td>{lo:.3f}–{hi:.3f}</td>"
            f"<td>{e1:.3f}–{e2:.3f}</td></tr>"
        )
    parts += [
        "</tbody></table>",
        f"<p>54 合成工况、4,428 次生成方程计算，独立有理数参考最大差 "
        f"{r['compiled_max_abs_error_arcsec']:.3e}″。两种合成仪器柔度仅共享约 450″/2000 N·m"
        "端点，不是图12 数字化或源校准曲线。省略正柔度补偿使估计偏软。例如 "
        f"α=3% 论文外段在合成线性夹具中为 {s[1]['apparent_outer_Nm_per_arcsec']:.4f}；"
        "有限校准件若被错误当刚体，会使扣除过多而偏硬。</p>",
        f"<p>若仅通过过补偿使 1.8 N·m/″ 变为15.51，需额外扣除 "
        f"{r['conditional_reconciliation_excess_subtracted_compliance_arcsec_per_Nm']:.6f}″/(N·m)，"
        f"等效校准件刚度 {r['conditional_artifact_stiffness_Nm_per_arcsec']:.6f} N·m/″。"
        "这是代数反例，不是作者装置实际刚度或差异原因。无真实负载曲线、滞回、"
        "B 样条/神经网络参数或实测不确定度，不能宣称论文或厂商错误。</p></div>",
    ]
    return "".join(parts)
