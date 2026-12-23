"""A valid old report must never establish that a new P3 invocation ran."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from benchmarks import validate_p3 as p3

FIRST = "1" * 32
SECOND = "2" * 32


class P3EvidenceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = TemporaryDirectory()
        cls.addClassCleanup(cls.base.cleanup)
        cls.root = Path(cls.base.name)
        env = mock.patch.dict(os.environ, GITHUB_SHA="a" * 40)
        env.start()
        cls.addClassCleanup(env.stop)
        cls.result = p3.execute(cls.root, FIRST)
        cls.path = p3.run_directory(cls.root, FIRST)
        cls.files = {p.relative_to(cls.path): p.read_bytes()
                     for p in cls.path.rglob("*") if p.is_file()}

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = p3.run_directory(self.root, FIRST)
        self.ledger = self.path / "ledger"
        self.ledger.mkdir(parents=True)
        for name, data in self.files.items():
            (self.path / name).write_bytes(data)

    def test_replay_read_only_preserves_failed_and_repaired_signals(self):
        before = {p: p.stat().st_mtime_ns for p in self.path.rglob("*")}
        report = p3.verify(self.root, FIRST)
        self.assertEqual(report, self.result)
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in self.path.rglob("*")})
        self.assertEqual(len(self.files), 6)
        trace = report["iteration"]["trace"]
        self.assertEqual([t["verification"]["passed"] for t in trace], [False, True])
        for entry, gain in zip(trace, [50, 2000], strict=True):
            self.assertEqual(entry["proposal"],
                             {"bandwidth_per_s": gain, "tracking_rate_per_s": gain})

    def test_exclusive_run_and_no_fallback_to_legacy_or_previous_report(self):
        old = (self.path / "report.json").read_bytes()
        (self.root / "report.json").write_bytes(old)
        with self.assertRaises(FileExistsError):
            p3.execute(self.root, FIRST)
        with self.assertRaisesRegex(ValueError, "missing"):
            p3.verify(self.root, SECOND)
        self.assertFalse(p3.run_directory(self.root, SECOND).exists())
        self.assertEqual((self.path / "report.json").read_bytes(), old)

    def test_old_report_copied_under_another_id_or_commit_fails(self):
        self.path.rename(p3.run_directory(self.root, SECOND))
        with self.assertRaisesRegex(ValueError, "report"):
            p3.verify(self.root, SECOND)
        with mock.patch.dict(os.environ, GITHUB_SHA="b" * 40):
            with self.assertRaisesRegex(ValueError, "ledger"):
                p3.verify(self.root, SECOND)

    def test_tampered_raw_waveform_cannot_be_repaired_by_verify(self):
        path = next(p for p in self.ledger.iterdir() if "result" in json.loads(p.read_bytes()))
        data = json.loads(path.read_bytes())
        data["result"]["samples"][-1][2] = 5
        altered = p3.canonical(data) + "\n"
        path.write_text(altered, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "ledger"):
            p3.verify(self.root, FIRST)
        self.assertEqual(path.read_text(encoding="utf-8"), altered)

    def test_missing_or_extra_object_is_not_ignored_or_created(self):
        record = next(self.ledger.iterdir())
        record.unlink()
        with self.assertRaisesRegex(ValueError, "expected two"):
            p3.verify(self.root, FIRST)
        self.assertFalse(record.exists())
        record.write_bytes(self.files[record.relative_to(self.path)])
        (self.ledger / "extra.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "expected two"):
            p3.verify(self.root, FIRST)

    def test_untrusted_summary_or_duplicate_fields_cannot_claim_success(self):
        report = self.path / "report.json"
        report.write_text('{"passed": false,' + report.read_text()[1:])
        with self.assertRaisesRegex(ValueError, "report"):
            p3.verify(self.root, FIRST)

    def test_id_traversal_and_linked_ledger_are_rejected(self):
        for value in ["", ".", "..", "../" + FIRST, FIRST + "/", "z" * 32, "a" * 33]:
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "run ID"):
                p3.run_directory(self.root, value)
        self.ledger.rename(self.path / "elsewhere")
        try:
            self.ledger.symlink_to(self.path / "elsewhere", target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"symlinks unavailable on this platform: {exc}")
        with self.assertRaisesRegex(ValueError, "symlinks"):
            p3.verify(self.root, FIRST)

    def test_read_only_output_and_publish_failure_never_return_old_success(self):
        with mock.patch.object(Path, "mkdir", side_effect=PermissionError("read-only")):
            with self.assertRaises(PermissionError):
                p3.execute(self.root, SECOND)
        second = p3.run_directory(self.root, SECOND)
        self.assertFalse(second.exists())
        with mock.patch.object(Path, "replace", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                p3.execute(self.root, SECOND)
        self.assertEqual([p.name for p in second.iterdir()], ["ledger"])
        with self.assertRaisesRegex(ValueError, "missing"):
            p3.verify(self.root, SECOND)
        self.assertEqual(p3.verify(self.root, FIRST), self.result)

    def test_repeat_disagreement_or_changed_goal_never_publishes_a_report(self):
        with mock.patch.object(p3, "run_design_iteration", side_effect=[{}, {"passed": True}]):
            with self.assertRaisesRegex(ValueError, "repeat mismatch"):
                p3.execute(self.root, SECOND)
        self.assertFalse((p3.run_directory(self.root, SECOND) / "report.json").exists())
        with mock.patch.object(Path, "read_text", return_value="{}"):
            with self.assertRaisesRegex(ValueError, "frozen goal"):
                p3.load_goal()

    def test_original_flat_output_is_still_reproducible(self):
        report = p3.execute(self.root)
        self.assertEqual(report, {k: v for k, v in self.result.items()
                                  if k not in {"run_id", "source_commit"}})
        self.assertEqual(json.loads((self.root / "report.json").read_bytes()), report)
