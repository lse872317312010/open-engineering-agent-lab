"""Pinned source and scoped replay indexes never grant scientific acceptance."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

from benchmarks.paper_inventory import CLASSIC_ROSTER, SUPPLEMENTAL, classic_inventory, inventory


class TestPaperInventory(unittest.TestCase):
    def test_classic_model_coverage(self):
        rows, summary = classic_inventory()
        self.assertEqual(len(rows), 36)
        self.assertEqual(summary["exact_sources"] + summary["source_pending"], 36)
        self.assertGreaterEqual(summary["specs"], summary["scoped_model_papers"])
        self.assertEqual(summary["full_scientific_acceptance"], 0)
        self.assertEqual(summary["hardware_acceptance"], 0)
        for row in rows:
            if row["source_status"] == "exact_source_pending":
                self.assertFalse(row["model_specs"])

    def test_blocked_and_duplicate_specs_rejected(self):
        original = json.loads(CLASSIC_ROSTER.read_text())
        populated = next(r for r in original["rows"] if r["model_specs"])
        for label in ("blocked_model", "duplicate", "claim", "publication", "roster_identity"):
            document = copy.deepcopy(original)
            rows = document["rows"]
            if label == "blocked_model":
                row = next(r for r in rows if r["source_status"] == "exact_source_pending")
                row["model_specs"] = populated["model_specs"]
            elif label == "duplicate":
                row = next(r for r in rows if r["model_specs"])
                row["model_specs"] *= 2
            elif label == "publication":
                rows[0]["publication_gate"] = "paper_matched"
            elif label == "roster_identity":
                rows[0]["id"] = "1.9"
            else:
                rows[0]["scientific_acceptance"] = "passed"
            with tempfile.TemporaryDirectory() as folder:
                p = Path(folder) / "roster.json"
                p.write_text(json.dumps(document))
                with self.subTest(label=label), self.assertRaises(ValueError):
                    classic_inventory(p)

    def test_fixed_followups_do_not_change_four_gates(self):
        rows, summary = inventory()
        self.assertEqual(summary["fixed"], 24)
        for row in rows:
            if row["doi"] in SUPPLEMENTAL:
                self.assertTrue(row["command"])
                self.assertTrue(row["supplemental_evidence"].endswith(".json"))
                self.assertEqual(row["scientific_acceptance"], "not_evaluated")
                self.assertTrue(row["next_gate"])
            else:
                self.assertEqual(row["supplemental_command"], "")
