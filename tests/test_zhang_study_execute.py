"""One exact source-bound generated/native case execution, not archive-only playback."""

import csv
import json
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import zhang_study_execute as e
from benchmarks import zhang_study_replay as r


class ExecutionContractTests(unittest.TestCase):
    def test_unknown_case_rejected_before_access(self):
        with self.assertRaisesRegex(ValueError, "unregistered"):
            e.execute("/missing", "/missing", "unknown")
        with self.assertRaisesRegex(ValueError, "unregistered"):
            e.render("/missing", "unknown")

    def test_no_overwrite_and_linked_output_rejected(self):
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            already = root / "already"
            already.mkdir()
            case = next(iter(r.REGISTRY))
            with self.assertRaisesRegex(ValueError, "fresh"):
                e.execute("/missing", already, case)
            link = root / "link"
            link.symlink_to(already, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "linked"):
                e.execute("/missing", link / "out", case)
            with self.assertRaisesRegex(ValueError, "linked"):
                e.execute("/missing", link, case)


@unittest.skipUnless(os.getenv("OEAL_ZHANG_EXECUTE_SOURCE"), "exact source fixture required")
class ActualExecutionTests(unittest.TestCase):
    def setUp(self):
        self.source = Path(os.environ["OEAL_ZHANG_EXECUTE_SOURCE"])

    def test_three_new_runs_and_exact_verify(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reports = []
            for i, case in enumerate(r.REGISTRY):
                out = root / str(i)
                a = e.execute(self.source, out, case)
                self.assertEqual(a["new_native_intervals"], 1000)
                self.assertFalse(a["verified_by_new_execution"])
                b = e.execute(
                    self.source,
                    out,
                    case,
                    verify_only=True,
                    expected_receipt_sha256=a["receipt_sha256"],
                )
                self.assertEqual(a["receipt_sha256"], b["receipt_sha256"])
                self.assertTrue(b["verified_by_new_execution"])
                reports.append(json.loads((out / "result.json").read_bytes()))
                self.assertEqual({f.name for f in out.iterdir()}, set(e.ARTIFACTS))
                for name, pin in json.loads((out / "receipt.json").read_bytes())[
                    "artifacts"
                ].items():
                    self.assertEqual(e.z.sha((out / name).read_bytes()), pin["sha256"])
                if os.getenv("OEAL_ZHANG_EXECUTE_ARCHIVE"):
                    old = Path(os.environ["OEAL_ZHANG_EXECUTE_ARCHIVE"])
                    self.assertEqual(
                        (out / "generated.json").read_bytes(),
                        (old / (case + ".generated.json")).read_bytes(),
                    )
                    with (old / "trace.csv").open(newline="") as f:
                        expected = [x for x in csv.DictReader(f) if x["case"] == case]
                    with (out / "trace.csv").open(newline="") as f:
                        self.assertEqual(list(csv.DictReader(f)), expected)
            a, b, c = reports
            self.assertEqual([x["native_source_summary"]["clip_count"] for x in reports], [0, 4, 0])
            self.assertGreater(b["native_source_summary"]["nominal_eq25_diff_a"], 0.9)
            self.assertGreater(c["native_source_summary"]["nominal_eq25_diff_a"], 4)
            self.assertFalse(c["independent_scheduled_replay"]["source_delay_compatible"])
            self.assertTrue(all(x["b1_acceptance"] == "not_evaluated" for x in reports))
            self.assertTrue(all(x["scientific_acceptance"] is False for x in reports))
            again = e.execute(self.source, root / "again", next(iter(r.REGISTRY)))
            self.assertEqual(
                again["receipt_sha256"], e.z.sha((root / "0" / "receipt.json").read_bytes())
            )

    def test_source_receipt_trace_case_negatives(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case = next(iter(r.REGISTRY))
            out = root / "case"
            a = e.execute(self.source, out, case)
            digest = a["receipt_sha256"]
            with self.assertRaisesRegex(ValueError, "trusted execution receipt"):
                e.execute(
                    self.source, out, case, verify_only=True, expected_receipt_sha256="0" * 64
                )
            with self.assertRaisesRegex(ValueError, "differs from protected receipt"):
                e.execute(
                    self.source,
                    out,
                    list(r.REGISTRY)[1],
                    verify_only=True,
                    expected_receipt_sha256=digest,
                )
            original = (out / "trace.csv").read_bytes()
            (out / "trace.csv").write_bytes(original + b"\n")
            with self.assertRaisesRegex(ValueError, "differs from recorded artifact"):
                e.execute(self.source, out, case, verify_only=True, expected_receipt_sha256=digest)
            (out / "trace.csv").write_bytes(original)
            (out / "extra").touch()
            with self.assertRaisesRegex(ValueError, "inventory"):
                e.execute(self.source, out, case, verify_only=True, expected_receipt_sha256=digest)
            wrong = root / "source"
            wrong.mkdir()
            (wrong / "source.pdf").write_bytes(b"%PDF-wrong")
            with self.assertRaisesRegex(ValueError, "Source hash mismatch"):
                e.execute(wrong, root / "fresh", case)
            self.assertFalse((root / "fresh").exists())
            for name in ("source.pdf",):
                (wrong / name).unlink()
                (wrong / name).symlink_to(self.source / name)
            with self.assertRaisesRegex(ValueError, "Missing/linked source"):
                e.execute(wrong, root / "fresh", case)
            self.assertFalse((root / "fresh").exists())
            (wrong / "source.pdf").unlink()
            (wrong / "source.pdf").write_bytes((self.source / "source.pdf").read_bytes())
            with self.assertRaisesRegex(ValueError, "Missing/linked source: fig013.jpg"):
                e.execute(wrong, root / "fresh", case)
            self.assertFalse((root / "fresh").exists())
