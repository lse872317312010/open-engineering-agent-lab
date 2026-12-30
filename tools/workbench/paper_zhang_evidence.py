"""Selected Zhang source-bound compiler model and receipt-bound native trace."""

import csv
import io
import math
from pathlib import Path

from benchmarks import frontier_zhang_flywheel as z
from oeal.paper_pipeline import generate_algorithm
from oeal.paper_source import ingest_source
from tools.workbench.paper_fcs_evidence import _artifact
from tools.workbench.paper_lc_evidence import SHA, _digest, _file, _h, require

DOI = z.DOI
ENTRY = "benchmarks/frontier_zhang_flywheel.py"
PROTOCOL = (
    [(rpm, g, 1.0, "oracle") for rpm in (6000, 12000) for g in (500, 1000)]
    + [(12000, g, ratio, "oracle") for g in (500, 1000) for ratio in (0.8, 1.2)]
    + [(12000, 500, 1.0, m) for m in ("advance_angle", "no_delay", "q_cold", "literal_d_cold")]
)
CASES = tuple("-".join(map(str, args)) for args in PROTOCOL)
COLS = (
    "case tick time_s ref_d ref_q id iq issued_d issued_q issue_angle "
    "loaded_epoch applied_alpha applied_beta id_next iq_next id_exact iq_exact "
    "eq25_d eq25_q clipped"
).split()


def _json(raw):
    import json

    def unique(pairs):
        obj = {}
        for key, value in pairs:
            require(key not in obj, "duplicate Zhang JSON key")
            obj[key] = value
        return obj

    obj = json.loads(raw, object_pairs_hook=unique)
    require(type(obj) is dict and z.jbytes(obj) == raw, "noncanonical Zhang JSON")
    return obj


def _pins():
    result = {}
    for module, pin in z.NATIVE:
        path = "src/" + module.__name__.replace(".", "/") + ".py"
        require(
            Path(module.__file__).resolve() == z.ROOT / path
            and _digest(_file(z.ROOT, path).read_bytes()) == pin,
            "Zhang native dependency identity differs",
        )
        result[path] = pin
    return result


def _parse_trace(raw, items, selected):
    reader = csv.reader(io.StringIO(raw.decode(), newline=""), strict=True)
    require(next(reader, None) == COLS, "Zhang trace columns differ")
    series = []
    for case, protocol in zip(CASES, PROTOCOL, strict=True):
        rpm, factor, ratio, mode = protocol
        item = items[case]
        require(
            (item["rpm"], item["gain_factor"], item["lhat_ratio"], item["mode"]) == protocol
            and item["ticks"] == z.N,
            "Zhang case protocol differs",
        )
        w = rpm * math.tau / 60
        ff = complex(*item["ff_dq"])
        pending = z.independent_word(ff, -w * z.T)
        current = (0.0, 0.0)
        clips = int(abs(ff) > z.VDC / math.sqrt(3))
        iq_values = [0.0]
        for tick in range(z.N):
            row = next(reader, None)
            require(
                row is not None
                and len(row) == len(COLS)
                and row[0] == case
                and row[1] == str(tick),
                "Zhang trace case or epoch differs",
            )
            values = [float(x) for x in row[2:]]
            require(all(math.isfinite(x) for x in values), "nonfinite Zhang trace sample")
            (
                time,
                rd,
                rq,
                id_,
                iq,
                ud,
                uq,
                angle,
                epoch,
                va,
                vb,
                endd,
                endq,
                exactd,
                exactq,
                ideal_d,
                ideal_q,
                clipped,
            ) = values
            expect_angle = w * (time + z.T) if mode == "advance_angle" else w * time
            require(
                time == tick * z.T
                and complex(rd, rq) == z.request(tick)
                and angle == expect_angle
                and epoch == (tick if mode == "no_delay" else tick - 1)
                and (id_, iq) == current
                and clipped in (0, 1),
                "Zhang model/trace clock or handoff differs",
            )
            # Check voltage word association using existing independent transform,
            # not a plant or controller execution. Independent exact endpoints are
            # separately recorded and never plotted at the prior sample time.
            next_word = z.independent_word(complex(ud, uq), angle)
            applied = next_word if mode == "no_delay" else pending
            require(abs(complex(va, vb) - applied) <= 1e-10, "Zhang recorded applied word differs")
            pending, current = next_word, (endd, endq)
            clips += int(clipped)
            iq_values.append(endq)
            if case == selected:
                series.append((time, iq, rq, endq, exactq, ideal_q))
        require(
            clips == item["clip_count"]
            and min(iq_values) == item["min_iq_a"]
            and max(iq_values) == item["max_iq_a"],
            "Zhang recorded case summary differs",
        )
    require(next(reader, None) is None, "extra Zhang native trace rows")
    return series


def load_zhang_projection(root, receipt_sha, case, catalog_row):
    """Verify existing outputs against trusted receipt and reviewed transcription."""
    require(
        isinstance(receipt_sha, str) and SHA.fullmatch(receipt_sha),
        "previously trusted Zhang receipt SHA-256 required",
    )
    require(case in CASES, "unknown Zhang case")
    root = Path(root).absolute()
    require(root.is_dir() and root.resolve() == root, "linked or invalid Zhang evidence root")
    entry = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["input_policy"] == "operator_local"
        and entry is not None
        and entry["path"] == ENTRY,
        "catalog does not bind Zhang reviewed entrypoint",
    )
    entry_sha = _digest(_file(z.ROOT, ENTRY).read_bytes())
    require(entry["sha256"] == entry_sha, "Zhang reviewed entrypoint bytes differ")
    raw = _file(root, "receipt.json").read_bytes()
    require(_digest(raw) == receipt_sha, "Zhang receipt identity differs")
    receipt = _json(raw)
    require(
        set(receipt) == {"schema", "benchmark_sha256", "artifacts"}
        and receipt["schema"] == "oeal.zhang.flywheel.receipt/1"
        and receipt["benchmark_sha256"] == entry_sha,
        "Zhang benchmark binding differs",
    )
    expected = {key + ".generated.json" for key in CASES} | {"trace.csv", "result.json"}
    require(set(receipt["artifacts"]) == expected, "Zhang receipt inventory differs")
    files = {key: _artifact(root, key, receipt["artifacts"][key]) for key in expected}
    result = _json(files["result.json"])
    require(
        result["schema"] == "oeal.zhang.flywheel/1"
        and result["doi"] == DOI
        and result["source"] == z.URL
        and result["source_pdf_sha256"] == z.PDF_SHA
        and result["source_pdf_verified"] is True
        and result["source_kind"] == "transcription"
        and result["transcription_sha256"] == z.TRANS_SHA
        and result["native_pins"] == _pins()
        and result["compiled_eq10_verified"] is True
        and result["native_periods"] == len(CASES) * z.N
        and all(
            result[k] is False
            for k in (
                "scientific_acceptance",
                "author_eso_verified",
                "original_author_experiment_reproduced",
                "independent_hardware_verified",
            )
        ),
        "Zhang source/run/scope identity differs",
    )
    src = ingest_source(z.TRANS, citation=DOI, source_kind="transcription")
    require(src["source_sha256"] == z.TRANS_SHA, "Zhang transcription identity differs")
    selected = None
    for key, (rpm, factor, ratio, _) in zip(CASES, PROTOCOL, strict=True):
        generated = _json(files[key + ".generated.json"])
        spec = z.make_spec(src, rpm * math.tau / 60, factor, z.L * ratio)
        require(generated == generate_algorithm(spec, src), "Zhang compiled model differs")
        if key == case:
            selected = generated["description"]
    items = {}
    for item in result["cases"]:
        require(item["case"] not in items, "duplicate Zhang case summary")
        items[item["case"]] = item
    require(tuple(items) == CASES, "Zhang case inventory differs")
    series = _parse_trace(files["trace.csv"], items, case)
    require(
        len(series) == z.N and selected is not None and selected["period_s"] == z.T,
        "Zhang selected model/trace clock differs",
    )
    figures = result["source_figures"]
    require(
        [f["figure"] for f in figures] == list(z.FIGURES)
        and all(f["sha256"] == z.FIGURES[f["figure"]][0] for f in figures),
        "Zhang recorded figure identities differ",
    )
    for f in figures:
        key = f"{f['rpm']}-{f['gain_factor']}-1.0-oracle"
        lo, hi = f["visible_q_negative_max_ink_a"]
        peak = -items[key]["min_iq_a"]
        require(f["native_q_negative_max_a"] == peak
                and f["native_q_negative_max_within_ink_bounds"] is (lo <= peak <= hi),
                "Zhang recorded figure comparison differs")
    passed = result["nominal_eq25_unclipped_cases_verified"]
    failed = items["12000-1000-1.0-oracle"]
    require(
        passed == 3
        and result["nominal_eq25_high_speed_high_gain_failed"] is True
        and failed["clip_count"] > 0
        and failed["nominal_eq25_diff_a"] > 0.1,
        "Zhang high-gain negative witness differs",
    )
    return dict(
        case=case,
        series=series,
        count=len(series),
        desc=selected,
        item=items[case],
        receipt_sha=receipt_sha,
        source_sha=z.PDF_SHA,
        trans_sha=z.TRANS_SHA,
        model_sha=receipt["artifacts"][case + ".generated.json"]["sha256"],
        trace_sha=receipt["artifacts"]["trace.csv"]["sha256"],
        passed=passed,
        failed=failed,
        figures=figures,
        period=z.T,
    )


def render_local_zhang(p):
    series = p["series"]
    lo, hi = min(min(r[1:]) for r in series), max(max(r[1:]) for r in series)
    span, duration = hi - lo or 1.0, series[-1][0] + p["period"]

    def points(k, endpoint=False):
        offset = p["period"] if endpoint else 0
        return " ".join(
            f"{20 + 560 * (r[0] + offset) / duration:.3f},{130 - 110 * (r[k] - lo) / span:.3f}"
            for r in series
        )

    desc, item = p["desc"], p["item"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Zhang 飞轮 Eq.10 离散电流环</h4>",
        "<p>核对现有运行凭证、原生时钟轨迹和来源转写生成模型。未重新执行仿真，"
        "原论文 PDF 与图像本次仅核对其记录身份，不读取原件。"
        "定速平均植物及精确反电动势消除是条件模型，不是作者 ESO 或原始实验。历史门槛不变。</p><dl>",
        f"<dt>工况</dt><dd>{_h(p['case'])} · {p['count']} ticks · {_h(p['period'])} s</dd>",
    ]
    for label, key in (
        ("运行凭证", "receipt_sha"),
        ("已记录原论文 PDF", "source_sha"),
        ("已核对来源转写", "trans_sha"),
        ("生成控制器", "model_sha"),
        ("原生轨迹", "trace_sha"),
    ):
        parts.append(f"<dt>{label}摘要</dt><dd><code>{_h(p[key])}</code></dd>")
    parts.extend(
        [
            "</dl><h4>结构 · 已核对生成控制器的方程依赖与状态</h4>",
            f"<p>{_h(desc['id'])} · {_h(desc['state_update'])}</p>",
            "<p>下列依赖来自生成模型；不是完整原生植物、ESO 或执行连线图。"
            "轨迹 issued_d/q 含条件前馈，并非直接记录裸控制器输出。</p><details>",
            "<summary>实际方程、输入输出、参数和状态</summary><ul>",
        ]
    )
    for eq in desc["equations"]:
        parts.append(
            f"<li><code>{_h(eq['name'])} = {_h(eq['expr'])}</code> ({_h(eq['unit'])})；"
            f"依赖 {_h(', '.join(eq['dependencies']))}</li>"
        )
    parts.append("</ul><dl>")
    for label, values in (("输入", desc["inputs"]), ("输出", desc["outputs"])):
        for name, value in values.items():
            parts.append(f"<dt>{label} {_h(name)}</dt><dd>{_h(value)}</dd>")
    for name, value in desc["parameters"].items():
        parts.append(f"<dt>{_h(name)}</dt><dd>{_h(value['value'])} {_h(value['unit'])}</dd>")
    for name, value in desc["states"].items():
        parts.append(
            f"<dt>状态 {_h(name)}</dt><dd>{_h(value['initial'])} {_h(value['unit'])}"
            f" → {_h(desc['updates'][name])}</dd>"
        )
    parts.extend(
        [
            "</dl></details><h4>实验 · 已记录 q 电流与参考</h4>",
            '<svg viewBox="0 0 600 150" width="100%" role="img" '
            'aria-label="recorded Zhang q samples">',
            '<rect x="20" y="20" width="560" height="110" fill="none" stroke="#c7d8d7"/>',
            f'<polyline points="{points(2)}" fill="none" stroke="#a65b18" '
            'stroke-width="2" stroke-dasharray="4 3"/>',
            f'<polyline points="{points(1)}" fill="none" stroke="#175f59" stroke-width="2"/>',
            f'<polyline points="{points(4, True)}" fill="none" stroke="#6a4c93" '
            'stroke-dasharray="2 3"/>',
            "</svg>",
            "<p>绿线采样 q 电流，橙线参考，紫线独立解析闭环在区间终点（比采样时刻晚一周期）。"
            f"纵向 {_h(lo)}–{_h(hi)} A。</p>",
            f"<p>所选工况限幅 {item['clip_count']}；"
            f"Eq.25 最大差 {_h(item['nominal_eq25_diff_a'])} A。"
            f"独立原生闭环差 {_h(item['native_independent_loop_diff_a'])} A。</p>",
            f"<p>3 个名义未限幅工况满足 Eq.25；高速高增益反例限幅 {p['failed']['clip_count']} 次，"
            f"Eq.25 差 {_h(p['failed']['nominal_eq25_diff_a'])} A。</p>",
            "<p>原论文图色墨包络只供范围诊断，不是原始样本；低增益两图未匹配。"
            "错时钟、冷启动及失配负结果仍保留在原归档。</p></div>",
        ]
    )
    return "".join(parts)
