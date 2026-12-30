"""Read-only, stdlib-only projection of Gier's sealed Eq13 evidence archive.

No source PDF/workbook, source rows, benchmark runs, generated model files,
or archived code are imported. Archive/selected artifact hashes are already
pinned in the reviewed legacy ledger/benchmark, not supplied by the archive.
Only independently recomputed aggregates are returned for private HTML.
"""

import csv
import hashlib
import io
import json
import math
import os
import zipfile
from html import escape
from pathlib import Path

DOI = "10.3390/en17236096"
ENTRY = "benchmarks/gier_eq13_resistance.py"
ENTRY_SHA = "5becb17788c98ddef701defde40bb40a37b67d86efd710ab60df7a2239808e01"
ARCHIVE_SHA = "1938f1a682b491fe85b8de38aea9f9c2abe7fbe53e3e2ecb6569f1dc5e2a28c3"
ARCHIVE_SIZE = 450498
SOURCE_PDF_SHA = "4b31229e5f03aeffc8551ce7b7360a96d178d5d27f0b487a94e32a8aed7e2763"
SUPPLEMENT_SHA = "5eb81626c8d7eb80063eaa0421496d849a9c4ad49902457a7e28d9686c5c9649"
RESULT_SHA = "a5d75a3bbe053aa600bfa22bfc6afcdeeb921e7532bd086d539abf9128f5f7b2"
CSV_SHA = "bc7f6e1f1c273fc4b66d94a17cd90a52824985c10255de88aff139bd0fe6e532"
ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "oeal.gier.eq13-historical-projection/1"
MODES = (
    "two_sided",
    "before_only",
    "after_only",
    "table_73mohm",
    "winding_43p6mohm",
    "retrospective_all_row_mean",
)
LABELS = (
    "前后电阻均值",
    "仅前测",
    "仅后测",
    "表中 73 mΩ",
    "绕组 43.6 mΩ（负例）",
    "全数据回顾均值（前视，非预测）",
)
COLS = (
    ["quadrant", "sheet_row", "post_minus_pre_mohm", "abs_sensitivity_nm_per_mohm"]
    + [f"torque_error_{m}_nm" for m in MODES]
    + [f"torque_delta_{m}_nm" for m in MODES[1:]]
    + [f"dflux_delta_{m}_wb" for m in MODES[1:]]
    + [f"qflux_delta_{m}_wb" for m in MODES[1:]]
)
PINNED = {
    "benchmarks/gierczynski_identification.py": (
        "df779cc3cf1e4fe349735a1facf8c89b80ce2ee8c680f99dba62981d41702faf"
    ),
    "examples/paper/gierczynski_identification.md": (
        "48ccde2c94957db0d6d51832ef59d59adcc7fc5aefcf00be0f44d2352b88682e"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": (
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078"
    ),
    "src/oeal/paper_pipeline.py": (
        "4e517c93a3de18e58a0d8cc53195eaa4ccc6805dbb43c35316697e168a0bb40f"
    ),
}
EQ13_SHA = "50863424ecbbe966ba8912042c8941b6b7039c90a5305b0d90862225792a26ea"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "Duplicate Gier JSON key")
            result[key] = value
        return result

    def reject(value):
        raise ValueError(f"Invalid non-finite Gier JSON: {value}")

    def finite(value):
        x = float(value)
        require(math.isfinite(x), "Nonfinite Gier JSON number")
        return x

    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject, parse_float=finite)


def _file(path, size_limit, digest=None):
    path = Path(os.path.abspath(path))
    require(path.is_file() and path.resolve() == path, "Missing or linked Gier evidence file")
    require(path.stat().st_size <= size_limit, "Oversized Gier evidence file")
    raw = path.read_bytes()
    require(len(raw) <= size_limit, "Oversized Gier evidence bytes")
    if digest:
        require(sha(raw) == digest, "Gier evidence digest differs")
    return raw


def _check_catalog(row):
    require(type(row) is dict and row.get("doi") == DOI, "Wrong Gier catalog identity")
    manifest = _json(_file(ROOT / "src/oeal/data/paper-experiments.json", 2 * 1024**2))
    matches = [x for x in manifest["entries"] if x["doi"] == DOI]
    require(len(matches) == 1, "Gier canonical catalog identity missing or ambiguous")
    canonical = matches[0]
    require(all(row.get(k) == v for k, v in canonical.items()), "Gier catalog entry differs")
    for key, expected in (
        ("scientific_acceptance", "not_evaluated"),
        ("receipt_state", "not_loaded_or_verified"),
        (
            "gates",
            dict.fromkeys(
                ("algorithm", "native", "publication", "hardware"), "not_evaluated_by_catalog"
            ),
        ),
    ):
        require(key not in row or row[key] == expected, "Gier catalog gate differs")
    require(
        row["input_policy"] == "operator_local"
        and row["entrypoint"]["path"] == ENTRY
        and row["entrypoint"]["sha256"] == ENTRY_SHA,
        "Gier catalog entrypoint binding differs",
    )
    ledger = _json(_file(ROOT / "docs/fixed24-followup-ledger.json", 1024**2))
    matches = [r for r in ledger["receipts"] if r["doi"] == DOI and r["sha256"] == ARCHIVE_SHA]
    require(
        len(matches) == 1
        and matches[0]["scientific_acceptance"] == "not_evaluated"
        and matches[0]["hardware_acceptance"] == "not_evaluated",
        "Historical Gier archive ledger binding differs",
    )
    _file(ROOT / ENTRY, 1024**2, ENTRY_SHA)
    for name, digest in PINNED.items():
        _file(ROOT / name, 4 * 1024**2, digest)
    _file(ROOT / "benchmarks/gier_eq13_transcription.md", 16 * 1024, EQ13_SHA)


def _archive(path):
    raw = _file(path, ARCHIVE_SIZE, ARCHIVE_SHA)
    require(len(raw) == ARCHIVE_SIZE, "Gier archive byte size differs")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        members = z.infolist()
        names = [i.filename for i in members]
        require(
            len(names) == 9 and len(set(names)) == 9, "Duplicate or unexpected Gier archive entries"
        )
        items = []
        for name, size, digest in (
            ("evidence/result.json", 14863, RESULT_SHA),
            ("evidence/derived-errors.csv", 997299, CSV_SHA),
        ):
            info = z.getinfo(name)
            require(not info.is_dir() and info.file_size == size, "Gier artifact size differs")
            item = z.read(info)
            require(len(item) == size and sha(item) == digest, "Gier artifact hash differs")
            items.append(item)
    return _json(items[0]), items[1]


def _stats(values):
    require(bool(values) and all(math.isfinite(x) for x in values), "Empty/nonfinite stats")
    n = len(values)
    return {
        "rms": math.sqrt(math.fsum(x * x for x in values) / n),
        "mean": math.fsum(values) / n,
        "mae": math.fsum(abs(x) for x in values) / n,
        "max_abs": max(abs(x) for x in values),
        "min": min(values),
        "max": max(values),
    }


def _compare(a, b):
    if type(a) is dict:
        require(type(b) is dict and set(a) == set(b), "Gier summary fields differ")
        for k in a:
            _compare(a[k], b[k])
    elif type(a) is int:
        require(type(b) is int and a == b, "Gier summary count differs")
    else:
        require(
            type(b) in (int, float)
            and math.isfinite(b)
            and math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12),
            "Gier independent aggregate differs",
        )


def _parse_csv(raw):
    reader = csv.reader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
    require(next(reader, None) == COLS, "Gier derived-column identity differs")
    groups = {q: [] for q in range(1, 5)}
    prev = (0, 0)
    max_delta = max_sensitivity = max_torque_pair = max_flux_pair = 0.0
    for row in reader:
        require(len(row) == len(COLS), "Gier derived row width differs")
        q, n = int(row[0]), int(row[1])
        require(
            row[:2] == [str(q), str(n)] and q in groups and (q, n) > prev and 7 <= n <= 806,
            "Gier row identity/order differs",
        )
        prev = q, n
        values = [float(x) for x in row[2:]]
        require(
            all(math.isfinite(x) for x in values) and values[1] >= 0,
            "Nonfinite/negative sensitivity",
        )
        drift, sensitivity = values[:2]
        errors = values[2:8]
        deltas = values[8:13]
        dflux, qflux = values[13:18], values[18:23]
        for mode in range(5):
            max_delta = max(max_delta, abs(deltas[mode] - (errors[mode + 1] - errors[0])))
        max_sensitivity = max(
            max_sensitivity,
            abs(abs(deltas[0]) - abs(drift) * sensitivity / 2),
            abs(abs(deltas[1]) - abs(drift) * sensitivity / 2),
        )
        max_torque_pair = max(max_torque_pair, abs(deltas[0] + deltas[1]))
        max_flux_pair = max(max_flux_pair, abs(dflux[0] + dflux[1]), abs(qflux[0] + qflux[1]))
        groups[q].append((n, drift, errors, dflux, qflux))
        require(len(groups[q]) <= 521, "Too many Gier rows in quadrant")
    require(all(len(g) == 521 for g in groups.values()), "Gier quadrant coverage differs")
    require(
        all([x[0] for x in groups[q]] == [x[0] for x in groups[1]] for q in groups),
        "Gier worksheet row identity mismatch across quadrants",
    )
    require(
        max(max_delta, max_sensitivity, max_torque_pair, max_flux_pair) < 1e-10,
        "Gier derived error/resistance/flux identity mismatch",
    )
    return groups, dict(
        max_error_delta_residual_nm=max_delta,
        max_half_drift_sensitivity_residual_nm=max_sensitivity,
        max_symmetric_torque_delta_residual_nm=max_torque_pair,
        max_symmetric_flux_delta_residual_wb=max_flux_pair,
    )


def _group(rows):
    errors = [r[2] for r in rows]
    return {
        "rows": len(rows),
        "mode": {m: _stats([e[k] for e in errors]) for k, m in enumerate(MODES)},
        "two_sided_better_abs_rows": {
            m: sum(abs(e[0]) < abs(e[k]) for e in errors) for k, m in enumerate(MODES[1:], 1)
        },
        "two_sided_worse_abs_rows": {
            m: sum(abs(e[0]) > abs(e[k]) for e in errors) for k, m in enumerate(MODES[1:], 1)
        },
        "two_sided_above_2p5_percent_rated_rows": sum(abs(e[0]) > 0.025 * 163 for e in errors),
    }


def load_gier_projection(archive, catalog_row):
    """Validate the historical archive and recalculate aggregate errors only."""
    _check_catalog(catalog_row)
    result, trace = _archive(archive)
    require(
        result["schema"] == "oeal.gier.eq13-static-resistance-audit/1"
        and result["base"] == "10e2db0705b5af226f26696a48d869e9d37ab7fa"
        and result["source_pdf_sha"] == SOURCE_PDF_SHA
        and result["supplement_sha"] == SUPPLEMENT_SHA
        and result["derived_csv_sha"] == CSV_SHA
        and result["pinned_sources"] == PINNED
        and result["eq13_transcription_sha"] == EQ13_SHA
        and result["existing_eq7_transcription_sha"]
        == PINNED["examples/paper/gierczynski_identification.md"]
        and result["scientific_acceptance"] == "not_evaluated"
        and result["hardware_acceptance"] == "not_evaluated",
        "Gier historical source or scope identity differs",
    )
    require(
        result["rows"] == result["compiled_eq13_rows"] == 2084
        and result["independent_numeric_cells"] == 31260
        and result["compiled_eq7_to_4_rows"] == 12504,
        "Gier historical count differs",
    )
    groups, checks = _parse_csv(trace)
    rows = [r for q in groups for r in groups[q]]
    stats = {"0": _group(rows), **{str(q): _group(g) for q, g in groups.items()}}
    _compare(stats, result["groups"])
    drift = _stats([r[1] for r in rows])
    _compare(drift, result["post_minus_pre_mohm"])
    not_above = sum(r[1] <= 0 for r in rows)
    require(
        not_above == result["post_not_above_pre_count"] == 10, "Gier drift failure count differs"
    )
    flux = {MODES[0]: 0.0}
    for k, m in enumerate(MODES[1:]):
        flux[m] = math.sqrt(math.fsum(r[3][k] ** 2 + r[4][k] ** 2 for r in rows) / len(rows))
    _compare(flux, result["contrast_flux_rms_wb"])
    # Explain why 1424 per-row improvements can coexist with greater RMS.
    # This is a new decomposition of verified derived errors, not raw data.
    changes = [r[2][0] ** 2 - r[2][1] ** 2 for r in rows]
    negative = math.fsum(x for x in changes if x < 0)
    positive = math.fsum(x for x in changes if x > 0)
    combined = math.fsum(changes)
    require(negative < 0 < combined < positive, "Gier squared error contrast differs")
    return {
        "schema": SCHEMA,
        "doi": DOI,
        "archive_sha256": ARCHIVE_SHA,
        "entrypoint_sha256": ENTRY_SHA,
        "source_pdf_sha256": SOURCE_PDF_SHA,
        "supplement_sha256": SUPPLEMENT_SHA,
        "result_sha256": RESULT_SHA,
        "derived_csv_sha256": CSV_SHA,
        "eq13_transcription_sha256": EQ13_SHA,
        "eq7_eq4_transcription_sha256": PINNED["examples/paper/gierczynski_identification.md"],
        "groups": stats,
        "post_not_above_pre_count": not_above,
        "post_minus_pre_mohm": drift,
        "contrast_flux_rms_wb": flux,
        "squared_error_change_nm2": {
            "improved_rows": negative,
            "worsened_rows": positive,
            "net": combined,
        },
        "independent_aggregate_checks": checks,
        "historical_compiled_eq13_rows": result["compiled_eq13_rows"],
        "historical_compiled_eq7_to_4_rows": result["compiled_eq7_to_4_rows"],
        "historical_independent_numeric_cells": result["independent_numeric_cells"],
        "scientific_acceptance": "not_evaluated",
        "hardware_acceptance": "not_evaluated",
        "scope": "Historical sealed derived row archive, independently recomputed aggregates only.",
    }


def render_gier_panel(projection):
    """A bounded HTML fragment for the verified private workbench row."""
    require(
        projection.get("schema") == SCHEMA
        and projection.get("doi") == DOI
        and projection.get("archive_sha256") == ARCHIVE_SHA
        and projection.get("scientific_acceptance") == "not_evaluated"
        and projection.get("hardware_acceptance") == "not_evaluated",
        "Gier projection identity differs",
    )

    def h(s):
        return escape(str(s), quote=True)

    all_rows = projection["groups"]["0"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding" '
        'data-evidence="gier-eq13-archived-aggregate">',
        "<h4>Gier 电阻补偿 · 已封存推导数据与结果</h4>",
        "<p>本次核对历史封存结果、原文/补件指纹和代码身份，并独立重算 "
        "2084 行推导误差统计；没有重新读取原 PDF、原工作簿或执行算法/电机。",
        " 不代表新的原论文或硬件验证。</p>",
        "<p><b>结构与公式：</b>固定工况测量 → Eq.13 前后电阻 → "
        "Eq.7 稳态磁链 → Eq.4 电磁转矩 → 修正测量转矩误差。</p>",
        "<pre><code>R_before = u_d1 / (-100 A)\nR_after = u_d2 / (-100 A)\n"
        "R_mean = (R_before + R_after) / 2\n"
        "psi_d = (u_q - R*i_q)/omega_e\npsi_q = (R*i_d - u_d)/omega_e\n"
        "T = 1.5 * p * (psi_d*i_q - psi_q*i_d), p=4</code></pre>",
        "<p>历史编译记录：2084 个 Eq.13 行，12504 个 Eq.7/4 评估、"
        "31260 个独立数值单元。行号不是时间；不绘制虚构的动态曲线。</p>",
        "<table><caption>四象限共 2084 行：独立重算转矩误差</caption>"
        '<thead><tr><th scope="col">模式</th><th scope="col">RMS (Nm)</th>'
        '<th scope="col">MAE (Nm)</th><th scope="col">最大绝对值 (Nm)</th></tr></thead><tbody>',
    ]
    for mode, label in zip(MODES, LABELS, strict=True):
        s = all_rows["mode"][mode]
        parts.append(
            f'<tr><th scope="row">{h(label)}</th><td>{s["rms"]:.6f}</td>'
            f"<td>{s['mae']:.6f}</td><td>{s['max_abs']:.6f}</td></tr>"
        )
    c = projection["squared_error_change_nm2"]
    better = all_rows["two_sided_better_abs_rows"]["before_only"]
    worse = all_rows["two_sided_worse_abs_rows"]["before_only"]
    parts += [
        "</tbody></table>",
        f"<p><b>失败与权衡：</b>前后平均比仅前测改善 {better} 行，"
        f"恶化 {worse} 行。平方误差减少 {abs(c['improved_rows']):.3f} Nm²，"
        f"增加 {c['worsened_rows']:.3f} Nm²，净增加 {c['net']:.3f} Nm²。"
        "因此总体 RMS 反而变差但最大绝对误差降低。</p>",
        f"<p>后测电阻不高于前测：{projection['post_not_above_pre_count']} 行，"
        "这不是负电阻；真实校准电流、采样时序及动态电压/电流未知。"
        "全数据回顾均值为前视基线，不能作为在线算法；无直接磁链真值。</p>",
        "<table><caption>各象限的两种基线：RMS (Nm)</caption><thead><tr>"
        '<th scope="col">象限</th><th scope="col">行数</th>'
        '<th scope="col">前后均值</th><th scope="col">仅前测</th>'
        '<th scope="col">改善行数</th></tr></thead><tbody>',
    ]
    for q in range(1, 5):
        g = projection["groups"][str(q)]
        parts.append(
            f'<tr><th scope="row">Q{q}</th><td>{g["rows"]}</td>'
            f"<td>{g['mode']['two_sided']['rms']:.6f}</td>"
            f"<td>{g['mode']['before_only']['rms']:.6f}</td>"
            f"<td>{g['two_sided_better_abs_rows']['before_only']}</td></tr>"
        )
    parts += ["</tbody></table>", "<details><summary>源、模型、结果身份（SHA-256）</summary><dl>"]
    for key, label in (
        ("source_pdf_sha256", "历史原 PDF"),
        ("supplement_sha256", "历史官方补件"),
        ("entrypoint_sha256", "当前重放入口"),
        ("eq13_transcription_sha256", "Eq13转录"),
        ("eq7_eq4_transcription_sha256", "Eq7/4转录"),
        ("archive_sha256", "历史封存 ZIP"),
        ("result_sha256", "结果 JSON"),
        ("derived_csv_sha256", "推导误差 CSV"),
    ):
        parts.append(f"<dt>{h(label)}</dt><dd><code>{h(projection[key])}</code></dd>")
    parts += [
        "</dl></details>",
        "<p>四个原论文验收门槛保持未评价；没有直接物理实验、动态闭环或作者硬件重现。</p>",
        "</div>",
    ]
    return "".join(parts)
