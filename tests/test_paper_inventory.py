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

    def test_exact_identity_pointers_do_not_admit_related_papers(self):
        rows = {r["id"]: r for r in classic_inventory()[0]}
        for identifier, doi in {
            "5.3": "10.1109/28.60058",
            "7.2": "10.1109/IAS.2000.882073",
            "7.5": "10.1115/1.2894142",
        }.items():
            row = rows[identifier]
            self.assertEqual(row["source_pointer"], f"https://doi.org/{doi}")
            self.assertEqual(row["source_status"], "exact_source_pending")
            self.assertFalse(row["source_artifact_sha256"])
            self.assertEqual(row["model_specs"], [])
            for gate in ("algorithm_gate", "native_gate", "hardware_gate"):
                self.assertEqual(row[gate], "not_evaluated")
        self.assertIn("10.1541/ieejias.110.1171", rows["5.3"]["source_edition"])
        self.assertIn("N90-29880", rows["7.5"]["source_edition"])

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


    def test_sun_conditional_native_is_separate_and_keeps_historical_gates(self):
        from benchmarks.paper_inventory import _fixed

        rows, summary = inventory()
        doi = "10.1109/tie.2025.3552258"
        sun = next(row for row in rows if row["doi"] == doi)
        self.assertEqual(summary["fixed_with_incremental_receipts"], 23)
        self.assertEqual(summary["distinct_incremental_receipts"], 22)
        self.assertEqual(
            sun["latest_scoped_receipt_sha256"],
            "fa8bab727f8ef0ceb32f917078827848e4deee9e1e5c92251fc4c9f618935c18",
        )
        self.assertEqual(
            sun["native_conditional_receipt_sha256"],
            "07f8266fdcabec7dbcffcb1e82c1552dc85357cf1020b4726baa5f5f2d94eaa4",
        )
        self.assertIn("9 guard stops", sun["native_conditional_scope"])
        self.assertIn("ab8_sun_native_conditional", sun["native_conditional_command"])
        self.assertTrue(sun["native_conditional_evidence"].endswith("execution-provenance.json"))
        self.assertIn("conditional_native_witness", sun["scope"])
        self.assertTrue(all(
            not row["native_conditional_command"] for row in rows if row is not sun
        ))
        for key in ("algorithm", "integration", "publication", "hardware"):
            self.assertEqual(sun[key], _fixed()[doi][key])
        original = json.loads(FOLLOWUP_LEDGER.read_text())
        allowed = {row["doi"] for row in rows if row["in_fixed_24"]}
        for case in (
            "malformed", "missing_scope", "missing_hash", "same_primary", "wrong_target",
            "both_null", "blank_scope", "wrong_hash_type", "wrong_scope_type", "null_wrong_target",
        ):
            doc = copy.deepcopy(original)
            row = next(r for r in doc["receipts"] if r["doi"] == doi)
            if case == "malformed":
                row["native_conditional_receipt_sha256"] = "bad"
            elif case == "missing_scope":
                del row["native_conditional_scope"]
            elif case == "missing_hash":
                del row["native_conditional_receipt_sha256"]
            elif case == "same_primary":
                row["native_conditional_receipt_sha256"] = row["sha256"]
            elif case == "both_null":
                row["native_conditional_receipt_sha256"] = None
                row["native_conditional_scope"] = None
            elif case == "blank_scope":
                row["native_conditional_scope"] = "  "
            elif case == "wrong_hash_type":
                row["native_conditional_receipt_sha256"] = 1
            elif case == "wrong_scope_type":
                row["native_conditional_scope"] = ["scope"]
            elif case == "null_wrong_target":
                doc["receipts"][0]["native_conditional_receipt_sha256"] = None
                doc["receipts"][0]["native_conditional_scope"] = None
            else:
                other = doc["receipts"][0]
                for field in ("native_conditional_receipt_sha256", "native_conditional_scope"):
                    other[field] = row.pop(field)
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "followup.json"
                path.write_text(json.dumps(doc))
                with self.subTest(case=case), self.assertRaises(ValueError):
                    fixed_followups(allowed, path)

    def test_new_classic_receipts_do_not_promote_publication_or_hardware(self):
        rows = {row["id"]: row for row in classic_inventory()[0]}
        for paper, fingerprint, publication in (
            ("4.4", "ec297bfed68904fd7211329c75fef1ff9a1f3cd3f272dae33266dff222814e29",
             "not_evaluated_as_full_original_experiment"),
            ("8.3", "bad758e48fa3f9693569b601d0d8fed3c1e224b0f3808f5739619a23ebc09ad9",
             "printed_simulation_plot_matched_experiment_open"),
        ):
            row = rows[paper]
            self.assertEqual(row["scoped_evidence_fingerprint"], fingerprint)
            self.assertEqual(row["publication_gate"], publication)
            self.assertEqual(row["hardware_gate"], "not_evaluated")
            self.assertEqual(row["scientific_acceptance"], "not_evaluated")
