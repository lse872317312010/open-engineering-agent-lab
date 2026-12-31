"""Private source-indexed Hsu delay-table diagnostic; no waveform/model replay."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT=Path(__file__).resolve().parents[2]
DOI="10.1109/access.2025.3609303"
ROW_SHA="4247664ef1935c59a684221c5c38e47fb0493d47e6362297c1667d6135b49da4"
MANIFEST_SHA="af813d6d21f9f8d5e13df7c0626e62d52485807539ecea0c00dfb7aea4489306"
RESULT_SHA="3e818e065d3d1a5e03647af96d60f67dd0e984c474abecefd7ad5ae8f2419e49"
CODE_SHA="393c9f6fb519638d2c1dc4cdf8e1c388d68e29ee38498ce209931205e0d28858"
ENTRY="benchmarks/hsu_experimental_delay_tables.py"
SOURCE="benchmarks/hsu_experimental_delay_tables.md"
SOURCE_SHA="bf527a0d73dd94fa737836ebfdfbc395fe555d18a2f54e2cb75aa31d8056db97"
PINS={
    SOURCE:SOURCE_SHA,
    "benchmarks/reproduce_hsu_fft_delay.py":
        "28a0a2a007d7578629231f93490bd2018477c5cfc7986c455aec7e50511538fd",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
}


def validate(r):
    require(r["doi"].lower()==DOI and r["source_kind"]=="indexed_original_numerical_transcription"
            and r["source_license_indexed"]=="CC BY 4.0"
            and r["source_transcription_sha256"]==SOURCE_SHA
            and r["runner_sha256"]==CODE_SHA and r["code_pins"]==PINS
            and r["source_eq47_reciprocal_extraction_ambiguous"] is True
            and all(r[k] is False for k in (
                "source_pdf_bytes_verified","source_pixels_verified",
                "source_raw_measurements_available","source_header_labels_verified",
                "source_original_controller_reproduced","original_numerical_acceptance",
                "independent_hardware","prior_simulation_ceiling_replayed",
            )), "Hsu scope/source transcription differs")
    n=r["nominal_tables"]
    require([x["table"] for x in n]==[9,10,11,12]
            and r["printed_eq45_cell_count"]==r["printed_eq45_cell_overlap_count"]==16
            and all(len(x["tones"])==4 and x["mean_rounding_aperture_overlap"] is True
                    and all(t["printed_aperture_overlap"] is True for t in x["tones"])
                    for x in n)
            and [x["fft_bins"]["k"] for x in n[2:]]==[7,9]
            and all(x["fft_bins"]["all_printed_intervals_match"]
                    and not x["fft_bins"]["literal_500_Hz_coherent"] for x in n[2:]),
            "Hsu Eq45/FFT table identity differs")
    p=r["positional_tables"]
    require([(x["table"],x["position"]) for x in p]==[
                (table,f"C{k}") for table in (13,14) for k in range(5)]
            and r["positional_cell_count"]==sum(len(x["values_us"]) for x in p)==40
            and r["conditional_positional_guard_pass_count"]==
            sum(x["conditional_guard_pass"] for x in p)==7
            and [(x["table"],x["position"]) for x in p if not x["conditional_guard_pass"]]
            ==[(13,"C1"),(14,"C1"),(14,"C2")]
            and all(x["C0_numeric_match_prior_FFT_table"] is True
                    and x["physical_parameter_label_verified"] is False for x in p)
            and r["C2_means_round_to_prose"]==[True,True],
            "Hsu positional comparison/unknown header differs")
    a,b=r["external_figure_prose_vs_indexed_descriptions"]
    require(a["without_observer_minus3_prose_Hz"]==2768
            and a["without_observer_minus3_indexed_visual_Hz"]==2678
            and a["indexed_figure36_last_Hz"]==2171.8 and a["table9_last_Hz"]==2100.50
            and b["proposed_minus90_prose_Hz"]==6700
            and b["proposed_minus90_indexed_visual_Hz"]==6710,
            "Hsu indexed figure/prose ambiguity differs")
    return r


def load_hsu_experimental_tables_projection(result_path,result_sha,catalog_row,manifest_row):
    require(type(catalog_row) is dict and document_hash(catalog_row)==ROW_SHA
            and type(manifest_row) is dict and document_hash(manifest_row)==MANIFEST_SHA,
            "canonical Hsu paper row differs")
    require(result_sha==RESULT_SHA,"reviewed Hsu delay aggregate required")
    path=Path(result_path).absolute()
    raw=_file(path.parent,path.name).read_bytes()
    require(len(raw)==21529 and _digest(raw)==RESULT_SHA,"Hsu aggregate bytes differ")
    r=json.loads(raw)
    require((json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==raw,
            "Hsu noncanonical aggregate")
    for rel,expected in (PINS|{ENTRY:CODE_SHA}).items():
        require(_digest(_file(ROOT,rel).read_bytes())==expected,
                "Hsu reviewed source transcription or code differs")
    return validate(r)


def render_local_hsu_experimental_tables(r):
    validate(r)
    out=[
        '<section class="local-paper-evidence" data-local-evidence="hsu-experimental-tables">',
        "<h4>Hsu · 实验 Table9–14 延时算术、参数表位置与指标口径</h4>",
        "<p>IEEE Access原文索引文字（CC BY 4.0）独立数值转写；未取得原PDF字节、"
        "图像像素、原始波形或实验数据。当前仅核转写/代码/冻结聚合，不重跑既有11例"
        "原生条件扫频。Eq45逐点16/16印刷四舍五入区间相容，Eq48均值；"
        "索引Eq47倒数表达式单位冲突保留，非作者错误判断。</p>",
        f"<p>转写 <code>{SOURCE_SHA}</code><br>运行器 <code>{CODE_SHA}</code><br>"
        f"冻结聚合 <code>{RESULT_SHA}</code></p>",
        "<p>Table9/10源Bode、Table11/12源FFT。均值与零截距相位加权拟合不同，"
        "不证明实际频段是纯延迟；FFT按条件20/60kHz采样和M256/1024，"
        "四个频点均与bin7/9的印刷区间相容，文字500Hz不相干。"
        "图34/37/35/38的−3dB、−90°与相位裕度分别列示。</p>",
        "<table><thead><tr><th>表/PWM</th><th>印刷均值µs</th><th>算术µs</th>"
        "<th>展宽µs</th><th>零截距相位拟合µs</th><th>常延迟相位最大残差°</th>"
        "</tr></thead><tbody>",
    ]
    for x in r["nominal_tables"]:
        out.append(
            f"<tr><td>{x['table']}/{x['pwm_Hz']/1000:g}kHz</td>"
            f"<td>{x['printed_mean_us']:.2f}</td><td>{x['mean_delay_us']:.6g}</td>"
            f"<td>{x['spread_us']:.6g}</td><td>{x['through_origin_phase_fit_us']:.6g}</td>"
            f"<td>{x['phase_residual_constant_mean_max_deg']:.6g}</td></tr>"
        )
    out += [
        "</tbody></table>",
        "<p>Table13/14索引每行5个延时数值、可见表头仅4项，故仅保留位置C0–C4，"
        "不赋予任何物理参数名称。C0数值逐项等于此前FFT表；C2均值54.86025/19.29175µs"
        "与原文±参数叙述54.86/19.29数值相容，不确认其列身份。"
        "C2较C0平均+16.06%/+20.86%，单频最大32.36%/43.24%。"
        "复用既有工程门槛（假设79.8/29.8µs的10%展宽限），7/10通过、3/10拒绝；"
        "不是作者接受阈值。条件Kp固定名义Ls7.65mH，不代表实际参数失配控制器。</p>",
        "<table><thead><tr><th>表/位置</th><th>均值µs</th><th>展宽µs</th>"
        "<th>对C0均值差%</th><th>对C0单频最大绝对差%</th><th>条件守卫</th>"
        "<th>条件名义Kp V/A</th></tr></thead><tbody>",
    ]
    for x in r["positional_tables"]:
        gain=x["conditional_nominal_L_Kp_V_per_A"]
        out.append(
            f"<tr><td>{x['table']}/{x['position']}</td><td>{x['mean_delay_us']:.6g}</td>"
            f"<td>{x['spread_us']:.6g}</td><td>{x['mean_delta_vs_C0_percent']:.5g}</td>"
            f"<td>{x['max_abs_delta_vs_C0_percent']:.5g}</td>"
            f"<td>{'通过' if x['conditional_guard_pass'] else '拒绝'}</td>"
            f"<td>{'—' if gain is None else f'{gain:.6g}'}</td></tr>"
        )
    out += [
        "</tbody></table>",
        "<p>原文索引实验叙述（非实测曲线重建）：10kHz只加观测器−90° 1537→1484Hz，"
        "−3dB 2768→1385Hz；索引图说明前者不带观测器为2678Hz（无实际像素核验）。"
        "30kHz−90°均4674Hz，−3dB 6710→4143Hz。相位裕度65.5→83.8°和67.6→85.4°；"
        "随后重整定−90°为2175Hz及正文6700Hz（索引图43描述6710Hz），不能混为仅加观测器。"
        "Fig36索引描述末点2171.8Hz但Table9为2100.50Hz，不擅自纠正。"
        "原始实测、表头身份、作者控制器、独立硬件与完整科学验收均未核验。</p></section>",
    ]
    return "".join(out)
