"""Run or verify Liu's synthetic closed-loop experiment from the OEAL root."""
import argparse
import hashlib
from pathlib import Path

import liu_loop as loop

from benchmarks.track_e import evidence, liu
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json


def export(folder, verify=False):
    if verify:
        index = evidence.verify_bundle(folder)
        row = index[liu.DOI]
        digest = row["ledger_object_sha256"]
        doc = read_json(folder/"ledger"/(digest+".json"))
        rebuilt = loop.record(doc["runs"])
        loop.require(document_hash(rebuilt) == digest, "re-audited document differs")
        loop.require(read_json(folder/"manifest.json")["source_pin"] == loop.provenance(),
                     "synthetic base differs")
    else:
        loop.require(not folder.exists(), "use a new output directory")
        doc = loop.record()
        folder.mkdir(parents=True)
        (folder/"ledger").mkdir()
        digest = record_ledger_object(folder/"ledger", doc)
        index = {liu.DOI: evidence.project(folder, doc)}
        _write_json(folder/"results.json", index)
        _write_json(folder/"manifest.json", dict(
            bindings=["liu"], base=evidence.BASE, source_pin=doc["source_pin"],
            index_sha256=hashlib.sha256((folder/"results.json").read_bytes()).hexdigest()))
        loop.require(evidence.verify_bundle(folder) == index, "projection round trip")
    print(liu.DOI, digest)
    for key, run in sorted(doc["runs"].items()):
        m = run["metrics"]
        print(key, "peak_deg", m["peak_abs_tracking_deg"], "tail_deg", m["tail_max_abs_error_deg"],
              "current_ticks", m["current_limited_ticks"], "voltage_ticks",
              m["voltage_limited_ticks"])
    return digest


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args()
    export(args.output, args.verify)
