"""Bridge frozen P3 ledgers to the existing native FOC three-layer view."""

import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path

from oeal.foc import FOCConfig
from oeal.foc_io import COLUMNS, validate_native_voltage_epochs
from oeal.ir import canonical, document_hash, motor_from_spec
from oeal.metrics import b1_passes, current_step_metrics
from oeal.model_view import _graph, _validate_graph

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "evidence/toolkit/current-loop-design/2026-12-10"
HISTORICAL = "6709e916ba91ad9fc2a3cecf027d9e4dd398584d"
PROJECTION = "68a9e8f7befbe79565f8fe6fb34d498265965f1e"
MODEL = "bcaa48e507e07093b153b4ae1bd17776e1903b411356dbade3b14ed2fc19b4e9"
MANIFEST = "a693928e08af09676db80c0c2a142e5417adaafa6aa07b1fc5a72d5314d50229"
REPORT = "d059f002756e55b2ea4ec94926be3c641d37d6216603ec1380a82d61efc68434"
RUNTIME = "17f91fd0173e9f8418afab3eded64a538aa418a9f3b59bfb8ee08f6f67d2e8c6"
AUDIT = "afb63598b964e8dee729e4a11d1e9f0c9e29a14e2e60f722c2aa32a0121d2e91"
REPEAT = "16c2a2ce6df64356872030007004990b7c35dee5d29b88f16d404bdce0949670"
REPEAT_BYTES = "6a51d7d8c54942d7c37fa593c33f00127f981d1176005cac283d928129d12e38"
TEMPLATE = "94629abf5d99a89f3d1138ac04deadc224ddfe95104f491b0a73aafc723a85db"
# Retrieved exact Git blobs at HISTORICAL, checked SHA1(blob) and SHA256.
# Values are Git blob SHA, historical byte SHA, current compatibility byte SHA.
HISTORY = {
    "foc.py": (
        "e14ff41259df07660c3d2fb0c5c793bc8aab8e89",
        "3d1ff566dc0b28de8d2bcf9b5f8b841d92135c65bbf5e2fbb41cb2b984c8056a",
        "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    ),
    "current_control.py": (
        "7bfaf7abe7e713c0c515a8a78d29974639a462a1",
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2",
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2",
    ),
    "models/pmsm.py": (
        "55d6b7da9f2fa15a19d100dbbfcf5e9f92530b33",
        "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
        "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    ),
    "transforms.py": (
        "cc5694b5d88d337b0c6a366322a6f469b1295cac",
        "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
        "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    ),
    "metrics.py": (
        "40c4931b563f7d80bd2f6b2038b8ed66aa096240",
        "9d254617248c107921817ad85c89d3519409b724dced9318bca22a97d8486a15",
        "97812e5ce9e63428baf8f24595ad3200750d463fbfdf8c8633bb2e8de91d121b",
    ),
    "ir.py": (
        "2e03b946de08e45b8ecd15fb83d8d0f2ff1c439b",
        "cd48428285886634162285207235cc74f1ee97beb807a164664359f28302f54b",
        "cd48428285886634162285207235cc74f1ee97beb807a164664359f28302f54b",
    ),
    "agent_tools.py": (
        "60882addb82ee8b010a93fbfefb0315f5737a04d",
        "f51d1c853b3666704b6ee7be0d5de6435df0b3a69b7ea4b0677ccdf2bcfc94ba",
        "9f20ec66ae574d41f795ca1800579849fdb3c209563667c9bab6aa4db619f1ce",
    ),
    "foc_io.py": (
        "122cf5f252bc640ce0cb0e67b199dbc5da377bf2",
        "1b81073a1e8f0cb59b6da67dc0bca5de899249ad61b649de9e424bf22f2107e1",
        "58f08c3c9b58c1452bd275b9f85ae10fb8eced47b035b2006029137d36fe10e5",
    ),
    "experiments.py": (
        "54753b3a6a57a9d88aca3dc10e544a6c5edc60cd",
        "7c0a636b1e85b148a8524e063f2e6de48a99da51de5615b8eb3e4bbd95b474e1",
        "7c0a636b1e85b148a8524e063f2e6de48a99da51de5615b8eb3e4bbd95b474e1",
    ),
}
VIEW_SHA = "a1234a7dd493a6bf59e43db647b50089b5b01fff52509dcb24a0b098bb240432"
CASES = {
    "pass-2000": dict(
        bandwidth=2000.0,
        passed=True,
        ledger="74a2db367c5759969023a3e7b9edb5e1c84fe353b8f2df148424e84474f8857d",
        bytes="a6a70bb9dc254f65a3998d89a1e6e03846082eb4c7a0cb0a49fb2a78e5379471",
        result="83ec88af7786b8d385c12b2fdb301196963df089cb41556794109f535ff2ea07",
        experiment="958b381e78de941958fbf62fa015972461d8ad206fb58d8ad773c7f8cb85aac1",
        verification="e4ebd203eb06b978ba30ff132c47bba328193ec646b01591a9836809dd31f23d",
        verification_bytes="b0f92057360c002920d179f227d08d5b8a5378a312efe45717d70f5a9d2c8553",
    ),
    "fail-50": dict(
        bandwidth=50.0,
        passed=False,
        ledger="a4ba802396c2cd6e201d64cf55e85f87fe5dea199c1014d4bb95e9eac920a796",
        bytes="b2e96f944aa6884b6541d95c91003946ef6ec861950777b500fdb0f2f5426df9",
        result="bcc1e72c99e5646fc425d398771cc703e5dcf296c8c722f1f21cbb6f38290c7b",
        experiment="031bb7b647e7aa428238fbbf8a91f650b2cc33ba867d18d3afa941467eea0116",
        verification="bde4be3e4719c8e7ea68a2dee585ace6b75d0438a9cf101f5e69107ee1590135",
        verification_bytes="896b3590476261697dabda8325d5355dd3ba3423b76933e28f7975134f3e22ec",
    ),
}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(root, rel, digest):
    p = root / rel
    require(
        p.resolve() == p and p.is_file() and p.is_relative_to(root), "linked/missing P3 evidence"
    )
    raw = p.read_bytes()
    require(sha(raw) == digest, "P3 byte identity differs")
    return raw


def ledger(root, key, byte_sha):
    raw = exact(root, f"p3/ledger/{key}.json", byte_sha)
    obj = json.loads(raw)
    require(
        document_hash(obj) == key and (canonical(obj) + "\n").encode() == raw,
        "P3 ledger canonical identity differs",
    )
    return obj


def current_source_pins():
    for name, (_, _, now) in HISTORY.items():
        exact(ROOT, "src/oeal/" + name, now)
    exact(ROOT, "src/oeal/model_view.py", VIEW_SHA)


def rows_and_gate(result, motor, c, claim):
    rows = result["samples"]
    require(
        result["columns"] == COLUMNS
        and len(rows) == 401
        and all(
            len(r) == 13 and all(type(v) in (int, float) and math.isfinite(v) for v in r)
            for r in rows
        )
        and all(r[0] == k * c.control_period_s for k, r in enumerate(rows[:-1]))
        and rows[-1][0] == c.duration_s
        and rows[-1][5:] == rows[-2][5:]
        and all(r[-1] in (0, 1) for r in rows),
        "P3 row/clock/terminal identity differs",
    )
    validate_native_voltage_epochs(rows, motor, c, 0)
    compatible = current_step_metrics(rows, c.step_time_s, c.iq_reference_a, c.vdc_v / math.sqrt(3))
    stored = result["metrics"]
    require(
        stored.keys() == compatible.keys()
        and all(
            (
                stored[k] == v
                if v is None or stored[k] is None
                else math.isclose(stored[k], v, rel_tol=1e-12, abs_tol=1e-14)
            )
            for k, v in compatible.items()
        )
        and b1_passes(stored) is claim
        and b1_passes(compatible) is claim,
        "P3 archived/current metric compatibility differs",
    )
    meta = [
        dict(
            kind="control_tick",
            command_epoch=k,
            plant_epoch=k,
            command_is_new=True,
            voltage_angle_epoch=k,
            applied_epoch=k,
            voltage_kind="at_tick",
        )
        for k in range(400)
    ]
    meta.append(
        dict(
            kind="endpoint",
            command_epoch=399,
            plant_epoch=400,
            command_is_new=False,
            voltage_angle_epoch=399,
            applied_epoch=399,
            voltage_kind="carried_prior",
        )
    )
    return rows, meta, compatible


def project_case(evidence_root, case, ledger_sha):
    pin = CASES.get(case)
    require(pin is not None and ledger_sha == pin["ledger"], "exact P3 case and ledger required")
    root = Path(evidence_root).absolute()
    require(root.resolve() == root and root.is_dir(), "unlinked P3 archive required")
    current_source_pins()
    manifest = json.loads(exact(root, "sha256.json", MANIFEST))
    report = json.loads(exact(root, "p3/report.json", REPORT))
    runtime = json.loads(exact(root, "runtime.json", RUNTIME))
    audit = json.loads(exact(root, "evidence-audit.json", AUDIT))
    iteration = ledger(root, REPEAT, REPEAT_BYTES)
    require(
        runtime["source_commit"] == HISTORICAL
        and runtime["git_status_before"] == ""
        and audit["all_checks_passed"] is True
        and report["repeat_sha256"] == REPEAT
        and audit["p3_repeat_sha256"] == REPEAT
        and report["iteration"] == iteration
        and iteration["passed"] is True,
        "P3 original execution/iteration identity differs",
    )
    record = ledger(root, ledger_sha, pin["bytes"])
    verification = ledger(root, pin["verification"], pin["verification_bytes"])
    require(
        manifest[f"p3/ledger/{ledger_sha}.json"] == pin["bytes"]
        and manifest[f"p3/ledger/{pin['verification']}.json"] == pin["verification_bytes"],
        "P3 inventory identity differs",
    )
    e, r = record["experiment"], record["result"]
    matches = [item for item in iteration["trace"] if item["verification"] == verification]
    require(
        len(matches) == 1
        and document_hash(e) == pin["experiment"]
        and document_hash(e["model"]) == MODEL
        and document_hash(r) == pin["result"]
        and verification["experiment_sha256"] == r["experiment_sha256"] == pin["experiment"]
        and verification["result_sha256"] == pin["result"]
        and verification["passed"] is pin["passed"]
        and verification["metrics"] == r["metrics"]
        and r["source_commit"] == HISTORICAL
        and r["backend"] == e["backend"] == "native"
        and r["evidence_level"] == verification["evidence_level"] == "model_simulated"
        and r["sample_semantics"] == "control_ticks_and_endpoint"
        and e["mode"] == "foc",
        "P3 experiment/result/verification identity differs",
    )
    c = FOCConfig(**e["settings"])
    m = motor_from_spec(e["model"])
    require(
        c.delay_samples == 0
        and c.control_period_s == 0.00005
        and c.integration_step_s == 0.000005
        and c.duration_s == 0.02
        and c.step_time_s == 0.001
        and c.iq_reference_a == 5
        and c.id_reference_a == 0
        and c.vdc_v == 48
        and c.current_limit_a == 10
        and c.bandwidth_per_s == c.tracking_rate_per_s == pin["bandwidth"]
        and e["input"] == {"load_torque_nm": 0, "vd_v": 0, "vq_v": 0},
        "P3 graph scope differs",
    )
    rows, meta, compatible = rows_and_gate(r, m, c, pin["passed"])
    nodes, edges, signals = _graph(m, c, 0)
    _validate_graph(nodes, edges, signals)
    provenance = dict(
        source_revision=HISTORICAL,
        current_projection_revision=PROJECTION,
        historical_source_evidence=(
            "authorized exact GitHub commit and nine decoded Git blobs checked"
        ),
        source_revision_evidence="embedded archived runtime commit; current graph compatibility",
        historical_blobs={
            k: dict(
                git_blob=v[0], historical_sha256=v[1], current_sha256=v[2], identical=v[1] == v[2]
            )
            for k, v in HISTORY.items()
        },
        current_model_view_sha256=VIEW_SHA,
        report_template_sha256=TEMPLATE,
        model_sha256=MODEL,
        experiment_sha256=pin["experiment"],
        result_sha256=pin["result"],
        ledger_sha256=ledger_sha,
        verification_sha256=pin["verification"],
        repeat_sha256=REPEAT,
        historical_foc_equivalence=(
            "zero-delay path reviewed compatible; changed file not byte-equal"
        ),
        historical_metrics_equivalence="stored metrics retained; current metric one-ULP tolerance",
        producer="oeal.experiments.run_experiment",
        evidence_level="model_simulated",
    )
    return dict(
        schema_version="0.1",
        profile="p3_native_ledger_compatibility",
        case=case,
        provenance=provenance,
        nodes=nodes,
        edges=edges,
        signals=signals,
        samples=dict(columns=COLUMNS, rows=rows, row_meta=meta),
        gate=dict(
            passed=pin["passed"], metrics=r["metrics"], current_compatibility_metrics=compatible
        ),
        limitations="Archived synthetic native FOC; no outer loops, ADC/Clarke, hidden PI states, "
        "switching waves or hardware. Not a new run or certified historical line mapping.",
    )


def replace_once(text, before, after):
    require(text.count(before) == 1, "P3 template anchor differs")
    return text.replace(before, after, 1)


def render_case(view):
    case = view["case"]
    pin = CASES[case]
    require(view["provenance"]["ledger_sha256"] == pin["ledger"], "P3 projection case differs")
    template = exact(ROOT, "reports/p6-dashboard.html", TEMPLATE).decode("utf8")
    rel = f"p3/ledger/{pin['ledger']}"
    vr = f"p3/ledger/{pin['verification']}.json"
    links = (
        '<div class="actions" aria-label="归档工况">'
        '<a class="action" href="p3-native-fail-50.html">低带宽 50 · B1 失败</a>'
        '<a class="action" href="p3-native-pass-2000.html">带宽 2000 · B1 通过</a></div>'
    )
    archived = view["gate"]["metrics"]
    current = view["gate"]["current_compatibility_metrics"]
    note = (
        '<p class="caption">P3 原始账本：400 控制区间与末端状态。'
        "固定合成 48V、5A 步进、50µs控制/5µs积分；无位置/速度外环、ADC/Clarke、"
        "隐含PI状态、开关或硬件记录。历史源码提交已核对9个代码对象；"
        "PI、电机、变换、IR及执行器字节相同，FOC、指标、工具及I/O之后更新。"
        "现视图为零延迟兼容投影，不声称变更源码行完全相同。</p>"
        f'<p class="caption">当前：{case}。归档稳态误差 {archived["steady_error_a"]:.9g} A；'
        f"归档稳定时间 {archived['settling_time_s']!r} s；"
        f"当前兼容计算 {current['settling_time_s']!r} s（None表示未稳定）。"
        "两组指标原样保留，不改旧验收。</p>"
    )
    template = replace_once(
        template,
        '<div class="toolbar" id="native-path"',
        links + note + '<div class="toolbar" id="native-path"',
    )
    template = replace_once(
        template,
        "源码（调用方指定版本，原运行摘要未内嵌：",
        "源码（归档结果内嵌版本，当前兼容图，历史对象见来源：",
    )
    template = replace_once(
        template,
        'href="native/config.json" download>原始输入',
        f'href="{rel}.json" download>原始输入及结果账本',
    )
    template = replace_once(template, 'href="native/trace.csv"', f'href="{rel}.csv"')
    template = replace_once(
        template, 'href="native/summary.json" download>原始摘要', f'href="{vr}" download>原始验收'
    )
    template = replace_once(
        template,
        'href="data.json" download>模型视图 JSON',
        f'href="p3-native-{case}.json" download>模型视图 JSON',
    )
    payload = json.dumps({"native_model": view}, ensure_ascii=False, allow_nan=False).replace(
        "</", "<\\/"
    )
    return replace_once(template, "__REPORT_DATA__", payload)


def write_identical(path, raw):
    """Write only a fresh file or accept byte-identical generated bytes."""
    require(path.resolve() == path, "linked P3 output")
    if path.exists():
        require(path.is_file() and path.read_bytes() == raw, "conflicting P3 output")
    else:
        with path.open("xb") as stream:
            stream.write(raw)


def pair_payloads(evidence_root):
    """Verify both original ledgers and build all output bytes before any write."""
    root = Path(evidence_root).absolute()
    views = {case: project_case(root, case, p["ledger"]) for case, p in CASES.items()}
    payloads, written = {}, []
    for case, view in views.items():
        pin = CASES[case]
        rel = f"p3/ledger/{pin['ledger']}"
        for name, digest in (
            (rel + ".json", pin["bytes"]),
            (f"p3/ledger/{pin['verification']}.json", pin["verification_bytes"]),
        ):
            payloads[name] = exact(root, name, digest)
        sink = io.StringIO(newline="")
        writer = csv.writer(sink)
        writer.writerow(view["samples"]["columns"])
        writer.writerows(view["samples"]["rows"])
        payloads[rel + ".csv"] = sink.getvalue().encode()
        for name, raw in (
            (f"p3-native-{case}.html", render_case(view).encode()),
            (
                f"p3-native-{case}.json",
                (
                    json.dumps(
                        {"native_model": view}, ensure_ascii=False, indent=2, allow_nan=False
                    )
                    + "\n"
                ).encode(),
            ),
        ):
            payloads[name] = raw
            written.append(name)
    return payloads, written


def write_pair(output, payloads):
    output = Path(output).absolute()
    require(output.resolve() == output and output.is_dir(), "unlinked P3 output folder required")
    # Preflight every target, including already-copied original ledgers.
    for name, raw in payloads.items():
        target = output / name
        require(
            target.resolve() == target
            and target.parent.is_dir()
            and (not target.exists() or (target.is_file() and target.read_bytes() == raw)),
            "conflicting or linked P3 output",
        )
    for name, raw in payloads.items():
        write_identical(output / name, raw)


def render_pair(evidence_root, output):
    """Existing current-loop folder gets both exact cross-linked view pages."""
    payloads, written = pair_payloads(evidence_root)
    write_pair(output, payloads)
    return written


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-root", type=Path, default=ARCHIVE)
    parser.add_argument("--case", choices=tuple(CASES), required=True)
    parser.add_argument("--ledger", required=True)
    parser.add_argument("--output", type=Path, required=True)
    a = parser.parse_args(argv)
    require(a.ledger == CASES[a.case]["ledger"], "exact P3 case and ledger required")
    payloads, _ = pair_payloads(a.evidence_root)
    output = a.output.absolute()
    require(
        output.parent.resolve() == output.parent
        and not output.exists()
        and not output.is_symlink(),
        "fresh P3 output directory required",
    )
    (output / "p3/ledger").mkdir(parents=True, exist_ok=False)
    write_pair(output, payloads)
    print(output / f"p3-native-{a.case}.html")


if __name__ == "__main__":
    main()
