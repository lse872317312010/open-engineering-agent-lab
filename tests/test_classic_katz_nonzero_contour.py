"""Offline boundary tests for the fixed private contour replay wrapper."""

import hashlib
import json
import os
import py_compile
import stat
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from benchmarks import classic_katz_nonzero_contour as contour


def sha(data):
    return hashlib.sha256(data).hexdigest()


class ContourAdmission(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.pdf = self.root / "source.pdf"
        self.author = self.root / "author"
        self.old = self.root / "old.zip"
        self.old.write_bytes(b"old fixture")
        self.archive = self.root / "contour.zip"
        self.output = self.root / "output"
        self.scripts = {"run_contours.py": b"# fixture only", "verify_contours.py": b"# fixture"}
        self.derived = {name: name.encode() for name in contour.OUTPUT_PINS}
        self.members = {
            **self.scripts,
            **self.derived,
            "README-contour-gate.md": b"fixture",
            "SHA256SUMS.txt": b"fixture",
            "contour-run.log": b"fixture",
            "verify-contours.log": b"fixture",
        }
        self.write_archive(self.members)
        self.pin = patch.multiple(
            contour,
            ARCHIVE_SHA256=sha(self.archive.read_bytes()),
            OLD_ARCHIVE_SHA256=sha(self.old.read_bytes()),
            SCRIPT_PINS={k: sha(v) for k, v in self.scripts.items()},
            OUTPUT_PINS={k: sha(v) for k, v in self.derived.items()},
        )
        self.pin.start()
        self.addCleanup(self.pin.stop)
        source = patch.object(contour.katz, "check_inputs")
        self.check_inputs = source.start()
        self.addCleanup(source.stop)

    def write_archive(self, members):
        with zipfile.ZipFile(self.archive, "w") as z:
            for name, raw in members.items():
                z.writestr(name, raw)

    def run_gate(self, **kwargs):
        return contour.run(self.pdf, self.author, self.old, self.archive, self.output, **kwargs)

    def mock_replay(self, pdf, author, old, scripts, work, stage):
        self.assertEqual((pdf, author), (self.pdf, self.author))
        self.assertEqual(old, self.old.read_bytes())
        self.assertEqual(scripts, self.scripts)
        self.assertTrue(work.is_dir())
        for name, data in self.derived.items():
            (stage / name).write_bytes(data)

    def test_create_verify_only_and_no_overwrite(self):
        with patch.object(contour, "replay", side_effect=self.mock_replay) as replay:
            receipt = self.run_gate()
            self.assertEqual(replay.call_count, 1)
            self.assertEqual(receipt["scientific_acceptance"], "open")
            with self.assertRaisesRegex(ValueError, "must be new"):
                self.run_gate()
            self.assertEqual(self.run_gate(verify_only=True), receipt)
            self.assertEqual(replay.call_count, 1)
        self.assertEqual(
            set(p.name for p in self.output.iterdir()), set(self.derived) | {contour.RECEIPT}
        )

    def test_bad_archive_and_old_archive_block_execution(self):
        with patch.object(contour, "replay") as replay:
            for path in (self.archive, self.old):
                original = path.read_bytes()
                path.write_bytes(original + b"tamper")
                with self.assertRaisesRegex(ValueError, "archive hash mismatch"):
                    self.run_gate()
                path.write_bytes(original)
            replay.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_unexpected_member_and_changed_script_block_even_with_archive_hash(self):
        for members, message in [
            (self.members | {"../escape.py": b"x"}, "unexpected contour archive members"),
            (self.members | {"run_contours.py": b"tampered"}, "member hash mismatch"),
        ]:
            self.write_archive(members)
            with patch.object(contour, "ARCHIVE_SHA256", sha(self.archive.read_bytes())):
                with self.assertRaisesRegex(ValueError, message):
                    self.run_gate()

    def test_bad_source_and_missing_output_block(self):
        self.check_inputs.side_effect = ValueError("author source mismatch")
        with patch.object(contour, "replay") as replay:
            with self.assertRaisesRegex(ValueError, "source mismatch"):
                self.run_gate(verify_only=True)
            replay.assert_not_called()
        self.check_inputs.side_effect = None
        with self.assertRaisesRegex(ValueError, "missing or linked"):
            self.run_gate(verify_only=True)

    def test_changed_output_and_forged_receipt_rejected(self):
        with patch.object(contour, "replay", side_effect=self.mock_replay):
            self.run_gate()
        p = self.output / next(iter(self.derived))
        raw = p.read_bytes()
        p.write_bytes(raw + b"tamper")
        with self.assertRaisesRegex(ValueError, "pinned file"):
            self.run_gate(verify_only=True)
        p.write_bytes(raw)
        r = self.output / contour.RECEIPT
        data = json.loads(r.read_text())
        data["scientific_acceptance"] = "accepted"
        r.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "scientific scope"):
            self.run_gate(verify_only=True)

    def test_output_failure_not_promoted(self):
        with patch.object(contour, "replay", side_effect=ValueError("numeric failed")):
            with self.assertRaisesRegex(ValueError, "numeric failed"):
                self.run_gate()
        self.assertFalse(self.output.exists())

    def test_nonregular_zip_member_blocked(self):
        with zipfile.ZipFile(self.archive, "w") as archive:
            for name, raw in self.members.items():
                info = zipfile.ZipInfo(name)
                if name == "run_contours.py":
                    info.create_system = 3
                    info.external_attr = (stat.S_IFLNK | 0o777) << 16
                archive.writestr(info, raw)
        with patch.object(contour, "ARCHIVE_SHA256", sha(self.archive.read_bytes())):
            with self.assertRaisesRegex(ValueError, "nonregular contour archive member"):
                self.run_gate()

    def test_timestamp_valid_stale_pyc_is_bypassed_in_child(self):
        module = self.root / "probe_module.py"
        module.write_text("SENTINEL = 'STALE'\n")
        prior = module.stat()
        py_compile.compile(
            str(module), doraise=True, invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP
        )
        module.write_text("SENTINEL = 'FRESH'\n")
        os.utime(module, ns=(prior.st_atime_ns, prior.st_mtime_ns))
        script = self.root / "probe.py"
        script.write_text("import probe_module;print(probe_module.SENTINEL)\n")
        cache = self.root / "empty-cache"
        command = contour.isolated_python_command(self.root, script, cache)
        # Show that the sentinel is actually stale under the old -I -B invocation.
        old_command = command[:3] + command[5:]
        self.assertEqual(subprocess.check_output(old_command, text=True).strip(), "STALE")
        self.assertEqual(subprocess.check_output(command, text=True).strip(), "FRESH")
        self.assertFalse(cache.exists())
        cache.mkdir()
        with self.assertRaisesRegex(ValueError, "must be fresh"):
            contour.isolated_python_command(self.root, script, cache)

    def test_linked_archive_blocked(self):
        link = self.root / "linked.zip"
        link.symlink_to(self.archive)
        with self.assertRaisesRegex(ValueError, "linked archive"):
            contour.reviewed_archive(link)
