"""Versioned anchor-role check; legacy archive verification remains immutable."""

import copy
import hashlib
import tempfile
import unittest
from pathlib import Path

from oeal.agent_tools import record_ledger_object
from oeal.fang_confirmation_v2 import PROFILE, confirm_generated, main
from oeal.paper_confirmation import confirm_generated as confirm_legacy
from oeal.paper_pipeline import _write_json, generate_algorithm
from oeal.paper_source import ingest_source, read_json

PAPER = Path(__file__).resolve().parents[1] / "examples/paper/fang_mfcc.md"


class FangConfirmationV2Tests(unittest.TestCase):
    def setUp(self):
        self.source = ingest_source(
            PAPER, citation="Fang & Chen 2024; Eqs. 12–13", source_kind="transcription"
        )
        self.spec = read_json(PAPER.with_suffix(".json"))

    def test_preserves_legacy_witnesses_not_legacy_receipt_identity(self):
        document = generate_algorithm(self.spec, self.source)
        report, *replay = confirm_generated(document, self.source)
        legacy, *old_replay = confirm_legacy(document, self.source)
        self.assertEqual(replay, old_replay)
        self.assertEqual(report["profile"], PROFILE)
        self.assertEqual(report["legacy_verifier_sha256"], legacy["verifier_sha256"])
        self.assertNotEqual(report["verifier_sha256"], legacy["verifier_sha256"])
        self.assertEqual(report["checks"]["source_anchor_roles"]["equations"], 8)
        self.assertEqual(report["scientific_acceptance"], "not_evaluated")
        self.assertEqual(report["closed_loop_admission"], legacy["closed_loop_admission"])

    def test_correct_hash_wrong_role_and_broader_span_rejected(self):
        wrong = copy.deepcopy(self.spec)
        wrong["equations"][-1]["anchor"] = wrong["equations"][0]["anchor"].copy()
        doc = generate_algorithm(wrong, self.source)
        # Legacy reproduction is deliberately left compatible with old receipts.
        self.assertEqual(confirm_legacy(doc, self.source)[0]["model_confirmation"],
                         "confirmed_scoped_recurrence")
        with self.assertRaisesRegex(ValueError, "wrong reviewed equation anchor: uq"):
            confirm_generated(doc, self.source)

        broader = copy.deepcopy(self.spec)
        anchor = broader["equations"][-1]["anchor"]
        anchor["start"] = broader["equations"][-3]["anchor"]["start"]
        text = self.source["pages"][0]["text"][anchor["start"]:anchor["end"]]
        anchor["sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
        with self.assertRaisesRegex(ValueError, "wrong reviewed equation anchor: uq"):
            confirm_generated(generate_algorithm(broader, self.source), self.source)

    def test_cli_immutable_ledger_and_wrong_anchor_no_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest, model, output = root / "source.json", root / "model.json", root / "out"
            _write_json(manifest, self.source)
            _write_json(model, generate_algorithm(self.spec, self.source))
            binding = ["--source", str(manifest), "--paper", str(PAPER)]
            command = [str(model), *binding, "--output", str(output)]
            self.assertEqual(main(command), 0)
            report = read_json(output / "confirmation.json")
            ledger_sha = report.pop("ledger_object_sha256")
            self.assertEqual(
                record_ledger_object(
                    output / "ledger", {"algorithm_confirmation": report}, verify_existing=True
                ),
                ledger_sha,
            )
            for name in ("trace", "independent-cases"):
                self.assertEqual(
                    report[name + "_sha256"],
                    hashlib.sha256((output / (name + ".csv")).read_bytes()).hexdigest(),
                )
            with self.assertRaises(FileExistsError):
                main(command)

            wrong = copy.deepcopy(self.spec)
            wrong["equations"][-1]["anchor"] = wrong["equations"][0]["anchor"].copy()
            wrong_model = root / "wrong.json"
            _write_json(wrong_model, generate_algorithm(wrong, self.source))
            with self.assertRaisesRegex(ValueError, "wrong reviewed equation anchor"):
                main([str(wrong_model), *binding, "--output", str(root / "failed")])
            self.assertFalse((root / "failed").exists())


if __name__ == "__main__":
    unittest.main()
