"""Read-only post-run verification of the A/B raw evidence and critical negative controls."""
import csv
import math
import re
import sys
from pathlib import Path

from benchmarks.ab_native import BASE, IDENTITIES, source_hashes
from benchmarks.paper_replay_evidence import digest
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_source import read_json

# Exact reviewed source inventories, not an open-ended compatibility rule.
# The second inventory changes only the CLI and adds a scoped confirmation
# dispatch. The combined native replay matches all 111 previous CSV bytes.
BASE_SOURCES = "e7cf52bc6f577c05d7168a942a1de5fbf01f37805cd016f6cba3cb906a889694"
REVIEWED_BASE_SOURCES = {
    BASE_SOURCES,
    "cc0494e01837dd4792169e7c32be671686e88215b103b89c8a1cde9ec767afa4",
    # Exact reviewed D2 CLI source inventory.
    "d4f450b61c9d364883952907ada58e577d712641c0175b6262c595a9ca3b4bb0",
    # Hu full-delay public benchmark on the D2 CLI inventory.
    "2ac90b364a0685af01d2dec39f59cd48f40c6024829c78ddc2e0ca8c4bda438f",
    # Native FOC duty/angle consistency gate; exact source inventory.
    "51071660f1dfbe400a4c46a26bd37eafac0acb508b6c171813c48dc885b2b473",
}


# Hash of {paper: {filename: [row_count, ordered_columns]}}. Excludes numeric bytes.
TRACE_LAYOUT = "29ccdb744b179b10c3913b79c9136ef48f8d9a4016dd411f1bb1f5360ee6f93f"


def check_index(index):
    if tuple((x["name"], x["doi"]) for x in index) != IDENTITIES:
        raise ValueError("unexpected paper identity or order")
    for x in index:
        if not re.fullmatch("[0-9a-f]{64}", x["ledger"]):
            raise ValueError("unsafe ledger id")


def check_csv(path, meta):
    if digest(path) != meta["sha256"]:
        raise ValueError(f"CSV digest mismatch: {path.name}")
    with path.open(encoding="utf8", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        header = next(rows, None)
        if not header or header != meta["columns"] or len(set(header)) != len(header):
            raise ValueError(f"CSV header mismatch: {path.name}")
        count = 0
        for count, row in enumerate(rows, 1):
            if len(row) != len(header):
                raise ValueError(f"CSV width mismatch: {path.name} row {count}")
        if type(meta["rows"]) is not int or count != meta["rows"] or not count:
            raise ValueError(f"CSV count mismatch: {path.name}")


def check_slots(rows, cohorts):
    for j, r in zip(range(2*cohorts), rows, strict=True):
        expected = (j//2, j%2, 2*(j//2), j)
        actual = tuple(int(r[k]) for k in ("cohort", "slot", "stage_half", "load_half"))
        if actual != expected or float(r["time_s"]) != j*25e-6:
            raise ValueError("load epoch mismatch")
        if r["applied_v"] != r["staged_v"]:
            raise ValueError("staged voltage mismatch")


def check_sources(sources):
    local = source_hashes()
    base = {k: v for k, v in local.items() if not k.startswith("benchmarks/ab_")}
    if sources != local or document_hash(base) not in REVIEWED_BASE_SOURCES:
        raise ValueError("source manifest mismatch")


def check_matched(folder, metrics):
    for branch in ("skip", "tie"):
        runs = []
        for resource, count in (("eager", 630), ("lazy", 279)):
            key = f"q_{resource}_{branch}"
            with (folder/(key+".csv")).open() as stream:
                rows = list(csv.DictReader(stream))
            if len(rows) != 90 or sum(int(r.pop("slope_calls")) for r in rows) != count:
                raise ValueError("unexpected slope call count")
            assert metrics[key]["slope_calls"] == count
            assert metrics[key]["max_reference_err_a"] < 1e-8
            assert sum(int(r["pairs"]) for r in rows) == (180 if branch == "skip" else 270)
            runs.append(rows)
        if runs[0] != runs[1]:
            raise ValueError("resource-only change altered trajectory")


def verify(root):
    if not __debug__:
        raise RuntimeError("assertions must be enabled")
    if root.is_symlink() or any(p.is_symlink() for p in root.rglob("*")):
        raise ValueError("linked evidence")
    index = read_json(root/"manifest.json")
    check_index(index)
    sources = read_json(root/"sources.json")
    check_sources(sources)
    layout = {}
    for item in index:
        name = item["name"]
        folder = root/name
        ledger = folder/"ledger"
        path = ledger/(item["ledger"]+".json")
        if set(ledger.iterdir()) != {path} or not path.is_file():
            raise ValueError("ledger inventory mismatch")
        d = read_json(path)
        assert record_ledger_object(ledger, d, verify_existing=True) == item["ledger"]
        assert d["doi"] == item["doi"] and d["scientific_acceptance"] == "not_evaluated"
        assert d["closed_loop_admission"] == "blocked" and d["base"] == BASE
        assert d["sources"] == sources
        assert len(d["files"]) == item["traces"] > 0
        if set(d["files"]) != {p.name for p in folder.iterdir() if p != ledger}:
            raise ValueError("trace inventory mismatch")
        layout[name] = {k: [v["rows"], v["columns"]] for k, v in d["files"].items()}
        for key, f in d["files"].items():
            if not re.fullmatch(r"[a-zA-Z0-9_-]+(?:\.[0-9]+)?\.csv", key):
                raise ValueError("unsafe CSV name")
            if not (folder/key).is_file():
                raise ValueError("missing CSV")
            check_csv(folder/key, f)
        m = d["metrics"]
        if name == "Fang":
            assert m["mfcc"]["min_gain"] > m["mfcc"]["threshold"]
            assert m["mfcc"]["cutoff_hz"] is None and 190 < m["pi"]["cutoff_hz"] < 205
            receipt = d["cli_receipt"]
            assert read_json(root/"cli/run/receipt.json") == receipt
            for file, field in (("sequence", "input_sequence"), ("model", "generated_model"),
                                ("source", "source_manifest")):
                assert document_hash(read_json(root/f"cli/{file}.json")) == receipt[field+"_sha256"]
            model = read_json(root/"cli/model.json")
            assert read_json(root/"cli/spec.json") == model["specification"]
            cli = root/"cli/run/trace.csv"
            with cli.open() as stream:
                header = next(csv.reader(stream))
            check_csv(cli, dict(sha256=receipt["trace_sha256"], rows=1200, columns=header))
        elif name == "Yuan":
            for speed in ("500", "-500"):
                clipped = m[speed+"_short"]
                assert m[speed+"_clear_post"]["clipped"] == 0 < m[speed+"_short_post"]["clipped"]
                assert clipped["max_current_gap_a"] < 1e-10 and clipped["max_memory_gap_v"] > 1
                assert clipped["hold_error_v"] < 1e-9 < clipped["wrong_tick_error_v"]
                assert clipped["frame_error_v"] < 1e-9 < clipped["missing_rotation_error_v"]
                assert m[speed+"_short_PI"]["replay_a"] < 1e-7
        elif name == "Hu":
            assert {k+".csv" for k in m} == set(d["files"])
            assert len(m)==14 and max(v["max_native_exact_a"] for v in m.values()) < 1e-7
            for key, v in m.items():
                if key.startswith("eq_"):
                    assert v["eq18_vs_24_v"] < 1e-9
                    assert (v["clipped"] > 0) == (key == "eq_clip")
                if v["mode"] != "PI":
                    assert v["max_u1_minus_u2_v"] > .01
                with (folder/(key+".csv")).open() as stream:
                    rows = list(csv.DictReader(stream))
                assert len(rows) == 160
                for k, row in enumerate(rows):
                    assert float(row["time_s"]) == k*v["period_s"]
                    for j in (0, 1):
                        if k == j == 0:
                            assert float(row["slot0_alpha_v"]) == float(row["u2_d_v"])
                            assert float(row["slot0_beta_v"]) == float(row["u2_q_v"])
                            continue
                        from_row = rows[k] if j else rows[k-1]
                        u = complex(float(from_row[f"u{2-j}_d_v"]),float(from_row[f"u{2-j}_q_v"]))
                        angle = math.tau*v["electrical_hz"]*(k+j/2)*v["period_s"]
                        ab = complex(float(row[f"slot{j}_alpha_v"]),float(row[f"slot{j}_beta_v"]))
                        assert abs(ab-u*complex(math.cos(angle),math.sin(angle))) < 1e-9
        elif name == "Wang":
            assert sum(x["status"]=="bounded" for x in m.values())==12
            assert all(v["status"]=="blocked_equilibrium" for v in m.values() if v["bus_v"]==48)
            assert sum(v.get("rejected_tick")==10 for v in m.values())==2
        elif name == "Lan":
            assert len(m["cases"])==8 and len(m["loops"])==10
            for x in m["cases"].values():
                assert abs(x["estimates"]["fir"]["table_delta_uH"])>.5
                assert x["sample_error_a"] < 2e-7
            assert all(x["radius"] < 1 and x["max_reference_error_a"] < 2e-7
                       for x in m["loops"].values())
        elif name == "Jiang":
            assert len(m["cases"])==16
            assert max(x["replay_error_a"] for x in m["cases"].values())<1e-6
            assert any(x["limited"] for x in m["cases"].values())
        elif name == "Huo":
            assert abs(m["cancel"]["mid_delta_vs_pi_a"]-20*(-math.expm1(-.01))) < 1e-12
            assert m["cancel"]["end_delta_vs_pi_a"] < 1e-12
            assert m["cancel_mismatch"]["end_delta_vs_pi_a"] > 1e-5
            assert all(m[f"missing_slot_{s}"]=="missing load slot" for s in (0,1))
            for mode in ("cancel", "pi", "axis", "literal", "cancel_mismatch", "pi_mismatch"):
                assert d["files"][mode+"_adc.csv"]["rows"] == 96
                assert d["files"][mode+"_instrument.csv"]["rows"] == 192
                with (folder/(mode+"_loads.csv")).open() as stream:
                    check_slots(csv.DictReader(stream), 96)
        elif name == "Dong":
            check_matched(folder, m)
            assert abs(m["equal_dwell_s"]-25.124997916722e-6) < 1e-14
            assert abs(m["q_a"]-2.74375231)<1e-7 and abs(m["single_abs_d_a"]-1.58410614)<1e-7
            assert m["full_skip"]["slope_calls"]==m["staged_skip"]["slope_calls"]==630
            assert m["lazy_exact"]["slope_calls"]==279
            with (folder/"pair.csv").open() as stream:
                pairs = list(csv.DictReader(stream))
            assert abs(float(pairs[0]["d_a"]))<1e-10 and abs(float(pairs[1]["d_a"]))>.007
            assert all(x["reachable"]=="False" for x in pairs if "outside" in x["case"])
            assert pairs[-4]["first_s"] != pairs[-2]["first_s"]
            with (folder/"threshold.csv").open() as stream:
                assert any(r["skip_requested"]!=r["skip_actual"] for r in csv.DictReader(stream))
    if document_hash(layout) != TRACE_LAYOUT:
        raise ValueError("unexpected CSV layout")
    for name, files in layout.items():
        print(name, len(files), "verified")


if __name__=="__main__":
    verify(Path(sys.argv[1]))
