"""Exact balanced-input observer check for 10.3390/app15105476. No gain fitting."""

import argparse
import csv
import hashlib
import io
import json
import re
import subprocess
from fractions import Fraction as F
from pathlib import Path

from benchmarks.track_e import evidence, wang
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json
from oeal.paper_source import read_json

HERE = Path(__file__).resolve().parent
HEAD = ["t_over_tau", "torque_nm", "fn_over_D", "h_tau_over_D", "drive_over_D",
        "plant_accel_over_D", "eq28_z2rate_over_D", "eq28_error_over_D",
        "eq29_z2rate_if_zero_over_D", "eq28_z2rate_if_z3_fn_over_D", "required_PI_over_D"]


def checked(ok, error):
    if not ok:
        raise ValueError(error)


def profile(r, held=False):
    if held or r >= 1:
        return F(1), F(0)
    if r <= 0:
        return F(0), F(0)
    return r*r*(3-2*r), 6*r*(1-r)


def rows(held):
    for k in range(-4, 9):
        r = F(k, 4)
        d, h = profile(r, held)
        checked(0 <= d <= 1 and 0 <= h <= F(3, 2), "rise bounds")
        torque = F("3.32")*d  # Table 1 gives only an illustrative amplitude.
        drive = -d
        required = drive-d
        # Replay the earlier Eq. 28+35 pointwise evaluator at the PI term required
        # to generate this drive. It need not be a realizable integral history.
        rates, command = wang._terms([0]*3, [0]*3, required, 0, 0, d)
        checked(command == drive and rates == (0, 0, 0), "printed law mismatch")
        yield list(map(str, [r, torque, d, h, drive, d+drive, rates[1], -d,
                            drive, d+d+drive, required]))


def proof():
    release = subprocess.check_output(["lean", "--version"], text=True).strip()
    checked(release.startswith("Lean (version 4.29.0,"), "Lean 4.29.0 required")
    raw = subprocess.check_output(["lean", "Observer.lean"], cwd=HERE, text=True,
                                  stderr=subprocess.STDOUT)
    reports = {}
    for line in raw.splitlines():
        m = re.fullmatch(r"'Observer\.(\w+)' depends on axioms: \[([^\]]*)\]", line)
        checked(m is not None and m[1] not in reports, "Lean output")
        deps = m[2].split(", ")
        checked(set(deps) <= {"propext", "Classical.choice", "Quot.sound"}, "axioms")
        reports[m[1]] = deps
    checked(set(reports) == {"cancelled", "distinct", "memory", "boundedRise", "beyondAnyBound"},
            "missing theorem")
    return dict(version=release, axioms=reports, scope="algebra and ordered-ring inequalities")


def export(folder, verify):
    origin = evidence.provenance("wang")
    lean = proof()
    if not verify:
        folder.mkdir(parents=True, exist_ok=False)
        (folder/"ledger").mkdir()
    cases = {}
    for name, held in (("constant", True), ("rise", False)):
        data = list(rows(held))
        buf = io.StringIO(newline="")
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerows([HEAD, *data])
        raw = buf.getvalue().encode()
        path = folder/f"{name}.csv"
        if verify:
            checked(path.read_bytes() == raw, "CSV mismatch")
        else:
            with path.open("xb") as file:
                file.write(raw)
        cases[name] = dict(rows=data, csv_sha256=hashlib.sha256(raw).hexdigest())
    result = dict(
        doi=wang.DOI, url=wang.URL, base=origin["base"], lean=lean,
        source_note_sha256=origin["transcription"]["source_sha256"],
        source_hashes={p: hashlib.sha256((HERE/p).read_bytes()).hexdigest()
                       for p in ["Observer.lean", "check.py"]},
        sha256_prior_adapter=origin["adapter_sha256"]["benchmarks/track_e/wang.py"],
        scope="Observer only. Prescribed balanced torque and disturbance. No closed-loop claim.",
        normalization="D=-b0*3.32 N m (angular acceleration), b0 nonzero, tau arbitrary positive. "
                      "Table 1 rated torque is a scale only. All CSV numbers are exact rationals.",
        conclusion="Eq. 28 with supplied fn and zero innovation admits a bandwidth-independent "
                   "unit normalized error. This excludes extending Eq. 30 uniformly to that "
                   "reading with x3=fn. Eq. 29 lacks the same equilibrium for the same input.",
        scientific_acceptance="not_evaluated", columns=HEAD, cases=cases,
    )
    digest = record_ledger_object(folder/"ledger", result, verify_existing=verify)
    summary = result | dict(ledger=digest, cases={k: dict(csv_sha256=v["csv_sha256"],
                                                         rows=len(v["rows"]))
                                                 for k,v in cases.items()})
    if verify:
        evidence._contents(folder, {"constant.csv", "rise.csv", "result.json", "ledger"})
        evidence._contents(folder/"ledger", {digest+".json"})
        checked(document_hash(summary) == document_hash(read_json(folder/"result.json")),
                "projection mismatch")
    else:
        _write_json(folder/"result.json", summary)
    return {"ledger":digest, "conclusion":result["conclusion"]}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args()
    print(json.dumps(export(args.output, args.verify)))
