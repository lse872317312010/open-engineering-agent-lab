"""A source anchor and a valid graph alone cannot confirm a paper controller."""

import copy
import hashlib
import tempfile
import unittest
from pathlib import Path

from oeal.agent_tools import record_ledger_object
from oeal.cli import main
from oeal.paper_confirmation import PROFILE, confirm_generated
from oeal.paper_pipeline import generate_algorithm
from oeal.paper_source import ingest_source, read_json

CASES = Path(__file__).resolve().parents[1] / "examples" / "paper"
PAPER = CASES / "fang_mfcc.md"
SPEC = CASES / "fang_mfcc.json"


class PaperConfirmationTests(unittest.TestCase):
    def setUp(self):
        self.source = ingest_source(PAPER, citation="Fang & Chen 2024; Eqs. 12–13",
                                    source_kind="transcription")
        self.spec = read_json(SPEC)

    def test_complete_affine_recurrence_and_runtime(self):
        document = generate_algorithm(self.spec, self.source)
        first, cases, columns, rows = confirm_generated(document, self.source)
        self.assertEqual(confirm_generated(document, self.source), (first, cases, columns, rows))
        self.assertEqual(first["model_confirmation"], "confirmed_scoped_recurrence")
        self.assertEqual(first["checks"]["exact_affine_coefficients"]["equations"], 8)
        self.assertEqual(first["checks"]["exact_affine_coefficients"]["coefficients_each"], 11)
        self.assertEqual(len(cases), 33)
        self.assertEqual(len(rows), 120)
        self.assertIn("state_before.pd", columns)
        self.assertIn("output.u_q", columns)
        self.assertEqual(first["scientific_acceptance"], "not_evaluated")
        self.assertTrue(first["closed_loop_admission"].startswith("blocked"))
        self.assertEqual(document["scientific_acceptance"], "not_evaluated")
        self.assertLess(max(first["checks"]["runtime"]["max_abs_error_by_unit"].values()), 1e-10)

    def test_same_unit_and_same_anchor_wrong_sign_rejected(self):
        bad = copy.deepcopy(self.spec)
        eqn = next(e for e in bad["equations"] if e["name"] == "pdn")
        eqn["expr"] = eqn["expr"].replace("i_d+wt*i_q", "i_d-wt*i_q")
        # Structural compilation still passes: independent reference must reject.
        document = generate_algorithm(bad, self.source)
        with self.assertRaisesRegex(ValueError, "coefficient mismatch"):
            confirm_generated(document, self.source)

    def test_wrong_port_epoch_parameter_and_forged_status_rejected(self):
        for change in ("outputs", "state", "assumption", "parameter", "clock"):
            with self.subTest(change=change):
                bad = copy.deepcopy(self.spec)
                if change == "outputs":
                    bad["outputs"]["u_d"], bad["outputs"]["u_q"] = "uq", "ud"
                elif change == "state":
                    bad["updates"]["pd"] = "pqn"
                elif change == "assumption":
                    bad["assumptions"] = ["Measured PWM voltage at the current tick"]
                elif change == "parameter":
                    bad["parameters"]["wt"]["value"] = .15
                else:
                    bad["period_s"] = 50e-6
                document = generate_algorithm(bad, self.source)
                with self.assertRaises(ValueError):
                    confirm_generated(document, self.source)
        document = generate_algorithm(self.spec, self.source)
        with self.assertRaises(ValueError):
            confirm_generated(document, self.source, "unreviewed")
        document["scientific_acceptance"] = "passed"
        with self.assertRaises(ValueError):
            confirm_generated(document, self.source)

    def test_cli_receipt_and_immutable_artifacts(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            source, model, output = root/"source.json", root/"model.json", root/"confirmation"
            self.assertEqual(main(["paper-ingest", str(PAPER), "--source-kind", "transcription",
                                   "--citation", "Fang & Chen 2024; Eqs. 12–13",
                                   "--output", str(source)]), 0)
            binding = ["--source", str(source), "--paper", str(PAPER)]
            self.assertEqual(main(["generate-algorithm", str(SPEC), *binding,
                                   "--output", str(model)]), 0)
            command = ["confirm-algorithm", str(model), *binding, "--profile", PROFILE,
                       "--output", str(output)]
            command += ["--ledger-dir", str(root/"study-ledger")]
            self.assertEqual(main(command), 0)
            report = read_json(output/"confirmation.json")
            digest = report.pop("ledger_object_sha256")
            self.assertEqual(record_ledger_object(
                root/"study-ledger", {"algorithm_confirmation": report}, verify_existing=True,
            ), digest)
            for stem in ("trace", "independent-cases"):
                data = (output/(stem + ".csv")).read_bytes()
                self.assertEqual(report[stem + "_sha256"], hashlib.sha256(data).hexdigest())
            with self.assertRaises(FileExistsError):
                main(command)
            tampered = root/"changed.md"
            tampered.write_bytes(PAPER.read_bytes()+b"\n")
            with self.assertRaises(ValueError):
                main(["confirm-algorithm", str(model), "--source", str(source),
                      "--paper", str(tampered), "--profile", PROFILE,
                      "--output", str(root/"failed")])
            self.assertFalse((root/"failed").exists())


if __name__ == "__main__":
    unittest.main()
