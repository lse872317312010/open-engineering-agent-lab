"""Private Wang SSFM aggregate projection; no source figure or raw data."""
import json
import math
from pathlib import Path

from benchmarks import frontier_wang_ssfm as wang
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = wang.DOI
ENTRY = "benchmarks/frontier_wang_ssfm.py"
ROOT = Path(wang.__file__).resolve().parents[1]
REVIEWED_CODE_SHA = "ecee5ac65d0dbdbfb4066a4d740a753233268cd3c0643e0f436e5301c6efb70c"
REVIEWED_RESULT_SHA = "b17b61c4fd14c1d400aac6e787d4e1986d988fcf8adaa979487325df807ed0a0"


def _json(raw):
    def unique(items):
        out = {}
        for k, v in items:
            require(k not in out, "duplicate Wang SSFM JSON key")
            out[k] = v
        return out

    out = json.loads(raw, object_pairs_hook=unique)
    require(
        type(out) is dict
        and (json.dumps(out, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Wang SSFM JSON",
    )
    return out


def _finite(x):
    return type(x) in (float, int) and math.isfinite(x)


def load_wang_ssfm_projection(result_path, result_sha, pdf_path, catalog_row):
    """Bind exact authorized PDF, reviewed code and aggregate; no decoder."""
    require(result_sha == REVIEWED_RESULT_SHA, "reviewed Wang SSFM result identity required")
    e = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["input_policy"] == "operator_local"
        and catalog_row["intake_cohort"] == "frontier_dec30"
        and e is not None and e["path"] == ENTRY,
        "catalog does not bind reviewed Wang SSFM entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(e["sha256"] == code_sha == REVIEWED_CODE_SHA,
            "reviewed Wang SSFM entrypoint bytes differ")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == result_sha, "Wang SSFM aggregate result identity differs")
    pp = Path(pdf_path).absolute()
    source = _file(pp.parent, pp.name)
    wang.source_identity(source)
    r = _json(raw)
    require(
        r["doi"] == DOI and r["source_url"] == wang.URL
        and r["source_pdf_sha"] == wang.PDF_SHA
        and r["fig_rgb_sha"] == wang.FIG_SHA
        and r["model_sha"] == wang.MODEL_SHA
        and r["fs_lt_fc"] is True
        and r["license"] == "CC BY-ND 4.0; no source derivative redistributed"
        and r["full_publication_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Wang SSFM source/scope identity differs",
    )
    s = r["source_display"]
    require(
        s["marker_count"] == 33 and s["positive_count"] == s["negative_count"] == 16
        and s["mirror_center_max"] == 0.
        and math.isclose(s["source_reported_r2"], .998)
        and round(s["signed_display_r2"], 3) == .998
        and .86 < s["positive_display_fit"]["r2"] < .87
        and .16 < s["plot_tail_slope"] < .17
        and s["literal_table"]["overlap_fit"] == 1
        and s["half_visc_conditional"]["overlap_fit"] == 10
        and s["swapped_conditional"]["overlap_fit"] == 2,
        "Wang SSFM display ambiguity/metric differs",
    )
    sv = s["positive_relative_parameter_singular_values"]
    require(
        len(sv) == 4 and all(_finite(a) and a > 0 for a in sv)
        and sv == sorted(sv, reverse=True)
        and s["positive_relative_condition"] > 1e12
        and math.isclose(s["positive_relative_condition"], sv[0] / sv[-1]),
        "Wang SSFM relative parameter sensitivity differs",
    )
    require([a["plot_speed"] for a in s["samples"]] == [.05, .1, .5, 1., 2.],
            "Wang SSFM selected display aperture scope differs")
    for a in s["samples"]:
        for k in ("marker_display", "fitted_display"):
            require(len(a[k]) == 2 and all(_finite(x) for x in a[k]) and a[k][0] < a[k][1],
                    "Wang SSFM selected display interval differs")
        require(_finite(a["literal_table"]), "Wang SSFM table value differs")
    f = r["filter"]
    require(
        r["compiled_probes"] == 4001 and r["static_error"] < 1e-14
        and r["odd_error"] == 0. and r["min_dissipation"] >= 0
        and math.isclose(r["near_zero_derivative"], 22.21348)
        and f["steps"] == 2000 and f["max_independent_error"] < 1e-12
        and f["no_sample_clock"] is True and f["step90_samples"] == 728
        and 316 < f["steady_time_constant_samples"] < 317,
        "Wang SSFM compiler/filter scope differs",
    )
    n = r["native_conditional"]
    cases = n["cases"]
    require(
        n["holds"] == 1280 and n["clock_s"] == .0001
        and n["source_plant"] is False and math.isclose(n["assumed_torque_constant"], .6)
        and [a["branch"] for a in cases] == [
            "matched", "no_compensation", "sign_reversed", "double_viscous"
        ]
        and sum(a["holds"] for a in cases) == n["holds"]
        and all(a["holds"] == 320 for a in cases)
        and all(_finite(a[k]) and a[k] >= 0 for a in cases
                for k in ("max_speed_change", "rms_speed_change"))
        and cases[0]["max_speed_change"] == 0.
        and cases[2]["max_speed_change"] > cases[1]["max_speed_change"] > .07
        and cases[3]["max_speed_change"] > .03,
        "Wang SSFM synthetic native scope differs",
    )
    return dict(result_sha=result_sha, code_sha=code_sha, source_sha=wang.PDF_SHA, report=r)


def render_local_wang_ssfm(p):
    r = p["report"]
    s = r["source_display"]
    f = r["filter"]
    n = r["native_conditional"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Wang SSFM 关节摩擦补偿</h4>",
        "<p>JRM 2026，第38卷，928–937页；核对精确出版 PDF、Fig.5 原始 RGB 像素。"
        "CC BY-ND 4.0：不分发原图、修改图或原始数据；以下仅独立数值摘要。"
        "未取得作者原始测量日志、不宣称原控制器或独立硬件验证。</p><dl>",
        f"<dt>DOI</dt><dd>{_h(DOI)}</dd>",
        f"<dt>审核 PDF SHA-256</dt><dd><code>{_h(p['source_sha'])}</code></dd>",
        f"<dt>审核结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>Fig.5 RGB SHA-256（不展示图像）</dt><dd><code>{_h(wang.FIG_SHA)}</code></dd></dl>",
        "<h5>真实源图显示区间 · 并非原始测量</h5>",
        "<p>Fig.5 横轴 r/s、纵轴 N，正文用 rad/s、表1力矩 Nm；表中临界速度 m/s，"
        "粘性系数标注 Nm/s。数字同坐标比较是条件性诊断，不擅自换算。</p>",
        f"<p>显示标记 {s['marker_count']} 个：正向 {s['positive_count']}、"
        f"负向 {s['negative_count']}、零点 1；正负显示中心镜像差最大 "
        f"{s['mirror_center_max']:.6g}。正文只描述正向16个速度工况，"
        "不把这16个镜像标记当作独立负向实测。</p>",
        f"<p>正侧红线与蓝色标记中心 R²={s['positive_display_fit']['r2']:.9f}；"
        f"带镜像和零点的显示 R²={s['signed_display_r2']:.9f}，四舍五入为作者报告 "
        f"{s['source_reported_r2']:.3f}。不证明作者原始 R² 计算方式。</p>",
        f"<p>显示尾段斜率 {s['plot_tail_slope']:.9g}、截距 {s['plot_tail_intercept']:.9g}；"
        "表1 Fc=.70644 Nm、Fs=.62438 Nm（Fs&lt;Fc，保留原序）、"
        f"σ=.36018（显示斜率比 {s['plot_tail_sigma_ratio']:.6g}）。"
        "仅数字比较，不认定论文错误，不调参强制吻合。</p>",
        "<table><thead><tr><th>显示速度 r/s</th><th>标记显示 N 区间</th>"
        "<th>红线显示 N 区间</th><th>表1公式条件力矩 Nm</th></tr></thead><tbody>",
    ]
    for a in s["samples"]:
        lo, hi = a["marker_display"]
        fl, fh = a["fitted_display"]
        parts.append(
            f"<tr><td>{a['plot_speed']:.3g}</td><td>{lo:.6f}–{hi:.6f}</td>"
            f"<td>{fl:.6f}–{fh:.6f}</td><td>{a['literal_table']:.6f}</td></tr>"
        )
    parts += [
        "</tbody></table><p>可见像素加2像素孔径；红线有遮挡，不是原始数据置信区间。"
        "仅展示5个选定显示区间，零点红线接近竖直，不作单列量化。</p>",
        "<table><thead><tr><th>条件表1分支</th><th>与16个正侧红线区间相交</th>"
        "<th>红线中心数值 RMSE（条件）</th></tr></thead><tbody>",
    ]
    for key, name in (
        ("literal_table", "原表数值"), ("half_visc_conditional", "粘性系数减半（未证实）"),
        ("swapped_conditional", "交换 Fc/Fs（未证实）")
    ):
        a = s[key]
        parts.append(f"<tr><td>{_h(name)}</td><td>{a['overlap_fit']}/16</td>"
                     f"<td>{a['fit_center_rmse']:.6g}</td></tr>")
    sv = ", ".join(f"{x:.6g}" for x in s["positive_relative_parameter_singular_values"])
    parts += [
        "</tbody></table>",
        f"<p>正侧相对参数敏感度奇异值 [{sv}]，"
        f"数值条件数 {s['positive_relative_condition']:.6g}；"
        "有限差分的近零方向，不在浮点数值底限宣称精确秩，不恢复作者拟合参数。</p>",
        "<h5>独立数学与 Kalman 条件递推 · 无作者采样时钟</h5>",
        f"<p>4001 个编译探针，独立公式差 {r['static_error']:.6g}；"
        f"奇性差 {r['odd_error']:.6g}、最小耗散 {r['min_dissipation']:.6g}；"
        f"假设角速度单位时零点导数 {r['near_zero_derivative']:.6g}。"
        "数学奇延拓不是实测反向摩擦。</p>",
        f"<p>Q=1e−6、R=.1、P0=1；{f['steps']} 次无噪声独立信息形式递推，"
        f"最大差 {f['max_independent_error']:.6g}。稳态增益 {f['steady_gain']:.9g}，"
        f"时间常数 {f['steady_time_constant_samples']:.6g} 个样本，"
        f"零值前置1000样本后90%阶跃耗时 {f['step90_samples']} 个样本；"
        "没有原作者采样周期，不换算秒，不宣称原滤波实验。</p>",
        "<h5>合成 OEAL 原生 dq 植物 · 非来源闭环</h5>",
        f"<p>{n['holds']} 次原生保持子步，假设 100 µs、Kt=.6 Nm/A、"
        "R=.5Ω、Ld=Lq=3mH、ψ=.1Wb、p=4、J=.02kg·m²；"
        "固定初始摩擦负载、各分支各自电气平衡，非同起点闭环暂态比较，"
        "无作者电机/惯量/控制时序。</p>",
        "<table><thead><tr><th>条件分支</th><th>保持步</th>"
        "<th>1ms 最大速度变化 rad/s</th><th>RMS 速度变化 rad/s</th>"
        "</tr></thead><tbody>",
    ]
    names = ("匹配", "无补偿", "反号", "重复粘性")
    for name, a in zip(names, n["cases"], strict=True):
        parts.append(f"<tr><td>{name}</td><td>{a['holds']}</td>"
                     f"<td>{a['max_speed_change']:.6g}</td>"
                     f"<td>{a['rms_speed_change']:.6g}</td></tr>")
    parts += [
        "</tbody></table>",
        "<p>作者 Fig.10 峰值换向位置误差 0.27→0.25°，Fig.11 电流误差 "
        "19.35→8.59 mA：仅原文报告，不与合成端口结果混同比较。"
        "作者真实 Kt、惯量、原始日志、控制/滤波时钟与 Firefly 拟合输入仍缺失；"
        "不宣称原科研完整验收或独立硬件验证。</p></div>",
    ]
    return "".join(parts)
