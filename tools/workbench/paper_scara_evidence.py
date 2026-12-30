"""Read-only selected static SCARA port evidence, never a dynamic plant claim."""

from pathlib import Path

from benchmarks import paper_replay_evidence as ev
from experiments.boschetti_scara import cases, model
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import generate_algorithm
from oeal.paper_source import verify_source
from oeal.studies import stream
from tools.workbench.paper_lc_evidence import (
    RECEIPT_FIELDS,
    RECORD_FIELDS,
    SHA,
    _bytes,
    _check_view,
    _csv,
    _digest,
    _file,
    _h,
    _json,
    require,
)

DOI = model.DOI
ENTRY = "experiments/boschetti_scara/__main__.py"
NATIVE = tuple(
    "src/oeal/" + name + ".py"
    for name in (
        "algorithm_model",
        "paper_pipeline",
        "paper_source",
        "agent_tools",
        "ir",
        "studies",
        "model_view",
        "cli",
    )
) + ("benchmarks/paper_replay_evidence.py",)
LOCAL = tuple(
    "experiments/boschetti_scara/" + name
    for name in (
        "model.py reference.py cases.py __main__.py source.md figures.json Work.lean view.html"
    ).split()
)
REFERENCE = (
    "down_m_s spin_rad_s axial_n twist_nm t3_nm t4_nm power_w residual_w omit_cross_w".split()
)
PLACEMENT = (
    "w3_rad_s w4_rad_s "
    + " ".join(
        k + "_" + p
        for k in ("axial", "nut")
        for p in ("v3_rad_s", "t3_nm", "t4_nm", "required_w", "motor_w")
    )
).split()


def load_scara_projection(root, ledger_sha, case, catalog_row):
    """Bind selected static port probe and distinct placement scan to trusted ledger."""
    require(
        isinstance(ledger_sha, str) and SHA.fullmatch(ledger_sha),
        "previously trusted lowercase ledger SHA-256 required",
    )
    require(case in model.VARIANTS, "unknown SCARA convention")
    root = Path(root).absolute()
    require(root.is_dir() and root.resolve() == root, "linked or invalid evidence root")
    entry = catalog_row["entrypoint"]
    require(
        catalog_row["doi"] == DOI
        and entry is not None
        and catalog_row["input_policy"] == "bundled"
        and entry["path"] == ENTRY,
        "catalog does not bind reviewed SCARA entrypoint",
    )
    repo = model.HERE.parents[1]
    entry_sha = _digest(_file(repo, ENTRY).read_bytes())
    require(entry["sha256"] == entry_sha, "reviewed SCARA entrypoint bytes differ")
    evidence = _json(root, "evidence.json")
    require(
        set(evidence) == RECORD_FIELDS | {"ledger_object_sha256"}, "invalid SCARA ledger fields"
    )
    record = {k: v for k, v in evidence.items() if k != "ledger_object_sha256"}
    require(
        evidence["ledger_object_sha256"] == ledger_sha and document_hash(record) == ledger_sha,
        "evidence ledger identity differs",
    )
    _file(root, "ledger/" + ledger_sha + ".json")
    require(
        record_ledger_object(root / "ledger", record, verify_existing=True) == ledger_sha,
        "ledger verification differs",
    )
    require(
        record["doi"] == DOI
        and record["binding_sha256"] == entry_sha
        and record["replay_binding_sha256"] == _digest(Path(ev.__file__).read_bytes()),
        "wrong benchmark or replay binding",
    )
    for key, value in (
        ("evidence_level", "model_simulated"),
        ("scientific_acceptance", "not_evaluated"),
        ("closed_loop_admission", "blocked"),
        ("full_paper_admission", "blocked"),
    ):
        require(record[key] == value, "unexpected evidence admission status")
    settings = record["settings"]
    require(
        settings["hardware"] is False
        and settings["author_reproduction"] is False
        and settings["source_data"]["archive_used"] is False
        and settings["source_data"]["archive_redistributed"] is False
        and settings["source_data"]["license"] == "unconfirmed"
        and settings["gates"]["plant"] == "blocked_no_validated_coupled_plant",
        "unexpected SCARA study scope",
    )
    provenance = settings["provenance"]
    for key, paths in (("native", NATIVE), ("source", LOCAL)):
        require(
            provenance[key] == {p: _digest(_file(repo, p).read_bytes()) for p in paths},
            "SCARA producer dependency bytes differ",
        )
    _check_view(_json(root, "view.json"), record, ledger_sha)
    require(case in record["runs"], "selected SCARA probe absent")
    run = record["runs"][case]
    receipt = _json(root, case + "/run/receipt.json")
    require(
        receipt == run["receipt"]
        and set(receipt) == RECEIPT_FIELDS
        and receipt["schema"] == "oeal.algorithm-run/1"
        and receipt["scientific_acceptance"] == "not_evaluated",
        "run receipt differs",
    )
    generated = _json(root, case + "/model.json")
    source = verify_source(_json(root, case + "/source.json"), model.PAPER)
    spec = model.specification(case)
    sequence = _json(root, case + "/sequence.json")
    require(
        source == model.source()
        and _json(root, case + "/spec.json") == spec
        and generate_algorithm(spec, source) == generated,
        "SCARA source-bound model differs",
    )
    inputs = [model.sample(*row) for row in cases.PORTS]
    require(
        sequence == {"inputs": inputs}
        and settings["ports_si"] == [list(row) for row in cases.PORTS],
        "SCARA protocol differs",
    )
    for k, value in (
        ("generated_model_sha256", generated),
        ("source_manifest_sha256", source),
        ("input_sequence_sha256", sequence),
    ):
        require(receipt[k] == document_hash(value), "run model/source/input hash differs")
    desc = generated["description"]
    require(
        desc["id"] == "scara-ideal-" + case and record["models"].get(desc["id"]) == desc,
        "SCARA model differs from ledger or convention",
    )
    count, period = receipt["ticks"], receipt["period_s"]
    require(
        type(count) is int
        and count == len(inputs)
        and period == spec["period_s"] == desc["period_s"] == 0.001,
        "SCARA probe index differs",
    )
    cols, rows = _csv(_bytes(root, case + "/run/trace.csv", receipt["trace_sha256"]), count)
    rcols, refs = _csv(_bytes(root, case + "/independent.csv", run["independent_sha256"]), count)
    require(rcols == REFERENCE, "SCARA independent ports differ")
    expected = ["tick", "time_s"] + ["input." + k for k in sorted(spec["inputs"])]
    for prefix in ("output.", "equation."):
        expected += [prefix + k for k in sorted(spec["outputs"])]
    require(cols == expected, "SCARA compiled trace ports differ")
    ci = {k: i for i, k in enumerate(cols)}
    for tick, (row, inp) in enumerate(zip(rows, inputs, strict=True)):
        require(
            row[ci["tick"]] == tick
            and row[ci["time_s"]] == tick * period
            and all(row[ci["input." + k]] == v for k, v in inp.items()),
            "SCARA probe identity differs",
        )
    # Placement is a distinct reciprocal friction experiment with the same speed inputs.
    # It is not the selected ideal-force model or a dynamic sample stream.
    s = record["streams"]["placement"]
    require(
        s["csv"] == "streams/placement.csv"
        and s["rows"] == count
        and s["sample_semantics"] == "solver_samples",
        "SCARA placement stream identity differs",
    )
    pcols, prows = _csv(_bytes(root, s["csv"], s["csv_sha256"]), count)
    require(
        pcols == s["columns"] == PLACEMENT
        and [r[:2] for r in prows] == [list(r[:2]) for r in cases.PORTS],
        "SCARA placement scan ports differ",
    )
    data = stream(pcols, prows, s["sample_semantics"])
    require(
        data["units"] == s["units"] and document_hash(data) == s["raw_sha256"],
        "SCARA placement canonical identity differs",
    )
    return dict(
        case=case,
        ledger_sha=ledger_sha,
        desc=desc,
        count=count,
        model_sha=receipt["generated_model_sha256"],
        trace_sha=receipt["trace_sha256"],
        reference_sha=run["independent_sha256"],
        placement_sha=s["csv_sha256"],
        series=[
            (i, row[ci["output.t4"]], ref[5])
            for i, (row, ref) in enumerate(zip(rows, refs, strict=True))
        ],
        max_t4_error=max(
            abs(row[ci["output.t4"]] - ref[5]) for row, ref in zip(rows, refs, strict=True)
        ),
        gravity_match=run["matches_42_43"],
        missing_cross=run["missing_cross_max_w"],
        # Distinct independent scan only; show witnessed two-placement contrast.
        placement_max=max(abs(r[4] - r[9]) for r in prows),
    )


def render_local_scara(p):
    """Static derived scatter, not an interpolated physical-time trace."""
    series = p["series"]
    low, high = min(min(r[1:]) for r in series), max(max(r[1:]) for r in series)
    span = high - low or 1.0
    parts = [
        '<div class="panel" data-local-evidence="selected-artifact-binding">',
        "<h4>操作者本地证据 · SCARA 静态机械端口</h4>",
        "<p>已核对选定约定和独立参考表，以及单独的摩擦位置扫描；"
        "未执行实验，未验证其他文件。无动态轨迹、完整植物或硬件准入。原四门槛不变。</p><dl>",
        f"<dt>约定</dt><dd>{_h(p['case'])} · {_h(p['count'])} 独立静态输入</dd>",
    ]
    for label, key in (
        ("账本", "ledger_sha"),
        ("模型", "model_sha"),
        ("端口轨迹", "trace_sha"),
        ("独立参考", "reference_sha"),
        ("摩擦位置扫描", "placement_sha"),
    ):
        parts.append(f"<dt>{label}摘要</dt><dd><code>{_h(p[key])}</code></dd>")
    desc = p["desc"]
    parts.extend(
        [
            "</dl><h4>结构 · 来源绑定无状态传动端口 → 方程子节点</h4>",
            f"<p><code>{_h(desc['id'])}</code> · {_h(desc['state_update'])}</p>",
            "<details><summary>实际模型方程与参数</summary><ul>",
        ]
    )
    for eq in desc["equations"]:
        parts.append(
            f"<li><code>{_h(eq['name'])} = {_h(eq['expr'])}</code> ({_h(eq['unit'])})</li>"
        )
    parts.append("</ul><dl>")
    for key, param in desc["parameters"].items():
        parts.append(f"<dt>{_h(key)}</dt><dd>{_h(param['value'])} {_h(param['unit'])}</dd>")
    parts.extend(
        [
            "</dl></details><h4>实验 · 马达4 扭矩端口与独立参考</h4>",
            "<p>横轴为离散探针编号，不是物理时间；绿色实心点为编译端口，橙色空心点为独立参考。"
            "相同值可以重叠，不画插值线。</p>",
            '<svg viewBox="0 0 600 150" width="100%" role="img" '
            'aria-label="discrete static torque probes">',
            '<rect x="20" y="20" width="560" height="110" fill="none" stroke="#c7d8d7"/>',
        ]
    )
    for tick, actual, ref in series:
        x = 20 + 560 * tick / (p["count"] - 1)
        parts.append(
            f'<circle cx="{x:.3f}" cy="{130 - 110 * (actual - low) / span:.3f}" '
            'r="3" fill="#175f59"/>'
        )
        parts.append(
            f'<circle cx="{x:.3f}" cy="{130 - 110 * (ref - low) / span:.3f}" '
            'r="5" fill="none" stroke="#a65b18"/>'
        )
    parts.extend(
        [
            "</svg>",
            f"<p>纵向范围 {_h(low)}–{_h(high)} N·m；"
            f"最大端口参考差 {_h(p['max_t4_error'])} N·m。</p>",
            f"<p>Eq.42–43 重力判别（记录值）：{_h(p['gravity_match'])}；"
            f"省略耦合反作用的最大功率差 {_h(p['missing_cross'])} W。</p>",
            "<p>独立 reciprocal 摩擦位置扫描（不是上方理想力端口实验）："
            f"轴向/螺母摩擦位置的马达4 扭矩最大差 {_h(p['placement_max'])} N·m。</p>",
            "</div>",
        ]
    )
    return "".join(parts)
