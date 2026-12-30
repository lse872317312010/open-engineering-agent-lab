"""Fresh-only publication of the fixed LC recurrence profile with exact PDF identity."""

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import confirm_li_lc_predictive as w
from oeal import cli, paper_confirmation
from oeal.agent_tools import record_ledger_object
from oeal.paper_source import read_json


class ContractTests(unittest.TestCase):
    def test_legacy_cli_and_verifier_unchanged(self):
        for module, sha in (
            (cli, "3b0d536ec8074756825fbd51cdf9aafbb316e38a409486def44541bdac402b79"),
            (
                paper_confirmation,
                "02ed8e6836dc372c40ab9dcef1999895eed448655268e894b2f913a0bf2576b6",
            ),
        ):
            self.assertEqual(hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest(), sha)

    def test_existing_or_linked_output_does_not_read_missing_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = root / "old"
            old.mkdir()
            with self.assertRaises(FileExistsError):
                w.confirm_file("/missing", "/missing", old)
            alias = root / "alias"
            alias.symlink_to(old, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "linked confirmation"):
                w.confirm_file("/missing", "/missing", alias / "out")


@unittest.skipUnless(
    os.getenv("OEAL_LC_CONFIRMATION_ARCHIVE"), "actual fixed LC model source required"
)
class ActualTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(os.environ["OEAL_LC_CONFIRMATION_ARCHIVE"])
        self.model = self.root / "table_zp/model.json"
        self.source = Path(os.environ["OEAL_LC_CONFIRMATION_PDF"])

    def test_exact_publication_repeat_and_immutable_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = w.confirm_file(self.model, self.source, root / "a")
            b = w.confirm_file(self.model, self.source, root / "b")
            self.assertEqual(a.read_bytes(), b.read_bytes())
            data = read_json(a)
            self.assertEqual(data["model_sha256"], w.REVIEWED_MODEL)
            self.assertEqual(data["model_file_sha256"], w.REVIEWED_ARCHIVE_MODEL_FILE)
            self.assertTrue(data["pdf_identity_checked_by_wrapper"])
            self.assertFalse(data["source_pdf_reverified_by_this_profile"])
            self.assertFalse(data["scope"]["external_sensor_voltage_epoch_verified"])
            self.assertEqual(data["closed_loop_admission"], "blocked_experimental_binding_only")
            self.assertEqual(data["scientific_acceptance"], "not_evaluated")
            digest = data.pop("ledger_object_sha256")
            self.assertEqual(
                record_ledger_object(
                    a.parent / "ledger", {"algorithm_confirmation": data}, verify_existing=True
                ),
                digest,
            )
            for name in ("independent-cases", "trace"):
                raw = (a.parent / (name + ".csv")).read_bytes()
                self.assertEqual(data[name + "_sha256"], hashlib.sha256(raw).hexdigest())
                self.assertEqual(raw, (b.parent / (name + ".csv")).read_bytes())
            old = a.read_bytes()
            with self.assertRaises(FileExistsError):
                w.confirm_file(self.model, self.source, a.parent)
            self.assertEqual(a.read_bytes(), old)

    def test_wrong_exact_source_model_and_alias_no_partial_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "out"
            bad = root / "source.pdf"
            raw = bytearray(self.source.read_bytes())
            raw[-10] ^= 1
            bad.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "PDF bytes differ"):
                w.confirm_file(self.model, bad, out)
            bad.unlink()
            bad.symlink_to(self.source)
            with self.assertRaisesRegex(ValueError, "unlinked"):
                w.confirm_file(self.model, bad, out)
            with self.assertRaisesRegex(ValueError, "model identity differs"):
                w.confirm_file(self.root / "wrong_sensor/model.json", self.source, out)
            altered = root / "model.json"
            data = json.loads(self.model.read_bytes())
            data["scientific_acceptance"] = "passed"
            altered.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "model identity differs"):
                w.confirm_file(altered, self.source, out)
            altered.unlink()
            altered.symlink_to(self.model)
            with self.assertRaisesRegex(ValueError, "unlinked"):
                w.confirm_file(altered, self.source, out)
            self.assertFalse(out.exists())
