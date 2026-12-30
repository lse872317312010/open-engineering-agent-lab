"""Operator-local projection of reviewed LuGre Eq.15 velocity aggregate only."""

import json
import math
from pathlib import Path

from tools.workbench.paper_lc_evidence import _digest, _file, _h, require

DOI = "10.1109/9.376053"
ENTRY = "benchmarks/classic_lugre_velocity.py"
ROOT = Path(__file__).resolve().parents[2]
SOURCE_SHA = "f9916aa030348ae2eb2a42b29b05b179f9a89a8eda47881f7ef26136fe5cfc7a"
REVIEWED_CODE_SHA = "8af9c3afde080e6c2602cddcdf4514d95a08b1175b2f0bc34f759addefb47242"
REVIEWED_RESULT_SHA = "22769290b7cdda8a3baee866a5502ef50e644f762efb57885e41156d1f210389"
LABELS = (
    "连续 · 标称补偿",
    "连续 · 速度偏置 +200 µm/s",
    "连续 · Fc/Fs +20%",
    "连续 · 不使用补偿",
    "采样 · 0.1 ms",
    "采样 · 1 ms",
    "采样 · 5 ms",
    "采样 · 10 ms",
    "采样 · 1 ms +速度偏置",
    "采样 · 1 ms 半积分步",
)


def _json(raw):
    def unique(items):
        data = {}
        for key, value in items:
            require(key not in data, "duplicate LuGre JSON key")
            data[key] = value
        return data

    result = json.loads(raw, object_pairs_hook=unique)
    require(
        type(result) is dict
        and (json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n").encode() == raw,
        "noncanonical LuGre aggregate JSON",
    )
    return result


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def load_lugre_velocity_projection(result_path, result_sha, pdf_path, catalog_row):
    """Pin source, result, catalog and executable bytes; never execute the model."""
    require(result_sha == REVIEWED_RESULT_SHA, "reviewed LuGre result identity required")
    entry = catalog_row.get("entrypoint")
    ref = catalog_row.get("cohort_ref")
    require(
        catalog_row.get("doi") == DOI
        and catalog_row.get("input_policy") == "operator_local"
        and catalog_row.get("intake_cohort") == "classic36"
        and isinstance(ref, dict)
        and ref.get("group") == "classic"
        and ref.get("id") == "6.1"
        and isinstance(entry, dict)
        and entry.get("path") == ENTRY
        and entry.get("module") == "benchmarks.classic_lugre_velocity",
        "catalog does not bind reviewed LuGre velocity entrypoint",
    )
    code_sha = _digest(_file(ROOT, ENTRY).read_bytes())
    require(
        code_sha == REVIEWED_CODE_SHA == entry.get("sha256"),
        "reviewed LuGre entrypoint bytes differ",
    )
    result_path = Path(result_path).absolute()
    raw = _file(result_path.parent, result_path.name).read_bytes()
    require(_digest(raw) == result_sha, "LuGre aggregate result identity differs")
    report = _json(raw)
    require(
        report["doi"] == DOI
        and report["source_sha256"] == SOURCE_SHA
        and report["source"] == "Table I, Eq15, Theorem2 p424"
        and report["original_scientific_acceptance"] is False
        and report["hardware_acceptance"] is False,
        "LuGre source/scope differs",
    )
    pdf = Path(pdf_path).absolute()
    require(pdf.resolve() == pdf, "linked LuGre PDF")
    require(
        _digest(_file(pdf.parent, pdf.name).read_bytes()) == SOURCE_SHA, "wrong original LuGre PDF"
    )
    params = report["source_parameters"]
    require(
        params
        == dict(
            Fc=1.0, Fs=1.5, m=1.0, sigma0=100000.0, sigma1=math.sqrt(100000.0), sigma2=0.4, vs=0.001
        )
        and report["assumed_controller"] == dict(H=100.0, k=0.5),
        "LuGre dimensional source or fixture parameters differ",
    )
    cases = report["cases"]
    require(
        len(cases) == 10 and sum(c["native_steps"] for c in cases) == 330000,
        "LuGre run count differs",
    )
    for i, c in enumerate(cases):
        require(
            all(
                _number(c[k])
                for k in (
                    "tracking_rms_m_s",
                    "terminal_true_velocity_rms_m_s",
                    "terminal_measured_velocity_rms_m_s",
                    "peak_true_error_m_s",
                    "final_force_estimation_error_n",
                    "terminal_position_drift_m",
                    "final_z_error_m",
                )
            )
            and all(
                c[k] >= 0
                for k in (
                    "tracking_rms_m_s",
                    "terminal_true_velocity_rms_m_s",
                    "terminal_measured_velocity_rms_m_s",
                    "peak_true_error_m_s",
                )
            )
            and c["native_steps"] == (60000 if i == 9 else 30000),
            "LuGre aggregate metrics differ",
        )
        if i < 4:
            require(
                c["kind"] == "continuous"
                and c["compensate"] is (i != 3)
                and c["bias_m_s"] == (0.0002 if i == 1 else 0)
                and c["plant_fc_fs_scale"] == (1.2 if i == 2 else 1.0)
                and len(c["max_oracle_by_state"]) == 4
                and all(_number(v) and v >= 0 for v in c["max_oracle_by_state"]),
                "LuGre continuous case identity differs",
            )
        else:
            require(
                c["kind"] == "sampled"
                and c["period_s"] == (0.0001, 0.001, 0.005, 0.01, 0.001, 0.001)[i - 4]
                and c["plant_step_s"] == (0.00005 if i == 9 else 0.0001)
                and c["bias_m_s"] == (0.0002 if i == 8 else 0)
                and c["terminated_scope_exceeded"] is False
                and c["plant_fc_fs_scale"] == 1.0
                and all(
                    _number(c[k]) and 0 <= c[k] < 1e-10
                    for k in ("held_observer_state_max_m", "compiled_force_max_n")
                ),
                "LuGre sampled case identity differs",
            )
    nominal = cases[0]
    require(
        0 <= nominal["energy_identity_max"] < 1e-12
        and 0 <= nominal["max_positive_energy_step"] < 1e-12
        and 0 < nominal["final_storage"] < nominal["initial_storage"]
        and cases[2]["tracking_rms_m_s"] > 5 * nominal["tracking_rms_m_s"]
        and cases[7]["tracking_rms_m_s"] > 20 * cases[5]["tracking_rms_m_s"]
        and abs(cases[1]["final_force_estimation_error_n"]) > 0.01
        and abs(cases[8]["final_force_estimation_error_n"]) > 0.01
        and cases[1]["terminal_measured_velocity_rms_m_s"]
        > 100 * cases[1]["terminal_true_velocity_rms_m_s"]
        and abs(cases[9]["tracking_rms_m_s"] - cases[5]["tracking_rms_m_s"]) < 1e-10,
        "LuGre conditional negative/nominal relationships differ",
    )
    return dict(report=report, result_sha=result_sha, code_sha=code_sha, pdf_sha=SOURCE_SHA)


def render_local_lugre_velocity(p):
    """Actual aggregate table only; no generated curves or source image bytes."""
    r = p["report"]
    cases = r["cases"]
    nominal = cases[0]
    clock_rms = " / ".join(f"{c['tracking_rms_m_s'] * 1e6:.3f}" for c in cases[4:8])
    clock_ratio = cases[7]["tracking_rms_m_s"] / cases[5]["tracking_rms_m_s"]
    force_max = max(c["compiled_force_max_n"] for c in cases[4:])
    observer_max = max(c["held_observer_state_max_m"] for c in cases[4:])
    step_delta = abs(cases[9]["tracking_rms_m_s"] - cases[5]["tracking_rms_m_s"])
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · LuGre Eq.15 速度跟踪摩擦观测器 · 经典6.1</h4>",
        "<p>已核验原文 Table I、p.424 Eq.15/Theorem 2、审核代码和原生实验结果。"
        "这里是速度控制，不是此前 Fig.8 位置 PID 或 Eq.12–14 位置观测器。"
        "原文未给出该速度观测器的实际 H/k、速度轨迹、采样时序或硬件原始记录。"
        "仅展示真实计算的汇总结果，不绘制未记录的波形。</p><dl>",
        f"<dt>原始 PDF SHA-256</dt><dd><code>{_h(p['pdf_sha'])}</code></dd>",
        f"<dt>审核代码 SHA-256</dt><dd><code>{_h(p['code_sha'])}</code></dd>",
        f"<dt>可信结果 SHA-256</dt><dd><code>{_h(p['result_sha'])}</code></dd></dl>",
        "<h4>结构与参数 · 连续定理与离散实现分离</h4>",
        "<p>速度参考 → 速度误差反馈与加速度前馈 → 摩擦力估计补偿 → 质量/动态摩擦 → "
        "实测速度和刷毛状态观测器。物理模型 Table I：σ₀=100000 N/m，"
        "σ₁=√100000 N·s/m，σ₂=0.4 N·s/m，Fc=1 N，Fs=1.5 N，vs=0.001 m/s。"
        "m=1 kg 取自原文单位质量示例；条件测试声明 H=100 N·s/m、k=0.5，"
        "3 s 平滑换向参考（幅值上界 3 mm/s），初始刷毛误差 5 µm，非作者已知设置。</p>",
        "<p>连续标称条件以 e=v−vd、δ=z−ẑ、r=e+σ₁δ/m，"
        "B=σ₀/m−Hσ₁/m²&gt;0，V=r²/B+δ²/k。"
        "直接导数为 −2Hr²/(mB)−2(a(v)/k+σ₁/m)δ²。"
        "只在模型准确、无速度偏置且此常数 H 条件下核查；不推广至任何离散周期或不确定参数。</p>",
        "<p>离散分支：起点测量速度、保持执行器力；复用编译的 100 µs LuGre 固定保持组件"
        "及精确保持观测器修正。OEAL RK4 植物以 100 µs 步推进，最后一组采用 50 µs 独立网格检查。"
        "无执行器饱和模型和实际驱动器安全认证。</p>",
        "<h4>真实求解汇总 · 10 组 / 330000 原生积分步</h4>",
        "<p>速度误差单位 µm/s，稳态指标是最后 0.5 s 的 RMS；"
        "末端摩擦力估计误差为 N，采样分支使用最后周期起点的保持估计，不是同步重算。</p>",
        "<table><thead><tr><th>工况</th><th>积分步</th><th>全过程 RMS</th>"
        "<th>峰值绝对误差</th><th>末段真实 RMS</th><th>末段测量 RMS</th>"
        "<th>末端摩擦估计误差 (N)</th></tr></thead><tbody>",
    ]
    for label, c in zip(LABELS, cases, strict=True):
        parts.append(
            f"<tr><th>{_h(label)}</th><td>{c['native_steps']}</td>"
            f"<td>{c['tracking_rms_m_s'] * 1e6:.3f}</td>"
            f"<td>{c['peak_true_error_m_s'] * 1e6:.3f}</td>"
            f"<td>{c['terminal_true_velocity_rms_m_s'] * 1e6:.3e}</td>"
            f"<td>{c['terminal_measured_velocity_rms_m_s'] * 1e6:.3e}</td>"
            f"<td>{c['final_force_estimation_error_n']:.6e}</td></tr>"
        )
    parts.extend(
        [
            "</tbody></table><h4>采样时钟与终点指标反例</h4>",
            f"<p>0.1/1/5/10 ms 的全过程 RMS 分别为 "
            f"{clock_rms} µm/s。"
            f"10 ms 全过程 RMS 为 1 ms 的 {clock_ratio:.2f} 倍，"
            f"峰值 {cases[7]['peak_true_error_m_s'] * 1e3:.3f} mm/s，末段真实速度仍近零。"
            "只看末段不能验收完整动态性能；不宣称作者的离散系统不稳定。</p>",
            f"<p>Fc/Fs 增 20%：全过程 RMS 达标称的 "
            f"{cases[2]['tracking_rms_m_s'] / nominal['tracking_rms_m_s']:.2f} 倍；"
            f"连续测量偏置 +200 µm/s 后，末段真实 RMS "
            f"{cases[1]['terminal_true_velocity_rms_m_s'] * 1e6:.4f} µm/s，"
            f"测量 RMS {cases[1]['terminal_measured_velocity_rms_m_s'] * 1e6:.3f} µm/s，"
            f"末端摩擦估计误差 {cases[1]['final_force_estimation_error_n']:.6f} N。"
            "实际静止不代表观测器准确。采样偏置保留相同量级摩擦误差。</p>",
            "<h4>独立参考与能量条件</h4><dl>",
            "<dt>标称变换误差系统 DOP853 最大速度差</dt>"
            f"<dd>{nominal['max_oracle_by_state'][1]:.3e} m/s</dd>",
            f"<dt>非标称同物理方程自适应对照最大速度差</dt>"
            f"<dd>{max(c['max_oracle_by_state'][1] for c in cases[1:4]):.3e} m/s</dd>",
            f"<dt>标称直接能量导数差</dt><dd>{nominal['energy_identity_max']:.3e}</dd>",
            f"<dt>标称数值储能最大正增量</dt><dd>{nominal['max_positive_energy_step']:.3e}</dd>",
            f"<dt>标称储能始末（此归一化实现）</dt><dd>{nominal['initial_storage']:.3e} → "
            f"{nominal['final_storage']:.3e}</dd>",
            f"<dt>编译摩擦力最大差</dt><dd>{force_max:.3e} N</dd>",
            f"<dt>精确保持观测器状态最大差</dt><dd>{observer_max:.3e} m</dd>",
            f"<dt>1 ms 半积分步 RMS 差</dt><dd>{step_delta:.3e} m/s</dd>",
            "</dl><p>自适应积分曾报告 scalar divide 数值警告，返回有限结果并检查求解成功。"
            "非标称自适应对照复用了同一物理方程，不是独立定理证明。无真实实验记录或原文速度曲线验收，"
            "<strong>完整原文数值复现及独立硬件门槛均未通过。</strong></p></div>",
        ]
    )
    return "".join(parts)
