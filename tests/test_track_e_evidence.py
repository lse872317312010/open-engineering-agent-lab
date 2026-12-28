"""Exercise source, stream, view and ledger bindings without launching the long replay."""

import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from jsonschema import ValidationError

from benchmarks.track_e import evidence
from oeal.paper_source import read_json
from oeal.studies import stream


class EvidenceTests(unittest.TestCase):
    def test_pinned_transcriptions(self):
        for name in evidence.PAPERS:
            source = evidence.provenance(name)
            self.assertEqual(source["transcription"]["source_kind"], "transcription")
            self.assertTrue(source["section_anchors"])
        with patch.dict(evidence.NOTES, wang="0"*64), self.assertRaisesRegex(ValueError, "note"):
            evidence.execute("wang")
        with patch.object(evidence, "NATIVE_HASH", "0"*64), self.assertRaisesRegex(ValueError,
                                                                                   "native"):
            evidence.provenance("zhang")

    def test_stream_gate(self):
        original = stream(["time_s", "speed_rad_s"], [[0., 1.], [.1, 2.]], "solver_samples")
        self.assertTrue(evidence._csv(original))
        for change in (dict(units=["s", "V"]), dict(columns=["time_s", "time_s"]),
                       dict(samples=[[.1, 0.], [.1, 0.]]), dict(samples=[[0., float("nan")]]),
                       dict(samples=[[0.]]), dict(sample_semantics="unreviewed")):
            with self.assertRaises((ValueError, ValidationError)):
                evidence._csv(original | change)

    def test_ledger_projection_and_tampering(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)/"evidence"
            index = evidence.replay(out, ["wang"])
            self.assertEqual(evidence.verify_bundle(out), index)
            item = index[evidence.wang.DOI]
            self.assertEqual(item["stored_rows"], 1264)
            with self.assertRaises(FileExistsError):
                evidence.replay(out, ["wang"])
            path = out/item["result"]
            result = read_json(path)
            self.assertEqual(result["scientific_acceptance"], "not_evaluated")
            self.assertEqual(result["lean"]["status"], "not_run")
            ids = {s["id"]: s for s in result["view"]["signals"]}
            for edge in result["view"]["edges"]:
                self.assertEqual(ids[edge["signal"]]["node_id"], edge["source"])
                self.assertEqual(ids[edge["signal"]]["unit"], edge["unit"])
            ledger = out/"ledger"/(item["ledger_object_sha256"]+".json")
            for file in (out/"wang/encoder.csv", path, ledger, out/"results.json"):
                original = file.read_bytes()
                file.write_bytes(original + b" ")
                with self.assertRaises(ValueError):
                    evidence.verify_bundle(out)
                file.write_bytes(original)
            (out/"wang/untracked.csv").write_text("not in ledger")
            with self.assertRaisesRegex(ValueError, "bundle entry"):
                evidence.verify_bundle(out)
            record = read_json(ledger)
            record["evidence_level"] = "measured"
            with self.assertRaisesRegex(ValueError, "scope"):
                evidence.project(out, record, verify=True)
            bad = copy.deepcopy(record)
            bad["nodes"][0]["parent"] = bad["nodes"][0]["id"]
            with self.assertRaisesRegex(ValueError, "hierarchy"):
                evidence._view(bad)
            bad = copy.deepcopy(record)
            bad["targets"]["iq_a"] = ["missing"]
            with self.assertRaisesRegex(ValueError, "consumer"):
                evidence._view(bad)
            bad["targets"]["ghost_a"] = ["joint"]
            with self.assertRaisesRegex(ValueError, "unmatched graph"):
                evidence._view(bad)

    def test_observer_bypass_is_not_a_measured_zero(self):
        record = evidence.execute("liu")
        graph = evidence._view(record)
        signals = {s["id"]: s for s in graph["signals"]}
        inactive = signals["t1_cta.rho_hat_rad_s2"]
        self.assertEqual(inactive["status"], "unrecorded")
        self.assertIsNone(inactive["column"])
        self.assertEqual(signals["t1_modified.rho_hat_rad_s2"]["status"], "recorded")
        self.assertIn("pre-update", signals["t1_modified.rho_hat_rad_s2"]["epoch"])
        self.assertIn("held", signals["t1_modified.beta_v"]["epoch"])
        raw = record["runs"]["t1_cta"]["trace"]
        raw["samples"][1][raw["columns"].index("rho_hat_rad_s2")] = 1
        with self.assertRaisesRegex(ValueError, "bypassed observer"):
            evidence._view(record)

    def test_lean_audit_rejects_missing_duplicate_or_extra_axioms(self):
        release = "Lean (version 4.29.0, mock)"
        lines = [f"'TrackE.{key}' does not depend on any axioms\n"
                 for group in evidence.PROOFS.values() for key in group]
        valid = "".join(lines)
        for invalid in (valid + lines[0], "".join(lines[1:]),
                        valid.replace("does not depend on any axioms", "depends on axioms: [bad]")):
            with patch.object(evidence.subprocess, "check_output", side_effect=[release, invalid]):
                with self.assertRaises(ValueError):
                    evidence.lean_audit()
