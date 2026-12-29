"""A/B matched engineering comparisons. Never overwrite a previous evidence tree."""

import argparse
import csv
import platform
import re
from pathlib import Path

import numpy as np

from benchmarks import (
    ab3_native,
    ab4_native,
    ab5_lan,
    ab5_locked,
    ab5_report,
    ab5_shaft,
    ab5_verify,
    ab_native,
    ab_verify,
)
from benchmarks.ab4_verify import require
from benchmarks.paper_replay_evidence import digest
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json

BASE = "f84cd00b226294a5c8d50afad767a129e7cb7adf"
# Verify pre-CLI archives at b0d3cea. Only INPUTS is accepted in this tree.
B0D3CEA_INPUTS = "a539827951354758ca1835fdbc376ead03ce7c198fbfeb50dc363484ca78db8b"
HISTORICAL_INPUTS_6E5247F0 = "c03327b983b24e6db261602ff9c9457f05ba886ea3deeea524a1fe4aeade7bf2"
INPUTS = "bea7b5c361016a971aef091934ce7d643c0a600e365720963300b559477e00b6"
LAYOUT = "66e9df14302025f2a5b26a1af58b19dac16f06554b2cd565e77e9e6d02ca4256"
NOTES = "docs/ab5-comparison.md"
SHARED = ("Fang", "Yuan", "Wang")
METHOD = {
    "Common": "同一 SPMSM 的 PI 与延迟 DPCC。后一项只复用现有式 12–13，不引入开关分段。",
    "Fang": "式 12–13。区分原始命令、限幅后命令及实载电压，另测保持 gβ₂ 的工程缩放。",
    "Yuan": "式 16、19。PIN 限幅前存储与回转后残差修正分开，记录旧 U₁ 和实际回算量。",
    "Hu": "式 7、11、18。一个 ADC，两条独立电压，半槽队列。PI 用同一时刻的两次投影。",
    "Wang": "2DOF 设计二。按新电机重解多项式，按图 8 回写限压残差，保留一拍延迟。",
    "Lan": "式 3 的双电平峰值、定时上升沿及异号脉冲辨识。估计值转入独立的量化 PI 试验。",
    "Huo": "式 7–8。每周期只采一次。打印式、分轴假设、一次 PI、重复旧样本及标称预测。",
    "Jiang": "式 9–12。在 k+1 坐标下求逆。印刷式和分轴修正与同机 PI 比较。",
    "Dong": "固定一拍队列。单矢量、零矢量搭配、相邻矢量与电流约束。双段均先 q 后 d。",
}
FILES = (
    NOTES,
    "tests/test_ab5_native.py",
    *(
        f"benchmarks/ab5_{k}.py"
        for k in ("control", "shaft", "locked", "lan", "native", "report", "verify")
    ),
)


def sources():
    hashes = ab4_native.sources()
    for rel in (
        "benchmarks/cd_wang.py",
        "benchmarks/wang_pwm_split.py",
        "examples/paper/cd_wang.md",
    ):
        hashes[rel] = digest(ab_native.ROOT / rel)
    require(document_hash(hashes) == INPUTS, "unreviewed base dependencies")
    return hashes | {p: digest(ab_native.ROOT / p) for p in FILES}


def header(name, doi, hashes, common):
    return dict(
        name=name,
        doi=doi,
        base=BASE,
        round="AB5",
        sources=hashes,
        protocol=NOTES,
        method=METHOD[name],
        pending=ab4_native.BLOCKERS.get(name, "合成对照仅限本工况。"),
        common_baseline=common if name in SHARED else None,
        scope="engineering_comparison",
        evidence_level="model_simulated",
        closed_loop_admission="blocked",
        scientific_acceptance="not_evaluated",
    )


def trial(name):
    if name in ab5_shaft.PAPERS:
        return ab5_shaft.run(name)
    if name == "Lan":
        return ab5_lan.run()
    return ab5_locked.run(name)


def save(root, name, doi, hashes, common):
    import scipy

    ledger = root / name / "ledger"
    ledger.mkdir(parents=True)
    metrics, traces = trial(name)
    files = {}
    for key, rows in traces.items():
        path = ledger.parent / (key + ".csv")
        columns = list(rows[0])
        with path.open("x", encoding="utf8", newline="") as stream:
            out = csv.DictWriter(stream, fieldnames=columns)
            out.writeheader()
            out.writerows(rows)
        files[path.name] = dict(columns=columns, rows=len(rows), sha256=digest(path))
    versions = dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__)
    record = header(name, doi, hashes, common) | dict(
        metrics=metrics, files=files, versions=versions
    )
    sha = record_ledger_object(ledger, record)
    print(name, sha, len(files), flush=True)
    return dict(name=name, doi=doi, ledger=sha, traces=len(files))


def run(root):
    hashes = sources()
    root.mkdir(parents=True, exist_ok=False)
    _write_json(root / "sources.json", hashes)
    common = save(root, "Common", None, hashes, None)
    _write_json(root / "common.json", common)
    index = [save(root, n, doi, hashes, common["ledger"]) for n, doi in ab_native.IDENTITIES]
    _write_json(root / "manifest.json", index)
    items = [common, *index]
    records = verify(root, rendered=False)
    _write_json(root / "views.json", ab5_report.projection(items, records))
    with (root / "index.html").open("x", encoding="utf8") as page:
        page.write(ab5_report.render(root, items, records))
    check_view(root, items, records)


def check_view(root, items, records):
    require(
        read_json(root / "views.json") == ab5_report.projection(items, records), "view mismatch"
    )
    require(
        (root / "index.html").read_text(encoding="utf8") == ab5_report.render(root, items, records),
        "HTML mismatch",
    )


def verify(root, *, rendered=True):
    ab3_native.no_links(root)
    required = {"manifest.json", "common.json", "sources.json"} | set(METHOD)
    if rendered:
        required |= {"views.json", "index.html"}
    require({p.name for p in root.iterdir()} == required, "unexpected inventory")
    hashes = read_json(root / "sources.json")
    require(hashes == sources(), "source digest mismatch")
    index = read_json(root / "manifest.json")
    ab_verify.check_index(index)
    common = read_json(root / "common.json")
    require(common["name"] == "Common" and common["doi"] is None, "shared baseline identity")
    items = [common, *index]
    records, layout = {}, {}
    for item in items:
        require(
            set(item) == {"name", "doi", "ledger", "traces"} and type(item["traces"]) is int,
            "malformed index",
        )
        require(re.fullmatch("[0-9a-f]{64}", item["ledger"]), "unsafe ledger id")
        name = item["name"]
        folder = root / name
        ledger = folder / "ledger"
        path = ledger / (item["ledger"] + ".json")
        require(set(ledger.iterdir()) == {path}, "ledger inventory")
        record = records[name] = read_json(path)
        require(
            record_ledger_object(ledger, record, verify_existing=True) == item["ledger"],
            "ledger mismatch",
        )
        expected = header(name, item["doi"], hashes, common["ledger"])
        require(
            set(record) == set(expected) | {"files", "metrics", "versions"}
            and all(record[k] == v for k, v in expected.items()),
            "changed source, scope or baseline",
        )
        require(
            set(record["versions"]) == {"python", "numpy", "scipy"}
            and record["versions"] == records["Common"]["versions"],
            "inconsistent host versions",
        )
        layout[name] = ab5_verify.check(folder, item, record)
    require(document_hash(layout) == LAYOUT, "changed trial inventory or schema")
    if rendered:
        check_view(root, items, records)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "verify"))
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    (run if args.action == "run" else verify)(args.root)
    print("AB5 verification passed")


if __name__ == "__main__":
    main()
