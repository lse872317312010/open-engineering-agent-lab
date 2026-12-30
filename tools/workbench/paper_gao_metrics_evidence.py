"""Local Gao source Fig7/Table III diagnostic, separate from preceding evidence."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

ROOT = Path(__file__).resolve().parents[2]
DOI = "10.1109/iros.2017.8206141"
ENTRY = "benchmarks/classic_gao_metrics.py"
CODE_SHA = "1e68c6cf7f5b32a69b336a36545b816dab728a3541dbbbdca0ed0eb170abf424"
RESULT_SHA = "d96d500114467b9322eed28a9861ba4307a6fb8f846bf6a8f40657e0e4b84965"
PDF_SHA = "bd60e493be864429e03e7c77d7dd1b153e536d1012dac8e7b3f0541093ac4313"
ROW_SHA = "e494e4f0d76eabe090b10f0462f55e94eb417f5ffea81eb48cb09a936d8b00b7"
MANIFEST_SHA = "5120e28cb86b71d8be8a206c60c0fc5a43860b0b7eac77cdabd1966e6ae2f16e"
PINS = {
    ENTRY: CODE_SHA,
    "benchmarks/classic_gao_fig2.py":
        "e395e9cf19bb7f129e5687eca1d3839eb08f5d46073754f6286b514f58986285",
    "benchmarks/classic_gao_paired_identification.py":
        "1da8028fe6948f2431db83fd1aeaa80aebcf90999e60637657ab070b0e269b8e",
    "benchmarks/classic_paper_components.py":
        "a5cd8b637eccf37aba84153a74f0935a707f84413219dcc3807fe430ae2199aa",
    "examples/paper/classic_gao.json":
        "94e99d24c2f0a0969e4bfb9043ea3b99ed7d461a47d3a0a486e344a1fc0082e3",
    "examples/paper/classic_gao.md":
        "e9e61434e121c4b754ad5accaf876338e14c756877d961131323eecda32d4f35",
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
TABLE = (
    ("velocity", "0.8875", "38.52", "0.1812", 3),
    ("velocity_load", "0.9368", "26.51", "0.1181", 6),
    ("velocity_temperature_load", "0.9872", "5.215", "0.02501", 8),
)


def _bind(historical, manifest):
    require(
        type(historical) is dict
        and historical.get("id") == "6.2"
        and historical.get("source_artifact_sha256") == PDF_SHA
        and historical.get("scientific_acceptance") == "not_evaluated"
        and document_hash(historical) == ROW_SHA,
        "Gao historical identity differs",
    )
    require(
        type(manifest) is dict
        and manifest.get("doi") == DOI
        and manifest.get("intake_cohort") == "classic36"
        and document_hash(manifest) == MANIFEST_SHA,
        "Gao canonical Fig2 manifest differs",
    )


def _close(a, b):
    return type(a) in (int, float) and math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-12)


def _validate(r):
    require(
        r["paper_doi"] == "10.1109/IROS.2017.8206141"
        and r["source_pdf_sha256"] == PDF_SHA
        and r["source_pages"] == 6
        and r["source_raw_data_rows"] == 0
        and all(
            r[k] is False
            for k in (
                "author_model_statistics_recomputed_from_raw",
                "full_paper_acceptance",
                "hardware_acceptance",
            )
        ),
        "Gao source scope differs",
    )
    a = r["table3"]
    require(
        [
            (
                x["model"],
                x["source_fitness"],
                x["source_rmse"],
                x["source_rmspe"],
                x["source_parameter_count"],
            )
            for x in a
        ]
        == list(TABLE),
        "Gao Table III identity differs",
    )
    for x in a:
        f, m, rp = map(float, (x["source_fitness"], x["source_rmse"], x["source_rmspe"]))
        require(
            _close(x["rmse_ratio"], m / 38.52)
            and _close(x["rmspe_ratio"], rp / 0.1812)
            and _close(x["resid_factor"], (1 - f) / (m * m))
            and _close(x["implied_unadjusted_target_variance"], m * m / (1 - f)),
            "Gao Table III ratios differ",
        )
        fm = 0.00005
        mm = 0.0005 if x["model"] == TABLE[2][0] else 0.005
        lo, hi = x["resid_factor_rounding_interval"]
        require(
            _close(lo, (1 - f - fm) / (m + mm) ** 2) and _close(hi, (1 - f + fm) / (m - mm) ** 2),
            "Gao rounding bounds differ",
        )
    b = r["fig7"]
    require(
        [(x["metric"], x["model"]) for x in b]
        == [(k, v[0]) for k in ("rmse_ratio", "rmspe_ratio") for v in TABLE],
        "Gao Fig7 inventory differs",
    )
    for i, x in enumerate(b):
        value = a[i % 3][x["metric"]]
        require(
            _close(x["table_normalized_ratio"], value)
            and _close(x["abs_difference"], abs(x["display_ratio"] - value))
            and _close(x["geometric_guard"], 0.01018351253332977)
            and x["compatible"] is True
            and x["abs_difference"] <= x["geometric_guard"],
            "Gao Fig7 comparison differs",
        )
    require(max(x["abs_difference"] for x in b) < 0.000225, "Gao Fig7 max gap differs")
    factor = a[2]["resid_factor"] / a[0]["resid_factor"]
    lo = a[2]["resid_factor_rounding_interval"][0] / a[0]["resid_factor_rounding_interval"][1]
    hi = a[2]["resid_factor_rounding_interval"][1] / a[0]["resid_factor_rounding_interval"][0]
    require(
        _close(r["conditional_residual_factor_ratio"], factor)
        and all(
            _close(x, y)
            for x, y in zip(
                r["conditional_residual_factor_rounding_interval"], (lo, hi), strict=True
            )
        )
        and lo > 6
        and r["standard_shared_dataset_max_ratio"] == 6
        and r["standard_shared_dataset_min_n"] == 10
        and r["standard_shared_dataset_compatible"] is False,
        "Gao conditional same-dataset witness differs",
    )
    s = r["source_condition"]
    require(
        s["source_speed_deg_s"] == 80
        and s["source_temperature_c"] == 15
        and s["source_load_permille"] == 450
        and s["source_friction_rounded_permille"] == 334
        and s["source_efficiency_less_than_percent"] == 58
        and _close(s["native_friction_permille"], 333.586680314215)
        and _close(s["decimal_reference_permille"], 333.586680314215)
        and _close(s["native_reference_gap"], 0)
        and _close(s["conditional_efficiency_percent"], 45000 / (450 + 333.586680314215))
        and s["efficiency_scope"]
        == "steady useful load/(load+friction), same output-side torque scale",
        "Gao source condition differs",
    )
    return r


def load_gao_metric_projection(result_path, result_sha, source_pdf, historical_row, manifest_row):
    _bind(historical_row, manifest_row)
    require(result_sha == RESULT_SHA, "reviewed Gao aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(_digest(raw) == RESULT_SHA, "Gao result bytes differ")

    def unique(items):
        out = {}
        for k, v in items:
            require(k not in out, "duplicate Gao JSON key")
            out[k] = v
        return out

    r = json.loads(raw, object_pairs_hook=unique)
    require(
        type(r) is dict
        and (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
        "noncanonical Gao result",
    )
    _validate(r)
    pdf = Path(source_pdf).absolute()
    source = _file(pdf.parent, pdf.name).read_bytes()
    require(len(source) == 1423712 and _digest(source) == PDF_SHA, "Gao exact source differs")
    for name, digest in PINS.items():
        require(_digest(_file(ROOT, name).read_bytes()) == digest, "Gao reviewed code differs")
    return dict(report=r, result_sha=RESULT_SHA, code_sha=CODE_SHA)


def render_local_gao_metric(p):
    r = p["report"]
    names = ("速度", "速度–负载", "速度–温度–负载")
    parts = [
        '<section class="local-paper-evidence" data-local-evidence="gao-source-metrics">',
        "<h4>Gao 2017 · Fig.7 / Table III 原始报告指标与口径核对</h4>",
        "<p>准确第一作者PDF pp.3031–3032，保留原有Fig.2和双向摩擦辨识证据。"
        "源报告统计量、图形读数、条件推论及既有Eq.16原生算术分别展示，无原始数据重分发。</p>",
        f"<p>源PDF <code>{PDF_SHA}</code><br>审核代码 <code>{CODE_SHA}</code><br>"
        f"派生结果 <code>{RESULT_SHA}</code></p>",
        "<h5>原作者Table III：三种模型统计量</h5>",
        "<table><thead><tr><th>模型</th><th>Fitness</th><th>RMSE</th><th>RMSPE</th>"
        "<th>RMSE相对值</th><th>RMSPE相对值</th></tr></thead><tbody>",
    ]
    for name, v in zip(names, r["table3"], strict=True):
        parts.append(
            f"<tr><td>{name}</td><td>{v['source_fitness']}</td>"
            f"<td>{v['source_rmse']}</td><td>{v['source_rmspe']}</td>"
            f"<td>{v['rmse_ratio']:.6f}</td><td>{v['rmspe_ratio']:.6f}</td></tr>"
        )
    parts += [
        "</tbody></table>",
        "<h5>Fig.7 六个原图矢量柱与表格归一化校核</h5>",
        "<table><thead><tr><th>指标</th><th>模型</th><th>图形</th><th>表格</th>"
        "<th>绝对差</th></tr></thead><tbody>",
    ]
    for i, v in enumerate(r["fig7"]):
        parts.append(
            f"<tr><td>{('RMSE', 'RMSPE')[i // 3]}</td><td>{names[i % 3]}</td>"
            f"<td>{v['display_ratio']:.6f}</td><td>{v['table_normalized_ratio']:.6f}</td>"
            f"<td>{v['abs_difference']:.6f}</td></tr>"
        )
    s = r["source_condition"]
    parts += [
        "</tbody></table>",
        "<p>6/6柱与表格相容，最大差0.000225，图形保护0.010184；"
        "不是作者原始样本重算或统计置信区间。</p>",
        "<h5>调整R²与RMSE的条件口径排除</h5>",
        "<p>若三模型使用同一无权目标样本集、标准RMSE=SSE/n开方及常规调整R²，"
        "基准3参数、完整8参数，整数n≥10，则残差因子比"
        "(1−R²adj)/RMSE²之比=(n−4)/(n−9)≤6。"
        "打印值为6.207566，舍入区间[6.177782,6.237400]，排除该特定共同数据集解释。"
        "实际样本掩码、权重、自由度及口径未知，不认定作者错误。</p>",
        "<h5>原文同工作点的既有Eq.16复核</h5>",
        f"<p>80°/s、15°C、450‰载荷，原生摩擦{str(round(s['native_friction_permille'], 6))}‰，"
        "独立Decimal参考一致，与源报告334‰的舍入相容。"
        f"统一输出侧扭矩尺度下，稳态有用载荷比例{s['conditional_efficiency_percent']:.4f}%，"
        "相容源文&lt;58%，不是实测效率，也不包含电机逆变器其它损耗。"
        "0行作者原始记录、未宣称完整论文或独立硬件验收。</p></section>",
    ]
    return "".join(parts)
