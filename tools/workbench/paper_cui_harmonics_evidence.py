"""Local Cui harmonic source display and conditional native aggregates."""
import json
import math
from pathlib import Path

from benchmarks import frontier_cui_harmonics as cui
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = cui.DOI
ENTRY = "benchmarks/frontier_cui_harmonics.py"
ROOT = Path(cui.__file__).resolve().parents[1]
CODE_SHA = "eec632967e20cecb17686c38ae63a06316f88182edbe48d4b4913fae0b5d93e5"
RESULT_SHA = "89066d27d0e890b37013a1c4af3f8a66339f95509837ac401991bdad06629bbc"


def _json(raw):
    def unique(items):
        out = {}
        for k, v in items:
            require(k not in out, "duplicate Cui JSON key")
            out[k] = v
        return out

    out = json.loads(raw, object_pairs_hook=unique)
    require(
        type(out) is dict
        and (json.dumps(out, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Cui aggregate",
    )
    return out


def _num(x):
    return type(x) in (float, int) and math.isfinite(x)


def _interval(x):
    return type(x) is list and len(x)==2 and all(_num(a) for a in x) and x[0]<=x[1]


def load_cui_harmonics_projection(result_path, result_sha, pdf_path, catalog_row):
    """Recheck exact authorized PDF bytes and reviewed aggregate/code identity."""
    require(result_sha == RESULT_SHA, "reviewed Cui result identity required")
    e = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["input_policy"] == "operator_local"
        and catalog_row["intake_cohort"] == "frontier_dec30"
        and e is not None and e["path"] == ENTRY,
        "catalog does not bind reviewed Cui entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(e["sha256"] == code_sha == CODE_SHA, "reviewed Cui entrypoint bytes differ")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == result_sha, "Cui aggregate result identity differs")
    pp = Path(pdf_path).absolute()
    # This exact source is larger than the generic aggregate size cap.
    # Retain separate exact byte-count/hash guard and reject linked parent paths.
    require(pp.resolve() == pp, "linked or escaped Cui source PDF")
    cui.source_identity(pp)
    r = _json(raw)
    require(
        r["doi"] == DOI and r["source_url"] == cui.URL
        and r["source_pdf_sha"] == cui.PDF_SHA
        and r["source_image_sha"] == {str(n): q[-1] for n,q in cui.ASSETS.items()}
        and r["model_sha"] == cui.MODEL_SHA and r["license"] == "CC BY 4.0"
        and r["source_conclusion_conflict"] is True
        and r["source_adc_period_verified"] is False
        and r["model_has_iron_loss"] is False
        and r["full_publication_acceptance"] is False and r["hardware_acceptance"] is False
        and r["source_pwm_period_s"] == r["native_held_period_s"] == .0001,
        "Cui exact source/scope differs",
    )
    s = r["source_display"]
    require(
        len(s["membership"]) == 3
        and [a["offset"] for a in s["membership"]] == [0., .5, 1.]
        and all(_interval(a["display"]) for a in s["membership"])
        and all(a["positive_printed_conditional"] > 1. > a["display"][1]
                >= a["bounded_bell_conditional"] >= a["display"][0]
                for a in s["membership"][1:]),
        "Cui membership figure/sign differs",
    )
    bars=s["fft_bars"]
    require(
        [(a["case"],a["order"]) for a in bars] ==
        [(b,h) for b in ("before","after") for h in (1,5,7)]
        and all(_interval(a[k]) for a in bars for k in ("ratio_display","center_hz_display"))
        and all(a["center_hz_display"][0]>a["nominal_hz"] for a in bars)
        and bars[2]["reported_ratio"] == .12 > bars[2]["ratio_display"][1]
        and bars[2]["ratio_display"][1] < .105,
        "Cui FFT display/nominal ambiguity differs",
    )
    ex=s["after_extrema"]
    require(
        [a["figure"] for a in ex] == [22,23]
        and all(_interval(a[k]) for a in ex for k in ("display_min","display_max"))
        and ex[0]["reported_min"] == 952.1 < ex[0]["display_min"][0]
        and ex[0]["display_min"][0]>960.
        and s["source_fig22_23_period_s"] == 1.
        and math.isclose(s["sixth_order_hz"],140.)
        and s["sixth_order_alias_hz"] < 1e-10
        and r["alias_100Nm_140Hz_at_1Hz_max_Nm"] <1e-8,
        "Cui source extrema/alias evidence differs",
    )
    a=r["window_cases"]
    expected={(rpm,wrong,win,ep,False) for rpm in (200.,223.,1000.)
              for wrong,win,ep in ((False,"fractional",0),(False,"round",0),
                     (False,"sixth",0),(False,"wrong_speed",0),(True,"fractional",0),
                     (False,"fractional",1))}
    expected|={(200.,False,win,0,True) for win in ("fractional","sixth")}
    require(
        len(a)==20 and {(x["rpm"],x["wrong_sequence"],x["window"],x["epoch"],x["unbalance"])
                       for x in a} == expected
        and r["compiler_window_probes"]==40
        and all([y["h"] for y in x["cases"]]==[-5,7] for x in a)
        and all(_num(y["error_A"]) and y["error_A"]>=0 and
                0<=y["independent_A"]<1e-10 and 0<=y["voltage_error_V"]<1e-12
                for x in a for y in x["cases"])
        and a[-2]["cases"][0]["error_A"]<.002
        and a[-1]["cases"][0]["error_A"]>.4,
        "Cui causal window coverage differs",
    )
    native=r["native_conditional"]
    require(
        [x["branch"] for x in native] ==
        ["matched","wrong_fifth_sign","no_harmonic_cross","one_tick_stale"]
        and all(x["steps"]==900 and x["substeps"]==3600
                and 0<=x["max_independent_A"]<1e-7
                and _num(x["current_target_rms_A"]) and x["current_target_rms_A"]>=0
                for x in native)
        and native[0]["current_target_rms_A"]<.004
        and native[1]["current_target_rms_A"]>6.
        and native[2]["current_target_rms_A"]>3.
        and native[3]["current_target_rms_A"]>.4,
        "Cui conditional native comparison differs",
    )
    return dict(result_sha=result_sha,code_sha=code_sha,pdf_sha=cui.PDF_SHA,report=r)


def render_local_cui_harmonics(p):
    r=p["report"]
    s=r["source_display"]
    parts=[
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Cui 低速 PMSM 谐波补偿</h4>",
        "<p>Actuators 2026,15(7),356，精确出版 PDF 与四个原始 RGB 源图身份。"
        "CC BY 4.0；仅展示独立数值摘要，不分发作者图片、原始电流或日志。"
        "读图不是原始 FFT/实验复现。</p><dl>",
        f"<dt>DOI</dt><dd>{_h(DOI)}</dd>",
        f"<dt>审核原 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>审核结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
    ]
    for n,desc in ((320,"Fig.6"),(505,"Fig.21"),(507,"Fig.22"),(509,"Fig.23")):
        parts.append(f"<dt>{desc} RGB SHA-256</dt><dd><code>{_h(r['source_image_sha'][str(n)])}"
                     "</code></dd>")
    parts += [
        "</dl><h5>作者源图与公式/正文差异 · 显示区间而非原始样本</h5>",
        "<p>Fig.6 中央绿色钟形隶属函数：精确 PDF 的 Eq21 印刷为正指数，"
        "远离中心会超过1；显示与条件负指数宽度.6相容，但宽度并非作者确认参数。"
        "不纠正原实现、不宣称模糊 PI 已复现。</p>",
        "<table><thead><tr><th>偏离中心</th><th>源图可见区间</th>"
        "<th>印刷正指数（条件）</th><th>负指数（条件）</th></tr></thead><tbody>",
    ]
    for a in s["membership"]:
        lo,hi=a["display"]
        parts.append(f"<tr><td>{a['offset']:.3g}</td><td>{lo:.6g}–{hi:.6g}</td>"
                     f"<td>{a['positive_printed_conditional']:.6g}</td>"
                     f"<td>{a['bounded_bell_conditional']:.6g}</td></tr>")
    parts += [
        "</tbody></table><p>Fig.21 FFT：柱高为图示失真率（非重新计算 THD）；"
        "横坐标来自原图刻度的宽区间，柱中心可能相差一档 FFT bin，"
        "未获原始采样/窗/索引定义，不认定原因。补偿前第7次不符合正文 .12 的两位小数舍入。</p>",
        "<table><thead><tr><th>条件</th><th>次数</th><th>图示比值区间</th>"
        "<th>正文比值</th><th>显示频率 Hz</th><th>标称 Hz</th></tr></thead><tbody>",
    ]
    for a in s["fft_bars"]:
        lo,hi=a["ratio_display"]
        fl,fh=a["center_hz_display"]
        name="补偿前" if a["case"]=="before" else "补偿后"
        parts.append(f"<tr><td>{name}</td><td>{a['order']}</td><td>{lo:.6g}–{hi:.6g}</td>"
                     f"<td>{a['reported_ratio']:.6g}</td><td>{fl:.6g}–{fh:.6g}</td>"
                     f"<td>{a['nominal_hz']:.6g}</td></tr>")
    parts += [
        "</tbody></table><p>Fig.22–23 红线补偿后显示极值：只量可见笔迹±4像素，"
        "不冒充作者离散原始样本极值或置信区间；正文与图示差异保留。</p>",
        "<table><thead><tr><th>图</th><th>显示最小</th><th>显示最大</th>"
        "<th>正文最小</th><th>正文最大</th></tr></thead><tbody>",
    ]
    for a in s["after_extrema"]:
        lo,hi=a["display_min"]
        ml,mh=a["display_max"]
        unit="Nm" if a["figure"]==22 else "rpm"
        parts.append(f"<tr><td>{a['figure']} ({unit})</td><td>{lo:.6g}–{hi:.6g}</td>"
                     f"<td>{ml:.6g}–{mh:.6g}</td><td>{a['reported_min']:.6g}</td>"
                     f"<td>{a['reported_max']:.6g}</td></tr>")
    parts += [
        "</tbody></table><p>作者 200 rpm、7极对、标称电频23.333 Hz，六次转矩频率140 Hz；"
        "Fig.22–23 一秒采样、60秒记录，1 Hz Nyquist 仅 .5 Hz。"
        f"条件证伪：100 Nm振幅、140 Hz的正弦在61个整数秒样点最大绝对值 "
        f"{r['alias_100Nm_140Hz_at_1Hz_max_Nm']:.6g} Nm，"
        " alias 近0 Hz；真实峰峰值200 Nm仍可完全不可见。"
        "不能以稀疏遥测独立证明瞬时高频转矩纹波，未知抗混叠与原采样语义。</p>",
        f"<p>正文峰峰值条件归一化降幅 {s['nominal_denominator_reduction_percent'][0]:.6g}% / "
        f"{s['nominal_denominator_reduction_percent'][1]:.6g}% versus "
        "报告38.89%/36.74%（四舍五入系数 .126→.077、.049→.031 可解释）；"
        "原始归一化未确认。结论同时叙述样机实验和仅仿真/待物理验证，两种表述都保留。</p>",
        "<h5>条件因果谐波窗 · 独立参考</h5>",
        "<p>表3 R=.53Ω L=.65mH ψ=1.6Vs p=7 J=.3kg·m²；"
        "PWM 100µs 被明确用作假设采样周期，非作者 ADC/控制时钟。"
        "20组/40编译探针，独立有限等比数列；完整周期包含最旧样本的分数权重，"
        "只用历史样本。5次负序、7次正序；额外1A负序基波仅为独立反例。</p>",
        "<table><thead><tr><th>rpm</th><th>窗</th><th>反号/时标/不平衡</th>"
        "<th>5次误差 A</th><th>7次误差 A</th><th>独立参考最大差 A</th>"
        "</tr></thead><tbody>",
    ]
    names=dict(fractional="完整/分数",round="舍入",sixth="六分之一",wrong_speed="窗长+10%")
    for a in r["window_cases"]:
        flag="/".join(("错5次序" if a["wrong_sequence"] else "正确序",
                       f"角度偏移{a['epoch']}拍","不平衡" if a["unbalance"] else "平衡"))
        x,y=a["cases"]
        parts.append(f"<tr><td>{a['rpm']:.0f}</td><td>{_h(names[a['window']])}</td>"
                     f"<td>{_h(flag)}</td><td>{x['error_A']:.6g}</td><td>{y['error_A']:.6g}</td>"
                     f"<td>{max(x['independent_A'],y['independent_A']):.6g}</td></tr>")
    parts += [
        "</tbody></table><h5>条件 OEAL 原生固定速度电气端口 · 非作者闭环</h5>",
        "<p>源RC铁损、非线性逆变器、未知模糊增益未纳入；独立合成5A/2A谐波，"
        "固定速度、平均 dq 电压保持。四组各900保持周期、4子步，共14400原生子步；"
        "独立同电压保持精确复数递推。无 PWM 实际开关、原硬件或速度闭环。</p>",
        "<table><thead><tr><th>分支</th><th>目标电流 RMS差 A</th>"
        "<th>独立同保持最大差 A</th><th>条件峰值dq电压 V</th></tr></thead><tbody>",
    ]
    for name,a in zip(("匹配","五次交叉项反号","忽略谐波交叉项","一拍旧命令"),
                      r["native_conditional"],strict=True):
        parts.append(f"<tr><td>{name}</td><td>{a['current_target_rms_A']:.6g}</td>"
                     f"<td>{a['max_independent_A']:.6g}</td>"
                     f"<td>{a['peak_average_dq_voltage_V']:.6g}</td></tr>")
    parts += [
        "</tbody></table><p>作者原始电流/转矩/速度日志、采样时钟、模糊参数、"
        "控制器实现与原始 FFT 仍缺失。范围内数值验证不代表原论文完整复现，"
        "不宣称独立硬件验证。</p></div>",
    ]
    return "".join(parts)
