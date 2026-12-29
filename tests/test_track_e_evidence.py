"""Current-tree negatives; original positive E bundle tests use the frozen historical lane."""
import unittest
from unittest.mock import patch

from jsonschema import ValidationError

from benchmarks.track_e import evidence
from oeal.studies import stream


class EvidenceTests(unittest.TestCase):
    def test_historical_provenance_rejects_new_core(self):
        # Historical evidence.py keeps its exact source digest. New native evidence
        # cannot silently reuse a reviewed old source identity.
        for name in evidence.PAPERS:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "pinned OEAL native"):
                evidence.provenance(name)

    def test_stream_gate(self):
        original = stream(["time_s", "speed_rad_s"], [[0., 1.], [.1, 2.]], "solver_samples")
        self.assertTrue(evidence._csv(original))
        for change in (dict(units=["s", "V"]), dict(columns=["time_s", "time_s"]),
                       dict(samples=[[.1, 0.], [.1, 0.]]), dict(samples=[[0., float("nan")]]),
                       dict(samples=[[0.]]), dict(sample_semantics="unreviewed")):
            with self.assertRaises((ValueError, ValidationError)):
                evidence._csv(original | change)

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
