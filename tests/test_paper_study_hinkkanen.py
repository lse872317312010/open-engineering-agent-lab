"""Existing Hinkkanen source confirmation and exact native-study dispatch contracts."""

import contextlib
import importlib.util
import io
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import paper_study as p
from benchmarks import paper_study_hinkkanen as h


def request(case):
    return p.Request(h.DOI, h.STUDY, case)


class ContractTests(unittest.TestCase):
    def test_typed_protection(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "out"
            with self.assertRaisesRegex(ValueError, "unregistered"):
                p.execute(request("design3"), output=output)
            with self.assertRaisesRegex(ValueError, "bundled transcription"):
                p.execute(request("design4"), source_root="/not-an-author-pdf", output=output)
            with self.assertRaisesRegex(ValueError, "receipt identity"):
                p.execute(
                    request("design4"),
                    output=output,
                    verify_receipt=p.DigestRef("receipt_file_sha256", "0" * 64),
                )
            with self.assertRaisesRegex(ValueError, "unregistered"):
                h.execute("arbitrary", output)
            self.assertFalse(output.exists())

    @unittest.skipIf(importlib.util.find_spec("scipy"), "missing dependency environment required")
    def test_minimal_explicit_scipy_blockage(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "out"
            with self.assertRaisesRegex(ValueError, "requires SciPy"):
                p.execute(request("design4"), output=output)
            self.assertFalse(output.exists())


@unittest.skipUnless(os.getenv("OEAL_HINKKANEN_STUDY_ACTUAL"), "actual native run opt-in")
@unittest.skipUnless(importlib.util.find_spec("scipy"), "actual SciPy dependency required")
class ActualTests(unittest.TestCase):
    def test_both_source_confirmed_designs_new_and_verify_and_expected_negative(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()):
            root = Path(tmp)
            for case, count, fail in (("design4", 4, []), ("design2", 2, ["appendix_b"])):
                out = root / case
                a = p.execute(request(case), output=out)
                value = a["result"]
                self.assertEqual(value["actual_case_count"], count)
                self.assertEqual(value["native_interval_count"], count * 320)
                self.assertEqual(value["failed_checks"], fail)
                self.assertEqual(value["source_clock_period_s"], 0.0005)
                self.assertEqual(value["expected_design2_appendix_b_negative_retained"], bool(fail))
                self.assertEqual(
                    value["source_kind"], "reviewed_bundled_aalto_transcription_not_original_pdf"
                )
                self.assertIsNone(value["source_pdf_sha256"])
                self.assertEqual(value["closed_loop_admission"], "blocked")
                self.assertEqual(a["b1_acceptance"], "not_evaluated")
                self.assertTrue(
                    all(
                        x["model_confirmation"] == "confirmed_scoped_recurrence"
                        for x in value["confirmations"].values()
                    )
                )
                if case == "design4":
                    self.assertEqual(len(value["timing_negative_streams"]), 2)
                    self.assertTrue(
                        all(
                            x["expected_negative_retained"]
                            for x in value["timing_negative_streams"]
                        )
                    )
                    self.assertLess(value["appendix_b_max_discrepancy_pu"], 0.002)
                else:
                    self.assertGreater(value["appendix_b_max_discrepancy_pu"], 1.0)
                    self.assertEqual(value["status"], "component_checks_failed")
                digest = value["receipt"]["sha256"]
                ref = p.DigestRef("ledger_object_sha256", digest)
                b = p.execute(request(case), output=out, verify_receipt=ref)
                self.assertTrue(b["verified_by_new_execution"])
                self.assertEqual(a["result"], b["result"])
                if case == "design4":
                    with self.assertRaisesRegex(ValueError, "ledger identity"):
                        p.execute(
                            request(case),
                            output=out,
                            verify_receipt=p.DigestRef("ledger_object_sha256", "0" * 64),
                        )
                    (out / "extra").touch()
                    with self.assertRaisesRegex(ValueError, "unexpected"):
                        p.execute(request(case), output=out, verify_receipt=ref)
                    (out / "extra").unlink()
                    q = out / "queue.json"
                    raw = q.read_bytes()
                    q.write_bytes(raw + b"\n")
                    with self.assertRaisesRegex(ValueError, "queue identity"):
                        p.execute(request(case), output=out, verify_receipt=ref)
                    q.write_bytes(raw)
                    trace = out / "d4/streams/no_delay.csv"
                    trace.write_bytes(trace.read_bytes() + b"\n")
                    with self.assertRaisesRegex(ValueError, "altered raw CSV"):
                        p.execute(request(case), output=out, verify_receipt=ref)
