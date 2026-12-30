"""Operator-local source-required Mai mixed holonomy aggregate panel."""

# ruff: noqa: E501
import hashlib
import json
from pathlib import Path

from benchmarks import mai_fem_angle_holdout as source
from benchmarks import mai_mixed_holonomy as benchmark
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import require

DOI = "10.3390/machines11080784"
ROW_SHA = "d6dcc23ca63077a2c6566ef96fe836cf20f5ec4eae9eec26ffce39f88b774e80"
RESULT_SHA = "825ad699cec71a0bea4ab9ecb21612aea637b9e6984e4fb630fa8cd124943f27"
CODE_SHA = "315297bdabefe6dfc892a422eeb332ebe9ea13d6c174e64db6f387125ab6cfe5"
ADAPTER_SHA = "721010e3b5d351e2a48cef80c64169673ec546bbc5b0ce9f63cfe0ead6507dae"
ENERGY_SHA = "2cbadf647262ceb405ce783d3df9b073f15a7582e36b23cae77e4174dcd334e2"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical_result(data):
    require(len(data) == 4869 and sha(data) == RESULT_SHA, "reviewed Mai result differs")
    r = json.loads(data)
    require(
        (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == data
        and r["schema"] == "oeal.mai.mixed-holonomy/1"
        and r["source_doi"] == DOI
        and r["dataset_doi"] == "10.5281/zenodo.7866449"
        and r["dataset_version"] == "v1"
        and r["code_sha256"] == CODE_SHA
        and r["prior_source_adapter_sha256"] == ADAPTER_SHA
        and r["prior_energy_diagnostic_sha256"] == ENERGY_SHA
        and all(
            r[k] is False
            for k in (
                "fit_performed",
                "native_model_admitted",
                "scientific_acceptance",
                "hardware_acceptance",
            )
        )
        and all(
            r[k] is True
            for k in (
                "source_is_FEM_not_measured",
                "quadrature_range_is_not_FEM_uncertainty_bound",
                "angular_cycle_normalized_not_source_timebase",
                "no_periodic_seam_crossing",
            )
        ),
        "reviewed Mai scope differs",
    )
    require(
        [g["cohort"] for g in r["groups"]] == ["A", "B"]
        and [g["rectangles"] for g in r["groups"]] == [270, 270]
        and [g["nodes"] for g in r["groups"]] == [6750, 6750]
        and [g["zero_excluded_empirical_quadrature_range_count"] for g in r["groups"]] == [77, 53]
        and benchmark.check_split() == [6750, 6750],
        "reviewed Mai cohort inventory differs",
    )
    return r


def load_mai_mixed_holonomy_projection(result_path, result_sha, source_root, catalog_row):
    require(
        isinstance(catalog_row, dict) and document_hash(catalog_row) == ROW_SHA,
        "canonical Mai frontier row differs",
    )
    require(result_sha == RESULT_SHA, "reviewed Mai result required")
    p = Path(result_path).absolute()
    require(
        p.resolve() == p and p.is_file() and p.stat().st_size == 4869,
        "exact unlinked Mai result required",
    )
    require(
        sha(Path(benchmark.__file__).read_bytes()) == CODE_SHA
        and sha(Path(source.__file__).read_bytes()) == ADAPTER_SHA
        and sha(Path(source.__file__).with_name("mai_energy_admission.py").read_bytes())
        == ENERGY_SHA,
        "reviewed Mai runner or source adapter differs",
    )
    # Do not rerun mixed loops, MAT parser, or old source diagnostics in rendering.
    # Verify the original four files byte for byte; standard library only for data ingest.
    r = canonical_result(p.read_bytes())
    root = Path(source_root).absolute()
    require(root.resolve() == root and root.is_dir(), "exact unlinked Mai source root required")
    raw = source.read_sources(root)
    require(
        r["source_sha256"] == {k: sha(v) for k, v in raw.items()},
        "reviewed original Mai source differs",
    )
    source.verify_native()
    return r


def render_local_mai_mixed_holonomy(r):
    # This function renders only the exact reviewed aggregate, not arbitrary numbers.
    canonical_result((json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())
    out = [
        '<section class="local-paper-evidence" data-local-evidence="mai-mixed-holonomy">',
        "<h4>Mai FEM · 混合电流–转子角保守势能闭环独立数值门槛</h4>",
        "<p>原始 FEM λ/τ 四源文件均为历史核验的 Zenodo v1 CC BY 4.0 数据；非实际硬件测量，不分发原数据。本补充不重复之前同角电流平面及全角周期能量诊断，不拟合，也不准入新的原生模型。</p>",
        f"<p>运行器 <code>{CODE_SHA}</code><br>聚合 <code>{RESULT_SHA}</code></p>",
        "<p>幅值不变dq及电角度约定下，dW′=λ·di+[T/(1.5p)−(λd iq−λq id)]dθ。两个完全分离的γ、径向电流和角度子集各270个40A×24°矩形，共540个、13500个原始网格坐标参与，未设训练集，不穿越周期接缝（γ=−180°仅取作规范端点）。源时钟单位冲突保留，仅使用标准化电周期。</p>",
        "<table><thead><tr><th>子集</th><th>细Simpson RMS / 最大绝对值（归一化J）</th><th>四种离散求积经验范围不含零</th><th>求积范围宽度RMS（归一化J）</th></tr></thead><tbody>",
    ]
    for g in r["groups"]:
        f = g["quadrature_residual_normalized_J"]["fine_simpson"]
        out.append(
            f"<tr><td>{g['cohort']}</td><td>{f['rms']:.9f} / {f['max_abs']:.9f}</td>"
            f"<td>{g['zero_excluded_empirical_quadrature_range_count']}/{g['rectangles']}</td>"
            f"<td>{g['quadrature_span_normalized_J']['rms']:.9f}</td></tr>"
        )
    out += [
        "</tbody></table>",
        "<p>粗/细梯形及Simpson求积是同一FEM网格的数值敏感性试验；四种数值的经验范围不是 FEM 误差界，不证明物理收敛或非保守，不能据此认定作者错误。</p>",
        f"<p>独立原始电流坐标标量边积分最大误差 {r['independent_scalar_simpson_max_error_normalized_J']:.3e} J；任意仅依赖θ的势能基准从反向边代数抵消，本次数值验证残差 ≤{max(g['gauge_cancellation_error_normalized_J'] for g in r['groups']):.3e} J。</p>",
        "<table><thead><tr><th>子集</th><th>反转转矩符号 RMS（归一化J）</th><th>遗漏dq交叉项 RMS（归一化J）</th></tr></thead><tbody>",
    ]
    for g in r["groups"]:
        out.append(
            f"<tr><td>{g['cohort']}</td><td>{g['wrong_torque_sign_fine_simpson_residual_normalized_J']['rms']:.6f}</td>"
            f"<td>{g['omit_cross_fine_simpson_residual_normalized_J']['rms']:.6f}</td></tr>"
        )
    out += [
        "</tbody></table><p>上述符号分支为条件反例，非原作者符号或程序推断。保留原始数组及旧诊断不变；保守角度势能模型、独立电流拟合留出、完整闭环及硬件准入仍未完成。</p></section>",
    ]
    return "".join(out)
