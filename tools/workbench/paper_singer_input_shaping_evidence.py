"""Private aggregate of reviewed Singer/Seering classic 7.5 indexed-source diagnostic."""

import json
import math
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1115/1.2894142"
TITLE = "Preshaping command inputs to reduce system vibration"
CODE = "benchmarks/classic_singer_input_shaping.py"
CODE_SHA = "a3ff314a422b3ccde4f2a3b4eaecb757758d600dd5fa6eb5303e4af513d305af"
RESULT_SHA = "5ccc1973f0da8b4d2079fa14a2859e1ffcdfa4f4fe5b91e324352dec9ebea95a"
TRANS_SHA = "a520c6fb7e671ced0c3eed628238ddbc17472294f8253799b920aebde0be0a0f"
MODEL_SHA = "7b177017ee67f71d477b213514c88f442aecbcea54eaa8e930f62e4f3266bff1"
PINS = {
    CODE: CODE_SHA,
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/ir.py": "cd48428285886634162285207235cc74f1ee97beb807a164664359f28302f54b",
}


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _band(x):
    require(
        isinstance(x, list)
        and len(x) == 2
        and all(_number(a) for a in x)
        and 0.4 <= x[0] <= 1 <= x[1] <= 1.600000000000001,
        "Singer connected bandwidth interval differs",
    )


def load_singer_input_shaping_projection(result_path, result_sha, historical_row):
    """Verify exact report and code, never recompute, fetch PDF or execute benchmark."""
    require(
        isinstance(historical_row, dict)
        and historical_row.get("id") == "7.5"
        and historical_row.get("title") == TITLE
        and historical_row.get("source_pointer") == "https://doi.org/" + DOI
        and historical_row.get("source_status") == "exact_source_pending"
        and historical_row.get("source_artifact_sha256") == ""
        and historical_row.get("scientific_acceptance") == "not_evaluated",
        "Singer canonical classic7.5 source gate differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Singer input-shaping aggregate required")
    for path, identity in PINS.items():
        require(
            _digest(_file(ROOT, path).read_bytes()) == identity,
            "Singer reviewed code identity differs",
        )
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Singer reviewed result bytes differ")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["schema"] == "oeal.classic-singer-source-diagnostic/1"
        and r["doi"] == DOI
        and r["transcription_sha256"] == TRANS_SHA
        and r["model_spec_sha256"] == MODEL_SHA
        and r["scientific_acceptance"] == "not_evaluated"
        and r["hardware_acceptance"] is False
        and r["source_text_scope"] == "approximate Fig3/5/7 narrative thresholds, no plot readback",
        "Singer report identity or acceptance scope differs",
    )
    s = r["source"]
    require(
        s["edition"] == "ASME JDSMC 112(1), 76–82, 1990"
        and s["kind"] == "indexed_exact_journal_body"
        and s["pdf_byte_identity_checked"] is False
        and s["original_drs_data_available"] is False
        and s["precursor_not_journal"] is True
        and s["commercial_rights_confirmed"] is False
        and s["direct_access"] == "CiteSeerX HTTP 429; MIT repository download HTTP 405",
        "Singer source access/edition scope differs",
    )
    require(
        r["design_frequency_hz"] == 50
        and r["frequency_ratio_grid"] == [0.4, 1.6, 0.002]
        and r["static_conditions"] == 5409
        and r["source_text_approx_bands"] == [[-0.05, 0.05], [-0.2, 0.2], [-0.3, 0.4]]
        and _number(r["compiled_complex_parity_max"])
        and 0 <= r["compiled_complex_parity_max"] < 1e-12
        and r["native_scope"] == "synthetic canonical second-order unit-DC-gain mode; no DRS plant",
        "Singer design or scope differs",
    )
    bands = r["frequency_bands"]
    require(
        [(b["damping"], b["order"]) for b in bands]
        == [(z, n) for z in (0.0, 0.05, 0.2) for n in (1, 2, 3)],
        "Singer frequency inventory differs",
    )
    for b in bands:
        _band(b["complex_sum_band"])
        _band(b["displacement_envelope_band"])
        require(
            b["impulses"] == b["order"] + 1 == len(b["amplitudes"])
            and all(_number(a) and a > 0 for a in b["amplitudes"])
            and math.isclose(sum(b["amplitudes"]), 1, abs_tol=1e-12)
            and _number(b["nominal_fraction"])
            and 0 <= b["nominal_fraction"] < 1e-12
            and _number(b["delay_s"])
            and b["delay_s"] > 0,
            "Singer amplitudes or nominal residual differ",
        )
    require(r["nominal_damping_005_bands"] == bands[3:6], "Singer .05 damping bands differ")
    damp = r["damping_cases"]
    require(
        [(a["order"], a["actual_damping"]) for a in damp]
        == [(n, z) for n in (1, 2, 3) for z in (0, 0.025, 0.05, 0.1, 0.15, 0.2)]
        and all(_number(a["residual_fraction"]) and a["residual_fraction"] >= 0 for a in damp),
        "Singer damping inventory differs",
    )
    native = r["native_cases"]
    require(
        [(v["order"], v["frequency_hz"], v["damping"]) for v in native]
        == [
            (n, f, z) for n in (1, 2, 3) for f, z in ((50, 0.05), (45, 0.05), (60, 0.05), (50, 0.2))
        ]
        and sum(v["steps"] for v in native) == 12175,
        "Singer native case inventory differs",
    )
    for v in native:
        require(
            all(
                _number(v[k]) and v[k] >= 0
                for k in (
                    "native_envelope",
                    "closed_form_envelope",
                    "native_absolute_error",
                    "tail_decay_error",
                )
            )
            and abs(v["native_envelope"] - v["closed_form_envelope"]) == v["native_absolute_error"]
            and max(v["native_absolute_error"], v["tail_decay_error"]) < 1e-7,
            "Singer native reference error differs",
        )
    multi = r["two_mode_convolution"]
    require(
        [(v["frequency_hz"], v["damping"]) for v in multi] == [(50, 0.05), (120, 0.08)]
        and multi[1]["first_only"] > 0.3
        and all(v["combined"] < 1e-12 for v in multi)
        and r["combined_impulses"] == 9
        and _number(r["combined_duration_s"]),
        "Singer multimode result differs",
    )
    neg = r["timing_and_weight_negatives"]
    require(
        [v["order"] for v in neg] == [1, 2, 3]
        and all(
            0 <= v["ideal"] < 1e-12
            and v["fixed_1ms_epoch"] > 1e-4
            and v["wrong_weight_order"] > 0.1
            for v in neg
        ),
        "Singer timing/weight negative differs",
    )
    return dict(report=r, result_sha=result_sha, code_sha=CODE_SHA, transcription_sha=TRANS_SHA)


def render_local_singer_input_shaping(projection):
    r = projection["report"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Singer/Seering 1990 经典7.5 · 输入整形</h4>",
        "<p>只核对已索引的 ASME 原期刊正文（76–82页）及作者文字描述。"
        "期刊 PDF 下载 HTTP 429，MIT 1988 前驱报告下载 HTTP 405；"
        "未取得精确 PDF 字节、源图像或原 DRS 仿真数据。前驱报告不替代期刊。"
        "历史清单 PDF 待核状态保持不变。本面板不重跑程序，不包含论文原图或原始时序。</p><dl>",
        f"<dt>独立公式转录 SHA-256</dt><dd><code>{_h(projection['transcription_sha'])}</code></dd>",
        f"<dt>编译/仿真代码 SHA-256</dt><dd><code>{_h(projection['code_sha'])}</code></dd>",
        f"<dt>私有汇总结果 SHA-256</dt><dd><code>{_h(projection['result_sha'])}</code></dd></dl>",
        "<p>50 Hz 合成单模态；正权重和为1，半阻尼周期延迟。5409 条频率/阻尼/阶数组合，"
        "OEAL 编译正交相量求和与独立复指数参考一致，最大差 "
        f"{r['compiled_complex_parity_max']:.3e}。位移包络另保留 1/√(1−ζ²) 因子。"
        "不复制原论文曲线；以下为本次计算的连续网格区间。</p>",
        "<table><thead><tr><th>阻尼比</th><th>脉冲数</th><th>相量残差&lt;5%频率比</th>"
        "<th>位移包络&lt;5%频率比</th><th>命令延迟 ms</th></tr></thead><tbody>",
    ]
    for v in r["frequency_bands"]:
        a, b = v["complex_sum_band"]
        c, d = v["displacement_envelope_band"]
        parts.append(
            f"<tr><td>{v['damping']:.2f}</td><td>{v['impulses']}</td>"
            f"<td>{a:.3f}–{b:.3f}</td><td>{c:.3f}–{d:.3f}</td>"
            f"<td>{1000 * v['delay_s']:.3f}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><p>源正文约 ±5%、±20%、−30%/+40% 的频率鲁棒性文字说明"
            "与独立 ζ=.2 条件近似相容，不能外推到所有阻尼；ζ=.05、四脉冲位移包络带仅 "
            "0.746–1.266。命令频率和真实模态频率不一致时仍可能有残振。</p>",
            "<table><thead><tr><th>脉冲数</th><th>实际阻尼（设计=.05）</th>"
            "<th>残余位移包络 %</th></tr></thead><tbody>",
        ]
    )
    for d in r["damping_cases"]:
        parts.append(
            f"<tr><td>{d['order'] + 1}</td><td>{d['actual_damping']:.3f}</td>"
            f"<td>{100 * d['residual_fraction']:.6g}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><h5>独立原生状态积分与负例</h5>",
            f"<p>12 个 OEAL RK4 条件，12175 个积分步，解析残振包络最大差 "
            f"{max(v['native_absolute_error'] for v in r['native_cases']):.3e}，"
            f"尾段衰减最大差 {max(v['tail_decay_error'] for v in r['native_cases']):.3e}。"
            "合成二阶单位直流增益模态，不是原始 DRS 装置。</p>",
            "<table><thead><tr><th>脉冲数</th><th>模态频率 Hz</th><th>真实阻尼</th>"
            "<th>原生残振 %</th><th>解析残振 %</th></tr></thead><tbody>",
        ]
    )
    for v in r["native_cases"]:
        parts.append(
            f"<tr><td>{v['order'] + 1}</td><td>{v['frequency_hz']}</td>"
            f"<td>{v['damping']:.2f}</td><td>{100 * v['native_envelope']:.6g}</td>"
            f"<td>{100 * v['closed_form_envelope']:.6g}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><table><thead><tr><th>脉冲数</th><th>理想残振 %</th>"
            "<th>1ms 时间量化 %</th><th>错误权重倒序 %</th></tr></thead><tbody>",
        ]
    )
    for v in r["timing_and_weight_negatives"]:
        parts.append(
            f"<tr><td>{v['order'] + 1}</td><td>{100 * v['ideal']:.3e}</td>"
            f"<td>{100 * v['fixed_1ms_epoch']:.4f}</td>"
            f"<td>{100 * v['wrong_weight_order']:.4f}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>独立 50/120 Hz 双模态卷积共9脉冲，120 Hz 第一模态整形残振 "
        f"{100 * r['two_mode_convolution'][1]['first_only']:.4f}% 转为 "
        f"{100 * r['two_mode_convolution'][1]['combined']:.3e}%。"
        "这是合成两个独立模态的条件性结果；实际关节存在非线性、变负载和控制器限幅。"
        "1ms 量化为独立假设，不是作者采样；输入整形是命令滤波，不是物理脉冲冲击。"
        "原文报告 DRS 模拟器 25 倍降低残振，原模型和原时序未取得，因此没有重现作者结果。"
        "<strong>原始科学及独立硬件验收尚未评价，不能视为通过。</strong> 不声明商用权利。</p></div>"
    )
    return "".join(parts)
