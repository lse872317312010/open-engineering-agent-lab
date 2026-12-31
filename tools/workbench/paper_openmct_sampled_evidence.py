"""Private source-transcription sampled-model adjunct; no raw logs or replay."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1016/j.dib.2026.113274"
ROW_SHA = "224ef7678e8be80d0931cef469877b1c625b76b35ae8b26f1a5e716209f7d685"
MANIFEST_SHA = "2c1fe2ef0a3540d0633e87dce28228e6b4e31336383b69eb36da9e21b70a8b5d"
RESULT_SHA = "e21550003ad16bcbc75be5f33b9f42442d2cacc16523ffa16f7318349fb033ae"
CODE_SHA = "4296552a1498061ee003f61adfce51bf7d30f8f0852da4c55b8383c4791dcf7e"
ENTRY = "benchmarks/openmct_sampled_scope.py"
SOURCE = "benchmarks/openmct_sampled_scope.md"
SOURCE_SHA = "0f781e16c6dfc24b600da04fbbc30c8573b62836b1ee0e1edaea42665fa49930"
PINS = {
    SOURCE: SOURCE_SHA,
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/multiphysics.py":
        "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
}


def validate(r):
    require(
        r["doi"] == DOI
        and r["source_kind"] == "indexed_published_full_text_numerical_transcription"
        and r["source_transcription_sha256"] == SOURCE_SHA
        and r["runner_sha256"] == CODE_SHA
        and r["code_pins"] == PINS
        and r["runtime"] == {"python":"3.12.16","numpy":"2.3.5"}
        and r["source_reported_cadence_count"] == 14
        and r["stored_clock_resolution_ms"] == .001
        and r["chirp_clock_resolution_ms"] == 1
        and r["raw_rows_read"] == 0
        and all(r[k] is False for k in (
            "source_original_binary_verified","source_raw_logs_recovered",
            "source_actual_sample_clock_verified","source_hardware_reproduced",
            "source_measured_comparison_verified","scientific_acceptance","independent_hardware",
        )),
        "OpenMCT source-transcription scope differs",
    )
    rows=r["results"]
    modes=("matched","extra_hold","feedback_sign")
    expected=[
        ("table6_pi",None,ts,False,mode)
        for ts in (.005,.01,.02,.05) for mode in modes
    ]+[("table6_wrong_ID_clock_gain",None,.005,False,"matched")]+[
        ("table7",name,.02,printed,mode)
        for name in ("A","B","C") for printed in (False,True) for mode in modes
    ]
    require(
        [(x["family"],x.get("source_case"),x["period_s"],
          x["printed_rounded_plant"],x["mode"]) for x in rows] == expected
        and r["cases"]==len(rows)==31
        and r["complete"]==sum(x["status"]=="complete" for x in rows)==25
        and sum(x["status"]=="linear_guard" for x in rows)==6
        and r["native_compiler_holds"]==sum(x["holds"] for x in rows)==5220
        and r["normalized_scalar_rk4_substeps"]==sum(x["rk4_substeps"] for x in rows)==128640
        and r["exact_rounds_to_printed"]==[True,True]
        and r["printed_table7_ZOH"]==[.63929,.41263],
        "OpenMCT condition inventory differs",
    )
    for x in rows:
        if x["status"]=="linear_guard":
            require(x["holds"]==x["rk4_substeps"]==0 and x["pole_radius"]>=1.,
                    "OpenMCT guard differs")
        else:
            require(x["pole_radius"]<1. and x["independent_matrix_error"]<1e-10
                    and (x["same_hold_rk4_error"] is None and x["rk4_substeps"]==0
                         if x["printed_rounded_plant"] else
                         x["same_hold_rk4_error"]<1e-7 and x["rk4_substeps"]==32*x["holds"]),
                    "OpenMCT same-hold agreement differs")
    def select(name,mode):
        return next(x for x in rows if x.get("source_case")==name
                    and x["mode"]==mode and not x["printed_rounded_plant"])
    require(
        select("B","extra_hold")["normalized_overshoot_percent"]>
        select("B","matched")["normalized_overshoot_percent"]
        and select("A","feedback_sign")["normalized_final"]<.05
        and select("B","feedback_sign")["normalized_final"]<.15
        and select("C","feedback_sign")["status"]=="linear_guard",
        "OpenMCT negative tracking cases differ",
    )
    return r


def load_openmct_sampled_projection(result_path,result_sha,catalog_row,manifest_row):
    require(type(catalog_row) is dict and document_hash(catalog_row)==ROW_SHA
            and type(manifest_row) is dict and document_hash(manifest_row)==MANIFEST_SHA,
            "canonical blocked OpenMCT row differs")
    require(result_sha==RESULT_SHA,"reviewed OpenMCT aggregate required")
    path=Path(result_path).absolute()
    raw=_file(path.parent,path.name).read_bytes()
    require(len(raw)==31940 and _digest(raw)==RESULT_SHA,"OpenMCT result bytes differ")
    r=json.loads(raw)
    require((json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==raw,
            "OpenMCT noncanonical aggregate")
    for rel,expected in (PINS|{ENTRY:CODE_SHA}).items():
        require(_digest(_file(ROOT,rel).read_bytes())==expected,
                "OpenMCT source transcription or code identity differs")
    return validate(r)


def render_local_openmct_sampled(r):
    validate(r)
    out=[
        '<section class="local-paper-evidence" data-local-evidence="openmct-sampled-control">',
        "<h4>OpenMCT · Table6/7 有刷直流电机采样控制数学与反例</h4>",
        "<p>已核对DOI对应出版社及PMC索引原文数值，"
        "本地为独立数值转写，非原论文PDF或HTML字节身份。"
        "Mendeley V2数据许可CC BY 4.0，14份实际日志尚未取得，本地读取0原始行。"
        "原目录仍metadata-only/blocked，无实验入口授权变更。"
        "这是有刷DC电机辨识模型，非CREATOR或PMSM。</p>",
        f"<p>转写 <code>{SOURCE_SHA}</code><br>运行器 <code>{CODE_SHA}</code><br>"
        f"冻结聚合 <code>{RESULT_SHA}</code></p>",
        "<p>Table6四组一阶G(s)/PI梯形积分；Table7 20ms三组已实现z⁻¹系数。"
        "精确ZOH a=.639288141868 / b=.412633725954，均四舍五入为.63929/.41263。"
        "用条件归一化单位阶跃，当前指令保持、额外一拍、错误反馈符号分离。"
        "未知单位尺度、实际饱和、固件采集与发出时刻；"
        "原文约.3s仅仿真设计目标，非实测响应保证。原文Table3/§4中14次记录DT_ms分辨率.001ms，扫频记录1ms；表中存档间隔标准差0不证明亚分辨率物理抖动为0。</p>",
        "<p>31个工况，25完成/6谱半径守卫，5,220次已审核OEAL编译递推保持，"
        "128,640个连续一阶归一化RK4子步。打印离散模型仅代数无连续积分。"
        "独立矩阵差≤1.56e−15；相同保持输入独立累计标量积分差≤6.71e−10。"
        "本次仅核对转写/代码/既有聚合身份，不重跑算法或原始实验。</p>",
        "<table><thead><tr><th>原表/分支</th><th>周期ms</th><th>保持/符号</th>"
        "<th>精确/打印</th><th>极点半径</th><th>保持数</th><th>峰超调%</th>"
        "<th>3s有限后缀2%时间s</th><th>终值</th></tr></thead><tbody>",
    ]
    labels={"matched":"条件当拍","extra_hold":"额外一拍","feedback_sign":"错误反馈符号"}
    for x in r["results"]:
        family=x["family"]
        if family=="table6_pi":
            name="Table6 PI"
        elif family=="table6_wrong_ID_clock_gain":
            name="Table6 错用2ms辨识时钟"
        else:
            name="Table7 "+x["source_case"]
        def fmt(k,row=x):
            v=row.get(k)
            return "—" if v is None else f"{v:.6g}"
        out.append(
            f"<tr><td>{name}</td><td>{1000*x['period_s']:g}</td><td>{labels[x['mode']]}</td>"
            f"<td>{'打印' if x['printed_rounded_plant'] else '精确ZOH'}</td>"
            f"<td>{x['pole_radius']:.6g}</td><td>{x['holds']}</td>"
            f"<td>{fmt('normalized_overshoot_percent')}</td>"
            f"<td>{fmt('normalized_2pct_finite_3s_suffix_s')}</td><td>{fmt('normalized_final')}</td></tr>"
        )
    out += [
        "</tbody></table>",
        "<p>同样5ms执行、误把2ms辨识周期用于积分，3s有限后缀2%时间.29→.865s。"
        "50ms额外保持超调5.51→30.83%；20ms Table7 B额外保持"
        "24.32→47.20%，3s有限后缀2%时间.50→1.08s。错误反馈A/B极点仍稳定但终值约.043/.129，"
        "不满足1的跟踪；C守卫停止。上述2%仅限3s仿真末段均在带内，不代表永久稳定或硬件整定。额外保持某些分支改善，不能宣称总是恶化。"
        "无实测PWM、原始序列、时钟亚分辨率抖动、实际控制器调试或硬件验证。"
        "不能认定作者错误或完整科学验收。</p></section>",
    ]
    return "".join(out)
