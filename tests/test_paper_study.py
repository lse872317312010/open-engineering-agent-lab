"""Explicit checkout-local paper execution contract across two distinct native plants."""

import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import paper_study as p


class ContractTests(unittest.TestCase):
    def test_unknown_or_static_do_not_dispatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "out"
            for request in (
                p.Request("10.3390/en19153621", "kang_svs_static_projection_v1", "all"),
                p.Request("10.3390/en13061458", p.zr.PROFILE, "wrong_case"),
                p.Request(p.LC_DOI, p.LC_STUDY, "table_zp"),
                p.Request(p.Z_DOI, p.zr.PROFILE, []),
                {},
            ):
                with self.assertRaisesRegex(ValueError, "typed|unregistered"):
                    p.execute(request, output=output)
            self.assertFalse(output.exists())

    def test_source_and_receipt_identity_are_profile_specific(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "out"
            lc = p.Request(p.LC_DOI, p.LC_STUDY, p.LC_CASE)
            z = p.Request(p.Z_DOI, p.zr.PROFILE, next(iter(p.zr.REGISTRY)))
            with self.assertRaisesRegex(ValueError, "bundled transcription"):
                p.execute(lc, source_root="/unused", output=output)
            with self.assertRaisesRegex(ValueError, "exact authorized"):
                p.execute(z, output=output)
            with self.assertRaisesRegex(ValueError, "receipt identity"):
                p.execute(
                    lc, output=output, verify_receipt=p.DigestRef("receipt_file_sha256", "0" * 64)
                )
            with self.assertRaisesRegex(ValueError, "receipt identity"):
                p.execute(
                    z, output=output, verify_receipt=p.DigestRef("ledger_object_sha256", "0" * 64)
                )
            self.assertFalse(output.exists())

    @unittest.skipIf(importlib.util.find_spec("scipy"), "missing-dependency environment required")
    def test_lc_explicit_dependency_blockage(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "out"
            with self.assertRaisesRegex(ValueError, "requires SciPy"):
                p.execute(p.Request(p.LC_DOI, p.LC_STUDY, p.LC_CASE), output=output)
            self.assertFalse(output.exists())


@unittest.skipUnless(os.getenv("OEAL_ZHANG_EXECUTE_SOURCE"), "exact Zhang source required")
class ActualZhangTests(unittest.TestCase):
    def test_new_and_verify_exact_receipt(self):
        request = p.Request(p.Z_DOI, p.zr.PROFILE, next(iter(p.zr.REGISTRY)))
        source = Path(os.environ["OEAL_ZHANG_EXECUTE_SOURCE"])
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            a = p.execute(request, source_root=source, output=out)
            d = a["result"]["receipt"]
            b = p.execute(
                request,
                source_root=source,
                output=out,
                verify_receipt=p.DigestRef(d["identity_kind"], d["sha256"]),
            )
            self.assertTrue(b["verified_by_new_execution"])
            self.assertEqual(a["result"], b["result"])
            self.assertEqual(a["result"]["native_interval_count"], 1000)
            self.assertEqual(a["b1_acceptance"], "not_evaluated")


@unittest.skipUnless(os.getenv("OEAL_LC_PAPER_STUDY_ACTUAL"), "opt-in native LC full run")
@unittest.skipUnless(importlib.util.find_spec("scipy"), "SciPy native LC dependency required")
class ActualLCTests(unittest.TestCase):
    def test_new_and_verify_all_29_actual_cases_and_tamper(self):
        request = p.Request(p.LC_DOI, p.LC_STUDY, p.LC_CASE)
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()):
            out = Path(tmp) / "out"
            a = p.execute(request, output=out)
            value = a["result"]
            d = value["receipt"]
            self.assertEqual(value["actual_case_count"], 29)
            self.assertEqual(value["artifact_count"], 242)
            self.assertEqual(value["status"], "component_checks_passed")
            self.assertEqual(value["closed_loop_admission"], "blocked")
            self.assertEqual(
                {v["case"] for v in value["cases"] if v["status"] != "complete"},
                {"wide_zc", "wide_ec", "wrong_sensor"},
            )
            self.assertEqual(
                value["source_kind"], "reviewed_bundled_transcription_not_original_pdf"
            )
            self.assertIsNone(value["source_pdf_sha256"])
            self.assertEqual(
                d["sha256"],
                json.loads((out / "evidence.json").read_bytes())["ledger_object_sha256"],
            )
            ref = p.DigestRef(d["identity_kind"], d["sha256"])
            b = p.execute(request, output=out, verify_receipt=ref)
            self.assertTrue(b["verified_by_new_execution"])
            self.assertEqual(a["result"], b["result"])
            with self.assertRaisesRegex(ValueError, "ledger identity"):
                p.execute(
                    request, output=out, verify_receipt=p.DigestRef(d["identity_kind"], "0" * 64)
                )
            (out / "extra").touch()
            with self.assertRaisesRegex(ValueError, "unexpected"):
                p.execute(request, output=out, verify_receipt=ref)
            (out / "extra").unlink()
            path = out / "streams/table_zp.csv"
            path.write_bytes(path.read_bytes() + b"\n")
            with self.assertRaises(ValueError):
                p.execute(request, output=out, verify_receipt=ref)
