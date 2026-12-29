"""Independent invariants for the native experiment wrapper. No author weights or data."""

import csv
import json
from unittest.mock import patch

import pytest

from experiments.track_f.audit import check_checkout, sha
from experiments.track_f.followup import audit, dataset, existing, recheck, replay, view
from experiments.track_f.followup.thermal import model as thermal
from oeal.ir import document_hash
from oeal.paper_source import read_json


def test_dataset_unverified_even_for_matching_secondary_hash(tmp_path, monkeypatch):
    info = dataset.receipt()
    assert info["status"] == "blocked"
    assert info["compared_local_file"] is None
    assert info["pointer"]["csv_sha256"] == info["third_party_script"]["csv_sha256"]
    path = tmp_path/"synthetic"
    path.write_bytes(b"\xff\xfe" * 20)
    assert not dataset.receipt(path)["compared_local_file"]["matches_secondary_csv"]
    monkeypatch.setattr(dataset, "CSV", sha(path))
    monkeypatch.setattr(dataset, "SIZE", path.stat().st_size)
    r = dataset.receipt(path)
    assert r["compared_local_file"]["matches_secondary_csv"]
    assert r["status"] == "blocked"
    assert not (r["exact_version_verified"] or r["exact_license_verified"]
                or r["official_bytes_verified"] or r["redistributed"])
    alias = tmp_path/"alias"
    alias.symlink_to(path)
    with pytest.raises(ValueError, match="ordinary"):
        dataset.receipt(alias)


@pytest.mark.parametrize("key", audit.KEYS)
def test_lean_status_must_have_evidence(key):
    profile = audit.load_profile(key)[0]
    with patch.object(audit.shutil, "which", return_value=None):
        missing = audit.audit_proof(key)
        audit.verify_proof(profile, missing)
        with pytest.raises(ValueError, match="required"):
            audit.audit_proof(key, True)
    with pytest.raises(ValueError, match="claims"):
        audit.verify_proof(profile, missing | {"theorems": profile["theorems"]})
    # An untrusted stdout cannot introduce a new axiom or claim missing names.
    fake = missing | {"status": "checked", "theorems": profile["theorems"],
                      "version": "Lean (version 4.29.0, diagnostic)",
                      "stdout": "'other' depends on axioms: [sorryAx]"}
    with pytest.raises(ValueError, match="axiom"):
        audit.verify_proof(profile, fake)
    with pytest.raises(ValueError, match="list"):
        audit.verify_proof(profile, fake | {"stdout": "'other' does not depend on any axioms"})


@pytest.mark.parametrize(("key", "column", "epoch"), [
    ("thermal", "torch_pre_core_c", "k"), ("thermal", "torch_next_pre_core_c", "k+1"),
    ("thermal", "matlab_post_junction_c", "k+1"), ("thermal", "target_row", "k+1"),
    ("yan", "wrong_tick_error_a", "interval ending at k"), ("yan", "voltage_limited", "k"),
    ("sheng", "copper_j", "window k"), ("sheng", "native_junction_c", "k+1"),
    ("sheng", "case_start_c", "k"), ("wrobel", "stale_ml_pu", "k"),
])
def test_clock(key, column, epoch):
    assert view.epoch(key, column) == epoch


def test_reject_silent_input_and_clock_changes(tmp_path):
    packet = thermal.run(tmp_path)
    profile = audit.load_profile("thermal")[0]
    raw = audit.streams("thermal", tmp_path, profile, packet)
    assert raw["native"]["origin"] == "native_alignment.csv"
    assert len(raw["native_si"]["samples"]) == 200
    assert recheck.verify("thermal", tmp_path, packet)["epoch_pairs"] == 801
    for changed in (packet | {"scope": ""}, packet | {"checks": {}},
                    packet | {"native_trace": "trace.csv"},
                    packet | {"native_units": packet["native_units"] | {"ambient_c": "K"}}):
        with pytest.raises(ValueError):
            audit.streams("thermal", tmp_path, profile, changed)
    path = tmp_path/packet["native_trace"]
    with path.open(newline="") as stream:
        rows = list(csv.reader(stream))
    for name, err in (("time_s", "timebase"), ("next_time_s", "clock"),
                      ("target_row", "target"), ("native_case_c", "boundary"),
                      ("power_sink_w", "power"), ("blind_post_core_c", "blind")):
        i = rows[0].index(name)
        old, rows[12][i] = rows[12][i], "-32"
        with path.open("w", newline="") as stream:
            csv.writer(stream).writerows(rows)
        with pytest.raises(ValueError, match=err):
            recheck.verify("thermal", tmp_path, packet)
        rows[12][i] = old


def test_refuse_extra_files_or_links(tmp_path):
    with pytest.raises(FileExistsError):
        replay.replay(tmp_path)
    (tmp_path/"manifest.json").write_text("{}")
    (tmp_path/"extra").write_text("untracked")
    with pytest.raises(ValueError, match="inventory"):
        replay.replay(tmp_path, verify=True)
    (tmp_path/"link").symlink_to(tmp_path/"extra")
    with pytest.raises(ValueError, match="symlink"):
        replay._tree(tmp_path)


def test_current_producer_and_summary_cannot_be_relabelled(tmp_path):
    root = tmp_path/"probe"
    with patch.object(audit.shutil, "which", return_value=None):
        replay.baseline(root, ("sheng",))
    path = root/"provenance.json"
    saved = path.read_bytes()
    doc = read_json(path)
    receipt = check_checkout()
    assert doc["checkout"] == receipt and doc["base_commit"] == receipt["evidence_base"]
    for key, value in (("actual_head", "0"*40), ("evidence_base", "1"*40),
                       ("gate_sha256", "2"*64), ("runtime_adapter_sha256", "3"*64)):
        path.write_text(json.dumps(doc | {"checkout": receipt | {key: value}}))
        with pytest.raises(ValueError, match="producer|code changed"):
            replay.baseline(root, ("sheng",), verify=True)
    path.write_bytes(saved)
    path = root/"sheng/result.json"
    path.write_text(json.dumps(read_json(path) | {"scientific_acceptance": "accepted"}))
    with pytest.raises(ValueError, match="summary"):
        replay.baseline(root, ("sheng",), verify=True)


def test_whole_native_experiment(tmp_path):
    has_benchmark = check_checkout()["synthetic_benchmark"]
    # Real native adapters, actual ledgers, no Lean required for the negative control.
    root = tmp_path/"native"
    with patch.object(audit.shutil, "which", return_value=None):
        rows = replay.replay(root)
    index = read_json(root/"index.json")["by_doi"]
    assert len(rows) == len(index) == 4
    assert [r["native_sample_count"] for r in rows] == [6000, 3618, 200, 8]
    assert replay._tree(root) == read_json(root/"manifest.json")
    for r in rows:
        assert r["component_checks_passed"] and not r["registered_study"]
        assert r["closed_loop_admission"] == "blocked"
        assert r["scientific_acceptance"] == "not_evaluated"
        assert r["lean_status"] == "not_run" and not r["lean_theorems"]
        entry = index[r["doi"]]
        assert sha(root/entry["native_csv"]) == entry["native_trace_sha256"]
        obj = read_json(root/entry["ledger"])
        v = read_json(root/r["key"]/"view.json")
        assert document_hash(obj) == v["ledger_object_sha256"] == r["ledger_object_sha256"]
        assert document_hash(obj["streams"]) == v["raw_sha256"]
        assert (root/entry["html"]).is_file()
        for field in v["signals"]:
            stream = obj["streams"][field["stream"]]
            i = stream["columns"].index(field["column"])
            assert stream["units"][i] == field["unit"] and stream["origin"] == field["origin"]
        related = entry["existing_synthetic"]
        if has_benchmark:
            assert sha(root/"existing"/related["csv"]) == related["trace_sha256"]
            assert document_hash(read_json(root/"existing"/related["ledger"])) == (
                related["ledger_object_sha256"])
        else:
            assert related is None and not (root/"existing").exists()
    if has_benchmark:
        assert rows[2]["existing_synthetic"] == rows[3]["existing_synthetic"]
        assert len(read_json(root/"existing/index.json")["studies"]) == len(existing.CASES)
    (root/"yan/index.html").write_text("altered")
    with pytest.raises(ValueError, match="inventory"):
        replay.replay(root, verify=True)
