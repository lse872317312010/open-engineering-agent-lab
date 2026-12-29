"""Run or verify the four targeted A/B mechanism probes, leaving AB5 untouched."""

import argparse
import csv
import platform
from pathlib import Path

import numpy as np

from benchmarks import (
    ab3_native,
    ab4_verify,
    ab5_native,
    ab5_verify,
    ab6_dong,
    ab6_fang,
    ab6_huo,
    ab6_lan,
    ab6_proof,
    ab6_report,
    ab_native,
    ab_verify,
)
from benchmarks.ab4_verify import require
from benchmarks.paper_replay_evidence import digest
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json

BASE = "30abaff790eed971b60a5e7352f8bc27dfbc9502"
# Verify pre-CLI archives at b0d3cea. Only INPUTS is accepted in this tree.
B0D3CEA_INPUTS = "2a3595b4ca4f940fbdc05ca62bbd8402111006c34b57f350eea32e45e39dea5d"
HISTORICAL_INPUTS_6E5247F0 = "a76f900e2916d114eb7dd24261808a9118fc0fce76240456645d2d599fb8266a"
INPUTS = "8b3591540be462c9b7faafd0046c574da802b2182873eaf935f2154f1e4fe23b"
LAYOUT = "82d045ec0bd06b46033aa298ba40b3f4511c59d558f38ee2fc39908e27a5329a"
DOC = "docs/ab6-mechanisms.md"
EXTRA = (
    DOC,
    "tests/test_ab6_native.py",
    *(
        f"benchmarks/ab6_{s}.py"
        for s in ("native", "report", "proof", "fang", "dong", "huo", "lan")
    ),
)
PROBES = dict(Fang=ab6_fang, Dong=ab6_dong, Huo=ab6_huo, Lan=ab6_lan)
PENDING = {
    "Fang": "图 13 的 β₂ 量纲和数值、实际转速与电感估计，逐拍发令、限压、装载电压及其投影角。",
    "Huo": "归一化电流、选用的增量和 PI、计数方向、比较寄存器写入与装载时刻、死区和 ADC 有效窗。",
    "Dong": "有延迟和参数误差时的原始矢量及驻留时间、电流限制依据、转角轨迹和器件延迟。",
    "Lan": "未经滤波的两相原始码、实际脉宽、孔径时间、分流校准、正负脉冲电压及磁饱和数据。",
    "Hu": "图 12–15 的实测磁链、两字和投影角的时标、β 与 α 的归一化及 [25] 原算法和同带宽整定。",
    "Yuan": "首次非零限压残差前后 U₁ 的内部存储、回算输入、旋转角以及 σ 与反馈增益。",
    "Wang": "原机发生饱和时的母线、限幅器几何、前馈分量、限压前后电压与图 8 回写历史。",
    "Jiang": "预测两轴不相等且未限压的 k+1 电流、求逆前后电压、帧角、R、速度环和死区补偿。",
}


def sources():
    base = ab5_native.sources()
    require(document_hash(base) == INPUTS, "unreviewed AB5 input")
    return base | {p: digest(ab_native.ROOT / p) for p in EXTRA}


def header(name, doi, hashes):
    kind = (
        dict(kind="native", evidence_level="model_simulated")
        if name in PROBES
        else dict(kind="data_request")
    )
    return dict(
        name=name,
        doi=doi,
        base=BASE,
        round="AB6",
        sources=hashes,
        protocol=DOC,
        scope="conditional_engineering",
        scientific_acceptance="not_evaluated",
        closed_loop_admission="blocked",
        pending=PENDING[name],
        **kind,
    )


def evaluate(name):
    if name not in PROBES:
        return {}, {}
    m, raw = PROBES[name].run()
    if name == "Fang":
        m["rational"] = ab6_proof.verify(m["certificate"])
    return m, raw


def write(root, name, doi, hashes):
    ledger = root / name / "ledger"
    ledger.mkdir(parents=True)
    metrics, raw = evaluate(name)
    files = {}
    for key, rows in raw.items():
        path = ledger.parent / (key + ".csv")
        columns = list(rows[0])
        with path.open("x", newline="", encoding="utf8") as stream:
            table = csv.DictWriter(stream, fieldnames=columns)
            table.writeheader()
            table.writerows(rows)
        files[path.name] = dict(sha256=digest(path), columns=columns, rows=len(rows))
    obj = header(name, doi, hashes) | dict(
        metrics=metrics,
        files=files,
        versions=dict(python=platform.python_version(), numpy=np.__version__),
    )
    sha = record_ledger_object(ledger, obj)
    print(name, sha, len(files), flush=True)
    return dict(name=name, doi=doi, ledger=sha, traces=len(files))


def check_si(stored, expected):
    # The inherited current/voltage tolerance exceeds the Lan subdivision depth
    # when applied to henries, and would hide small aperture changes in seconds.
    for key, value in expected.items():
        if key.endswith(("_h", "_s")):
            require(abs(stored[key] - value) < 1e-14, key + " resolution")


def verify_record(folder, row, hashes):
    name = row["name"]
    ledger = folder / "ledger"
    path = ledger / (row["ledger"] + ".json")
    require(set(ledger.iterdir()) == {path} and path.is_file(), "ledger inventory")
    obj = read_json(path)
    require(record_ledger_object(ledger, obj, verify_existing=True) == row["ledger"], "ledger hash")
    fields = header(name, row["doi"], hashes)
    require(
        set(obj) == set(fields) | {"metrics", "versions", "files"}
        and all(obj[k] == v for k, v in fields.items()),
        "wrong scope or source",
    )
    files = obj["files"]
    require({f.name for f in folder.iterdir()} == set(files) | {"ledger"}, "trace inventory")
    require(len(files) == row["traces"] and type(row["traces"]) is int, "trace count")
    metrics, raw = evaluate(name)
    require(set(files) == {k + ".csv" for k in raw}, "trace keys")
    if name == "Fang":
        ab6_proof.verify(obj["metrics"]["certificate"])
    ab5_verify.match(obj["metrics"], metrics, "metrics")
    if name == "Lan":
        for key, expected in metrics.items():
            check_si(obj["metrics"][key], expected)
    for k, rows in raw.items():
        file = k + ".csv"
        require(files[file]["columns"] == list(rows[0]), "changed columns")
        data = ab4_verify.read(folder, file, files[file])
        ab5_verify.match(data, rows, file)
        for stored, expected in zip(data, rows, strict=True):
            check_si(stored, expected)
    return obj


def verify(root, *, create_view=False):
    ab3_native.no_links(root)
    required = set(PENDING) | {"manifest.json", "sources.json"}
    if not create_view:
        required |= {"index.html", "views.json"}
    require({p.name for p in root.iterdir()} == required, "unexpected root")
    index = read_json(root / "manifest.json")
    ab_verify.check_index(index)
    hashes = read_json(root / "sources.json")
    require(hashes == sources(), "wrong sources")
    records = {}
    for row in index:
        require(set(row) == {"name", "doi", "ledger", "traces"}, "manifest fields")
        name = row["name"]
        records[name] = verify_record(root / name, row, hashes)
        require(
            records[name]["versions"] == records["Fang"]["versions"]
            and set(records[name]["versions"]) == {"python", "numpy"},
            "mixed versions",
        )
    layout = {
        n: {k[:-4]: [v["rows"], v["columns"]] for k, v in records[n]["files"].items()}
        for n in PROBES
    }
    require(document_hash(layout) == LAYOUT, "trace layout changed")
    views, page = ab6_report.render(root, index, records)
    if create_view:
        _write_json(root / "views.json", views)
        with (root / "index.html").open("x", encoding="utf8") as out:
            out.write(page)
    require(read_json(root / "views.json") == views, "view mismatch")
    require((root / "index.html").read_text(encoding="utf8") == page, "HTML mismatch")
    return records


def run(root):
    hashes = sources()
    root.mkdir(parents=True, exist_ok=False)
    _write_json(root / "sources.json", hashes)
    index = [write(root, name, doi, hashes) for name, doi in ab_native.IDENTITIES]
    _write_json(root / "manifest.json", index)
    verify(root, create_view=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "verify"))
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    (run if args.action == "run" else verify)(args.root)
    print("AB6 verification passed")


if __name__ == "__main__":
    main()
