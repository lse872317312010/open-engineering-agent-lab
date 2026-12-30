"""Opt-in read-only native code and receipt binding for Li FCS-MPCC.

This benchmark has no generated model or EvidenceLib view. Do not invent one.
The detached trusted receipt binds exact native code and existing full trace.
"""

import csv
import io
import math
from pathlib import Path

from benchmarks import frontier_li_fcs_mpc as fcs
from tools.workbench.paper_lc_evidence import SHA, _digest, _file, _h, require

DOI = fcs.DOI
ENTRY = "benchmarks/frontier_li_fcs_mpc.py"
MODES = ("conventional", "CSMDO", "ACSMDO", "matched_fixed")
CASES = tuple((name, mode) for name, *_ in fcs.mp for mode in MODES)
COLUMNS = (
    "case mode k id iq id_next iq_next ref_q applied_idx selected_idx applied_alpha "
    "applied_beta selected_alpha selected_beta vd_applied vq_applied i_hat_d_next "
    "i_hat_q_next w_hat_next f_hat_d f_hat_q f_hat_w f_true_d f_true_q f_true_w "
    "pred_id2 pred_iq2 prediction_cost runnerup_gap local_exact_error"
).split()
TRACE_LIMIT = 32 * 1024**2
RECEIPT_FIELDS = {
    "schema",
    "reviewed_dependency_base",
    "source_url",
    "source_pdf_sha256",
    "dependency_sha256",
    "entrypoint_sha256",
    "python",
    "numpy",
    "artifacts",
    "scientific_acceptance",
    "hardware_verified",
}


def _json_bytes(raw):
    # Strict decoding via established source reader equivalent, including duplicate
    # keys and nonfinite values; the producer's canonical encoding is also required.
    import json

    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate receipt/result JSON key")
            result[key] = value
        return result

    document = json.loads(raw, object_pairs_hook=unique)
    require(
        type(document) is dict and fcs.json_bytes(document) == raw,
        "noncanonical FCS receipt/result JSON",
    )
    return document


def case_ids():
    return tuple("/".join(pair) for pair in CASES)


def _artifact(root, name, binding):
    require(
        type(binding) is dict
        and set(binding) == {"bytes", "sha256"}
        and type(binding["bytes"]) is int
        and 0 < binding["bytes"] <= TRACE_LIMIT
        and isinstance(binding["sha256"], str)
        and SHA.fullmatch(binding["sha256"]),
        "invalid FCS artifact identity",
    )
    path = root / name
    require(
        path.is_file()
        and path.resolve() == path
        and path.is_relative_to(root)
        and path.stat().st_size == binding["bytes"],
        "FCS artifact file identity differs",
    )
    raw = path.read_bytes()
    require(
        len(raw) == binding["bytes"] and _digest(raw) == binding["sha256"],
        "FCS artifact digest differs",
    )
    return raw


def _parse_trace(raw, selected, summaries):
    reader = csv.reader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
    require(next(reader, None) == COLUMNS, "FCS trace columns differ")
    series = []
    max_exact = 0.0
    for pair in CASES:
        # All case identities are checked, not merely an unverified selection by label.
        summary = summaries[pair]
        require(summary["n"] == fcs.N and summary["guard"] is None, "FCS case count differs")
        prev_current, prev_selection = (0.0, 0.0), 0
        e2, local, peak = [], [], 0.0
        for tick in range(fcs.N):
            row = next(reader, None)
            require(
                row is not None
                and len(row) == len(COLUMNS)
                and tuple(row[:2]) == pair
                and row[2] == str(tick),
                "FCS trace case or epoch differs",
            )
            values = [float(v) for v in row[3:]]
            require(all(math.isfinite(v) for v in values), "nonfinite FCS sample")
            di, qi, dn, qn, ref, applied, chosen = values[:7]
            require(
                (di, qi) == prev_current
                and applied == prev_selection
                and chosen in range(len(fcs.gates)),
                "FCS switching/current handoff differs",
            )
            require(
                tuple(values[7:9]) == tuple(fcs.vectors[int(applied)])
                and tuple(values[9:11]) == tuple(fcs.vectors[int(chosen)]),
                "FCS switch vector identity differs",
            )
            # Native code constants are pinned through exact entrypoint bytes.
            torque = 5 if tick < 300 else 15 if tick < 600 else 10
            require(ref == torque / (fcs.psi * 1.5 * fcs.p), "FCS reference epoch differs")
            require(values[-1] >= 0 and values[-2] >= 0, "negative recorded error or cost gap")
            prev_current, prev_selection = (dn, qn), int(chosen)
            e2.append(di * di + (qi - ref) ** 2)
            local.append(values[-1])
            peak = max(peak, abs(dn), abs(qn))
            if pair == selected:
                series.append((tick * fcs.Ts, qi, ref, qn))
        # Recompute deterministic summaries directly from actual records.
        require(
            math.isclose(
                math.sqrt(math.fsum(e2) / fcs.N),
                summary["joint_rmse"],
                rel_tol=1e-12,
                abs_tol=1e-12,
            )
            and max(local) == summary["max_exact"]
            and peak == summary["peak"],
            "FCS recorded case summary differs",
        )
        max_exact = max(max_exact, max(local))
    require(next(reader, None) is None, "extra FCS trace rows")
    return series, max_exact


def load_fcs_projection(root, receipt_sha, case, catalog_row):
    """Verify previously recorded native run, without running benchmark or writing."""
    require(
        isinstance(receipt_sha, str) and SHA.fullmatch(receipt_sha),
        "previously trusted lowercase receipt SHA-256 required",
    )
    require(case in case_ids(), "unknown FCS case")
    selected = tuple(case.split("/"))
    root = Path(root).absolute()
    require(root.is_dir() and root.resolve() == root, "linked or invalid evidence root")
    entry = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and entry is not None
        and catalog_row["input_policy"] == "bundled"
        and entry["path"] == ENTRY,
        "catalog does not bind reviewed FCS entrypoint",
    )
    entry_sha = _digest(_file(fcs.ROOT, ENTRY).read_bytes())
    require(entry["sha256"] == entry_sha, "reviewed FCS entrypoint bytes differ")
    raw = _file(root, "receipt.json").read_bytes()
    require(_digest(raw) == receipt_sha, "FCS receipt identity differs")
    receipt = _json_bytes(raw)
    require(
        set(receipt) == RECEIPT_FIELDS
        and receipt["schema"] == "oeal.li-fcs-mpc-receipt/1"
        and receipt["reviewed_dependency_base"] == fcs.BASE
        and receipt["entrypoint_sha256"] == entry_sha
        and receipt["dependency_sha256"] == fcs.PINS
        and receipt["source_url"] == fcs.SOURCE_URL
        and receipt["source_pdf_sha256"] is None
        and receipt["scientific_acceptance"] == "not_evaluated"
        and receipt["hardware_verified"] is False,
        "FCS receipt native code/source/scope binding differs",
    )
    fcs.verify_dependencies()
    require(
        set(receipt["artifacts"]) == {"result.json", "trace.csv"}, "invalid FCS receipt inventory"
    )
    result_raw = _artifact(root, "result.json", receipt["artifacts"]["result.json"])
    result = _json_bytes(result_raw)
    trace = _artifact(root, "trace.csv", receipt["artifacts"]["trace.csv"])
    require(
        result["schema"] == "oeal.li-fcs-mpc-scoped/1"
        and result["doi"] == DOI
        and result["source_url"] == fcs.SOURCE_URL
        and result["source_pdf_sha256"] is None
        and result["scientific_acceptance"] == "not_evaluated"
        and result["hardware_verified"] is False
        and result["original_experiment_reproduced"] is False
        and result["substeps"] == fcs.SUB
        and result["trace_rows"] == len(CASES) * fcs.N
        and result["trace_bytes"] == len(trace)
        and result["trace_sha256"] == receipt["artifacts"]["trace.csv"]["sha256"]
        and result["historical_trace_sha256"] == fcs.HISTORICAL_TRACE
        and result["matches_historical_trace"] is (result["trace_sha256"] == fcs.HISTORICAL_TRACE),
        "FCS result identity/scope differs",
    )
    summaries = {}
    for item in result["cases"]:
        pair = (item["case"], item["mode"])
        require(pair not in summaries, "duplicate FCS case summary")
        summaries[pair] = item
    require(tuple(summaries) == CASES, "FCS result case inventory differs")
    series, max_exact = _parse_trace(trace, selected, summaries)
    require(
        max_exact == result["max_stationary_exact"] and len(series) == fcs.N,
        "FCS selected trace differs",
    )
    mismatch = []
    for name, *_ in fcs.mp[1:]:
        baseline = summaries[name, "conventional"]["joint_rmse"]
        candidate = summaries[name, "ACSMDO"]["joint_rmse"]
        mismatch.append(
            dict(
                case=name,
                conventional_rmse_a=baseline,
                acs_rmse_a=candidate,
                improves=candidate < baseline,
            )
        )
    require(
        result["mismatch_comparisons"] == mismatch
        and result["mismatch_improves"] == sum(v["improves"] for v in mismatch)
        and result["mismatch_worsens"]
        == sum(v["acs_rmse_a"] > v["conventional_rmse_a"] for v in mismatch),
        "FCS mismatch comparison identity differs",
    )
    _, rm, lm, pm, jm, bm = next(m for m in fcs.mp if m[0] == selected[0])
    return dict(
        case=case,
        count=len(series),
        series=series,
        period=fcs.Ts,
        receipt_sha=receipt_sha,
        entry_sha=entry_sha,
        plant_sha=fcs.PINS["src/oeal/models/pmsm.py"],
        trace_sha=result["trace_sha256"],
        summary_sha=receipt["artifacts"]["result.json"]["sha256"],
        rmse=summaries[selected]["joint_rmse"],
        error=summaries[selected]["max_exact"],
        improves=result["mismatch_improves"],
        worsens=result["mismatch_worsens"],
        comparison_n=len(mismatch),
        scope=result["model_scope"],
        actual_parameters=dict(
            R_ohm=fcs.R * rm,
            L_h=fcs.L * lm,
            flux_wb=fcs.psi * pm,
            J_kg_m2=fcs.J * jm,
            B_nms=fcs.B * bm,
        ),
        parameters=dict(
            R_ohm=fcs.R,
            L_h=fcs.L,
            flux_wb=fcs.psi,
            pole_pairs=fcs.p,
            dc_bus_v=fcs.Vdc,
            speed_rpm=fcs.rpm,
        ),
    )


def render_local_fcs(p):
    """Only recorded sampled waveform, not fabricated controller model topology."""
    series = p["series"]
    lo, hi = min(min(r[1:3]) for r in series), max(max(r[1:3]) for r in series)
    span, duration = hi - lo or 1.0, series[-1][0] or 1.0

    def points(col):
        return " ".join(
            f"{20 + 560 * r[0] / duration:.3f},{130 - 110 * (r[col] - lo) / span:.3f}"
            for r in series
        )

    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · FCS-MPCC 原生代码与运行凭证</h4>",
        "<p>核对已有运行凭证和完整记录文件；未执行仿真。"
        "该实现没有生成模型说明、EvidenceLib 账本或拓扑图，不能推断连线。"
        "固定转速电流环条件实验；原论文与历史科学/硬件门槛不变。</p><dl>",
        f"<dt>工况</dt><dd>{_h(p['case'])} · {p['count']} ticks · {_h(p['period'])} s</dd>",
    ]
    for label, key in (
        ("运行凭证", "receipt_sha"),
        ("原生控制器代码", "entry_sha"),
        ("PMSM 植物代码", "plant_sha"),
        ("记录轨迹", "trace_sha"),
        ("结果", "summary_sha"),
    ):
        parts.append(f"<dt>{label}摘要</dt><dd><code>{_h(p[key])}</code></dd>")
    parts.extend(
        [
            "</dl><h4>参数 · 已核对代码的名义参数及所选工况</h4><dl>",
        ]
    )
    for k, v in p["parameters"].items():
        parts.append(f"<dt>{_h(k)}</dt><dd>{_h(v)}</dd>")
    parts.append("</dl><p>所选工况实际植物参数（按已核对代码的失配倍率计算）：</p><dl>")
    for k, v in p["actual_parameters"].items():
        parts.append(f"<dt>{_h(k)}</dt><dd>{_h(v)}</dd>")
    parts.extend(
        [
            "</dl><h4>实验 · 同一采样时刻 q 电流与参考</h4>",
            '<svg viewBox="0 0 600 150" width="100%" role="img" aria-label="recorded q samples">',
            '<rect x="20" y="20" width="560" height="110" fill="none" stroke="#c7d8d7"/>',
            f'<polyline points="{points(2)}" fill="none" stroke="#a65b18" '
            'stroke-width="2" stroke-dasharray="4 3"/>',
            f'<polyline points="{points(1)}" fill="none" stroke="#175f59" stroke-width="2"/>',
            "</svg>",
            f"<p>绿色 q 电流，橙色参考。采样时间 0–{_h(series[-1][0])} s；"
            f"纵向范围 {_h(lo)}–{_h(hi)} A。末端 q 电流 {_h(series[-1][3])} A "
            "为该末行区间端点。</p>",
            f"<p>所选工况联合电流 RMSE {_h(p['rmse'])} A；"
            f"原生积分与独立解析一步最大差 {_h(p['error'])} A（原记录误差，不是原论文波形）。</p>",
            f"<p>已记录参数失配比较：{p['improves']}/{p['comparison_n']} 改善，"
            f"{p['worsens']}/{p['comparison_n']} 变差；负结果保留。</p></div>",
        ]
    )
    return "".join(parts)
