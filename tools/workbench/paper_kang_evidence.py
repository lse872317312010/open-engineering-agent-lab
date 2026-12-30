"""Operator-local Kang SVS stateless compiler and static trace projection."""

import csv
import io
import json
import math
from pathlib import Path

import numpy as np

from benchmarks import frontier_kang_svs as k
from oeal.paper_source import ingest_source
from tools.workbench.paper_fcs_evidence import _artifact
from tools.workbench.paper_lc_evidence import SHA, _digest, _file, _h, require

DOI = k.DOI
ENTRY = "benchmarks/frontier_kang_svs.py"
CASES = tuple(f"{m.name}-{w}" for m in k.MODELS for w in m.speeds)
COLUMNS = (
    "model w torque speed_only id_raw iq_raw id_issued iq_issued mu kv projected "
    "id_opt iq_opt error_a penalty_pct"
).split()
METRICS = (
    "Tmax (Nm)",
    "max error (A)",
    "mean error (A)",
    "RMS (A)",
    "max penalty (%)",
    "mean penalty (%)",
)
SCRIPT_SHA = {
    "make_svs_figures_1_4_revised.m": (
        "985e3dff907b4397611e99cec3ffcd6566a1dfde7a04e6458d6efdd1a38ef29e"
    ),
    "make_svs_figures_5_7.m": "1513a28d296a33dcbc6c6e34e23bbd682e4a44bc4af177cfc0f1e0158daf58e4",
}


def _json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate Kang JSON key")
            result[key] = value
        return result

    result = json.loads(raw, object_pairs_hook=unique)
    require(type(result) is dict and k.jbytes(result) == raw, "noncanonical Kang JSON")
    return result


def _close(a, b):
    return math.isclose(a, b, rel_tol=1e-11, abs_tol=1e-10)


def _stats(errors, penalties):
    return [
        max(errors),
        float(np.mean(errors)),
        float(np.sqrt(np.mean(np.square(errors)))),
        max(penalties),
        float(np.mean(penalties)),
    ]


def _trace(raw, records, selected):
    reader = csv.reader(io.StringIO(raw.decode(), newline=""), strict=True)
    require(
        next(reader, None) == COLUMNS,
        "Kang static trace columns differ; no tick/time fields are supported",
    )
    points = []
    projected_count = 0
    for m in k.MODELS:
        for w in m.speeds:
            key = f"{m.name}-{w}"
            item = records[key]
            tm = item["actual"][0]
            require(math.isfinite(tm) and tm > 0, "invalid Kang recorded torque envelope")
            errors, penalties = {False: [], True: []}, {False: [], True: []}
            for t in np.linspace(0.02 * tm, 0.98 * tm, 61):
                for only in (False, True):
                    row = next(reader, None)
                    require(
                        row is not None
                        and len(row) == len(COLUMNS)
                        and row[:2] == [m.name, str(w)]
                        and row[3] == str(only),
                        "Kang case/method order differs",
                    )
                    floats = [float(row[i]) for i in (2, 4, 5, 6, 7, 8, 9, 11, 12, 13, 14)]
                    require(all(math.isfinite(x) for x in floats), "nonfinite Kang static sample")
                    torque, dr, qr, di, qi, mu, kv, do, qo, error, penalty = floats
                    require(
                        torque == float(t)
                        and 0 <= mu <= 1
                        and 0 <= kv <= 1
                        and (not only or kv == 0)
                        and row[10] in ("True", "False"),
                        "Kang static torque grid or pressure differs",
                    )
                    projected = row[10] == "True"
                    require(
                        all(
                            _close(k.KT * k.sal(m, d) * q, torque)
                            for d, q in ((dr, qr), (di, qi), (do, qo))
                        ),
                        "Kang torque consistency differs",
                    )
                    # These are algebraic checks on recorded static samples, not
                    # reconstruction of a trajectory or a projection optimizer.
                    raw_ok = k.feasible(m, dr, qr, w, m.vm)
                    require(
                        k.feasible(m, di, qi, w, m.vm)
                        and k.feasible(m, do, qo, w, m.vm)
                        and projected is (not raw_ok)
                        and (projected or (dr, qr) == (di, qi)),
                        "Kang current/voltage projection identity differs",
                    )
                    require(
                        _close(math.hypot(di - do, qi - qo), error)
                        and _close(
                            100 * (k.loss(m, di, qi, w) / k.loss(m, do, qo, w) - 1), penalty
                        ),
                        "Kang reference error/penalty differs",
                    )
                    errors[only].append(error)
                    penalties[only].append(penalty)
                    if projected and not only:
                        projected_count += 1
                    if key == selected:
                        points.append(
                            dict(
                                torque=torque,
                                speed_only=only,
                                raw_d=dr,
                                issued_d=di,
                                raw_q=qr,
                                issued_q=qi,
                                projected=projected,
                                raw_voltage=math.hypot(*k.voltage(m, dr, qr, w)),
                                issued_voltage=math.hypot(*k.voltage(m, di, qi, w)),
                                raw_current=math.hypot(dr, qr),
                                issued_current=math.hypot(di, qi),
                            )
                        )
            stats = _stats(errors[False], penalties[False])
            base = _stats(errors[True], penalties[True])
            require(
                all(_close(x, y) for x, y in zip(stats, item["actual"][1:], strict=True))
                and _close(base[2], item["speed_only_rms"])
                and _close(base[4], item["speed_only_mean_penalty"]),
                "Kang selected table/trace outcome differs",
            )
    require(next(reader, None) is None and len(points) == 122, "extra or missing Kang static rows")
    return points, projected_count


def load_kang_projection(root, receipt_sha, case, catalog_row):
    """Verify existing files and actual compiler identities without solver execution."""
    require(
        isinstance(receipt_sha, str) and SHA.fullmatch(receipt_sha),
        "previously trusted Kang receipt SHA-256 required",
    )
    require(case in CASES, "unknown Kang static case")
    root = Path(root).absolute()
    require(root.is_dir() and root.resolve() == root, "linked or invalid Kang evidence root")
    entry = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and catalog_row["intake_cohort"] == "frontier_dec30"
        and catalog_row["input_policy"] == "operator_local"
        and entry is not None
        and entry["path"] == ENTRY,
        "catalog does not bind reviewed Kang entrypoint",
    )
    code_sha = _digest(_file(k.ROOT, ENTRY).read_bytes())
    require(entry["sha256"] == code_sha, "Kang entrypoint hash differs")
    raw = _file(root, "receipt.json").read_bytes()
    require(_digest(raw) == receipt_sha, "Kang receipt identity differs")
    receipt = _json(raw)
    require(
        set(receipt) == {"schema", "benchmark_sha256", "artifacts"}
        and receipt["schema"] == "oeal.kang.svs.receipt/1"
        and receipt["benchmark_sha256"] == code_sha,
        "Kang benchmark binding differs",
    )
    expected = {
        "result.json",
        "trace.csv",
        "A.generated.json",
        "B.generated.json",
        "C.generated.json",
    }
    require(set(receipt["artifacts"]) == expected, "Kang receipt inventory differs")
    files = {name: _artifact(root, name, receipt["artifacts"][name]) for name in expected}
    result = _json(files["result.json"])
    require(
        result["schema"] == "oeal.kang.svs/1"
        and result["doi"] == DOI
        and result["source_pdf_sha256"] == k.PDF
        and result["author_zip_sha256"] == k.ZIP
        and result["scripts_sha256"] == SCRIPT_SHA
        and result["transcription_sha256"] == k.TRANS_SHA
        and result["native_pins"] == k.PINS
        and result["table_cells"] == 54
        and result["compiled_samples"] == 1098
        and result["stateless_compiler_calls"] == 2196
        and result["native_model_a_equilibrium_points"] == 366
        and all(
            result[name] is False
            for name in ("author_dynamics_reproduced", "hardware_verified", "scientific_acceptance")
        ),
        "Kang source/run/scope identity differs",
    )
    for name, digest in k.PINS.items():
        require(_digest(_file(k.ROOT, name).read_bytes()) == digest, "Kang native code pin differs")
    src = ingest_source(k.TRANS, citation=DOI, source_kind="transcription")
    require(src["source_sha256"] == k.TRANS_SHA, "Kang transcription differs")
    descriptions = {}
    for m in k.MODELS:
        generated = _json(files[m.name + ".generated.json"])
        # Recompile real stateless model, never call compiled.step or run/render.
        expected_model, _ = k.create_model(m, src)
        require(generated == expected_model, "Kang generated model differs")
        descriptions[m.name] = generated["description"]
    records = {}
    for item in result["static_cases"]:
        key = f"{item['model']}-{item['w']}"
        require(key not in records, "duplicate Kang static case")
        records[key] = item
    require(tuple(records) == CASES, "Kang static case inventory differs")
    for item, published in zip(records.values(), k.TABLE, strict=True):
        require(
            item["published"] == list(published)
            and len(item["actual"]) == 6
            and len(item["differences"]) == 6
            and all(
                _close(a - b, d)
                for a, b, d in zip(item["actual"], published, item["differences"], strict=True)
            ),
            "Kang source table identity differs",
        )
    points, count = _trace(files["trace.csv"], records, case)
    require(
        count == result["raw_infeasible_projected"]
        and sum(abs(x) < 5.00001e-5 for item in records.values() for x in item["differences"])
        == result["table_rounding_matches"],
        "Kang aggregate witness differs",
    )
    m = next(m for m in k.MODELS if case.startswith(m.name + "-"))
    desc = descriptions[m.name]
    require(
        desc["period_s"] == k.TS and not desc["states"] and not desc["updates"],
        "Kang stateless compiler identity differs",
    )
    derate = result["derating_static"]
    model_a = k.MODELS[0]
    dd, qq, was_projected = derate["issued"]
    require(
        derate["requested_nm"] == 4.5
        and _close(derate["issued_nm"], 0.995 * derate["author_grid_tmax_nm"])
        and _close(k.KT * k.sal(model_a, dd) * qq, derate["issued_nm"])
        and was_projected is True
        and k.feasible(model_a, dd, qq, 500, model_a.vm),
        "Kang static derating witness differs",
    )
    negative = result["lq_underestimated_static"]
    require(
        {(r["w"], r["torque"]) for r in negative}
        == {(w, t) for w in (375, 500) for t in (1.5, 4.0, 4.5)}
        and len(negative) == 6,
        "Kang mismatch witness inventory differs",
    )
    for row in negative:
        if row.get("status") == "estimated_projection_empty":
            require((row["w"], row["torque"]) == (500, 4.5), "Kang blocked witness differs")
        else:
            require(
                row["voltage_violation"] is (row["true_voltage"] > model_a.vm),
                "Kang recorded mismatch voltage flag differs",
            )
    require(
        sum(r.get("voltage_violation", False) for r in negative) == 2,
        "Kang mismatch negative count differs",
    )
    return dict(
        case=case,
        desc=desc,
        points=points,
        item=records[case],
        vm=m.vm,
        im=m.im,
        model_sha=receipt["artifacts"][m.name + ".generated.json"]["sha256"],
        trace_sha=receipt["artifacts"]["trace.csv"]["sha256"],
        receipt_sha=receipt_sha,
        source_sha=k.PDF,
        zip_sha=k.ZIP,
        trans_sha=k.TRANS_SHA,
        table_rounded=result["table_rounding_matches"],
        table_cells=result["table_cells"],
        projected=count,
        derate=result["derating_static"],
        negative=result["lq_underestimated_static"],
    )


def render_local_kang(p):
    """Derived static voltage and d-axis curves; no physical time or inferred wiring."""
    points = [r for r in p["points"] if not r["speed_only"]]
    base = [r for r in p["points"] if r["speed_only"]]
    lo, hi = points[0]["torque"], points[-1]["torque"]
    max_v = max(
        p["vm"],
        *(r["raw_voltage"] for r in p["points"]),
        *(r["issued_voltage"] for r in p["points"]),
    )
    max_d = max(abs(r[key]) for r in p["points"] for key in ("raw_d", "issued_d")) or 1.0

    def curve(rows, key, top, bottom, span):
        return " ".join(
            f"{20 + 560 * (r['torque'] - lo) / (hi - lo):.3f},"
            f"{bottom - (bottom - top) * abs(r[key]) / span:.3f}"
            for r in rows
        )

    desc = p["desc"]
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · Kang SVS 静态电流参考</h4>",
        "<p>9 个模型/速度工况的原生静态资产，仅显示所选 61 个转矩点及两种策略。"
        "未执行仿真；编译步长只是静态索引来源，不表示物理采样时钟或控制器带宽。"
        "原文是仿真，作者动态噪声及 CSV 未提供；无硬件或科学准入。</p><dl>",
        f"<dt>工况</dt><dd>{_h(p['case'])} · 122 静态候选</dd>",
        f"<dt>物理限制</dt><dd>{_h(p['vm'])} V · {_h(p['im'])} A</dd>",
    ]
    for label, key in (
        ("凭证", "receipt_sha"),
        ("记录 PDF", "source_sha"),
        ("记录补充 ZIP", "zip_sha"),
        ("来源转写", "trans_sha"),
        ("生成模型", "model_sha"),
        ("静态轨迹", "trace_sha"),
    ):
        parts.append(f"<dt>{label}摘要</dt><dd><code>{_h(p[key])}</code></dd>")
    parts.extend(
        [
            "</dl><h4>结构 · 已核对无状态算术生成模型</h4>",
            f"<p>{_h(desc['id'])} · {_h(desc['state_update'])}。"
            "锚点选择、压力裁剪与可行域投影是编译核心外部逻辑，不推断电机动态连线。</p>",
            "<details><summary>编译方程、依赖及参数</summary><ul>",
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
    ylimit = 130 - 110 * p["vm"] / max_v
    parts.extend(
        [
            "</dl></details><h4>实验 · 静态转矩扫描：电压约束与投影</h4>",
            '<svg viewBox="0 0 600 150" width="100%" role="img" '
            'aria-label="static voltage constraint">',
            f'<line x1="20" y1="{ylimit:.3f}" x2="580" y2="{ylimit:.3f}" stroke="#b91c1c"/>',
            f'<polyline points="{curve(points, "raw_voltage", 20, 130, max_v)}" fill="none" '
            'stroke="#a65b18" stroke-dasharray="4 3"/>',
            f'<polyline points="{curve(points, "issued_voltage", 20, 130, max_v)}" fill="none" '
            'stroke="#175f59" stroke-width="2"/>',
            f'<polyline points="{curve(base, "issued_voltage", 20, 130, max_v)}" fill="none" '
            'stroke="#6a4c93" stroke-dasharray="2 3"/>',
            "</svg>",
            f"<p>横轴转矩 {_h(lo)}–{_h(hi)} N·m；纵轴 0–{_h(max_v)} V。"
            "橙虚线 SVS 原始候选，绿线 SVS 投影后，紫线 speed-only 投影后，红线电压限制。"
            "连接线仅作静态可视化。</p>",
            "<h4>静态转矩扫描：负 d 轴电流</h4>",
            '<svg viewBox="0 0 600 150" width="100%" role="img" '
            'aria-label="static d axis projection">',
            f'<polyline points="{curve(points, "raw_d", 20, 130, max_d)}" fill="none" '
            'stroke="#a65b18" stroke-dasharray="4 3"/>',
            f'<polyline points="{curve(points, "issued_d", 20, 130, max_d)}" fill="none" '
            'stroke="#175f59" stroke-width="2"/>',
            "</svg>",
            f"<p>纵轴负 d 电流幅值 0–{_h(max_d)} A。"
            f"所选 SVS 投影 {sum(r['projected'] for r in points)} 次；"
            f"最大已发行电流 {_h(max(r['issued_current'] for r in points))} A。</p>",
            "<h4>原文 Table 3–4 · 所选工况静态数值比较</h4><dl>",
        ]
    )
    for label, actual, published, diff in zip(
        METRICS, p["item"]["actual"], p["item"]["published"], p["item"]["differences"], strict=True
    ):
        parts.append(
            f"<dt>{_h(label)}</dt><dd>计算 {_h(actual)}；原文 {_h(published)}；差 {_h(diff)}</dd>"
        )
    parts.extend(
        [
            "</dl>",
            f"<p>总计 {p['table_rounded']}/{p['table_cells']} 个原文数值达到印刷精度，"
            f"{p['projected']} 个原始 SVS 候选因约束投影；不是全量复现通过率。</p>",
            f"<p>500 rad/s 请求 {_h(p['derate']['requested_nm'])} N·m，静态降额 "
            f"{_h(p['derate']['issued_nm'])} N·m；Lq 低估导致 "
            f"{sum(r.get('voltage_violation', False) for r in p['negative'])} 个实际电压超限及 "
            f"{len([r for r in p['negative'] if r.get('status') == 'estimated_projection_empty'])} "
            "个估计可行域空集。</p>",
            "</div>",
        ]
    )
    return "".join(parts)
