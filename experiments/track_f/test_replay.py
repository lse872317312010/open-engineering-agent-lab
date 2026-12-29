"""Offline acceptance boundaries for the four probes, the native ledger and the view."""

import csv
import json
import shutil
from unittest.mock import patch

import numpy as np
import pytest

from experiments.track_f import audit, report
from experiments.track_f.minimum import minimum_check
from experiments.track_f.replay import MODELS, replay
from oeal.ir import document_hash
from oeal.paper_source import read_json


@pytest.fixture(scope="module")
def batch(tmp_path_factory):
    path = tmp_path_factory.mktemp("track-f") / "replay"
    # Probes remain usable without Lean, with explicit status and no theorem claims.
    with patch.object(audit.shutil, "which", return_value=None):
        replay(path)
    return path


def test_complete_closed_scope_and_projection(batch):
    results = replay(batch, verify=True)
    assert [r["sample_count"] for r in results] == [2000, 102, 200, 6]
    assert len({r["doi"] for r in results}) == len(MODELS)
    for result in results:
        key = result["key"]
        digest = result["ledger_object_sha256"]
        body = read_json(batch / "ledger" / f"{digest}.json")
        view = read_json(batch / key / "view.json")
        assert document_hash(body) == digest == view["ledger_object_sha256"]
        assert result["scientific_acceptance"] == "not_evaluated"
        assert result["closed_loop_admission"] == "blocked"
        assert result["component_checks_passed"] and not result["registered_study"]
        assert result["lean_status"] == "not_run" and not result["lean_theorems"]
        nodes = {node["id"]: node for node in view["nodes"]}
        signals = {s["id"]: s for s in view["signals"]}
        assert len(signals) == sum(len(n["signals"]) for n in nodes.values())
        for signal in signals.values():
            assert signal["id"] in nodes[signal["node_id"]]["signals"]
            stream = body["streams"][signal["stream"]]
            col = stream["columns"].index(signal["column"])
            assert stream["units"][col] == signal["unit"]
            assert stream["origin"] == signal["origin"]
        for edge in view["edges"]:
            assert edge["signal"] in nodes[edge["source"]]["signals"]
            assert edge["unit"] == signals[edge["signal"]]["unit"]
        if key == "wrobel":
            assert len(body["streams"]["native_si"]["samples"]) == 201
            assert body["streams"]["native_si"]["origin"] == "test1_plant.csv"
        if key == "yan":
            assert all(s["epoch"] == "static operating point" for s in signals.values())
        if key in {"thermal", "sheng"}:
            assert all(s["epoch"] == "k+1" for s in signals.values() if "next_" in s["column"])


@pytest.mark.parametrize("what", [
    "source", "input", "ledger", "summary", "aux", "trace", "unit", "view", "code", "index",
])
def test_altered_evidence_rejected(batch, tmp_path, what):
    root = tmp_path / "results"
    shutil.copytree(batch, root)
    out = root / "sheng"
    if what in ("source", "input"):
        for name in ("source.md", "input.json"):
            shutil.copyfile(audit.HERE/"sheng"/name, tmp_path/name)
        path = tmp_path / ("source.md" if what == "source" else "input.json")
        path.write_bytes(path.read_bytes()+b"\n")
        with pytest.raises(ValueError, match="pinned scope"):
            audit.bound_inputs("sheng", tmp_path)
        return
    if what == "ledger":
        path = next((root/"ledger").iterdir())
        path.write_bytes(path.read_bytes()+b"\n")
    elif what == "summary":
        path = out / "result.json"
        result = read_json(path)
        result["scientific_acceptance"] = "passed"
        path.write_text(json.dumps(result))
    elif what in ("aux", "trace"):
        path = out / ("refinement.csv" if what == "aux" else "trace.csv")
        path.write_bytes(path.read_bytes()+b"\n")
    elif what in ("unit", "view"):
        path = out / "view.json"
        view = read_json(path)
        view["signals"][1]["unit" if what == "unit" else "epoch"] = "changed"
        path.write_text(json.dumps(view))
    elif what == "code":
        path = root / "provenance.json"
        provenance = read_json(path)
        provenance["code"].pop("src/oeal/refined_thermal.py")
        path.write_text(json.dumps(provenance))
    else:
        (root/"index.json").write_text("{}")
    with pytest.raises(ValueError):
        replay(root, verify=True)


@pytest.mark.parametrize(("key", "column", "replace", "error"), [
    ("wrobel", "time_s", "0.001", "clock"),
    ("wrobel", "bank3_ms_pu", "99", "observer reference"),
    ("wrobel", "load_pu", "0.75", "load boundary"),
    ("yan", "iq_a", "nan", "malformed"),
    ("yan", "within_fit_overlap", "1", "support"),
    ("yan", "torque_nm", "99", "torque"),
    ("yan", "id_a", "1", "motoring"),
    ("thermal", "cell_core_c", "71", "initial"),
    ("thermal", "cell_next_junction_c", "77", "discontinuity"),
    ("sheng", "winding_power_w", "0", "power"),
    ("sheng", "junction_eq4_next_c", "100", "energy"),
    ("sheng", "next_time_s", "1.0", "clock"),
])
def test_independent_numeric_recalculation(batch, tmp_path, key, column, replace, error):
    profile, _, inputs = audit.bound_inputs(key)
    impl = read_json(batch/key/"result.json")["implementation"]
    with (batch/key/"trace.csv").open(newline="") as stream:
        rows = list(csv.reader(stream))
    rows[1][rows[0].index(column)] = replace
    path = tmp_path / "modified.csv"
    with path.open("w", newline="") as stream:
        csv.writer(stream).writerows(rows)
    with pytest.raises(ValueError, match=error):
        audit.inspect_trace(key, path, profile, inputs, impl)
    impl["units"][column] = "wrong"
    with pytest.raises(ValueError, match="units"):
        audit.inspect_trace(key, batch/key/"trace.csv", profile, inputs, impl)


def test_no_lean_no_unverified_theorems_and_failed_axiom_audit(batch):
    with patch.object(audit.shutil, "which", return_value=None):
        with pytest.raises(ValueError, match="required"):
            replay(batch, verify=True, require_lean=True)
    names = sorted({"TrackF."+t for ts in audit.THEOREMS.values() for t in ts})
    reports = [f"'{n}' depends on axioms: [propext, Quot.sound]" for n in names]
    assert audit.check_axioms("\n".join(reports)) == names
    for bad in [reports[:-1], reports + reports[:1], reports + ["additional output"],
                [r.replace("propext", "sorryAx") for r in reports]]:
        with pytest.raises(ValueError):
            audit.check_axioms("\n".join(bad))


def test_single_doi_and_report_bytes(tmp_path):
    out = tmp_path / "one"
    with patch.object(audit.shutil, "which", return_value=None):
        [result] = replay(out, ["sheng"])
        report.build(out, ["sheng"])
        with pytest.raises(FileExistsError):
            replay(out, ["sheng"])
    with pytest.raises(FileExistsError):
        report.build(out, ["sheng"])
    page = (out/"index.html").read_text(encoding="utf-8")
    data = json.loads(page.split('id="data">')[1].split("</script>")[0])
    assert list(data["studies"]) == ["sheng"] and "function chart(" in page
    files = data["studies"]["sheng"]["files"]
    assert files["trace.csv"].encode() == (out/"sheng"/"trace.csv").read_bytes()
    assert json.loads(files["result.json"]) == result
    with pytest.raises(ValueError, match="outside"):
        replay(audit.HERE)
    with pytest.raises(ValueError, match="distinct"):
        replay(out, ["sheng", "sheng"])


def test_independent_cells_share_only_the_common_synthetic_prefix(batch):
    def load(key):
        return np.genfromtxt(batch/key/"trace.csv", delimiter=",", names=True)

    a, b = load("thermal"), load("sheng")
    # Held powers and sampled boundaries coincide on only the first two intervals.
    for node in ("winding", "core", "junction", "board"):
        for left, right in [(f"cell_next_{node}_c", f"{node}_rollout_next_c"),
                            (f"native_next_{node}_c", f"{node}_native_next_c")]:
            np.testing.assert_allclose(a[left][:2], b[right][:2], rtol=0, atol=1e-11)
    assert abs(a["cell_next_junction_c"][2]-b["junction_rollout_next_c"][2]) > 1


@pytest.mark.parametrize("key", ["thermal", "sheng"])
def test_sign_witness_limits(batch, tmp_path, key):
    case = audit.bound_inputs(key)[2]
    data = case["feature_excerpt" if key == "thermal" else "rounded_author_excerpt"]
    assert "rows" not in data and not (batch/key/"minimum.csv").exists()
    # Synthetic coldest-node control. Two states of one profile, no fitted model.
    fields = data["columns"]
    first, second = [0, 1]+[20]*(len(fields)-2), [1, 1]+[20]*(len(fields)-2)
    index = fields.index("pm_c" if key == "thermal" else "pm")
    first[index], second[index] = 19, 18
    source = {**data, "rows": [first, second]}
    synthetic = minimum_check(key, source, tmp_path)
    assert synthetic["cooling_pairs_beyond_display_rounding"] == 1
    assert synthetic["max_conditional_gap_lower_k"] == .99999
    for row in source["rows"]:
        row[fields.index("ambient_c" if key == "thermal" else "ambient")] = 0
    (tmp_path/"cold").mkdir()
    synthetic = minimum_check(key, source, tmp_path/"cold")
    assert not synthetic["eligible_coldest_pairs"] and not synthetic["max_conditional_gap_lower_k"]
