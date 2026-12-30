"""Derived-only local display of the pinned Giovannitti author simulation replay."""

import json
import math
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = "10.1007/s10845-022-01934-z"
ENTRY = "benchmarks/frontier_giovannitti_backlash.py"
MODULE = "benchmarks.frontier_giovannitti_backlash"
CODE_SHA = "a1de4ea94905bd62f18ee3e780c0f9b740f6ae332bad37785559f345de71e360"
RESULT_SHA = "2048e222c0788947703321f708485a8190ff3f6df118c5fb334da3c696ee6591"
MODEL_SHA = "8162aebcd243fa502019f89bbf91fcaf8963a6655e26c17253bb82d4a5b63537"
SOURCE_SHA = "6a2e799783ebde0df27a6303c62897030caa2293eee1b78d39cf34ce8a68ed9c"
TRACE_SHA = "67fa426d8392695da62ad3d4168a01ad6e08f09f27f55604c4e7ab4d1fef4e19"
BOOK_SHA = "fc6dd8de7a125e48964b5a280a4af143845fd0212ca1988218822ff9d96d855c"
NB_SHA = "de0330e9b73fcf69dd40bccb564a5fbd115f8bc5a9909fdc126153260b02489d"
ASSETS = {
    "Speeddata12.xlsx": BOOK_SHA,
    "Backlash_fit_30experiments_300_200.ipynb": NB_SHA,
}
ROOT = Path(__file__).resolve().parents[2]
PINS = {
    ENTRY: CODE_SHA,
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
THEORY = (.2769,.4159,.5245,.6263,.7246,.8162,.8976,.9757,1.0639,1.1385)


def _num(x):
    return type(x) in (float, int) and math.isfinite(x)


def _bind(row):
    e = row.get("entrypoint")
    require(row.get("doi") == DOI and row.get("input_policy") == "operator_local"
            and row.get("intake_cohort") == "frontier_dec30" and row.get("cohort_ref") is None
            and row.get("source_status") == "author_code_and_data_required"
            and isinstance(e,dict) and e.get("path") == ENTRY and e.get("module") == MODULE
            and e.get("sha256") == CODE_SHA,
            "reviewed Giovannitti canonical entry differs")


def _validate(r):
    require(
        r["paper_doi"] == DOI
        and r["paper_source"] == (
            "https://iris.polito.it/retrieve/e384c434-6cb3-d4b2-e053-9f05fe0a1d67/"
            "Giovannitti_et_al-2022-Journal_of_Intelligent_Manufacturing.pdf"
        )
        and r["author_repository"] == "https://github.com/ElianaGiovannitti/Backlash-estimation"
        and r["source_license"] == "EUPL-1.2 author repository, no source files redistributed"
        and r["workbook_sha256"] == BOOK_SHA and r["notebook_sha256"] == NB_SHA
        and r["source_transcription_sha256"] == SOURCE_SHA
        and r["model_description_sha256"] == MODEL_SHA
        and r["replay_trace_sha256"] == TRACE_SHA
        and r["source_rows"] == 2401 and r["native_evaluations"] == 72030
        and r["source_data_kind"] ==
        "author original simulated encoder speed, not independent measured hardware"
        and r["sample_period_s"] == .002 and r["time_range_s"] == [0.,4.8]
        and r["speed_range_rps"] == [98.776,101.16]
        and r["optimizer_receipt_count"] == 30 and r["optimizer_rerun"] is False
        and r["original_Fig12_fit_reproduced"] is False
        and r["measured_hardware_rows"] == 0
        and r["full_paper_acceptance"] is False and r["hardware_acceptance"] is False,
        "Giovannitti reviewed source or acceptance scope differs",
    )
    require(r["notebook_clock_s"] == [.2,.4] and r["paper_table_clock_s"] == [.204,.408]
            and r["notebook_A_bound_multiplier"] == 1.3 and r["paper_A_bound_multiplier"] == 1.
            and r["optimizer_receipt_groups"] == dict(best=10,intermediate=1,higher=19),
            "Giovannitti reported clock or minima inventory differs")
    rows = r["runs"]
    require(len(rows) == 30, "Giovannitti receipt count differs")
    errors, differences = [], []
    for i,v in enumerate(rows,1):
        require(v["run"] == i and all(_num(v[k]) for k in (
            "abs_fitted_A_rps","logged_rmse_rps","replay_rmse_rps",
            "native_vs_vector_max_rps","paper_clock_replay_rmse_rps",
        )) and min(v["abs_fitted_A_rps"],v["logged_rmse_rps"],v["replay_rmse_rps"])>0,
                "Giovannitti run identity differs")
        errors.append(abs(v["logged_rmse_rps"]-v["replay_rmse_rps"]))
        differences.append(v["native_vs_vector_max_rps"])
        require(.22 < v["paper_clock_replay_rmse_rps"]-v["replay_rmse_rps"] < .44
                and v["outside_paper_A_bound"] is (
                    v["abs_fitted_A_rps"]>(101.16-98.776)/2
                ), "Giovannitti timing or bound witness differs")
    require(sum(v["outside_paper_A_bound"] for v in rows)==10
            and max(errors)==r["max_abs_rmse_replay_difference"] < 1e-6
            and max(differences)==r["max_native_vector_difference"] < 1e-10
            and sum(v["replay_rmse_rps"]<.06 for v in rows)==10
            and sum(.06<=v["replay_rmse_rps"]<.14 for v in rows)==1
            and sum(v["replay_rmse_rps"]>=.14 for v in rows)==19,
            "Giovannitti replay aggregate differs")
    c=r["cubic_calibration"]
    require(len(c)==10,"Giovannitti cubic inventory differs")
    for i,(v,a) in enumerate(zip(c,THEORY,strict=True)):
        require(v["theory_A_rps"]==a and v["source_delta_rad"]==(3+2*i)*1e-4,
                "Giovannitti source pair differs")
        for key,scale in (("literal_rps_rad",1),("rpm_conversion_rad",60)):
            q=a*scale
            expected=1e-6*(((-.0018*q+.4323)*q+9.2524)*q+34.0313)
            require(_num(v[key]) and math.isclose(v[key],expected,abs_tol=1e-14),
                    "Giovannitti cubic arithmetic differs")
    require(max(abs(v["literal_rps_rad"]-v["source_delta_rad"]) for v in c)
            ==r["max_literal_cubic_error_rad"]> .002
            and max(abs(v["rpm_conversion_rad"]-v["source_delta_rad"]) for v in c)
            ==r["max_rpm_converted_cubic_error_rad"]<2e-5
            and r["source_printed_cubic_RMSE_rad"]==8.6983e-10,
            "Giovannitti retained unit mismatch differs")
    require(r["source_table3_physical_A_known_rps"]==[.6263,.6755,.7246]
            and r["source_table3_physical_A_mean_rps"]==[.5704,.6678,.7615]
            and r["source_table4_Robot_A_B_mean_rps"]==[.0204,.2194]
            and r["source_table4_actual_gap_measured"] is False,
            "Giovannitti physical table scope differs")
    return r


def load_giovannitti_projection(result_path, result_sha, source_root, catalog_row):
    _bind(catalog_row)
    require(result_sha == RESULT_SHA,"reviewed Giovannitti result digest required")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(_digest(raw)==RESULT_SHA,"Giovannitti derived bytes differ")

    def unique(items):
        d={}
        for k,v in items:
            require(k not in d,"duplicate Giovannitti JSON key")
            d[k]=v
        return d
    r=json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and
            (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==raw,
            "noncanonical Giovannitti result")
    _validate(r)
    source=Path(source_root).absolute()
    for name,digest in ASSETS.items():
        require(_digest(_file(source,name).read_bytes())==digest,
                "Giovannitti source bytes differ")
    for name,digest in PINS.items():
        require(_digest(_file(ROOT,name).read_bytes())==digest,
                "Giovannitti implementation bytes differ")
    return dict(report=r,result_sha=RESULT_SHA,code_sha=CODE_SHA)


def render_local_giovannitti(p):
    r=p["report"]
    rows=r["runs"]
    parts=[
        '<div class="panel" data-local-evidence="giovannitti-derived">',
        '<h4>Giovannitti 2022 · 编码器齿隙虚拟传感与原作者仿真结果回放</h4>',
        '<p>已取得作者公开仿真速度工作簿与优化 notebook 的精确字节，后者仅解析保存的文本输出，'
        '从未执行。原始仿真数据不同于真实台架或工业机器人测量，未独立运行 CMA-ES，'
        '未实现完整机械闭环或硬件验收。</p>',
        f'<p>审核代码 <code>{_h(p["code_sha"])}</code>'
        f'<br>派生结果 <code>{_h(p["result_sha"])}</code>'
        f'<br>原作者工作簿 <code>{BOOK_SHA}</code><br>原作者 notebook <code>{NB_SHA}</code>'
        f'<br>生成方程 <code>{MODEL_SHA}</code><br>回放轨迹 <code>{TRACE_SHA}</code></p>',
        f'<p>2,401 个原作者仿真样点 × 30 组已保存的优化结果 = 72,030 次原生方程计算；'
        f'与独立向量表示最大差 {r["max_native_vector_difference"]:.3e} rps，'
        f'对原作者保存的 RMSE 最大差 {r["max_abs_rmse_replay_difference"]:.3e} rps。</p>',
        '<svg viewBox="0 0 620 220" role="img" aria-label="优化目标值回放及不同时间周期反例">',
        '<text x="8" y="14" font-size="12">保存目标（黑点）/ 原生回放（蓝）/ '
        '仅替换论文时钟（橙）· RMSE rps</text>',
    ]
    def yy(v):
        return 188-162*v/.7
    for v in (0,.2,.4,.6):
        parts.append(f'<text x="4" y="{yy(v)+3:.2f}" font-size="10">{v:g}</text>'
                     f'<line x1="44" y1="{yy(v):.2f}" x2="602" y2="{yy(v):.2f}" stroke="#ddd"/>')
    for v in rows:
        x=46+(v["run"]-1)*18.7
        y=yy(v["replay_rmse_rps"])
        wrong=yy(v["paper_clock_replay_rmse_rps"])
        saved=yy(v["logged_rmse_rps"])
        parts.append(f'<line x1="{x:.2f}" x2="{x:.2f}" y1="{yy(0):.2f}" y2="{y:.2f}" '
                     f'stroke="#277eb5" stroke-width="5"/>'
                     f'<circle cx="{x:.2f}" cy="{saved:.2f}" r="1.5"/>'
                     f'<circle cx="{x:.2f}" cy="{wrong:.2f}" r="3" fill="#db8031"/>')
        if v["run"]%5==0:
            parts.append(f'<text x="{x-5:.2f}" y="205" font-size="10">{v["run"]}</text>')
    parts += [
        '</svg><p>10 组较低误差（&lt;0.06 rps），1组中间，19组较高误差；不是30次物理重复实验。'
        '原 notebook 0.2/0.4 s 与论文表 1 的 0.204/0.408 s 不一致；'
        '只替换时钟不重新拟合，每组 RMSE 上升约0.221–0.436 rps。'
        '10组超出论文较严格的 A 上界；保留两套条件，不宣称作者错误。</p>',
        '<h5>Eq.10 绝对齿隙标定：输入单位敏感性，而非新拟合</h5>',
        '<svg viewBox="0 0 620 236" role="img" aria-label="论文理论间隙点和输入单位反例">',
        '<text x="8" y="15" font-size="12">横轴 A[rps]；纵轴 δ[10⁻³rad]；'
        '源点黑，直接代入红，×60 蓝</text>',
    ]
    def xx(v):
        return 46+500*v/1.2
    def ydelta(v):
        return 200-170*v/.0022
    for n in (0,.5,1.,1.5,2.):
        y=ydelta(n*.001)
        parts.append(f'<text x="4" y="{y+3:.2f}" font-size="10">{n:g}</text>'
                     f'<line x1="44" y1="{y:.2f}" x2="590" y2="{y:.2f}" stroke="#ddd"/>')
    for v in r["cubic_calibration"]:
        x=xx(v["theory_A_rps"])
        for key,color,rad in (
            ("source_delta_rad","#333",4),
            ("literal_rps_rad","#d2504d",3),
            ("rpm_conversion_rad","#2679ba",2.2),
        ):
            parts.append(f'<circle cx="{x:.2f}" cy="{ydelta(v[key]):.2f}" '
                         f'r="{rad}" fill="{color}"/>')
    for v in (.2,.4,.6,.8,1.,1.2):
        parts.append(f'<text x="{xx(v):.2f}" y="218" font-size="10">{v:g}</text>')
    parts += [
        '</svg>',
        f'<p>与源十个理论点比较，原式直接 rps 输入最大差 '
        f'{r["max_literal_cubic_error_rad"]:.6g} rad；'
        f'假设先转换 rpm 后最大差 {r["max_rpm_converted_cubic_error_rad"]:.6g} rad。'
        '后者仍不是原文拟合 RMSE 8.6983e−10 rad，作者内部标定单位待确认。'
        '使用 δ 而不是机构全齿隙 2δ，不据此跨机械传动标定。</p>',
        '<h5>Table 3 与 Table 4：仅文献报告的真实系统结果</h5>',
        '<table><thead><tr><th>台架</th><th>已知 A / rps</th><th>作者估计 A / rps</th>'
        '</tr></thead><tbody>',
    ]
    for i,(a,b) in enumerate(zip(r["source_table3_physical_A_known_rps"],
                                r["source_table3_physical_A_mean_rps"],strict=True),1):
        parts.append(f'<tr><td>工况 {i}</td><td>{a:.4f}</td><td>{b:.4f}</td></tr>')
    a,b=r["source_table4_Robot_A_B_mean_rps"]
    parts += [
        '</tbody></table>',
        f'<p>工业机器人 A/B 平均估计 A 分别为 {a:.4f}/{b:.4f} rps。'
        'Table 4 未直接测量真实齿隙。两表没有在本回放中取得的真实硬件时序或标定'
        '原始记录；因此不能把作者仿真回放转换为硬件验收。</p></div>',
    ]
    return "".join(parts)
