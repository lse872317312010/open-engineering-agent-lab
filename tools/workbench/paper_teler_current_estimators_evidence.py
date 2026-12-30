"""Read-only exact Teler source-display and conditional native aggregate projection."""

import json
import math
from pathlib import Path

from benchmarks import frontier_teler_current_estimators as teler
from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = teler.DOI
ENTRY = "benchmarks/frontier_teler_current_estimators.py"
ROOT = Path(teler.__file__).resolve().parents[1]
REVIEWED_RESULT_SHA = "8e23d24c9007f37112b23cd1d2ba3ae82357f2b507ff190c2bf94e7c209274ca"
REVIEWED_CODE_SHA = "c175b1a4b7bf87217fd1b45ca6f50bc6e76e1422a1d37f2f1522d8ad79b1db87"
LABELS = ("VCS", "LUTE", "ELUTE")


def _json(raw):
    def unique(items):
        obj = {}
        for k, v in items:
            require(k not in obj, "duplicate Teler JSON key")
            obj[k] = v
        return obj

    obj = json.loads(raw, object_pairs_hook=unique)
    require(
        type(obj) is dict
        and (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Teler JSON",
    )
    return obj


def _num(x):
    return type(x) in (int, float) and math.isfinite(x)


def load_teler_current_projection(result_path, result_sha, pdf_path, catalog_row):
    """Verify reviewed exact output/catalog/source bytes, no raster decoder or solver invocation."""
    require(result_sha == REVIEWED_RESULT_SHA, "reviewed Teler result identity required")
    e = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["input_policy"] == "operator_local"
        and catalog_row["intake_cohort"] == "frontier_dec30"
        and e is not None
        and e["path"] == ENTRY,
        "catalog does not bind reviewed Teler entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(e["sha256"] == code_sha == REVIEWED_CODE_SHA, "reviewed Teler entrypoint bytes differ")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == result_sha, "Teler aggregate result identity differs")
    r = _json(raw)
    require(
        r["doi"] == DOI
        and r["source_url"] == teler.URL
        and r["source_pdf_sha256"] == teler.PDF_SHA
        and r["source_note_sha256"] == teler.TRANS_SHA == teler.sha(teler.TEXT.encode())
        and r["source_table1"] == teler.TABLE
        and all(
            r[k] is False
            for k in (
                "source_original_lut",
                "source_original_logs",
                "original_closed_loop_acceptance",
                "independent_hardware_acceptance",
            )
        ),
        "Teler source/run/scope identity differs",
    )
    teler.verify_pdf(Path(pdf_path).absolute())
    f = r["source_figures"]
    bars = f["rows"]
    summary = f["summary"]
    require(
        f["decoded_rgb_sha256"] == {str(k): v for k, v in teler.FIG_RGB.items()}
        and len(bars) == 150
        and {(a["scenario"], a["torque_percent"], a["speed_percent"], a["method"]) for a in bars}
        == {
            (scenario, t, speed, method)
            for scenario in ("CSCL", "SCL")
            for t in (0, 25, 50, 75, 100)
            for speed in (10, 25, 50, 75, 100)
            for method in LABELS
        },
        "Teler display coverage differs",
    )
    for a in bars:
        lo, hi = a["aperture_A"]
        mid = a["center_A"]
        require(
            all(_num(x) for x in (lo, hi, mid))
            and 0 <= lo <= mid <= hi
            and type(a["solid_top_px"]) is int
            and 146 <= a["solid_top_px"] < 423,
            "Teler display aperture differs",
        )
    require(
        len(summary) == 6 and sum(sum(x["within_display"]) for x in summary) == 36,
        "Teler source summary compatibility differs",
    )
    for a in summary:
        expected = teler.TABLE[a["scenario"]][LABELS.index(a["method"])]
        require(
            a["reported"] == expected
            and len(a["display_center"]) == len(a["display_bounds"]) == 6
            and all(
                _num(mid)
                and _num(lo)
                and _num(hi)
                and lo <= mid <= hi
                and lo - 0.0005 <= v <= hi + 0.0005
                for v, mid, (lo, hi) in zip(
                    expected, a["display_center"], a["display_bounds"], strict=True
                )
            ),
            "Teler source statistic display bounds differ",
        )
    source = r["source_parameters"]
    require(
        source
        == dict(
            R_PSO_ohm=teler.R,
            L_PSO_H=teler.L,
            psi_PSO_Wb=teler.PSI,
            R_inverter_ohm=1.32,
            deadtime_us=3.91,
            C_nF=1.47,
        )
        and r["assumed_pole_pairs"] == 4
        and r["assumed_periods_s"] == [0.0001, 0.0005]
        and r["native_unique_periods"] == 4000
        and r["generated_probes"] == 960
        and 0 <= r["independent_flux_reference_max_A"] < 1e-7
        and 0 <= r["independent_current_jacobian_max_H"] < 1e-10
        and 0 <= r["independent_angle_derivative_max_Wb_per_rad"] < 1e-10
        and 0 <= r["generated_current_max_A"] < 1e-12
        and 0 <= r["generated_sg_max_rad_s"] < 1e-10,
        "Teler conditional native summary differs",
    )
    cases = r["cases"]
    require(
        len(cases) == 56
        and {(a["period_s"], a["rpm"], a["source_kind"], a["method"]) for a in cases}
        == {
            (h, rpm, kind, method)
            for h in (0.0001, 0.0005)
            for rpm in (150, 1500)
            for kind in ("linear", "extended")
            for method in teler.METHODS
        }
        and sum(a["ticks"] for a in cases) == 25835
        and sum(a["rejected"] for a in cases) == 6,
        "Teler conditional coverage differs",
    )
    for a in cases:
        require(
            type(a["rejected"]) is bool
            and 0 < a["ticks"] <= 494
            and a["attempted_speed_samples"] == a["ticks"] + int(a["rejected"])
            and (a["ticks"] < 494) == a["rejected"]
            and all(_num(a[k]) and a[k] >= 0 for k in ("vector_rmse_A", "speed_rms_rad_s")),
            "Teler completed/rejected prefix metrics differ",
        )
    b = {
        a["method"]: a
        for a in cases
        if a["rpm"] == 1500 and a["period_s"] == 0.0005 and a["source_kind"] == "extended"
    }
    require(
        b["vcs"]["vector_rmse_A"] > 0.5
        and b["elute"]["vector_rmse_A"] < 0.04
        and b["elute_electrical_theta"]["vector_rmse_A"] > 0.3
        and b["elute_sg"]["vector_rmse_A"] > 0.1
        and b["jacobian"]["rejected"]
        and b["jacobian"]["ticks"] == 142
        and b["elute_wrapped_sg"]["rejected"]
        and b["elute_wrapped_sg"]["ticks"] == 68,
        "Teler retained estimator counterexamples differ",
    )
    timing = r["timing"]
    require(
        [x["period_s"] for x in timing] == [0.0001, 0.0005]
        and all(
            math.isclose(a["window_center_delay_s"], 3 * a["period_s"])
            and math.isclose(a["source_sg_rad_s"], a["actual_center_rad_s"], abs_tol=1e-10)
            and math.isclose(a["endpoint_lsq_rad_s"], a["actual_endpoint_rad_s"], abs_tol=1e-10)
            and a["endpoint_noise_gain_per_s"] / a["sg_noise_gain_per_s"] > 3.6
            for a in timing
        ),
        "Teler causal SG timing/noise evidence differs",
    )
    return dict(
        result_sha=result_sha,
        code_sha=code_sha,
        pdf_sha=teler.PDF_SHA,
        source_note_sha=teler.TRANS_SHA,
        report=r,
    )


def render_local_teler_current(p):
    r = p["report"]
    f = r["source_figures"]
    bars = f["rows"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Teler 电流传感器故障补偿 VCS/LUTE/ELUTE</h4>",
        "<p>Power Electronics and Drives 2026，原文 VOR CC BY4，精确本地 PDF 哈希已核对。"
        "本页无原图、LUT 或作者电流原始记录，读取审核汇总，不运行原始代码、解码或仿真。</p><dl>",
        f"<dt>DOI</dt><dd>{_h(DOI)}</dd>",
        f"<dt>原 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>数学笔记 SHA-256</dt><dd><code>{_h(p['source_note_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>审核结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<h5>原论文实际图示数据 · 与独立合成条件分开</h5>",
        "<p>原 2.5 kW Lenze、1500rpm、6.6 A、id*=0，25速/负载点。"
        "PSO VCS R=1.38Ω，Ld=Lq=39.7mH，ψ=.3484Wb；逆变器标定 R=1.32Ω、Cout=1.47nF、"
        "死区3.91µs。原控制时钟与极对数不确认。Fig10（CSCL）和 Fig11（SCL）"
        "PDF 第14页原嵌入图、1970×490 栅格，150条彩柱按轴读出。"
        "柱顶抗锯齿和坐标框区间为图示读数不确定度，不是实测误差棒。</p>",
        "<p>表1 六种方法/模式，每种6项统计，36/36 落入保守显示区间。"
        "下表统计向量顺序为平均/中位/最小/最大/样本标准差/范围。原作者标准差定义未绑定，"
        "独立保留总体标准差区间。RMSE 为 dq 向量模 RMS，不是轴平均。</p>",
        "<table><thead><tr><th>模式</th><th>方法</th><th>作者表1 A</th>"
        "<th>图示中心 A</th><th>图示区间 A</th></tr></thead><tbody>",
    ]

    def vec(x):
        return " / ".join(f"{v:.6g}" for v in x)

    def interval(x):
        return f"{x[0]:.6g}–{x[1]:.6g}"

    for a in f["summary"]:
        parts.append(
            f"<tr><td>{_h(a['scenario'])}</td><td>{_h(a['method'])}</td>"
            f"<td>{vec(a['reported'])}</td><td>{vec(a['display_center'])}</td>"
            "<td>" + " / ".join(interval(z) for z in a["display_bounds"]) + "</td></tr>"
        )
    parts += [
        "</tbody></table><p>额定点 CSCL LUTE 的原图柱中心约3.66667 A，保守区间 "
        "包含表1最大值3.668 A。总体趋势不代表每一工况支配。</p>",
        "<table><thead><tr><th>模式</th><th>负载 %</th><th>速度 %</th>"
        "<th>VCS 图中心 [区间] A</th><th>LUTE 图中心 [区间] A</th>"
        "<th>ELUTE 图中心 [区间] A</th></tr></thead><tbody>",
    ]
    lookup = {
        (a["scenario"], a["torque_percent"], a["speed_percent"], a["method"]): a for a in bars
    }
    for scenario in ("CSCL", "SCL"):
        for torque in (0, 25, 50, 75, 100):
            for speed in (10, 25, 50, 75, 100):
                cells = []
                for method in LABELS:
                    a = lookup[(scenario, torque, speed, method)]
                    cells.append(f"<td>{a['center_A']:.6g} [{interval(a['aperture_A'])}]</td>")
                parts.append(
                    f"<tr><td>{scenario}</td><td>{torque}</td><td>{speed}</td>"
                    + "".join(cells)
                    + "</tr>"
                )
    parts += [
        "</tbody></table><h5>独立条件化电气积分</h5>",
        "<p>假设 p=4，Ts=100/500µs，150/1500rpm 基准速度上叠加独立正弦变化。"
        "VCS 源 Eq5 顺序 Euler（q 更新用新 d）；LUTE/ELUTE 源 Eq8/11 采用历史交叉导数，"
        "q 转速磁链项用新 d/旧 q。ELUTE 位置导数用机械速度，不是电气速度。"
        "磁链模型为独立合成互易映射，不是假造作者 LUT。无原机械闭环或控制切换复现。</p>",
        f"<p>8 条轨迹 {r['native_unique_periods']} 个保持，独立磁链坐标 Newton+RK4 参考差 "
        f"{r['independent_flux_reference_max_A']:.6g} A；电流 Jacobian / 位置导数有限差分差 "
        f"{r['independent_current_jacobian_max_H']:.6g} H / "
        f"{r['independent_angle_derivative_max_Wb_per_rad']:.6g} Wb/rad。"
        f"{r['generated_probes']} 个生成 Eq5/8/11/13 探针最大差 "
        f"{r['generated_current_max_A']:.6g} A、{r['generated_sg_max_rad_s']:.6g} rad/s。</p>",
        "<p>56 个重复观测条件，25835 个完成步，6 个前缀被拒绝。"
        "拒绝前缀的 RMS 不与完整轨迹直接比较；显式 Jacobian Euler 的失败不是连续模型不稳定。"
        "原生速度 RMS 与尝试样本数包括被拒绝步的最后一次速度输入。</p>",
        "<table><thead><tr><th>Ts µs</th><th>rpm</th><th>合成磁链模型</th><th>分支</th>"
        "<th>完成 / 速度输入数</th><th>状态</th><th>dq 向量 RMS A</th><th>速度 RMS rad/s</th>"
        "</tr></thead><tbody>",
    ]
    for a in r["cases"]:
        status = "拒绝前缀" if a["rejected"] else "完整条件"
        parts.append(
            f"<tr><td>{a['period_s'] * 1e6:.5g}</td><td>{a['rpm']}</td>"
            f"<td>{_h(a['source_kind'])}</td><td>{_h(a['method'])}</td>"
            f"<td>{a['ticks']} / {a['attempted_speed_samples']}</td><td>{status}</td>"
            f"<td>{a['vector_rmse_A']:.6g}</td><td>{a['speed_rms_rad_s']:.6g}</td></tr>"
        )
    parts += [
        "</tbody></table><h5>因果 SG 窗口与噪声代价</h5>",
        "<p>源 Eq13 中心七点二次拟合：最后可用位置 k，导数对应 k−3，更新 k→k+1。"
        "不能当作最新速度；独立端点二次拟合消除标签延迟但噪声增益更大。"
        "未解包角度的周期跳变会导致速度脉冲，四条条件前缀拒绝保留。</p>",
        "<table><thead><tr><th>Ts µs</th><th>中心延迟 µs</th><th>SG中心 rad/s</th>"
        "<th>端点 LS rad/s</th><th>SG噪声增益 1/s</th><th>端点噪声增益 1/s</th>"
        "</tr></thead><tbody>",
    ]
    for a in r["timing"]:
        parts.append(
            f"<tr><td>{a['period_s'] * 1e6:.6g}</td><td>{a['window_center_delay_s'] * 1e6:.6g}</td>"
            f"<td>{a['source_sg_rad_s']:.6g}</td><td>{a['endpoint_lsq_rad_s']:.6g}</td>"
            f"<td>{a['sg_noise_gain_per_s']:.6g}</td><td>{a['endpoint_noise_gain_per_s']:.6g}</td></tr>"
        )
    parts += [
        "</tbody></table><p>没有取得作者真实 LUT/PSO 训练记录、原始日志、时钟或实际控制器；"
        "不宣称原 CSCL/SCL 闭环复现或独立硬件验证。</p></div>"
    ]
    return "\n".join(parts)
