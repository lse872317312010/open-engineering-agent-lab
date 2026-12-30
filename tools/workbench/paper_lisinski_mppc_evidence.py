"""Operator-local aggregate Lisiński gradient and native conditional PVVS projection."""

import json
import math
from pathlib import Path

from benchmarks import frontier_lisinski_mppc as mppc
from tools.workbench.paper_lc_evidence import SHA, _digest, _file, _h, require

DOI = mppc.DOI.lower()
ENTRY = "benchmarks/frontier_lisinski_mppc.py"
ROOT = Path(mppc.__file__).resolve().parents[1]
REVIEWED_RESULT_SHA = "7465a2de3afe14a3e315bf71d596812aec40a3ddbbe07718845e13679b789984"

MODES = {
    "pred_k1_signed": "k+1 预测·带符号",
    "pred_k2_old_signed": "k+2 预测（旧电压）·带符号",
    "pred_k1_abs": "k+1 预测·绝对值",
}


def _json(raw):
    def unique(items):
        obj = {}
        for key, value in items:
            require(key not in obj, "duplicate Lisiński JSON key")
            obj[key] = value
        return obj

    obj = json.loads(raw, object_pairs_hook=unique)
    require(
        type(obj) is dict
        and (json.dumps(obj, sort_keys=True, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Lisiński JSON",
    )
    return obj


def _num(x):
    return type(x) in (int, float) and math.isfinite(x)


def load_lisinski_mppc_projection(result_path, result_sha, source_pdf, catalog_row):
    """Read the reviewed exact aggregate and publisher VOR only; no simulation."""
    require(result_sha == REVIEWED_RESULT_SHA, "reviewed Lisiński result identity required")
    e = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["input_policy"] == "operator_local"
        and catalog_row["intake_cohort"] == "frontier_dec30"
        and e is not None
        and e["path"] == ENTRY,
        "catalog does not bind reviewed Lisiński entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(e["sha256"] == code_sha, "reviewed Lisiński entrypoint bytes differ")
    path = Path(result_path).absolute()
    raw = _file(path.parent, path.name).read_bytes()
    require(_digest(raw) == result_sha, "Lisiński aggregate result identity differs")
    r = _json(raw)
    require(
        r["doi"] == mppc.DOI
        and r["source"] == mppc.SOURCE
        and r["source_sha256"] == mppc.PDF_SHA
        and all(
            r[k] is False
            for k in (
                "author_normalization_confirmed",
                "author_epoch_confirmed",
                "original_closed_loop_acceptance",
                "independent_hardware_acceptance",
            )
        ),
        "Lisiński source/run/scope identity differs",
    )
    mppc.source_identity(source_pdf)
    t = r["table4"]
    require(
        t
        == dict(
            dt=mppc.DT,
            R=mppc.R,
            L=mppc.L,
            flux=mppc.FLUX,
            p=mppc.P,
            Kt_table=mppc.KT,
            Kt_eq2=1.5 * mppc.P * mppc.FLUX,
            J=list(mppc.JS),
            B=mppc.B,
            Kp=mppc.KP,
        ),
        "Lisiński Table 4 parameters differ",
    )
    g = r["gradient"]
    z = g["max_errors"]
    require(
        g["cases"] == 27
        and SHA.fullmatch(g["compiler_sha"])
        and all(
            _num(z[k]) and 0 <= z[k] < 1e-10
            for k in (
                "compiler",
                "causal_euler_jac",
                "sequential_jac",
                "normalized_jac",
                "native_halving",
                "hybrid_causal_jac",
                "hybrid_sequential_jac",
            )
        )
        and 0 <= z["sequential_cost_gradient"] < 1e-5
        and z["normalized_literal_jac"] > 0.77
        and z["causal_vs_printed_cost_gradient"] > 200
        and z["native_vs_printed_cost_gradient"] > 200
        and 0.500 < g["native_ratio_min"][0] < g["native_ratio_max"][0] < 0.501
        and 0.166 < g["native_ratio_min"][1] < g["native_ratio_max"][1] < 0.168
        and len(g["lipschitz"]) == 3
        and all(
            x["j"] == j and abs(x["full_eigenvalues"][1] - x["printed_Lf"]) < 1e-12
            for x, j in zip(g["lipschitz"], mppc.JS, strict=True)
        ),
        "Lisiński gradient/epoch evidence differs",
    )
    rows = r["pvvs"]
    keys = [(j, a, k) for j in mppc.JS for a in (1.0, 4.0) for k in MODES]
    require(
        len(rows) == len(keys) == 18 and sum(x["ticks"] for x in rows) == 7200,
        "Lisiński native hold count differs",
    )
    for a, (j, amp, mode) in zip(rows, keys, strict=True):
        require(
            a["j"] == j
            and a["reference_A"] == amp
            and a["mode"] == mode
            and a["ticks"] == 400
            and all(
                _num(a[k]) and a[k] >= 0
                for k in (
                    "q_rmse_A",
                    "current_abs_max_A",
                    "voltage_norm_max_V",
                )
            )
            and a["voltage_norm_max_V"] <= 100.000000001
            and type(a["voltage_limit_ticks"]) is int
            and 0 <= a["voltage_limit_ticks"] <= 400,
            "Lisiński native branch evidence differs",
        )
    require(
        [x["voltage_limit_ticks"] for x in rows[:3]] == [3, 159, 3]
        and rows[1]["q_rmse_A"] > rows[0]["q_rmse_A"],
        "Lisiński adverse timing baseline differs",
    )
    p = r["polynomial"]
    require(
        p["e_positive"] == [0.2, 0.78, mppc.KP * mppc.DT / mppc.L]
        and p["positive_volts"] == [mppc.g(x) for x in p["e_positive"]]
        and p["negative_volts"] == [mppc.g(-x) for x in p["e_positive"]]
        and p["positive_volts"][1] < 100 < p["negative_volts"][1],
        "Lisiński signed polynomial evidence differs",
    )
    s = r["source_table5"]
    require(
        s["labels"] == ["full CCS", "hybrid CCS", "full FGM-MPPC", "hybrid FGM-MPPC"]
        and all(
            len(s[k]) == 4 and all(_num(x) and x >= 0 for x in s[k])
            for k in (
                "ise",
                "ise_first",
                "ise_last",
                "iq_ripple",
                "speed_ripple",
            )
        )
        and s["iq_ripple"] == [0.6489, 0.4387, 0.6853, 0.8403],
        "Lisiński source Table 5 evidence differs",
    )
    return dict(
        result_sha=result_sha,
        code_sha=code_sha,
        source_sha=r["source_sha256"],
        table4=t,
        gradient=g,
        rows=rows,
        polynomial=p,
        table5=s,
    )


def render_local_lisinski_mppc(p):
    g = p["gradient"]
    z = g["max_errors"]
    t = p["table4"]
    poly = p["polynomial"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Lisiński/Tarczewski 位置预测控制</h4>",
        "<p>已核对 CC BY 4.0 发布版 PDF，原文参数表与独立条件实验。"
        "本页不运行仿真，不分发 PDF 或原始曲线。</p><dl>",
        f"<dt>论文 DOI</dt><dd>{_h(DOI)}</dd>",
        f"<dt>出版版 PDF SHA-256</dt><dd><code>{_h(p['source_sha'])}</code></dd>",
        f"<dt>审核结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd></dl>",
        "<h5>原文参数与物理电压端口</h5>",
        f"<p>10 kHz，R {t['R']} Ω、L {t['L'] * 1000:.1f} mH、磁链 {t['flux']} Wb、"
        f"{t['p']} 极对、VSI 增益 {t['Kp']:.0f}，"
        "惯量 0.0072/0.0177/0.0313 kg m²。"
        f"表格 Kt {t['Kt_table']} vs Eq.2 磁链计算 {t['Kt_eq2']:.4f} Nm/A；"
        "源 Euler 用前者，OEAL 物理模型使用后者。</p>",
        "<h5>27 个状态的因果预测与梯度</h5>",
        "<p>严格 Eq.3 同步 Euler 的新候选电压 k+1→k+2 只直接改变电流，"
        "该步速度及位置对新电压的导数为零。打印 Eq.19–20 梯度对应另一种同一步"
        "先电流→后速度→再位置的顺序更新；作者真实时序与归一化尚未确认。</p>",
        f"<p>编译器差 {z['compiler']:.6g}，严格 Jacobian 有限差分误差 "
        f"{z['causal_euler_jac']:.6g}，顺序更新 {z['sequential_jac']:.6g}，"
        f"顺序代价梯度误差 {z['sequential_cost_gradient']:.6g}。"
        f"若使用归一化电压，需额外 Kp=100 链式系数，直接使用打印公式差 "
        f"{z['normalized_literal_jac']:.6g}。"
        "代价电压罚项仍须按其实际端口定义。</p>",
        f"<p>实际 OEAL RK4 8/16 子步敏感度差 {z['native_halving']:.6g}；"
        "原生速度/位置灵敏度与打印公式比值分别 "
        f"{g['native_ratio_min'][0]:.6f}–{g['native_ratio_max'][0]:.6f}、"
        f"{g['native_ratio_min'][1]:.6f}–{g['native_ratio_max'][1]:.6f}。"
        f"严格/原生条件误用打印机械导数的最大加权梯度差 "
        f"{z['causal_vs_printed_cost_gradient']:.6g}/"
        f"{z['native_vs_printed_cost_gradient']:.6g}（代价梯度单位，非跟踪误差）。"
        "这并非论文错误的定论。</p>",
        "<h5>预测电流控制 PVVS：18 条独立原生回放，共 7200 周期</h5>",
        f"<p>源 Eq.11 的 g(+0.78 A)={poly['positive_volts'][1]:.6f} V，"
        f"g(−0.78 A)={poly['negative_volts'][1]:.6f} V。"
        "文本 k+1 与打印 k+2 不同；k+2 使用旧电压是一种显式条件解释。"
        "Eq.4/5 第二步固定 k 速度。±1/±4 A 电流参考，延迟一拍，"
        "100 V 圆限制，四候选四象限，不是作者位置扫频闭环。</p>",
        "<table><thead><tr><th>J kg m²</th><th>参考绝对 A</th><th>分支</th>"
        "<th>q RMS 误差 A</th><th>最大 dq 分量 A</th><th>电压限幅周期/400</th>"
        "</tr></thead><tbody>",
    ]
    for row in p["rows"]:
        parts.append(
            f"<tr><td>{row['j']:.4f}</td><td>{row['reference_A']:.0f}</td>"
            f"<td>{_h(MODES[row['mode']])}</td><td>{row['q_rmse_A']:.6f}</td>"
            f"<td>{row['current_abs_max_A']:.6f}</td><td>{row['voltage_limit_ticks']}</td></tr>"
        )
    parts += [
        "</tbody></table><p>Jmin、±1 A 条件下，k+2 旧电压分支有 159 次限幅，"
        "而 k+1 带符号仅 3 次；其它条件可能改善或恶化，不能认定原算法实现。</p>",
        "<h5>原文 Table 5 实验汇总（不与上述电流阶跃作同工况比较）</h5>",
        "<table><thead><tr><th>结构</th><th>位置 ISE</th><th>首秒 ISE</th>"
        "<th>末秒 ISE</th><th>iq 波动 A</th><th>速度波动 rad/s</th></tr></thead><tbody>",
    ]
    s = p["table5"]
    for i, label in enumerate(s["labels"]):
        vals = [s[k][i] for k in ("ise", "ise_first", "ise_last", "iq_ripple", "speed_ripple")]
        parts.append(
            f"<tr><td>{_h(label)}</td>" + "".join(f"<td>{x:.6g}</td>" for x in vals) + "</tr>"
        )
    parts += [
        "</tbody></table><p>原文 2–10 Hz 位置扫频、共振、观测器与完整 FGM 优化"
        "未复现；原作者执行时序、归一化未确认。未独立硬件验证。"
        "原文报告实验指标与此条件原生仿真不可互相替代。</p></div>",
    ]
    return "\n".join(parts)
