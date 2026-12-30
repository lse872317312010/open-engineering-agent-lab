"""Private Liu Fig10 source estimated-parameter cooling ambiguity."""

import itertools
import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/TIE.2010.2054055"
ROW_SHA = "5c2fd682f830d24921622bc1603f1fe6ffb10460133c087e59b6b7d4a0027ee3"
RESULT_SHA = "604e16ea9033c5904760b0420bf172a0b856f9940b0fb54008b2a931c781990d"
PDF_SHA = "e339efb216a6a3a749e80cbe289913ddb115b83257989a96976008460ff0d6a5"
ENTRY_SHA = "f8f287015ef7b63ef511770cbd77fe56a91809932f755248c590654adf4f236b"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
KEYS = ("R_ohm", "psi_mWb", "Ld_mH")


def _interval(v):
    require(
        isinstance(v, list)
        and len(v) == 2
        and all(type(x) in (int, float) and math.isfinite(x) for x in v)
        and v[0] <= v[1],
        "Liu finite source interval differs",
    )
    return v


def _near(a, b):
    return type(a) in (int, float) and math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-10)


def _verify_interval_record(record):
    v = record["intervals"]
    require(len(v) == 3, "Liu source condition count differs")
    b, h, c = (_interval(a) for a in v)
    require(h[0] > b[1] or b[0] > h[1], "Liu source heating difference unresolved")
    vals = [(cc - bb) / (hh - bb) for bb, hh, cc in itertools.product(b, h, c)]
    q = _interval(record["normalized_cooling_fraction"])
    require(_near(q[0], min(vals)) and _near(q[1], max(vals)), "Liu normalized fraction differs")
    if 0 < q[0] <= q[1] < 1:
        tau = _interval(record["apparent_tau_min"])
        require(
            all(_near(x, -9 / math.log(y)) for x, y in zip(tau, q, strict=True)),
            "Liu apparent time constant differs",
        )
    else:
        require(record["apparent_tau_min"] is None, "Liu impossible baseline relaxation differs")
    return q


def load_liu_fig10_cooling_projection(result_path, result_sha, pdf_path, historical_row):
    require(
        isinstance(historical_row, dict)
        and historical_row.get("id") == "3.2"
        and historical_row.get("source_artifact_sha256") == PDF_SHA
        and document_hash(historical_row) == ROW_SHA,
        "Liu canonical classic3.2 row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Liu Fig10 aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == result_sha, "Liu Fig10 aggregate identity differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["schema"] == "oeal.classic-liu-fig10-cooling/1"
        and r["doi"] == DOI
        and r["source_pdf_sha256"] == PDF_SHA
        and r["benchmark_sha256"] == ENTRY_SHA
        and r["native_code_sha256"] == CORE_SHA
        and r["source_condition_minutes"] == [0, 20, 29]
        and r["scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Liu scope or aggregate identity differs",
    )
    for name, digest in (
        ("benchmarks/classic_liu_fig10_cooling.py", ENTRY_SHA),
        ("src/oeal/multiphysics.py", CORE_SHA),
    ):
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Liu reviewed code differs")
    p = Path(pdf_path).absolute()
    require(
        p.is_file() and p.resolve() == p and p.stat().st_size == 2178487,
        "exact unlinked Liu PDF required",
    )
    pdf = p.read_bytes()
    require(pdf.startswith(b"%PDF-") and _digest(pdf) == PDF_SHA, "Liu PDF identity differs")
    labels = r["source_data_tip_values"]
    prose = r["source_prose_values"]
    require(
        set(labels) == set(r["data_tip_local_display_time_s"]) == set(KEYS)
        and set(prose) == set(KEYS[:2]),
        "Liu source quantity identity differs",
    )
    for k in KEYS:
        vals = labels[k]
        require(
            len(vals) == 3
            and all(0 < v for v in vals)
            and len(r["data_tip_local_display_time_s"][k]) == 3
            and all(0 < t < 25 for t in r["data_tip_local_display_time_s"][k]),
            "Liu local estimation display time differs",
        )
    overlaps = {}
    for group in ("marker_geometry", "data_tip_rounding", "prose_rounding"):
        entries = r[group]
        expected = KEYS[:2] if group == "prose_rounding" else KEYS
        require(set(entries) == set(expected), "Liu source uncertainty quantity differs")
        q = {k: _verify_interval_record(v) for k, v in entries.items()}
        for k in expected:
            vals = prose[k] if group == "prose_rounding" else labels[k]
            for val, box in zip(vals, entries[k]["intervals"], strict=True):
                require(box[0] <= val <= box[1], "Liu source marker or printed interval differs")
        a, b = q["R_ohm"], q["psi_mWb"]
        overlaps[group] = max(a[0], b[0]) <= min(a[1], b[1])
    require(
        overlaps
        == r["common_factor_interval_overlap"]
        == dict(marker_geometry=True, data_tip_rounding=False, prose_rounding=False),
        "Liu conditional overlap distinction differs",
    )
    f = r["conditional_display_response"]
    q = [(labels[k][2] - labels[k][0]) / (labels[k][1] - labels[k][0]) for k in KEYS]
    require(
        all(_near(v, f["central_fraction"][k]) for v, k in zip(q, KEYS, strict=True))
        and q[2] > 1
        and all(
            _near(t, -9 / math.log(v))
            for t, v in zip(f["separate_apparent_tau_min"], q[:2], strict=True)
        ),
        "Liu central fraction or baseline assumption differs",
    )
    factor = sum(q[:2]) / 2
    predicted = [labels[k][0] + factor * (labels[k][1] - labels[k][0]) for k in KEYS[:2]]
    require(
        _near(f["common_fixed_baseline_factor"], factor)
        and all(
            _near(p, v) and _near(p - labels[k][2], e)
            for p, v, k, e in zip(
                predicted,
                f["common_fixed_baseline_prediction"],
                KEYS[:2],
                f["common_fixed_baseline_residual"],
                strict=True,
            )
        ),
        "Liu fixed-baseline counterexample differs",
    )
    tau = f["free_asymptote_common_tau_min"]
    require(
        tau == 8.0
        and f["native_normalized_steps"] == 900
        and f["native_step_min"] == 0.01
        and 0 <= f["independent_analytic_error"] < 1e-10
        and 0 <= f["native_free_asymptote_error_max"] < 1e-10
        and 0 <= f["free_asymptote_error_max"] < 1e-10,
        "Liu normalized native reference differs",
    )
    qfree = math.exp(-9 / tau)
    for k, asym, pred in zip(
        KEYS, f["free_asymptotes"], f["free_asymptote_predicted"], strict=True
    ):
        require(
            _near(asym, (labels[k][2] - qfree * labels[k][1]) / (1 - qfree))
            and _near(pred, asym + qfree * (labels[k][1] - asym))
            and _near(pred, labels[k][2]),
            "Liu free-asymptote existence witness differs",
        )
    return dict(
        result_sha=result_sha,
        labels=labels,
        prose=prose,
        geometry=r["marker_geometry"],
        rounding=r["data_tip_rounding"],
        prose_rounding=r["prose_rounding"],
        response=f,
    )


def _band(x):
    return f"[{x[0]:.5f}, {x[1]:.5f}]"


def render_local_liu_fig10_cooling(p):
    out = [
        '<section class="paper-local-evidence"><h4>Liu Fig.10 加热/冷却估计量歧义（本地）</h4>',
        "<p>三个独立估计试验：初始、加热 20 分钟、关闭后冷却 9 分钟并重启（0/20/29 min）。"
        "每幅 0–25 s 是局部估计显示时间，不是连续加热曲线；不同标注点也非同步测温。</p>",
        "<table><thead><tr><th>估计量</th><th>三个数据标注</th><th>标注舍入 q 区间</th>"
        "<th>原图几何 q 区间</th></tr></thead><tbody>",
    ]
    for k, name in zip(KEYS, ("R Ω", "磁链 mWb", "Ld mH"), strict=True):
        val = " / ".join(f"{v:.5g}" for v in p["labels"][k])
        out.append(
            f"<tr><td>{name}</td><td>{val}</td>"
            f"<td>{_band(p['rounding'][k]['normalized_cooling_fraction'])}</td>"
            f"<td>{_band(p['geometry'][k]['normalized_cooling_fraction'])}</td></tr>"
        )
    f = p["response"]
    out.extend(
        [
            "</tbody></table><p>假定返回初始基线时 q=(冷却后−初始)/(加热后−初始)。"
            "数据标注和正文舍入的 R/磁链 q 均不重合，但保守图像区间重合，不能把打印精度当实测精度。"
            "Ld 的 q>1（即使保守图像区间），源文指出 Ld 估计与磁链变化相关，"
            "非确定物理 Ld 变化。</p>",
            f"<p>中心值条件下的初始基线指数响应给出表观 τ "
            f"{f['separate_apparent_tau_min'][0]:.3f}/{f['separate_apparent_tau_min'][1]:.3f} min，"
            "不是已识别的实际热时间常数。反例：若渐近值未知，同一示例 τ=8 min，"
            f"未知终值 {f['free_asymptotes'][0]:.5f} Ω、{f['free_asymptotes'][1]:.5f} mWb、"
            f"{f['free_asymptotes'][2]:.5f} mH 即可重现三个估计终点。"
            f"900 拍归一化 OEAL RK4 与解析参考差 {f['independent_analytic_error']:.3g}。</p>",
            "<p>这是已知三组估计量约束下的不可辨识性构造，不是绕组/转子温度、热网络或材料常数识别；"
            "没有真实温度、加热功率、原始重启瞬态或独立硬件/科学验收。"
            "与 Fig.5/6 注入误差、Fig.7 脉冲及 Fig.9 串电阻证据独立。</p>",
            f"<details><summary>聚合证据身份</summary><p>报告：{_h(p['result_sha'])}</p></details></section>",
        ]
    )
    return "".join(out)
