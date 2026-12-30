"""Read-only private Wensing Fig11 vector display and modal holdout aggregate."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/TRO.2016.2640183"
ROW_SHA = "07fe9cee06e9f8b3ebbd8b302a2a5d3b32c7838984768f822fa6560870291bcd"
RESULT_SHA = "ca8b99382dde4c79ecc8a639dbc1f4744e11aa67d841073e2a6b0222cb604b10"
PDF_SHA = "839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4"
ENTRY_SHA = "ab13da2328a8a1be0d1c9d01ebc2b7f525209542c16d8aa5fd2da381ce63c7e8"
CORE_SHA = "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
THRESHOLDS = ("5_95", "10_90", "15_85", "20_80")


def _interval(x):
    require(
        isinstance(x, list)
        and len(x) == 2
        and all(type(v) in (int, float) and math.isfinite(v) for v in x)
        and x[0] <= x[1],
        "Wensing finite vector display interval differs",
    )
    return x


def _near(a, b):
    return type(a) in (float, int) and math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-10)


def _extrema(a, origin, peak):
    step = a - origin
    mp = peak / 100 - 1
    require(step > 0 and 0 < mp < 1, "Wensing fit assumption differs")
    return (origin + 2 * step, 100 * (1 - mp**2), origin + 3 * step, 100 * (1 + mp**3))


def load_wensing_fig11_response_projection(result_path, result_sha, pdf_path, historical_row):
    require(
        isinstance(historical_row, dict)
        and historical_row.get("id") == "8.2"
        and historical_row.get("source_artifact_sha256") == PDF_SHA
        and document_hash(historical_row) == ROW_SHA,
        "Wensing canonical classic8.2 row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Wensing Fig11 aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == result_sha, "Wensing Fig11 aggregate identity differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["schema"] == "oeal.classic-wensing-fig11-response/1"
        and r["doi"] == DOI
        and r["source_pdf_sha256"] == PDF_SHA
        and r["benchmark_sha256"] == ENTRY_SHA
        and r["native_code_sha256"] == CORE_SHA
        and r["scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Wensing source scope or aggregate differs",
    )
    for name, digest in (
        ("benchmarks/classic_wensing_fig11_response.py", ENTRY_SHA),
        ("src/oeal/multiphysics.py", CORE_SHA),
    ):
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Wensing reviewed code differs")
    p = Path(pdf_path).absolute()
    require(
        p.is_file() and p.resolve() == p and p.stat().st_size == 4871537,
        "exact unlinked Wensing PDF required",
    )
    raw_pdf = p.read_bytes()
    require(
        raw_pdf.startswith(b"%PDF-") and _digest(raw_pdf) == PDF_SHA, "Wensing PDF identity differs"
    )
    metrics, table = r["display_metrics"], r["source_table"]
    require(
        set(metrics) == {"command", "estimated_motor", "external_force"}
        and set(table) == {"estimated_motor", "external_force"},
        "Wensing source trace identity differs",
    )
    for k, item in metrics.items():
        require(
            set(item["rise"]) == set(THRESHOLDS) and 10 < item["midpoint_ms"] < 25,
            "Wensing visible threshold identity differs",
        )
        for v in item["rise"].values():
            a, b = _interval(v["display_interval_ms"])
            require(0 <= a <= v["center_ms"] <= b, "Wensing rise interval differs")
        if k == "command":
            continue
        t = table[k]
        rise, bw = (0.875, 400.0) if k == "estimated_motor" else (3.38, 103.7)
        require(
            t["reported_rise_ms"] == rise
            and t["reported_bw_hz"] == bw
            and _near(t["rise_formula_bw_hz"], 350 / rise)
            and _near(t["visible_10_90_formula_bw_hz"], 350 / item["rise"]["10_90"]["center_ms"]),
            "Wensing printed table or rise arithmetic differs",
        )
        recomputed = {
            th: v["display_interval_ms"][0] <= rise <= v["display_interval_ms"][1]
            for th, v in item["rise"].items()
        }
        require(t["threshold_overlap"] == recomputed, "Wensing threshold comparison differs")
    require(
        table["estimated_motor"]["threshold_overlap"]
        == dict(**{"5_95": False, "10_90": False, "15_85": True, "20_80": True})
        and table["external_force"]["threshold_overlap"]
        == dict(**{"5_95": False, "10_90": False, "15_85": False, "20_80": True}),
        "Wensing expected display mismatch differs",
    )
    f = r["conditional_single_mode_fit"]
    t, peak = f["fitted_from_first_peak"]
    origin = f["command_midpoint_ms"]
    mp = peak / 100 - 1
    log = -math.log(mp)
    zeta = log / math.hypot(math.pi, log)
    wd = math.pi / ((t - origin) * 0.001)
    wn = wd / math.sqrt(1 - zeta * zeta)
    a = 4 * zeta * zeta - 2
    cutoff = wn * math.sqrt((-a + math.sqrt(a * a + 4)) / 2) / (2 * math.pi)
    require(
        origin == metrics["command"]["midpoint_ms"]
        and _near(f["zeta"], zeta)
        and _near(f["natural_hz"], wn / (2 * math.pi))
        and _near(f["damped_hz"], wd / (2 * math.pi))
        and _near(f["conditional_3db_hz"], cutoff)
        and _near(f["conditional_rise_formula_bw_hz"], 350 / f["conditional_10_90_rise_ms"])
        and f["native_step_s"] == 5e-5
        and f["native_rk4_ticks"] == 1800
        and 0 <= f["independent_analytic_error_N"] < 1e-5,
        "Wensing conditional fit or reference witness differs",
    )
    expected = _extrema(t, origin, peak)
    for i, (pred, obs, comparison) in enumerate(
        (
            ("predicted_next_trough", "observed_later_trough", "trough_comparison"),
            ("predicted_second_peak", "observed_later_peak", "second_peak_comparison"),
        )
    ):
        p0, p1 = f[pred]
        o0, o1 = f[obs]
        require(
            _near(p0, expected[2 * i])
            and _near(p1, expected[2 * i + 1])
            and _near(f[comparison]["time_error_ms"], p0 - o0)
            and _near(f[comparison]["force_error_N"], p1 - o1)
            and f[comparison]["outside_display_1ms_2N"] is True
            and (abs(p0 - o0) > 1 or abs(p1 - o1) > 2),
            "Wensing held-out comparison differs",
        )
    grid = [
        _extrema(t + dt, origin + do, peak + df)
        for dt in (-1.0, 0.0, 1.0)
        for do in (-0.2, 0.0, 0.2)
        for df in (-2.0, 0.0, 2.0)
    ]
    sensitivity = f["fit_sensitivity_27_cases"]
    for i, key in enumerate(
        ("trough_time_ms", "trough_force_N", "next_peak_time_ms", "next_peak_force_N")
    ):
        lo, hi = _interval(sensitivity[key])
        require(
            _near(lo, min(x[i] for x in grid)) and _near(hi, max(x[i] for x in grid)),
            "Wensing fit sensitivity differs",
        )
    require(
        sensitivity["trough_force_N"][0] > f["observed_later_trough"][1] + 2
        and sensitivity["next_peak_force_N"][1] < f["observed_later_peak"][1] - 2,
        "Wensing robust held-out failure differs",
    )
    return dict(result_sha=result_sha, metrics=metrics, table=table, fit=f)


def _band(x):
    return f"[{x[0]:.3f}, {x[1]:.3f}]"


def _pair(x):
    return f"{x[0]:.3f} ms / {x[1]:.3f} N"


def render_local_wensing_fig11_response(p):
    out = [
        '<section class="paper-local-evidence">'
        '<h4>Wensing Fig.11 上升时间与单模态留出（本地）</h4>',
        "<p>原作者 100 N 测试机力阶跃；黑色指令、红色由电机电流估计的足端力、蓝色外部力传感器。"
        "红色不是表 I 所标的单独绕组电流原始信号。只读原图可见矢量线段，不是原始时序。"
        "原图指令 10–90% 上升约 0.593 ms，不能由此认定实际指令发出时刻。</p>",
        "<table><thead><tr><th>阈值</th><th>红色显示 ms</th><th>蓝色显示 ms</th>"
        "<th>与表 I 重合 红/蓝</th></tr></thead><tbody>",
    ]
    for key in THRESHOLDS:
        a, b = (p["metrics"][k]["rise"][key] for k in ("estimated_motor", "external_force"))
        flags = [
            "是" if p["table"][k]["threshold_overlap"][key] else "否"
            for k in ("estimated_motor", "external_force")
        ]
        out.append(
            f"<tr><td>{key.replace('_', '–')}%</td><td>{_band(a['display_interval_ms'])}</td>"
            f"<td>{_band(b['display_interval_ms'])}</td><td>{flags[0]}/{flags[1]}</td></tr>"
        )
    f = p["fit"]
    s = f["fit_sensitivity_27_cases"]
    out.extend(
        [
            "</tbody></table><p>表 I 0.875/3.38 ms 与原图 10–90% 阈值"
            "（红约1.078、蓝约4.332 ms）均不重合；"
            "20–80% 两者重合，红色 15–85% 也重合。阈值及通道定义未明，不能判定作者错误。"
            "表 I 400/103.7 Hz 是上升时间估算，不是实测 FRF。</p>",
            f"<p>条件单模态仅拟合早期峰 {_pair(f['fitted_from_first_peak'])}，"
            f"ζ={f['zeta']:.5f}；1800 拍 OEAL RK4 与解析式一致。模型自身 −3 dB "
            f"{f['conditional_3db_hz']:.2f} Hz，而按自身 10–90% 上升时间估算 "
            f"{f['conditional_rise_formula_bw_hz']:.2f} Hz；两者非同一量。</p>",
            "<table><thead><tr><th>留出</th><th>原图可见</th><th>单模态预测</th>"
            "<th>27 组拟合扰动预测 N</th></tr></thead><tbody>",
            f"<tr><td>后续谷</td><td>{_pair(f['observed_later_trough'])}</td>"
            f"<td>{_pair(f['predicted_next_trough'])}</td><td>{_band(s['trough_force_N'])}</td></tr>",
            f"<tr><td>后续峰</td><td>{_pair(f['observed_later_peak'])}</td>"
            f"<td>{_pair(f['predicted_second_peak'])}</td><td>{_band(s['next_peak_force_N'])}</td></tr>",
            "</tbody></table><p>两个留出峰谷与时间条件均不匹配，27 组早期拟合敏感性仍无法解释原图。"
            "与已有 18 组试验机代理及 Fig.13–15 步态力追踪独立；未认定真实机械模态、实测频响、"
            "作者程序、科学或硬件验收。</p>",
            f"<details><summary>聚合证据身份</summary><p>报告：{_h(p['result_sha'])}</p></details></section>",
        ]
    )
    return "".join(out)
