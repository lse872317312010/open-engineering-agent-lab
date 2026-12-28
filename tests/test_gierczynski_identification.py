"""Checks for public static identification evidence; supplement optional in CI."""

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.gierczynski_identification import (
    SOURCE,
    holdout,
    ledger_receipt,
    observations,
    probe,
    specification,
    write_or_verify_report,
)
from oeal.algorithm_model import compile_model
from oeal.paper_source import ingest_source


class IdentificationTest(unittest.TestCase):
    def test_native_signed_flux(self):
        source = ingest_source(SOURCE, citation="test", source_kind="transcription")
        model = compile_model(specification(source), source)
        sample = dict(id=-10., iq=20., ud=-5., uq=6., omega=100., R=.1)
        result = model.step(sample, model.initial_state)["outputs"]
        self.assertAlmostEqual(result["dflux"], .04)
        self.assertAlmostEqual(result["qflux"], .04)
        self.assertAlmostEqual(result["torque"], 7.2)
        sample["omega"] = -100.
        result = model.step(sample, model.initial_state)["outputs"]
        self.assertAlmostEqual(result["torque"], -7.2)

    def test_holdout_ignores_missing_corner_and_different_quadrant(self):
        rows = [
            (1, 1, dict(id=10, iq=10, corrected_torque=0)),
            (1, 2, dict(id=0, iq=0, corrected_torque=0)),
            (1, 3, dict(id=0, iq=20, corrected_torque=0)),
            (1, 4, dict(id=20, iq=0, corrected_torque=0)),
            (2, 5, dict(id=20, iq=20, corrected_torque=0)),
        ]
        flux = [(999, 999), (0., 0.), (0., 2.), (2., 0.), (2., 2.)]
        self.assertEqual(holdout(rows, flux), [])
        rows[-1] = (1, 5, rows[-1][2])
        out = holdout(rows, flux)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["predicted_d_wb"], 1.)
        self.assertEqual(out[0]["predicted_q_wb"], 1.)
        self.assertEqual(out[0]["training_rows"], [2, 3, 4, 5])

    def test_reject_changed_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "supplement.zip"
            path.write_bytes(b"invalid")
            with self.assertRaisesRegex(ValueError, "unexpected supplement"):
                observations(path)

    def test_ledger_receipt_and_tamper(self):
        result = dict(
            source_sha256="a" * 64, source_url="https://example.invalid/",
            pipeline_receipt={"ticks": 2}, metrics={"count": 2},
            records=[{"raw": 1}], holdout=[{"raw": 2}],
            status="component_checks_passed", evidence_level="author_data_replayed",
            scientific_acceptance="not_evaluated", closed_loop_admission="blocked",
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = root / "report.json"
            ledger = root / "ledger"
            write_or_verify_report(result, report)
            digest = ledger_receipt(result, report, ledger)
            obj = ledger / (digest + ".json")
            stored = json.loads(obj.read_text())
            self.assertEqual(stored["evidence_level"], "model_simulated")
            self.assertEqual(stored["input_provenance"]["kind"], "author_experimental")
            self.assertEqual(stored["input_provenance"]["source_sha256"], "a" * 64)
            self.assertEqual(stored["report_sha256"],
                             hashlib.sha256(report.read_bytes()).hexdigest())
            self.assertNotIn("records", stored)
            self.assertNotIn("holdout", stored)
            self.assertEqual(ledger_receipt(result, report, ledger, verify_existing=True), digest)
            original = report.read_bytes()
            report.write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "changed report"):
                ledger_receipt(result, report, ledger, verify_existing=True)
            report.write_bytes(original)
            obj.write_text("{}")
            with self.assertRaisesRegex(ValueError, "corrupt ledger object"):
                ledger_receipt(result, report, ledger, verify_existing=True)

    @unittest.skipUnless(os.environ.get("OEAL_GIERCZYNSKI_SUPPLEMENT"),
                         "requires exact public supplement")
    def test_publisher_data(self):
        evidence = probe(Path(os.environ["OEAL_GIERCZYNSKI_SUPPLEMENT"]))
        self.assertEqual(evidence["status"], "component_checks_passed")
        self.assertEqual(len(evidence["records"]), 2084)
        self.assertEqual(evidence["metrics"]["holdout_count"], 444)
        self.assertEqual(evidence["closed_loop_admission"], "blocked")
        self.assertEqual(evidence["scientific_acceptance"], "not_evaluated")
        self.assertAlmostEqual(evidence["metrics"]["measured_torque_rms_nm"], 1.5500669193)
        self.assertAlmostEqual(evidence["metrics"]["holdout_flux_rms_wb"], .00095258607)
        self.assertGreater(evidence["metrics"]["reversed_q_sign_torque_rms_nm"], 190)


if __name__ == "__main__":
    unittest.main()
