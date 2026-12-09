"""Check native units, coordinate conventions and integrity of the frozen FEM evidence."""

import hashlib
import json
import math
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import p9_tracking_field_witness as fw


def test_native_query_stack_and_zero_sequence():
    query = """mi_modifyboundprop("bc_ag2",10,25)
mi_modifycircprop("Circs0",1,0.25)
mi_modifycircprop("Circs1",1,-0.20)
mi_modifycircprop("Circs2",1,-0.05)
torque=mo_blockintegral(22)"""
    line = "OEAL .25 -.20 -.05 2 1 -.5 -.02 0 0 19000 36000 1"
    theta = math.radians(2.5)
    phases = [0.25, -0.20, -0.05]
    flux, torque, nodes, elements = fw.parse_native(query, line, theta, phases)
    assert flux == pytest.approx([0.1, 0.05, -0.025])
    assert torque == pytest.approx(-0.001) and nodes == 19000 and elements == 36000
    with pytest.raises(ValueError, match="query disagree"):
        fw.parse_native(query, line, 4 * theta, phases)
    with pytest.raises(ValueError, match="depth"):
        fw.parse_native(query, line[:-1] + ".05", theta, phases)


def test_all_archived_excitations_and_solver_records_are_bound_to_exact_input():
    assert fw.digest(fw.EVIDENCE) == fw.EVIDENCE_SHA
    with zipfile.ZipFile(fw.EVIDENCE) as z:
        m = json.loads(z.read("manifest.json"))
        assert len(m["points"]) == 8
        assert {p["tick"] for p in m["points"]} == {240, 600}
        assert set(p["case"] for p in m["points"]) == {
            p["key"] for p in fw.planned_cases() if p["partition"] == "held_out"
        }
        assert (
            hashlib.sha256(z.read("grid0-open/" + fw.MODEL_FILE)).hexdigest() == fw.MODELS[fw.GRID]
        )
        for p in m["points"]:
            for name, key in (
                ("query.lua", "native_query_sha256"),
                ("last-solver.log", "native_log_sha256"),
            ):
                assert hashlib.sha256(z.read(p["folder"] + "/" + name)).hexdigest() == p[key]
            assert len(bytes.fromhex(p["native_solution_sha256"])) == 32
            assert np.isfinite(float(p["tick"]) * 0.05)
