"""Check every trace of an independent rerun, or collect/compare standalone receipts.

Use PYTHONPATH=src:. from the patched checkout. The standalone 'liu' input
is the file produced by python -m benchmarks.track_e.liu --extended FILE.
The 'first' folder is the second independent run of the other three papers.
"""
import argparse
import hashlib
import json
from pathlib import Path

from oeal.ir import document_hash
from oeal.paper_source import read_json

ROOT = Path(__file__).resolve().parents[1]
PAPERS = ("zhang", "liu", "wang", "kahsay")


def summaries(record):
    runs = record["runs"]
    return dict(
        retained_sha256=document_hash({k: v["trace"] for k, v in runs.items()}),
        run_objects_sha256=document_hash(runs), run_count=len(runs),
        retained_rows=sum(len(v["trace"]["samples"]) for v in runs.values()),
        ticks=sum(v.get("ticks", 0) for v in runs.values()) or None,
        all_ticks_sha256={k: v["full_samples_f64le_sha256"] for k, v in runs.items()
                          if "full_samples_f64le_sha256" in v},
    )


def get_record(folder, name):
    proj = read_json(folder/name/"result.json")
    digest = proj["ledger_object_sha256"]
    record = read_json(folder/"ledger"/(digest+".json"))
    if document_hash(record) != digest or record["binding"] != name:
        raise ValueError("bad ledger or identity")
    return record


def first_receipt(first, liu):
    docs = {name: read_json(liu) if name == "liu" else get_record(first, name)
            for name in PAPERS}
    return dict(liu_standalone_sha256=hashlib.sha256(liu.read_bytes()).hexdigest(),
                runs={v["doi"]: summaries(v) for v in docs.values()})


def compare(folder, receipt):
    out = {}
    for name in PAPERS:
        record = get_record(folder, name)
        doi = record["doi"]
        current = summaries(record)
        witness = receipt["runs"][doi]
        if current != witness:
            bad = [k for k in current if current[k] != witness.get(k)]
            raise ValueError(f"{doi} differs from the first run in {bad}")
        if name == "liu" and (len(current["all_ticks_sha256"]) != 22
                              or current["ticks"] != 65_600_000):
            raise ValueError("incomplete Liu replay")
        out[doi] = dict(match=True, **current)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--first", type=Path, help="Other three projections from first run")
    parser.add_argument("--liu", type=Path, help="Standalone first full Liu file")
    parser.add_argument("--check", type=Path, help="A fresh integrated --extended output")
    args = parser.parse_args()
    if args.first and args.liu and not args.check:
        result = first_receipt(args.first, args.liu)
    elif args.check and not (args.first or args.liu):
        result = compare(args.check, read_json(ROOT/"logs/first-receipt.json"))
    else:
        parser.error("choose --first FOLDER --liu FILE or --check FOLDER")
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
