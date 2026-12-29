"""Generate a fresh AB7 archive or replay every sample against the frozen sources."""

import argparse
import csv
import platform
import re
from pathlib import Path

import numpy as np

from benchmarks import (
    ab3_native,
    ab4_verify,
    ab5_verify,
    ab6_native,
    ab7_fang,
    ab7_jiang,
    ab7_report,
    ab_native,
)
from benchmarks.ab4_verify import require
from benchmarks.paper_replay_evidence import digest
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json

BASE = "4189811326f10cad50785f13413a60c90e13894a"
HISTORICAL_INPUTS_6E5247F0 = "5f46282db82834cf453d08ff7d325bbee7c659fded1717943d38cba856af0b5c"
INPUTS = "14277205fb5f26da00cea3c814b92ac2cbf15f184e1b1726e6b685fd4779602d"
DOC = "docs/ab7-source-holdouts.md"
EXTRA = (
    DOC,
    "tests/test_ab7_native.py",
    *(f"benchmarks/ab7_{s}.py" for s in ("native", "report", "bounds", "fang", "jiang")),
)
STUDIES = {"Fang": ab7_fang, "Jiang": ab7_jiang}
PAPERS = tuple(item for item in ab_native.IDENTITIES if item[0] in STUDIES)
NEXT = {
    "Fang": (
        "优先核对表 2 的传递函数、α 比和 β₂ 缩放。"
        "图 10、13 还需电角速度、参数注入位置、发令与装载电压及其投影角。"
    ),
    "Jiang": (
        "核对图 12 下栏采样率。取未限压时同一拍的两轴预测电流、同步目标、"
        "求逆输出、角度与电阻，再查母线、速度环及死区补偿。"
    ),
}


def sources():
    base = ab6_native.sources()
    require(document_hash(base) == INPUTS, "unreviewed input inventory")
    return base | {p: digest(ab_native.ROOT / p) for p in EXTRA}


def header(name, doi, hashes):
    return dict(
        name=name,
        doi=doi,
        round="AB7",
        base=BASE,
        protocol=DOC,
        sources=hashes,
        evidence_level="model_simulated",
        scope="conditional_fixed_speed",
        component="scoped_equations_checked",
        native="conditional_electrical_loop",
        paper="unresolved",
        hardware="not_run",
        closed_loop_admission="blocked",
        pending=NEXT[name],
    )


def write(root, name, doi, hashes):
    ledger = root / name / "ledger"
    ledger.mkdir(parents=True)
    metrics, raw = STUDIES[name].run()
    files = {}
    for key, rows in raw.items():
        path = ledger.parent / (key + ".csv")
        columns = list(rows[0])
        with path.open("x", newline="", encoding="utf8") as stream:
            writer = csv.DictWriter(stream, fieldnames=columns)
            writer.writeheader()
            writer.writerows(rows)
        files[path.name] = dict(sha256=digest(path), columns=columns, rows=len(rows))
    obj = header(name, doi, hashes) | dict(
        metrics=metrics,
        files=files,
        versions=dict(python=platform.python_version(), numpy=np.__version__),
    )
    sha = record_ledger_object(ledger, obj)
    print(name, sha, len(files), sum(len(values) for values in raw.values()), flush=True)
    return dict(name=name, doi=doi, ledger=sha, traces=len(files))


def check_index(index):
    require(isinstance(index, list) and len(index) == len(PAPERS), "paper count")
    for row, paper, count in zip(index, PAPERS, (12, 14), strict=True):
        require(set(row) == {"name", "doi", "ledger", "traces"}, "manifest fields")
        require((row["name"], row["doi"]) == paper, "identity or order")
        require(type(row["traces"]) is int and row["traces"] == count, "trace count")
        require(re.fullmatch("[a-f0-9]{64}", row["ledger"]), "ledger key")


def read_record(folder, row, hashes):
    ledger = folder / "ledger"
    path = ledger / (row["ledger"] + ".json")
    require(set(ledger.iterdir()) == {path} and path.is_file(), "ledger inventory")
    obj = read_json(path)
    require(record_ledger_object(ledger, obj, verify_existing=True) == row["ledger"], "ledger hash")
    fields = header(row["name"], row["doi"], hashes)
    require(
        set(obj) == set(fields) | {"versions", "files", "metrics"}
        and all(obj[k] == v for k, v in fields.items()),
        "scope or source",
    )
    require(
        set(obj["versions"]) == {"python", "numpy"}
        and all(re.fullmatch(r"\d+\.\d+\.\d+", v) for v in obj["versions"].values()),
        "version metadata",
    )
    files = obj["files"]
    require(
        len(files) == row["traces"]
        and {f.name for f in folder.iterdir()} == set(files) | {"ledger"},
        "trace inventory",
    )
    return obj


def compare(folder, obj, metrics, raw):
    files = obj["files"]
    require(set(files) == {k + ".csv" for k in raw}, "trace keys")
    ab5_verify.match(obj["metrics"], metrics)
    if obj["name"] == "Fang":
        for k in ("table2", "certificate"):
            require(obj["metrics"][k] == metrics[k], "exact exclusion")
    for k, rows in raw.items():
        file = k + ".csv"
        meta = files[file]
        require(
            set(meta) == {"columns", "rows", "sha256"} and meta["columns"] == list(rows[0]),
            "schema",
        )
        data = ab4_verify.read(folder, file, meta)
        ab5_verify.match(data, rows, file)
        for stored, expected in zip(data, rows, strict=True):
            ab6_native.check_si(stored, expected)


def render(root, index, hashes, *, replay):
    check_index(index)
    records = {row["name"]: read_record(root / row["name"], row, hashes) for row in index}
    require(records["Fang"]["versions"] == records["Jiang"]["versions"], "mixed versions")
    if replay:
        for name, study in STUDIES.items():
            compare(root / name, records[name], *study.run())
    return ab7_report.render(root, index, records)


def verify(root):
    ab3_native.no_links(root)
    required = set(STUDIES) | {"manifest.json", "sources.json", "views.json", "index.html"}
    require({p.name for p in root.iterdir()} == required, "unexpected root")
    hashes = read_json(root / "sources.json")
    require(hashes == sources(), "changed sources")
    views, page = render(root, read_json(root / "manifest.json"), hashes, replay=True)
    require(document_hash(read_json(root / "views.json")) == document_hash(views), "views mismatch")
    require((root / "index.html").read_text(encoding="utf8") == page, "HTML mismatch")


def run(root):
    hashes = sources()
    root.mkdir(parents=True, exist_ok=False)
    _write_json(root / "sources.json", hashes)
    index = [write(root, name, doi, hashes) for name, doi in PAPERS]
    _write_json(root / "manifest.json", index)
    views, page = render(root, index, hashes, replay=False)
    _write_json(root / "views.json", views)
    with (root / "index.html").open("x", encoding="utf8") as out:
        out.write(page)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "verify"))
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    (run if args.action == "run" else verify)(args.root)
    print("AB7", args.action, "passed")
