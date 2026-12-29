"""Pinned source and scoped replay indexes never grant scientific acceptance."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

from benchmarks.classic_paper_components import load
from benchmarks.paper_inventory import (
    CLASSIC_ROSTER,
    FOLLOWUP_LEDGER,
    SUPPLEMENTAL,
    classic_inventory,
    fixed_followups,
    generate_classic,
    inventory,
)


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
                # Gier already requires external, explicit supplemental file paths.
                self.assertTrue(row["command"])
                self.assertTrue(row["supplemental_evidence"].endswith(".json"))
                self.assertEqual(row["scientific_acceptance"], "not_evaluated")
                self.assertTrue(row["next_gate"])
            else:
                self.assertEqual(row["supplemental_command"], "")

    def test_generate_one_paper_uses_same_compiler_no_scientific_claim(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "katz"
            receipt = generate_classic("8.3", path)
            self.assertEqual(receipt["native_run"], "not_executed")
            self.assertEqual(receipt["scientific_acceptance"], "not_evaluated")
            self.assertEqual(set(receipt["generated_models"]), {"katz_new.json", "katz_old.json"})
            for name in ("katz_new", "katz_old"):
                self.assertEqual(
                    (path / f"{name}.json").read_text(),
                    json.dumps(load(name).description, indent=2) + "\n",
                )
            blocked = Path(folder) / "blocked"
            with self.assertRaises(ValueError):
                generate_classic("1.1", blocked)
            self.assertFalse(blocked.exists())

    def test_followups_keep_distinct_receipts_and_never_admit(self):
        rows, summary = inventory()
        self.assertGreater(summary["fixed_with_incremental_receipts"], 0)
        self.assertLessEqual(summary["distinct_incremental_receipts"],
                             summary["fixed_with_incremental_receipts"])
        allowed = {row["doi"] for row in rows if row["in_fixed_24"]}
        doc = json.loads(FOLLOWUP_LEDGER.read_text())
        doc["receipts"][0]["scientific_acceptance"] = "passed"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "followups.json"
            path.write_text(json.dumps(doc))
            with self.assertRaises(ValueError):
                fixed_followups(allowed, path)
