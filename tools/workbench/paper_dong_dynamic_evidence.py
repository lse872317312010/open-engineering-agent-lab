"""Exact private Dong display and conditional whole-first-word evidence."""

import json
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.3390/en17010147"
HISTORICAL_SHA = "3a8f87e9b66acbc5ba2ab04adda13e85691481efe35eca406c3dc19be705883f"
ROW_SHA = "3f42e18ca003df68cb3416c321779a0e5c5d18ac2c5b2e060a321cbaf1a03aa0"
MANIFEST_SHA = "1869a73e3d5307c77f62d61cdcc4e04f6e6e74b9378a442806c79f64b305fdda"
RESULT_SHA = "6682be1efbdb383e3633f3407876f0c2265422a7db2232a3715e2bf4b780bb94"
RESULT_BYTES = 15874
PDF_SHA = "be703cddd893f64c83d1b7ec5b84a31581aa7a48afa1b02e9285f8c10cc4ee40"
PDF_BYTES = 8259636
CODE_SHA = "78dfff5069ec8b5e61e3c6ba6c15275f6745ae77abcb6b046ea2b2ebe6e731a2"
ENTRY = "benchmarks/dong_dynamic_display_scope.py"
PINS = {
    "benchmarks/ab8_dong_rotating_switching.py": (
        "b530c76d38bf224ac51f2630bd25eef880e48b32250fff651655fe88f566225f"
    ),
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}


def _aggregate(r):
    require(
        r["doi"] == DOI and r["source_pdf_sha256"] == PDF_SHA
        and r["source_license"] == "CC BY 4.0" and r["runner_sha256"] == CODE_SHA
        and r["dependency_sha256"] == PINS
        and r["original_numerical_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Dong source or scope differs",
    )
    rows = r["conditional_first_selection"]
    misses = [x for x in rows if x["local_euler_cost_excess_A"] > 1e-10]
    require(
        len(rows) == 12 and len(misses) == 6
        and r["native_holds"] == 8 and r["native_substeps"] == 64
        and all(x["broad_10_percent_left_censored"] for x in r["fig13"][::2])
        and all(x["printed_rounding_intersects_endpoint"] for x in r["fig15"])
        and not r["fig15"][0]["printed_rounding_intersects_width"]
        and r["source_counts"]["actual_sample_period_known"] is False,
        "Dong display/conditional branch evidence differs",
    )
    return dict(
        speed=r["fig13"][::2], torque=r["fig13"][1::2], load=r["fig14"][1::2],
        load_speed=r["fig14"][::2], timing=r["fig15"],
        max_cost=max(x["local_euler_cost_excess_A"] for x in misses),
        max_error=max(x["native_reference_max_A"] for x in rows),
        example=next(x for x in rows if x["convention"] == "18A_peak" and x["previous"] == 6),
    )


def load_dong_dynamic_projection(result_path, result_sha, pdf, historical_row, row, manifest):
    require(
        type(historical_row) is dict and document_hash(historical_row) == HISTORICAL_SHA
        and type(row) is dict and document_hash(row) == ROW_SHA
        and type(manifest) is dict and document_hash(manifest) == MANIFEST_SHA,
        "canonical Dong fixed24 identities differ",
    )
    require(result_sha == RESULT_SHA, "reviewed Dong aggregate required")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(len(raw) == RESULT_BYTES and _digest(raw) == RESULT_SHA, "Dong aggregate differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "Dong aggregate canonical bytes differ",
    )
    p = Path(pdf).absolute()
    require(
        p.resolve() == p and p.is_file() and p.stat().st_size == PDF_BYTES
        and _digest(p.read_bytes()) == PDF_SHA,
        "exact private Dong PDF required",
    )
    for name, digest in (PINS | {ENTRY: CODE_SHA}).items():
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Dong reviewed code differs")
    return _aggregate(r)


def _interval(x):
    return f"[{x[0]:.3f}, {x[1]:.3f}]"


def render_local_dong_dynamic(p):
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="dong-dynamic-display">',
        "<h4>Dong · Fig13/14/15动态显示、计时与条件首次矢量</h4>",
        "<p>CC BY 4.0正式版，双颜色阈值仅取显示支撑及校准范围，不是原始波形或置信区间。"
        "Fig13给定2000→2500 rpm，文中小于0.1s；以下10–90%仅为显示中位数参考，"
        "宽阈值10%左删失，无法无条件确认上升时间。命令时刻、稳定阈值未知。</p>",
        f"<p>PDF <code>{PDF_SHA}</code><br>聚合 <code>{RESULT_SHA}</code><br>"
        f"运行器 <code>{CODE_SHA}</code></p>",
        "<table><thead><tr><th>Fig13阈值</th><th>转速中位变化 rpm</th>"
        "<th>宽变化 rpm</th><th>中位参考10–90 ms</th><th>电磁转矩宽变化 Nm</th>"
        "</tr></thead><tbody>",
    ]
    for speed, torque in zip(p["speed"], p["torque"], strict=True):
        parts.append(
            f"<tr><td>{speed['threshold']}</td><td>{speed['median_change']:.3f}</td>"
            f"<td>{_interval(speed['conservative_change_interval'])}</td>"
            f"<td>{_interval(speed['median_10_90_display_rise_ms'])}</td>"
            f"<td>{_interval(torque['conservative_change_interval'])}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>Fig14源负载10→8Nm，不等于电磁转矩。"
        "显示速度与转矩变化无法单独识别外部负载或速度环。</p>"
        "<table><thead><tr><th>Fig14阈值</th><th>速度宽变化 rpm</th>"
        "<th>速度可见跨度 rpm</th><th>转矩宽变化 Nm</th></tr></thead><tbody>"
    )
    for speed, torque in zip(p["load_speed"], p["load"], strict=True):
        parts.append(
            f"<tr><td>{speed['threshold']}</td>"
            f"<td>{_interval(speed['conservative_change_interval'])}</td>"
            f"<td>{speed['whole_visible_span']:.3f}</td>"
            f"<td>{_interval(torque['conservative_change_interval'])}</td></tr>"
        )
    parts.append(
        "</tbody></table><p>Fig15印刷运算时间与刻度零点端点均有重叠，"
        "CQCD彩条宽度不重叠；原点定义未知。倒数并非实际控制频率。"
        "Table4首次/二次候选6/0、6/6、3/3；正文IQCD标签及二次3次说法不确定。</p>"
        "<table><thead><tr><th>方法</th><th>印刷 µs</th><th>零点端点 µs</th>"
        "<th>彩条宽 µs</th><th>倒数 kHz</th></tr></thead><tbody>"
    )
    for t in p["timing"]:
        parts.append(
            f"<tr><td>{t['method']}</td><td>{t['printed_us']:.1f}</td>"
            f"<td>{_interval(t['tick_zero_endpoint_interval_us'])}</td>"
            f"<td>{_interval(t['colored_width_interval_us'])}</td>"
            f"<td>{t['printed_time_reciprocal_kHz']:.3f}</td></tr>"
        )
    x = p["example"]
    parts.append(
        "</tbody></table><p>§4.1正500rpm误差为52.360rad/s，走全首次候选。负误差的"
        "印刷有符号/绝对值解释分别走3/6候选，非零旧矢量的等于1rad/s未定义。"
        "条件2000rpm、300V直流、18A峰值或RMS假设、50µs及10Nm等效q电流；"
        "磁链为条件推导，非源实测。12个决策、8个不同首次矢量整拍保持、64 RK4步，"
        f"独立精确积分差≤{p['max_error']:.3e}A；6个局部漏选，"
        f"Euler代价最大多{p['max_cost']:.3f}A。"
        f"峰值支路旧6全局{ x['full_first']}、局部{x['local_first']}，"
        f"端点误差{x['full_whole_first_endpoint_error_A']:.3f}/"
        f"{x['local_whole_first_endpoint_error_A']:.3f}A。</p>"
        "<p>局部第二矢量与驻留没有执行；不是完整双矢量控制器、作者实际速度/负载动力学、"
        "原论文数值复现或硬件验收。不推定作者错误，保持历史四门槛。</p></section>"
    )
    return "".join(parts)
