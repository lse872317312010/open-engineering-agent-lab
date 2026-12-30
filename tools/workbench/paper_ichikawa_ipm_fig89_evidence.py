"""Private Ichikawa IPM display parameter and voltage-port ambiguity aggregate."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/TIE.2006.870875"
ROW_SHA = "421fdb3b2992f1cddf1fe4ff701abb259d25d6b2fb7edea44226b36db9a3266b"
RESULT_SHA = "fe83b83d5a8fc9152da8388b650da9d1cf9090987cd4ea1807e1bd32833c32f3"
PDF_SHA = "3663a8ca10c4205bcb190a5ce27801d8eaab63f96e0fc63b595a482e44ebd998"
ENTRY_SHA = "86c4d3be984e7e41d1d314c20ad6725bb676b0e905a2f4afb49640a3beb65ced"
CORE = {
    "benchmarks/classic_ichikawa_spm_fig10.py": (
        "b86ce9647f1c914d7314f3bf179eaa12502ee0a3d7ebb1f7d8a24e2f6191a8e7"
    ),
    "benchmarks/classic_paper_components.py": (
        "a5cd8b637eccf37aba84153a74f0935a707f84413219dcc3807fe430ae2199aa"
    ),
    "src/oeal/models/pmsm.py": ("494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"),
    "src/oeal/multiphysics.py": (
        "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"
    ),
    "examples/paper/classic_ichikawa.json": (
        "258c37d38737b4e1698ef054e11e9c747310e2b2d748a9d2e2f79ea778a68ab5"
    ),
    "examples/paper/classic_ichikawa.md": (
        "d01c030a9a8e96d9bbc4923cae8e996cfb655d45ec89258c866a5b11b6751338"
    ),
}


def _interval(v):
    require(
        isinstance(v, list)
        and len(v) == 2
        and all(type(x) in (float, int) and math.isfinite(x) for x in v)
        and v[0] <= v[1],
        "Ichikawa finite display interval differs",
    )
    return v


def _near(a, b):
    return type(a) in (int, float) and math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)


def load_ichikawa_ipm_fig89_projection(result_path, result_sha, pdf_path, historical_row):
    require(
        isinstance(historical_row, dict)
        and historical_row.get("id") == "3.3"
        and historical_row.get("source_artifact_sha256") == PDF_SHA
        and document_hash(historical_row) == ROW_SHA,
        "Ichikawa canonical classic3.3 row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Ichikawa IPM aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == result_sha, "Ichikawa IPM aggregate identity differs")
    r = json.loads(raw)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw
        and r["schema"] == "oeal.classic-ichikawa-ipm-fig89/1"
        and r["doi"] == DOI
        and r["source_pdf_sha256"] == PDF_SHA
        and r["benchmark_sha256"] == ENTRY_SHA
        and r["component_hashes"] == CORE
        and r["scientific_acceptance"] is False
        and r["hardware_acceptance"] is False,
        "Ichikawa scope or aggregate differs",
    )
    for name, digest in {**CORE, "benchmarks/classic_ichikawa_ipm_fig89.py": ENTRY_SHA}.items():
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Ichikawa reviewed code differs")
    p = Path(pdf_path).absolute()
    require(
        p.is_file() and p.resolve() == p and p.stat().st_size == 274133,
        "exact unlinked Ichikawa PDF required",
    )
    pdf = p.read_bytes()
    require(pdf.startswith(b"%PDF-") and _digest(pdf) == PDF_SHA, "Ichikawa PDF identity differs")
    source = r["source_display"]
    require(
        set(source) == set(r["generated_euler_recovery"]) == {"fig8_no_load", "fig9_rated_load"},
        "Ichikawa source case identity differs",
    )
    for name, row in source.items():
        require(set(row) == {"R_ohm", "Ld_mH", "Lq_mH"}, "Ichikawa parameter identity differs")
        for v in row.values():
            require(
                0 < 0.8 * v["display_columns"] <= v["accepted_columns"] <= v["display_columns"]
                and all(
                    _interval(v[key])[0] <= v["median"] <= v[key][1]
                    for key in (
                        "centerline_interval_pad2",
                        "centerline_interval_pad4",
                        "stroke_interval_pad2",
                    )
                ),
                "Ichikawa display aperture differs",
            )
        checks = r["generated_euler_recovery"][name]
        require(
            len(checks) == 4
            and all(
                c["angle_rad"] == a and 0 <= c["error"] < 1e-12
                for c, a in zip(checks, (0.0, 0.3, 1.1, math.pi / 2), strict=True)
            ),
            "Ichikawa generated invariant witness differs",
        )
    low, high = source["fig8_no_load"], source["fig9_rated_load"]
    comparisons = r["wide_parameter_comparisons"]
    require(set(comparisons) == set(low), "Ichikawa parameter comparison identity differs")
    for k in low:
        a, b = low[k]["centerline_interval_pad4"], high[k]["centerline_interval_pad4"]
        c = comparisons[k]
        require(
            c["no_load"] == a
            and c["rated"] == b
            and c["rated_minus_no_load"] == [b[0] - a[1], b[1] - a[0]]
            and c["overlap"] is (max(a[0], b[0]) <= min(a[1], b[1])),
            "Ichikawa comparison arithmetic differs",
        )
    require(
        comparisons["R_ohm"]["overlap"] is False
        and comparisons["Lq_mH"]["overlap"] is False
        and comparisons["Ld_mH"]["overlap"] is True,
        "Ichikawa source separation differs",
    )
    n = r["conditional_native"]
    names = {"effective", "instantaneous_drop", "sample_held_drop", "unmodeled_drop_omitted"}
    pks = n["max_current_norm_A"]
    gaps = n["max_trajectory_difference_A"]
    require(
        n["ticks_per_complete_branch"] == 600
        and n["period_s"] == 0.0002
        and n["substeps_per_tick"] == 4
        and n["fixture_speed_rpm"] == 500
        and n["fixture_psi_Wb"] == 0.05
        and n["source_bus_rating_V"] == 130
        and _near(n["delta_ohm"], high["R_ohm"]["median"] - low["R_ohm"]["median"])
        and set(pks) == names
        and set(gaps) == names - {"effective"}
        and n["ticks_by_branch"]
        == dict(
            effective=600, instantaneous_drop=600, sample_held_drop=600, unmodeled_drop_omitted=70
        )
        and n["first_current_guard_tick"] == {"unmodeled_drop_omitted": 70}
        and all(0 < pks[k] < 5 for k in names - {"unmodeled_drop_omitted"})
        and 5 <= pks["unmodeled_drop_omitted"] < 5.1
        and 0 < n["max_reference_voltage_V"] < 130 / math.sqrt(3)
        and 0 < n["max_terminal_sample_voltage_V"] < 130 / math.sqrt(3)
        and 0 <= n["independent_affine_error_A"] < 1e-8
        and 0 <= gaps["instantaneous_drop"] < 1e-12
        and 0.001 < gaps["sample_held_drop"] < 0.01
        and gaps["unmodeled_drop_omitted"] > 2.0,
        "Ichikawa actual native equivalence or guard-stop identity differs",
    )
    return dict(result_sha=result_sha, source=source, comparisons=comparisons, native=n)


def _band(x):
    return f"[{x[0]:.4f}, {x[1]:.4f}]"


def render_local_ichikawa_ipm_fig89(p):
    out = [
        '<section class="paper-local-evidence">'
        '<h4>Ichikawa IPM Fig.8/9 等效参数与电压端口（本地）</h4>',
        "<p>原图 IPM 500 rpm、空载/1.8 Nm 额定载荷。源图可信的是有限显示特征的等效模型参数，"
        "不是独立测得的物理电阻和磁饱和参数；源文也说明此限制。"
        "±4 像素显示区间不是测量置信区间。</p>",
        "<table><thead><tr><th>参数</th><th>Fig.8 空载中值/区间</th><th>Fig.9 额定中值/区间</th>"
        "<th>额定−空载</th><th>重合</th></tr></thead><tbody>",
    ]
    low, high = p["source"]["fig8_no_load"], p["source"]["fig9_rated_load"]
    for k, label in (("R_ohm", "R Ω"), ("Ld_mH", "Ld mH"), ("Lq_mH", "Lq mH")):
        a, b = p["comparisons"][k]["no_load"], p["comparisons"][k]["rated"]
        flag = "是" if p["comparisons"][k]["overlap"] else "否"
        out.append(
            f"<tr><td>{label}</td><td>{low[k]['median']:.4f} {_band(a)}</td>"
            f"<td>{high[k]['median']:.4f} {_band(b)}</td>"
            f"<td>{_band(p['comparisons'][k]['rated_minus_no_load'])}</td><td>{flag}</td></tr>"
        )
    n = p["native"]
    out.extend(
        [
            "</tbody></table><p>R 与 Lq 的宽区间分离，Ld 重合。八项生成 Euler 不变量验证"
            "只在构造的相干旋转矩阵下成立，不是原作者 RLS 数据。"
            f"条件真实低电阻 + 未观测瞬时电压损失 ΔR·i（ΔR={n['delta_ohm']:.6f} Ω）"
            "与较大等效电阻的电流微分方程相同。原文识别输入是电压参考而不是独立实测端电压，"
            "因此不能从电流一致断定物理电阻；此构造不是作者实际逆变器非线性机制。</p>",
            "<table><thead><tr><th>条件电压端口</th><th>实际积分拍</th><th>最大电流范数 A</th>"
            "<th>与等效 R 轨迹最大差 A</th></tr></thead><tbody>",
        ]
    )
    for key, label in (
        ("effective", "等效 R"),
        ("instantaneous_drop", "瞬时损失"),
        ("sample_held_drop", "旧拍保持损失"),
        ("unmodeled_drop_omitted", "省略损失负例"),
    ):
        gap = n["max_trajectory_difference_A"].get(key)
        diff = "基准" if gap is None else f"{gap:.6g}"
        out.append(
            f"<tr><td>{label}</td><td>{n['ticks_by_branch'][key]}</td>"
            f"<td>{n['max_current_norm_A'][key]:.6f}</td><td>{diff}</td></tr>"
        )
    out.extend(
        [
            f"</tbody></table><p>1970 拍、7880 原生 RK4 子步；独立定输入仿射参考误差 "
            f"{n['independent_affine_error_A']:.3g} A。省略分支第70拍首次越过设定 5 A 数值保护，"
            f"保留 {n['max_current_norm_A']['unmodeled_drop_omitted']:.6f} A 后停止。"
            "该数值保护不是实际电机额定/保护定义。固定速度及合成磁链参考，不是作者实验输入。</p>",
            "<p>区别于 SPM Fig.6/7/10 和 IPM Fig.11 LPF；未获得原始 RLS、"
            "端电压、PWM、实际无感观测器或独立科学与硬件验收。</p>",
            f"<details><summary>聚合证据身份</summary><p>报告：{_h(p['result_sha'])}</p></details></section>",
        ]
    )
    return "".join(out)
