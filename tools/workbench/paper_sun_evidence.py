"""Read-only projection of Sun's immutable prior native conditional archive.

The exact source PDF and compiled candidate files are not loaded here.
Their recorded identities are bound by the existing reviewed archive seal.
"""

import io
import math
from pathlib import Path
from zipfile import ZipFile

from benchmarks import ab8_sun_native_conditional as sun
from tools.workbench.paper_lc_evidence import _csv, _digest, _file, _h, require

DOI = "10.1109/tie.2025.3552258"
ENTRY = "benchmarks/ab8_sun_source_math.py"
CASES = tuple(
    f"{rpm}-{branch}"
    for rpm in (400, 800, 1000)
    for branch in ("ab_positive", "dq_positive", "ab_negative", "dq_negative", "pi_lead")
)
COLS = (
    "k theta theta1 theta2 speed id iq qref active_alpha active_beta active_a active_b "
    "active_c observer_voltage_1 observer_voltage_2 staged_raw_alpha staged_raw_beta "
    "staged_alpha staged_beta staged_a staged_b staged_c clipped z1 z2 f1 f2 u_frame1 "
    "u_frame2 next_id next_iq next_speed next_theta oracle_wd oracle_wq oracle_defined "
    "oracle_q_numerator_gain"
).split()


def _json(raw):
    import json

    def strict(items):
        result = {}
        for k, v in items:
            require(k not in result, "duplicate Sun archive JSON key")
            result[k] = v
        return result

    return json.loads(raw, object_pairs_hook=strict)


def _archive(path):
    path = Path(path).absolute()
    require(
        path.is_file() and path.resolve() == path and path.stat().st_size <= 2**20,
        "linked, missing or oversized Sun archive",
    )
    raw = path.read_bytes()
    require(_digest(raw) == sun.PRIOR_ARCHIVE_SHA, "Sun historical archive digest differs")
    expected = {"README.md", "replay.py", "replay-initial.py", "initial-failure.json", "SHA256SUMS"}
    expected |= {"final/" + name for name in sun.SEALED_OUTPUTS}
    with ZipFile(io.BytesIO(raw)) as z:
        require(
            len(z.namelist()) == len(expected) and set(z.namelist()) == expected,
            "Sun historical archive inventory differs",
        )
        files = {name: z.read(name) for name in expected}
    for name, sha in sun.SEALED_OUTPUTS.items():
        require(_digest(files["final/" + name]) == sha, "Sun sealed output digest differs")
    require(
        _digest(files["initial-failure.json"]) == sun.INITIAL_FAILURE_SHA,
        "Sun initial failure receipt differs",
    )
    # Historical exact source archive carries a manifest that includes the
    # archived producer bytes. It is never executed or extracted by this tool.
    manifest = {}
    for line in files["SHA256SUMS"].decode().splitlines():
        sha, name = line.split("  ", maxsplit=1)
        require(name not in manifest, "duplicate Sun archive manifest identity")
        manifest[name] = sha
    require(
        set(manifest) == expected - {"SHA256SUMS"}
        and all(_digest(files[k]) == v for k, v in manifest.items()),
        "Sun archive manifest byte identity differs",
    )
    return files


def _check_case(raw, item, period, guard, expected_n, step, delta):
    count = item["periods"]
    require(type(count) is int and 1 <= count <= expected_n, "Sun case period count differs")
    cols, rows = _csv(raw, count)
    require(cols == COLS, "Sun trace columns differ")
    ci = {k: i for i, k in enumerate(cols)}

    def val(row, k):
        return row[ci[k]]

    errors = []
    for tick, row in enumerate(rows):
        require(
            val(row, "k") == tick
            and val(row, "clipped") in (0, 1)
            and val(row, "oracle_defined") in (0, 1),
            "Sun trace epoch/flag differs",
        )
        require(
            val(row, "qref") == val(rows[0], "qref") + (delta if tick >= step else 0),
            "Sun reference epoch differs",
        )
        if tick:
            previous = rows[tick - 1]
            for before, after in (
                ("next_id", "id"),
                ("next_iq", "iq"),
                ("next_speed", "speed"),
                ("next_theta", "theta"),
                ("staged_alpha", "active_alpha"),
                ("staged_beta", "active_beta"),
            ):
                require(val(previous, before) == val(row, after), "Sun native handoff differs")
        errors.append(math.hypot(val(row, "id"), val(row, "iq") - val(row, "qref")))
    endpoints = [math.hypot(val(row, "next_id"), val(row, "next_iq")) for row in rows]
    require(max(endpoints[:-1], default=0) <= guard, "Sun trace continues beyond guard")
    if item["stop"] is None:
        require(count == expected_n and endpoints[-1] <= guard, "Sun completed case differs")
    else:
        require(endpoints[-1] > guard, "Sun guard-stopped case differs")
    post = errors[step:]
    tail = errors[expected_n - 20 :]

    def rms(values):
        return math.sqrt(sum(v * v for v in values) / len(values)) if values else None

    require(
        rms(post) == item["poststep_RMS_A"]
        and (rms(tail) if len(tail) == 20 else None) == item["terminal20_RMS_A"]
        and max(endpoints) == item["peak_current_sample_A"]
        and sum(val(row, "clipped") for row in rows) == item["clips"],
        "Sun case recorded summary differs",
    )
    return [
        (tick * period, val(row, "iq"), val(row, "qref"), val(row, "next_iq"))
        for tick, row in enumerate(rows)
    ]


def load_sun_projection(archive, case, catalog_row):
    """Verify exact historical archive, do not verify a new run or source PDF."""
    require(case in CASES, "unknown Sun native case")
    entry = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["intake_cohort"] == "fixed24"
        and catalog_row["input_policy"] == "operator_local"
        and entry is not None
        and entry["path"] == ENTRY,
        "catalog does not bind Sun canonical source math entrypoint",
    )
    require(
        entry["sha256"] == sun.PRIMARY_SHA == _digest(_file(sun.REPO, ENTRY).read_bytes()),
        "Sun source math entrypoint bytes differ",
    )
    # Current native dependency identity matches the historical record. This
    # does not attest the process executing the archived producer.
    for name, sha in sun.PINS.items():
        require(_digest(_file(sun.REPO, name).read_bytes()) == sha, "Sun native code pin differs")
    files = _archive(archive)
    summary = _json(files["final/summary.json"])
    require(
        summary["source_sha256"] == sun.PDF
        and summary["native_head"] == sun.HEAD
        and summary["source_code_pins"] == sun.PINS
        and summary["candidate_pins"] == sun.CANDIDATE_PINS
        and summary["scientific_acceptance"] == "not_evaluated"
        and summary["hardware_acceptance"] == "not_evaluated"
        and summary["period_s"] == sun.H
        and summary["integration_substep_s"] == sun.DT
        and summary["sample_current_guard_A"] == sun.MAXI
        and summary["step_tick"] == sun.STEP
        and summary["iq_step_A"] == sun.DELTA
        and summary["periods_expected"] == sun.N,
        "Sun source/run identity differs",
    )
    initial = _json(files["initial-failure.json"])
    require(
        initial["all_initial_csv_byte_equal_to_final"] is True
        and initial["initial_trace_hashes"]
        == {f: sha for f, sha in sun.SEALED_OUTPUTS.items() if f.endswith(".csv")},
        "Sun initial failed-run trace preservation differs",
    )
    indexed = {}
    for item in summary["results"]:
        key = f"{item['rpm']}-{item['branch']}"
        require(key not in indexed, "duplicate Sun case summary")
        indexed[key] = item
    require(tuple(indexed) == CASES, "Sun case identity inventory differs")
    selected = None
    for key, item in indexed.items():
        series = _check_case(
            files["final/" + key + ".csv"], item, sun.H, sun.MAXI, sun.N, sun.STEP, sun.DELTA
        )
        if key == case:
            selected = series
    total = sum(item["periods"] for item in indexed.values())
    complete = sum(item["stop"] is None for item in indexed.values())
    require(
        total == summary["total_native_periods"] == 983 and complete == 6 and selected is not None,
        "Sun aggregate historical coverage differs",
    )
    return dict(
        case=case,
        series=selected,
        count=len(selected),
        period=sun.H,
        source_sha=sun.PDF,
        archive_sha=sun.PRIOR_ARCHIVE_SHA,
        producer_sha=_digest(files["replay.py"]),
        failure_sha=sun.INITIAL_FAILURE_SHA,
        trace_sha=sun.SEALED_OUTPUTS[case + ".csv"],
        summary_sha=sun.SEALED_OUTPUTS["summary.json"],
        model_pins=sun.CANDIDATE_PINS,
        parameters=summary["source_params"],
        complete=complete,
        stopped=len(indexed) - complete,
        total=total,
        item=indexed[case],
    )


def render_local_sun(p):
    series = p["series"]
    lo, hi = min(min(r[1:3]) for r in series), max(max(r[1:3]) for r in series)
    span, duration = hi - lo or 1.0, series[-1][0] or 1.0

    def points(k):
        return " ".join(
            f"{20 + 560 * r[0] / duration:.3f},{130 - 110 * (r[k] - lo) / span:.3f}" for r in series
        )

    item = p["item"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Sun 条件性原生电流环归档</h4>",
        "<p>核对不可变历史归档及原始运行记录，未重新执行仿真。原论文 PDF、生成候选文件"
        "仅记录其摘要，本次未读取原件；无已验证模型拓扑。无 VSI 非线性补偿组合，"
        "无完整作者实验或硬件结论。历史四门槛不变。原审查 Fig7/8 近似平移曲线、重叠图层、"
        "表格与正文冲突及电流统计定义仍未澄清，不能据此认定作者错误。</p><dl>",
        f"<dt>工况</dt><dd>{_h(p['case'])} · {p['count']} ticks · {_h(p['period'])} s</dd>",
        f"<dt>工况状态</dt><dd>{_h(item['stop'] or 'complete')}</dd>",
    ]
    for label, key in (
        ("历史归档", "archive_sha"),
        ("记录原论文 PDF", "source_sha"),
        ("归档生产代码", "producer_sha"),
        ("初次失败凭证", "failure_sha"),
        ("所选轨迹", "trace_sha"),
        ("总结", "summary_sha"),
    ):
        parts.append(f"<dt>{label}摘要</dt><dd><code>{_h(p[key])}</code></dd>")
    parts.append("</dl><h4>记录参数</h4><dl>")
    units = dict(R="Ω", L="H", psi="Wb", pole_pairs="1", J="kg·m²", Vdc="V")
    for key, value in p["parameters"].items():
        parts.append(f"<dt>{_h(key)}</dt><dd>{_h(value)} {_h(units[key])}</dd>")
    parts.extend(
        [
            "</dl><details><summary>已记录候选方程模型的摘要，不加载原件</summary><dl>",
        ]
    )
    # Names are source-bound public model identities, not operator filesystem paths.
    for key, value in p["model_pins"].items():
        if key.endswith(".json"):
            parts.append(f"<dt>{_h(Path(key).stem)}</dt><dd><code>{_h(value)}</code></dd>")
    parts.extend(
        [
            "</dl></details><h4>实验 · 同一采样时刻 q 电流与参考</h4>",
            '<svg viewBox="0 0 600 150" width="100%" role="img" '
            'aria-label="recorded Sun q samples">',
            '<rect x="20" y="20" width="560" height="110" fill="none" stroke="#c7d8d7"/>',
            f'<polyline points="{points(2)}" fill="none" stroke="#a65b18" '
            'stroke-width="2" stroke-dasharray="4 3"/>',
            f'<polyline points="{points(1)}" fill="none" stroke="#175f59" stroke-width="2"/>',
            "</svg>",
            f"<p>绿线 q 电流，橙色参考。采样范围 0–{_h(series[-1][0])} s；"
            f"纵向 {_h(lo)}–{_h(hi)} A；末行区间端点 q 电流 {_h(series[-1][3])} A。</p>",
            f"<p>采样起点 dq 联合 RMS：阶跃后 {_h(item['poststep_RMS_A'])} A，"
            f"末20采样 {_h(item['terminal20_RMS_A'])} A；缺失保持 None，不改成 q 轴 RMS。</p>",
            f"<p>归档总计 {p['total']} 周期，{p['complete']} 完成、"
            f"{p['stopped']} 安全包络越界停止。"
            "15 A 是实验假设的采样保护，不是论文原始限制。首次 JSON 序列化失败、"
            "全部原始轨迹保留，复核了失败凭证。</p></div>",
        ]
    )
    return "".join(parts)
