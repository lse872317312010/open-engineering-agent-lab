"""Private Armstrong classic 6.3 bounded positive-history diagnostic, no old receipt replay."""

# ruff: noqa: E501  # Reviewed fingerprints.
import json
import math
from pathlib import Path

from oeal.ir import document_hash
from oeal.paper_experiments import catalog
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1016/0005-1098(94)90209-7"
HISTORICAL_SHA = "04a8b4ab8e678b1c6a6c8b57c71b7645223acec0bb64050cc399446b69398fab"
PDF_SHA = "b132990f09161b9caa83f6066db9834ff670de3232b7027c015d6f5c12b86105"
OLD_RECEIPT = "6a4ccb29ab7043b79415be739d9c8597a2dbf0ee15f60998a5981ee231f581df"
RESULT_SHA = "5778968869be93be807a1f438cb25dcee956b6043fbe2f56a26c2e7494c09f47"
RESULT_BYTES = 10321
CODE = "benchmarks/armstrong_delay_identifiability.py"
CODE_SHA = "d565e885e8b3f42abd0ba581f45a745e794b69d722df2c0f3efc7ec0aca84432"
PINS = {
    "benchmarks/classic_armstrong_delay.py": "d6c437d9c0dbb5d5bdcc1d65b82eb19a10db1c1576c477b37e7117e358c3099c",
    "examples/paper/classic_armstrong_delay.md": "90b6e1d30db50e9116a289c934e2d4009fbe14c9745e5423b203cc782c93fa89",
    "examples/paper/classic_armstrong_delay.json": "4f64c9f6e621a6762cc4f4b29ad6ca4f833b4a84c76676bbc5e7843e759d0030",
    "src/oeal/algorithm_model.py": "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "benchmarks/qu_source_feedforward.py": "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f",
}
LAGS = [0, 3, 4, 5, 6, 7, 8, 9]


def _num(x):
    return type(x) in (int, float) and math.isfinite(x)


def _aggregate(r):
    require(
        r["doi"] == DOI
        and r["runner_sha256"] == CODE_SHA
        and r["code_pins"] == PINS
        and r["historical_pdf_sha256"] == PDF_SHA
        and r["historical_receipt_fingerprint"] == OLD_RECEIPT
        and r["historical_native_steps_reported"] == 43200
        and r["historical_arithmetic_samples_reported"] == 17920
        and r["compiled_static_projections"] == 64
        and r["fixture_clock_s"] == 0.001
        and r["reference_delay_ticks"] == 5
        and r["delay_ticks"] == LAGS
        and r["apertures_N"] == [0.01, 0.05]
        and r["training_slope_m_s2"] == 0.5
        and r["current_velocity_m_s"] == 0.05
        and r["coefficients_SI"] == dict(fc_N=3.0, fs_N=8.0, vs_m_s=0.06, fv_N_s_m=2.0)
        and 0 <= r["independent_rational_max_difference"] < 1e-12
        and all(
            r[k] is False
            for k in (
                "historical_pdf_reverified",
                "historical_receipt_loaded",
                "native_dynamic_replay",
                "original_scientific_acceptance",
                "hardware_acceptance",
            )
        ),
        "Armstrong historical, source or diagnostic scope differs",
    )
    cases = r["cases"]
    require(
        [x["slope_m_s2"] for x in cases] == [0.0, 0.5, -0.5, 2.0, -2.0],
        "Armstrong ramp inventory differs",
    )
    for x in cases:
        vals = x["force_N"]
        require(
            len(vals) == 8
            and all(_num(v) and v > 0 for v in vals)
            and x["reference_force_N"] == vals[3],
            "Armstrong force domain differs",
        )
        for eps in (0.01, 0.05):
            require(
                x["reference_overlap_delay_ticks"][str(eps)]
                == [lag for lag, v in zip(LAGS, vals, strict=True) if abs(v - vals[3]) <= 2 * eps],
                "Armstrong aperture comparison differs",
            )
    offsets = r["coefficient_offset_nonuniqueness"]
    require([x["delay_ticks"] for x in offsets] == LAGS, "Armstrong offset inventory differs")
    for x in offsets:
        require(
            _num(x["common_fc_fs_offset_N"])
            and abs(x["training_residual_N"]) < 1e-12
            and [v["slope_m_s2"] for v in x["held_distinct_ramps"]] == [-0.5, 2.0],
            "Armstrong offset/held scope differs",
        )
        for h in x["held_distinct_ramps"]:
            require(
                _num(h["shifted_minus_reference_N"])
                and abs(
                    h["shifted_force_N"] - h["reference_force_N"] - h["shifted_minus_reference_N"]
                )
                < 1e-12,
                "Armstrong held residual differs",
            )
    require(
        r["negative_guards"]
        == [
            "wrong_clock",
            "missing_epoch",
            "future_epoch",
            "zero_velocity",
            "negative_velocity",
            "fractional_delay",
            "wrong_force_order",
        ],
        "Armstrong negative guards differ",
    )
    return dict(
        cases=cases,
        offsets=offsets,
        error=r["independent_rational_max_difference"],
        guards=r["negative_guards"],
    )


def load_armstrong_delay_projection(result_path, result_sha, historical_row):
    require(
        type(historical_row) is dict and document_hash(historical_row) == HISTORICAL_SHA,
        "canonical Armstrong classic 6.3 row differs",
    )
    # This is a historical-only row. A future supplement must be reconciled separately.
    require(
        not any(x["doi"].lower() == DOI for x in catalog()["entries"]),
        "Armstrong catalog identity changed; reviewed historical-only route required",
    )
    require(result_sha == RESULT_SHA, "reviewed Armstrong aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == RESULT_BYTES and _digest(raw) == RESULT_SHA, "Armstrong result differs")
    for name, d in (PINS | {CODE: CODE_SHA}).items():
        require(_digest(_file(ROOT, name).read_bytes()) == d, "Armstrong reviewed code differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "Armstrong noncanonical aggregate",
    )
    return _aggregate(r)


def render_local_armstrong_delay(p):
    pieces = [
        '<section class="paper-local-evidence" data-local-evidence="armstrong-delay-identifiability">',
        "<h4>Armstrong 6.3 · 正滑动历史与条件时延可辨识性</h4>",
        "<p>历史档案原论文PDF已核，报告43,200原生步和17,920生成算术样本；"
        "<strong>本次未读取或重跑该历史原始PDF及收据</strong>，其结论/失败仅作原有历史记录，非此次重新认证。"
        f"原历史PDF <code>{PDF_SHA}</code>；旧证据指纹 <code>{OLD_RECEIPT}</code>。</p>",
        f"<p>此次64次新的静态编译运算（不是连续DDE或动态原生步），独立有理式最大差 "
        f"<strong>{p['error']:.3e}</strong>；冻结聚合 <code>{RESULT_SHA}</code>，"
        f"代码 <code>{CODE_SHA}</code>。</p>",
        "<p>复用已核转写Eq5/Eq7，1ms为人为选定时钟，3–9ms整数滞后、0为无时延对照。"
        "当前速度均为.05m/s，假设Fc3N/Fs8N/vs.06m/s/fv2N·s/m，参考5ms是人为构造而非测得。"
        "各候选力幅±.01/±.05N条件区间是否与参考的同宽区间相交，"
        "不是仪器已知精度，亦非统计置信。正滑动力为阻力幅值，非跨零摩擦模型。</p>",
        "<table><thead><tr><th>斜率m/s²</th><th>参考力N</th><th>相邻非零时延最小分离N</th>"
        "<th>±.01N相交候选ms</th><th>±.05N相交候选ms</th></tr></thead><tbody>",
    ]
    for x in p["cases"]:
        pieces.append(
            f"<tr><td>{x['slope_m_s2']:+g}</td><td>{x['reference_force_N']:.6f}</td>"
            f"<td>{x['minimum_adjacent_nonzero_lag_spacing_N']:.6g}</td>"
            f"<td>{_h(', '.join(map(str, x['reference_overlap_delay_ticks']['0.01'])))}</td>"
            f"<td>{_h(', '.join(map(str, x['reference_overlap_delay_ticks']['0.05'])))}</td></tr>"
        )
    pieces.append(
        "</tbody></table><p>单点歧义：+0.5m/s²训练点仅调整Fc与Fs同一偏移，"
        "八个时延候选都能精确匹配；保持偏移不变，另外两斜率独立留出对照。"
        "这说明源参数未知与激励不足可混淆，不是实际系统的唯一辨识证明。</p>"
        "<table><thead><tr><th>时延ms</th><th>Fc/Fs共同偏移N</th><th>训练残差N</th>"
        "<th>留出−.5残差N</th><th>留出+2残差N</th></tr></thead><tbody>"
    )
    for x in p["offsets"]:
        a, b = x["held_distinct_ramps"]
        pieces.append(
            f"<tr><td>{x['delay_ticks']}</td><td>{x['common_fc_fs_offset_N']:+.6f}</td>"
            f"<td>{x['training_residual_N']:.3e}</td><td>{a['shifted_minus_reference_N']:+.6f}</td>"
            f"<td>{b['shifted_minus_reference_N']:+.6f}</td></tr>"
        )
    pieces.append(
        "</tbody></table><p>七项负例拒绝：错误时钟、缺采样、未来采样、零速、负速、非整数时延、错误力系数顺序。"
        "历史跨零负耗散反例仍保留，不将正滑动模型推广为换向/预滑动或物理接触。"
        "无原论文同步力/速度、实际滤波时延、真实摩擦拟合或独立硬件，科学验收仍未完成。"
        "本页只加载冻结数字聚合及代码指纹，不执行仿真。</p></section>"
    )
    return "".join(pieces)
