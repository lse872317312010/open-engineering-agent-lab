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

    def test_classic_semantic_binding_rejects_swapped_sources(self):
        original = json.loads(CLASSIC_ROSTER.read_text())
        for label in ("swap_models", "swap_models_and_digests", "changed_digest",
                      "unreviewed_promotion", "reviewed_downgrade", "unbound_publication"):
            document = copy.deepcopy(original)
            rows = {r["id"]: r for r in document["rows"]}
            a, b = rows["2.3"], rows["2.4"]
            if label in ("swap_models", "swap_models_and_digests"):
                a["model_specs"], b["model_specs"] = b["model_specs"], a["model_specs"]
                if label == "swap_models_and_digests":
                    a["source_artifact_sha256"], b["source_artifact_sha256"] = (
                        b["source_artifact_sha256"], a["source_artifact_sha256"],
                    )
            elif label == "changed_digest":
                a["source_artifact_sha256"] = "0" * 64
            elif label == "unreviewed_promotion":
                rows["1.1"]["source_status"] = "exact_pdf_verified"
                rows["1.1"]["source_artifact_sha256"] = a["source_artifact_sha256"]
            elif label == "reviewed_downgrade":
                a.update(
                    source_status="exact_source_pending", source_artifact_sha256="", model_specs=[],
                    algorithm_gate="not_evaluated", native_gate="not_evaluated",
                    publication_gate="not_evaluated_as_full_original_experiment",
                )
            else:
                rows["1.1"]["publication_gate"] = "conditional_sparse_figure_features_matched"
            with tempfile.TemporaryDirectory() as folder:
                p = Path(folder) / "roster.json"
                p.write_text(json.dumps(document))
                with self.subTest(label=label), self.assertRaises(ValueError):
                    classic_inventory(p)

    def test_classic_derived_transcription_token_and_digest_checked(self):
        from unittest.mock import patch

        original = Path.read_bytes
        spec = Path.read_text
        for label in ("embedded_digest", "wrong_transcription_digest"):
            def read_bytes(path, label=label):
                data = original(path)
                if label == "embedded_digest" and path.name == "classic_gao_bandwidth.md":
                    raw = b"c0c5c00c4618ad30c16d5a1b217e4089aa1a1176638a82ed44c5e1821b1ee030"
                    data = data.replace(raw, raw + b"a")
                return data

            def read_text(path, *args, label=label, **kwargs):
                data = spec(path, *args, **kwargs)
                if (label == "wrong_transcription_digest"
                        and path.name == "classic_gao_bandwidth.json"):
                    model = json.loads(data)
                    model["source_sha256"] = "0" * 64
                    data = json.dumps(model)
                return data

            with self.subTest(label=label), patch.object(Path, "read_bytes", read_bytes), \
                    patch.object(Path, "read_text", read_text), self.assertRaises(ValueError):
                classic_inventory()

    def test_classic_publication_requires_bound_model_even_with_reviewed_source(self):
        # A future reviewed source may be source-ready before a model is admitted.
        from unittest.mock import patch

        from benchmarks import paper_inventory as inventory_module

        document = json.loads(CLASSIC_ROSTER.read_text())
        row = next(r for r in document["rows"] if r["id"] == "1.1")
        raw = "a" * 64
        row.update(source_status="exact_pdf_verified", source_artifact_sha256=raw,
                   publication_gate="conditional_sparse_figure_features_matched")
        bindings = dict(inventory_module.CLASSIC_REVIEWED_BINDINGS, **{"1.1": (raw, ())})
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "roster.json"
            p.write_text(json.dumps(document))
            with patch.object(inventory_module, "CLASSIC_REVIEWED_BINDINGS", bindings), \
                    self.assertRaisesRegex(ValueError, "unbound classic model"):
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
