"""Independent OEAL CLI readback of the generated fixed-clock observers and error models."""

import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.track_f.audit import HERE, ROOT, bound_inputs, check_checkout, sha
from oeal.paper_source import read_json


def _cli(*args):
    subprocess.run([sys.executable, "-m", "oeal", *args], cwd=ROOT, check=True,
                   stdout=subprocess.PIPE, text=True)


def _same(a, b):
    if a.read_bytes() != b.read_bytes():
        raise ValueError(f"CLI produced a different {b.name}")
    return sha(a)


def _write(path, doc):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(doc, stream, ensure_ascii=False, allow_nan=False)


def verify(root: Path):
    check_checkout()
    profile, _, inputs = bound_inputs("wrobel")
    paper, stored = HERE/"wrobel"/"source.md", root.resolve()/"wrobel"
    results = {}
    with TemporaryDirectory() as base:
        temp = Path(base)
        source = temp/"source.json"
        _cli("paper-ingest", paper, "--source-kind", "transcription",
             "--citation", profile["doi"], "--output", source)
        results["source_file_sha256"] = _same(source, stored/"source.json")
        for prefix in ("test1", "stand_simulation"):
            for error in (False, True):
                name = prefix+("_error" if error else "")
                document = stored/f"{name}_model.json"
                sequence = stored/f"{prefix}_inputs.json"
                spec, model, out = temp/f"{name}_spec.json", temp/f"{name}_model.json", temp/name
                _write(spec, read_json(document)["specification"])
                args = ("--source", source, "--paper", paper)
                _cli("generate-algorithm", spec, *args, "--output", model)
                check = {"model_sha256": _same(model, document)}
                if error:
                    sequence = temp/f"{name}_inputs.json"
                    case = inputs[prefix]
                    path = stored/("trace.csv" if prefix == "test1" else "stand_errors.csv")
                    with path.open(encoding="utf-8", newline="") as f:
                        bank = list(csv.DictReader(f))
                    changes = [{"jump": 0} for _ in bank]
                    if "fig4_reading" in case:
                        step = case["fig4_reading"]
                        boundary = round(step["jump_s"]/inputs["period_s"])
                        changes[boundary-1]["jump"] = step["post_load_pu"]-case["initial_pu"][3]
                    _write(sequence, {"inputs": changes})
                _cli("run-algorithm", model, *args, "--sequence", sequence, "--output", out)
                receipt, trace = out/"receipt.json", out/"trace.csv"
                check["receipt"] = read_json(receipt)
                if not error:
                    check["trace_sha256"] = _same(trace, stored/f"{prefix}_observer.csv")
                    check["receipt_sha256"] = _same(receipt, stored/f"{prefix}_receipt.json")
                else:
                    with trace.open(encoding="utf-8", newline="") as f:
                        replay = list(csv.DictReader(f))
                    fields = ("w1", "w2", "ms", "ml")
                    mismatch = max(
                        abs(float(a["single_"+s+"_pu"]) - float(b["state_before."+s]))
                        for a, b in zip(bank, replay, strict=True) for s in fields
                    )
                    if mismatch > 1e-12:
                        raise ValueError("CLI disagrees with bank trace")
                    check["max_state_mismatch_pu"] = mismatch
                results[name] = check
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="existing replay directory containing wrobel")
    args = parser.parse_args()
    print(json.dumps(check_checkout()), file=sys.stderr)
    print(json.dumps(verify(args.output), indent=2))
