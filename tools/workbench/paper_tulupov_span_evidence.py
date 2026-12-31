"""Private exact Decimal normalization diagnostic, no model fit or workbook replay."""
import json
from decimal import Decimal
from pathlib import Path

from benchmarks import tulupov_span_diagnostic as b
from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.5281/zenodo.22767461"
ROW_SHA = "8d1f1c4ddb0a0f55a471750dd28ae4a2e9d589c4800a2d545516eafae7ca75a5"
MANIFEST_SHA = "d5358467b543e22d593251d05b97bf7f8513796c82f891b3a0d27c1bcf5f28c0"
RESULT_SHA = "df54e6e60c4d57a717cf35a3a81cb091cb1078e6c4b4a18b3b6b8d2049614319"
CODE_SHA = "51160e541eab6d3a524f3473fbd49482b59c413a4e518cbf6220109613fc9285"


def load_tulupov_span_projection(result_path, result_sha, source, previous, row, manifest):
    require(type(row) is dict and document_hash(row) == ROW_SHA
            and type(manifest) is dict and document_hash(manifest) == MANIFEST_SHA,
            "Tulupov canonical catalog/manifest differs")
    require(result_sha == RESULT_SHA, "reviewed Tulupov span aggregate required")
    p = Path(result_path).absolute()
    raw = _file(p.parent, p.name).read_bytes()
    require(len(raw) == 6442 and _digest(raw) == RESULT_SHA,
            "Tulupov span aggregate differs")
    r = json.loads(raw)
    require((json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode() == raw,
            "Tulupov canonical aggregate differs")
    require(r["doi"] == DOI and r["data_doi"] == "10.5281/zenodo.21826940"
            and r["runner_sha256"] == CODE_SHA
            and r["prior_result_sha256"] == b.PRIOR_SHA
            and r["prior_runner_sha256"] == b.PRIOR_CODE_SHA
            and r["workbook_sha256"] == b.WORKBOOK_SHA
            and all(r[k] is False for k in (
                "alternative_is_source_confirmed", "prior_heldout_fit_repeated",
                "native_replayed", "original_numerical_acceptance", "independent_hardware")),
            "Tulupov reviewed scope differs")
    require(_digest(_file(b.ROOT, "benchmarks/tulupov_span_diagnostic.py").read_bytes())
            == CODE_SHA, "Tulupov reviewed runner differs")
    _, old, _ = b.pinned(source, previous)
    require(r["source"] == old["source"]["assets"]
            and len(r["stages"]) == 9 and r["stages"]["documented_test_rows"]["count"] == 201
            and [k for k, q in r["stages"].items() if q["matches_exact_numerator"]]
            == ["alternative_raw_positive_torque"]
            and [k for k, q in r["stages"].items() if q["possible_with_printed_numerator"]]
            == ["alternative_raw_positive_torque"],
            "Tulupov reviewed stage inventory differs")
    return r


def render_local_tulupov_span(r):
    names = {
        "raw_all": "全部原始行",
        "documented_current_quadrant": "原定义电流象限",
        "documented_abs_torque_ge1": "原定义|T|≥1",
        "documented_bin_tolerance": "原定义分箱容差",
        "documented_all_retained": "原定义全部保留",
        "documented_train_rows": "原定义训练行",
        "documented_test_rows": "原定义测试行",
        "documented_train_grid": "原定义训练组均值",
        "alternative_raw_positive_torque": "另假设：原始正转矩",
    }

    def fmt(v, digits=6):
        return f"{Decimal(v):.{digits}f}"

    parts = [
        '<section class="local-paper-evidence" data-local-evidence="tulupov-span-diagnostic">',
        "<h4>Tulupov · MathWorks NRMSE归一化范围诊断</h4>",
        "<p>核验原v1预印本/v2.0.0补充包、原冻结聚合与本次Decimal XML行定义聚合；"
        "本次不重解码原表、不拟合、不更改原716训练/201测试。"
        "原分箱误差最大d2.499986A/q19.955498A，16/16组通过、无边界平局/容差剔除。</p>",
        "<p>原冻结RMSE1.9773867927744682Nm、论文NRMSE0.696%；"
        "要求分母范围283.903344–284.311545Nm。"
        "即使允许刊印RMSE末位舍入，保守范围283.776023–284.327822Nm。"
        "表中的范围相容不是更改测试集或证明源采用该范围。</p>",
        "<table><thead><tr><th>行范围</th><th>数量</th><th>跨度Nm</th>"
        "<th>同冻结RMSE的NRMSE%</th><th>相容</th></tr></thead><tbody>",
    ]
    for k, label in names.items():
        q = r["stages"][k]
        parts.append(
            f"<tr><td>{label}</td><td>{q['count']}</td><td>{fmt(q['span_Nm'])}</td>"
            f"<td>{fmt(q['nrmse_percent'], 9)}</td>"
            f"<td>{'是' if q['matches_exact_numerator'] else '否'}</td></tr>"
        )
    parts += [
        "</tbody></table><p>八种原范围均不相容，原全保留0.697074893%、"
        "测试0.697441017%与论文不符，保留原失败。"
        "仅另假设的筛选前正转矩925行（包含8个原本排除的&lt;1Nm正转矩行），"
        "跨度284.266667Nm、0.695609800%可舍入至0.696。"
        "非源已证实的唯一分母或新验收；必须有作者归一化行清单才能确认。"
        "不修改既有控制模型、历史门槛或原始测试，"
        "无原生动态、完整论文数值或独立硬件验收。</p></section>",
    ]
    return "".join(parts)
