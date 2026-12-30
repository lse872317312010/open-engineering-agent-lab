"""Private Wang FPS finite-search reviewed aggregate projection."""
import json
import math
from pathlib import Path

from benchmarks import frontier_wang_fps as w
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = w.DOI
ENTRY = "benchmarks/frontier_wang_fps.py"
CODE_SHA = "c007c842753bcb03d02e040823d1fa4a8d5eca56dcb0c044ab30578e90a1eaa8"
RESULT_SHA = "ecf1a0f2987a54f4c14ea30c7b8267ae771f5f90fb41a32de3d5ec176bb2a147"
CORE_SHA = "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"
ROOT = Path(w.__file__).resolve().parents[1]


def _json(raw):
    def unique(items):
        d = {}
        for key, value in items:
            require(key not in d, "duplicate Wang FPS aggregate key")
            d[key] = value
        return d
    r = json.loads(raw, object_pairs_hook=unique)
    require(type(r) is dict and (json.dumps(r, sort_keys=True, indent=2, allow_nan=False)
                                 + "\n").encode() == raw,
            "noncanonical Wang FPS aggregate")
    return r


def _num(x):
    return type(x) in (float, int) and math.isfinite(x)


def load_wang_fps_projection(result_path, result_sha, pdf_path, catalog_row):
    require(result_sha == RESULT_SHA, "reviewed Wang FPS result identity required")
    require(type(catalog_row) is dict and catalog_row.get("doi") == DOI
            and catalog_row.get("input_policy") == "operator_local"
            and catalog_row.get("intake_cohort") == "frontier_dec30",
            "Wang FPS canonical catalog identity differs")
    e = catalog_row.get("entrypoint")
    require(type(e) is dict and e.get("path") == ENTRY
            and e.get("module") == "benchmarks.frontier_wang_fps"
            and e.get("sha256") == CODE_SHA,
            "Wang FPS canonical catalog entrypoint differs")
    require(_digest(_file(ROOT, ENTRY).read_bytes()) == CODE_SHA
            and _digest(_file(ROOT, "src/oeal/models/pmsm.py").read_bytes()) == CORE_SHA,
            "Wang FPS benchmark/native code identity differs")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Wang FPS aggregate identity differs")
    p = Path(pdf_path).absolute()
    require(p.resolve() == p and p.is_file() and p.stat().st_size == w.PDF_BYTES,
            "wrong exact Wang FPS PDF path/size")
    pdf = _file(p.parent, p.name).read_bytes()
    require(pdf.startswith(b"%PDF-") and len(pdf) == w.PDF_BYTES
            and _digest(pdf) == w.PDF_SHA, "wrong exact Wang FPS PDF identity")
    r = _json(raw)
    require(r["doi"] == DOI and r["pdf_sha256"] == w.PDF_SHA
            and r["pdf_license"] == "CC BY 4.0" and r["code_sha256"] == CODE_SHA
            and r["transcription_sha256"] == _digest(w.TEXT.encode())
            and r["source_raw_rows"] == 0 and r["source_controller_reproduced"] is False
            and r["scientific_acceptance"] is False and r["hardware_acceptance"] is False,
            "Wang FPS source/scope differs")
    s = r["source_table"]
    require(s["iteration"] == [None, 64., 20.]
            and s["execution_us"] == [6.12, 101.61, 61.26]
            and s["max_speed_deviation"] == [26.9442,20.7761,19.6472]
            and s["position_std"] == [.0975,.017,.0136]
            and s["position_variance"] == [.0095,.0003,.0002]
            and s["position_variance_rounding_agreement"] == [True]*3
            and s["speed_std"] == [5.4053,3.0875,3.0251]
            and s["hypothetical_10khz_utilization_percent"] == s["execution_us"]
            and all(math.isclose(a,b/250*100) for a,b in
                    zip(s["sample_utilization_percent"],s["execution_us"],strict=True))
            and s["acceleration_position_peak_rad"] == [.565,.074,.075]
            and s["acceleration_20_vs_64_peak_difference_rad"] > 0.,
            "Wang FPS source timing/statistic semantics differ")
    c = r["conditional_math"]
    b = c["branches"]
    y = c["lyapunov"]
    require(c["phase_samples"] == 1028 and c["cost_evaluations"] == 41120
            and 0 <= c["max_reference_v"] < 1e-12
            and math.isclose(c["theoretical_resolution_rad"],math.pi/4096)
            and b["fixed"]["above_resolution"] == 0
            and 0 <= b["fixed"]["max_error_rad"] <= w.STEP+1e-12
            and b["literal_mutating_base"]["above_resolution"] == 1028
            and b["literal_mutating_base"]["max_error_rad"] > .1
            and c["reverse_without_sign_rad"] > 3.
            and c["reverse_sign_corrected_rad"] <= w.STEP+1e-12
            and c["zero_rejected"] is True and c["weak_emf_1mv_phase_rad"] > .7
            and c["strong_emf_1mv_phase_rad"] < .002
            and y["first_term_positive"] > 0 and y["vdot_positive"] > 0
            and y["surface_times_memory_gain_negative"] < 0
            and math.isclose(y["chi"],w.R/w.L/2)
            and math.isclose(c["wrapped_delta_rad"],.02),
            "Wang FPS math/negative scope differs")
    n = r["conditional_native"]
    rows = n["rows"]
    require(n["native_holds"] == 640 and
            [(a["pole_pairs_assumed"],a["rpm"]) for a in rows] ==
            [(p,rpm) for p in (2,4) for rpm in (1200.,1400.,1600.,-1200.)]
            and all(a["holds"] == 80
                    and all(_num(a[x]) and a[x]>=0 for x in (
                        "max_emf_reference_error_v","maximum_aligned_phase_rad",
                        "maximum_stale_phase_rad","maximum_unsigned_phase_rad"))
                    and a["max_emf_reference_error_v"]<3e-15
                    and a["maximum_aligned_phase_rad"]<=w.STEP+1e-12
                    and a["maximum_stale_phase_rad"]>.05
                    and (a["maximum_unsigned_phase_rad"]>3. if a["rpm"]<0
                         else a["maximum_unsigned_phase_rad"]<=w.STEP+1e-12)
                    for a in rows), "Wang FPS conditional native scope differs")
    return dict(report=r, result_sha=RESULT_SHA, code_sha=CODE_SHA, pdf_sha=w.PDF_SHA)


def _table(headers, rows):
    parts=["<table><thead><tr>"]
    parts.extend(f"<th>{_h(x)}</th>" for x in headers)
    parts.append("</tr></thead><tbody>")
    for row in rows:
        parts.append("<tr>")
        parts.extend(f"<td>{_h(f'{x:.7g}' if type(x) in (int,float) else x)}</td>"
                     for x in row)
        parts.append("</tr>")
    return "".join(parts)+"</tbody></table>"


def render_local_wang_fps(p):
    r=p["report"]
    s=r["source_table"]
    c=r["conditional_math"]
    n=r["conditional_native"]
    parts=[
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Wang 2026 IASMO/FPS-PLL 有限搜索</h4>",
        "<p>Actuators 15(3)134，17页精确出版 PDF，CC BY 4.0。"
        "仅本地审核原始论文；无原图、源波形或作者代码。</p><dl>",
        f"<dt>DOI</dt><dd>{_h(DOI)}</dd>",
        f"<dt>审核 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>审核结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        "</dl><h5>作者原论文表1及实验时标 · 非本地实测</h5>",
        "<p>实际实验4 kHz（250 µs）采样；假设原执行耗时在10 kHz保持不变的"
        "占用比例仅为条件算术，不代表作者做过10 kHz实验、完整控制环路时序或WCET。</p>",
    ]
    parts.append(_table(
        ["方法","候选次数","执行时间 µs","4 kHz 实验周期占用 %","假设10 kHz 占用 %",
         "最大速度偏差","位置标准差 rad","位置方差","速度标准差"],
        [(name,s["iteration"][i] if i else "不适用",s["execution_us"][i],
          s["sample_utilization_percent"][i],s["hypothetical_10khz_utilization_percent"][i],
          s["max_speed_deviation"][i],s["position_std"][i],s["position_variance"][i],
          s["speed_std"][i]) for i,name in enumerate(("传统SMO","64次搜索","20次搜索"))]))
    parts.append(f'<p>搜索次数减少 {s["iteration_reduction_percent"]:.6g}%；'
                 f'作者执行耗时减少 {s["execution_reduction_percent"]:.6g}%；'
                 '位置标准差平方与印刷方差3/3相容。加速实验正文的最大位置偏差'
                 '0.074→0.075 rad 为小幅增加，不应与标准差下降混淆。</p>')
    parts.extend([
        "<h5>独立数学 · 固定基础步长与流程图字面分支</h5>",
        f'<p>Eq.16代价函数，{c["phase_samples"]} 个角度（含精确轴边界），'
        f'{c["cost_evaluations"]} 次生成模型代价计算，与独立复数投影最大差'
        f'{c["max_reference_v"]:.7g} V。Eq.18/Fig.7 固定 π/8 基础步长；'
        'Fig.5 另示每级覆写基础步长，按字面再次指数衰减，保留两解释，'
        '不推断作者固件究竟用哪一种。</p>',
        _table(["搜索解释","最大角度误差 rad","超出 π/4096 分辨率条件次数"],
               [(label,c["branches"][k]["max_error_rad"],
                 c["branches"][k]["above_resolution"]) for k,label in (
                   ("fixed","固定基础步长"),("literal_mutating_base","字面覆写基础步长"))]),
        f'<p>理论分辨率 {c["theoretical_resolution_rad"]:.7g} rad；逆转不校正'
        f'{c["reverse_without_sign_rad"]:.7g} rad，已知方向校正'
        f'{c["reverse_sign_corrected_rad"]:.7g} rad；零反电动势拒绝。'
        f'同1 mV扰动下，1 mV弱EMF误差{c["weak_emf_1mv_phase_rad"]:.7g} rad、'
        f'1 V强EMF误差{c["strong_emf_1mv_phase_rad"]:.7g} rad；'
        '数学条件数示例，不是实测噪声。跨周界差分原值'
        f'{c["raw_wrap_delta_rad"]:.7g} rad，圆周修正{c["wrapped_delta_rad"]:.7g} rad。</p>',
        "<h5>Eq.13/14 证明前提的条件反例 · 不等于作者系统不稳定</h5>",
        f'<p>假设 χ=R/(2L)={c["lyapunov"]["chi"]:.7g}，表面和误差反号时'
        f'第一项为正 {c["lyapunov"]["first_term_positive"]:.7g}；'
        f'积分历史与当前表面乘积 {c["lyapunov"]["surface_times_memory_gain_negative"]:.7g}'
        f' 可为负。单位示例系数下瞬时 Vdot={c["lyapunov"]["vdot_positive"]:.7g}。'
        '只表明印刷系数符号不足以单独推出各项符号，不声明实际调参或论文硬件错误。</p>',
        "<h5>OEAL 原生条件端口 · 已知真实导数，不是作者SMO估计</h5>",
        f'<p>{n["native_holds"]} 个原生周期，8组等转矩平衡条件；源 R=.27 Ω、'
        'Ld=Lq=.68 mH、磁链=.012475 Wb、250 µs；极对数2/4及惯量.001 kg·m²为'
        '测试假设，Iq=2 A。dq真实状态导数还原EMF，不是采样电流差分或作者SMO。'
        '错一拍使用上一时刻EMF，反向未校正使用无方向扇区判据。</p>',
        _table(["假设极对数","转速 rpm","周期","EMF独立误差 V","同拍相位 rad",
                "旧一拍相位 rad","无方向修正 rad"],
               [(a["pole_pairs_assumed"],a["rpm"],a["holds"],
                 a["max_emf_reference_error_v"],a["maximum_aligned_phase_rad"],
                 a["maximum_stale_phase_rad"],a["maximum_unsigned_phase_rad"])
                for a in n["rows"]]),
        "<p>作者极对数、SMO增益、滤波/PLL配置、ADC/PWM时序、母线及原始数据未确认；"
        "无原作者完整控制器、科学或独立硬件验收。不将源统计与条件端口混为一谈。</p></div>",
    ])
    return "".join(parts)
