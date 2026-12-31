"""Opt-in numerical projection of reviewed Wang within-carrier paired ripple."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/wevj14030064"
ROW_SHA = "2f468a9693f5f5d3a95a8e073c36c1723a89471c5a695f8e9220e85e4ea6c36e"
MANIFEST_SHA = "e1be6431d05b47e5ed181d92504d91cee280129f6e586e68ad8d8504f632c298"
HISTORICAL_SHA = "9ebcd595dc27d3c8a41f3c9f2b999de71695a3f84ccd2b71cfb071d2b39c72e0"
RESULT_SHA = "e7db1069e82f3194ee8ff36182fb47c1b2cfc55f2580128e2028999f3b401e80"
CODE_SHA = "1c78a72621d2c2ef19b5ddeeae5fdfd98a2ed0d615f15f71bf261ba9c04fd854"
SOURCE_SHA = "ef3b641882b43eadc699d4c4f9561ac9c4079fcb61914627de592c7df080fe46"
ENTRY = "benchmarks/wang_vfs_ripple_equation.py"
PINS = {
    "benchmarks/wang_pwm_split.py": (
        "f7a2bdab05c87c8afc13c915f9f2323b6dab4804627d2195d149aa1635c26ee7"
    ),
    "benchmarks/wang_vfs_ripple_equation.md": SOURCE_SHA,
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}


def validate(r):
    require(
        r["doi"] == DOI and r["source_note_sha256"] == SOURCE_SHA
        and r["runner_sha256"] == CODE_SHA and r["runtime_pins"] == PINS
        and r["source_kind"] == "indexed publisher VOR; historical exact PDF not presently loaded"
        and r["scope"] == "conditional within-one-carrier matched switched-minus-average only"
        and r["Eq21_printed_A3_A4"] == "unbound; literal maximum not evaluated",
        "Wang ripple source/scope differs",
    )
    require(
        [(c["m"],c["carrier_hz"]) for c in r["conditions"]]
        == [(.88,5000),(1.,5000),(1.,4000),(1.,8000)]
        and r["matched_m_angle_count"] == 24,
        "Wang source settings differ",
    )
    rows = [x for c in r["conditions"] for x in c["rows"]]
    accepted = [x for x in rows if x["admitted"]]
    require(
        len(rows) == 144 and len(accepted) == 102
        and sum(x["native_paired_substeps_per_path"] for x in accepted) == 13056
        and [sum(x["admitted"] for x in c["rows"]) for c in r["conditions"]] == [30,24,24,24]
        and all(x["max_native_complex_pair_error_A"] < 1e-8
                and x["maximum_R_omission_bound_violation_A"] < 1e-10
                and x["equal_mean_voltage_error_V"] < 1e-10 for x in accepted)
        and all(len(c["sectors"]) == 6 for c in r["conditions"]),
        "Wang ripple native scope/count differs",
    )
    return r


def load_wang_vfs_ripple_projection(path, result_sha, row, manifest, historical):
    require(
        type(row) is dict and document_hash(row) == ROW_SHA
        and type(manifest) is dict and document_hash(manifest) == MANIFEST_SHA
        and type(historical) is dict and document_hash(historical) == HISTORICAL_SHA,
        "canonical Wang fixed24 row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Wang ripple aggregate required")
    p=Path(path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(len(raw)==164547 and _digest(raw)==RESULT_SHA, "Wang ripple aggregate differs")
    r=json.loads(raw)
    require(
        (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==raw,
        "noncanonical aggregate",
    )
    for rel,pin in (PINS | {ENTRY:CODE_SHA}).items():
        require(_digest(_file(ROOT,rel).read_bytes())==pin,"Wang reviewed source/runtime differs")
    return validate(r)


def render_local_wang_vfs_ripple(r):
    validate(r)
    rows=[x for c in r["conditions"] for x in c["rows"] if x["admitted"]]
    def peak(key):
        return max(x[key] for x in rows)
    half=max(abs(y["finite_R_end_A"]) for x in rows for y in x["half"])
    full=max(abs(complex(*x["final_finite_R_complex_A"])) for x in rows)
    undamped=max(abs(complex(*x["final_Eq19_complex_A"])) for x in rows)
    prefix=max(y["prefix_vs_all_gap_A"] for x in rows for y in x["half"])
    out=[
        '<section class="local-paper-evidence" data-local-evidence="wang-vfs-ripple-equation" '
        'data-evidence-scope="indexed-source conditional-native diagnostic">',
        "<h4>Wang 固定24 C组 · 单载波匹配纹波与 Eq19 电阻忽略条件</h4>",
        "<p>公开出版社索引原文 §3.2 Eq14–21、Fig4/5文字与表1。"
        "旧精确PDF证据保留，本轮未加载原始PDF或图/原始数据；不重跑Fig13/18"
        "和旧开关控制实验，不改四级历史状态。</p>",
        f"<p>数值说明 <code>{SOURCE_SHA}</code><br>代码 <code>{CODE_SHA}</code>"
        f"<br>聚合 <code>{RESULT_SHA}</code></p>",
        "<p>8000rpm；540V是原文额定电压，此处仅作母线假设；"
        "m=|uαβ|/(540/√3)为条件归一化，源约定未知。一个载波固定电压命令、"
        "常规居中SVPWM，开关路径与其平均电压路径同初值/同旋转PM/同子步；"
        "匹配差值中共同PM与基态抵消。144角度工况，102通过，42保留严格"
        "内区/不等占空守卫拒绝：m=.88六个扇区边界，每个m=1条件六个边界＋六个中点"
        "（仅测试守卫，非硬件不可行）。每条路径13056子步，"
        "另一个初值/角度反例不改变独立差分响应；非全闭环/全周期FFT。</p>",
        f"<p>独立有限R差分与原生配对复数误差≤{peak('max_native_complex_pair_error_A'):.3g}A；"
        f"Eq19 省略R最大A相差异 {peak('maximum_R_omission_A'):.6f}A，"
        "独立解析界未超；"
        f"有限R半载波端点最大 {half:.6f}A，完整载波复数残差≤{full:.6f}A，"
        f"无R端点≤{undamped:.3g}A。等均值电压不保证相同电流端点，"
        "有限R半段连续承接不归零；Eq19局部前缀按该半段起点归零。"
        "Eq20对齐前两前缀与全端点/"
        f"采样峰差≤{prefix:.3g}A，仅本居中开关序列成立。"
        "Eq21印刷A3/A4未定义，字面最大值拒绝；索引对齐候选另列，"
        "不作作者错误推断。</p>",
        "<table><thead><tr><th>m / 载波kHz</th><th>通过/尝试</th>"
        "<th>II/V两扇区Eq19峰 A</th><th>II/V有限R采样峰 A</th>"
        "<th>其余四扇区有限R最大 A</th></tr></thead><tbody>",
    ]
    for c in r["conditions"]:
        s=c["sectors"]
        out.append(
            f"<tr><td>{c['m']:g} / {c['carrier_hz']/1000:g}</td>"
            f"<td>{sum(x['admitted'] for x in c['rows'])}/36</td>"
            f"<td>{max(s[j]['Eq19_peak_A'] for j in (1,4)):.6f}</td>"
            f"<td>{max(s[j]['finite_R_peak_A'] for j in (1,4)):.6f}</td>"
            f"<td>{max(s[j]['finite_R_peak_A'] for j in (0,2,3,5)):.6f}</td></tr>"
        )
    a,b=r["matched_m_maxima_A"]["Eq19_sample_peak_A"]
    c,d=r["matched_m_maxima_A"]["finite_R_sample_peak_A"]
    out += [
        "</tbody></table>",
        f"<p>仅24个共同通过角度比较m .88→1：Eq19峰 {a:.6f}→{b:.6f}A，"
        f"有限R {c:.6f}→{d:.6f}A。II/V较大趋势与源文字相容，"
        "不是原图数值验收、连续极值证明、作者实际控制器、开关损失或硬件验收。"
        "不将单载波差分纹波误称原始电流THD。</p></section>",
    ]
    return "".join(out)
