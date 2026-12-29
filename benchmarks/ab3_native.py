"""Replay or verify the scoped A/B increment. No network and no R2 simulations."""

import argparse
import re
from pathlib import Path

from benchmarks import ab3_dong as dong
from benchmarks import ab3_gates as gates
from benchmarks import ab3_hu as hu
from benchmarks import ab3_report, ab3_verify, ab_native, ab_verify
from benchmarks.paper_replay_evidence import digest
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json
from oeal.paper_source import ingest_source, read_json

R2_INDEX = "91e98e88c7e04ed12846ce1ca7a1df0d2701a0be1949bfbcdb308ec876132f15"
R2_SOURCE = "e649621e6d240e982967338b2fd85301f80f59a938c44b4167b5591bd1d84098"
BASES = {
    "e7cf52bc6f577c05d7168a942a1de5fbf01f37805cd016f6cba3cb906a889694",
    "cc0494e01837dd4792169e7c32be671686e88215b103b89c8a1cde9ec767afa4",
    # Exact reviewed D2 CLI source inventory.
    "d4f450b61c9d364883952907ada58e577d712641c0175b6262c595a9ca3b4bb0",
    # Hu full-delay public benchmark on the D2 CLI inventory.
    "2ac90b364a0685af01d2dec39f59cd48f40c6024829c78ddc2e0ca8c4bda438f",
    # Native FOC duty/angle consistency gate; exact source inventory.
    "51071660f1dfbe400a4c46a26bd37eafac0acb508b6c171813c48dc885b2b473",
}
R2_RUNNERS = {
    "1bf5d8b0953e0cbb7bec740bffbd77e3d5ccf54338146cc0d198df9962a2c193",
    "2f8cf30ec20fe71dac5461b8828e974f3babe20edf73767ee8f75376fcc85559",
}
NOTES = "docs/ab3-replay.md"
EXTRA = (
    NOTES,
    "tests/test_ab_native.py",
    "tests/test_ab3_native.py",
    "src/oeal/__init__.py",
    "src/oeal/paper_source.py",
    "src/oeal/experiments.py",
    "src/oeal/joint_io.py",
    *(
        f"benchmarks/ab3_{module}.py"
        for module in ("dong", "hu", "gates", "report", "native", "verify")
    ),
)
READ = {
    "Fang": r"mfcc_-?1",
    "Yuan": r"-?500_(clear|short)_(post|junction)",
    "Wang": r"(50|200)Hz_400V_(PI|RST2)_L1\.0",
    "Lan": r"m[12]_[12]00us_-?750",
    "Huo": "pi_loads",
    "Jiang": r"(nominal|mismatch)_-?370rpm_(pi|disk)",
}
COUNTS = dict(Fang=2, Yuan=8, Wang=4, Lan=8, Huo=1, Jiang=8)


def sources():
    base = ab_native.source_hashes()
    ab_verify.check_sources(base)
    # The R2 verifier itself, like this verifier, is bound byte-for-byte in
    # every new ledger. Never replace its own independently maintained allowlist.
    oeal = {k: v for k, v in base.items() if not k.startswith("benchmarks/ab_")}
    runners = {k: v for k, v in base.items() if k not in oeal and k != "benchmarks/ab_verify.py"}
    if document_hash(oeal) not in BASES or document_hash(runners) not in R2_RUNNERS:
        raise ValueError("requires verified R2 or its import-only compatibility change")
    return base | {name: digest(ab_native.ROOT / name) for name in EXTRA}


def no_links(root):
    if not root.is_dir() or root.is_symlink() or any(p.is_symlink() for p in root.rglob("*")):
        raise ValueError("missing or linked evidence")


def inputs(root):
    """Accept either the frozen subset in the bundle or the full R2 replay."""
    no_links(root)
    r2 = root / "r2"
    index = read_json(r2 / "manifest.json")
    ab_verify.check_index(index)
    original = read_json(r2 / "sources.json")
    if document_hash(index) != R2_INDEX or document_hash(original) != R2_SOURCE:
        raise ValueError("wrong R2 seed")
    refs = {}
    for item in index:
        name = item["name"]
        refs[name] = item["ledger"]
        if name not in READ:
            continue
        ledger = r2 / name / "ledger"
        obj = read_json(ledger / (item["ledger"] + ".json"))
        if (
            record_ledger_object(ledger, obj, verify_existing=True) != item["ledger"]
            or obj["sources"] != original
            or obj["doi"] != item["doi"]
        ):
            raise ValueError("wrong R2 ledger")
        files = {k: v for k, v in obj["files"].items() if re.fullmatch(READ[name] + r"\.csv", k)}
        if len(files) != COUNTS[name]:
            raise ValueError("R2 sample set mismatch")
        for key, meta in files.items():
            ab_verify.check_csv(r2 / name / key, meta)
    dong.archived(root / "diagnosis")
    return refs


def run(seed, output):
    refs = inputs(seed)
    hashes = sources()
    notes = ingest_source(
        ab_native.ROOT / NOTES, citation=ab_native.IDENTITIES[2][1], source_kind="transcription"
    )
    output.mkdir(parents=True, exist_ok=False)
    _write_json(output / "sources.json", hashes)
    index = []
    for name, doi in ab_native.IDENTITIES:
        if name == "Hu":
            item = hu.run()
            item["source_notes_sha256"] = notes["source_sha256"]
        elif name == "Dong":
            item = dong.run(seed / "diagnosis")
        else:
            item = getattr(gates, name.lower())(seed / "r2" / name)
        item.update(doi=doi, r2_ledger=refs[name], round="AB3", protocol=NOTES)
        index.append(ab_native.export(output, name, item, hashes))
    _write_json(output / "manifest.json", index)
    records = verify(seed, output, rendered=False)
    ab3_report.write(output, index, records)
    verify(seed, output)


def verify(seed, output, *, rendered=True):
    no_links(output)
    refs = inputs(seed)
    hashes = read_json(output / "sources.json")
    if hashes != sources():
        raise ValueError("source digest mismatch")
    index = read_json(output / "manifest.json")
    ab_verify.check_index(index)
    names = {i["name"] for i in index}
    expected = names | {"sources.json", "manifest.json"}
    if rendered:
        expected.update(("index.html", "views.json"))
    if {p.name for p in output.iterdir()} != expected:
        raise ValueError("output inventory")
    records, layout = {}, {}
    for entry in index:
        name = entry["name"]
        folder = output / name
        ledger = folder / "ledger"
        path = ledger / (entry["ledger"] + ".json")
        if set(ledger.iterdir()) != {path}:
            raise ValueError("ledger inventory")
        rec = records[name] = read_json(path)
        if (
            record_ledger_object(ledger, rec, verify_existing=True) != entry["ledger"]
            or rec["doi"] != entry["doi"]
            or rec["sources"] != hashes
            or rec["r2_ledger"] != refs[name]
            or rec["base"] != ab_native.BASE
            or rec["round"] != "AB3"
            or rec["protocol"] != NOTES
            or rec["closed_loop_admission"] != "blocked"
            or rec["evidence_level"] != "model_simulated"
            or rec["scientific_acceptance"] != "not_evaluated"
        ):
            raise ValueError("record scope mismatch")
        files = rec["files"]
        if len(files) != entry["traces"] or {p.name for p in folder.iterdir()} != set(files) | {
            "ledger"
        }:
            raise ValueError("trace inventory")
        layout[name] = {k: [v["rows"], v["columns"]] for k, v in files.items()}
        for key, meta in files.items():
            if not re.fullmatch(r"[A-Za-z0-9_-]+\.csv", key):
                raise ValueError("unsafe trace name")
            ab_verify.check_csv(folder / key, meta)
        ab3_verify.check(name, folder, rec, seed)
    if document_hash(layout) != ab3_verify.LAYOUT:
        raise ValueError(f"unexpected trace layout {document_hash(layout)}")
    if rendered:
        ab3_report.verify(output, index, records)
        print(sum(i["traces"] for i in index), "CSVs in eight ledgers verified")
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("run", "verify"))
    parser.add_argument("seed", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    (run if args.command == "run" else verify)(args.seed, args.output)
