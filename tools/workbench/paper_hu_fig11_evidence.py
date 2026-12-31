"""Private Hu Fig.11 exact-source peak ranges and conditional native summaries, no traces."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.1109/tte.2025.3619989"
ROW_SHA = "d8aa9207c9d028dae6b951c43c6385defe8bf478e0533c2cc0a5b11a5c3b0200"
MANIFEST_SHA = "7277f2d041fe05ee2ae5e2233f304862ad116179627bfdca576bb2a4beafadf6"
RESULT_SHA = "30d9b63a3ce697084f3815b02040914b646fca8fd536b08f7204a48f31f0cd25"
CODE_SHA = "5ccacce25408ccb3537a226cbcc02b81b6938228f99e6084ce9fae94016bd455"
PDF_SHA = "785cbaadc2ccc0520bf99ac14cf90da2f4a531fa864be0dd7e69eea1be5c02f6"
ROOT = Path(__file__).resolve().parents[2]
PINS = {
    "benchmarks/ab3_hu.py": "125768623a71e5e0343c6496029aab7a855de7f4b69e805bde755d5de167842e",
    "benchmarks/ab4_hu.py": "fe9770a7ca67726ab4b166289b2cccab6c4c1be6205199d10a808b52fa122895",
    "benchmarks/ab4_hu_facts.json": (
        "012928eba004d30278b1d91f7275b23b212339a17d20607030987d6beb3be16e"
    ),
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
ENTRY = "benchmarks/hu_fig11_pattern_peaks.py"
PATTERNS = {
    "ab": ("0.2", "0.3", "0.4"),
    "dq": ("0.2", "0.3", "0.4"),
    "dual": ("0.2", "0.3", "0.4", "0.5"),
}
ALPHAS = ("0.0", "0.1")


def _validate(r):
    require(
        r["schema"] == "oeal.hu-fig11-pattern-peaks/1"
        and r["doi"].lower() == DOI
        and r["source_sha256"] == PDF_SHA
        and r["source_kind"] == "institutional accepted manuscript; not VOR"
        and r["code_sha256"] == CODE_SHA
        and r["dependency_sha256"] == PINS
        and r["hardware_acceptance"] is False
        and r["scientific_acceptance"] is False,
        "Hu Fig11 identity or acceptance differs",
    )
    src, native = r["source_peaks"], r["native_conditional"]
    require(
        set(src) == set(PATTERNS) and set(native) == set(ALPHAS),
        "Hu Fig11 condition inventory differs",
    )
    rows = []
    for pattern, ks in PATTERNS.items():
        require(set(src[pattern]) == set(ks), "Hu Fig11 source pattern inventory differs")
        for alpha in ALPHAS:
            require(
                set(native[alpha]) == set(PATTERNS) and set(native[alpha][pattern]) == set(ks),
                "Hu Fig11 native inventory differs",
            )
        for k in ks:
            s = src[pattern][k]
            lo, hi = s["peak_display_1pt_A"]
            wide_lo, wide_hi = s["peak_display_2pt_A"]
            require(
                wide_lo < lo < s["peak_center_A"] < hi < wide_hi,
                "Hu Fig11 source display interval differs",
            )
            for alpha in ALPHAS:
                v = native[alpha][pattern][k]
                rows.append(v)
                require(
                    v["pattern"] == pattern
                    and float(k) == v["K"]
                    and float(alpha) == v["conditional_alpha_A"]
                    and v["wrong_angle_epoch"] is False
                    and v["first_response_sample"] == 2
                    and v["first_new_word_epoch"] == 3
                    and v["native_holds"] == 34
                    and v["samples"] == 18
                    and v["within_source_1pt"] == (lo <= v["q_peak_A"] <= hi)
                    and v["within_source_2pt"] == (wide_lo <= v["q_peak_A"] <= wide_hi)
                    and 0 <= v["max_native_analytic_A"] < 1e-10
                    and v["max_abs_d_A"] < 1e-10
                    and v["voltage_margin_v"] > 0,
                    "Hu Fig11 native scope or interval comparison differs",
                )
    require(
        len(rows) == 20
        and sum(v["within_source_1pt"] for v in rows) == 14
        and sum(v["within_source_2pt"] for v in rows) == 20,
        "Hu Fig11 aggregate counts differ",
    )
    paired = r["paired_peak_comparisons"]
    require(set(paired) == {"0.2", "0.3", "0.4"}, "Hu Fig11 paired inventory differs")
    for k, cases in paired.items():
        require(set(cases) == {"ab", "dq"}, "Hu Fig11 paired pattern differs")
        for v in cases.values():
            expected = "constant_higher" if k == "0.4" else "unresolved_overlap"
            require(
                v["source_1pt_order"] == v["source_2pt_order"] == expected
                and all(v["conditional_peak_difference_A"][a] > 0 for a in ALPHAS),
                "Hu Fig11 ranking scope differs",
            )
    neg = r["wrong_angle_negative"]
    require(
        neg["wrong_angle_epoch"] is True
        and neg["first_response_sample"] == 1
        and neg["first_new_word_epoch"] == 3
        and neg["max_abs_d_A"] > 0.25,
        "Hu Fig11 wrong-angle diagnostic differs",
    )


def load_hu_fig11_projection(result_path, result_sha, pdf_path, catalog_row, manifest_row):
    require(
        type(catalog_row) is dict
        and document_hash(catalog_row) == ROW_SHA
        and type(manifest_row) is dict
        and document_hash(manifest_row) == MANIFEST_SHA,
        "canonical Hu Fig11 catalog or manifest row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Hu Fig11 result required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(len(raw) == 24416 and _digest(raw) == RESULT_SHA, "Hu Fig11 result bytes differ")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Hu Fig11 aggregate",
    )
    _validate(r)
    path = Path(pdf_path).absolute()
    require(
        path.is_file() and path.resolve() == path and path.stat().st_size == 4287763,
        "missing, linked or changed Hu Fig11 accepted manuscript",
    )
    pdf = path.read_bytes()
    require(
        len(pdf) == 4287763 and pdf.startswith(b"%PDF-") and _digest(pdf) == PDF_SHA,
        "Hu Fig11 accepted manuscript bytes differ",
    )
    for path, digest in (PINS | {ENTRY: CODE_SHA}).items():
        require(
            _digest(_file(ROOT, path).read_bytes()) == digest,
            "Hu Fig11 runner or native dependency bytes differ",
        )
    return r


def _interval(pair):
    return f"[{pair[0]:.4f}, {pair[1]:.4f}]"


def render_local_hu_fig11(r):
    src, native = r["source_peaks"], r["native_conditional"]
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="hu-fig11-pattern-peaks">',
        "<h4>Hu · Fig.11 三种更新模式的显示峰值与条件原生复验</h4>",
        "<p>精确机构库接收稿（非 VOR）；仅汇总原图矢量显示峰值和既有派生计算，"
        "不分发原图、PDF、栅格、原始波形，也不在此重跑仿真。"
        "原图轴为电流；依据 1.6→6.6 A 阶跃及相邻 Fig.12 描述，条件解释为 q 轴；"
        "Fig.11 没有可见 d 轴轨迹。</p>",
        f"<p>源PDF <code>{PDF_SHA}</code><br>审核运行器 <code>{CODE_SHA}</code><br>"
        f"派生汇总 <code>{RESULT_SHA}</code></p>",
        "<h5>显示峰值区间与条件仿真峰值 (A)</h5>",
        "<p>±1pt 与 ±2pt 是确定性的显示坐标容差，不是统计置信区间或 ADC 精度。"
        "Fig.11 未给出 α_A 和真实永磁磁链；α_A=0.1（无量纲）沿用 Fig.12 历史约定，"
        "按 α_A/Ts 换算（另验 α_A=0），"
        "磁链 0.08853484 Wb 是既有代理值，不是 Fig.11 拟合或实测。"
        "固定转速、理想平均电压、n=2/m=1 时钟；历史条件化 DC-identity 归一 β=|p+q|²，"
        "并非逐字印刷式14轨迹；Thy 按物理经过角度 ωe·Th 而非字面 i/n 变体，反馈缩放 RA/L。"
        "不裁定原作者表达式或固件。</p>",
        "<table><thead><tr><th>模式</th><th>K</th><th>显示中心</th><th>±1pt 区间</th>"
        "<th>±2pt 区间</th><th>α_A=0 峰值</th><th>α_A=0.1 峰值</th>"
        "<th>1pt/2pt 内（两条件）</th></tr></thead><tbody>",
    ]
    names = {"ab": "固定 αβ", "dq": "固定 dq", "dual": "双更新"}
    for p, ks in PATTERNS.items():
        for k in ks:
            s = src[p][k]
            a, b = (native[alpha][p][k] for alpha in ALPHAS)
            narrow = sum(int(v["within_source_1pt"]) for v in (a, b))
            wide = sum(int(v["within_source_2pt"]) for v in (a, b))
            parts.append(
                f"<tr><td>{names[p]}</td><td>{k}</td><td>{s['peak_center_A']:.4f}</td>"
                f"<td>{_interval(s['peak_display_1pt_A'])}</td>"
                f"<td>{_interval(s['peak_display_2pt_A'])}</td>"
                f"<td>{a['q_peak_A']:.4f}</td><td>{b['q_peak_A']:.4f}</td>"
                f"<td>{narrow}/2；{wide}/2</td></tr>"
            )
    parts += [
        "</tbody></table>",
        "<p>10 个显示峰值，20 个条件仿真：14/20 落入 ±1pt，20/20 落入 ±2pt。"
        "落入显示范围不是完整实验复现。</p>",
        "<h5>K 相同的固定模式减双更新峰值</h5>",
        "<table><thead><tr><th>K</th><th>固定模式</th><th>显示中心差 (A)</th>"
        "<th>±1pt/±2pt 排序</th><th>条件α_A=0 / 0.1 差 (A)</th></tr></thead><tbody>",
    ]
    for k, cases in r["paired_peak_comparisons"].items():
        for p, v in cases.items():
            order = (
                "固定较高（两容差）" if v["source_2pt_order"] == "constant_higher" else "重叠未决"
            )
            a, b = (v["conditional_peak_difference_A"][alpha] for alpha in ALPHAS)
            parts.append(
                f"<tr><td>{k}</td><td>{names[p]}</td>"
                f"<td>{v['source_peak_center_difference_A']:.4f}</td>"
                f"<td>{order}</td><td>{a:.4f} / {b:.4f}</td></tr>"
            )
    n = r["wrong_angle_negative"]
    parts += [
        "</tbody></table>",
        "<p>K=0.2、0.3 源图排序在两容差下均未决；K=0.4 两固定模式峰值较高，"
        "两容差下均可区分；不把条件仿真排序外推为所有源工况。</p>",
        "<h5>独立条件原生诊断 · 非实际 PWM 量测</h5>",
        "<p>每组 18 个采样、34 次原生保持，首响应样本2，首新字时标3；"
        "错误角度时标反例首响应样本1但新字仍为3。"
        f"反例峰值 {n['q_peak_A']:.6f} A 低于对应有效时标 "
        f"{native['0.1']['dual']['0.4']['q_peak_A']:.6f} A，"
        f"但最大 |d|={n['max_abs_d_A']:.6f} A；原图未记录 d，"
        "不能由该反例反推作者真实时序。科学和硬件尚未验收。</p></section>",
    ]
    return "".join(parts)
